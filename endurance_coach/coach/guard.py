"""1.8: the safety limits. Sessions go into the calendar without the athlete approving each one, so whatever the AI comes up
with is held against fixed rules first: how much a week may grow against what was really done, how long one session may
be, no hard days in a row, a lighter week in time, and nothing hard when ill. Plain arithmetic, no AI."""

import logging
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from . import prompts
from .datapack import SPORT_GROUP, coach_event_ids, event_days

log = logging.getLogger(__name__)

NOT_VOLUME = ("strength", "mobility", "walk")  # not counted as endurance hours
WEEK_FLOOR, WEEK_STEP, WEEK_MEAN = 240, 1.10, 1.30  # minutes; against the best and the average of the last four weeks
RUN_FLOOR, RUN_STEP, RUN_MEAN = 120, 1.15, 1.35  # running apart: more running instead of cycling is a jump too
SLACK, SLACK_MIN = 1.05, 10  # a few minutes over isn't a problem
LONG_DAYS = 42
#        shortest limit, times the longest, plus minutes, never above (unless they did it lately)
LONG = {"run": (45, 1.15, 15, 210), "bike": (90, 1.25, 30, 480), "swim": (45, 1.25, 15, 150)}
MAX_HARD = 3  # hard sessions a week (swimming not counted)
LIGHT = 0.85  # a week at or under this part of the weeks before it is a lighter one
LIGHT_AFTER, LIGHT_FROM = 4, 240  # one after at most this many weeks, for who trains this many minutes a week
HARD_MIN = 8  # minutes of hard work that make a session a hard one (strides don't)
EASY_AFTER_ILL = 60  # minutes at most in the first days back

STEP_TIME = re.compile(r"^(?:(\d+(?:\.\d+)?)\s?h(?:r|our)?s?)?\s?(?:(\d+)\s?(?:m(?:in)?|'))?\s?(?:(\d+)\s?s(?:ec)?)?(?=[\s,;]|$)", re.I)
STEP_DIST = re.compile(r"^(\d+(?:[.,]\d+)?)\s?(km|mtr|meter)(?=[\s,;]|$)", re.I)
PACE = re.compile(r"(\d{1,2}):(\d\d)(?:\s?-\s?(\d{1,2}):(\d\d))?\s?/\s?(km|100m)", re.I)
HARD_WORDS = re.compile(r"interval|tempo(?!rar)|drempel|threshold|vo2|sprint|heuvel|\bhill|race ?pace|wedstrijd|fartlek|\btest|"
                        r"sweet ?spot|\bftp", re.I)
CALM_WORDS = re.compile(r"\brest\b|\brust|easy|rustig|herstel|recover|walk|wandel|inlopen|uitlopen|fietsen|zwemmen|warm|cool|\blos",
                        re.I)
USUAL_SPEED = {"run": 1000 / 360, "bike": 7.5, "swim": 100 / 135}  # m/s, for a distance without a pace


def sport_of(kind: str | None) -> str:
    return SPORT_GROUP.get(kind or "", "walk" if kind in ("Walk", "Hike") else "other")


@dataclass
class Step:
    line: int
    repeat: int
    seconds: float
    exact: bool  # a time, or a distance with a pace
    hard: bool | None  # None: the target doesn't tell


def steps(text: str, group: str, speed: float = 0, ftp: float = 0) -> list[Step]:
    """The steps of a workout in intervals.icu text. `speed` (m/s) and `ftp`: the athlete's thresholds."""
    out, repeat = [], 1
    for n, raw in enumerate((text or "").split("\n")):
        line = raw.strip()
        if not line:
            repeat = 1
            continue
        if not line.startswith("-"):
            m = re.search(r"(\d+)\s?x\s*$", line, re.I)
            repeat = int(m.group(1)) if m else 1
            continue
        body, times = line.lstrip("- ").strip(), repeat
        if m := re.match(r"(\d+)\s?x\s+", body, re.I):  # "- 5x 1km …": not the syntax, but it happens
            body, times = body[m.end():], repeat * int(m.group(1))
        pace = PACE.search(body)
        meters_s = 0.0
        if pace:
            a = int(pace[1]) * 60 + int(pace[2])
            b = int(pace[3]) * 60 + int(pace[4]) if pace[3] else a
            meters_s = (1000 if pace[5].lower() == "km" else 100) / max(1, (a + b) / 2)
        if (m := STEP_DIST.match(body)):
            meters = float(m[1].replace(",", ".")) * (1000 if m[2].lower() == "km" else 1)
            out.append(Step(n, times, meters / (meters_s or USUAL_SPEED.get(group, 3)), bool(meters_s),
                            _hard(body, group, meters_s, speed, ftp)))
        elif (m := STEP_TIME.match(body)) and any(m.groups()):
            seconds = float(m[1] or 0) * 3600 + int(m[2] or 0) * 60 + int(m[3] or 0)
            out.append(Step(n, times, seconds, True, _hard(body, group, meters_s, speed, ftp)))
    return out


