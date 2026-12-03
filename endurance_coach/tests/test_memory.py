"""1.4.1: the coach remembers what was said and doesn't ask it again (morning check-in, check-in after training,
planned questions, the morning advice)."""

import time

import pytest

from coach import prompts, staff as staff_module
from test_logbook import FakeLLM, Intervals, TODAY, run
from test_panel import coach  # noqa: F401  (fixture)


@pytest.fixture
def c(coach, monkeypatch):  # noqa: F811
    coach.iv = coach.staff.iv = Intervals()
    coach.today = coach.staff.today = lambda: TODAY
    coach.staff.llm = FakeLLM()

    async def pack(*a, **k):
        return {"today": TODAY.isoformat()}
    monkeypatch.setattr(staff_module, "build_pack", pack)
    return coach


def sent(c):
    return [t for t, _ in c.bot.sent]


def test_morning_checkin_knows_what_was_said(c):
    c.store.add_chat("assistant", "Doe vandaag de mobiliteitsset, geen extra run.")
    c.store.add_chat("user", "Benen voelen nog wat licht zwaar van gisteren, verder prima geslapen.")
    run(c.staff.wellbeing_opener(TODAY))
    task = c.staff.llm.calls[-1][1]
    assert "licht zwaar van gisteren" in task and "Athlete:" in task and "Coach:" in task
    assert "Don't ask what they already told you" in task


def test_no_morning_checkin_when_you_already_talked_today(c):
    c.store.add_chat("user", "Hij heet hotelset, maar ik ben gewoon thuis.")
    run(c.wellbeing_job(c.ctx()))
    assert sent(c) == [] and c.staff.llm.calls == []


def test_morning_checkin_when_you_talked_only_yesterday(c):
    c.store.db.execute("INSERT INTO chat(role, content, ts) VALUES('user', 'gisteren', ?)", (time.time() - 30 * 3600,))
    c.store.db.commit()
    run(c.wellbeing_job(c.ctx()))
    assert [t.strip() for t in sent(c)] == ["Goedemorgen!"]


def test_checkin_after_training_knows_the_conversation(c):
    c.store.add_chat("user", "Vanochtend alleen ontbijt om 8 uur, verder niks.")
    c.store.add_activity({"id": "a1", "start_date_local": "2026-12-01T12:00:00", "type": "Run", "name": "3x2 km",
                          "moving_time": 3600}, "asked")
    run(c.staff.handle_checkin("a1", "Ging goed, geen pijntjes", False))
    task = next(m for _, m, s in c.staff.llm.calls if s is prompts.CHECKIN_SCHEMA)
    assert "alleen ontbijt om 8 uur" in task


class RecheckLLM:
    def __init__(self):
        self.tasks = []

    async def json(self, system, messages, schema, **kw):
        assert schema is prompts.FOLLOW_UP_RECHECK_SCHEMA
        self.tasks.append(messages[-1]["content"])
        return {"question": ""}


def test_planned_question_is_checked_against_the_check_in_with_times(c):
    asked = time.time() - 20 * 3600  # planned yesterday for today
    c.store.add_chat("assistant", "🏃 Drimmelen - 3x2 km op wedstrijdtempo\n\nHoe ging het?")
    c.store.add_chat("user", "Ging goed, de laatste 800 m wind tegen.")
    c.staff.llm = RecheckLLM()
    assert run(c.staff.recheck_follow_up("Hoe ging de training vandaag?", asked)) == ""
    task = c.staff.llm.tasks[0]
    assert "wind tegen" in task and "Drimmelen" in task and "Never ask how a session went" in task


def test_follow_ups_never_ask_how_a_session_went():
    assert "Never plan a question about how a training session went" in prompts.FOLLOW_UP_RULES


def test_the_morning_advice_is_remembered(c):
    async def advice(today):
        return ["Optioneel vandaag: mobiliteit (20 min)\nDoen, maar licht houden."]

    async def nothing(today):
        return []
    c.staff.optional_advice, c.staff.roll_flexible = advice, nothing
    c.staff.review_profile = lambda *a, **k: nothing(None)
    run(c.morning_job(c.ctx()))
    assert any("mobiliteit" in m["content"] for m in c.store.recent_chat(5) if m["role"] == "assistant")
