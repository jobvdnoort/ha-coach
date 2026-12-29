"""1.8.2: the calendar in intervals.icu is the plan. A change asked for in a check-in is carried out there, and the coach
talks about the days the calendar has, not about the days he remembers."""

import pytest

from coach import prompts
from test_coach_plans import TODAY, change, day, last_buttons, new_coach, run, session, tap, with_plan
from test_intake_team import texts

ACT = {"id": "a1", "start_date_local": f"{TODAY}T09:00:00", "type": "Run", "name": "Rustig", "moving_time": 2100}
ANSWER = {"how_it_went": "goed", "pre_session_food": "", "fuel_during": "", "carbs_g": None, "fluid_ml": None, "body_issues": "",
          "context": "", "coach_view": "", "follow_up_question": "", "reply": "Fijn! Ik zet de test op maandag.",
          "comparison": "", "change_request": "", "profile_note": "", "log": []}


def make(tmp_path, review="the coach plans"):
    c = new_coach(tmp_path, review)
    llm, inner = c.staff.llm, c.staff.llm.json
    llm.checkin = dict(ANSWER)

    async def answer(system, messages, schema, **kw):
        if schema is prompts.CHECKIN_SCHEMA:
            llm.asked.append(("CHECKIN_SCHEMA", messages[-1]["content"]))
            return dict(llm.checkin)
        if schema is prompts.CHECKIN_OPENER_SCHEMA:
            llm.asked.append(("CHECKIN_OPENER_SCHEMA", messages[-1]["content"]))
            return {"message": "Mooi gelopen!"}
        return await inner(system, messages, schema, **kw)
    llm.json = answer

    async def activity(act_id, intervals=False):
        return dict(ACT)

    async def update_activity(act_id, fields):
        return {}
    c.iv.activity, c.iv.update_activity = activity, update_activity
    return c


@pytest.fixture
def c(tmp_path):
    return make(tmp_path)


def checkin(c, text):
    c.store.add_activity(ACT, "asked")
    run(c.handle_text(text, c.ctx()))


def own(c, name="Groepsrit", n=2, clock="18:30:00"):
    return run(c.iv.create_event({"category": "WORKOUT", "start_date_local": f"{day(n)}T{clock}", "type": "Ride", "name": name,
                                  "description": "met de club", "moving_time": 5400}))["id"]


def test_a_change_asked_for_in_a_checkin_reaches_intervals(c):
    ids = with_plan(c, session(day(5), "FTP-test"))
    c.staff.llm.checkin["change_request"] = "Move the FTP test from Sunday to Monday."
    c.staff.llm.changes = [change(ids["FTP-test"], "move", date=day(6))]
    checkin(c, "Voelt prima, in mijn agenda staat FTP test op zondag. Plan deze op maandag in.")
    assert c.iv.names() == [f"{day(6)} FTP-test"] and c.store.workout(ids["FTP-test"])["date"] == day(6)
    assert "↔️" in texts(c)[-1] and last_buttons(c)[0].startswith("u:")
    task = c.staff.llm.tasks("CHECKIN_SCHEMA")[0]
    assert f"{day(5)} Sun Run FTP-test" in task and "right after your reply" in task  # the day comes from the calendar
    assert "Move the FTP test" in c.staff.llm.tasks("ADJUST_SCHEMA")[0]
    assert "change_request" not in c.store.activity("a1")["checkin_json"] and not c.store.get("checkin_change")


def test_an_ordinary_checkin_changes_nothing(c):
    with_plan(c)
    before = c.iv.names()
    checkin(c, "Ging lekker")
    assert c.iv.names() == before and not c.staff.llm.tasks("ADJUST_SCHEMA")


def test_with_approval_the_checkin_leads_to_a_new_version(tmp_path):
    c = make(tmp_path, "session by session")
    asked = []

    async def change_plan(bot, text, period):
        asked.append((text, period))
    c.change_plan = change_plan
    c.staff.llm.checkin["change_request"] = "Move the FTP test to Monday."
    checkin(c, "Plan de test op maandag")
    assert asked == [("Move the FTP test to Monday.", None)]
    assert "approval" in c.staff.llm.tasks("CHECKIN_SCHEMA")[0]


def test_nothing_changed_is_always_said(c):
    with_plan(c)
    c.staff.llm.message, c.staff.llm.changes = "Ik heb de test verplaatst.", []
    run(c.change_sessions(c.bot, "Move the test"))
    assert "er verandert niets in je kalender" in texts(c)[-1]
    assert "Ik heb de test verplaatst" not in "\n".join(texts(c))  # never next to a claim that it was done


