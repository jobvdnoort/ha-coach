"""1.8: threshold tests. Every six to eight weeks the coach plans a test per sport, reads the result from the session, and
proposes the new threshold. After a yes it goes into intervals.icu, so zones and targets fit the athlete again."""

import logging
import re
from datetime import date, timedelta

from . import prompts
from .datapack import _mmss
from .guard import LONG, Guard, monday, shift, sport_of

log = logging.getLogger(__name__)

TEST_NAMES = {"run": "Threshold test run", "bike": "FTP test bike", "swim": "CSS test swim"}
TEST_WORDS = re.compile(r"threshold test|drempeltest|ftp.?test|css.?test", re.I)
TEST_MINUTES = {"run": 46, "bike": 51, "swim": 40}
TYPES = {"run": "Run", "bike": "Ride", "swim": "Swim"}  # the activity type to find the sport's settings with
PART = 0.95  # threshold as a part of the average over 20 minutes
SANE = {"run": (1.8, 6.6), "bike": (50, 480), "swim": (0.45, 2.0)}  # m/s, W, m/s


class FitnessMixin:
    """Part of Staff."""

    TEST_EVERY, TEST_APART = 42, 14  # days between two tests of a sport, and between two tests at all
    TEST_MIN_SESSIONS = 4  # in the last four weeks: only for sports the athlete really trains
    TEST_LOOK = 3  # days back in which a finished test is looked for
    TEST_TRIES = 3

    # --- planning a test --------------------------------------------------------------------
    @staticmethod
    def test_sport(name: str | None) -> str:
        """The sport when this is a threshold test of ours, else empty."""
        if not TEST_WORDS.search(name or ""):
            return ""
        low = name.lower()
        return "swim" if "css" in low else "bike" if "ftp" in low or "fiets" in low or "bike" in low else "run"

    def fitness_tests(self) -> list[dict]:
        return self.store.get("fitness_tests", [])

    def _last_test(self, sport: str = "") -> str:
        """The day of the last test (of this sport), planned ones included. A race counts for its sport."""
        days = [t["date"] for t in self.fitness_tests() if not sport or t["sport"] == sport]
        if sport:
            days += [r["date"] for r in self.races() if sport_of(self.RACE_TYPE.get(r["sport"], "")) == sport
                     and r.get("priority", "A") in ("A", "B") and r["sport"] != "Triathlon"
                     and r["date"] <= self.today().isoformat()]
        return max(days, default="")

    def test_due(self, start: date, end: date, f) -> tuple[str, str] | None:
        """(sport, first possible day) when a test belongs in this period, else None."""
        if (end - start).days < 6 or not f.known or f.easy_until or f.medical:
            return None
        if any(e["kind"] == "injury" for e in self.store.log_entries(("active",))):
            return None
        if any(g.get("start_test") and not (g.get("start") or {}).get("test_result") for g in self.active_goals()):
            return None  # the start test of a goal comes first
        month_ago, planned = (f.today - timedelta(days=28)).isoformat(), []
        for w in self.store.db.execute("SELECT date, name FROM workouts WHERE event_id IS NOT NULL AND date>=?",
                                       (f.today.isoformat(),)):
            if self.test_sport(w["name"]) and not start.isoformat() <= w["date"] <= end.isoformat():
                planned.append((w["date"], self.test_sport(w["name"])))
        due = []
        for sport in LONG:
            sessions = [x for x in f.done if x["group"] == sport and x["date"] >= month_ago]
            if len(sessions) < self.TEST_MIN_SESSIONS or sport == "bike" and not f.ftp:  # without a power meter no FTP test
                continue
            last = max([self._last_test(sport)] + [d for d, s in planned if s == sport])
            any_last = max([self._last_test()] + [d for d, _ in planned])
            first = max(shift(start.isoformat(), 2), shift(last, self.TEST_EVERY) if last else "",
                        shift(any_last, self.TEST_APART) if any_last else "")
            if first <= end.isoformat():
                due.append((last, -sum(x["minutes"] for x in sessions), sport, first))
        return min(due)[2:] if due else None

    def test_request(self, due: tuple[str, str] | None) -> str:
        """For the head coach, with a plan."""
        if not due:
            return ""
        sport, first = due
        last = self._last_test(sport)
        return prompts.TEST_DUE.format(sport=sport, name=self.t(TEST_NAMES[sport]), minutes=TEST_MINUTES[sport], first=first,
                                       last=f"the last one was on {last}" if last else "there hasn't been one yet")

    def place_test(self, workouts: list[dict], due: tuple[str, str] | None, f) -> list[dict]:
        """The test in the plan: where the head coach put it, or else instead of a hard session in the lightest week. With
        the standard protocol, so every test can be compared with the one before."""
        if not due:
            return workouts
        sport, first = due
        guard = Guard(f)
        mine = [w for w in workouts if sport_of(w["sport"]) == sport and not w.get("fixed") and w["date"] >= first
                and self._good_test_day(w["date"])]
        week = lambda w: guard._minutes(guard._days(workouts), monday(w["date"]))  # noqa: E731
        chosen = next((w for w in mine if self.test_sport(w["name"])), None) or min(
            (w for w in mine if guard.is_hard(w) and not w.get("optional")), default=None,
            key=lambda w: (week(w), w["date"]))
        if chosen is None:
            return workouts
        out = []
        for w in workouts:
            if w is chosen:
                out.append({**w, **self.test_session(sport), "flexible_until": "", "optional": False, "optional_condition": ""})
            elif not (self.test_sport(w["name"]) == sport and not w.get("fixed")):  # never two of them
                out.append(w)
        return out

    def _good_test_day(self, day: str) -> bool:
        """Not in the last days before a race, nor just after one."""
        for r in self.races():
            days = (date.fromisoformat(r["date"]) - date.fromisoformat(day)).days
            if -5 <= days <= {"A": 10, "B": 6}.get(r.get("priority", "A"), 2):
                return False
        return True

    def test_session(self, sport: str) -> dict:
        t = self.t
        if sport == "swim":
            text = [t("Warm-up"), f"- 300mtr {t('easy')}", "", t("Test"), f"- 400mtr {t('as fast as you can hold')}",
                    f"- 5m {t('rest')}", f"- 200mtr {t('as fast as you can hold')}", "", t("Cool-down"), f"- 200mtr {t('easy')}"]
        else:
            warm, cool = (12, 10) if sport == "run" else (15, 10)
            text = [t("Warm-up"), f"- {warm}m {t('easy')}", "", f"{t('Short and quick')} 3x",
                    *(("- 20s " + t("quick"), "- 1m " + t("easy")) if sport == "run" else
                      ("- 1m " + t("quick"), "- 1m " + t("easy"))), "",
                    t("Test"), f"- 20m {t('as hard as you can hold evenly')}", "", t("Cool-down"), f"- {cool}m {t('easy')}"]
        why = {"run": "The average pace of the 20 minutes gives your threshold pace, and with it all your pace zones.",
               "bike": "The average power of the 20 minutes gives your FTP, and with it all your power zones.",
               "swim": "Your times for 400 and 200 metres give your threshold pace in the water."}[sport]
        return {"name": t(TEST_NAMES[sport]), "sport": TYPES[sport], "duration_minutes": TEST_MINUTES[sport],
                "description": "\n".join(text),
                "purpose": t(why) + " " + t("Start calmly, on a flat course, and only when you feel well and rested. Not a good day? "
                                            "Tell me and we move it.")}

    # --- the result -------------------------------------------------------------------------------
    async def read_tests(self, today: date) -> list[dict]:
        """Tests done in the last days that weren't read yet. Each comes back once: with a result, or as unclear."""
        out = []
        for n in range(self.TEST_LOOK, -1, -1):
            day = (today - timedelta(days=n)).isoformat()
            for sport in {s for w in self.store.scheduled_on(day) if (s := self.test_sport(w["name"]))}:
                tests = self.fitness_tests()
                if any(t["date"] == day and t["sport"] == sport for t in tests):
                    continue
                acts = [a for a in await self.iv.activities(day, day) if sport_of(a.get("type")) == sport]
                if not acts:
                    continue
                a = await self.activity_with_intervals(str(max(acts, key=lambda a: a.get("moving_time") or 0)["id"]))
                value = self._from_blocks(a, sport) or (await self._from_streams(str(a.get("id")), sport)
                                                        if sport != "swim" else 0)
                old, _ = await self._threshold(sport)
                if not self._plausible(value, old, sport):
                    tries = self.store.get("test_tries", {})
                    tries = {f"{day}:{sport}": tries.get(f"{day}:{sport}", 0) + 1}
                    self.store.set("test_tries", tries)
                    if tries[f"{day}:{sport}"] < self.TEST_TRIES:
                        continue  # intervals.icu may still be working on it
                    value = 0
                out.append(self._save_test({"id": max((t["id"] for t in tests), default=0) + 1, "date": day, "sport": sport,
                                            "old": old, "new": value, "state": self._test_state(value, old)}))
        return out

    @staticmethod
    def _test_state(value: float, old: float) -> str:
        if not value:
            return "unclear"
        return "same" if old and abs(value / old - 1) < 0.01 else "open"

    @staticmethod
    def _plausible(value: float, old: float, sport: str) -> bool:
        low, high = SANE[sport]
        return bool(value) and low <= value <= high and (not old or 0.75 <= value / old <= 1.3)

    def _save_test(self, test: dict) -> dict:
        self.store.set("fitness_tests", ([t for t in self.fitness_tests() if t["id"] != test["id"]] + [test])[-60:])
        return test

    @staticmethod
    def _from_blocks(a: dict, sport: str) -> float:
        """From the laps: the 20-minute block, or the 400 and the 200 metres."""
        blocks = []
        for i in a.get("icu_intervals") or []:
            seconds, meters = i.get("moving_time") or i.get("elapsed_time") or 0, i.get("distance") or 0
            if seconds:
                blocks.append((seconds, meters, meters / seconds, i.get("average_watts") or 0))
        if sport == "swim":
            long = [b[0] * 400 / b[1] for b in blocks if 375 <= b[1] <= 425]
            short = [b[0] * 200 / b[1] for b in blocks if 180 <= b[1] <= 220]
            return round(200 / (min(long) - min(short)), 4) if long and short and min(long) > min(short) else 0
        test = [b[3] if sport == "bike" else b[2] for b in blocks if 1110 <= b[0] <= 1320]
        return _threshold_of(max(test), sport) if test else 0

    async def _from_streams(self, act_id: str, sport: str) -> float:
        """The best 20 minutes of the recording, when the watch made no lap of it."""
        try:
            streams = await self.iv.streams(act_id, ["time", "watts" if sport == "bike" else "distance"])
            seconds, values = streams["time"], streams["watts" if sport == "bike" else "distance"]
        except Exception:
            log.info("No recording of the test %s to read", act_id, exc_info=True)
            return 0
        n = min(len(seconds), len(values))
        total, run = [], 0.0  # metres, or joules, from the start
        for k in range(n):
            if sport == "bike":
                run += (values[k] or 0) * (seconds[k] - seconds[k - 1] if k else 0)
            else:
                run = values[k] if values[k] is not None else run
            total.append(run)
        best, first = 0.0, 0
        for k in range(n):
            while seconds[k] - seconds[first] > 1200:
                first += 1
            took = seconds[k] - seconds[first]
            if took >= 1170:
                best = max(best, (total[k] - total[first]) / took)
        return _threshold_of(best, sport) if best else 0

    async def _threshold(self, sport: str) -> tuple[float, object]:
        """(the threshold in intervals.icu, the number of that sport's settings)."""
        try:
            for s in (await self.iv.athlete_profile()).get("sportSettings") or []:
                if TYPES[sport] in (s.get("types") or []):
                    return s.get("ftp" if sport == "bike" else "threshold_pace") or 0, s.get("id")
        except Exception:
            log.warning("Could not read the threshold", exc_info=True)
        return 0, None

    def threshold_text(self, value: float, sport: str) -> str:
        if not value:
            return "?"
        return f"{value:.0f} W" if sport == "bike" else \
            f"{_mmss(1000 / value)}/km" if sport == "run" else f"{_mmss(100 / value)}/100m"

    def unclear_test(self, today: date) -> dict | None:
        since = (today - timedelta(days=2)).isoformat()
        return next((t for t in reversed(self.fitness_tests()) if t["state"] == "unclear" and t["date"] >= since), None)

    def test_answer(self, text: str, today: date) -> dict | None:
        """The athlete tells the average himself, because it couldn't be read: "4:45", "245 watt", "6:40 en 3:05"."""
        test = self.unclear_test(today)
        if not test:
            return None
        sport, value = test["sport"], 0.0
        text = re.sub(r"\b(om|rond|tegen|voor|na|vanaf|at|around|by|before|after|from)\s+\d{1,2}:\d\d", "", text, flags=re.I)  # o'clock
        times = [int(m) * 60 + int(s) for m, s in re.findall(r"(?<![\d:])(\d{1,2}):([0-5]\d)(?![\d:])", text)]
        if sport == "bike":
            m = re.search(r"\b(\d{2,3})\s*(?:w\b|watt)", text, re.I)
            value = _threshold_of(float(m[1]), sport) if m else 0
        elif sport == "run" and len(times) == 1:
            value = _threshold_of(1000 / times[0], sport) if times[0] else 0
        elif sport == "swim" and len(times) == 2 and max(times) > min(times):
            value = round(200 / (max(times) - min(times)), 4)
        if not self._plausible(value, test["old"], sport):
            return None
        return self._save_test({**test, "new": value, "state": self._test_state(value, test["old"])})

    async def set_threshold(self, test_id: int, yes: bool) -> tuple[dict | None, bool]:
        """After the athlete's answer. Returns (the test, whether it is in intervals.icu now)."""
        test = next((t for t in self.fitness_tests() if t["id"] == test_id and t["state"] in ("open", "failed")), None)
        if not test:
            return None, False
        if not yes:
            return self._save_test({**test, "state": "kept"}), False
        done = False
        try:
            _, settings = await self._threshold(test["sport"])
            if settings is not None:
                key = "ftp" if test["sport"] == "bike" else "threshold_pace"
                await self.iv.update_sport_settings(settings, {key: test["new"]})
                now, _ = await self._threshold(test["sport"])  # what counts is what intervals.icu has now
                done = bool(now) and abs(now / test["new"] - 1) < 0.01
        except Exception:
            log.warning("The new threshold couldn't be put in intervals.icu", exc_info=True)
        return self._save_test({**test, "state": "set" if done else "failed"}), done

    def tests_text(self) -> str:
        """For the coaches."""
        last = {t["sport"]: t for t in self.fitness_tests() if t.get("new")}
        words = {"open": "waiting for the athlete's OK", "failed": "not in intervals.icu yet: use this value", "set": "in use",
                 "same": "unchanged", "kept": "the athlete kept the old value"}
        return "\n".join(f"- {t['sport']} {t['date']}: {self.threshold_text(t['new'], s)} (was "
                         f"{self.threshold_text(t['old'], s)}; {words.get(t['state'], '')})" for s, t in last.items()) or "(none yet)"


def _threshold_of(average: float, sport: str) -> float:
    return round(average * PART) if sport == "bike" else round(average * PART, 4)
