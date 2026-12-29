"""1.8.3: "I didn't run yesterday, I want to run today". A missed session can be moved, the coach never says something was
moved when it wasn't, and an answer without a reply doesn't reach the athlete as an error at once."""

import pytest

from coach import prompts
from test_calendar_leads import ACT, ANSWER, checkin, make
from test_coach_plans import TODAY, change, day, last_buttons, run, session, tap, with_plan
from test_intake_team import texts


@pytest.fixture
def c(tmp_path):
    return make(tmp_path)


def missed_plan(c, *extra):
    """Yesterday an easy run nobody ran."""
    ids = with_plan(c, session(day(2), "Interval"), session(day(3), "Rustige duurloop", minutes=40), *extra)
    w = c.store.workout(ids["Rustige duurloop"])
    run(c.iv.move_event(w["event_id"], day(-1)))
    c.store.move_workout(w["id"], day(-1))
    return ids


def spy_chat(c):
    systems, inner = [], c.staff.llm.json

    async def spy(system, messages, schema, **kw):
        if schema is prompts.CHAT_SCHEMA:
            systems.append(system)
        return await inner(system, messages, schema, **kw)
    c.staff.llm.json = spy
    return systems


def test_yesterdays_run_moves_to_today(c):
    ids = missed_plan(c)
    c.store.update_workout(ids["Rustige duurloop"], missed_asked=1)
    systems = spy_chat(c)
    c.staff.llm.chat = {"reply": "Prima, ik zet hem op vandaag.", "change_request": "Move yesterday's easy run to today."}
    c.staff.llm.message, c.staff.llm.changes = "", [change(ids["Rustige duurloop"], "move", date=day(0))]
    before = len(texts(c))
    run(c.handle_text("Gisteren heb ik niet gelopen, ik wil vandaag lopen", c.ctx()))
    assert c.iv.names() == [f"{day(0)} Rustige duurloop", f"{day(2)} Interval"]
    said = texts(c)[before:]
    assert len(said) == 2 and said[1].startswith("📅 Aangepast in je kalender:\n↔️")  # not the same story twice
    assert "Of the past days" in systems[0] and f"{day(-1)} Mon (yesterday) Run Rustige duurloop" in systems[0]
    assert '"not_done": true' in c.staff.llm.tasks("ADJUST_SCHEMA")[0]
    assert c.store.workout(ids["Rustige duurloop"])["missed_asked"] == 0  # tonight's check looks at it again

    tap(c, last_buttons(c)[0])
    assert c.iv.names() == [f"{day(-1)} Rustige duurloop", f"{day(2)} Interval"]
    assert c.store.workout(ids["Rustige duurloop"])["missed_asked"] == 1


def test_a_missed_run_can_come_back_shorter(c):
    ids = missed_plan(c)
    c.staff.llm.changes = [change(ids["Rustige duurloop"], "change", date=day(1), duration_minutes=25, description="- 25m Z2")]
    run(c.change_sessions(c.bot, "Do yesterday's run tomorrow, 25 minutes"))
    w = c.store.workout(ids["Rustige duurloop"])
    assert (w["date"], w["duration_min"]) == (day(1), 25) and f"{day(1)} Rustige duurloop" in c.iv.names()


def test_a_session_that_was_done_isnt_missed(c):
    missed_plan(c)
    c.iv.acts = [{"id": "x", "type": "Run", "start_date_local": f"{day(-1)}T18:00:00"}]
    assert run(c.staff.missed_sessions(TODAY)) == [] and run(c.staff.missed_text(TODAY)) == ""
    c.iv.acts[0]["type"] = "Ride"
    assert [w["name"] for w in run(c.staff.missed_sessions(TODAY))] == ["Rustige duurloop"]


def test_of_two_runs_the_paired_one_was_done(c):
    ids = missed_plan(c)
    eid = run(c.iv.create_event({"category": "WORKOUT", "start_date_local": f"{day(-1)}T18:00:00", "type": "Run", "name": "Clubloop",
                                 "moving_time": 3000}))["id"]
    c.iv.acts = [{"id": "x", "type": "Run", "start_date_local": f"{day(-1)}T07:00:00",
                  "paired_event_id": int(c.store.workout(ids["Rustige duurloop"])["event_id"])}]
    assert [w["event_id"] for w in run(c.staff.missed_sessions(TODAY))] == [eid]


