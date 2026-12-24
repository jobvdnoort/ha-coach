"""1.8: threshold tests. Every six to eight weeks the coach plans a test per sport, reads the result from the session, and
proposes the new threshold. After a yes it goes into intervals.icu, so zones and targets fit the athlete again."""

import json
import logging
import re
import time
from datetime import date, timedelta

from . import prompts
from .datapack import _mmss, summarize_activity
from .guard import LONG, Guard, monday, shift, sport_of

log = logging.getLogger(__name__)

TEST_NAMES = {"run": "Threshold test run", "bike": "FTP test bike", "swim": "CSS test swim"}
TEST_WORDS = re.compile(r"threshold test|drempeltest|ftp.?test|css.?test", re.I)
TEST_MINUTES = {"run": 46, "bike": 51, "swim": 40}
TYPES = {"run": "Run", "bike": "Ride", "swim": "Swim"}  # the activity type to find the sport's settings with
PART = 0.95  # threshold as a part of the average over 20 minutes
EVEN = {"run": 0.88, "bike": 0.8}  # the weakest 3 minutes of an evenly held test, as a part of its average
# What may stand around the number in a message that is only the answer to "what was your average?".
FILLERS = re.compile(r"\b(het|was|dat|mijn|gemiddelde?|ongeveer|rond|zo'n|denk|ik|ca|circa|over|de|20|twintig|min|minuten|en|op|per|km|k|it|my|"
                     r"the|average|avg|about|around|i|think|for|minutes|and|m|meter|metres|meters|200|400)\b|[\W_]", re.I)
SANE = {"run": (1.8, 6.6), "bike": (50, 480), "swim": (0.45, 2.0)}  # m/s, W, m/s