def _hard(body: str, group: str, meters_s: float, speed: float, ftp: float) -> bool | None:
    """Whether a step is at threshold or above, from its target."""
    if meters_s:
        return meters_s >= speed * 0.95 if speed else None
    if m := re.search(r"\bZ(\d)(?:\s?-\s?Z?(\d))?", body, re.I):
        return int(m[2] or m[1]) >= 4
    if m := re.search(r"(\d{2,3})(?:\s?-\s?(\d{2,3}))?\s?%\s?(\w*)", body):
        middle = (int(m[1]) + int(m[2] or m[1])) / 2
        return middle >= {"lthr": 96, "hr": 88, "pace": 95}.get(m[3].lower(), 88)
    if (m := re.search(r"(\d{2,3})(?:\s?-\s?(\d{2,3}))?\s?w\b", body, re.I)) and ftp:
        return (int(m[1]) + int(m[2] or m[1])) / 2 >= ftp * 0.88
    return False if CALM_WORDS.search(body) else None


def described_minutes(text: str, group: str) -> int | None:
    """How long the workout on the watch really takes, or None when that can't be told from the text."""
    found = steps(text, group)
    if not found or not all(s.exact for s in found):
        return None
    return round(sum(s.seconds * s.repeat for s in found) / 60)


def match_duration(w: dict) -> dict:
    """The watch follows the steps, not the number of minutes: when they clearly differ, the steps count."""
    group = sport_of(w["sport"])
    real = described_minutes(w["description"], group) if group in LONG else None
    if real and real > 2 * w["duration_minutes"]:
        # "- 400m" is 400 minutes in intervals.icu; for a swim or a track session the coach means metres.
        least = 25 if group == "swim" else 200
        text = re.sub(r"(?m)^(\s*-\s*(?:\d+\s?x\s+)?)(\d{2,5})m(?=\s|$)",
                      lambda m: f"{m[1]}{m[2]}mtr" if int(m[2]) >= least else m[0], w["description"])
        if text != w["description"]:
            return {**w, "description": text}
    if real and w["duration_minutes"] / 3 < real < w["duration_minutes"] * 3 \
            and abs(real - w["duration_minutes"]) > max(10, 0.15 * w["duration_minutes"]):
        log.info("%s %s: %s min planned, but the steps take %s min", w["date"], w["name"], w["duration_minutes"], real)
        return {**w, "duration_minutes": real}
    return w


@dataclass
class Facts:
    """What the limits are based on: what was really done, and how the athlete is doing."""
    today: date
    done: list[dict] = field(default_factory=list)  # {date, group, minutes, hard}
    known: bool = False  # False: not (all) training is visible, so growth can't be judged
    speeds: dict = field(default_factory=dict)  # threshold speed in m/s per sport
    ftp: float = 0
    races: set = field(default_factory=set)  # days
    ill_until: str = ""  # no training up to and including
    easy_until: str = ""  # nothing hard up to and including
    medical: str = ""  # the line in the profile that asks for a doctor first


@dataclass
class Problem:
    kind: str  # ill, back, medical, hard, many, long, run_week, week, light
    day: str  # the session's day, or the Monday of the week
    was: int = 0
    limit: int = 0
    usual: int = 0
    session: dict | None = None

    @property
    def key(self) -> tuple:
        return self.kind, self.day, (self.session or {}).get("name", "")


def monday(iso: str) -> str:
    d = date.fromisoformat(iso)
    return (d - timedelta(days=d.weekday())).isoformat()


def shift(iso: str, days: int) -> str:
    return (date.fromisoformat(iso) + timedelta(days=days)).isoformat()


