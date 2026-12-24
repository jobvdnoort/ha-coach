"""1.7: the coach sees what the athlete puts, moves, deletes and writes in intervals.icu, and measures the goals."""

import asyncio
from datetime import date, timedelta

import pytest

from coach import prompts
from coach.datapack import build_pack, event_days
from coach.llm import LLMError
from test_coach_plans import (TODAY, change, day, last_buttons, new_coach, quiet_morning, race, run, session, tap,  # noqa: F401
                              with_plan)
from test_intake_team import texts


@pytest.fixture
def c(tmp_path):
    c = new_coach(tmp_path)
    c.written = {}
    answer = c.staff.llm.json

    async def json(system, messages, schema, **kw):
        if schema is prompts.WRITTEN_SCHEMA:
            c.staff.llm.asked.append(("WRITTEN_SCHEMA", messages[-1]["content"]))
            if c.staff.llm.fail:
                raise LLMError("down")
            return dict(c.written)
        return await answer(system, messages, schema, **kw)
    c.staff.llm.json = json
    c.morning_to_come = lambda: False
    c.store.set("initialized", True)
    with_plan(c)
    run(c.look_round(c.bot))  # the first look
    c.n = len(texts(c))
    return c


def put(c, category, name, first=1, last=None, **kw):
    end = {"end_date_local": f"{day(last + 1)}T00:00:00"} if last is not None else {}
    return run(c.iv.create_event({"category": category, "name": name, "start_date_local": f"{day(first)}T00:00:00", **end,
                                  **kw}))["id"]


def poll(c):
    run(c.poll_job(c.ctx()))


def new(c):
    out, c.n = texts(c)[c.n:], len(texts(c))
    return out


def adjust_tasks(c):
    return c.staff.llm.tasks("ADJUST_SCHEMA")


def test_the_coach_does_not_see_his_own_work_as_the_athletes(c):
    race(c, 100)
    run(c.sync_goal_calendar())
    run(c.refresh_season(c.bot))
    new(c)
    poll(c)
    assert new(c) == [] and not adjust_tasks(c)


def test_a_race_in_the_calendar_becomes_a_goal(c):
    put(c, "RACE_A", "Marathon Enschede", 110, type="Run", distance=42195, start_date_local=f"{day(110)}T10:00:00")
    poll(c)
    r = c.staff.races()[0]
    assert (r["name"], r["distance_km"], r["priority"], r["sport"], r["start_time"]) == (
        "Marathon Enschede", 42.2, "A", "Run", "10:00")
    assert c.staff.season()["goal"]["name"] == "Marathon Enschede"  # the road is made for it
    said = "\n".join(new(c))
    assert "Wat wil je daar halen" in said and "Jouw weg naar Marathon Enschede" in said
    run(c.sync_goal_calendar())
    assert len(c.iv.names("RACE_A")) == 1  # not written a second time
    poll(c)
    assert new(c) == []


def test_a_race_that_is_moved_or_disappears(c):
    eid = put(c, "RACE_A", "Halve", 60, type="Run")
    poll(c)
    c.iv.cal[eid]["start_date_local"] = f"{day(67)}T00:00:00"
    poll(c)
    assert c.staff.races()[0]["date"] == day(67) and c.staff.season()["end"] == day(67)
    new(c)
    del c.iv.cal[eid]
    poll(c)
    assert "Gaat hij niet door?" in new(c)[0] and last_buttons(c) == [f"rg:off:{eid}", f"rg:back:{eid}"]
    poll(c)
    assert new(c) == [] and c.staff.races()  # asked once, and nothing is dropped without an answer
    tap(c, f"rg:back:{eid}")
    assert c.iv.names("RACE_A") == [f"{day(67)} 🏁 Halve"]
    back = c.staff.races()[0]["event_id"]
    del c.iv.cal[back]
    poll(c)
    tap(c, f"rg:off:{back}")
    assert c.staff.races() == [] and c.staff.season()["goal"]["kind"] == "open"


