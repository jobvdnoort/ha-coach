"""Coaches on call (1.2): the head coach brings in coaches who aren't on the fixed staff when there's a reason."""

from datetime import timedelta

import pytest

from coach import prompts
from test_logbook import TODAY, FakeLLM, item, run
from test_logbook import c as logbook_coach  # noqa: F401  (fixture)
from test_panel import coach  # noqa: F401  (fixture)


class ConsultLLM(FakeLLM):
    def __init__(self):
        super().__init__()
        self.consult = {"role": "", "reason": ""}

    async def json(self, system, messages, schema, **kw):
        out = await super().json(system, messages, schema, **kw)
        if schema is prompts.CHAT_SCHEMA:
            out["consult"] = self.consult
        return out

    async def text(self, system, messages, **kw):
        self.calls.append((system, messages[-1]["content"], None))
        return "Rek je kuit rustig en loop twee dagen niet."


@pytest.fixture
def c(logbook_coach):  # noqa: F811
    logbook_coach.staff.llm = ConsultLLM()
    logbook_coach.staff.team = ["analyst", "run"]
    logbook_coach.staff.on_demand = True
    return logbook_coach


def coach_texts(c):
    return [m["text"] for m in c.store.messages_since(0) if m["role"] == "coach"]


def test_head_coach_asks_a_coach_on_call(c):
    c.staff.llm.consult = {"role": "recovery", "reason": "cramp in the calf"}
    run(c.panel_text("Mijn kuit kramp steeds"))
    msgs = coach_texts(c)
    assert msgs[0] == "Sterkte!"
    assert msgs[1] == "😴 Ik leg het even voor aan de herstelcoach…"
    assert msgs[2].startswith("😴 Advies van de herstelcoach:") and "Rek je kuit" in msgs[2]
    # everyone on the staff sees the advice from now on
    assert "cramp in the calf" in c.staff.system()
    # not twice on one day
    run(c.panel_text("Nog steeds kramp"))
    assert len(coach_texts(c)) == 4


def test_fixed_staff_isnt_asked(c):
    c.staff.llm.consult = {"role": "run", "reason": "pace question"}
    run(c.panel_text("Welk tempo?"))
    assert coach_texts(c) == ["Sterkte!"]


def test_switched_off(c):
    c.staff.on_demand = False
    c.staff.llm.chat_log = [item(kind="injury", title="Kuit")]
    c.staff.llm.consult = {"role": "recovery", "reason": "calf"}
    run(c.panel_text("Kuit doet pijn"))
    assert not any("herstelcoach" in t for t in coach_texts(c))
    assert prompts.NO_ON_CALL in c.staff.system()


def test_new_injury_in_logbook_brings_in_recovery_once(c):
    c.staff.llm.chat_log = [item(kind="injury", title="Kuit links")]
    run(c.panel_text("Kuit links trekt"))
    assert sum("Advies van de herstelcoach" in t for t in coach_texts(c)) == 1
    # the next day the same logbook item doesn't bring the coach in again
    c.today = c.staff.today = lambda: TODAY + timedelta(days=1)
    c.staff.llm.chat_log = [item(kind="injury", title="Kuit links", details="beter")]
    run(c.panel_text("Kuit iets beter"))
    assert sum("Advies van de herstelcoach" in t for t in coach_texts(c)) == 1


def test_guests_in_the_weekly_meeting(c):
    s = c.staff
    assert s.guests(TODAY) == []
    s.store.set("races", [{"date": (TODAY + timedelta(days=12)).isoformat(), "name": "Bruggenloop", "sport": "Run",
                           "distance_km": 15, "priority": "A", "goal": "", "notes": ""}])
    s.apply_log([item(kind="wellbeing", title="Druk op werk")], TODAY, "chat")
    s.store.delete("consult_queue")
    guests = dict(s.guests(TODAY))
    assert set(guests) == {"mental", "nutrition"} and "12 days" in guests["nutrition"]
    s.team = ["analyst", "nutrition", "mental"]  # on the fixed staff: no guests
    assert s.guests(TODAY) == []
