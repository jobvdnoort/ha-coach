"""1.6: the coach plans. The season plan (the road to the next goal, in phases), and adjusting the sessions in the
calendar when circumstances or progress ask for it, session by session instead of a whole new plan."""

import json
import logging
import time
from datetime import date, timedelta

import httpx

from . import prompts
from .datapack import SPORT_GROUP, build_pack, coach_event_ids, event_days, pack_json

log = logging.getLogger(__name__)

SPORT_EMOJI = {"Swim": "🏊", "OpenWaterSwim": "🏊", "Ride": "🚴", "VirtualRide": "🚴", "GravelRide": "🚴",
               "MountainBikeRide": "🚵", "Run": "🏃", "TrailRun": "🏃", "WeightTraining": "🏋️"}


class SeasonMixin:
    """Part of Staff."""

    coach_plans = False  # set by the bot: the coach writes and changes the calendar himself

    # --- the season plan -----------------------------------------------------------------
    SEASON_MAX_DAYS = 371  # a goal further away is planned up to here first
    SEASON_OPEN_WEEKS = 12  # without a goal with a date: a block of this many weeks

    def season_goal(self, today: date) -> dict:
        """What the season works towards: the next A race, else the next B race, else a goal with a date, else a period
        of twelve weeks for the first goal without one."""
        races = self.upcoming_races(today)
        race = next((r for p in ("A", "B") for r in races if r.get("priority", "A") == p and r["date"] > today.isoformat()),
                    None)
        if race:
            return {"kind": "race", "name": race["name"], "date": race["date"], "target": race.get("goal") or ""}
        dated = []
        for g in self.active_goals():
            day = (g.get("target_date") or "")[:10]
            try:
                if date.fromisoformat(day) > today:
                    dated.append((day, g))
            except ValueError:
                continue
        if dated:
            day, g = min(dated, key=lambda x: x[0])
            return {"kind": "goal", "name": g["title"], "date": day, "target": g.get("target") or ""}
        goals = self.active_goals()
        return {"kind": "open", "name": goals[0]["title"] if goals else self.t("Getting fitter"), "date": "",
                "target": (goals[0].get("target") or "") if goals else ""}

    def season(self) -> dict | None:
        return self.store.get("season")

    def season_due(self, today: date) -> str:
        """Why a (new) season plan is needed, or empty: none yet, the goal changed, or it is over."""
        s, goal = self.season(), self.season_goal(today)
        if not s:
            return "There is no season plan yet."
        if s["end"] < today.isoformat():
            return "The previous season plan is over."
        old = s["goal"]
        if (old["kind"], old["name"], old["date"]) != (goal["kind"], goal["name"], goal["date"]):
            return f"The goal changed: it was {old['name']} ({old['date'] or 'no date'})."
        if goal["kind"] == "open" and s["end"] < (today + timedelta(days=14)).isoformat():
            return "The season plan is almost over."
        return ""

    async def make_season(self, today: date, reason: str = "") -> dict:
        """The road to the goal in phases, by the head coach. The dates are checked here: phases follow each other
        without gaps and end on the goal's date."""
        goal = self.season_goal(today)
        end = date.fromisoformat(goal["date"]) if goal["date"] else today + timedelta(weeks=self.SEASON_OPEN_WEEKS)
        end = min(end, today + timedelta(days=self.SEASON_MAX_DAYS))
        pack = await build_pack(self.iv, self.store, today, today, end, trend_days=63)
        old = self.season()
        task = prompts.SEASON_TASK.format(
            goal=json.dumps(goal, ensure_ascii=False), start=today.isoformat(), end=end.isoformat(),
            weeks=max(1, round((end - today).days / 7)), language=self.language, reason=reason or "(none)",
            previous=json.dumps({k: old[k] for k in ("goal", "summary", "phases")}, ensure_ascii=False) if old else "(none)")
        content = [{"type": "text", "text": f"Data pack (JSON):\n{pack_json(pack)}"}, {"type": "text", "text": task}]
        result = await self.llm.json(self.system(), [{"role": "user", "content": content}], prompts.SEASON_SCHEMA,
                                     effort="high", max_tokens=10000)
        phases = self._clean_phases(result.get("phases"), today, end)
        if not phases:
            log.warning("The season plan came without usable phases; using a standard build-up")
            phases = self._standard_phases(today, end, goal["kind"] == "race")
        season = {"goal": goal, "start": today.isoformat(), "end": end.isoformat(), "phases": phases,
                  "summary": str(result.get("summary") or "").strip(), "made": today.isoformat(),
                  "events": (old or {}).get("events", [])}
        self.store.set("season", season)
        return season

    @staticmethod
    def _clean_phases(raw, start: date, end: date) -> list[dict]:
        found = []
        for p in raw if isinstance(raw, list) else []:
            try:
                last = date.fromisoformat(str(p.get("end") or "").strip()[:10])
            except (ValueError, AttributeError):
                continue
            found.append((last, p))
        found.sort(key=lambda x: x[0])
        out, first = [], start
        for last, p in found:
            last = min(last, end)
            if last < first or not str(p.get("name") or "").strip():
                continue
            out.append({"start": first.isoformat(), "end": last.isoformat(),
                        **{k: str(p.get(k) or "").strip() for k in ("name", "focus", "load", "key_sessions", "milestone")}})
            first = last + timedelta(days=1)
        if out:
            out[-1]["end"] = end.isoformat()
        # One phase for months isn't a plan: then the standard build-up is better.
        return out if len(out) > 1 or (end - start).days <= 42 else []

    def _standard_phases(self, start: date, end: date, race: bool) -> list[dict]:
        """Base, build, peak and (before a race) a taper, over the days there are."""
        days = (end - start).days + 1
        taper = (14 if days >= 56 else 7 if days >= 21 else 0) if race else 0
        rest = days - taper
        parts = [(self.t("Base"), self.t("Easy volume, regularity, strength"), round(rest * 0.45)),
                 (self.t("Build"), self.t("Longer sessions and threshold work"), round(rest * 0.35)),
                 (self.t("Peak"), self.t("Goal-specific sessions at goal intensity"), 0)]
        parts[2] = (*parts[2][:2], rest - parts[0][2] - parts[1][2])
        if taper:
            parts.append((self.t("Taper"), self.t("Less volume, stay sharp, rest"), taper))
        out, first = [], start
        for name, focus, n in parts:
            if n <= 0:
                continue
            last = min(end, first + timedelta(days=n - 1))
            out.append({"name": name, "start": first.isoformat(), "end": last.isoformat(), "focus": focus, "load": "",
                        "key_sessions": "", "milestone": ""})
            first = last + timedelta(days=1)
        return out

    def season_phase(self, today: date) -> dict | None:
        s = self.season()
        return next((p for p in s["phases"] if p["start"] <= today.isoformat() <= p["end"]), None) if s else None

    def season_text(self, today: date) -> str:
        """For the coaches."""
        s = self.season()
        if not s:
            return "(none yet)"
        g = s["goal"]
        lines = [f"Goal: {g['name']}" + (f" on {g['date']} ({(date.fromisoformat(g['date']) - today).days} days to go)"
                                         if g["date"] else " (no date)") + (f", target {g['target']}" if g["target"] else ""),
                 s["summary"]]
        for p in s["phases"]:
            now = " <- NOW" if p["start"] <= today.isoformat() <= p["end"] else ""
            bits = [f"{k.replace('_', ' ')}: {p[k]}" for k in ("focus", "load", "key_sessions", "milestone") if p.get(k)]
            lines.append(f"- {p['start']}..{p['end']} {p['name']}{now}. " + "; ".join(bits))
        return "\n".join(x for x in lines if x)

    def season_message(self, today: date) -> str:
        """For the athlete."""
        s = self.season()
        g = s["goal"]
        lines = [f"🧭 {self.t('Your road to')} {g['name']}" + (f" · {self.t.day(g['date'])} {g['date'][:4]}" if g["date"] else "")
                 + (f" · {g['target']}" if g["target"] else "")]
        if g["date"]:
            weeks = max(0, round((date.fromisoformat(g["date"]) - today).days / 7))
            lines.append(self.t("{n} weeks to go", n=weeks))
        if s["summary"]:
            lines += ["", s["summary"]]
        for p in s["phases"]:
            iso = today.isoformat()
            mark = "✅" if p["end"] < iso else "👉" if p["start"] <= iso else "▫️"
            lines += ["", f"{mark} {p['name']} · {self.t.day(p['start'])} – {self.t.day(p['end'])}", p["focus"]]
            if p.get("load"):
                lines.append(f"📈 {p['load']}")
            if p.get("milestone"):
                lines.append(f"🎯 {p['milestone']}")
        return "\n".join(lines)

    async def write_season(self, today: date) -> None:
        """The phases as notes in the calendar, on the day each one starts. Earlier notes of ours go."""
        s = self.season()
        if not s:
            return
        kept = []
        for event_id in s.get("events", []):
            try:
                await self.iv.delete_event(event_id)
            except Exception as e:
                if "404" not in str(e):
                    log.warning("Could not remove an old season note: %s", e)
                    kept.append(event_id)
        for p in s["phases"]:
            if p["start"] < today.isoformat():
                continue
            text = "\n".join(x for x in (p["focus"], p["load"], p["key_sessions"], p["milestone"]) if x)
            try:
                ev = await self.iv.create_event({"category": "NOTE", "start_date_local": f"{p['start']}T00:00:00",
                                                 "name": f"🧭 {p['name']}", "description": text})
                kept.append(str(ev.get("id", "?")))
            except Exception:
                log.warning("Could not put phase %s in the calendar", p["name"], exc_info=True)
        self.store.set("season", {**s, "events": kept})

    def planned_until(self, today: date) -> date:
        """The last day of the plans in the calendar that follow each other from today on (yesterday: nothing)."""
        last = today - timedelta(days=1)
        rows = self.store.db.execute("SELECT start_date, end_date FROM plans WHERE status='written' AND end_date>=? "
                                     "ORDER BY start_date", (today.isoformat(),)).fetchall()
        for r in rows:
            if date.fromisoformat(r["start_date"]) <= last + timedelta(days=2):  # a plan made today starts tomorrow
                last = max(last, date.fromisoformat(r["end_date"]))
        return last

    # --- adjusting sessions ----------------------------------------------------------------
    ADJUST_DAYS = 35
    ADAPT_KINDS = ("illness", "injury", "availability")
    ADAPT_TRIES = 3
    MISSED_BACK = 7  # a session that wasn't done can be caught up for this many days

    def queue_adapt(self, reason: str, asked: bool = False) -> None:
        """Something that may change the sessions ahead; looked at right after the current message. `asked`: the athlete
        asked for a change, so there is always an answer."""
        if not self.coach_plans or not reason.strip():
            return
        queue = self.store.get("adapt_queue", [])
        if all(q["reason"] != reason.strip() for q in queue):
            self.store.set("adapt_queue", queue + [{"reason": reason.strip(), "asked": asked, "tries": 0}])

    ILL_NEWS_DAYS = 7  # an illness nobody said anything about for this long no longer counts as going on

    def _still_ill(self, e: dict, today: date) -> bool:
        news = max(e.get("last_news") or "", e["start_date"] or "", min(e.get("until") or "", today.isoformat()))
        return news >= (today - timedelta(days=self.ILL_NEWS_DAYS)).isoformat()

    def active_illness(self) -> dict | None:
        return next((e for e in reversed(self.store.log_entries(("active",)))
                     if e["kind"] == "illness" and self._still_ill(e, self.today())), None)

    async def missed_sessions(self, today: date) -> list:
        """Sessions of the last days without an activity: still in the calendar on their old day. The athlete can ask to
        catch one up."""
        first, last = today - timedelta(days=self.MISSED_BACK), today - timedelta(days=1)
        rows = self.store.db.execute(
            "SELECT * FROM workouts WHERE event_id IS NOT NULL AND date>=? AND date<=? AND COALESCE(missed_asked, 0)<>2 "
            "ORDER BY date, id", (first.isoformat(), last.isoformat())).fetchall()  # 2: came in later after all
        sessions = list({w["event_id"]: w for w in rows}.values()) + await self.own_sessions(first, last, self.OWN_MISSED)
        if not sessions:
            return []
        try:
            acts = await self.iv.activities(first.isoformat(), last.isoformat())
        except Exception:
            log.warning("Could not read which sessions were missed", exc_info=True)
            return []
        paired = {str(a["paired_event_id"]) for a in acts if a.get("paired_event_id")}
        sessions = [w for w in sessions if w["event_id"] not in paired]
        slot = lambda day, sport: (day, SPORT_GROUP.get(sport or "", sport))  # noqa: E731
        known = {w["event_id"] for w in sessions}
        done: dict[tuple, int] = {}
        for a in acts:
            if not a.get("paired_event_id") or str(a["paired_event_id"]) in known:
                key = slot((a.get("start_date_local") or "")[:10], a.get("type"))
                done[key] = done.get(key, 0) + 1
        out = []
        for w in sessions:
            key = slot(w["date"], w["sport"])
            if done.get(key, 0) > 0:
                done[key] -= 1
            else:
                out.append(w)
        return sorted(out, key=lambda w: w["date"])

    async def missed_text(self, today: date) -> str:
        """The sessions that weren't done, for the conversation; empty when there are none."""
        rows = await self.missed_sessions(today)
        return "\n\n" + prompts.SCHEDULE_MISSED + "\n" + "\n".join(
            f"- {self.day_label(w['date'])} {w['sport']} {w['name']} {w['duration_min']} min" for w in rows) if rows else ""

    async def adjustable(self, today: date, until: date, asked: bool = False) -> list:
        """The coach's own sessions in the calendar that can still change: one row per event, not what's done today. When
        the athlete asks for a change, the sessions they put in themselves can be moved or taken out as well, and a session
        they missed can be caught up."""
        rows = self.store.db.execute(
            "SELECT * FROM workouts WHERE event_id IS NOT NULL AND date>=? AND date<=? ORDER BY date, id",
            (today.isoformat(), until.isoformat())).fetchall()
        newest = {w["event_id"]: w for w in rows}  # a fixed session can be in several plans, with the same event
        if asked:
            newest.update({w["event_id"]: w for w in await self.own_sessions(today, until)})
        done = await self.done_today(today) if any(w["date"] == today.isoformat() for w in newest.values()) else set()
        missed = await self.missed_sessions(today) if asked else []
        return missed + [w for w in newest.values()
                         if w["date"] > today.isoformat() or SPORT_GROUP.get(w["sport"], w["sport"]) not in done]

    async def adapt(self, today: date, reason: str, asked: bool = False) -> dict:
        """Looks at the sessions ahead because of `reason` and changes only what has to change, directly in the calendar.
        Returns {message, lines, errors, id, why}: the coach's words, what really changed, what failed, the number to
        undo it with, and why nothing changed when the athlete did ask."""
        until, iso = today + timedelta(days=self.ADJUST_DAYS), today.isoformat()
        await self.sync_calendar(today - timedelta(days=self.MISSED_BACK) if asked else today, until)
        rows = await self.adjustable(today, until, asked)
        messages = []
        try:
            pack = await build_pack(self.iv, self.store, today, detail_days=7, trend_days=28)
            sessions = [{"id": w["id"], "day": self.day_label(w["date"]), "sport": w["sport"], "name": w["name"],
                         "duration_minutes": w["duration_min"], "purpose": w["purpose"], "description": w["description"],
                         **({"fixed": True} if w["fixed"] else {}), **({"optional": True} if w["optional"] else {}),
                         **({"put_in_by_athlete": True} if self._is_own(w) else {}),
                         **({"not_done": True} if w["date"] < iso else {})}
                        for w in rows]
            task = prompts.ADJUST_TASK.format(
                reason=reason, language=self.language, until=until.isoformat(), syntax=self.syntax(),
                asked=prompts.ADJUST_ASKED if asked else prompts.ADJUST_SIGNAL, conversation=self.transcript(hours=48),
                sessions=json.dumps(sessions, ensure_ascii=False) if sessions else "(none)")
            content = [{"type": "text", "text": f"Data pack (JSON):\n{pack_json(pack)}"}, {"type": "text", "text": task}]
            messages = [{"role": "user", "content": content}]
            result = await self.llm.json(self.system(), messages, prompts.ADJUST_SCHEMA, effort="high", max_tokens=12000)
        except Exception:
            if not self.active_illness():
                raise
            # Being ill can't wait for the AI: today and tomorrow become rest.
            log.warning("Adjusting the plan failed; taking out today and tomorrow because of the illness", exc_info=True)
            messages = []
            limit = (today + timedelta(days=1)).isoformat()
            result = {"message": self.t("You're ill, so first rest. I'll look at the days after that later."),
                      "changes": [{"id": w["id"], "action": "remove"} for w in rows
                                  if iso <= w["date"] <= limit and not self._is_own(w)]}
        changes, note = await self.safe_changes(result.get("changes"), rows, today, until, asked)
        ops, lines, errors, refused = await self._apply_changes(changes, rows, today, until)
        why = str(result.get("why_nothing") or "").strip()
        if asked and messages and not ops and not errors and (refused or not why):
            # Asked for, and nothing came of it: once more, with what was wrong. Otherwise the athlete has to do it by hand.
            log.warning("A change the athlete asked for came to nothing (%s); asking once more", "; ".join(refused) or "no changes")
            messages = messages + [
                {"role": "assistant", "content": json.dumps(result, ensure_ascii=False)},
                {"role": "user", "content": prompts.ADJUST_AGAIN.format(
                    wrong="\n".join(f"- {x}" for x in refused) or '- "changes" was empty, without a reason in "why_nothing".')}]
            try:
                result = await self.llm.json(self.system(), messages, prompts.ADJUST_SCHEMA, effort="high", max_tokens=12000)
                changes, note = await self.safe_changes(result.get("changes"), rows, today, until, asked)
                ops, lines, errors, refused = await self._apply_changes(changes, rows, today, until)
                why = str(result.get("why_nothing") or "").strip()
            except Exception:
                log.warning("Asking once more for the change failed", exc_info=True)
            why = "" if refused else why
        adjustment_id = 0
        if ops:
            journal = self.store.get("adjustments", [])
            adjustment_id = max((a["id"] for a in journal), default=0) + 1
            journal.append({"id": adjustment_id, "ts": time.time(), "date": today.isoformat(), "reason": reason, "ops": ops})
            self.store.set("adjustments", journal[-30:])
        return {"message": str(result.get("message") or "").strip(), "lines": lines, "errors": errors,
                "id": adjustment_id, "note": note if ops else "", "why": "" if ops else why}

    async def _apply_changes(self, changes, rows: list, today: date, until: date) \
            -> tuple[list, list[str], list[str], list[str]]:
        """Checks and carries out the changes one by one. Returns (what was done, so it can be undone; the lines for the
        athlete; what failed; what couldn't be used, for the model)."""
        by_id = {w["id"]: w for w in rows}
        ops, lines, errors, refused, touched = [], [], [], [], set()
        for c in changes if isinstance(changes, list) else []:
            if not isinstance(c, dict):
                continue
            action, w = c.get("action"), by_id.get(self._entry_id(c.get("id")))
            if action != "add" and (not w or w["id"] in touched):
                log.warning("Adjustment for an unknown session: %s", c)
                refused.append(f"{action} id {c.get('id')}: " + ("this session was already changed" if w else
                                                                 "there is no session with this id in the list"))
                continue
            to = ""
            try:
                if action == "remove" and w["date"] < today.isoformat():
                    refused.append(f"remove id {w['id']}: this day is over; it can only be moved to today or later")
                    continue
                if action == "remove":
                    await (self._take_off_own(w) if self._is_own(w) else self._take_off(w))
                    line = f"❌ {self._session_line(w)}"
                elif action in ("move", "change"):
                    # A session of the athlete's own only gets another day; what's in it is theirs.
                    new = self._merged(c, w, today, until, move_only=action == "move" or self._is_own(w))
                    if not new:
                        refused.append(f"{action} id {w['id']} ({w['name']}, now on {w['date']}) to {c.get('date') or 'no date'}: "
                                       f"no different day between {today} and {until}, and nothing else that changes")
                        continue
                    to = new["date"]
                    await (self._move_own(w, new["date"]) if self._is_own(w) else self._change_session(w, new))
                    line = self._change_line(w, new)
                elif action == "add":
                    w = await self._add_session(c, today, until)
                    if not w:
                        refused.append(f"add {c.get('name') or '(no name)'} on {c.get('date') or 'no date'}: a field is missing, "
                                       "the day can't be used, or it's already there")
                        continue
                    line = f"➕ {self._session_line(w)}"
                else:
                    refused.append(f"unknown action {action}")
                    continue
            except Exception as e:
                log.exception("Adjusting a session failed")
                errors.append(f"• {self._session_line(w) if w else c.get('name', '')}: {e}")
                continue
            touched.add(w["id"])
            ops.append({"op": action, "before": dict(w), "to": to})
            lines.append(line)
        return ops, lines, errors, refused

    def _session_line(self, w) -> str:
        return f"{self.t.day(w['date'])} {SPORT_EMOJI.get(w['sport'], '💪')} {w['name']} · {w['duration_min']} min"

    def _change_line(self, w, new: dict) -> str:
        after = f"{SPORT_EMOJI.get(new['sport'], '💪')} {new['name']} · {new['duration_min']} min"
        if new["date"] != w["date"]:
            return f"↔️ {after}: {self.t.day(w['date'])} → {self.t.day(new['date'])}"
        if (new["name"], new["duration_min"]) == (w["name"], w["duration_min"]):
            return f"✏️ {self.t.day(w['date'])} {after} ({self.t('content changed')})"
        return f"✏️ {self.t.day(w['date'])} {w['name']} · {w['duration_min']} min → {new['name']} · {new['duration_min']} min"

    def _merged(self, c: dict, w, today: date, until: date, move_only: bool) -> dict | None:
        """The session as it becomes; empty fields stay as they were. None when nothing (usable) changes."""
        if move_only:
            try:
                day = date.fromisoformat(str(c.get("date") or "").strip()[:10])
            except ValueError:
                return None
            if not today <= day <= until or day.isoformat() == w["date"]:
                return None
            return {"date": day.isoformat(),
                    **{k: w[k] for k in ("sport", "name", "duration_min", "purpose", "description")}}
        full = {"date": c.get("date") or w["date"], "flexible_until": "", "optional": w["optional"],
                "optional_condition": w["condition"] or ""}
        for key, col in (("sport", "sport"), ("name", "name"), ("duration_minutes", "duration_min"),
                         ("purpose", "purpose"), ("description", "description")):
            full[key] = w[col] if c.get(key) in (None, "", 0) else c[key]
        ok = self._clean_workouts([full], today, until)
        if not ok:
            return None
        n = ok[0]
        new = {"date": n["date"], "sport": n["sport"], "name": n["name"], "duration_min": n["duration_minutes"],
               "purpose": n["purpose"], "description": n["description"]}
        return new if any(new[k] != w[k] for k in new) else None

    async def _delete_event(self, event_id: str) -> None:
        try:
            await self.iv.delete_event(event_id)
        except Exception as e:
            if "404" not in str(e):  # already removed by hand is fine
                raise

    def _set_by_event(self, event_id: str, /, **fields) -> None:
        """A fixed session can be in several plans: every row of this event changes."""
        sets = ", ".join(f"{k}=?" for k in fields)
        self.store.db.execute(f"UPDATE workouts SET {sets} WHERE event_id=?", (*fields.values(), event_id))
        self.store.db.commit()

    async def _take_off(self, w) -> None:
        await self._delete_event(w["event_id"])
        self._set_by_event(w["event_id"], approved=0, review_state="skipped", event_id=None)

    async def _change_session(self, w, new: dict) -> None:
        if new["date"] != w["date"]:
            await self.iv.move_event(w["event_id"], new["date"])
            caught_up = {"missed_asked": 0} if w["date"] < self.today().isoformat() else {}  # it gets a new chance
            self._set_by_event(w["event_id"], date=new["date"], flex_until=None, **caught_up)
        if any(new[k] != w[k] for k in new if k != "date"):
            name, desc = self.event_text({**dict(w), **new, "flex_until": None})
            await self.iv.update_workout_event(w["event_id"], new["sport"], name, desc, new["duration_min"])
            # Changed for once, so it no longer follows the fixed session (which would put the old content back).
            self._set_by_event(w["event_id"], fixed=0, **new)

    # --- sessions the athlete put in the calendar: moved or taken out only when they ask for it ---
    OWN_FIELDS = ("category", "start_date_local", "end_date_local", "type", "name", "description", "moving_time",
                  "distance", "color", "indoor", "target")

    OWN_IDS = 1_000_000  # numbers for the model that never meet those of the coach's sessions
    OWN_MISSED = 2_000_000  # the same, for those of the days before today

    @staticmethod
    def _is_own(w) -> bool:
        return isinstance(w, dict) and bool(w.get("own"))

    async def own_sessions(self, today: date, until: date, ids: int = OWN_IDS) -> list[dict]:
        """The athlete's own workouts in the calendar, shaped like the coach's sessions. They aren't in the coach's
        records and don't get there either, so a new plan never replaces them."""
        mine, out = coach_event_ids(self.store), []
        try:
            events = await self.iv.events(today.isoformat(), until.isoformat())
        except Exception:
            log.warning("Could not read the athlete's own sessions", exc_info=True)
            return []
        for e in events:
            eid = str(e.get("id"))
            if e.get("category") != "WORKOUT" or eid in mine:
                continue
            out.append({"id": ids + len(out), "event_id": eid, "own": True, "date": event_days(e)[0],
                        "sport": e.get("type") or "", "name": e.get("name") or "", "duration_min": round((e.get("moving_time") or 0) / 60),
                        "purpose": "", "description": e.get("description") or "", "fixed": 0, "optional": 0,
                        "condition": None, "flex_until": None,
                        "event": {k: e[k] for k in self.OWN_FIELDS if e.get(k) is not None}})
        return out

    async def _move_own(self, w: dict, day: str) -> None:
        start = f"{day}T{w['event']['start_date_local'][11:] or '00:00:00'}"  # the time of day stays
        await self.iv.update_event(w["event_id"], {"start_date_local": start})
        self.own_seen(w["event_id"], {**w["event"], "start_date_local": start, "end_date_local": ""})

    async def _take_off_own(self, w: dict) -> None:
        await self._delete_event(w["event_id"])
        self.own_seen(w["event_id"], None)

    async def _own_back(self, before: dict, op: str) -> None:
        if op == "remove":
            ev = await self.iv.create_event(before["event"])
            self.own_seen(str(ev.get("id", "")), before["event"])
        else:
            await self._move_own(before, before["date"])

    async def _add_session(self, c: dict, today: date, until: date):
        ok = self._clean_workouts([{**c, "optional": False, "flexible_until": ""}], today, until)
        plan = self.store.plan_covering(ok[0]["date"]) or self.store.latest_plan() if ok else None
        if not plan:
            return None
        n = ok[0]
        if any(x["name"].lower() == n["name"].lower() for x in self.store.scheduled_on(n["date"])):
            return None  # it's already there
        w = self.store.workout(self.store.add_workout(plan["id"], n))
        try:
            await self.write_workout(w)
        except Exception:
            self.store.update_workout(w["id"], approved=0, review_state="skipped")
            raise
        return self.store.workout(w["id"])

    def last_adjustment(self) -> dict | None:
        """The newest adjustment that can still be undone."""
        return next((a for a in reversed(self.store.get("adjustments", [])) if not a.get("undone")), None)

    async def undo_adjustment(self, adjustment_id: int, today: date) -> tuple[int, list[str]]:
        """Puts the sessions back as they were before an adjustment (from today on). Returns (how many, errors)."""
        journal = self.store.get("adjustments", [])
        a = next((x for x in journal if x["id"] == adjustment_id and not x.get("undone")), None)
        if not a:
            return 0, []
        n, errors, left = 0, [], []
        for op in reversed(a["ops"]):
            before = op["before"]
            # A missed session that was caught up goes back to its old day, as long as its new day isn't over.
            caught_up = before["date"] < a["date"] and op.get("to", "") >= today.isoformat()
            over = before["date"] < today.isoformat() and not caught_up
            if self._is_own(before):
                if over:
                    continue
                try:
                    await self._own_back(before, op["op"])
                    n += 1
                except Exception as e:
                    log.exception("Undoing an adjustment failed")
                    errors.append(f"{before['date']} {before['name']}: {e}")
                    left.append(op)
                continue
            now = self.store.workout(before["id"])
            if not now or over:
                continue
            try:
                if op["op"] == "add":
                    if now["event_id"]:
                        await self._take_off(now)
                elif op["op"] == "remove":
                    self.store.update_workout(now["id"], approved=1, review_state=before["review_state"])
                    await self.write_workout(self.store.workout(now["id"]))
                elif now["event_id"]:
                    fields = ("date", "sport", "name", "duration_min", "purpose", "description")
                    await self._change_session(now, {k: before[k] for k in fields})
                    self._set_by_event(now["event_id"], fixed=before["fixed"], flex_until=before["flex_until"],
                                       missed_asked=before.get("missed_asked") or 0)
                n += 1
            except Exception as e:
                log.exception("Undoing an adjustment failed")
                errors.append(f"{before['date']} {before['name']}: {e}")
                left.append(op)
        a["undone"], a["ops"] = not left, list(reversed(left)) or a["ops"]
        self.store.set("adjustments", journal)
        return n, errors

    # --- signals, without AI cost -------------------------------------------------------------
    MISSED_SIGNAL = 2  # this many missed sessions in a week

    def looked(self, today: date, signal: str) -> None:
        """The coach looked at this signal: missed sessions and poor recovery aren't raised again tomorrow. When he looked
        at the missed sessions, a reflection about the same ones would be double."""
        self.store.set("adapt_looked", today.isoformat())
        if signal.startswith(self.MISSED_TEXT):
            self.store.set("reflections", {**self.store.get("reflections", {}), "missed": today.isoformat()})

    MISSED_TEXT = "Several planned sessions weren't done: "

    async def adapt_signal(self, today: date) -> str:
        """Why the coach should look at the coming sessions this morning, or empty. Fixed rules."""
        iso, tomorrow = today.isoformat(), (today + timedelta(days=1)).isoformat()
        last = max([a["date"] for a in self.store.get("adjustments", [])] + [self.store.get("adapt_looked") or ""])
        ahead = self.store.scheduled_on(iso) + self.store.scheduled_on(tomorrow)
        if ahead:
            ill = self.active_illness()
            if ill:
                return (f"The athlete is still ill according to the logbook: {ill['title']} (since {ill['start_date']}, last "
                        f"news {ill.get('last_news') or ill['start_date']}). There are sessions today or tomorrow.")
        week_ago = (today - timedelta(days=7)).isoformat()
        missed = [w for w in self.store.missed_since(max(week_ago, last)) if w["date"] < iso]  # since the last look
        if len(missed) >= self.MISSED_SIGNAL:
            return self.MISSED_TEXT + ", ".join(f"{self.day_label(w['date'])} {w['name']}"
                                                                       for w in missed) + "."
        if last <= (today - timedelta(days=3)).isoformat():
            return await self._recovery_signal(today)
        return ""

    async def _recovery_signal(self, today: date) -> str:
        """Two mornings in a row with a clearly raised resting heart rate and a lowered HRV against the last weeks."""
        try:
            days = await self.iv.wellness((today - timedelta(days=28)).isoformat(), today.isoformat())
        except Exception:
            return ""
        days = [d for d in days if d.get("restingHR") and d.get("hrv")]
        recent, base = days[-2:], days[:-2]
        if len(base) < 10 or recent[0].get("id", "") < (today - timedelta(days=2)).isoformat():
            return ""
        rhr, hrv = (sum(d[k] for d in base) / len(base) for k in ("restingHR", "hrv"))
        if all(d["restingHR"] >= rhr + 5 and d["hrv"] <= hrv * 0.85 for d in recent):
            return (f"Recovery looks poor two days in a row: resting HR {recent[-1]['restingHR']} (usually {rhr:.0f}), HRV "
                    f"{recent[-1]['hrv']:.0f} (usually {hrv:.0f}).")
        return ""

    # --- being ill, in the calendar -----------------------------------------------------------
    SICK_LOOK_BACK = 30

    async def sync_sick(self, today: date) -> None:
        """An illness from the logbook as a sick period in the intervals.icu calendar: from the first day, growing with
        each day until the athlete is better."""
        if not self.coach_plans:
            return
        known = self.store.get("sick_events", {})
        since = (today - timedelta(days=self.SICK_LOOK_BACK)).isoformat()
        for e in self.store.log_entries(("active", "resolved")):
            if e["kind"] != "illness" or e.get("source") == "start" or (e["start_date"] or "") < since:
                continue
            key, mine = str(e["id"]), known.get(str(e["id"]))
            end = (e.get("resolved_date") or "") if e["status"] == "resolved" else max(today.isoformat(), e.get("until") or "")
            if not mine and e["status"] == "resolved" or not end or end < e["start_date"]:
                continue
            if mine and (mine["end"] == end or not mine["event"]):
                continue
            if e["status"] == "active" and not self._still_ill(e, today):
                continue
            after = (date.fromisoformat(end) + timedelta(days=1)).isoformat()  # the calendar's end day isn't included
            fields = {"start_date_local": f"{e['start_date']}T00:00:00", "end_date_local": f"{after}T00:00:00"}
            try:
                if mine:
                    await self.iv.update_event(mine["event"], fields)
                    known[key] = {**mine, "end": end}
                else:
                    known[key] = {"event": await self._create_sick(e, fields, today), "end": end}
            except httpx.HTTPStatusError as err:
                if mine and err.response.status_code == 404:
                    known[key] = {"event": "", "end": end}  # removed by hand: leave it
                else:
                    log.warning("Could not put the illness in the calendar", exc_info=True)
            except Exception:
                log.warning("Could not put the illness in the calendar", exc_info=True)
        self.store.set("sick_events", known)

    async def _create_sick(self, e: dict, fields: dict, today: date) -> str:
        """Returns the event's id, or empty when the athlete already marked these days as sick."""
        there = await self.iv.events(e["start_date"], today.isoformat())
        if any(x.get("category") == "SICK" for x in there):
            return ""
        payload = {**fields, "name": f"🤒 {e['title']}", "description": e["details"] or ""}
        try:
            ev = await self.iv.create_event({"category": "SICK", **payload})
        except httpx.HTTPStatusError as err:
            if err.response.status_code not in (400, 422):
                raise
            ev = await self.iv.create_event({"category": "NOTE", **payload})
        return str(ev.get("id", ""))