def test_without_a_question_a_missed_session_stays_where_it_is(c):
    ids = missed_plan(c)
    c.staff.llm.changes = [change(ids["Rustige duurloop"], "move", date=day(0))]
    c.staff.queue_adapt("Something the coach noticed")
    run(c.run_adapt(c.bot))
    assert f"{day(-1)} Rustige duurloop" in c.iv.names()


def test_a_missed_session_isnt_taken_out(c):
    ids = missed_plan(c)
    c.staff.llm.changes = [change(ids["Rustige duurloop"], "remove")]
    run(c.change_sessions(c.bot, "iets"))
    assert f"{day(-1)} Rustige duurloop" in c.iv.names() and "er verandert niets in je kalender" in texts(c)[-1]


def test_a_change_that_came_to_nothing_is_tried_once_more(c):
    ids = missed_plan(c)
    answers = [{"message": "Klaar: verplaatst!", "changes": [change(999, "move", date=day(0))], "why_nothing": ""},
               {"message": "", "changes": [change(ids["Rustige duurloop"], "move", date=day(0))], "why_nothing": ""}]
    asked, inner = [], c.staff.llm.json

    async def answer(system, messages, schema, **kw):
        if schema is prompts.ADJUST_SCHEMA:
            asked.append(messages[-1]["content"])
            return answers.pop(0)
        return await inner(system, messages, schema, **kw)
    c.staff.llm.json = answer
    run(c.change_sessions(c.bot, "Yesterday's run to today"))
    assert f"{day(0)} Rustige duurloop" in c.iv.names() and "Klaar" not in texts(c)[-1]
    assert len(asked) == 2 and "id 999: there is no session with this id" in asked[1]


def test_never_says_it_was_moved_when_it_wasnt(c):
    missed_plan(c)
    before = c.iv.names()
    c.staff.llm.message, c.staff.llm.changes = "Done: ik heb de duurloop naar vandaag verschoven.", []
    run(c.change_sessions(c.bot, "Yesterday's run to today"))
    assert c.iv.names() == before and len(c.staff.llm.tasks("ADJUST_SCHEMA")) == 2
    assert "verschoven" not in texts(c)[-1] and "toch niet gelukt" in texts(c)[-1]
    assert not any("verschoven" in m["content"] for m in c.store.chat_since(0, 20))  # nor does the coach remember it so


def test_a_reason_for_changing_nothing_is_told(c):
    missed_plan(c)
    inner = c.staff.llm.json

    async def answer(system, messages, schema, **kw):
        result = await inner(system, messages, schema, **kw)
        return {**result, "why_nothing": "De interval staat al op donderdag."} if schema is prompts.ADJUST_SCHEMA else result
    c.staff.llm.json = answer
    run(c.change_sessions(c.bot, "Interval on Thursday"))
    assert texts(c)[-1].startswith("De interval staat al op donderdag.\n\n📅 Je plan blijft zoals het is")
    assert len(c.staff.llm.tasks("ADJUST_SCHEMA")) == 1


def test_an_answer_without_a_reply_is_asked_again(c):
    with_plan(c)
    c.staff.llm.checkin, good = {**ANSWER, "reply": ""}, {**ANSWER, "reply": "Mooi!"}
    inner, n = c.staff.llm.json, []

    async def answer(system, messages, schema, **kw):
        result = await inner(system, messages, schema, **kw)
        if schema is prompts.CHECKIN_SCHEMA:
            n.append(1)
            return result if len(n) == 1 else dict(good)
        if schema is prompts.CHAT_SCHEMA:
            n.append(1)
            return {**result, "reply": "" if len(n) == 1 else "Lekker!"}
        return result
    c.staff.llm.json = answer
    checkin(c, "Net klaar met rennen. Ging goed")
    assert "Mooi!" in texts(c)[-1] and len(n) == 2 and c.store.activity(ACT["id"])["state"] == "done"
    n.clear()
    run(c.handle_text("Sliep prima", c.ctx()))
    assert texts(c)[-1] == "Lekker!" and len(n) == 2


def test_the_error_is_in_the_athletes_language(c):
    with_plan(c)
    c.staff.llm.chat = {"reply": ""}
    run(c.handle_text("Sliep prima", c.ctx()))
    assert texts(c)[-1] == "⚠️ De coach gaf een onvolledig antwoord, probeer het nog eens."
    assert "Sliep prima" in [m["content"] for m in c.store.chat_since(0, 5)]  # "try again" is enough