def test_a_holiday_in_the_calendar_reaches_the_logbook_and_the_plan(c):
    dates = {w["name"]: w["id"] for w in c.store.workouts(1)}
    c.staff.llm.changes = [change(dates["Duurloop"], "remove")]
    eid = put(c, "HOLIDAY", "Skivakantie", 2, 6)
    poll(c)
    e = c.store.log_entries(("active",))[0]
    assert (e["kind"], e["title"], e["start_date"], e["until"]) == ("availability", "Skivakantie", day(2), day(6))
    said = new(c)
    assert len(said) == 1 and "🏖️ Skivakantie" in said[0] and "❌" in said[0]  # seen and handled, in one message
    assert f"{day(2)} up to and including {day(6)}" in adjust_tasks(c)[-1]
    c.iv.cal[eid]["end_date_local"] = f"{day(9)}T00:00:00"
    poll(c)
    assert c.store.log_entry(e["id"])["until"] == day(8) and len(c.store.log_entries(("active",))) == 1
    del c.iv.cal[eid]
    poll(c)
    assert c.store.log_entry(e["id"])["status"] == "resolved" and "out of the calendar" in adjust_tasks(c)[-1]


def test_ill_marked_by_the_athlete_is_not_put_in_twice_and_ends_by_itself(c):
    put(c, "SICK", "Griep", 0, 2)
    poll(c)
    run(c.staff.sync_sick(TODAY + timedelta(days=1)))
    assert len(c.iv.names("SICK")) == 1 and c.staff.active_illness()["title"] == "Griep"
    c.today = c.staff.today = lambda: TODAY + timedelta(days=3)
    poll(c)
    assert not c.staff.active_illness() and "is over (illness)" in adjust_tasks(c)[-1]


def test_own_sessions_moves_and_deletions_are_respected(c):
    ids = {w["name"]: w for w in c.store.workouts(1)}
    put(c, "WORKOUT", "Groepsrit", 2, type="Ride", moving_time=7200)
    run(c.iv.move_event(ids["Duurloop"]["event_id"], day(4)))
    run(c.iv.delete_event(ids["Interval"]["event_id"]))
    c.staff.llm.message = ""
    poll(c)
    task = adjust_tasks(c)[-1]
    assert "Groepsrit 120 min" in task and "deleted these sessions" in task and "moved these sessions" in task
    assert c.store.workout(ids["Duurloop"]["id"])["date"] == day(4)
    assert "Interval" not in c.staff.plan_text(c.store.latest_plan())
    assert len(adjust_tasks(c)) == 1 and "zelf hebt ingepland" in new(c)[0]
    poll(c)
    assert len(adjust_tasks(c)) == 1 and new(c) == []


def test_an_empty_answer_of_intervals_is_not_read_as_everything_deleted(c):
    async def empty(*a):
        return []
    c.iv.events = empty
    poll(c)
    assert not adjust_tasks(c) and len([w for w in c.store.workouts(1) if w["event_id"]]) == 3


def test_what_the_athlete_writes_is_read(c):
    c.iv.acts = [{"id": "a1", "type": "Run", "name": "Duurloop", "start_date_local": f"{day(-1)}T09:00:00", "moving_time": 3000}]
    c.store.add_activity(c.iv.acts[0], "done")
    poll(c)
    new(c)
    c.iv.acts[0]["description"] = "Kuit trok weer\n\n— Coach log —\nCoach: prima"
    put(c, "NOTE", "Etentje", 1, description="Wordt laat")

    async def wellness(a, b):
        return [{"id": day(0), "comments": "Slecht geslapen, stress op werk"}]
    c.iv.wellness = wellness
    c.written = {"log": [{"action": "new", "entry": 0, "kind": "injury", "status": "active", "title": "Kuit", "details": "Trekt",
                          "until": "", "major": False}], "team_note": "Slecht geslapen door werk", "reply": "Rot van je kuit."}
    c.staff.llm.fail = True
    poll(c)
    assert new(c) == []  # the AI is down: kept
    c.staff.llm.fail = False
    poll(c)
    task = c.staff.llm.tasks("WRITTEN_SCHEMA")[-1]
    assert "Kuit trok weer" in task and "prima" not in task and "Etentje: Wordt laat" in task and "stress op werk" in task
    assert c.store.log_entries(("active",))[0]["title"] == "Kuit" and "Slecht geslapen" in c.staff.team_notes_text()
    assert "Rot van je kuit." in new(c)[0] and "Kuit" in adjust_tasks(c)[-1]
    n = len(c.staff.llm.asked)
    poll(c)
    assert len(c.staff.llm.asked) == n and new(c) == []


