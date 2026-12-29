"""The coaching staff: weekly meeting, plan revisions, check-ins, chat and profile."""

import asyncio
import hashlib
import json
import logging
import math
import re
from datetime import date, datetime, timedelta

from . import prompts, roles
from .datapack import (NOTE_MARKER, GOAL_METRICS, SPORT_GROUP, build_pack, metrics_snapshot, history_overview, pack_json, pace_str,
                       summarize_activity, summarize_wellness, weekly_totals)
from .intervals import Intervals
from .llm import CACHE_SPLIT, INCOMPLETE, LLM, LLMError
from .fitness import FitnessMixin
from .guard import GuardMixin, match_duration, monday
from .profile import OLDER, ProfileMixin
from .season import SeasonMixin
from .watch import WatchMixin
from .storage import Store
from .texts import Texts

log = logging.getLogger(__name__)

# How much guidance the athlete wants: the settings that go with it (team size is in the head coach's proposal).
GUIDANCE = {
    "light": {"wellbeing_days": ["mon"], "planning": {"reminder_hours": 0, "missed_check_time": ""}},
    "normal": {"wellbeing_days": ["mon", "thu"], "planning": {"reminder_hours": 3, "missed_check_time": "21:30"}},
    "close": {"wellbeing_days": ["mon", "wed", "fri"], "planning": {"reminder_hours": 2, "missed_check_time": "21:30"}},
}



def _norm(text: str) -> str:
    return re.sub(r"[\W_]+", " ", text.lower()).strip()


def dedupe_parts(text: str) -> str:
    """'A; A' → 'A': a check-in field that got the same answer twice (the follow-up repeated it)."""
    parts, seen = [], []
    for part in (text or "").split("; "):
        n = _norm(part)
        if not n or any(n == s or n in s for s in seen):
            continue
        parts = [p for p, s in zip(parts, seen) if s not in n]  # a longer version replaces a shorter one
        seen = [s for s in seen if s not in n]
        parts.append(part.strip())
        seen.append(n)
    return "; ".join(parts)


def merge_field(old, new):
    """Adds what the follow-up added to a check-in field, without repeating what was already there."""
    if new in (None, ""):
        return old
    if old in (None, "") or isinstance(new, (int, float)) or isinstance(old, (int, float)):
        return new
    return dedupe_parts(f"{old}; {new}")


NOT_CONNECTED = ("(intervals.icu is not connected yet, so there is no training history. Ask whether they use intervals.icu "
                 "or another app/watch, and tell them once that they connect it in the Coach panel in Home Assistant: "
                 "⚙️ Settings → intervals.icu. Never ask for an API key in the chat.)")
NO_PROFILE = "(No profile yet. Ask the athlete for goals, races, availability and background when relevant.)"


LONG_PLAN_DAYS = 15  # more than two weeks: planned as a block (an outline, then the weeks), not in one answer
MAX_PLAN_DAYS = 35  # four weeks, plus the days up to the first Monday


def plan_window(today: date, weeks: int = 1) -> tuple[date, date]:
    """From tomorrow up to and including the next Sunday that is at least 6 days away; with `weeks` > 1 that many
    weeks in all (the Sunday that ends the last of them)."""
    start = today + timedelta(days=1)
    end = start + timedelta(days=(6 - start.weekday()) % 7)
    if (end - start).days < 6:
        end += timedelta(days=7)
    return start, end + timedelta(days=7 * (max(1, weeks) - 1))


def is_long_plan(start: date, end: date) -> bool:
    return (end - start).days + 1 > LONG_PLAN_DAYS


def split_weeks(start: date, end: date) -> list[tuple[date, date]]:
    """The days of a plan cut into calendar weeks (Monday to Sunday). A piece shorter than three days at the start or
    the end of the period joins its neighbour, so a plan that starts on a Sunday has no week of one day."""
    pieces: list[tuple[date, date]] = []
    first = start
    while first <= end:
        last = min(end, first + timedelta(days=6 - first.weekday()))
        pieces.append((first, last))
        first = last + timedelta(days=1)
    if len(pieces) > 1 and (pieces[0][1] - pieces[0][0]).days < 2:
        pieces[1] = (pieces[0][0], pieces[1][1])
        del pieces[0]
    if len(pieces) > 1 and (pieces[-1][1] - pieces[-1][0]).days < 2:
        pieces[-2] = (pieces[-2][0], pieces[-1][1])
        del pieces[-1]
    return pieces


def week_key(d: date) -> str:
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def again_with(again, ready):
    """The second version of a block as a whole plan: with the fixed sessions and the test."""
    async def go(wrong) -> list[dict]:
        return ready(await again(wrong))
    return go


