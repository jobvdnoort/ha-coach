"""The coach sees the blocks of a session (intervals.icu intervals), not only the average over the whole run."""

import asyncio
import json
from datetime import date

from coach import prompts
from coach.bot import CoachBot
from coach.datapack import build_pack, summarize_activity, summarize_intervals
from test_intake_team import make_coach

TODAY = date(2026, 12, 2)

RUN = {"id": "i1", "type": "Run", "name": "3x2 km op wedstrijdtempo", "start_date_local": "2026-12-02T12:30:00",
       "distance": 11000, "moving_time": 3660, "average_heartrate": 157}
BLOCKS = [
    {"type": "WARMUP", "distance": 2500, "moving_time": 900, "average_heartrate": 138},
    {"type": "WORK", "label": "1", "distance": 2000, "moving_time": 594, "average_heartrate": 165, "max_heartrate": 170},
    {"type": "RECOVERY", "distance": 400, "moving_time": 180, "average_heartrate": 150},
    {"type": "WORK", "label": "3", "distance": 2000, "moving_time": 606, "average_speed": 2000 / 606,
     "average_heartrate": 169},
]


class Intervals:
    def __init__(self):
        self.detail_calls = []

    async def activities(self, oldest, newest):
        return [dict(RUN)]

    async def activity(self, act_id, intervals=False):
        self.detail_calls.append((act_id, intervals))
        return {**RUN, "icu_intervals": BLOCKS} if intervals else dict(RUN)

    async def wellness(self, oldest, newest):
        return []

    async def athlete_profile(self):
        return {}

    async def events(self, oldest, newest):
        return [{"category": "WORKOUT", "type": "Run", "start_date_local": "2026-12-02T00:00:00",
                 "name": "3x2 km op wedstrijdtempo", "description": "- 3x 2km 4:50-5:00/km Pace"},
                {"category": "WORKOUT", "type": "Ride", "start_date_local": "2026-12-02T00:00:00", "name": "Fietsen"}]


def run(coro):
    return asyncio.run(coro)


def test_blocks_are_summarized_with_pace_and_heart_rate():
    blocks = summarize_intervals({"type": "Run", "icu_intervals": BLOCKS})
    assert blocks[1] == {"kind": "work", "label": "1", "km": 2.0, "time": "9:54", "pace_or_speed": "4:57/km",
                         "avg_hr": 165, "max_hr": 170}
    assert blocks[3]["pace_or_speed"] == "5:03/km"
    assert summarize_intervals({"type": "Run"}) == [] and "intervals" not in summarize_activity(RUN)


def test_many_auto_laps_keep_the_work_blocks():
    laps = [{"type": "RECOVERY", "distance": 1000, "moving_time": 330}] * 50 + [{"type": "WORK", "distance": 1000, "moving_time": 290}]
    assert [b["kind"] for b in summarize_intervals({"type": "Run", "icu_intervals": laps})] == ["work"]


def test_data_pack_has_the_blocks_of_recent_sessions(tmp_path):
    c = make_coach(tmp_path, intervals_key="iv")
    iv = Intervals()
    pack = run(build_pack(iv, c.store, TODAY))
    assert iv.detail_calls == [("i1", True)]
    run_ = pack["activities_last_14_days"][0]
    assert run_["intervals"][1]["pace_or_speed"] == "4:57/km"
    # the planned targets of that day and sport are next to it, so "how did my training go?" can be answered in chat
    assert run_["planned"] == [{"name": "3x2 km op wedstrijdtempo", "description": "- 3x 2km 4:50-5:00/km Pace"}]


def test_check_in_sees_the_blocks_and_the_planned_targets(tmp_path, monkeypatch):
    c = make_coach(tmp_path, intervals_key="iv")
    c.iv = c.staff.iv = Intervals()
    c.store.add_activity(RUN, "asked")
    monkeypatch.setattr(c.store, "scheduled_on", lambda day: [
        {"name": "3x2 km op wedstrijdtempo", "sport": "Run", "duration_min": 60,
         "description": "- 3x 2km 4:50-5:00/km, 3m rust"}] if day == "2026-12-02" else [])
    seen = []

    class LLM:
        async def json(self, system, messages, schema, **kw):
            assert schema is prompts.CHECKIN_SCHEMA
            seen.append(messages[-1]["content"])
            return {"how_it_went": "goed", "pre_session_food": "", "fuel_during": "", "carbs_g": None, "fluid_ml": None,
                    "body_issues": "", "context": "", "follow_up_question": "", "reply": "Blokken mooi op tempo!", "log": []}
    c.staff.llm = LLM()
    run(c.staff.handle_checkin("i1", "Ging goed", False))
    session = json.loads(seen[0].split("Session (")[1].split("):\n", 1)[1].split("\n\nEarlier")[0])
    assert session["intervals"][1]["pace_or_speed"] == "4:57/km"
    assert session["planned"][0]["description"] == "- 3x 2km 4:50-5:00/km, 3m rust"


SOCIAL = {"id": "s1", "type": "Run", "name": "Rustige run met collega's", "start_date_local": "2026-12-02T11:59:00",
          "distance": 7670, "moving_time": 2854, "average_heartrate": 146, "icu_training_load": 50, "feel": 2,
          "icu_rpe": 2}


def test_check_in_opens_with_a_view_against_the_plan_and_what_was_said(tmp_path, monkeypatch):
    """Not the same three questions every time: the coach holds the session against the plan and the morning chat."""
    c = make_coach(tmp_path, intervals_key="iv")
    iv = Intervals()

    async def activity(act_id, intervals=False):
        return dict(SOCIAL)
    iv.activity = activity
    c.iv = c.staff.iv = iv
    c.store.add_activity(SOCIAL, "queued")
    monkeypatch.setattr(c.store, "scheduled_on", lambda day: [
        {"name": "Rustige run met collega's", "sport": "Run", "duration_min": 35, "description": "- 35m 6:20/km Pace",
         "purpose": "Sociale run, rustig houden."}] if day == "2026-12-02" else [])
    c.store.add_chat("user", "Slecht geslapen vannacht, voel me wat brak.")
    c.store.add_chat("assistant", "Doe de run met je collega's dan echt rustig.")
    seen = []

    class LLM:
        async def json(self, system, messages, schema, **kw):
            assert schema is prompts.CHECKIN_OPENER_SCHEMA
            seen.append(messages[-1]["content"])
            return {"message": "Dat werd 47 in plaats van 35 minuten, en na een slechte nacht. Hoe voel je je nu?"}
    c.staff.llm = LLM()
    sent = []

    async def send(bot, text, markup=None):
        sent.append(text)
    c.send = send
    run(CoachBot.ask_next(c, None))  # make_coach stubs ask_next out
    assert "35m 6:20/km" in seen[0] and "rustig houden" in seen[0] and "Slecht geslapen" in seen[0]
    # the coach's own words, no title and stats line above it
    assert sent[0] == "Dat werd 47 in plaats van 35 minuten, en na een slechte nacht. Hoe voel je je nu?"
    assert "Any niggles" not in sent[0] and "Pijntjes" not in sent[0]


def test_check_in_falls_back_to_the_standard_questions(tmp_path):
    c = make_coach(tmp_path, intervals_key="iv")
    c.iv = c.staff.iv = Intervals()

    class Down:
        async def json(self, *a, **k):
            raise RuntimeError("no AI")
    c.staff.llm = Down()
    assert run(c.staff.checkin_opener("i1")) == ""
    assert c.t("How did it go? What did you eat and drink before and during? Any niggles?") in c.checkin_text(RUN, "")