def test_a_goal_written_in_the_calendar(c):
    asked = []

    async def add(bot, text, announce_only=False):
        asked.append(text)
    c.add_goals_from_text = add
    put(c, "NOTE", "Doel: 10 km onder 45 min", 30)
    c.written = {"new_goal": "10 km onder 45 minuten"}
    poll(c)
    assert asked == ["10 km onder 45 minuten"]


def test_a_session_logged_afterwards_is_not_missed(c):
    ids = {w["name"]: w["id"] for w in c.store.workouts(1)}
    c.store.move_workout(ids["Interval"], day(-1))
    c.store.update_workout(ids["Interval"], missed_asked=1)
    run(c.iv.move_event(c.store.workout(ids["Interval"])["event_id"], day(-1)))
    c.iv.acts = [{"id": "m", "type": "Run", "name": "Handmatig", "start_date_local": f"{day(-1)}T20:00:00", "moving_time": 3000}]
    poll(c)
    assert not c.store.missed_since(day(-7))


def test_in_the_morning_it_goes_in_the_one_message(c):
    quiet_morning(c)
    c.cfg.wellbeing_days = []
    put(c, "HOLIDAY", "Weekend weg", 4, 5)
    c.morning_to_come = lambda: True
    poll(c)
    assert new(c) == []
    run(c.morning_job(c.ctx()))
    said = new(c)
    assert len(said) == 1 and said[0].startswith("☀️") and "Weekend weg" in said[0]


def test_the_coaches_get_the_athletes_items_with_their_text(c):
    put(c, "NOTE", "Verjaardag", 2, 3, description="Hele dag weg")
    pack = run(build_pack(c.iv, c.store, TODAY))
    items = {e["name"]: e for e in pack["already_on_calendar_in_plan_window"]}
    assert items["Verjaardag"]["put_in_by_athlete"] and items["Verjaardag"]["description"] == "Hele dag weg"
    assert items["Verjaardag"]["until"] == day(3) and "put_in_by_athlete" not in items["Duurloop"]
    assert event_days({"start_date_local": "2026-12-22T00:00:00"}) == ("2026-12-22", "2026-12-22")


def test_goals_are_measured_against_the_schedule(c):
    weight = {"now": 79.0}

    async def wellness(a, b):
        return [{"id": day(0), "weight": weight["now"]}]
    c.iv.wellness = wellness
    c.store.set("goals", [{"id": "g1", "kind": "weight", "title": "Afvallen", "target": "75 kg", "target_value": "75 kg",
                           "target_date": day(50), "status": "active", "created": day(-50),
                           "start": {"date": day(-50), "metrics": {"weight_kg": 80.0}}}])
    run(c.staff.track_goals(TODAY))
    goal = c.staff.goals()[0]
    s = c.staff.goal_schedule(goal, TODAY)
    assert (s["expected"], s["state"]) == (77.5, "behind") and "BEHIND" in c.staff.staff_context()
    run(c.send_goals(c.bot))
    assert "🐢 Achter op schema" in texts(c)[-1] and "verwacht nu 77.5 kg" in texts(c)[-1]
    weight["now"] = 76.0
    run(c.staff.track_goals(TODAY + timedelta(days=3)))  # once a week is enough
    assert c.staff.goal_schedule(goal, TODAY)["now"] == 79.0
    run(c.staff.track_goals(TODAY + timedelta(days=7)))
    assert c.staff.goal_schedule(goal, TODAY + timedelta(days=7))["state"] == "ahead"
    assert c.staff.goal_schedule({**goal, "target_value": "5 kg eraf"}, TODAY) is None  # not a value on the scale