class Guard:
    """Holds sessions (dicts like the plan's; `locked`: not the coach's to change) against the limits."""

    def __init__(self, facts: Facts, ahead: list[dict] | tuple = ()):
        self.f = facts
        self._see_week(ahead)

    def _see_week(self, sessions) -> None:
        """Whether this week still has days in which nothing is planned."""
        today = self.f.today.isoformat()
        self.half_week = self.f.today.weekday() < 5 and not any(
            today < s["date"] <= shift(monday(today), 6) for s in sessions)

    # --- what a session is ---------------------------------------------------------------
    def is_hard(self, s: dict) -> bool:
        if "hard" in s:
            return s["hard"]
        group = sport_of(s["sport"])
        if group not in LONG:
            return False
        if s.get("test"):
            return True
        found = steps(s.get("description") or "", group, self.f.speeds.get(group, 0), self.f.ftp if group == "bike" else 0)
        minutes = sum(x.seconds * x.repeat for x in found if x.hard) / 60
        if minutes >= HARD_MIN:
            return True
        if found and all(x.hard is not None for x in found):
            return False
        return bool(HARD_WORDS.search(s["name"]))  # no targets to go by

    def _days(self, sessions: list[dict]) -> list[dict]:
        """Done and planned together: {date, group, minutes, hard, session}. A race in the plan isn't training to keep
        small: it only counts as a hard day (see _hard_days)."""
        return self.f.done + [{"date": s["date"], "group": sport_of(s["sport"]), "minutes": s["duration_minutes"],
                               "hard": self.is_hard(s), "session": s} for s in sessions if s["date"] not in self.f.races]

    @staticmethod
    def _minutes(items: list[dict], week: str, group: str = "") -> int:
        end = shift(week, 6)
        return round(sum(x["minutes"] for x in items if week <= x["date"] <= end
                         and (x["group"] == group if group else x["group"] not in NOT_VOLUME)))

    def _weeks_before(self, week: str) -> int:
        """How many of the four weeks before count: not the ones from before there was any data."""
        first = min((x["date"] for x in self.f.done), default=self.f.today.isoformat())
        return max(1, min(4, (date.fromisoformat(week) - date.fromisoformat(monday(first))).days // 7))

    def week_limit(self, volume, week: str, floor: int, step: float, mean: float) -> tuple[int, int]:
        """(the most this week, the average of the weeks before). `volume`: minutes of a week."""
        n = self._weeks_before(week)
        this = monday(self.f.today.isoformat())
        weeks = [shift(week, -7 * i) for i in range(1, n + 1)]
        # A week that isn't planned yet, or is only half over with nothing planned in the rest of it, says nothing.
        before = [volume(w) for w in weeks if (w < this or w == this and not self.half_week or w > this and volume(w))] or [0]
        usual = sum(before) / len(before)
        return max(floor, round(min(max(before) * step, usual * mean))), round(usual)

    def long_limit(self, items: list[dict], group: str, day: str) -> tuple[int, int]:
        """(the longest session of this sport on that day, the longest of the six weeks before)."""
        longest = round(max((x["minutes"] for x in items if x["group"] == group and x["date"] not in self.f.races
                             and shift(day, -LONG_DAYS) <= x["date"] < day), default=0))
        floor, times, plus, cap = LONG[group]
        return max(floor, min(max(cap, longest), round(max(longest * times, longest + plus)))), longest

    # --- what is wrong ------------------------------------------------------------------------
    def problems(self, sessions: list[dict]) -> list[Problem]:
        self._see_week(sessions)
        items, out = self._days(sessions), []
        mine = [s for s in sessions if not s.get("locked") and s["date"] >= self.f.today.isoformat()
                and s["date"] not in self.f.races]
        for s in mine:
            group = sport_of(s["sport"])
            if s["date"] <= self.f.ill_until and group != "mobility":
                out.append(Problem("ill", s["date"], session=s))
            elif group not in LONG:
                continue
            elif s["date"] <= self.f.easy_until and (self.is_hard(s) or s["duration_minutes"] > EASY_AFTER_ILL):
                out.append(Problem("back", s["date"], s["duration_minutes"], EASY_AFTER_ILL, session=s))
            elif self.f.medical and self.is_hard(s):
                out.append(Problem("medical", s["date"], session=s))
        out += self._hard_days(items)
        if self.f.known:
            for s in mine:
                group = sport_of(s["sport"])
                if group in LONG and not s.get("test"):
                    limit, longest = self.long_limit(items, group, s["date"])
                    if s["duration_minutes"] > limit * SLACK:
                        out.append(Problem("long", s["date"], s["duration_minutes"], limit, longest, s))
            out += self._weeks(items, sorted({monday(s["date"]) for s in mine if sport_of(s["sport"]) in LONG}))
        else:
            out += [Problem("long", s["date"], s["duration_minutes"], LONG[sport_of(s["sport"])][3], 0, s) for s in mine
                    if sport_of(s["sport"]) in LONG and s["duration_minutes"] > LONG[sport_of(s["sport"])][3]]
        return out

    def _hard_days(self, items: list[dict]) -> list[Problem]:
        out, hard = [], {}
        for x in items:
            if x["hard"] and x["group"] != "swim":
                hard.setdefault(x["date"], []).append(x.get("session") or {"locked": True})
        for day in self.f.races:
            hard.setdefault(day, []).append({"locked": True})
        free = lambda s: not s.get("locked") and not s.get("test") and s["date"] >= self.f.today.isoformat()  # noqa: E731
        eased: set = set()
        for day in sorted(hard):
            before = shift(day, -1)
            if before in hard and before not in eased:
                a, b = hard[before], hard[day]
                if all(map(free, b)):  # the second day gives way, unless it can't
                    out += [Problem("hard", day, session=s) for s in b]
                    eased.add(day)
                elif all(map(free, a)):
                    out += [Problem("hard", before, session=s) for s in a]
        weeks: dict = {}
        for day in sorted(hard):
            if day not in eased:
                weeks.setdefault(monday(day), []).extend(hard[day])
        for week, found in weeks.items():
            extra = [s for s in found if free(s)]
            if len(found) > MAX_HARD and extra:
                out.append(Problem("many", week, len(found), MAX_HARD, session=min(
                    extra, key=lambda s: (not s.get("optional"), s["duration_minutes"]))))
        return out

    def _weeks(self, items: list[dict], weeks: list[str]) -> list[Problem]:
        out = []
        for group, floor, step, mean, kind in (("run", RUN_FLOOR, RUN_STEP, RUN_MEAN, "run_week"),
                                               ("", WEEK_FLOOR, WEEK_STEP, WEEK_MEAN, "week")):
            allowed: dict = {}  # a week that is too heavy counts as what it becomes, for the weeks after it
            volume = lambda w: allowed.get(w, self._minutes(items, w, group))  # noqa: E731
            for week in weeks:
                now = volume(week)
                limit, usual = self.week_limit(volume, week, floor, step, mean)
                if now > limit * SLACK + SLACK_MIN:
                    out.append(Problem(kind, week, now, limit, usual))
                    allowed[week] = now = limit
                if not group and (light := self._light_due(volume, week)) and now > light * SLACK + SLACK_MIN:
                    out.append(Problem("light", week, now, light, round(light / LIGHT)))
                    allowed[week] = light
        return out

    def _light_due(self, volume, week: str) -> int:
        """The minutes this week should stay under because the last four weeks had no lighter one; 0: not needed."""
        first = min((x["date"] for x in self.f.done), default=week)
        for i in range(1, LIGHT_AFTER + 1):
            w = shift(week, -7 * i)
            if self.half_week and w == monday(self.f.today.isoformat()):
                return 0  # nobody knows yet what this week becomes
            before = [volume(shift(w, -7 * j)) for j in range(1, 4)]
            if w < monday(first) or volume(w) < LIGHT_FROM * LIGHT or volume(w) <= LIGHT * sum(before) / 3:
                return 0
        usual = sum(volume(shift(week, -7 * i)) for i in range(1, 4)) / 3
        return round(usual * LIGHT) if usual >= LIGHT_FROM else 0

    # --- making it right --------------------------------------------------------------------------
    def repair(self, sessions: list[dict], easy) -> tuple[list[dict], list[Problem]]:
        """The sessions within the limits, and what was wrong. Only what isn't locked changes: shorter, easier or out.
        `easy(session, minutes)`: that day's session as an easy one."""
        sessions, found, stuck = list(sessions), {}, set()
        for _ in range(120):
            todo = next((p for p in self.problems(sessions) if p.key not in stuck), None)
            if not todo:
                break
            after = self._fix(sessions, todo, easy)
            if after == sessions:
                stuck.add(todo.key)
                continue
            found.setdefault(todo.key, todo)
            if todo.kind in ("week", "run_week", "light"):
                stuck.add(todo.key)  # once per week: what's left over is up to what can't be changed
            sessions = after
        return sessions, list(found.values())

    def _fix(self, sessions: list[dict], p: Problem, easy) -> list[dict]:
        def swap(old: dict, new: dict | None) -> list[dict]:
            return [new if s is old else s for s in sessions if s is not old or new]
        s = p.session
        if p.kind == "ill" or p.kind in ("hard", "many", "medical") and s.get("optional"):
            return swap(s, None)
        if p.kind in ("hard", "many", "medical"):
            return swap(s, easy(s, min(s["duration_minutes"], 60 if sport_of(s["sport"]) == "run" else 90)))
        if p.kind == "back":
            return swap(s, easy(s, min(s["duration_minutes"], EASY_AFTER_ILL)))
        if p.kind == "long":
            return swap(s, shorten(s, _five(p.limit), easy, self.is_hard(s)))
        # A week that's too full: optional sessions go first, then the easy ones get shorter, then all of them.
        week = [x for x in sessions if monday(x["date"]) == p.day and x["date"] >= self.f.today.isoformat()
                and not x.get("locked") and not x.get("test") and x["date"] not in self.f.races
                and (sport_of(x["sport"]) == "run" if p.kind == "run_week" else sport_of(x["sport"]) in LONG)]
        over = self._minutes(self._days(sessions), p.day, "run" if p.kind == "run_week" else "") - p.limit
        for x in reversed([x for x in week if x.get("optional")]):
            if over <= 0:
                break
            sessions = [y for y in sessions if y is not x]
            week.remove(x)
            over -= x["duration_minutes"]
        calm = [x for x in week if not self.is_hard(x)]
        cut = calm if sum(x["duration_minutes"] for x in calm) * 0.5 >= over else week
        total = sum(x["duration_minutes"] for x in cut)
        if over <= 0 or not total:
            return sessions
        part = max(0.5, 1 - over / total)
        for x in cut:
            minutes = _five(x["duration_minutes"] * part)
            new = shorten(x, minutes, easy, self.is_hard(x)) if minutes >= 20 else None
            sessions = [new if y is x else y for y in sessions if y is not x or new]
        return sessions


def _five(minutes: float) -> int:
    return int(minutes // 5 * 5)


def shorten(s: dict, minutes: int, easy, hard: bool) -> dict:
    """A shorter version of the same session: less of its longest easy part, then fewer repeats."""
    group = sport_of(s["sport"])
    lines, over = (s.get("description") or "").split("\n"), (s["duration_minutes"] - minutes) * 60
    if over <= 0:
        return s
    found = steps(s.get("description") or "", group)
    if not found or abs(sum(x.seconds * x.repeat for x in found) / 60 - s["duration_minutes"]) > 0.25 * s["duration_minutes"]:
        return easy(s, minutes)  # the text can't be cut reliably
    for x in sorted((x for x in found if x.repeat == 1), key=lambda x: (bool(x.hard), -x.seconds)):
        keep = 0 if len(found) == 1 else 600 if hard else 300
        cut = min(over, x.seconds - keep)
        if cut <= 0 or over <= 60:
            continue
        lines[x.line] = _resize(lines[x.line], (x.seconds - cut) / x.seconds)
        over -= cut
    for n, line in enumerate(lines):
        m = re.search(r"(\d+)(\s?x\s*)$", line, re.I)
        if not m or line.strip().startswith("-") or over <= 60:
            continue
        block, k = 0.0, n + 1
        while k < len(lines) and lines[k].strip().startswith("-"):
            block += sum(x.seconds for x in found if x.line == k)
            k += 1
        count = int(m[1])
        fewer = min(count - 1, max(1, round(over / block))) if block else 0
        if fewer > 0:
            lines[n] = f"{line[:m.start()]}{count - fewer}{m[2]}"
            over -= fewer * block
    if over > 300:
        return easy(s, minutes)
    return {**s, "duration_minutes": minutes, "description": "\n".join(lines)}


def _resize(line: str, part: float) -> str:
    """'- 90m Z2 Pace' at 2/3 -> '- 60m Z2 Pace'; the same for a distance."""
    head = re.match(r"\s*-\s*", line).group()
    body = line[len(head):]
    if not STEP_TIME.match(body) and not STEP_DIST.match(body):
        return line
    if m := STEP_DIST.match(body):
        size = float(m[1].replace(",", ".")) * part
        size = f"{max(0.5, round(size * 2) / 2):g}" if m[2].lower() == "km" else str(max(50, round(size / 50) * 50))
        return f"{head}{size}{m[2]}{body[m.end():]}"
    m = STEP_TIME.match(body)
    seconds = (float(m[1] or 0) * 3600 + int(m[2] or 0) * 60 + int(m[3] or 0)) * part
    return f"{head}{max(1, round(seconds / 60))}m{body[m.end():]}"


class GuardMixin:
    """Part of Staff."""

    _thresholds_seen: dict = {}
    BACK_MIN, BACK_MAX = 3, 7  # easy days after an illness: as long as it took, within these

    async def safety_facts(self, today: date) -> Facts:
        f = Facts(today)
        try:
            acts = await self.iv.activities((today - timedelta(days=63)).isoformat(), today.isoformat())
            for a in acts:
                day = (a.get("start_date_local") or "")[:10]
                if day:
                    hard = (a.get("icu_intensity") or 0) >= 90 or (a.get("icu_rpe") or a.get("perceived_exertion") or 0) >= 8
                    f.done.append({"date": day, "group": sport_of(a.get("type")), "minutes": (a.get("moving_time") or 0) / 60,
                                   "hard": hard and sport_of(a.get("type")) in LONG})
            month_ago = (today - timedelta(days=28)).isoformat()
            hidden = [d for d in getattr(self.iv, "hidden", None) or [] if d >= month_ago]
            f.known = any(x["group"] in LONG for x in f.done) and not hidden
        except Exception:
            log.warning("No training history for the safety limits", exc_info=True)
        try:
            for s in (await self.iv.athlete_profile()).get("sportSettings") or []:
                group = next((g for g in (sport_of(t) for t in s.get("types") or []) if g in LONG), "")
                if group and s.get("threshold_pace"):
                    f.speeds.setdefault(group, s["threshold_pace"])
                if group == "bike" and s.get("ftp"):
                    f.ftp = f.ftp or s["ftp"]
        except Exception:
            log.warning("No thresholds for the safety limits", exc_info=True)
        f.races = {r["date"] for r in self.races()}
        f.ill_until, f.easy_until = self._ill_days(today)
        f.medical = self.medical_hold()
        self._thresholds_seen = {**f.speeds, **({"bike": f.ftp} if f.ftp else {})}
        return f

    def _ill_days(self, today: date) -> tuple[str, str]:
        """(no training up to and including, nothing hard up to and including) because of an illness."""
        ill = self.active_illness()
        if ill:
            until = ill.get("until") or ""
            return until, (max(today, date.fromisoformat(until[:10]) if until else today)
                           + timedelta(days=self.BACK_MIN)).isoformat()
        easy = ""
        for e in self.store.log_entries(("resolved",)):
            if e["kind"] != "illness" or not e.get("resolved_date") or not e.get("start_date"):
                continue
            better = date.fromisoformat(e["resolved_date"][:10])
            took = (better - date.fromisoformat(e["start_date"][:10])).days
            easy = max(easy, (better + timedelta(days=min(self.BACK_MAX, max(self.BACK_MIN, took)))).isoformat())
        return "", easy if easy >= today.isoformat() else ""

    async def limits_text(self, f: Facts, start: date) -> str:
        """The limits for the coaches, with the numbers for the first week: better known beforehand than corrected."""
        ahead = await self._around(f.today, start - timedelta(days=1), set()) if start > f.today else []
        g, week = Guard(f, ahead), monday(start.isoformat())
        items = g._days(ahead)
        lines = [f"- No hard sessions on two days in a row (swimming aside), and at most {MAX_HARD} a week."]
        if f.known:
            total, usual = g.week_limit(lambda w: g._minutes(items, w), week, WEEK_FLOOR, WEEK_STEP, WEEK_MEAN)
            lines.append(f"- Week of {week}: at most {total / 60:.1f} h of swimming, cycling and running together, what is already "
                         f"done that week included (the last weeks: {usual / 60:.1f} h on average). Each week after that at most "
                         "10% more than the biggest of the four weeks before it.")
            if any(x["group"] == "run" for x in f.done):
                total, _ = g.week_limit(lambda w: g._minutes(items, w, "run"), week, RUN_FLOOR, RUN_STEP, RUN_MEAN)
                lines.append(f"- Running in that week: at most {total / 60:.1f} h.")
            for group, label in (("run", "run"), ("bike", "ride"), ("swim", "swim")):
                if any(x["group"] == group for x in f.done):
                    limit, longest = g.long_limit(items, group, start.isoformat())
                    lines.append(f"- Longest {label}: at most {limit} min now (longest of the last six weeks: {longest} min).")
            lines.append(f"- After at most {LIGHT_AFTER} weeks a lighter one: {LIGHT:.0%} or less of the weeks before it.")
            if light := g._light_due(lambda w: g._minutes(items, w), week):
                lines.append(f"- The week of {week} has to be that lighter week: at most {light / 60:.1f} h.")
        if f.ill_until:
            lines.append(f"- Ill: no training up to and including {f.ill_until}.")
        if f.easy_until:
            lines.append(f"- Because of an illness: nothing hard and at most {EASY_AFTER_ILL} min a session up to and including "
                         f"{f.easy_until}.")
        if f.medical:
            lines.append(f"- No hard sessions or tests until a doctor has cleared them (profile: {f.medical}).")
        return prompts.SAFETY_LIMITS.format(limits="\n".join(lines))

    async def _around(self, today: date, last: date, skip: set) -> list[dict]:
        """What else is in the calendar from today up to `last`: the athlete's own sessions, and the coach's sessions that
        aren't being looked at (`skip`: their days are). Not to be changed here, but they count."""
        out = []
        own = coach_event_ids(self.store)
        try:
            for e in await self.iv.events(today.isoformat(), last.isoformat()):
                if e.get("category") == "WORKOUT" and str(e.get("id")) not in own:
                    out.append({"date": event_days(e)[0], "sport": e.get("type") or "", "name": e.get("name") or "",
                                "duration_minutes": round((e.get("moving_time") or 0) / 60),
                                "description": e.get("description") or "", "locked": True, "_event": str(e.get("id"))})
        except Exception:
            log.warning("The calendar couldn't be read for the safety limits", exc_info=True)
        done = await self.done_today(today) if today.isoformat() not in skip else set()
        for n in range((last - today).days + 1):
            day = (today + timedelta(days=n)).isoformat()
            if day not in skip:
                rows = {w["event_id"]: w for w in self.store.scheduled_on(day)}  # a fixed one can be in several plans
                out += [self._as_session(w, locked=True) for w in rows.values() if n or sport_of(w["sport"]) not in done]
        return out

    def _as_session(self, w, locked: bool = False) -> dict:
        return {"date": w["date"], "sport": w["sport"], "name": w["name"], "duration_minutes": w["duration_min"],
                "purpose": w["purpose"] or "", "description": w["description"] or "", "optional": bool(w["optional"]),
                "locked": locked, "test": bool(self.test_sport(w["name"])), "_id": w["id"]}

    async def make_safe(self, workouts: list[dict], start: date, end: date, today: date, f: Facts,
                        again=None) -> tuple[list[dict], str, bool]:
        """A plan held against the limits. What doesn't fit goes back to the head coach once (`again(problems)`: his
        corrected sessions, or None); what is still wrong then is made shorter or easier here. Returns the plan, what to
        tell the athlete about it, and whether it's the head coach's second version."""
        guard, second = Guard(f), False
        days = {(start + timedelta(days=n)).isoformat() for n in range((end - start).days + 1)}
        linked = {w.get("event_id") for w in workouts} - {None}  # a fixed session the athlete put in himself
        around = [s for s in await self._around(today, end, days) if s.get("_event") not in linked]

        def judged(ws: list[dict]) -> list[dict]:
            return around + [{**w, "locked": bool(w.get("fixed")), "test": bool(self.test_sport(w["name"]))} for w in ws]
        wrong = guard.problems(judged(workouts))
        if wrong and again:
            log.info("The plan goes over the safety limits: %s", [p.key for p in wrong])
            try:
                better = await again(wrong)
            except Exception:
                log.warning("Asking for a safer plan failed; adjusting it here", exc_info=True)
                better = None
            if better and len(guard.problems(judged(better))) < len(wrong):
                workouts, second = better, True
        before = judged(workouts)
        fixed, found = guard.repair(before, self.easy_session)
        others = {id(s) for s in around}
        out = [{k: v for k, v in s.items() if k not in ("locked", "test", "hard")} for s in fixed if id(s) not in others]
        return sorted(out, key=lambda w: w["date"]), self.safety_note(guard, found, before, fixed), second

    def problems_text(self, wrong: list[Problem]) -> str:
        """For the head coach."""
        h = lambda m: f"{m / 60:.1f} h"  # noqa: E731
        out = []
        for p in wrong:
            name = f"{self.day_label(p.session['date'])} {p.session['name']}" if p.session else ""
            out.append("- " + {
                "ill": f"{name}: the athlete is ill then. No training that day.",
                "back": f"{name}: too soon after the illness. Easy and at most {p.limit} min.",
                "medical": f"{name}: hard, while a doctor has to clear the athlete first. Make it easy.",
                "hard": f"{name}: a hard session right next to another hard day. Make it easy, or move it.",
                "many": f"Week of {p.day}: {p.was} hard sessions, at most {p.limit}. Make one easy (e.g. {name}).",
                "long": f"{name}: {p.was} min, at most {p.limit} min" + (f" (longest lately: {p.usual} min)." if p.usual else "."),
                "run_week": f"Week of {p.day}: {h(p.was)} of running, at most {h(p.limit)} (usually {h(p.usual)}).",
                "week": f"Week of {p.day}: {h(p.was)} in all, at most {h(p.limit)} (usually {h(p.usual)}).",
                "light": f"Week of {p.day}: {h(p.was)}, but a lighter week is due: at most {h(p.limit)}.",
            }[p.kind])
        return "\n".join(out)

    def safety_note(self, guard: Guard, found: list[Problem], before: list[dict], after: list[dict]) -> str:
        """For the athlete: what was made lighter and why. A week says enough; not each session in it as well."""
        lines, then, items = [], guard._days(before), guard._days(after)
        weeks = {p.day for p in found if p.kind in ("week", "light")}
        for p in found:
            if p.kind == "run_week" and p.day in weeks or p.kind == "week" and any(
                    x.kind == "light" and x.day == p.day for x in found):
                continue
            if p.kind == "long" and monday(p.day) in weeks | {x.day for x in found if x.kind == "run_week"}:
                continue
            if p.kind in ("week", "run_week", "light"):
                group = "run" if p.kind == "run_week" else ""
                now = self.t.hours(guard._minutes(items, p.day, group))
                text = {"week": "Week of {day}: from {was} to {now} hours. You trained about {usual} hours a week lately.",
                        "run_week": "Running in the week of {day}: from {was} to {now} hours. You ran about {usual} hours a "
                                    "week lately.",
                        "light": "Week of {day}: a lighter week, from {was} to {now} hours, after four weeks in a row "
                                 "without one."}[p.kind]
                line = self.t(text, day=self.t.day(p.day), was=self.t.hours(guard._minutes(then, p.day, group)), now=now,
                              usual=self.t.hours(p.usual))
            else:
                line = self._about(p)
            if line not in lines:
                lines.append(line)
        return "🛡️ " + self.t("Safety check: I made this lighter.") + "\n" + "\n".join(f"• {x}" for x in lines) if lines else ""

    def _about(self, p: Problem) -> str:
        texts = {"ill": "{name} on {day} is out: you're ill then.",
                 "back": "{name} on {day} is short and easy: you're only just getting over being ill.",
                 "medical": "{name} on {day} is easy: your profile says \"{medical}\" and I don't see a doctor's OK. Do you have "
                            "that? Tell me.",
                 "hard": "{name} on {day} is easy: it was right next to another hard day.",
                 "many": "{name} on {day} is easy: there were more than three hard sessions that week.",
                 "long": "{name} on {day}: {limit} instead of {was} minutes. Your longest lately was {usual}."
                 if p.usual else "{name} on {day}: {limit} instead of {was} minutes."}
        return self.t(texts[p.kind], name=p.session["name"], day=self.t.day(p.session["date"]), limit=_five(p.limit), was=p.was,
                      usual=p.usual, medical=self.medical_hold())

    def warning(self, wrong: list[Problem]) -> str:
        """For what the athlete asked for himself: it happens, but not without a word about it."""
        texts = {"ill": "you're ill on {day}", "back": "you've only just been ill",
                 "medical": "I don't see a doctor's OK for hard sessions in your profile",
                 "hard": "{name} on {day} is right next to another hard day",
                 "many": "there are more than three hard sessions in the week of {day}",
                 "long": "{name} is {was} minutes, and your longest lately was {usual}",
                 "run_week": "you'd run {hours} hours in the week of {day}, and about {average} is what you're used to",
                 "week": "you'd train {hours} hours in the week of {day}, and about {average} is what you're used to",
                 "light": "the week of {day} should have been a lighter one"}
        parts = []
        for p in wrong:
            text = self.t(texts[p.kind], name=(p.session or {}).get("name", ""), day=self.t.day(p.day), was=p.was, usual=p.usual,
                          hours=self.t.hours(p.was), average=self.t.hours(p.usual))
            if text not in parts:
                parts.append(text)
        return self.t("⚠️ Take care: {what}. I did what you asked; ease off if it feels like too much.",
                      what="; ".join(parts[:3])) if parts else ""

    def easy_session(self, s: dict, minutes: int) -> dict:
        """The same day and sport, easy."""
        group = sport_of(s["sport"])
        by_heart = "heart" in (self.targets.get(group) or "")
        known = self._thresholds_seen.get(group)
        target = "Z2 HR" if by_heart else ("60-70%" if group == "bike" else "Z2 Pace") if known else self.t("easy")
        name = {"run": "Easy run", "bike": "Easy ride", "swim": "Easy swim"}.get(group, "Easy session")
        minutes = max(20, _five(minutes))
        return {**s, "name": self.t(name), "duration_minutes": minutes, "description": f"- {minutes}m {target}",
                "purpose": self.t("Easy on purpose, so your body can recover and adapt."), "hard": False}

    async def safe_changes(self, changes, rows: list, today: date, until: date, asked: bool) -> tuple[list, str]:
        """Changes to sessions in the calendar, held against the limits. What the coach thought of himself is kept within
        them; what the athlete asked for happens, with a warning. Returns the changes and what to say about it."""
        changes = [c for c in changes if isinstance(c, dict)] if isinstance(changes, list) else []
        if not any(c.get("action") in ("move", "change", "add") for c in changes):
            return changes, ""
        f = await self.safety_facts(today)
        guard, by_id = Guard(f), {w["id"]: w for w in rows}
        ids = {w["event_id"] for w in rows}
        around = [s for s in await self._around(today, until, set())
                  if s.get("_id") not in by_id and self._event_of(s) not in ids]
        ahead = [w for w in rows if w["date"] >= today.isoformat()]  # a missed session counts only once it's caught up
        missed = {w["id"] for w in rows} - {w["id"] for w in ahead}
        before = around + [self._as_session(w, locked=False) for w in ahead]
        after = {w["id"]: self._as_session(w, locked=True) for w in ahead}
        added = []
        for n, c in enumerate(changes):
            w = by_id.get(self._entry_id(c.get("id")))
            if c.get("action") == "remove" and w:
                after.pop(w["id"], None)
            elif c.get("action") in ("move", "change") and w and (w["id"] in after or w["id"] in missed):
                new = self._merged(c, w, today, until, move_only=c["action"] == "move" or self._is_own(w))
                if new:
                    after[w["id"]] = {**self._as_session({**dict(w), **new}), "_change": n}
            elif c.get("action") == "add":
                added += [{**x, "locked": False, "test": bool(self.test_sport(x["name"])), "_change": n}
                          for x in self._clean_workouts([{**c, "optional": False, "flexible_until": ""}], today, until)]
        sessions = around + list(after.values()) + added
        known = {p.key: p.was for p in guard.problems(before)}
        worse = [p for p in guard.problems(sessions) if p.key not in known or p.was > known[p.key]]
        if not worse:
            return changes, ""
        if asked:
            return changes, self.warning(worse)
        fixed, found = guard.repair(sessions, self.easy_session)
        kept = {s["_change"]: s for s in fixed if "_change" in s}
        out = []
        for n, c in enumerate(changes):
            touched = next((s for s in sessions if s.get("_change") == n), None)
            if touched is None or kept.get(n) is touched:
                out.append(c)
            elif n in kept:
                s = kept[n]
                out.append({**c, "action": "add" if c["action"] == "add" else "change",
                            **{k: s[k] for k in ("date", "sport", "name", "duration_minutes", "purpose", "description")}})
        return out, self.safety_note(guard, found, sessions, fixed)

    def _event_of(self, s: dict) -> str | None:
        if s.get("_event"):  # a session of the athlete's own
            return s["_event"]
        row = self.store.workout(s["_id"]) if s.get("_id") else None
        return row["event_id"] if row else None