def test_the_chat_sees_the_calendar_and_not_its_memory(c):
    ids = with_plan(c, session(day(1), "Interval"), session(day(3), "Duurloop"), session(day(20), "Later"))
    run(c.iv.move_event(c.store.workout(ids["Duurloop"])["event_id"], day(4)))
    run(c.iv.delete_event(c.store.workout(ids["Interval"])["event_id"]))
    own(c)
    c.staff.llm.message = ""
    systems = []
    inner = c.staff.llm.json

    async def spy(system, messages, schema, **kw):
        if schema is prompts.CHAT_SCHEMA:
            systems.append(system)
        return await inner(system, messages, schema, **kw)
    c.staff.llm.json = spy
    run(c.handle_text("Wat staat er deze week?", c.ctx()))
    ahead = systems[0].split("The sessions ahead:\n")[1]
    assert f"{day(4)} Sat Run Duurloop" in ahead and f"{day(3)}" not in ahead and "Interval" not in ahead
    assert "Groepsrit 90 min (put in by the athlete)" in ahead
    assert ahead.index("Further ahead") < ahead.index("Later")
    # what the athlete moved and deleted is also looked at, as it would have been at the next round
    task = c.staff.llm.tasks("ADJUST_SCHEMA")[0]
    assert "moved these sessions" in task and "deleted these sessions" in task


def test_the_calendar_unreachable_is_said_to_the_coach(c):
    with_plan(c)

    async def down(*a):
        raise RuntimeError("down")
    c.iv.events = down
    text = run(c.staff.schedule_text(TODAY))
    assert "couldn't be read" in text and "Duurloop" in text


def test_a_session_removed_by_hand_leaves_the_plan(c):
    ids = with_plan(c)
    run(c.iv.delete_event(c.store.workout(ids["Interval"])["event_id"]))
    run(c.staff.sync_calendar(TODAY, TODAY))
    run(c.staff.sync_calendar(TODAY.replace(day=23), TODAY.replace(day=23)))
    assert "Interval" not in c.staff.plan_text(c.store.latest_plan())


def test_an_own_session_moves_only_when_asked_and_keeps_its_time(c):
    with_plan(c)
    c.store.set("seen_events", {})
    eid = own(c)
    c.staff.llm.changes = [change(c.staff.OWN_IDS, "move", date=day(4))]
    c.staff.queue_adapt("Something the coach noticed")
    run(c.run_adapt(c.bot))
    assert c.iv.cal[eid]["start_date_local"] == f"{day(2)}T18:30:00"
    run(c.change_sessions(c.bot, "Move the club ride to Saturday"))
    assert c.iv.cal[eid]["start_date_local"] == f"{day(4)}T18:30:00" and c.iv.cal[eid]["description"] == "met de club"
    assert not c.store.db.execute("SELECT 1 FROM workouts WHERE event_id=?", (eid,)).fetchone()  # it stays the athlete's
    undo = last_buttons(c)[0]
    n = len(c.staff.llm.tasks("ADJUST_SCHEMA"))
    run(c.staff.look_around(TODAY))
    assert not c.store.get("adapt_queue") and len(c.staff.llm.tasks("ADJUST_SCHEMA")) == n  # not news to the coach
    tap(c, undo)
    assert c.iv.cal[eid]["start_date_local"] == f"{day(2)}T18:30:00"


def test_an_own_session_taken_out_can_be_put_back(c):
    with_plan(c)
    c.store.set("seen_events", {})
    own(c)
    c.staff.llm.changes = [change(c.staff.OWN_IDS, "remove")]
    run(c.change_sessions(c.bot, "The club ride is off"))
    assert not any("Groepsrit" in n for n in c.iv.names())
    tap(c, last_buttons(c)[0])
    back = next(e for e in c.iv.cal.values() if e["name"] == "Groepsrit")
    assert (back["start_date_local"], back["moving_time"]) == (f"{day(2)}T18:30:00", 5400)
    run(c.staff.look_around(TODAY))
    assert not c.store.get("adapt_queue")


def test_the_first_message_of_the_checkin_knows_the_days(c):
    with_plan(c, session(day(5), "FTP-test"))
    run(c.staff.checkin_opener("a1"))
    assert f"{day(5)} Sun Run FTP-test" in c.staff.llm.tasks("CHECKIN_OPENER_SCHEMA")[0]
