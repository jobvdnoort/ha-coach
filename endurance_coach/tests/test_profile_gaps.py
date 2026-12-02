"""Intake topics and asking later for what's missing (one thing at a time, health first)."""

import asyncio
from datetime import date, timedelta

import pytest

from coach import prompts, staff as staff_module
from test_goals import FakeIntervals
from test_panel import coach  # noqa: F401  (fixture)

TODAY = date(2026, 12, 1)


class FakeLLM:
    def __init__(self, missing):
        self.missing, self.calls = missing, []

    async def json(self, system, messages, schema, **kw):
        self.calls.append((system, messages[-1]["content"], schema))
        if schema is prompts.GAPS_SCHEMA:
            return {"missing": self.missing}
        return {"reply": "Top!", "change_request": "", "team_note": "", "profile_note": "", "goal_progress": [],
                "new_goal": "", "asked_about": "medication"}

    async def text(self, system, messages, **kw):
        self.calls.append((system, messages[-1]["content"], None))
        return "Goedemorgen!"


@pytest.fixture
def staff(coach, monkeypatch):  # noqa: F811
    s = coach.staff
    s.chat = staff_module.Staff.chat.__get__(s)  # the panel fixture fakes chat; use the real one here
    s.iv = FakeIntervals()
    s.today = lambda: TODAY
    s.llm = FakeLLM(["sleep", "medication", "parq", "equipment"])
    s.store.set("profile", "Goals: marathon. Injuries: none.")

    async def pack(*a, **k):
        return {"today": TODAY.isoformat()}
    monkeypatch.setattr(staff_module, "build_pack", pack)
    return s


def run(coro):
    return asyncio.run(coro)


def test_gaps_health_first_and_cached(staff):
    assert run(staff.refresh_gaps()) == ["parq", "medication", "sleep", "equipment"]
    run(staff.refresh_gaps())
    assert len(staff.llm.calls) == 1  # nothing changed: no new check
    staff.store.set("profile", "Goals: marathon. Injuries: none. PAR-Q: all no.")
    run(staff.refresh_gaps())
    assert len(staff.llm.calls) == 2


def test_one_question_at_a_time(staff):
    run(staff.refresh_gaps())
    assert staff.gap_due(TODAY) == "parq"
    staff.mark_gap_asked("parq", TODAY)
    assert staff.gap_due(TODAY + timedelta(days=1)) is None  # pause between questions
    assert staff.gap_due(TODAY + timedelta(days=3)) == "medication"  # parq was asked recently
    assert staff.gap_due(TODAY + timedelta(days=15)) == "parq"  # still missing two weeks later: ask again


def test_wellbeing_checkin_asks_the_parq(staff):
    run(staff.wellbeing_opener(TODAY))
    task = staff.llm.calls[-1][1]
    assert "7 standard health questions" in task and "chest pain" in task
    assert staff.store.get("gap_asked") == {"parq": TODAY.isoformat()}
    run(staff.wellbeing_opener(TODAY + timedelta(days=1)))
    assert "standard health questions" not in staff.llm.calls[-1][1]  # not every morning


def test_chat_may_ask_one_gap(staff):
    run(staff.refresh_gaps())
    staff.mark_gap_asked("parq", TODAY - timedelta(days=5))
    run(staff.chat("Hoi coach", TODAY))
    system = staff.llm.calls[-1][0]
    assert "medication: medication that affects heart rate" in system and "You may ask about ONE" in system
    assert staff.store.get("gap_asked")["medication"] == TODAY.isoformat()
    run(staff.chat("En nog iets", TODAY))
    assert "Don't bring these up yourself now" in staff.llm.calls[-1][0]


def test_intake_covers_all_blocks(staff):
    task = prompts.INTAKE_TASK.format(language="Nederlands", fixed="", profile="", overview="{}",
                                      headings=prompts.PROFILE_HEADINGS, smart=prompts.SMART_RULES, sports="swim",
                                      roles="- run")
    # 1.3: a shorter core in the intake; the rest is asked later (profile gaps)
    for words in ["PAR-Q", "beta blockers", "why it matters", "hours per week", "minutes per session", "sleep",
                  "niggles", "allergies", "sensitive topic", "light", "close", "intervals.icu", "cleared them",
                  "SMART", "0.5-1% of body weight", "team_proposal", "asks the rest later"]:
        assert words in task, words
    for heading in ["Health & medical", "Goals & motivation", "Preferences", "Lifestyle & recovery",
                    "Location & equipment", "Coaching style & communication"]:
        assert heading in prompts.PROFILE_HEADINGS
    assert prompts.PROFILE_TASK.format(language="x", profile="p", update="u", headings=prompts.PROFILE_HEADINGS,
                                       rules=prompts.PROFILE_RULES)
