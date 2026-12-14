"""1.4.11: on race day the morning brings the plan for the day around the start time (asked once, only when it's
nowhere to be found), not 'plan the coming week?'; the coming week is planned in the evening, after the race."""

from types import SimpleNamespace

import pytest

from coach import prompts
from coach.config import DAY_NAMES
from test_logbook import TODAY, Intervals, run
from test_panel import coach  # noqa: F401  (fixture)


class RaceLLM:
    def __init__(self, start=""):
        self.start, self.tasks = start, []

    async def json(self, system, messages, schema, **kw):
        assert schema is prompts.RACE_DAY_SCHEMA
        task = messages[-1]["content"]
        self.tasks.append(task)
        start = self.start or ("15:15" if "15.15" in task or "15:15" in task else "")
        if not start:
            return {"start_time": "", "message": "Succes vandaag! Hoe laat start je?"}
        return {"start_time": start, "message": f"Dagplan rond je start om {start}: ontbijt, warming-up, race. "
                                                "Volgende week plannen we vanavond."}


@pytest.fixture
def c(coach):  # noqa: F811
    async def nothing(*a, **k):
        return []

    coach.iv = coach.staff.iv = Intervals()
    coach.iv.wellness = coach.iv.activities = coach.iv.events = nothing
    coach.today = coach.staff.today = lambda: TODAY
    coach.staff.sync_calendar = lambda *a: nothing()
    coach.staff.review_profile = lambda *a, **k: nothing()
    coach.staff.llm = RaceLLM()
    coach.staff.store_races([{"date": TODAY.isoformat(), "name": "Kerstcross 10 km", "sport": "Run",
                              "distance_km": 10, "priority": "A", "goal": "45:00", "start_time": "", "notes": ""}])
    coach.store.create_plan(TODAY.isoformat(), TODAY.isoformat(), "", "", "{}", {}, [])  # not the first plan
    coach.cfg.meeting_days = [DAY_NAMES[TODAY.weekday()]]  # race on the planning day, like a Sunday race
    return coach


def ctx(c):
    return SimpleNamespace(bot=c.bot)


def texts(c):
    return [t for t, _ in c.bot.sent]


def test_race_morning_asks_only_the_start_time_and_no_week_plan(c):
    run(c.morning_job(ctx(c)))
    assert not any("komende week" in t or "coming week" in t for t in texts(c))
    assert any("Hoe laat start je" in t for t in texts(c))
    assert c.store.get("open_question")["kind"] == "race_start"

    run(c.handle_text("Om 15.15 gaat het startschot", ctx(c)))
    assert "Dagplan rond je start om 15:15" in texts(c)[-1]
    assert c.staff.race_today(TODAY)["start_time"] == "15:15"
    assert "15.15" in c.staff.llm.tasks[-1]  # the answer reached the coach


def test_known_start_time_is_not_asked_again(c):
    c.staff.llm = RaceLLM(start="15:15")  # e.g. the athlete told it in the chat yesterday
    run(c.morning_job(ctx(c)))
    assert "Dagplan" in texts(c)[-1]
    assert not c.store.get("open_question")
    assert c.staff.race_today(TODAY)["start_time"] == "15:15"


def test_the_conversation_is_read_before_asking(c):
    c.store.add_chat("user", "Morgen start ik om 15:15 bij de Kerstcross")
    run(c.morning_job(ctx(c)))
    assert "15:15" in c.staff.llm.tasks[0]
    assert "Dagplan" in texts(c)[-1]


def test_no_meeting_right_after_the_race_checkin(c):
    started = []

    async def meeting(*a, **k):
        started.append(1)
    c.run_meeting = meeting

    async def minutes(today):
        return 30
    c.long_session_minutes = minutes
    run(c.after_checkin(c.bot, {"start_local": f"{TODAY.isoformat()}T15:15:00", "moving_time": 2700}))
    assert not started


def test_evening_meeting_waits_until_after_a_late_race(c, monkeypatch):
    started, later = [], []

    async def meeting(*a, **k):
        started.append(1)
    c.run_meeting = meeting
    c.staff.set_race_start(c.staff.race_today(TODAY), "18:30")
    monkeypatch.setattr(c, "race_started", lambda race, hours=0: False)
    monkeypatch.setattr(c, "spawn", lambda coro: (later.append(1), coro.close()))
    run(c.fallback_meeting_job(ctx(c)))
    assert not started

    monkeypatch.setattr(c, "race_started", lambda race, hours=0: True)
    run(c.fallback_meeting_job(ctx(c)))
    assert started


def test_start_time_is_kept_when_the_race_is_updated(c):
    c.staff.set_race_start(c.staff.race_today(TODAY), "15:15")
    c.staff.store_races([{"date": TODAY.isoformat(), "name": "Kerstcross 10 km", "sport": "Run", "distance_km": 10,
                          "priority": "A", "goal": "44:30", "start_time": "", "notes": ""}])
    race = c.staff.race_today(TODAY)
    assert race["start_time"] == "15:15" and race["goal"] == "44:30"
    assert "start 15:15" in c.staff.races_text(TODAY)


def test_race_morning_once_more_after_the_update(c):
    c.cfg.morning_time = "00:00"
    at(c, 9)
    run(c.redo_race_day_morning())
    run(c.redo_race_day_morning())
    assert sum("🔁" in t for t in texts(c)) == 1


def test_race_from_the_calendar_is_found(c):
    c.store.set("races", [])

    async def events(oldest, newest):
        return [{"id": 77, "category": "RACE_A", "type": "Run", "name": "🏁 Kerstcross",
                 "start_date_local": f"{TODAY.isoformat()}T15:15:00"}]
    c.iv.events = events
    race = run(c.staff.find_race_today(TODAY))
    assert race["name"] == "Kerstcross" and race["start_time"] == "15:15" and race["event_id"] == "77"


def at(c, hour):
    from datetime import datetime
    c.local_now = lambda: datetime(TODAY.year, TODAY.month, TODAY.day, hour, 0, tzinfo=c.tz)


def test_no_race_day_message_again_in_the_evening_after_the_race(c):
    """Updating in the evening sent 'this morning's message again… what time do you start?' for a race that was
    already run. Not after the race hours, and not when today's run is already in."""
    c.cfg.morning_time = "07:00"
    at(c, 19)
    run(c.redo_race_day_morning())
    assert not any("🔁" in t for t in texts(c))


def test_no_race_day_message_again_when_the_race_is_in(c):
    async def ran(oldest, newest):
        return [{"id": 1, "type": "Run", "start_date_local": f"{TODAY}T11:00:00"}]
    c.cfg.morning_time = "07:00"
    c.iv.activities = ran
    at(c, 13)
    run(c.redo_race_day_morning())
    assert not any("🔁" in t for t in texts(c))