class FitnessMixin:
    """Part of Staff."""

    TEST_EVERY, TEST_APART = 42, 14  # days between two tests of a sport, and between two tests at all
    TEST_MIN_SESSIONS = 4  # in the last four weeks: only for sports the athlete really trains
    TEST_LOOK = 3  # days back in which a finished test is looked for
    TEST_TRIES = 3
    TEST_AGAIN = 5  # days at least between a test that was cut short and a new one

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
        """The day of the last test (of this sport). A race counts for its sport, a test that was cut short doesn't."""
        days = [t["date"] for t in self.fitness_tests() if t["state"] != "cut_short" and (not sport or t["sport"] == sport)]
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
        cut = max((t["date"] for t in self.fitness_tests() if t["state"] == "cut_short"), default="")
        due = []
        for sport in LONG:
            sessions = [x for x in f.done if x["group"] == sport and x["date"] >= month_ago]
            if len(sessions) < self.TEST_MIN_SESSIONS or sport == "bike" and not f.ftp:  # without a power meter no FTP test
                continue
            last = max([self._last_test(sport)] + [d for d, s in planned if s == sport])
            any_last = max([self._last_test()] + [d for d, _ in planned])
            first = max(shift(start.isoformat(), 2), shift(last, self.TEST_EVERY) if last else "",
                        shift(any_last, self.TEST_APART) if any_last else "", shift(cut, self.TEST_AGAIN) if cut else "")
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
        """Tests done in the last days that weren't read yet. Each comes back once: with a result, as cut short, or as
        unclear. When the recording holds no complete test, the staff judges it with what the athlete said about it."""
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
                act_id = str(max(acts, key=lambda a: a.get("moving_time") or 0)["id"])
                a = await self.activity_with_intervals(act_id)
                old, _ = await self._threshold(sport)
                recording = await self._recording(act_id, sport) if sport != "swim" else {}
                value = 0 if recording.get("uneven") else self._from_blocks(a, sport) or recording.get("value", 0)
                test = {"id": max((t["id"] for t in tests), default=0) + 1, "date": day, "sport": sport, "old": old, "act": act_id}
                if self._plausible(value, old, sport):
                    out.append(self._save_test({**test, "new": value, "state": self._test_state(value, old)}))
                    continue
                if not recording and not a.get("icu_intervals"):
                    tries = self.store.get("test_tries", {})
                    tries = {f"{day}:{sport}": tries.get(f"{day}:{sport}", 0) + 1}
                    self.store.set("test_tries", tries)
                    if tries[f"{day}:{sport}"] < self.TEST_TRIES:
                        continue  # intervals.icu may still be working on it
                row = self.store.activity(act_id)
                if n < self.TEST_LOOK and row and row["state"] in ("queued", "asked"):
                    continue  # first hear how it went
                if judged := await self.judge_test(test, a, recording):
                    out.append(self._save_test(judged))
        # What the athlete said since a test that couldn't be judged may make it clear after all.
        test = self.unclear_test(today)
        if test and test not in out and self.store.athlete_spoke_since(test.get("judged", 0)):
            if judged := await self._judge_again(test):
                self._save_test(judged)
                if judged["state"] != "unclear":  # asked already
                    out.append(judged)
        return out

    async def _judge_again(self, test: dict) -> dict | None:
        act_id = test.get("act")
        if not act_id:  # read by version 1.8.0, which didn't keep it
            acts = [a for a in await self.iv.activities(test["date"], test["date"]) if sport_of(a.get("type")) == test["sport"]]
            if not acts:
                return None
            act_id = str(max(acts, key=lambda a: a.get("moving_time") or 0)["id"])
        recording = await self._recording(act_id, test["sport"]) if test["sport"] != "swim" else {}
        return await self.judge_test({**test, "act": act_id}, await self.activity_with_intervals(act_id), recording)

    async def judge_test(self, test: dict, a: dict, recording: dict) -> dict | None:
        """A test without a complete result in the recording: was it cut short, and what does it say then? Weighs the
        recording together with what the athlete told. None when the AI can't be reached: then the next round tries again.
        A new threshold only ever comes from a complete test, and the sum is made here, not by the AI."""
        started, sport, row = time.time(), test["sport"], self.store.activity(test["act"])
        midnight = self.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        days = (self.today() - date.fromisoformat(test["date"])).days
        ahead = [f"{w['date']} {w['name']}" for w in self.store.db.execute(
            "SELECT date, name FROM workouts WHERE event_id IS NOT NULL AND date>? ORDER BY date", (self.today().isoformat(),))
            if self.test_sport(w["name"]) == sport]
        task = prompts.TEST_JUDGE_TASK.format(
            sport=sport, date=test["date"], old=self.threshold_text(test["old"], sport), language=self.language,
            session=json.dumps({**summarize_activity(a), "planned": self.planned_for(a)}, ensure_ascii=False),
            recording=recording.get("text") or "(not available)", ahead=", ".join(dict.fromkeys(ahead)) or "(none)",
            checkin=row["checkin_json"] if row and row["checkin_json"] else "(nothing)",
            conversation=self.transcript(since=midnight - days * 86400, limit=30))
        try:
            r = await self.llm.json(self.system(), [{"role": "user", "content": task}], prompts.TEST_JUDGE_SCHEMA,
                                    effort="low", max_tokens=3000)
        except Exception:
            log.warning("Could not judge the test of %s", test["date"], exc_info=True)
            return None
        test = {**test, "new": 0, "state": "unclear", "judged": started}
        if r.get("outcome") == "cut_short":
            return {**test, "state": "cut_short", "analysis": (r.get("analysis") or "").strip(),
                    "change": (r.get("change_request") or "").strip()}
        if r.get("outcome") == "complete":
            value = self._value_of(r.get("average") or "", sport)
            if self._plausible(value, test["old"], sport):
                return {**test, "new": value, "state": self._test_state(value, test["old"])}
        return test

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

    async def _recording(self, act_id: str, sport: str) -> dict:
        """The best 20 minutes of the recording: {value: the threshold they give, uneven: whether the effort fell away in
        them (then it wasn't a complete test, and their average says nothing), text: the session per minute}. Empty when
        there is no recording."""
        try:
            streams = await self.iv.streams(act_id, ["time", "watts" if sport == "bike" else "distance"])
            seconds, values = streams["time"], streams["watts" if sport == "bike" else "distance"]
        except Exception:
            log.info("No recording of the test %s to read", act_id, exc_info=True)
            return {}
        n = min(len(seconds), len(values))
        if n < 2:
            return {}
        total, run = [], 0.0  # metres, or joules, from the start
        for k in range(n):
            if sport == "bike":
                run += (values[k] or 0) * (seconds[k] - seconds[k - 1] if k else 0)
            else:
                run = values[k] if values[k] is not None else run
            total.append(run)

        def averages(length: int, first: int = 0, last: int = n - 1):
            """(average, first point, last point) of every stretch of about this many seconds."""
            i = first
            for k in range(first, last + 1):
                while seconds[k] - seconds[i] > length:
                    i += 1
                if (took := seconds[k] - seconds[i]) >= length * 0.975:
                    yield (total[k] - total[i]) / took, i, k
        show = (lambda v: f"{v:.0f}") if sport == "bike" else (lambda v: _mmss(1000 / v) if v > 0.5 else "-")
        minutes, i = [], 0
        for k in range(1, n):
            if seconds[k] - seconds[i] >= 60:
                minutes.append(show((total[k] - total[i]) / (seconds[k] - seconds[i])))
                i = k
        text = f"{'Watts' if sport == 'bike' else 'Pace per km'}, minute by minute: {' '.join(minutes[:120])}"
        best, first, last = max(averages(1200), default=(0, 0, 0))
        if not best:
            return {"value": 0, "uneven": False, "text": text}
        weakest = min((v for v, *_ in averages(180, first, last)), default=best)
        return {"value": _threshold_of(best, sport), "uneven": weakest < best * EVEN[sport],
                "text": f"{text}\nBest 20 minutes: {show(best)} on average, the weakest 3 minutes in them {show(weakest)}"}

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

    @staticmethod
    def _value_of(text: str, sport: str) -> float:
        """The threshold from an average over the whole test: "4:45", "245 watt", "6:40 en 3:05"."""
        times = [int(m) * 60 + int(s) for m, s in re.findall(r"(?<![\d:])(\d{1,2}):([0-5]\d)(?![\d:])", text)]
        if sport == "bike":
            m = re.search(r"\b(\d{2,3})\s*(?:w\b|watt)", text, re.I)
            return _threshold_of(float(m[1]), sport) if m else 0
        if sport == "run":
            return _threshold_of(1000 / times[0], sport) if len(times) == 1 and times[0] else 0
        return round(200 / (max(times) - min(times)), 4) if len(times) == 2 and max(times) > min(times) else 0

    def test_answer(self, text: str, today: date) -> dict | None:
        """The athlete tells the average himself, because it couldn't be read. Only when the message is nothing but that
        answer: "I held 252 watts for 8 minutes" is not the average of a test. The rest is judged in the next round."""
        test = self.unclear_test(today)
        rest = re.sub(r"(?<![\d:])\d{1,2}:[0-5]\d(?![\d:])|\b\d{2,3}\s*(?:watts?|w)\b", " ", text, flags=re.I)
        if not test or FILLERS.sub("", rest):
            return None
        value = self._value_of(text, test["sport"])
        if not self._plausible(value, test["old"], test["sport"]):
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
        lines = [f"- {t['sport']} {t['date']}: {self.threshold_text(t['new'], s)} (was "
                 f"{self.threshold_text(t['old'], s)}; {words.get(t['state'], '')})" for s, t in last.items()]
        cut = {t["sport"]: t for t in self.fitness_tests() if t["state"] == "cut_short"}
        lines += [f"- {s} {t['date']}: cut short, so no new threshold; {self.threshold_text(t['old'], s)} stays in use. "
                  f"{t.get('analysis', '')}".rstrip() for s, t in cut.items() if t["date"] > (last.get(s) or {}).get("date", "")]
        return "\n".join(lines) or "(none yet)"


def _threshold_of(average: float, sport: str) -> float:
    return round(average * PART) if sport == "bike" else round(average * PART, 4)
