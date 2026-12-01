"""SMART goals: a vague goal gets a SMART proposal with buttons; take it, adjust it or keep your own."""

import asyncio
from datetime import date

import pytest

from coach import prompts
from test_goals import FakeIntervals
from test_panel import coach  # noqa: F401  (fixture)

TODAY = date(2026, 12, 1)

VAGUE = {"kind": "fitness", "title": "Fitter worden", "target": "", "target_date": "", "why": "meer energie",
         "start_test": "5 km hardlopen in een gelijkmatig tempo", "measure": "", "start_value": "", "target_value": "",
         "start_date": "2026-12-01", "realistic": "Haalbaar met 3 trainingen per week.",
         "smart_missing": ["measurable", "time_bound"],
         "proposal": {"title": "5 km onder 30 min", "target": "5 km hardlopen zonder te stoppen in minder dan 30 minuten",
                      "measure": "5 km test", "target_value": "< 30:00", "target_date": "2027-03-01"}}
SMART = {**VAGUE, "title": "Afvallen", "kind": "weight", "target": "Van 83 naar 79 kg", "measure": "gewicht (kg)",
         "start_value": "83.2 kg", "target_value": "79 kg", "target_date": "2027-04-01", "start_test": "",
         "realistic": "4 kg in 17 weken is ongeveer 0,3% per week: veilig.", "smart_missing": [], "proposal": None}


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def c(coach):  # noqa: F811
    coach.iv = coach.staff.iv = FakeIntervals()
    coach.today = coach.staff.today = lambda: TODAY
    seen = {}

    class LLM:
        async def json(self, system, messages, schema, **kw):
            seen["task"], seen["system"] = messages[-1]["content"], system
            if schema is prompts.GOALS_SCHEMA:
                return {"races": [], "goals": [dict(VAGUE)]}
            if schema is prompts.GOAL_REVISE_SCHEMA:
                return {"goal": {**VAGUE, "title": "5 km onder 29 min", "target": "5 km in minder dan 29 minuten",
                                 "measure": "5 km test", "target_value": "< 29:00", "target_date": "2027-04-01",
                                 "smart_missing": [], "proposal": None}}
            raise AssertionError(schema)
    coach.staff.llm = LLM()
    coach.seen = seen
    return coach


def coach_msgs(c):
    return [m for m in c.store.messages_since(0) if m["role"] == "coach"]


def test_vague_goal_gets_a_proposal(c):
    run(c.panel_text("/goals ik wil fitter worden"))
    assert "SMART" in c.seen["task"] and '"weight_kg": 83.2' in c.seen["task"]  # rules and real numbers go along
    assert "Athlete profile" in c.seen["system"]  # judged against what the staff knows (time, level)
    msg = coach_msgs(c)[0]
    assert "Dit doel is nog niet SMART (meetbaar, tijdgebonden). Mijn voorstel:" in msg["text"]
    assert "👉 5 km hardlopen zonder te stoppen in minder dan 30 minuten" in msg["text"]
    assert [b["text"] for row in msg["buttons"] for b in row] == ["✅ Neem dit voorstel over", "✏️ Ik pas het aan",
                                                                  "Laat mijn doel zo"]
    g = c.staff.active_goals()[0]
    assert g["smart_ok"] is False and "Not SMART yet (measurable, time_bound)" in c.staff.goals_text(TODAY)


def test_take_proposal(c):
    run(c.panel_text("/goals ik wil fitter worden"))
    msg = coach_msgs(c)[0]
    run(c.panel_button(msg["id"], msg["buttons"][0][0]["data"]))
    g = c.staff.active_goals()[0]
    assert (g["title"], g["target_value"], g["target_date"], g["smart_ok"]) == ("5 km onder 30 min", "< 30:00",
                                                                                 "2027-03-01", True)
    assert coach_msgs(c)[-1]["text"].startswith("✅ Doel vastgelegd: 5 km onder 30 min")
    assert "Not SMART" not in c.staff.goals_text(TODAY) and "Measured by 5 km test" in c.staff.goals_text(TODAY)


def test_adjust_goal(c):
    run(c.panel_text("/goals ik wil fitter worden"))
    msg = coach_msgs(c)[0]
    run(c.panel_button(msg["id"], msg["buttons"][1][0]["data"]))
    assert coach_msgs(c)[-1]["text"].startswith("Wat wil je aanpassen?")
    run(c.panel_text("liever onder de 29 minuten en 1 april"))
    assert "liever onder de 29 minuten" in c.seen["task"] and "Fitter worden" in c.seen["task"]
    g = c.staff.active_goals()[0]
    assert (g["title"], g["smart_ok"], g["start"]["metrics"]["fitness_ctl"]) == ("5 km onder 29 min", True, 48.3)
    assert "✅ SMART" in coach_msgs(c)[-1]["text"]


def test_keep_own_goal(c):
    run(c.panel_text("/goals ik wil fitter worden"))
    msg = coach_msgs(c)[0]
    run(c.panel_button(msg["id"], msg["buttons"][1][1]["data"]))
    g = c.staff.active_goals()[0]
    assert g["title"] == "Fitter worden" and g["kept_as_is"] and "Not SMART" not in c.staff.goals_text(TODAY)


def test_smart_goal_needs_no_buttons(c):
    run(c.staff.add_goals([dict(SMART)], TODAY))
    run(c.present_goal(c.bot, c.staff.active_goals()[0]))
    msg = coach_msgs(c)[-1]
    assert not msg["buttons"] and "✅ SMART" in msg["text"]
    assert "📐 Gemeten met: gewicht (kg) · 83.2 kg → 79 kg" in msg["text"]
    assert "🗓️ di 1 dec → do 1 apr" in msg["text"]