class Staff(SeasonMixin, WatchMixin, GuardMixin, FitnessMixin, ProfileMixin):
    def __init__(self, llm: LLM, iv: Intervals, store: Store, language: str, write_notes: bool = True,
                 targets: dict | None = None, heart_rate_guidance: bool = True, team: list[str] | None = None,
                 on_demand: bool = True):
        self.llm, self.iv, self.store, self.language = llm, iv, store, language
        self.write_notes = write_notes
        self.targets = {**prompts.DEFAULT_TARGETS, **(targets or {})}
        self.heart_rate_guidance = heart_rate_guidance
        # An empty team meant everyone up to 1.1; that stays so.
        self.team = roles.clean_team(team) or list(roles.FIXED_ROLES)
        self.on_demand = on_demand
        self.t = Texts(language)
        self.today = date.today  # the bot replaces this with its timezone-aware version
        self.now = datetime.now  # idem, for the time of day

    # --- shared context ------------------------------------------------------
    def system(self) -> str:
        """The staff context first (the same for every task for a while, so it is read from the prompt cache), then the
        time of day; whatever a task adds after it comes after the split and doesn't spoil the cached part."""
        return self.staff_context() + CACHE_SPLIT + self.now_text()

    def staff_context(self) -> str:
        memory = self.store.get("memory", [])
        memory_txt = "\n".join(f"- {m['date']}: {m['note']}" for m in memory[-6:]) or "(none yet)"
        return prompts.STAFF_CONTEXT.format(
            language=self.language,
            profile=self.store.get("profile") or NO_PROFILE,
            memory=memory_txt,
            staff_list="\n".join(f"- {roles.ROLES[r].title}: {roles.ROLES[r].focus}" for r in self.team),
            head_coach=prompts.HEAD_COACH,
            on_call=self.on_call_text(),
            team_notes=self.team_notes_text(),
            consult_notes=self.consult_notes_text(self.today()),
            log=self.log_text(self.today()),
            diary=self.diary_text(self.today()),
            races=self.races_text(self.today()),
            goals=self.goals_text(self.today()),
            season=self.season_text(self.today()),
            tests=self.tests_text(),
            hr_rule=prompts.HR_RULES[bool(self.heart_rate_guidance)],
        )

    def now_text(self) -> str:
        """Day, date and hour, and which days 'this week' and 'next week' are. After the cached staff context."""
        today = self.today()
        monday = today - timedelta(days=today.weekday())
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                  "November", "December"]
        fmt = lambda d: f"{days[d.weekday()]} {d.day} {months[d.month - 1]}"
        four = plan_window(today, 4)
        return (f"Now: {fmt(today)} {today.year}, around {self.now().hour:02d}:00 (the athlete's local time). "
                f"This week runs from {fmt(monday)} to {fmt(monday + timedelta(days=6))}; next week starts "
                f"{fmt(monday + timedelta(days=7))}. Use this for 'today', 'tomorrow', 'this week' and 'next week', "
                f"and for the time of day: don't wish good night in the morning. 'The coming four weeks' (or 'next "
                f"month') run from {fmt(four[0])} up to and including {fmt(four[1])}.")

    def day_label(self, iso: str) -> str:
        """'2026-12-24 Thu (today)': the weekday written out, because a model that has to work it out gets it wrong."""
        try:
            d = date.fromisoformat((iso or "")[:10])
        except ValueError:
            return iso or ""
        near = {-1: " (yesterday)", 0: " (today)", 1: " (tomorrow)"}.get((d - self.today()).days, "")
        return f"{d.isoformat()} {self.SHORT_DAYS[d.weekday()]}{near}"

    def on_call(self) -> list[str]:
        """Roles the head coach may bring in when there's a reason (not on the fixed staff)."""
        return [r for r in roles.ROLES if r not in self.team] if self.on_demand else []

    def on_call_text(self) -> str:
        on_call = self.on_call()
        if not on_call:
            return prompts.NO_ON_CALL
        return prompts.ON_CALL.format(roles="\n".join(
            f"- {roles.ROLES[r].title}: {roles.ROLES[r].focus}" for r in on_call))

    # --- team notes: what the athlete shares with the coach -------------------------
    TEAM_NOTE_DAYS = 28  # every coach sees all notes of the last four weeks (at most TEAM_NOTE_SHOWN)
    TEAM_NOTE_SHOWN = 40
    TEAM_NOTE_KEEP_DAYS = 90  # kept for the weekly diary and later looks back; what matters for years goes in the logbook
    TEAM_NOTE_KEEP = 150

    def add_team_note(self, note: str, today: date) -> None:
        if not note.strip():
            return
        notes = self.store.get("team_notes", [])
        if any(n["date"] == today.isoformat() and n["note"].lower() == note.strip().lower() for n in notes):
            return  # noted already today
        notes.append({"date": today.isoformat(), "note": note.strip()})
        keep_from = (today - timedelta(days=self.TEAM_NOTE_KEEP_DAYS)).isoformat()
        self.store.set("team_notes", [n for n in notes if n["date"] >= keep_from][-self.TEAM_NOTE_KEEP:])

    # --- logbook (kept for years) ---------------------------------------------------
    FOLLOWUP_DAYS = 3  # ask how an active injury, illness or wellbeing issue is going after a few days
    FOLLOWUP_KINDS = ("injury", "illness", "wellbeing")

    def close_finished_absences(self, today: date) -> None:
        for e in self.store.log_entries(("active",)):
            if e["kind"] == "availability" and e.get("until") and e["until"] < today.isoformat():
                self.store.update_log(e["id"], e["until"], resolve=True)

    def log_text(self, today: date) -> str:
        self.close_finished_absences(today)
        entries = self.store.log_entries()
        if not entries:
            return "(empty)"
        active = [e for e in entries if e["status"] == "active"]
        lessons = [e for e in entries if e["status"] == "lesson"]
        major_past = [e for e in entries if e["status"] == "resolved" and e.get("major")]
        history = [e for e in entries if e["status"] == "resolved" and not e.get("major")][-40:]
        lines = []
        if major_past:
            # Never trimmed: a coach doesn't forget a death in the family, a new child or a broken leg.
            lines.append("Life-changing events (over, but always remember them; bring them up only when relevant, "
                         "with care):")
            for e in major_past:
                news = "".join(f" / {u['date']}: {u['text']}" for u in e["updates"] if u.get("text"))
                lines.append(f"- #{e['id']} [{e['kind']}] {e['title']} ({e['start_date']} -> "
                             f"{e.get('resolved_date') or 'earlier'}): {e['details']}{news}")
        if active:
            lines.append("Active now:")
            for e in active:
                news = f" Latest ({e['updates'][-1]['date']}): {e['updates'][-1]['text']}" if e["updates"] else ""
                until = f", until {e['until']}" if e.get("until") else ""
                major = " [life-changing]" if e.get("major") else ""
                lines.append(f"- #{e['id']} [{e['kind']}]{major} {e['title']} (since {e['start_date']}{until}): "
                             f"{e['details']}{news}")
        if lessons:
            lines.append("Lessons to remember:")
            lines += [f"- #{e['id']} [{e['kind']}] {e['title']}: {e['details']}" for e in lessons]
        if history:
            lines.append("History (resolved):")
            lines += [f"- #{e['id']} [{e['kind']}] {e['title']}: {e['start_date']} -> {e.get('resolved_date') or 'earlier'}"
                      + (f" ({e['details']})" if e["details"] else "") for e in history]
        return "\n".join(lines)

    def apply_log(self, items: list[dict], today: date, source: str) -> list[dict]:
        """Saves logbook items from a conversation or check-in. Returns what was saved (for a short confirmation)."""
        saved = []
        open_entries = {e["title"].lower(): e for e in self.store.log_entries(("active", "lesson"))}
        for item in items or []:
            if not isinstance(item, dict):
                continue
            title, details = str(item.get("title") or "").strip(), str(item.get("details") or "").strip()
            action, entry_id = item.get("action"), self._entry_id(item.get("entry"))
            kind = item.get("kind") if item.get("kind") in prompts.LOG_KINDS else "life"
            if action == "new" and title.lower() in open_entries:  # already in the logbook: it's news about it
                action, entry_id = "update", open_entries[title.lower()]["id"]
            elif action in ("update", "resolve") and not (entry_id and self.store.log_entry(entry_id)):
                # No (or a wrong) number: find the entry by its title. News about something that isn't in the logbook
                # is a new entry, so what the athlete said isn't lost.
                if title.lower() in open_entries:
                    entry_id = open_entries[title.lower()]["id"]
                elif action == "update" and title and details:
                    action = "new"
                else:
                    log.warning("Logbook item without a matching entry: %s", item)
            if action in ("update", "resolve"):
                entry = self.store.log_entry(entry_id) if entry_id else None
                if not entry or entry["status"] == "resolved":
                    continue
                if action == "update" and not self._is_news(entry, details):
                    continue  # nothing new (e.g. something from earlier in the conversation, logged again)
                self.store.update_log(entry["id"], today.isoformat(), details, resolve=action == "resolve")
                if item.get("major") and not entry.get("major"):
                    self.store.set_log_major(entry["id"])
                saved.append({"action": action, "title": entry["title"]})
                if entry["kind"] in self.ADAPT_KINDS and entry["status"] == "active":
                    self.queue_adapt(f"News in the logbook ({entry['kind']}, "
                                     f"{'over now' if action == 'resolve' else 'still active'}): {entry['title']}. {details}")
                if action == "resolve":
                    self.store.set("profile_review_due", True)  # the profile may still mention it
            elif action == "new" and title:
                status = item.get("status") if item.get("status") in ("active", "lesson") else "active"
                past = title.lower().startswith("(past)")
                if past:
                    title = title[6:].strip()
                new_id = self.store.add_log(today.isoformat(), kind, status, title, details,
                                            self._iso_day(item.get("until")), source, bool(item.get("major")))
                if past:
                    self.store.update_log(new_id, "", resolve=True)
                open_entries[title.lower()] = {"id": new_id}
                saved.append({"action": "new", "title": title, "status": status})
                if not past and status == "active" and source != "start" and kind in self.CONSULT_ON_LOG:
                    self.queue_consult(self.CONSULT_ON_LOG[kind], f"New in the logbook ({kind}): {title}. {details}",
                                       f"log:{new_id}")
                if not past and status == "active" and source != "start" and kind in self.ADAPT_KINDS:
                    until = self._iso_day(item.get("until"))
                    self.queue_adapt(f"New in the logbook ({kind}{', until ' + until if until else ''}): {title}. {details}")
        return saved

    @staticmethod
    def _entry_id(value) -> int:
        """The number of a logbook entry; not every model gives a bare integer ("3", "#3")."""
        m = re.search(r"\d+", str(value or ""))
        return int(m.group()) if m else 0

    @staticmethod
    def _iso_day(value) -> str:
        """YYYY-MM-DD, or empty when it isn't a date (then an absence would never, or at once, be over)."""
        try:
            return date.fromisoformat(str(value or "").strip()[:10]).isoformat()
        except ValueError:
            return ""

    @staticmethod
    def _is_news(entry: dict, details: str) -> bool:
        """An update only counts when it says something the entry doesn't say yet."""
        norm = lambda t: " ".join((t or "").lower().split()).strip(" .!")  # noqa: E731
        new = norm(details)
        if not new:
            return False
        known = [norm(entry.get("details"))] + [norm(u.get("text")) for u in entry.get("updates") or []]
        return not any(k and (new == k or new in k) for k in known)

    async def seed_log(self, today: date) -> int:
        """Once: starts the logbook from what the coach already knows (profile, shared notes, check-ins)."""
        if self.store.get("log_seeded") or self.store.log_count():
            return 0
        since = (today - timedelta(days=365)).isoformat()
        rows = self.store.db.execute(
            "SELECT start_local, name, checkin_json FROM activities WHERE checkin_json IS NOT NULL AND start_local >= ? "
            "ORDER BY start_local", (since,)).fetchall()
        checkins = []
        for r in rows:
            c = json.loads(r["checkin_json"] or "{}")
            bits = [c.get(k) for k in ("body_issues", "fuel_during", "pre_session_food", "context") if c.get(k)]
            if bits:
                checkins.append(f"- {r['start_local'][:10]} {r['name']}: " + " | ".join(bits))
        notes = "\n".join(f"- {n['date']}: {n['note']}" for n in self.store.get("team_notes", [])) or "(none)"
        profile = self.store.get("profile") or ""
        if not (profile or checkins or self.store.get("team_notes")):
            self.store.set("log_seeded", True)
            return 0
        task = prompts.LOG_SEED_TASK.format(today=today.isoformat(), language=self.language, profile=profile or "(empty)",
                                            notes=notes, checkins="\n".join(checkins[-150:]) or "(none)",
                                            log_rules=prompts.LOG_RULES)
        result = await self.llm.json("You keep an athlete's logbook for a coaching staff.",
                                     [{"role": "user", "content": task}], prompts.LOG_SCHEMA, effort="medium",
                                     max_tokens=6000)
        saved = self.apply_log(result.get("log") or [], today, "start")
        self.store.set("log_seeded", True)
        return len(saved)

    async def add_log_from_text(self, text: str, today: date) -> list[dict]:
        task = prompts.LOG_TASK.format(today=today.isoformat(), language=self.language, log=self.log_text(today),
                                       text=text, log_rules=prompts.LOG_RULES)
        result = await self.llm.json(self.system(), [{"role": "user", "content": task}], prompts.LOG_SCHEMA,
                                     effort="low", max_tokens=2000)
        return self.apply_log(result.get("log") or [], today, "athlete")

    def log_followup_due(self, today: date) -> dict | None:
        """An active injury, illness or wellbeing issue without news for a few days, not asked about recently."""
        asked = self.store.get("log_followup") or {}
        limit = (today - timedelta(days=self.FOLLOWUP_DAYS)).isoformat()
        for e in self.store.log_entries(("active",)):
            if e["kind"] in self.FOLLOWUP_KINDS and (e.get("last_news") or e["start_date"]) <= limit \
                    and asked.get(str(e["id"]), "") <= limit:
                return e
        return None

    def team_notes_text(self) -> str:
        cutoff = (self.today() - timedelta(days=self.TEAM_NOTE_DAYS)).isoformat()
        notes = [n for n in self.store.get("team_notes", []) if n["date"] >= cutoff][-self.TEAM_NOTE_SHOWN:]
        return "\n".join(f"- {n['date']}: {n['note']}" for n in notes) or "(nothing yet)"

    # --- fixed sessions ----------------------------------------------------------
    DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

    # --- training diary: what went well and less well, kept for years ---------------------------
    DIARY_PROMPT_WEEKS = 6  # the staff always sees the last weeks in full; reflections show the longer line
    DIARY_PROMPT_OTHER = 12

    def diary_text(self, today: date) -> str:
        weeks = self.store.diary_entries(("week",), limit=self.DIARY_PROMPT_WEEKS)
        other = self.store.diary_entries(("comparison", "reflection", "athlete"),
                                         since=(today - timedelta(days=120)).isoformat(), limit=self.DIARY_PROMPT_OTHER)
        entries = sorted(weeks + other, key=lambda e: (e["day"], e["id"]))
        return "\n".join(self._diary_line(e) for e in entries) or "(empty)"

    @staticmethod
    def _diary_line(e: dict, limit: int = 1500) -> str:
        text = (e["text"] or "").strip()
        if len(text) > limit:
            text = text[:limit].rstrip() + "…"
        return f"- {e['day']} [{e['kind']}] {e['title']}:\n  " + text.replace("\n", "\n  ")

    async def write_week_diary(self, today: date) -> int | None:
        """The diary entry for the days since the previous one (about a week): planned against done, what went well
        and less well. Once per week; written before the weekly meeting so the staff reads it."""
        key = f"week:{week_key(today)}"
        if self.store.diary_has(key):
            return None
        start = today - timedelta(days=6)
        last = self.store.last_diary(("week",))
        if last:
            start = max(min(date.fromisoformat(last["day"]) + timedelta(days=1), today), today - timedelta(days=13))
        s_iso, e_iso = start.isoformat(), today.isoformat()
        planned = [e for e in await self.iv.events(s_iso, e_iso) if e.get("category") == "WORKOUT"]
        acts = await self.iv.activities(s_iso, e_iso)
        checkins = self.store.checkins_since(s_iso)
        notes = [n for n in self.store.get("team_notes", []) if s_iso <= n["date"] <= e_iso]
        if not (planned or acts or notes):
            return None
        planned_txt = "\n".join(
            f"- {(e.get('start_date_local') or '')[:10]} {e.get('type') or ''} {e.get('name') or ''}"
            + (f" ({round(e['moving_time'] / 60)} min)" if e.get("moving_time") else "")
            + (": " + " | ".join((e.get("description") or "").split("\n"))[:300] if e.get("description") else "")
            for e in planned) or "(nothing planned)"
        done = [summarize_activity(a, checkins.get(str(a.get("id")))) for a in acts]
        log_lines = []
        for e in self.store.log_entries():
            dates = [e["start_date"], e.get("resolved_date") or ""] + [u.get("date") or "" for u in e.get("updates") or []]
            if any(s_iso <= d <= e_iso for d in dates if d):
                log_lines.append(f"- [{e['kind']}] {e['title']} ({e['status']}, since {e['start_date']}): {e['details']}"
                                 + "".join(f" / {u['date']}: {u['text']}" for u in e.get("updates") or []))
        task = prompts.WEEK_DIARY_TASK.format(
            start=s_iso, end=e_iso, rules=prompts.DIARY_RULES.format(language=self.language), planned=planned_txt,
            done=json.dumps(done, ensure_ascii=False) if done else "(nothing)", log="\n".join(log_lines) or "(none)",
            notes="\n".join(f"- {n['date']}: {n['note']}" for n in notes) or "(none)")
        result = await self.llm.json(self.system(), [{"role": "user", "content": task}], prompts.WEEK_DIARY_SCHEMA,
                                     effort="low", max_tokens=4000)
        hours = sum((a.get("moving_time") or 0) for a in acts) / 3600
        km = sum((a.get("distance") or 0) for a in acts) / 1000
        lines = [self.t("Planned {p} · done {d} ({h} h, {km} km)", p=len(planned), d=len(acts), h=f"{hours:.1f}",
                        km=f"{km:.0f}")]
        lines += [f"✅ {x}" for x in result.get("went_well") or [] if x.strip()]
        lines += [f"⚠️ {x}" for x in result.get("less_well") or [] if x.strip()]
        if (result.get("notes") or "").strip():
            lines.append(f"📝 {result['notes'].strip()}")
        title = self.t("Week {n}", n=today.isocalendar()[1]) + f": {self.t.day(s_iso)} – {self.t.day(e_iso)}"
        entry_id = self.store.add_diary(e_iso, "week", title, "\n".join(lines), key, "week")
        self.apply_log(result.get("lessons") or [], today, "diary")
        return entry_id

    # --- comparing with earlier sessions of the same kind ------------------------------------
    SIMILAR_MIN_DAYS, SIMILAR_MAX_DAYS = 18, 150  # "after about three weeks", up to about five months back
    KEY_WORDS = ("interval", "tempo", "drempel", "threshold", "fartlek", "lange", "long", "duurloop", "race",
                 "wedstrijd", "test", "heuvel", "hill", "sweet spot", "vo2", "pyramid", "piramide")

    @staticmethod
    def _pct(x) -> float | None:
        if not isinstance(x, (int, float)) or not x:
            return None
        return x * 100 if x <= 2 else x  # intervals.icu gives intensity in percent; older data as a fraction

    @staticmethod
    def _words(text: str) -> set[str]:
        return set(re.findall(r"\d+\s*x\s*\d+|[a-zà-ÿ]{3,}", (text or "").lower()))

    def is_key_session(self, a: dict, planned: list[dict] | None = None) -> bool:
        """Intervals, tempo, long sessions and tests are worth comparing; an easy half hour isn't."""
        dur = a.get("moving_time") or 0
        if dur < 20 * 60:
            return False
        name = " ".join([a.get("name") or ""] + [p.get("name") or "" for p in planned or []]).lower()
        return ((self._pct(a.get("icu_intensity")) or 0) >= 80 or dur >= 75 * 60
                or any(w in name for w in self.KEY_WORDS) or bool(re.search(r"\d\s*x\s*\d", name)))

    async def similar_sessions(self, a: dict, planned: list[dict] | None = None) -> list[dict]:
        """Up to two earlier sessions of the same kind (same sport, similar length and intensity, similar name), at
        least a few weeks ago, with their values and the athlete's check-in. Empty when there's nothing comparable."""
        try:
            return await self._similar_sessions(a, planned)
        except Exception:
            log.warning("Looking for earlier similar sessions failed", exc_info=True)
            return []

    async def _similar_sessions(self, a: dict, planned: list[dict] | None) -> list[dict]:
        group = SPORT_GROUP.get(a.get("type") or "")
        dur = a.get("moving_time") or 0
        if not group or not self.is_key_session(a, planned):
            return []
        day = date.fromisoformat((a.get("start_date_local") or self.today().isoformat())[:10])
        acts = await self.iv.activities((day - timedelta(days=self.SIMILAR_MAX_DAYS)).isoformat(),
                                        (day - timedelta(days=self.SIMILAR_MIN_DAYS)).isoformat())
        intensity = self._pct(a.get("icu_intensity"))
        words = self._words(" ".join([a.get("name") or ""] + [p.get("name") or "" for p in planned or []]))
        scored = []
        for b in acts:
            if SPORT_GROUP.get(b.get("type") or "") != group or str(b.get("id")) == str(a.get("id")):
                continue
            ratio = (b.get("moving_time") or 0) / dur if dur else 0
            if not 0.75 <= ratio <= 1.33:
                continue
            other = self._pct(b.get("icu_intensity"))
            if intensity and other and abs(other - intensity) > 8:
                continue
            score = 2 * len(words & self._words(b.get("name") or "")) - 5 * abs(math.log(ratio)) \
                - (abs(other - intensity) / 4 if intensity and other else 1)
            scored.append((score, b.get("start_date_local") or "", b))
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        out = []
        for i, (_, _, b) in enumerate(scored[:2]):
            if i == 0 and b.get("id"):  # the best match with its blocks, so the values can be compared per block
                b = await self.activity_with_intervals(str(b["id"])) or b
            row = self.store.activity(str(b.get("id")))
            checkin = json.loads(row["checkin_json"]) if row and row["checkin_json"] else None
            summary = summarize_activity(b, checkin)
            if summary.get("notes"):
                summary["notes"] = summary["notes"].split(NOTE_MARKER)[0].strip() or None
            out.append({k: v for k, v in summary.items() if v is not None})
        return out

    # --- reflection moments ---------------------------------------------------------------------
    REFLECT_PAUSE_DAYS = 3  # at most one reflection every few days (a race debrief always goes)
    TAPER_DAYS = 7  # no looking back in the last week before an A or B race
    BLOCK_DAYS = 28  # a look back at the block about every four weeks
    MISSED_DAYS, MISSED_COUNT, MISSED_REPEAT_DAYS = 10, 2, 14
    OPEN_REFLECTION_DAYS = 4

    def _first_plan_day(self) -> str:
        row = self.store.db.execute("SELECT MIN(start_date) FROM plans").fetchone()
        return (row[0] or "") if row else ""

    def due_reflection(self, today: date) -> dict | None:
        """The reflection moment that is due now, or None. Fixed rules, no AI cost. In order: a race just run, a goal
        reached or at its date, several missed sessions, an injury or illness that is over, and every ~4 weeks the block."""
        iso = today.isoformat()
        done = self.store.get("reflections", {})
        for r in self.races():
            if (today - timedelta(days=3)).isoformat() <= r["date"] < iso:
                key = f"race:{r['date']}:{r['name'].lower()}"
                if not self.store.diary_has(key):
                    earlier = [x["date"] for x in self.races() if x["date"] < r["date"]]
                    since = max([(date.fromisoformat(r["date"]) - timedelta(days=84)).isoformat()] + earlier[-1:])
                    dist = f"{r['distance_km']:g} km, " if r.get("distance_km") else ""
                    return {"kind": "race", "key": key, "title": r["name"], "day": r["date"], "since": since,
                            "topic": f"{r['name']} on {r['date']} ({dist}priority {r.get('priority')}, "
                                     f"goal: {r.get('goal') or 'none set'})"}
        if max(done.values(), default="") > (today - timedelta(days=self.REFLECT_PAUSE_DAYS)).isoformat():
            return None
        taper = (today + timedelta(days=self.TAPER_DAYS)).isoformat()
        if any(r["date"] <= taper and r.get("priority", "A") in ("A", "B") for r in self.upcoming_races(today)):
            return None
        week_ago = (today - timedelta(days=7)).isoformat()
        for g in self.goals():
            status = g.get("status", "active")
            day = g.get("closed", "") if status == "achieved" else (g.get("target_date") or "")[:10] \
                if status == "active" else ""
            key = f"goal:{g['id']}"
            if day and week_ago <= day <= iso and (status == "achieved" or day < iso) and not self.store.diary_has(key):
                return {"kind": "goal", "key": key, "title": g["title"], "since": g.get("created") or week_ago,
                        "topic": f"'{g['title']}'" + (f" ({g['target']})" if g.get("target") else "")
                                 + (" — marked as reached" if status == "achieved" else f" — target date {day}")}
        missed = self.store.missed_since((today - timedelta(days=self.MISSED_DAYS)).isoformat())
        if len(missed) >= self.MISSED_COUNT and \
                done.get("missed", "") <= (today - timedelta(days=self.MISSED_REPEAT_DAYS)).isoformat():
            return {"kind": "missed", "key": f"missed:{iso}", "title": self.t("Missed sessions"),
                    "since": (today - timedelta(days=42)).isoformat(),
                    "topic": ", ".join(f"{w['date']} {w['name']}" for w in missed)}
        for e in self.store.log_entries(("resolved",)):
            key = f"log:{e['id']}"
            if e["kind"] in ("injury", "illness") and (e.get("resolved_date") or "") >= week_ago \
                    and e.get("source") != "start" and not self.store.diary_has(key):
                since = (date.fromisoformat(e["start_date"]) - timedelta(days=14)).isoformat() if e["start_date"] else week_ago
                return {"kind": "log", "key": key, "title": e["title"], "since": since,
                        "topic": f"{e['title']} ({e['kind']}, {e['start_date']} -> {e['resolved_date']}): {e['details']}"}
        first = self._first_plan_day()
        since = done.get("block") or first
        if first and since <= (today - timedelta(days=self.BLOCK_DAYS)).isoformat():
            days = (today - date.fromisoformat(since)).days
            return {"kind": "block", "key": f"block:{iso}", "title": f"{self.t.day(since)} – {self.t.day(iso)}",
                    "since": since, "topic": f"{days} days ({since} to {iso})"}
        return None

    REFLECTION_TITLES = {"race": "Race: {title}", "goal": "Goal: {title}", "missed": "{title}",
                         "log": "Over: {title}", "block": "Block {title}"}

    async def reflect(self, today: date, due: dict) -> str:
        """Writes the reflection in the diary and returns the message for the athlete. Their answer goes into the
        same diary entry (see diary_note in the chat)."""
        since = due.get("since") or (today - timedelta(days=42)).isoformat()
        acts = await self.iv.activities(since, today.isoformat())
        checkins = self.store.checkins_since(since)
        data: dict = {"weekly_totals": weekly_totals(acts)}
        if due["kind"] == "race":
            race_day = []
            for a in [a for a in acts if (a.get("start_date_local") or "")[:10] == due["day"]][:2]:
                race_day.append(summarize_activity(await self.activity_with_intervals(str(a["id"])),
                                                   checkins.get(str(a.get("id")))))
            data["race_day"] = race_day or "no activity found on the race day"
        data["sessions"] = [{k: v for k, v in {
            "date": (a.get("start_date_local") or "")[:10], "type": a.get("type"), "name": a.get("name"),
            "min": round((a.get("moving_time") or 0) / 60), "km": round((a.get("distance") or 0) / 1000, 1),
            "pace_or_speed": pace_str(a), "avg_hr": a.get("average_heartrate"), "power": a.get("icu_average_watts"),
            "load": a.get("icu_training_load"), "rpe": a.get("icu_rpe") or a.get("perceived_exertion"),
            "how_it_went": (checkins.get(str(a.get("id"))) or {}).get("how_it_went"),
        }.items() if v not in (None, "", 0)} for a in acts][-80:]
        diary = "\n".join(self._diary_line(e) for e in self.store.diary_entries(since=since)) or "(empty)"
        # The race (or whatever it is) was often already discussed: the check-in, the meeting. Build on that.
        start = date.fromisoformat(due["day"]) if due.get("day") else today - timedelta(days=2)
        talk_since = datetime.combine(start, datetime.min.time(), self.now().tzinfo).timestamp()
        task = prompts.REFLECT_TASK.format(talk=self.transcript(since=talk_since, limit=40),
            today=today.isoformat(), what=prompts.REFLECTIONS[due["kind"]].format(topic=due["topic"]),
            rules=prompts.DIARY_RULES.format(language=self.language), language=self.language,
            data=json.dumps(data, ensure_ascii=False), diary=diary)
        result = await self.llm.json(self.system(), [{"role": "user", "content": task}], prompts.REFLECT_SCHEMA,
                                     effort="medium", max_tokens=5000)
        title = self.t(self.REFLECTION_TITLES[due["kind"]], title=due["title"])
        diary_id = self.store.add_diary(today.isoformat(), "reflection", title, (result.get("diary") or "").strip(),
                                        due["key"], due["kind"])
        self.apply_log(result.get("lessons") or [], today, "reflection")
        self.store.set("reflections", {**self.store.get("reflections", {}), due["kind"]: today.isoformat()})
        self.store.set("open_reflection", {"kind": due["kind"], "title": title, "date": today.isoformat(),
                                           "diary_id": diary_id})
        message = (result.get("message") or "").strip()
        self.store.add_chat("assistant", message)
        return message

    def open_reflection(self, today: date) -> dict | None:
        r = self.store.get("open_reflection")
        if r and r["date"] < (today - timedelta(days=self.OPEN_REFLECTION_DAYS)).isoformat():
            self.store.delete("open_reflection")
            return None
        return r

    def save_diary_note(self, note: str, today: date, open_r: dict | None = None) -> None:
        """What the athlete concluded: added to the open reflection, or as its own entry."""
        note = note.strip()
        if not note:
            return
        if open_r and open_r.get("diary_id"):
            self.store.append_diary(open_r["diary_id"], f"💬 {self.t.day(today.isoformat())}: {note}")
            self.store.delete("open_reflection")
        else:
            self.store.add_diary(today.isoformat(), "athlete", self.t("Your reflection"), note, source="chat")

    def fixed_sessions(self) -> list[dict]:
        return self.store.get("fixed_sessions", [])

    def fixed_text(self) -> str:
        items = self.fixed_sessions()
        if not items:
            return "(none)"
        return "\n".join(f"- {f['weekday'].capitalize()}: {f['sport']} '{f['name']}', {f['duration_minutes']} min, "
                         f"{f['description'].strip()} {('(' + f['notes'] + ')') if f.get('notes') else ''}".rstrip()
                         for f in items)

    def slots(self) -> str:
        return prompts.SLOT_RULES.format(fixed=self.fixed_text())

    async def add_fixed(self, text: str) -> dict:
        f = await self.llm.json(self.system(), [{"role": "user", "content": prompts.FIXED_TASK.format(
            language=self.language, text=text, fixed=self.fixed_text())}], prompts.FIXED_SESSION, effort="low",
            max_tokens=3000)
        self._store_fixed([f])
        return f

    async def change_fixed(self, text: str, today: date) -> tuple[dict, int, list[str]]:
        """Adds or changes a fixed session and brings the calendar in line from today on, in place: the same events
        get the new content, so nothing is added twice or lost. Returns (session, updated, errors)."""
        f = await self.add_fixed(text)
        updated, errors = await self.sync_fixed(today)
        return f, updated, errors

    def _fixed_for(self, w) -> dict | None:
        """The athlete's current fixed session for this workout's day and sport (there's at most one)."""
        day = self.DAYS[date.fromisoformat(w["date"][:10]).weekday()]
        group = SPORT_GROUP.get(w["sport"] or "", w["sport"])
        return next((f for f in self.fixed_sessions()
                     if f["weekday"] == day and SPORT_GROUP.get(f["sport"], f["sport"]) == group), None)

    def _calendar_fixed(self, today: date) -> list:
        """Fixed sessions the coach put in the calendar, from today on."""
        return self.store.db.execute(
            "SELECT * FROM workouts WHERE fixed=1 AND event_id IS NOT NULL AND date>=? ORDER BY date, id",
            (today.isoformat(),)).fetchall()

    async def sync_fixed(self, today: date) -> tuple[int, list[str]]:
        """Fixed sessions in the calendar that differ from how the athlete set them now (other pace, name or
        duration) are updated in place. Today's is left alone when it's already done. Returns (updated, errors)."""
        todo: dict = {}
        for w in self._calendar_fixed(today):
            f = self._fixed_for(w)
            if f and (w["name"], w["description"], w["duration_min"], w["sport"]) != \
                    (f["name"], f["description"], f["duration_minutes"], f["sport"]):
                todo.setdefault(w["event_id"], (w, f))
        if not todo:
            return 0, []
        done_today: set = set()
        if any(w["date"] == today.isoformat() for w, _ in todo.values()):
            done_today = {SPORT_GROUP.get(a.get("type", ""), a.get("type"))
                          for a in await self.iv.activities(today.isoformat(), today.isoformat())}
        updated, errors = 0, []
        for event_id, (w, f) in todo.items():
            if w["date"] == today.isoformat() and SPORT_GROUP.get(w["sport"], w["sport"]) in done_today:
                continue
            try:
                await self.iv.update_workout_event(event_id, f["sport"], f["name"], f["description"],
                                                   f["duration_minutes"])
            except Exception as e:
                log.exception("Updating fixed session %s failed", event_id)
                errors.append(f"{w['date']} {f['name']}: {e}")
                continue
            self.store.db.execute("UPDATE workouts SET sport=?, name=?, description=?, duration_min=? WHERE event_id=?",
                                  (f["sport"], f["name"], f["description"], f["duration_minutes"], event_id))
            self.store.db.commit()
            updated += 1
        return updated, errors

    def _store_fixed(self, new: list[dict]) -> None:
        items = self.fixed_sessions()
        for f in new:
            # A new session on the same day and sport replaces the old one.
            items = [i for i in items if (i["weekday"], i["sport"]) != (f["weekday"], f["sport"])] + [f]
        items.sort(key=lambda i: self.DAYS.index(i["weekday"]))
        self.store.set("fixed_sessions", items)

    def remove_fixed(self, index: int) -> dict | None:
        items = self.fixed_sessions()
        if not 0 <= index < len(items):
            return None
        removed = items.pop(index)
        self.store.set("fixed_sessions", items)
        return removed

    def _with_fixed(self, workouts: list[dict], start: date, end: date, on_calendar: list[dict]) -> list[dict]:
        """Adds the fixed sessions to the plan exactly as set, replacing anything the coach put in their place."""
        fixed = self.fixed_sessions()
        out = list(workouts)
        present = {str(e.get("id")) for e in on_calendar}
        own = [w for w in self._calendar_fixed(start) if w["event_id"] in present]
        d = start
        while d <= end:
            for f in fixed:
                if self.DAYS.index(f["weekday"]) != d.weekday():
                    continue
                iso = d.isoformat()
                # The fixed session replaces anything the coach put in its place, also when it's already on the calendar.
                out = [w for w in out if not (w["date"] == iso and w["sport"] == f["sport"])]
                # Already on the calendar: it's part of the plan, linked to that event, and isn't written again.
                # Recognised by day and sport when the coach put it there (its name may have changed since), else by name.
                group = SPORT_GROUP.get(f["sport"], f["sport"])
                event_id = next((w["event_id"] for w in own if w["date"] == iso
                                 and SPORT_GROUP.get(w["sport"], w["sport"]) == group), None) or next(
                    (str(e["id"]) for e in on_calendar if e.get("date") == iso and e.get("id") is not None
                     and (e.get("name") or "").lower() == f["name"].lower()), None)
                out.append({"event_id": event_id, "date": iso, "sport": f["sport"], "name": f["name"], "duration_minutes": f["duration_minutes"],
                            "purpose": self.t("Fixed session") + (f": {f['notes']}" if f.get("notes") else ""),
                            "description": f["description"], "flexible_until": "", "optional": False,
                            "optional_condition": "", "fixed": True})
            d += timedelta(days=1)
        return sorted(out, key=lambda w: w["date"])

    # --- goals (everything that isn't a race) ----------------------------------------
    def goals(self) -> list[dict]:
        return self.store.get("goals", [])

    def active_goals(self) -> list[dict]:
        return [g for g in self.goals() if g.get("status", "active") == "active"]

    async def add_goals(self, new: list[dict], today: date, snapshot: dict | None = None) -> list[dict]:
        """Adds goals with a start measurement from intervals.icu. Returns the goals that were added."""
        if not new:
            return []
        if snapshot is None:
            snapshot = await metrics_snapshot(self.iv, today)
        items, added = self.goals(), []
        for g in new:
            if not (g.get("title") or "").strip():
                continue
            if any(o["title"].lower() == g["title"].lower() and o.get("status", "active") == "active" for o in items):
                continue
            keys = GOAL_METRICS.get(g.get("kind"), GOAL_METRICS["other"])
            goal = {**g, "id": f"{today.isoformat()}-{len(items) + 1}", "status": "active", "created": today.isoformat(),
                    "start": {"date": g.get("start_date") or today.isoformat(),
                              "metrics": {k: snapshot[k] for k in keys if k in snapshot}},
                    "progress": [], "smart_ok": not g.get("smart_missing")}
            items.append(goal)
            added.append(goal)
        self.store.set("goals", items)
        return added

    def record_progress(self, items: list[dict], today: date) -> list[dict]:
        """Saves measurements the athlete reported, by goal number in the active list. The first one counts as start
        when the start test was still to do or the start had no numbers."""
        active, saved = self.active_goals(), []
        for item in items or []:
            if not isinstance(item, dict):
                continue
            n, text = item.get("goal"), (item.get("measurement") or "").strip()
            if not text or not isinstance(n, int) or not 1 <= n <= len(active):
                continue
            goal = active[n - 1]
            entry = {"date": today.isoformat(), "measurement": text}
            start = goal.setdefault("start", {"date": today.isoformat(), "metrics": {}})
            main = GOAL_METRICS.get(goal.get("kind"), GOAL_METRICS["other"])[0]  # e.g. weight for a weight goal
            if goal.get("start_test") and not start.get("test_result"):
                start["test_result"] = text
                entry["start"] = True
            elif not goal.get("start_test") and main not in (start.get("metrics") or {}) and not start.get("manual"):
                start["manual"] = text
                entry["start"] = True
            goal.setdefault("progress", []).append(entry)
            saved.append({"goal": goal, **entry})
        if saved:
            all_goals = self.goals()
            by_id = {g["id"]: g for g in active}
            self.store.set("goals", [by_id.get(g["id"], g) for g in all_goals])
        return saved

    def set_goal_status(self, number: int, status: str) -> dict | None:
        active = self.active_goals()
        if not 1 <= number <= len(active):
            return None
        target = active[number - 1]
        items = self.goals()
        for g in items:
            if g["id"] == target["id"]:
                g["status"] = status
                g["closed"] = self.today().isoformat()
                if status == "removed" and g.get("own") and g.get("event_id"):
                    # its note comes off the calendar with the next sync
                    self.store.set("goal_events_to_delete",
                                   self.store.get("goal_events_to_delete", []) + [g["event_id"]])
        if status == "removed":  # kept in the history, but no longer shown (nothing is thrown away)
            self.store.set("removed_goals", (self.store.get("removed_goals", [])
                                             + [g for g in items if g.get("status") == "removed"])[-100:])
        self.store.set("goals", [g for g in items if g.get("status") != "removed"])
        return target

    def goals_text(self, today: date) -> str:
        goals = self.active_goals()
        if not goals:
            return "(none set)"
        lines = []
        for i, g in enumerate(goals, 1):
            when = ""
            if g.get("target_date"):
                try:
                    when = f" by {g['target_date']} ({(date.fromisoformat(g['target_date']) - today).days} days to go)"
                except ValueError:
                    when = f" by {g['target_date']}"
            lines.append(f"{i}. [{g.get('kind')}] {g['title']}" + (f": {g['target']}" if g.get("target") else "") + when
                         + (f". Why: {g['why']}" if g.get("why") else ""))
            if g.get("measure"):
                lines.append(f"   Measured by {g['measure']}: " + (g.get("start_value") or "?") + " -> "
                             + (g.get("target_value") or "?") + (f". Realistic? {g['realistic']}" if g.get("realistic") else ""))
            if not g.get("smart_ok", True) and not g.get("kept_as_is"):
                lines.append("   Not SMART yet (" + ", ".join(g.get("smart_missing") or []) + "); a proposal is waiting "
                             "for the athlete. Plan with care until the goal is clear.")
            start = g.get("start") or {}
            metrics = ", ".join(f"{k} {v}" for k, v in (start.get("metrics") or {}).items())
            parts = [metrics, start.get("manual") or ""]
            if g.get("start_test"):
                parts.append(f"start test '{g['start_test']}': " + (start.get("test_result") or "STILL TO DO"))
            lines.append(f"   Start ({start.get('date', '?')}): " + ("; ".join(p for p in parts if p) or "no numbers yet"))
            later = [p for p in g.get("progress") or [] if not p.get("start")][-3:]
            if later:
                lines.append("   Since then: " + "; ".join(f"{p['date']} {p['measurement']}" for p in later))
            lines += self.track_text(g, today)
        return "\n".join(lines)

    async def parse_goals(self, text: str, today: date) -> dict:
        """Races and SMART-checked goals from the athlete's words. The snapshot is returned for the start measurement."""
        snapshot = await metrics_snapshot(self.iv, today)
        task = prompts.GOALS_TASK.format(today=today.isoformat(), language=self.language, text=text,
                                         smart=prompts.SMART_RULES, metrics=json.dumps(snapshot, ensure_ascii=False))
        result = await self.llm.json(self.system(), [{"role": "user", "content": task}], prompts.GOALS_SCHEMA,
                                     effort="medium", max_tokens=4000)
        result["snapshot"] = snapshot
        return result

    def goal_by_id(self, goal_id: str) -> dict | None:
        return next((g for g in self.goals() if g["id"] == goal_id), None)

    def _save_goal(self, goal: dict) -> None:
        self.store.set("goals", [goal if g["id"] == goal["id"] else g for g in self.goals()])

    def accept_proposal(self, goal_id: str) -> dict | None:
        """The athlete takes the SMART proposal: it becomes the goal."""
        goal = self.goal_by_id(goal_id)
        if not goal or not goal.get("proposal"):
            return None
        goal.update({k: v for k, v in goal["proposal"].items() if v})
        goal.update(proposal=None, smart_missing=[], smart_ok=True, accepted=self.today().isoformat())
        goal["dirty"] = bool(goal.get("event_id"))
        self._save_goal(goal)
        return goal

    def keep_goal(self, goal_id: str) -> dict | None:
        """The athlete keeps the goal as they put it."""
        goal = self.goal_by_id(goal_id)
        if not goal:
            return None
        goal.update(proposal=None, accepted=self.today().isoformat(), kept_as_is=True)
        self._save_goal(goal)
        return goal

    async def revise_goal(self, goal_id: str, text: str, today: date) -> dict | None:
        goal = self.goal_by_id(goal_id)
        if not goal:
            return None
        snapshot = await metrics_snapshot(self.iv, today)
        fields = {k: goal.get(k) for k in prompts.GOAL["required"]}
        task = prompts.GOAL_REVISE_TASK.format(today=today.isoformat(), language=self.language, text=text,
                                               smart=prompts.SMART_RULES, goal=json.dumps(fields, ensure_ascii=False),
                                               metrics=json.dumps(snapshot, ensure_ascii=False))
        result = await self.llm.json(self.system(), [{"role": "user", "content": task}], prompts.GOAL_REVISE_SCHEMA,
                                     effort="medium", max_tokens=3000)
        new = result["goal"]
        goal.update({k: v for k, v in new.items() if k in prompts.GOAL["required"]})
        goal["smart_ok"] = not new.get("smart_missing")
        if goal["smart_ok"]:
            goal["accepted"] = today.isoformat()
        goal["dirty"] = bool(goal.get("event_id"))
        self._save_goal(goal)
        return goal

    # --- races -----------------------------------------------------------------
    RACE_CATEGORY = {"A": "RACE_A", "B": "RACE_B", "C": "RACE_C"}
    RACE_TYPE = {"Run": "Run", "Ride": "Ride", "Swim": "Swim", "Triathlon": "Workout", "Other": "Workout"}

    def races(self) -> list[dict]:
        return self.store.get("races", [])

    def upcoming_races(self, today: date) -> list[dict]:
        return [r for r in self.races() if r["date"] >= today.isoformat()]

    def races_text(self, today: date) -> str:
        items = self.upcoming_races(today)
        if not items:
            return "(none set)"
        lines = []
        for r in items:
            days = (date.fromisoformat(r["date"]) - today).days
            dist = f", {r['distance_km']:g} km" if r.get("distance_km") else ""
            goal = f", goal: {r['goal']}" if r.get("goal") else ""
            start = f", start {r['start_time']}" if r.get("start_time") else ""
            lines.append(f"- {r['date']} ({days} days to go): {r['name']} [{r['priority']}] {r['sport']}{dist}{goal}{start}")
        return "\n".join(lines)

    def store_races(self, new: list[dict]) -> list[dict]:
        """Adds or updates races (same date and name = same race). Returns the stored list."""
        items = self.races()
        for r in new:
            try:
                date.fromisoformat(r["date"])
            except ValueError:
                continue
            old = next((i for i in items if i["date"] == r["date"] and i["name"].lower() == r["name"].lower()), None)
            if old:
                event_id = old.get("event_id")
                if not (r.get("start_time") or "").strip() and old.get("start_time"):
                    r = {**r, "start_time": old["start_time"]}  # a start time once told isn't forgotten
                old.update(r)
                old["event_id"] = event_id
                old["dirty"] = bool(event_id)
            else:
                items.append({**r, "event_id": None})
        items.sort(key=lambda r: r["date"])
        self.store.set("races", items)
        return items

    def race_today(self, today: date) -> dict | None:
        """Today's race, if there is one (the most important one when there are more)."""
        items = [r for r in self.races() if r["date"] == today.isoformat()]
        return sorted(items, key=lambda r: r.get("priority", "B"))[0] if items else None

    async def find_race_today(self, today: date) -> dict | None:
        """Today's race: one of the races the staff knows, or else one in the intervals.icu calendar (which is then
        remembered, start time included when the calendar has one)."""
        race = self.race_today(today)
        if race:
            return race
        try:
            events = await self.iv.events(today.isoformat(), today.isoformat())
        except Exception:
            return None
        ev = next((e for e in events if str(e.get("category", "")).startswith("RACE")), None)
        if not ev:
            return None
        self.store_races([{**self.race_of_event(ev), "date": today.isoformat()}])
        race = self.race_today(today)
        if race:
            race["event_id"], race["dirty"] = str(ev.get("id")), False
            self.store.set("races", [race if (r["date"], r["name"]) == (race["date"], race["name"]) else r
                                     for r in self.races()])
        return race

    def set_race_start(self, race: dict, start: str) -> None:
        items = self.races()
        for r in items:
            if r["date"] == race["date"] and r["name"] == race["name"]:
                r["start_time"] = race["start_time"] = start
        self.store.set("races", items)

    @staticmethod
    def clock(text: str) -> str:
        """'15:15', '15.15' or '9:30' as HH:MM; empty when it isn't a time."""
        m = re.search(r"\b([01]?\d|2[0-3])[:.]([0-5]\d)\b", text or "")
        return f"{int(m.group(1)):02d}:{m.group(2)}" if m else ""

    async def race_day_message(self, today: date, race: dict, answer: str = "") -> tuple[str, str]:
        """The race-day morning message: the day's plan around the start time, or (when the start time is nowhere to be
        found, not even in what the athlete said lately) one question for it. Returns (start time or "", message)."""
        try:
            wellness = summarize_wellness(await self.iv.wellness((today - timedelta(days=3)).isoformat(),
                                                                 today.isoformat()))
        except Exception:
            wellness = "(not available)"
        planned = [{"name": w["name"], "sport": w["sport"], "duration_min": w["duration_min"]}
                   for w in self.store.scheduled_on(today.isoformat())]
        task = prompts.RACE_DAY_TASK.format(
            language=self.language, race=json.dumps(race, ensure_ascii=False, default=str),
            planned=json.dumps(planned, ensure_ascii=False) if planned else self.t("none"),
            wellness=json.dumps(wellness, ensure_ascii=False, default=str),
            conversation=self.transcript(hours=96, limit=40),
            answer=f"\nThe athlete just answered your question about the start time: {answer}\n" if answer else "")
        result = await self.llm.json(self.system(), [{"role": "user", "content": task}], prompts.RACE_DAY_SCHEMA,
                                     effort="medium", max_tokens=3000)
        start = self.clock(result.get("start_time", "")) or race.get("start_time") or ""
        if start and start != race.get("start_time"):
            self.set_race_start(race, start)
        return start, (result.get("message") or "").strip()

    async def parse_races(self, text: str, today: date) -> list[dict]:
        task = prompts.RACES_TASK.format(today=today.isoformat(), language=self.language, text=text)
        result = await self.llm.json("You extract race data for a coaching staff.", [{"role": "user", "content": task}],
                                     prompts.RACES_SCHEMA, effort="low", max_tokens=3000)
        return result["races"]

    async def remove_race(self, index: int, today: date) -> dict | None:
        """Removes a race; also from the calendar if the bot put it there."""
        upcoming = self.upcoming_races(today)
        if not 0 <= index < len(upcoming):
            return None
        target = upcoming[index]
        if target.get("own") and target.get("event_id"):
            try:
                await self.iv.delete_event(target["event_id"])
            except Exception:
                log.warning("Could not delete race event %s", target["event_id"])
        self.store.set("races", [r for r in self.races() if r != target])
        return target

    def unwritten_races(self, today: date) -> list[dict]:
        return [r for r in self.upcoming_races(today) if not r.get("event_id") or r.get("dirty")]

    async def write_races(self, today: date) -> tuple[int, list[str]]:
        items, written, errors = self.races(), 0, []
        for r in items:
            if r["date"] < today.isoformat() or (r.get("event_id") and not r.get("dirty")):
                continue
            desc = "\n".join(x for x in [
                f"{r['distance_km']:g} km" if r.get("distance_km") else "",
                f"{self.t('Goal')}: {r['goal']}" if r.get("goal") else "", r.get("notes") or ""] if x)
            try:
                if not r.get("event_id"):
                    # A race you already put in intervals.icu yourself is linked instead of duplicated.
                    same_day = await self.iv.events(r["date"], r["date"])
                    existing = next((e for e in same_day if str(e.get("category", "")).startswith("RACE")), None)
                    if existing:
                        r["event_id"], r["dirty"] = str(existing.get("id")), False
                        continue
                if r.get("event_id"):
                    try:
                        await self.iv.delete_event(r["event_id"])
                    except Exception:
                        pass  # removed by hand already
                ev = await self.iv.create_event({
                    "category": self.RACE_CATEGORY.get(r["priority"], "RACE_B"),
                    "start_date_local": f"{r['date']}T00:00:00",
                    "type": self.RACE_TYPE.get(r["sport"], "Workout"),
                    "name": f"🏁 {r['name']}",
                    "description": desc,
                })
                r["event_id"], r["dirty"], r["own"] = str(ev.get("id", "?")), False, True
                written += 1
            except Exception as e:
                log.exception("Writing race %s failed", r["name"])
                errors.append(f"{r['date']} {r['name']}: {e}")
        self.store.set("races", items)
        return written, errors

    async def write_goals(self, today: date) -> tuple[int, list[str]]:
        """Puts every active goal with a target date in the calendar, as a note on that date. A goal on the same day
        as a race isn't written twice: the race event carries it."""
        items, written, errors = self.goals(), 0, []
        race_days = {r["date"] for r in self.races()}
        for g in items:
            day = (g.get("target_date") or "")[:10]
            try:
                date.fromisoformat(day)
            except ValueError:
                continue
            if g.get("status", "active") != "active" or day < today.isoformat() or day in race_days:
                continue
            if g.get("event_id") and not g.get("dirty"):
                continue
            name = f"🎯 {g['title']}"
            desc = "\n".join(x for x in [g.get("target") or "",
                                          f"{self.t('Measured by')}: {g['measure']}" if g.get("measure") else "",
                                          g.get("why") or ""] if x)
            try:
                if not g.get("event_id"):
                    same_day = await self.iv.events(day, day)
                    existing = next((e for e in same_day if (e.get("name") or "").strip().lower() == name.lower()), None)
                    if existing:
                        g["event_id"], g["dirty"] = str(existing.get("id")), False
                        continue
                if g.get("event_id") and g.get("own"):
                    try:
                        await self.iv.delete_event(g["event_id"])
                    except Exception:
                        pass  # removed by hand already
                ev = await self.iv.create_event({"category": "NOTE", "start_date_local": f"{day}T00:00:00",
                                                 "name": name, "description": desc})
                g["event_id"], g["dirty"], g["own"] = str(ev.get("id", "?")), False, True
                written += 1
            except Exception as e:
                log.exception("Writing goal %s failed", g["title"])
                errors.append(f"{day} {g['title']}: {e}")
        self.store.set("goals", items)
        for event_id in self.store.get("goal_events_to_delete", []):
            try:
                await self.iv.delete_event(event_id)
            except Exception:
                log.info("Goal note %s was already gone", event_id)
        self.store.delete("goal_events_to_delete")
        return written, errors

    async def sync_goal_calendar(self, today: date) -> tuple[int, list[str]]:
        """Races (as race events with their priority) and goals with a date (as notes) in the intervals.icu calendar."""
        n1, e1 = await self.write_races(today)
        n2, e2 = await self.write_goals(today)
        return n1 + n2, e1 + e2

    def _remember(self, note: str, today: date) -> None:
        if not note.strip():
            return
        memory = self.store.get("memory", [])
        memory.append({"date": today.isoformat(), "note": note.strip()})
        self.store.set("memory", memory[-12:])

    # --- coaches on call ----------------------------------------------------------
    CONSULT_ON_LOG = {"injury": "recovery", "illness": "recovery", "wellbeing": "mental"}
    GUEST_RACE_DAYS = 21  # the nutrition coach joins the weekly meeting when an A or B race is this close
    MAX_GUESTS = 2

    def can_consult(self, role: str) -> bool:
        """Only coaches on call: the fixed staff already speaks in the meetings and through the head coach."""
        return role in self.on_call()

    def queue_consult(self, role: str, reason: str, key: str = "") -> None:
        """Asks a coach for advice after the current message is handled (see run_consults in the bot)."""
        if not self.can_consult(role) or not reason.strip():
            return
        queue = self.store.get("consult_queue", [])
        if any(q["role"] == role for q in queue):
            return
        queue.append({"role": role, "reason": reason.strip(), "key": key})
        self.store.set("consult_queue", queue)

    def take_consults(self, today: date) -> list[dict]:
        """The queued consults that may go ahead: one per coach per day, never twice for the same reason."""
        queue = self.store.get("consult_queue", [])
        self.store.delete("consult_queue")
        done = self.store.get("consults", {})
        out = []
        for q in queue:
            if not self.can_consult(q["role"]) or done.get(q["role"]) == today.isoformat():
                continue
            if q["key"] and q["key"] in self.store.get("consult_keys", []):
                continue
            out.append(q)
        return out

    async def consult(self, role: str, reason: str, today: date, key: str = "") -> str:
        """A coach gives short advice on one concrete question. Returns the advice for the athlete."""
        r = roles.ROLES[role]
        pack = await build_pack(self.iv, self.store, today, detail_days=7, trend_days=28)
        task = prompts.CONSULT_TASK.format(title=r.title, task=r.task, reason=reason, language=self.language,
                                           pack=pack_json(pack), chat=self.recent_chat_text())
        advice = (await self.llm.text(self.system(), [{"role": "user", "content": task}], effort="medium",
                                      max_tokens=3000)).strip()
        self.record_consult(role, reason, advice, today, key)
        return advice

    def record_consult(self, role: str, reason: str, advice: str, today: date, key: str = "") -> None:
        done = self.store.get("consults", {})
        done[role] = today.isoformat()
        self.store.set("consults", done)
        if key:
            self.store.set("consult_keys", (self.store.get("consult_keys", []) + [key])[-50:])
        notes = self.store.get("consult_notes", [])
        notes.append({"date": today.isoformat(), "role": role, "reason": reason, "advice": advice})
        self.store.set("consult_notes", notes[-30:])

    def consult_notes_text(self, today: date) -> str:
        cutoff = (today - timedelta(days=14)).isoformat()
        notes = [n for n in self.store.get("consult_notes", []) if n["date"] >= cutoff][-6:]
        return "\n".join(f"- {n['date']} {roles.ROLES[n['role']].title if n['role'] in roles.ROLES else n['role']} "
                         f"(asked because: {n['reason']}): {n['advice']}" for n in notes) or "(none)"

    def consults_this_week(self, today: date) -> dict[str, int]:
        monday = (today - timedelta(days=today.weekday())).isoformat()
        out: dict[str, int] = {}
        for n in self.store.get("consult_notes", []):
            if n["date"] >= monday:
                out[n["role"]] = out.get(n["role"], 0) + 1
        return out

    SHORT_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    def _when(self, ts: float) -> str:
        t = datetime.fromtimestamp(ts or 0, self.now().tzinfo)
        return f"{self.SHORT_DAYS[t.weekday()]} {t:%d-%m %H:%M}"

    def transcript(self, hours: float = 24, limit: int = 20, since: float | None = None) -> str:
        """What was said lately, with day and time, for tasks that don't get the conversation itself (the morning
        check-in, the check-in after training, re-checking a planned question). So the coach knows what the athlete
        already told and doesn't ask it again."""
        start = since if since is not None else self.now().timestamp() - hours * 3600
        lines = [f"[{self._when(m['ts'])}] {'Athlete' if m['role'] == 'user' else 'Coach'}: {m['content']}"
                 for m in self.store.chat_since(start, limit)]
        return "\n".join(lines) or "(nothing)"

    def recent_chat_text(self) -> str:
        return "\n".join(f"[{self._when(m['ts'])}] {m['role']}: {m['content']}" for m in self.store.chat_since(0, 6)
                         if isinstance(m.get("content"), str)) or "(none)"

    def dated_chat(self, limit: int = 16) -> list[dict]:
        """The last messages as turns for the chat, with day and time on the athlete's side only (a stamp on the
        coach's own messages gets imitated). Without them 'tomorrow' in yesterday's message is read as from today."""
        out, day = [], ""
        for m in self.store.chat_since(0, limit):
            stamp = self._when(m["ts"])
            if m["role"] == "user":
                out.append({"role": "user", "content": f"[{stamp}] {m['content']}"})
            else:
                if stamp[:9] != day:
                    out.append({"role": "user", "content": f"[{stamp}] (the athlete said nothing; you wrote first)"})
                out.append({"role": m["role"], "content": m["content"]})
            day = stamp[:9]
        return out

    def guests(self, today: date) -> list[tuple[str, str]]:
        """Coaches on call who join this weekly meeting, with the reason. Fixed rules, no AI cost."""
        if not self.on_demand:
            return []
        out: list[tuple[str, str]] = []

        def add(role: str, reason: str) -> None:
            if role not in self.team and role in roles.ROLES and all(g[0] != role for g in out):
                out.append((role, reason))

        for e in self.store.log_entries(("active",)):
            if e["kind"] in self.CONSULT_ON_LOG:
                add(self.CONSULT_ON_LOG[e["kind"]], f"active in the logbook: {e['title']}")
        limit = (today + timedelta(days=self.GUEST_RACE_DAYS)).isoformat()
        for race in self.upcoming_races(today):
            if race["date"] <= limit and race.get("priority", "A") in ("A", "B"):
                days = (date.fromisoformat(race["date"]) - today).days
                add("nutrition", f"race in {days} days: {race['name']}")
        return out[:self.MAX_GUESTS]

    # --- weekly meeting --------------------------------------------------------
    async def _coach_report(self, role: str, pack_block: dict, analyst: str | None, initial: bool = False,
                            check: bool = False, guest: str = "", block: str = "") -> str:
        title, task = roles.ROLES[role].title, roles.ROLES[role].task
        content = [pack_block]
        if analyst:
            content.append({"type": "text", "text": f"Sports scientist report:\n{analyst}"})
        note = f"{prompts.FIRST_MEETING_NOTE}\n\n" if initial else f"{prompts.CHECK_NOTE}\n\n" if check else ""
        if guest:
            note += prompts.GUEST_NOTE.format(reason=guest) + "\n\n"
        if block:
            note += block + "\n\n"
        content.append({"type": "text", "text": f"{note}You are the {title}. {task}"})
        return await self.llm.text(self.system(), [{"role": "user", "content": content}], effort="medium", max_tokens=6000)

    async def hold_meeting(self, today: date, progress=None, initial: bool = False, wishes: str = "",
                           period: tuple[date, date] | None = None) -> int:
        """The weekly meeting: a review and the plan for the next window, or for `period` when the athlete asked for
        other days (e.g. "next week", "14 to 20 December"). `wishes`: what the athlete asked or agreed on for those
        days (e.g. a race week agreed in the chat); the head coach plans it as agreed."""
        if not initial:
            try:
                await self.write_week_diary(today)
            except Exception:
                log.warning("Writing the week in the training diary failed", exc_info=True)
        start, end = period or plan_window(today)
        long = is_long_plan(start, end)
        weeks = split_weeks(start, end) if long else []
        block = prompts.MULTI_WEEK_NOTE.format(weeks=len(weeks), start=start.isoformat(), end=end.isoformat()) if long else ""
        pack = await build_pack(self.iv, self.store, today, start, end, trend_days=63 if initial else 42)
        on_calendar = pack.get("already_on_calendar_in_plan_window", [])
        if self.coach_plans:
            # The coach's own earlier sessions for these days make way for the new plan: nothing to plan around.
            own = {w["event_id"] for w in self.store.db.execute(
                "SELECT * FROM workouts WHERE event_id IS NOT NULL AND date>=? AND date<=?",
                (start.isoformat(), end.isoformat())) if not self._still_fixed(w)}
            pack["already_on_calendar_in_plan_window"] = [e for e in on_calendar if str(e.get("id")) not in own]
        pj = pack_json(pack)
        # The data pack is identical for every coach, so cache it after the first call.
        pack_block = {"type": "text", "text": f"Data pack (JSON):\n{pj}", "cache_control": {"type": "ephemeral"}}

        minutes: dict[str, str] = {}
        analyst = None
        if "analyst" in self.team:
            if progress:
                await progress(self.t("📊 The sports scientist is going through your numbers…"))
            analyst = await self._coach_report("analyst", pack_block, None, initial, block=block)
            minutes["analyst"] = analyst

        others = [r for r in self.team if r != "analyst"]
        guests = dict(self.guests(today))
        if others or guests:
            if progress:
                await progress(self.t("🗣️ The rest of the team is giving their input…"))
                for role, reason in guests.items():
                    await progress(f"{roles.ROLES[role].emoji} " + self.t("Joining as a guest: {title}",
                                                                          title=self.t(roles.ROLES[role].title)))
            asked = others + list(guests)
            reports = await asyncio.gather(*(self._coach_report(r, pack_block, analyst, initial, guest=guests.get(r, ""),
                                                                block=block) for r in asked))
            minutes.update(zip(asked, reports))

        staff_txt = "\n\n".join(f"### {roles.ROLES[r].title}\n{t}" for r, t in minutes.items())
        facts = await self.safety_facts(today)
        due = self.test_due(start, end, facts)
        limits = "\n\n".join(x for x in [await self.limits_text(facts, start), self.test_request(due)] if x)
        ready = lambda ws: self.place_test(self._with_fixed(ws, start, end, on_calendar), due, facts)  # noqa: E731
        if long:
            result, workouts, again = await self._plan_block(weeks, pack_block, staff_txt, start, end, wishes, progress, limits)
            workouts, note, _ = await self.make_safe(ready(workouts), start, end, today, facts, again_with(again, ready))
            result["report"] = "\n\n".join(x for x in (result["report"], note) if x)
            plan_id = self.store.create_plan(start.isoformat(), end.isoformat(), result["report"], result["week_focus"],
                                             pj, minutes, workouts)
            self._remember(result["memory_notes"], today)
            return plan_id  # a plan for a block of weeks asked in the chat doesn't replace the weekend meeting either
        if progress:
            await progress(self.t("🧠 The head coach is putting the plan together…"))
        task = prompts.HEAD_COACH_TASK.format(
            start=start.isoformat(), start_day=start.strftime("%A"), end=end.isoformat(), end_day=end.strftime("%A"),
            syntax=self.syntax(), slots=self.slots(),
        )
        if initial:
            task = f"{prompts.FIRST_MEETING_NOTE}\n\n{task}\n\n{prompts.FIRST_REPORT_RULES}"
        task += "\n\n" + limits
        if wishes.strip():
            task += "\n\n" + prompts.ATHLETE_WISHES.format(wishes=wishes.strip())
        messages = [{"role": "user", "content": [pack_block, {"type": "text", "text": f"Staff reports:\n{staff_txt}\n\n{task}"}]}]
        result, workouts = await self._safe_answer(messages, start, end, today, facts, ready)
        plan_id = self.store.create_plan(start.isoformat(), end.isoformat(), result["report"], result["week_focus"],
                                         pj, minutes, workouts)
        self._remember(result["memory_notes"], today)
        if not period:  # a plan for later days asked in the chat doesn't replace this week's meeting
            self.store.record_meeting(week_key(today), plan_id)
        return plan_id

    async def _safe_answer(self, messages: list[dict], start: date, end: date, today: date, facts, ready,
                           max_tokens: int = 16000) -> tuple[dict, list[dict]]:
        """A plan from the head coach within the safety limits (see guard.py). When his first version goes over them he
        gets it back once. `ready`: makes his sessions the whole plan (fixed sessions, a test)."""
        result, workouts = await self._plan_answer(messages, start, end, max_tokens=max_tokens)
        if not workouts:
            return result, ready(workouts)
        redone = result

        async def again(wrong) -> list[dict]:
            nonlocal redone
            retry = messages + [{"role": "assistant", "content": json.dumps(result, ensure_ascii=False)},
                                {"role": "user", "content": prompts.SAFETY_RETRY.format(problems=self.problems_text(wrong))}]
            redone, ws = await self._plan_answer(retry, start, end, max_tokens=max_tokens)
            return ready(ws) if ws else []
        planned, note, second = await self.make_safe(ready(workouts), start, end, today, facts, again)
        if second and redone["report"].strip():
            result = redone
        result["report"] = "\n\n".join(x for x in (result["report"], note) if x)
        return result, planned

    async def _plan_block(self, weeks: list[tuple[date, date]], pack_block: dict, staff_txt: str, start: date, end: date,
                          wishes: str, progress=None, limits: str = "") -> tuple[dict, list[dict], object]:
        """A plan for several weeks: the head coach first outlines the whole block (what comes first, build-up and
        lighter weeks, festive days and races), then each week is written out from that outline, all weeks at the
        same time. One answer for the whole block would be too long to be reliable. Also returns the function that has
        the weeks with a safety problem written again."""
        if progress:
            await progress(self.t("🗓️ The head coach is outlining your {n} weeks…", n=len(weeks)))
        week_list = "\n".join(f"{i}. {a.isoformat()} ({a.strftime('%A')}) up to and including {b.isoformat()} "
                              f"({b.strftime('%A')})" for i, (a, b) in enumerate(weeks, 1))
        task = prompts.OUTLINE_TASK.format(
            weeks=len(weeks), start=start.isoformat(), start_day=start.strftime("%A"), end=end.isoformat(),
            end_day=end.strftime("%A"), week_list=week_list, slots=self.slots())
        if limits:
            task += "\n\n" + limits
        if wishes.strip():
            task += "\n\n" + prompts.ATHLETE_WISHES.format(wishes=wishes.strip())
        outline = await self.llm.json(
            self.system(), [{"role": "user", "content": [pack_block, {"type": "text", "text": f"Staff reports:\n{staff_txt}\n\n{task}"}]}],
            prompts.OUTLINE_SCHEMA, effort="high", max_tokens=12000)
        for key in ("report", "week_focus", "memory_notes"):
            if not isinstance(outline.get(key), str):
                outline[key] = "\n".join(map(str, outline[key])) if isinstance(outline.get(key), list) else ""
        listed = [w for w in outline.get("weeks") or [] if isinstance(w, dict)]
        outline_txt = json.dumps({"weeks": [{"week": i, **w} for i, w in enumerate(listed, 1)]}, ensure_ascii=False)

        if progress:
            await progress(self.t("✍️ Writing out the sessions week by week…"))

        async def one(number: int, a: date, b: date, wrong: str = "") -> tuple[dict, list[dict]]:
            week_task = prompts.WEEK_TASK.format(
                weeks=len(weeks), number=number, start=a.isoformat(), start_day=a.strftime("%A"), end=b.isoformat(),
                end_day=b.strftime("%A"), outline=outline_txt, slots=self.slots(), syntax=self.syntax())
            text = f"Staff reports:\n{staff_txt}\n\n{week_task}"
            if wrong:
                text += "\n\n" + prompts.SAFETY_WEEK.format(problems=wrong)
            if wishes.strip():
                text += "\n\n" + prompts.ATHLETE_WISHES.format(wishes=wishes.strip())
            return await self._plan_answer([{"role": "user", "content": [pack_block, {"type": "text", "text": text}]}], a, b)

        parts = await asyncio.gather(*(one(i, a, b) for i, (a, b) in enumerate(weeks, 1)))
        written = [ws for _, ws in parts]

        async def again(wrong) -> list[dict]:
            async def week(i: int, a: date, b: date) -> list[dict]:
                mine = [p for p in wrong if a.isoformat() <= p.day <= b.isoformat()
                        or p.session is None and monday(p.day) == monday(b.isoformat())]
                ws = (await one(i, a, b, self.problems_text(mine)))[1] if mine else []
                return ws or written[i - 1]
            return [w for ws in await asyncio.gather(*(week(i, a, b) for i, (a, b) in enumerate(weeks, 1))) for w in ws]
        return outline, sorted((w for ws in written for w in ws), key=lambda w: w["date"]), again

    async def hold_check(self, today: date, plan_id: int, progress=None, until: date | None = None) -> dict:
        """Mid-week check: the team looks at how the current plan is going. No new plan; at most a proposed change.
        `until`: with a plan for several weeks, the check looks at the days up to there (this week, or the coming one)."""
        plan = self.store.plan(plan_id)
        end = date.fromisoformat(plan["end_date"])
        start = plan["start_date"]
        if until and until < end:
            end, start = until, today.isoformat()
        pack = await build_pack(self.iv, self.store, today, today, end)
        pack_block = {"type": "text", "text": f"Data pack (JSON):\n{pack_json(pack)}", "cache_control": {"type": "ephemeral"}}
        # 1.3: the head coach does the check; a coach on call only joins when there's a reason.
        guests = dict(self.guests(today))
        if progress:
            await progress(self.t("🧠 The head coach is looking at how your week is going…"))
            for role in guests:
                await progress(f"{roles.ROLES[role].emoji} " + self.t("Joining as a guest: {title}",
                                                                      title=self.t(roles.ROLES[role].title)))
        reports = await asyncio.gather(*(self._coach_report(r, pack_block, None, check=True, guest=reason)
                                         for r, reason in guests.items()))
        minutes = dict(zip(guests, reports))
        remaining = "\n".join(f"- {self.day_label(w['date'])} {w['sport']} {w['name']} {w['duration_min']} min"
                               for w in self.store.workouts(plan_id)
                               if w["event_id"] and today.isoformat() <= w["date"] <= end.isoformat()) or "(none)"
        staff_txt = "\n\n".join(f"### {roles.ROLES[r].title}\n{t}" for r, t in minutes.items()) or "(none)"
        task = prompts.CHECK_TASK.format(start=start, end=end.isoformat(), remaining=remaining,
                                         follow_up_rules=prompts.FOLLOW_UP_RULES)
        if self.coach_plans:
            task += "\n\n" + prompts.CHECK_COACH_PLANS
        result = await self.llm.json(
            self.system(),
            [{"role": "user", "content": [pack_block, {"type": "text", "text": f"Staff reports:\n{staff_txt}\n\n{task}"}]}],
            prompts.CHECK_PLANS_SCHEMA if self.coach_plans else prompts.CHECK_SCHEMA, effort="high", max_tokens=6000)
        self._remember(result.get("memory_notes", ""), today)
        self.plan_follow_up(result.get("follow_up"))
        return {**result, "minutes": minutes}

    # --- follow-up questions the head coach plans himself ---------------------------
    FOLLOW_UP_HOURS = 4  # "later today"

    def plan_follow_up(self, follow_up: dict | None, now: datetime | None = None) -> None:
        """At most one open follow-up question; a new one replaces the old."""
        follow_up = follow_up if isinstance(follow_up, dict) else {}
        question, when = (follow_up.get("question") or "").strip(), follow_up.get("when")
        if not question or when not in ("later_today", "tomorrow"):
            return
        now = now or datetime.now().astimezone()
        self.store.set("follow_up", {"question": question, "when": when, "asked": now.timestamp(),
                                     "date": self.today().isoformat()})

    def follow_up_due(self, now: datetime) -> str | None:
        """The planned question, when it's time (later today: a few hours on; tomorrow: from the next day on)."""
        f = self.store.get("follow_up")
        if not f:
            return None
        if f["when"] == "later_today":
            due = now.timestamp() - float(f["asked"]) >= self.FOLLOW_UP_HOURS * 3600
        else:
            due = now.date().isoformat() > f["date"]
        if not due:
            return None
        if (now.date() - date.fromisoformat(f["date"])).days > 2:  # too old to still ask
            self.store.delete("follow_up")
            return None
        return f["question"]

    def drop_follow_up(self, follow_up: dict) -> bool:
        """Forgets a planned question; False when a newer one took its place meanwhile (that one stays)."""
        if (self.store.get("follow_up") or {}).get("asked") != follow_up["asked"]:
            return False
        self.store.delete("follow_up")
        return True

    async def recheck_follow_up(self, question: str, asked: float) -> str | None:
        """A planned question can be overtaken by what was said since (e.g. the check-in after the session already
        told how it went): then it's dropped or turned into what is really still open. And it was written hours or a
        day earlier, so it is always put in the words of now ("tomorrow morning" has become this morning).
        Empty: don't ask it. None: the AI couldn't be reached."""
        task = prompts.FOLLOW_UP_RECHECK_TASK.format(
            question=question, language=self.language, planned=self._when(asked),
            since=self.transcript(since=asked - 6 * 3600, limit=30))
        try:
            result = await self.llm.json(self.system(), [{"role": "user", "content": task}],
                                         prompts.FOLLOW_UP_RECHECK_SCHEMA, effort="medium", max_tokens=2000)
        except Exception:
            log.warning("Re-checking the follow-up question failed", exc_info=True)
            return None
        return (result.get("question") or "").strip()

    @staticmethod
    def _clean_workouts(workouts, start: date, end: date, dropped: list | None = None) -> list[dict]:
        """The usable workouts of an AI answer, within start..end. Not every model holds to the schema (a date with a
        time, "30" or "30 min" as duration, "Running" as sport, a missing field): that is repaired where it's clear.
        What can't be used is dropped, with the reason in `dropped`."""
        dropped = dropped if dropped is not None else []
        types = roles.workout_types()
        aliases = {"running": "Run", "run": "Run", "hardlopen": "Run", "cycling": "Ride", "bike": "Ride", "ride": "Ride",
                   "fietsen": "Ride", "swimming": "Swim", "swim": "Swim", "zwemmen": "Swim", "strength": "WeightTraining",
                   "kracht": "WeightTraining", "weighttraining": "WeightTraining", "virtualride": "VirtualRide"}
        ok = []
        for w in workouts if isinstance(workouts, list) else []:
            if not isinstance(w, dict):
                dropped.append(f"not an object: {str(w)[:60]}")
                continue
            w = dict(w)
            try:
                d = date.fromisoformat(str(w.get("date") or "").strip()[:10])
            except ValueError:
                log.warning("Dropping workout with bad date: %s", w)
                dropped.append(f"bad date {w.get('date')!r}")
                continue
            w["date"] = d.isoformat()
            try:
                minutes = int(float(re.match(r"\s*([\d.]+)", str(w.get("duration_minutes", w.get("duration_min", 0))))
                                    .group(1)))
            except (AttributeError, ValueError):
                minutes = 0
            w["duration_minutes"] = minutes
            sport = str(w.get("sport") or "").strip()
            w["sport"] = sport if sport in types else next(
                (t for t in types if t.lower() == sport.lower()), aliases.get(sport.lower().replace(" ", ""), "Workout"))
            for key in ("name", "purpose", "description", "optional_condition", "flexible_until"):
                w[key] = str(w.get(key) or "")
            w["optional"] = bool(w.get("optional"))
            if not w["name"]:
                w["name"] = w["sport"]
            if not start <= d <= end:
                dropped.append(f"{w['date']} {w['name']}: outside {start}..{end}")
                continue
            if minutes <= 0:
                dropped.append(f"{w['date']} {w['name']}: no duration")
                continue
            try:
                until = date.fromisoformat(w["flexible_until"][:10])
                w["flexible_until"] = min(until, end).isoformat() if until > d else ""
            except ValueError:
                w["flexible_until"] = ""
            if not w["optional"]:
                w["optional_condition"] = ""
            ok.append(match_duration(w))
        return sorted(ok, key=lambda w: w["date"])

    async def _plan_answer(self, messages: list[dict], start: date, end: date, effort: str = "high",
                           max_tokens: int = 16000) -> tuple[dict, list[dict]]:
        """Asks the head coach for a plan. When no session in it can be used (an empty list next to a report that
        describes a whole week, or dates outside the window), he is asked once more for just the sessions."""
        result = await self.llm.json(self.system(), messages, prompts.PLAN_SCHEMA, effort=effort, max_tokens=max_tokens)
        for key in ("report", "week_focus", "memory_notes"):
            if not isinstance(result.get(key), str):
                result[key] = "" if not isinstance(result.get(key), list) else "\n".join(map(str, result[key]))
        dropped: list = []
        workouts = self._clean_workouts(result.get("workouts"), start, end, dropped)
        if workouts:
            return result, workouts
        given = result.get("workouts")
        log.warning("The plan came without usable sessions (%s given; %s); asking once more",
                    len(given) if isinstance(given, list) else type(given).__name__, "; ".join(dropped) or "none")
        retry = messages + [
            {"role": "assistant", "content": json.dumps(result, ensure_ascii=False)},
            {"role": "user", "content": prompts.EMPTY_PLAN_RETRY.format(
                start=start.isoformat(), end=end.isoformat(), problems="; ".join(dropped) or "the workouts list is empty")}]
        try:
            again = await self.llm.json(self.system(), retry, prompts.PLAN_SCHEMA, effort=effort, max_tokens=max_tokens)
        except Exception:
            log.warning("Asking again for the sessions failed", exc_info=True)
            return result, []
        workouts = self._clean_workouts(again.get("workouts"), start, end)
        if isinstance(again.get("report"), str) and again["report"].strip() and not result["report"].strip():
            result["report"] = again["report"]
        return result, workouts

    def window_label(self, w) -> str:
        """'Mon 30 Nov' or 'Mon 30 Nov – Tue 01 Dec' for a workout row or dict."""
        first = self.t.day(w["date"])
        until = w["flex_until"] if "flex_until" in w.keys() else w.get("flexible_until")
        return f"{first} – {self.t.day(until)}" if until else first

    def syntax(self) -> str:
        return prompts.WORKOUT_SYNTAX.format(target_rules=prompts.target_rules(self.targets))

    async def revise_plan(self, plan_id: int, feedback: str, today: date) -> tuple[int | None, str]:
        """Makes a new version of a plan (draft or already written). Days before today are left alone.
        Returns (new plan id, report); the id is None when the new version has nothing to go through: then the
        plan stays as it is, so a "new" plan can never empty the calendar."""
        old = self.store.plan(plan_id)
        start = max(date.fromisoformat(old["start_date"]), today)
        end = date.fromisoformat(old["end_date"])
        old_ws = [w for w in self.store.workouts(plan_id) if w["date"] >= start.isoformat()]
        previous = [
            {k: w[k] for k in ("date", "sport", "name", "duration_min", "purpose", "description")}
            | {"flexible_until": w["flex_until"] or "", "optional": bool(w["optional"]),
               "optional_condition": w["condition"] or "", "approved_by_athlete": bool(w["approved"])}
            for w in old_ws
        ]
        # Fresh data (thresholds may have changed). The old version's own calendar events will be replaced,
        # so they don't count as "already on the calendar".
        pack = await build_pack(self.iv, self.store, today, start, end)
        replaced = {w["event_id"] for w in old_ws if w["event_id"]}
        on_calendar = list(pack["already_on_calendar_in_plan_window"])  # fixed sessions are never replaced: they stay
        pack["already_on_calendar_in_plan_window"] = [
            e for e in pack["already_on_calendar_in_plan_window"] if str(e.get("id")) not in replaced]
        pj = pack_json(pack)
        task = prompts.REVISE_TASK.format(
            start=start.isoformat(), end=end.isoformat(), syntax=self.syntax(), slots=self.slots(),
            previous=json.dumps({"report": old["report"], "workouts": previous}, ensure_ascii=False),
            feedback=feedback,
        )
        facts = await self.safety_facts(today)
        due = self.test_due(start, end, facts)
        task += "\n\n" + "\n\n".join(x for x in [await self.limits_text(facts, start), self.test_request(due)] if x)
        content = [{"type": "text", "text": f"Data pack (JSON):\n{pj}"}, {"type": "text", "text": task}]
        # A block of weeks has twice the sessions to write: more room (the API doesn't allow much more without streaming).
        result, workouts = await self._safe_answer(
            [{"role": "user", "content": content}], start, end, today, facts,
            lambda ws: self.place_test(self._with_fixed(ws, start, end, on_calendar), due, facts),
            max_tokens=20000 if is_long_plan(start, end) else 16000)
        if not any(not w.get("fixed") for w in workouts) and any(not w["fixed"] for w in old_ws):
            log.warning("The revised plan has no sessions besides the fixed ones; keeping the current plan")
            return None, result["report"]
        new_id = self.store.create_plan(start.isoformat(), end.isoformat(), result["report"], result["week_focus"],
                                        pj, json.loads(old["minutes_json"] or "{}"), workouts)
        self._remember(result["memory_notes"], today)
        return new_id, result["report"]

    MOVE_LOOK_BACK, MOVE_LOOK_AHEAD = 7, 42  # days around the asked period in which a session moved by hand is found

    async def sync_calendar(self, first: date, last: date) -> None:
        """Follows the calendar in intervals.icu: forgets workouts whose event was removed by hand (so the coach doesn't
        ask about them, move them or put them back), and follows a session the athlete moved to another day (so it is
        neither 'missed' on its old day nor unknown on its new one)."""
        lo, hi = first - timedelta(days=self.MOVE_LOOK_BACK), last + timedelta(days=self.MOVE_LOOK_AHEAD)
        rows = self.store.db.execute(
            "SELECT id, event_id, date, flex_until FROM workouts WHERE event_id IS NOT NULL AND date>=? AND date<=?",
            (lo.isoformat(), hi.isoformat())).fetchall()
        if not rows:
            return
        try:
            events = await self.iv.events(lo.isoformat(), hi.isoformat())
        except Exception:
            log.warning("Could not read the calendar to check for removed sessions", exc_info=True)
            return
        day_of = {str(e.get("id")): (e.get("start_date_local") or "")[:10] for e in events}
        gone = [r["event_id"] for r in rows if r["event_id"] not in day_of
                and first.isoformat() <= r["date"] <= last.isoformat()]
        if len(gone) > 1 and not events:
            log.warning("The calendar came back empty; not reading that as %d deleted sessions", len(gone))
            gone = []
        for event_id in gone:  # no longer part of the plan either, or the coach keeps talking about it
            self._set_by_event(event_id, approved=0, review_state="skipped", event_id=None)
        for r in rows:
            moved_to = day_of.get(r["event_id"])
            if moved_to and moved_to != r["date"]:
                log.info("A session was moved by hand from %s to %s; following it", r["date"], moved_to)
                self.store.move_workout(r["id"], moved_to)
                if r["flex_until"] and r["flex_until"] <= moved_to:
                    self.store.db.execute("UPDATE workouts SET flex_until=NULL WHERE id=?", (r["id"],))
                    self.store.db.commit()

    def _old_versions(self, plan_id: int, today: date, day: str | None = None, sport: str | None = None) -> list:
        """Calendar workouts of earlier plans in this plan's days (from today on), optionally one day and sport."""
        plan = self.store.plan(plan_id)
        rows = self.store.db.execute(
            "SELECT * FROM workouts WHERE event_id IS NOT NULL AND plan_id<? AND date>=? AND date<=? ORDER BY date, id",
            (plan_id, max(plan["start_date"], today.isoformat()), plan["end_date"])).fetchall()
        group = lambda t: SPORT_GROUP.get(t or "", t)  # noqa: E731
        return [w for w in rows if (day is None or w["date"] == day) and (sport is None or group(w["sport"]) == group(sport))]

    def replaces_calendar(self, plan_id: int, today: date) -> bool:
        return bool(self.leftovers(plan_id, today))

    async def tidy_fixed(self, today: date) -> None:
        """Each fixed session once in the calendar, and as the athlete set it."""
        try:
            await self.dedupe_fixed(today)
            await self.sync_fixed(today)
        except Exception:
            log.warning("Tidying the fixed sessions in the calendar failed", exc_info=True)

    async def dedupe_fixed(self, today: date) -> int:
        """Up to 1.3.1 a fixed session could end up in the calendar twice on the same day. Keeps one; only events the
        bot itself wrote for a fixed session are touched, never anything the athlete put there."""
        rows = self._calendar_fixed(today)
        events: dict = {}
        for w in rows:  # one fixed session per day and sport
            events.setdefault((w["date"], SPORT_GROUP.get(w["sport"], w["sport"])), set()).add(w["event_id"])
        keep: dict = {}  # doubled event -> the one that stays
        for ids in events.values():
            first, *rest = sorted(ids, key=lambda i: (len(i), i))
            keep.update({e: first for e in rest})
        extra = list(keep)
        if not extra:
            return 0
        try:
            present = {str(e.get("id")) for e in await self.iv.events(today.isoformat(), rows[-1]["date"])}
        except Exception:
            log.warning("Could not read the calendar to remove doubled fixed sessions", exc_info=True)
            return 0
        removed = []
        for e in extra:
            if e not in present:
                continue
            try:
                await self.iv.delete_event(e)
                removed.append(e)
            except Exception:
                log.warning("Removing doubled fixed session %s failed", e, exc_info=True)
        for e in extra:
            if e in removed or e not in present:  # every plan row now points at the session that stays
                self.store.db.execute("UPDATE workouts SET event_id=? WHERE event_id=?", (keep[e], e))
        self.store.db.commit()
        if removed:
            log.info("Removed %s doubled fixed session(s) from the calendar", len(removed))
        return len(removed)

    def _still_fixed(self, w) -> bool:
        """A fixed session of an earlier plan that is still one of the athlete's fixed sessions: it stays."""
        return bool(w["fixed"]) and self._fixed_for(w) is not None

    def leftovers(self, plan_id: int, today: date) -> list:
        """Earlier-version workouts still on the calendar next to this plan's sessions. Fixed sessions aren't
        leftovers: a new plan doesn't add them again when they're already on the calendar."""
        return [w for w in self._old_versions(plan_id, today) if not self._still_fixed(w)]

    async def _remove(self, rows: list, plan_id: int, today: date) -> list[str]:
        errors = []
        if not rows:
            return errors
        done_today = await self.done_today(today)
        for w in rows:
            if w["date"] == today.isoformat() and SPORT_GROUP.get(w["sport"], w["sport"]) in done_today:
                continue  # already trained today: keep it as the record
            try:
                await self.iv.delete_event(w["event_id"])
            except Exception as e:
                if "404" not in str(e):  # already deleted by hand is fine
                    log.exception("Deleting old workout %s failed", w["id"])
                    errors.append(f"remove old {w['date']} {w['name']}: {e}")
                    continue
            self.store.mark_removed(w["id"], plan_id)
        for pid in {w["plan_id"] for w in rows}:
            still = self.store.db.execute("SELECT 1 FROM workouts WHERE plan_id=? AND event_id IS NOT NULL AND date>=? "
                                          "LIMIT 1", (pid, today.isoformat())).fetchone()
            if not still:
                self.store.set_plan_status(pid, "superseded")
        return errors

    async def replace_same_slot(self, plan_id: int, w, today: date) -> list[str]:
        """The athlete approved new session w: only the earlier version of that same session (same day, same sport)
        leaves the calendar. Nothing else is ever removed without the athlete asking."""
        rows = [o for o in self._old_versions(plan_id, today, w["date"], w["sport"]) if not self._still_fixed(o)]
        return await self._remove(rows, plan_id, today)

    async def done_today(self, today: date) -> set:
        """The sport groups the athlete already trained today (from intervals.icu)."""
        return {SPORT_GROUP.get(a.get("type", ""), a.get("type"))
                for a in await self.iv.activities(today.isoformat(), today.isoformat())}

    async def open_leftovers(self, plan_id: int, today: date) -> list:
        """The leftovers worth asking about: not today's session that's already done (e.g. the race run this
        afternoon). Removing those never happens anyway (see _remove), so offering them only confuses."""
        rows = self.leftovers(plan_id, today)
        if not any(w["date"] == today.isoformat() for w in rows):
            return rows
        done = await self.done_today(today)
        return [w for w in rows if not (w["date"] == today.isoformat() and SPORT_GROUP.get(w["sport"], w["sport"]) in done)]

    async def remove_leftovers(self, plan_id: int, today: date) -> list[str]:
        """Only when the athlete taps 'remove': the remaining earlier-version workouts in this plan's days."""
        return await self._remove(self.leftovers(plan_id, today), plan_id, today)

    async def restore_removed(self, today: date) -> tuple[int, list[str]]:
        """Puts back the workouts the bot took off the calendar (from today on) and takes the sessions that replaced
        them (same day and sport) off again. Plans being discussed are stopped."""
        group = lambda t: SPORT_GROUP.get(t or "", t)  # noqa: E731
        # Per day and sport only the most recently removed version comes back (not every older layer).
        latest: dict = {}
        for w in self.store.removed_workouts(today.isoformat()):
            key = (w["date"], group(w["sport"]))
            latest[key] = max(latest.get(key, 0), w["removed_by"])
        # ...and of that, only one plan version (the newest), so nothing comes back twice.
        newest: dict = {}
        for w in self.store.removed_workouts(today.isoformat()):
            key = (w["date"], group(w["sport"]))
            if w["removed_by"] == latest[key]:
                newest[key] = max(newest.get(key, 0), w["plan_id"])
        rows = []
        for w in self.store.removed_workouts(today.isoformat()):
            key = (w["date"], group(w["sport"]))
            if w["removed_by"] == latest[key] and w["plan_id"] == newest[key]:
                rows.append(w)
            else:
                self.store.update_workout(w["id"], removed_by=None)
        errors, restored = [], 0
        for w in rows:
            for n in self.store.db.execute(
                    "SELECT * FROM workouts WHERE plan_id=? AND event_id IS NOT NULL AND date=?",
                    (w["removed_by"], w["date"])).fetchall():
                if group(n["sport"]) != group(w["sport"]):
                    continue
                try:
                    await self.iv.delete_event(n["event_id"])
                except Exception as e:
                    if "404" not in str(e):
                        errors.append(f"remove {n['date']} {n['name']}: {e}")
                        continue
                self.store.update_workout(n["id"], event_id=None, approved=0, review_state="skipped")
            try:
                await self.write_workout(w)
            except Exception as e:
                log.exception("Restoring workout %s failed", w["id"])
                errors.append(f"{w['date']} {w['name']}: {e}")
                continue
            self.store.update_workout(w["id"], removed_by=None)
            self.store.set_plan_status(w["plan_id"], "written")
            restored += 1
        for pid in {w["removed_by"] for w in rows}:
            plan = self.store.plan(pid)
            if plan and plan["status"] == "draft":
                self.store.set_plan_status(pid, "discarded")
        return restored, errors

    def event_text(self, w) -> tuple[str, str]:
        """The name and the text of a session in the calendar."""
        head, name = [], w["name"]
        if w["flex_until"]:
            head.append(self.t("Flexible: any day {window}. If you don't do it that day, the coach moves it to the next day "
                               "of the window.", window=self.window_label(w)))
        if w["optional"]:
            name = f"{self.t('(optional)')} {name}"
            head.append(self.t("Optional: {cond}. You get a go/skip advice that morning.",
                               cond=w["condition"] or self.t("only if recovery allows")))
        return name, "\n".join(head + [w["purpose"], "", w["description"]])

    async def write_workout(self, w) -> None:
        name, desc = self.event_text(w)
        ev = await self.iv.create_workout_event(w["date"], w["sport"], name, desc, w["duration_min"])
        self.store.set_event_id(w["id"], str(ev.get("id", "?")))

    async def write_plan(self, plan_id: int, today: date) -> tuple[int, list[str]]:
        """Writes all approved workouts. Only the earlier version of each of those sessions is replaced."""
        errors, written = [], 0
        for w in self.store.workouts(plan_id):
            if not w["approved"] or w["event_id"]:
                continue
            try:
                if not w["fixed"]:
                    errors += await self.replace_same_slot(plan_id, w, today)
                await self.write_workout(w)
                written += 1
            except Exception as e:  # keep going; report per workout
                log.exception("Writing workout %s failed", w["id"])
                errors.append(f"{w['date']} {w['name']}: {e}")
        if not errors:
            self.store.set_plan_status(plan_id, "written")
        return written, errors

    # --- going through a plan one session at a time ------------------------------------
    def next_to_review(self, plan_id: int):
        for w in self.store.workouts(plan_id):
            if w["approved"] and not w["event_id"] and w["review_state"] != "skipped":
                return w
        return None

    def review_overview(self, plan_id: int, current_id: int) -> str:
        lines = []
        for w in self.store.workouts(plan_id):
            state = ("in calendar" if w["event_id"] else "skipped" if w["review_state"] == "skipped"
                     else "NOW DISCUSSING" if w["id"] == current_id else "still to discuss")
            lines.append(f"- {w['date']} {w['sport']} {w['name']} {w['duration_min']}min ({state})")
        return "\n".join(lines)

    async def review_turn(self, plan_id: int, workout_id: int, message: str, history: list[dict]) -> dict:
        w = self.store.workout(workout_id)
        plan = self.store.plan(plan_id)
        workout = {"date": w["date"], "sport": w["sport"], "name": w["name"], "duration_minutes": w["duration_min"],
                   "purpose": w["purpose"], "description": w["description"], "flexible_until": w["flex_until"] or "",
                   "optional": bool(w["optional"]), "optional_condition": w["condition"] or ""}
        hist = "\n".join(f"{h['role']}: {h['content']}" for h in history[-8:]) or "(nothing yet)"
        task = prompts.REVIEW_TASK.format(language=self.language, syntax=self.syntax(),
                                          overview=self.review_overview(plan_id, workout_id),
                                          workout=json.dumps(workout, ensure_ascii=False), history=hist)
        result = await self.llm.json(self.system(), [{"role": "user", "content": f"{task}\n\nAthlete: {message}"}],
                                     prompts.REVIEW_SCHEMA, effort="medium", max_tokens=6000)
        if result["action"] == "revise" and result.get("workout"):
            nw = self._clean_workouts([result["workout"]], date.fromisoformat(plan["start_date"]),
                                      date.fromisoformat(plan["end_date"]))
            if nw:
                n = nw[0]
                self.store.update_workout(workout_id, date=n["date"], sport=n["sport"], name=n["name"],
                                          duration_min=n["duration_minutes"], purpose=n["purpose"],
                                          description=n["description"], flex_until=n["flexible_until"] or None,
                                          optional=int(bool(n["optional"])), condition=n["optional_condition"] or None)
            else:
                result["action"] = "discuss"
        return result

    # --- day-to-day: flexible and optional sessions ---------------------------------
    async def roll_flexible(self, today: date) -> list[str]:
        """Moves flexible workouts that were not done yesterday to today, if their window allows."""
        await self.sync_calendar(today - timedelta(days=1), today)
        yesterday = (today - timedelta(days=1)).isoformat()
        rows = self.store.flexible_on(yesterday, today.isoformat())
        if not rows:
            return []
        group = lambda t: SPORT_GROUP.get(t or "", t)  # noqa: E731
        # Per sport: how many sessions were done yesterday vs. how many were on the calendar.
        done: dict[str, int] = {}
        for a in await self.iv.activities(yesterday, yesterday):
            done[group(a.get("type"))] = done.get(group(a.get("type")), 0) + 1
        planned: dict[str, int] = {}
        for w in self.store.scheduled_on(yesterday):
            planned[group(w["sport"])] = planned.get(group(w["sport"]), 0) + 1
        notes = []
        for w in rows:
            g = group(w["sport"])
            missed = planned.get(g, 0) - done.get(g, 0)
            if missed <= 0:
                continue
            planned[g] -= 1
            try:
                await self.iv.move_event(w["event_id"], today.isoformat())
            except Exception:
                log.exception("Moving workout %s failed", w["id"])
                continue
            self.store.move_workout(w["id"], today.isoformat())
            last = self.t(" (last day of its window)") if w["flex_until"] == today.isoformat() else ""
            notes.append(self.t("↪️ {name} ({min} min) moved to today{last}.", name=w["name"], min=w["duration_min"], last=last))
        return notes

    def other_sessions_today(self, today: date) -> list[dict]:
        """Today's planned sessions that aren't optional: the advice for an optional one has to fit around them."""
        return [{"name": w["name"], "sport": w["sport"], "duration_min": w["duration_min"]}
                for w in self.store.scheduled_on(today.isoformat()) if not w["optional"]]

    async def optional_advice(self, today: date, again: bool = False) -> list[str]:
        """Go/skip advice for today's optional sessions. again: only the ones already advised today, once more."""
        await self.sync_calendar(today, today)
        rows = self.store.optional_to_advise(today.isoformat())
        if again:
            rows = [w for w in self.store.scheduled_on(today.isoformat())
                    if w["optional"] and w["advised_on"] == today.isoformat()]
        if not rows:
            return []
        others = self.other_sessions_today(today)
        three = (today - timedelta(days=3)).isoformat()
        acts = await self.iv.activities(three, today.isoformat())
        checkins = self.store.checkins_since(three)
        data = {
            "wellness": summarize_wellness(await self.iv.wellness(three, today.isoformat())),
            "activities": [summarize_activity(a, checkins.get(str(a.get("id")))) for a in acts],
        }
        out = []
        for w in rows:
            workout = {"name": w["name"], "sport": w["sport"], "duration_min": w["duration_min"],
                       "purpose": w["purpose"], "condition": w["condition"]}
            task = prompts.OPTIONAL_CHECK_TASK.format(language=self.language, workout=json.dumps(workout, ensure_ascii=False),
                                                      others=json.dumps(others, ensure_ascii=False) if others
                                                      else self.t("none"),
                                                      data=json.dumps(data, ensure_ascii=False))
            result = await self.llm.json(self.system(), [{"role": "user", "content": task}],
                                         prompts.OPTIONAL_CHECK_SCHEMA, effort="low", max_tokens=3000)
            self.store.mark_advised(w["id"], today.isoformat())
            out.append(f"{self.t('Optional today')}: {w['name']} ({w['duration_min']} min)\n{result['message']}")
        if out and others:  # the planned sessions first, so the optional one isn't read as the day's only training
            plan = "\n".join(f"• {o['name']} ({o['duration_min']} min)" for o in others)
            out.insert(0, f"{self.t('Planned today')}:\n{plan}")
        return out

    # --- check-ins -------------------------------------------------------------
    async def activity_with_intervals(self, act_id: str) -> dict:
        """The activity with its interval blocks; without them when intervals.icu can't give those."""
        try:
            return await self.iv.activity(act_id, intervals=True)
        except TypeError:  # a client without interval support
            return await self.iv.activity(act_id)
        except Exception:
            log.warning("Could not load the intervals of %s; using the averages", act_id, exc_info=True)
            return await self.iv.activity(act_id)

    def planned_for(self, a: dict) -> list[dict]:
        """What was on the plan that day for this sport, so the coach can hold the intervals against the targets."""
        day = (a.get("start_date_local") or "")[:10]
        group = SPORT_GROUP.get(a.get("type") or "", a.get("type"))
        return [{k: v for k, v in {"name": w["name"], "duration_min": w["duration_min"], "description": w["description"],
                                   "purpose": dict(w).get("purpose")}.items() if v not in (None, "")}
                for w in self.store.scheduled_on(day) if SPORT_GROUP.get(w["sport"] or "", w["sport"]) == group]

    async def checkin_opener(self, act_id: str) -> str:
        """The coach's first message after a session: a view on it, held against the plan and what was said lately,
        with questions that fit. Empty when the AI can't be reached (the bot then asks the standard questions)."""
        try:
            a = await self.activity_with_intervals(act_id)
            session = summarize_activity(a)
            if session.get("notes"):
                session["notes"] = session["notes"].split(NOTE_MARKER)[0].strip() or None
            session["planned"] = self.planned_for(a) or "nothing of this sport was planned that day"
            day = (a.get("start_date_local") or self.today().isoformat())[:10]
            try:
                start = (date.fromisoformat(day) - timedelta(days=2)).isoformat()
                wellness = summarize_wellness(await self.iv.wellness(start, day))
            except Exception:
                log.warning("No wellness for the check-in opener", exc_info=True)
                wellness = []
            task = prompts.CHECKIN_OPENER_TASK.format(
                language=self.language, session=json.dumps(session, ensure_ascii=False),
                wellness=json.dumps(wellness, ensure_ascii=False) if wellness else "(none)",
                schedule=await self.schedule_text(self.today()),
                conversation=self.transcript(hours=30, limit=20))
            result = await self.llm.json(self.system(), [{"role": "user", "content": task}],
                                         prompts.CHECKIN_OPENER_SCHEMA, effort="low", max_tokens=2000)
            return (result.get("message") or "").strip()
        except Exception:
            log.warning("Could not write the check-in opener for %s; using the standard questions", act_id,
                        exc_info=True)
            return ""

    async def handle_checkin(self, act_id: str, message: str, is_followup: bool) -> tuple[str, bool]:
        """Returns (reply text, done). A change to the sessions ahead that the athlete asked for along the way is kept in
        `checkin_change` for the bot, which carries it out right after the reply."""
        row = self.store.activity(act_id)
        a = await self.activity_with_intervals(act_id)
        session = summarize_activity(a)
        if session.get("notes"):
            session["notes"] = session["notes"].split(NOTE_MARKER)[0].strip() or None
        if planned := self.planned_for(a):
            session["planned"] = planned
        if not is_followup:
            similar = await self.similar_sessions(a, planned)
            if similar:
                session["earlier_similar"] = similar
        earlier = row["checkin_json"] or "(nothing yet)"
        if is_followup and row["followup_question"]:
            earlier += f"\nCoach asked: {row['followup_question']}"
        task = prompts.CHECKIN_TASK.format(
            session=json.dumps(session, ensure_ascii=False), earlier=earlier, language=self.language,
            followup_rule="You already asked a follow-up, so this must be empty." if is_followup else "",
            log_rules=prompts.LOG_RULES, conversation=self.transcript(hours=24, limit=16),
            schedule=await self.schedule_text(self.today()) + await self.missed_text(self.today()),
            change_rule=prompts.CHECKIN_CHANGE_NOW if self.coach_plans else prompts.CHECKIN_CHANGE_APPROVE,
        )
        result = await self._with_reply(
            self.system(),
            [{"role": "user", "content": f"{task}\n\nAthlete's message:\n{message}"}],
            prompts.CHECKIN_SCHEMA, effort="low", max_tokens=8000,
        )
        change = result.pop("change_request", "")
        self.store.set("checkin_change", change.strip() if isinstance(change, str) else "")
        if is_followup and row["checkin_json"]:
            merged = json.loads(row["checkin_json"])
            for k, v in result.items():
                if v in (None, "") or k in ("reply", "follow_up_question", "log", "comparison", "profile_note"):
                    continue
                # the coach's view is rewritten as a whole; the athlete's answers are added to
                merged[k] = v if k in ("coach_view", "carbs_g", "fluid_ml") else merge_field(merged.get(k), v)
            result = {**merged, "reply": result["reply"], "follow_up_question": "", "log": result.get("log") or [],
                      "profile_note": result.get("profile_note") or "",
                      "comparison": ""}

        comparison = (result.pop("comparison", None) or "").strip()
        if comparison and not self.store.diary_has(f"cmp:{act_id}"):
            self.store.add_diary((a.get("start_date_local") or self.today().isoformat())[:10], "comparison",
                                 a.get("name") or a.get("type") or "", comparison, f"cmp:{act_id}", "check-in")
        followup = "" if is_followup else (result.get("follow_up_question") or "").strip()
        if followup and not self._asks(result["reply"], followup):
            result["reply"] = f"{result['reply'].rstrip()}\n\n{followup}"  # otherwise we'd wait for an answer to nothing
        self.add_profile_note(result.pop("profile_note", ""), self.today(), "check-in")
        logged = self.apply_log(result.pop("log", None) or [], self.today(), "check-in")
        if logged:
            result["reply"] += "\n\n" + self.log_confirmation(logged)
        stored = {k: dedupe_parts(v) if isinstance(v, str) else v for k, v in result.items()
                  if k not in ("reply", "follow_up_question") and v not in (None, "")}
        done = not followup
        self.store.set_activity_state(act_id, "done" if done else "followup",
                                      checkin_json=json.dumps(stored, ensure_ascii=False), followup_question=followup)
        # The head coach should know what was said in the check-in (and not ask "how did it go?" later).
        self.store.add_chat("user", message)
        self.store.add_chat("assistant", result["reply"])
        if done:
            await self._write_note(a, stored)
        return result["reply"], done

    @staticmethod
    def _asks(reply: str, question: str) -> bool:
        """Whether the reply already holds the follow-up question (literally, or it ends with a question)."""
        norm = lambda t: " ".join(re.findall(r"\w+", (t or "").lower()))  # noqa: E731
        return norm(question) in norm(reply) or "?" in reply.strip()[-15:]

    async def close_checkin(self, row) -> None:
        """A check-in nobody answered for a long time closes: after a follow-up question what the athlete already said
        still goes into the coach log; otherwise it's skipped."""
        if row["state"] != "followup" or not row["checkin_json"]:
            self.store.set_activity_state(row["id"], "skipped")
            return
        self.store.set_activity_state(row["id"], "done")
        try:
            await self._write_note(await self.iv.activity(row["id"]), json.loads(row["checkin_json"]))
        except Exception:
            log.warning("Could not write the coach log of %s", row["id"], exc_info=True)

    async def _write_note(self, a: dict, checkin: dict) -> None:
        if not self.write_notes:
            return
        labels = {k: self.t(v) for k, v in {
            "how_it_went": "How it went", "pre_session_food": "Before", "fuel_during": "Fuel", "carbs_g": "Carbs (g)",
            "fluid_ml": "Fluid (ml)", "body_issues": "Body", "context": "Context", "coach_view": "Coach",
            "comparison": "Compared with before"}.items()}
        row = self.store.db.execute("SELECT text FROM diary WHERE key=?", (f"cmp:{a.get('id')}",)).fetchone()
        checkin = {**checkin, "comparison": row["text"]} if row else checkin  # it lives in the diary
        lines = [f"{labels[k]}: {checkin[k]}" for k in labels if checkin.get(k) not in (None, "")]
        if not lines:
            return
        existing = (a.get("description") or "").split(NOTE_MARKER)[0].rstrip()
        desc = (existing + "\n\n" if existing else "") + NOTE_MARKER + "\n" + "\n".join(lines)
        try:
            await self.iv.update_activity(str(a["id"]), {"description": desc})
        except Exception:
            log.exception("Could not write note to activity %s", a.get("id"))

    async def repair_checkin_logs(self, days: int = 90) -> int:
        """Once after the update to 1.4.10: check-in answers that were saved twice ("A; A") are saved once, and the
        coach log in intervals.icu is written again. Returns how many sessions were repaired."""
        since = (self.today() - timedelta(days=days)).isoformat()
        rows = self.store.db.execute("SELECT id, checkin_json FROM activities WHERE checkin_json IS NOT NULL "
                                     "AND start_local >= ?", (since,)).fetchall()
        repaired = 0
        for r in rows:
            try:
                old = json.loads(r["checkin_json"] or "{}")
            except ValueError:
                continue
            new = {k: dedupe_parts(v) if isinstance(v, str) else v for k, v in old.items()}
            if new == old:
                continue
            self.store.db.execute("UPDATE activities SET checkin_json=? WHERE id=?",
                                  (json.dumps(new, ensure_ascii=False), r["id"]))
            self.store.db.commit()
            repaired += 1
            try:
                await self._write_note(await self.iv.activity(r["id"]), new)
            except Exception:
                log.warning("Could not write the repaired coach log of %s", r["id"], exc_info=True)
        return repaired

    # --- intake ------------------------------------------------------------------
    def intake_active(self) -> bool:
        return bool(self.store.get("intake_active"))

    async def start_intake(self, today: date, connected: bool = True) -> str:
        self.store.set("intake_history", [])
        self.store.set("intake_active", True)
        self.store.delete("team_proposal")
        if connected:
            await self.load_intake_overview(today)
            first = ("(The athlete just connected. Start the intake: introduce yourself as the head coach in one or two "
                     "sentences, mention briefly what you noticed in their data, and ask your first questions.)")
        else:
            self.store.set("intake_overview", NOT_CONNECTED)
            first = ("(A new athlete. intervals.icu isn't connected yet, so you have no training data. Start the intake: "
                     "introduce yourself as the head coach in one or two sentences and ask your first questions.)")
        return await self.intake_turn(first)

    async def load_intake_overview(self, today: date) -> None:
        overview = await history_overview(self.iv, today)
        self.store.set("intake_overview", pack_json(overview))

    async def intake_turn(self, message: str) -> str:
        """One exchange of the intake. Returns the reply; ends the intake when the coach has enough."""
        history = self.store.get("intake_history", [])
        system = self.system() + "\n\n" + prompts.INTAKE_TASK.format(
            language=self.language,
            profile=self.store.get("profile") or "(empty)",
            overview=self.store.get("intake_overview") or "{}",
            fixed=self.fixed_text(),
            headings=prompts.PROFILE_HEADINGS,
            smart=prompts.SMART_RULES,
            sports=", ".join(roles.SPORTS),
            roles="\n".join(f"  - {r}: {roles.ROLES[r].title} ({roles.ROLES[r].focus})" for r in roles.FIXED_ROLES),
        )
        messages = history + [{"role": "user", "content": message}]
        result = await self.llm.json(system, messages, prompts.INTAKE_SCHEMA, effort="medium", max_tokens=6000)
        history = messages + [{"role": "assistant", "content": result["reply"]}]
        if result["done"] and result["profile"].strip():
            self.store.set_profile(self.after_intake_profile(result["profile"].strip()), "intake")
            self._store_fixed(result.get("fixed_sessions") or [])
            self.store_races(result.get("races") or [])
            await self.add_goals(result.get("goals") or [], self.today())
            self.store_team_proposal(result)
            self.store.set("intake_active", False)
            asyncio.create_task(self._check_after_intake())
            self.store.delete("intake_history")
        else:
            self.store.set("intake_history", history)
        return result["reply"]

    # --- team proposal -------------------------------------------------------------
    def store_team_proposal(self, result: dict) -> dict | None:
        """The head coach's proposal for the fixed staff and the guidance, waiting for the athlete's ✅."""
        team, reasons = [], {}
        for item in result.get("team_proposal") or []:
            role = item.get("role")
            if role in roles.FIXED_ROLES and role not in team:
                team.append(role)
                reasons[role] = (item.get("reason") or "").strip()
        if not team:
            self.store.delete("team_proposal")
            return None
        proposal = {"team": roles.clean_team(team), "reasons": reasons,
                    "guidance": result.get("guidance") if result.get("guidance") in GUIDANCE else "normal",
                    "sports": [x for x in result.get("sports") or [] if x in roles.SPORTS],
                    "date": self.today().isoformat()}
        self.store.set("team_proposal", proposal)
        return proposal

    async def propose_team(self, today: date, feedback: str = "", previous: dict | None = None) -> dict | None:
        """/team: the head coach proposes a fixed staff from the profile (for athletes who had their intake earlier).
        With feedback, the athlete asked to change an earlier proposal."""
        task = prompts.TEAM_TASK.format(
            language=self.language, profile=self.store.get("profile") or "(empty)", log=self.log_text(today),
            current=", ".join(self.team), sports=", ".join(roles.SPORTS),
            roles="\n".join(f"  - {r}: {roles.ROLES[r].title} ({roles.ROLES[r].focus})" for r in roles.FIXED_ROLES))
        if feedback:
            task += prompts.TEAM_FEEDBACK.format(
                previous=", ".join((previous or {}).get("team") or []) or "(none)",
                guidance=(previous or {}).get("guidance") or "normal", feedback=feedback)
        result = await self.llm.json(self.system(), [{"role": "user", "content": task}], prompts.TEAM_SCHEMA,
                                     effort="medium", max_tokens=3000)
        return self.store_team_proposal(result)

    # --- chat & profile ----------------------------------------------------------
    async def _with_reply(self, system: str, messages: list[dict], schema: dict, **kw) -> dict:
        """An answer that has something to say to the athlete. Not every provider holds to the schema: without a reply it's
        asked once more, before the athlete gets an error."""
        for attempt in (1, 2):
            result = await self.llm.json(system, messages, schema, **kw)
            if isinstance(result.get("reply"), str) and result["reply"].strip():
                return result
            log.warning("The answer had no reply in it (attempt %s; fields: %s)", attempt, ", ".join(map(str, result)))
        raise LLMError(INCOMPLETE)

    async def chat(self, message: str, today: date) -> dict:
        """Returns {reply, change_request, profile_note}."""
        pack = await build_pack(self.iv, self.store, today, detail_days=7, trend_days=28)
        plans = self.store.active_plans(today.isoformat())
        plan_txt = "\n".join([await self.schedule_text(today, detail=True) + await self.missed_text(today)]
                             + [f"\nFocus of {p['start_date']}..{p['end_date']}: {p['week_focus']}" for p in plans
                                if p["status"] == "written"]
                             + [f"\n{prompts.SCHEDULE_DRAFT}\n{self.plan_text(p)}" for p in plans if p["status"] == "draft"])
        gaps = ""
        try:
            missing = await self.refresh_gaps()  # only asks the AI when the profile changed
        except Exception:
            log.warning("Checking the profile for missing topics failed", exc_info=True)
            missing = self.profile_gaps()
        if missing:
            due = self.gap_due(today)
            gaps = ("Things the staff doesn't know yet about the athlete (health first):\n"
                    + "\n".join(f"- {t}: {prompts.PROFILE_TOPICS[t]}" for t in missing) + "\n"
                    + ("You may ask about ONE of them when it fits naturally and the athlete isn't busy with something "
                       "else; then set asked_about to its id." if due else
                       "Don't bring these up yourself now (you asked something recently).")
                    + "\nIf the athlete asks what you still want to know (e.g. after an update), tell them briefly "
                      "and ask about up to three of them, health first, and set asked_about to the first.\n"
                    + ("For parq, explain they are 7 standard health questions and list them numbered; they can answer "
                       "'all no' or with the numbers that are yes:\n" + prompts.PARQ + "\n" if "parq" in missing else ""))
        consult_roles = ", ".join(f"{r} ({roles.ROLES[r].title})" for r in self.on_call()) or \
            "none (all coaches are on the fixed staff, or the athlete turned this off; answer for the team yourself)"
        reflection = ""
        open_r = self.open_reflection(today)
        if open_r:
            reflection = prompts.OPEN_REFLECTION.format(**open_r)
        system = self.system() + "\n\n" + prompts.CHAT_TASK.format(pack=pack_json(pack), plan=plan_txt, gaps=gaps,
                                                                    reflection=reflection, language=self.language,
                                                                    fixed=self.fixed_text(),
                                                                    log_rules=prompts.LOG_RULES,
                                                                    consult_roles=consult_roles,
                                                                    follow_up_rules=prompts.FOLLOW_UP_RULES)
        if self.coach_plans:
            system += "\n\n" + prompts.CHAT_COACH_PLANS
        stamp = self._when(self.now().timestamp())
        messages = self._conversation(self.dated_chat() + [{"role": "user", "content": f"[{stamp}] {message}"}])
        result = await self._with_reply(system, messages, prompts.CHAT_SCHEMA, effort="medium", max_tokens=8000)
        # Not every provider holds to the schema strictly: fill in what's missing so nothing below trips over it.
        for key, default in (("change_request", ""), ("plan_start", ""), ("plan_end", ""),
                             ("fixed_change", ""), ("team_note", ""),
                             ("profile_note", ""), ("diary_note", ""), ("new_goal", ""), ("asked_about", "")):
            if not isinstance(result.get(key), str):
                result[key] = default
        for key in ("goal_progress", "log"):
            if not isinstance(result.get(key), list):
                result[key] = []
        if not isinstance(result.get("consult"), dict):
            result["consult"] = {}
        result["reply"] = re.sub(r"^\s*\[\w{2,3} \d\d-\d\d \d\d:\d\d\]\s*", "", result["reply"])
        if not result["reply"].strip():
            raise LLMError(INCOMPLETE)
        self.store.add_chat("user", message)
        self.store.add_chat("assistant", result["reply"])
        self.add_team_note(result.get("team_note", ""), today)
        result["saved_progress"] = self.record_progress(result.get("goal_progress") or [], today)
        result["log_saved"] = self.apply_log(result.get("log") or [], today, "chat")
        self.plan_follow_up(result.get("follow_up"))
        c = result.get("consult") or {}
        if c.get("role"):
            self.queue_consult(c["role"], c.get("reason") or message)
        if result.get("asked_about"):
            self.mark_gap_asked(result["asked_about"], today)
        self.save_diary_note(result.get("diary_note") or "", today, open_r)
        # Putting it under the right heading (a full rewrite of the profile, which costs as much as a chat answer) waits
        # for the morning round instead of happening after every note.
        self.add_profile_note(result["profile_note"], today)
        return result

    @staticmethod
    def _conversation(history: list[dict]) -> list[dict]:
        """Starts with a user turn and merges consecutive turns of the same role (e.g. a coach opener after a reply)."""
        out: list[dict] = []
        for m in history:
            if out and out[-1]["role"] == m["role"]:
                out[-1] = {"role": m["role"], "content": out[-1]["content"] + "\n\n" + m["content"]}
            else:
                out.append(dict(m))
        if out and out[0]["role"] != "user":
            out.insert(0, {"role": "user", "content": "(earlier conversation)"})
        return out

    def plan_text(self, plan) -> str:
        status = {"draft": "waiting for the athlete's approval", "written": "in the calendar"}.get(plan["status"],
                                                                                                    plan["status"])
        ws = [f"{self.day_label(w['date'])} {w['sport']} {w['name']} {w['duration_min']}min{' (fixed)' if w['fixed'] else ''}: "
              f"{' | '.join(w['description'].split(chr(10)))}" for w in self.store.plan_sessions(plan)]
        return f"Plan {plan['start_date']}..{plan['end_date']} ({status}), focus: {plan['week_focus']}\n" + "\n".join(ws)

    async def wellbeing_opener(self, today: date, below: str = "") -> str:
        """The morning question. A question the head coach planned earlier for now is asked in it, instead of in a
        message of its own. `below`: the morning advice this comes right under, in the same message."""
        pack = await build_pack(self.iv, self.store, today, detail_days=4, trend_days=14)
        data = {k: pack.get(k) for k in ("today", "weekday", "activities_last_14_days", "wellness_last_14_days",
                                         "already_on_calendar_in_plan_window")}
        plan_txt = await self.schedule_text(today, back=2)
        await self._refresh_gaps_quietly()  # the question of this morning doesn't depend on it
        gap, topic, profile_question = "", None, None
        planned = self.store.get("follow_up") if self.follow_up_due(self.now()) else None
        entry = None if planned else self.log_followup_due(today)
        if planned:
            gap = prompts.PLANNED_QUESTION.format(question=planned["question"], planned=self._when(planned["asked"]))
        elif entry:
            gap = prompts.LOG_FOLLOWUP.format(title=entry["title"], details=entry["details"],
                                              since=entry.get("last_news") or entry["start_date"])
        elif self.store.get("profile_question"):
            profile_question = self.store.get("profile_question")
            gap = prompts.PROFILE_CHECK.format(question=profile_question)
        else:
            topic = self.gap_due(today)
        if topic:
            gap = prompts.GAP_QUESTION_PARQ if topic == "parq" else \
                prompts.GAP_QUESTION.format(topic=prompts.PROFILE_TOPICS[topic])
        if below:
            gap += prompts.BELOW_ADVICE
        task = prompts.WELLBEING_TASK.format(language=self.language, data=json.dumps(data, ensure_ascii=False),
                                             plan=plan_txt, gap=gap,
                                             conversation=self.transcript(hours=36, limit=20))
        text = await self.llm.text(self.system(), [{"role": "user", "content": task}], effort="low", max_tokens=2000)
        # Only now it counts as asked: when the AI can't be reached the question isn't lost.
        if planned:
            self.drop_follow_up(planned)
        elif entry:
            self.store.set("log_followup", {**(self.store.get("log_followup") or {}), str(entry["id"]): today.isoformat()})
        elif profile_question:
            self.store.delete("profile_question")
        elif topic:
            self.mark_gap_asked(topic, today)
        self.store.add_chat("assistant", text)
        return text

    # --- what the staff doesn't know yet --------------------------------------------
    GAP_PAUSE_DAYS = 3  # at most one profile question every few days
    GAP_REPEAT_DAYS = 14  # don't ask about the same topic again within two weeks

    def profile_gaps(self) -> list[str]:
        """Missing topics, health first (the order of PROFILE_TOPICS)."""
        missing = set((self.store.get("profile_gaps") or {}).get("missing") or [])
        return [t for t in prompts.PROFILE_TOPICS if t in missing]

    async def refresh_gaps(self) -> list[str]:
        """Checks the profile against the topics a coach needs. Only runs when the profile or notes changed."""
        profile = self.store.get("profile")
        if not profile:
            return []
        notes = self.team_notes_text()
        topics = "\n".join(f"- {k}: {v}" for k, v in prompts.PROFILE_TOPICS.items())
        logbook, basics = self.log_text(self.today()), self.basics_text() or "(nothing)"
        key = hashlib.sha256("\n".join((profile, notes, topics, logbook, basics)).encode()).hexdigest()
        cached = self.store.get("profile_gaps") or {}
        if cached.get("key") == key:
            return self.profile_gaps()
        task = prompts.GAPS_TASK.format(topics=topics, profile=profile, notes=notes, log=logbook, basics=basics)
        result = await self.llm.json("You check an athlete profile for a coaching staff.",
                                     [{"role": "user", "content": task}], prompts.GAPS_SCHEMA, effort="low",
                                     max_tokens=1000)
        missing = result.get("missing") if isinstance(result.get("missing"), list) else []
        self.store.set("profile_gaps", {"key": key, "missing": [t for t in missing if t in prompts.PROFILE_TOPICS],
                                        "hold": self._checked_hold(result.get("medical_hold"), profile)})
        return self.profile_gaps()

    def log_confirmation(self, saved: list[dict]) -> str:
        parts = []
        for x in saved:
            label = {"new": self.t("new"), "update": self.t("updated"), "resolve": self.t("resolved")}[x["action"]]
            parts.append(f"{x['title']} ({label})")
        return "📓 " + self.t("In your logbook: {items}", items="; ".join(parts))

    async def _tidy_profile(self) -> None:
        """Moves notes added at the end of the profile under the right headings, then checks what's still missing.
        The note is saved first, so nothing is lost if this fails."""
        try:
            await self.review_profile(self.today())
        except Exception:
            log.warning("Tidying the profile failed; the notes stay at the end", exc_info=True)
        await self._refresh_gaps_quietly()

    PROFILE_REVIEW_DAYS = 7

    async def review_profile(self, today: date, force: bool = True) -> list[str]:
        """Keeps the profile current: new notes under their heading, corrections replace the old line, and what is
        over (a resolved illness, a done request) goes. Every earlier version is kept (profile_history), so nothing is
        lost. Without force it only runs when something was resolved or a week has passed. Returns what was removed."""
        before = self.store.get("profile") or ""
        if not before:
            return []
        last = self.store.get("profile_reviewed") or ""
        if not force and not self.store.get("profile_review_due") \
                and last > (today - timedelta(days=self.PROFILE_REVIEW_DAYS)).isoformat():
            return []
        task = prompts.PROFILE_TIDY_TASK.format(
            today=today.isoformat(), language=self.language, headings=prompts.PROFILE_HEADINGS,
            rules=prompts.PROFILE_RULES, profile=before, log=self.log_text(today), races=self.races_text(today),
            goals=self.goals_text(today))
        result = await self.llm.json("You maintain an athlete profile for a coaching staff.",
                                     [{"role": "user", "content": task}], prompts.PROFILE_TIDY_SCHEMA, effort="low",
                                     max_tokens=6000)
        tidy = (result.get("profile") or "").strip()
        self.store.set("profile_reviewed", today.isoformat())
        self.store.delete("profile_review_due")
        if self.store.get("profile") != before:
            log.info("The profile changed meanwhile; tidying again with the next note")
            return []
        if len(tidy) < 0.6 * len(before):
            log.warning("The tidied profile was much shorter; keeping it as it was")
            return []
        removed = [str(r).strip() for r in result.get("removed") or [] if str(r).strip()]
        corrections = [x for x in before.split("\n") if "(noted" in x and "orrecti" in x]
        lost = self.lost_lines(before.replace(OLDER, ""), tidy, removed + corrections)
        if lost:
            log.info("Kept %d line(s) that tidying the profile dropped without a word", len(lost))
            tidy += "\n" + "\n".join(f"- {x}" for x in lost)
        self.store.set_profile(tidy, "tidy: " + "; ".join(removed) if removed else "tidy")
        question = (result.get("question") or "").strip()
        asked = self.store.get("profile_questions_asked", [])
        if question and question not in asked:
            self.store.set("profile_question", question)
            self.store.set("profile_questions_asked", (asked + [question])[-30:])
        return removed

    async def _check_after_intake(self) -> None:
        """What the athlete told in the intake and the coach left out of the profile, and then what's still missing."""
        try:
            await self.complete_profile(self.today(), force=True)
        except Exception:
            log.warning("Reading back the intake failed; tried again in the morning round", exc_info=True)
        await self._refresh_gaps_quietly()

    async def _refresh_gaps_quietly(self) -> None:
        try:
            await self.refresh_gaps()
        except Exception:
            log.warning("Checking the profile for missing topics failed", exc_info=True)

    def gap_due(self, today: date) -> str | None:
        """The topic to ask about now, or None (nothing missing, or asked something recently)."""
        asked = self.store.get("gap_asked") or {}
        if asked and max(asked.values()) > (today - timedelta(days=self.GAP_PAUSE_DAYS)).isoformat():
            return None
        recent = (today - timedelta(days=self.GAP_REPEAT_DAYS)).isoformat()
        return next((t for t in self.profile_gaps() if asked.get(t, "") <= recent), None)

    def mark_gap_asked(self, topic: str, today: date) -> None:
        if topic in prompts.PROFILE_TOPICS:
            self.store.set("gap_asked", {**(self.store.get("gap_asked") or {}), topic: today.isoformat()})
