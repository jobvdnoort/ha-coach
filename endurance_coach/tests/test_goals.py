"""Goals beyond races: start measurement, progress, and showing them. intervals.icu and the AI are faked."""

import ast
import asyncio
from datetime import date
from pathlib import Path

import pytest

from coach import texts
from test_panel import coach  # noqa: F401  (fixture)

TODAY = date(2026, 12, 1)


class FakeIntervals:
    def __init__(self, weight=83.2):
        self.weight = weight

    async def wellness(self, oldest, newest):
        return [{"id": "2026-11-30", "weight": self.weight, "restingHR": 52, "hrv": 61.0, "ctl": 48.3},
                {"id": "2026-12-01", "restingHR": 51}]

    async def athlete_profile(self):
        return {"sportSettings": [{"types": ["Ride"], "ftp": 240}, {"types": ["Run"], "threshold_pace": 1000 / 290}]}

    async def activities(self, oldest, newest):
        return [{"moving_time": 3600}] * 12


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def staff(coach):  # noqa: F811
    coach.iv = coach.staff.iv = FakeIntervals()
    coach.today = coach.staff.today = lambda: TODAY
    return coach.staff


def test_goal_gets_a_start_measurement(staff):
    added = run(staff.add_goals([
        {"kind": "weight", "title": "5 kilo afvallen", "target": "78 kg", "target_date": "2027-06-01", "why": "", "start_test": ""},
        {"kind": "fitness", "title": "Fitter worden", "target": "", "target_date": "", "why": "", "start_test": "5 km hardlopen"},
    ], TODAY))
    assert added[0]["start"]["metrics"] == {"weight_kg": 83.2, "hours_per_week": 3.0}
    assert added[1]["start"]["metrics"] == {"fitness_ctl": 48.3, "resting_hr": 51, "hrv": 61.0, "bike_ftp_w": 240,
                                            "run_threshold_pace": "4:50/km"}
    # the same active goal twice is not added again
    assert run(staff.add_goals([{"kind": "weight", "title": "5 KILO AFVALLEN", "target": "", "target_date": "",
                                  "why": "", "start_test": ""}], TODAY)) == []
    text = staff.goals_text(TODAY)
    assert "1. [weight] 5 kilo afvallen: 78 kg by 2027-06-01 (182 days to go)" in text
    assert "start test '5 km hardlopen': STILL TO DO" in text
    assert "goals" in staff.system() and "Fitter worden" in staff.system()


def test_progress_and_start_test(staff):
    run(staff.add_goals([{"kind": "fitness", "title": "Fitter", "target": "", "target_date": "", "why": "",
                          "start_test": "5 km"}], TODAY))
    first = staff.record_progress([{"goal": 1, "measurement": "5 km in 27:30"}], TODAY)
    assert first[0]["start"] is True
    later = staff.record_progress([{"goal": 1, "measurement": "5 km in 26:40"}, {"goal": 9, "measurement": "x"}], TODAY)
    assert len(later) == 1 and "start" not in later[0]
    g = staff.active_goals()[0]
    assert g["start"]["test_result"] == "5 km in 27:30" and len(g["progress"]) == 2
    assert "Since then: 2026-12-01 5 km in 26:40" in staff.goals_text(TODAY)


def test_weight_without_data_asks_for_start(coach):  # noqa: F811
    coach.iv = coach.staff.iv = FakeIntervals(weight=None)
    coach.today = coach.staff.today = lambda: TODAY

    async def parse(text, today):
        return {"races": [], "goals": [{"kind": "weight", "title": "Afvallen", "target": "-5 kg", "target_date": "",
                                        "why": "", "start_test": ""}]}
    coach.staff.parse_goals = parse
    run(coach.panel_text("/goals ik wil 5 kilo afvallen"))
    msgs = [m["text"] for m in coach.store.messages_since(0)]
    assert "Nieuw doel: Afvallen" in msgs[1] and "Uur per week: 3.0 h" in msgs[1]
    assert "🎯 Je doelen" in msgs[2] and "Uur per week: 3.0 h (start)" in msgs[2]
    # no weight in intervals.icu: the first weight the athlete tells is the start
    coach.staff.record_progress([{"goal": 1, "measurement": "84 kg"}], TODAY)
    assert coach.staff.active_goals()[0]["start"]["manual"] == "84 kg"
    # with a weight from intervals.icu, a reported weight is progress, not the start
    coach.iv.weight = 83.0
    run(coach.staff.add_goals([{"kind": "weight", "title": "Nog meer afvallen", "target": "", "target_date": "",
                                "why": "", "start_test": ""}], TODAY))
    saved = coach.staff.record_progress([{"goal": 2, "measurement": "82.4 kg"}], TODAY)
    assert "start" not in saved[0] and "manual" not in coach.staff.active_goals()[1]["start"]


def test_goals_overview_shows_start_and_now(coach):  # noqa: F811
    coach.iv = coach.staff.iv = FakeIntervals()
    coach.today = coach.staff.today = lambda: TODAY
    run(coach.staff.add_goals([{"kind": "weight", "title": "Afvallen", "target": "78 kg", "target_date": "",
                                "why": "", "start_test": ""}], TODAY))
    coach.iv.weight = 81.9
    run(coach.panel_text("/doelen"))
    shown = coach.store.messages_since(0)[-1]["text"]
    assert "Gewicht: 83.2 kg (start) → 81.9 kg nu" in shown


def test_done_and_remove(coach):  # noqa: F811
    coach.iv = coach.staff.iv = FakeIntervals()
    coach.today = coach.staff.today = lambda: TODAY
    run(coach.staff.add_goals([{"kind": "habit", "title": "3x per week", "target": "", "target_date": "", "why": "",
                                "start_test": ""}, {"kind": "other", "title": "Marathon ooit", "target": "",
                                                    "target_date": "", "why": "", "start_test": ""}], TODAY))
    run(coach.panel_text("/goals done 1"))
    run(coach.panel_text("/goals remove 1"))
    run(coach.panel_text("/goals remove 5"))
    msgs = [m["text"] for m in coach.store.messages_since(0) if m["role"] == "coach"]
    assert msgs[0].startswith("🏆 Doel behaald: 3x per week") and msgs[1] == "🗑️ Verwijderd: Marathon ooit"
    assert msgs[2] == "Er is geen doel 5. /goals toont de nummers."
    assert coach.staff.active_goals() == [] and [g["status"] for g in coach.staff.goals()] == ["achieved"]


def test_new_texts_are_translated():
    """Every literal passed to self.t(...) in goal and panel code has a Dutch translation."""
    src = Path(texts.__file__).with_name("bot.py").read_text(encoding="utf-8")
    start = src.index("# ---------------------------------------------------------------- goals")
    end = src.index("async def cmd_races")
    calls = [n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Call) and getattr(n.func, "attr", None) == "t"]
    literals = {n.args[0].value for n in calls if n.args and isinstance(n.args[0], ast.Constant)
                and start <= _offset(src, n) < end}
    labels = {label for label, _ in __import__("coach.bot", fromlist=["METRIC_LABELS"]).METRIC_LABELS.values()}
    menu = {d for _, d in __import__("coach.bot", fromlist=["MENU_COMMANDS"]).MENU_COMMANDS}
    missing = sorted(s for s in literals | labels | menu if s not in texts.NL and s not in ("HRV", "FTP"))
    assert missing == []


def _offset(src, node):
    lines = src.splitlines(keepends=True)
    return sum(len(x) for x in lines[:node.lineno - 1]) + node.col_offset


def test_chat_saves_progress_and_new_goal(coach):  # noqa: F811
    coach.iv = coach.staff.iv = FakeIntervals()
    coach.today = coach.staff.today = lambda: TODAY
    run(coach.staff.add_goals([{"kind": "weight", "title": "Afvallen", "target": "", "target_date": "", "why": "",
                                "start_test": ""}], TODAY))

    async def chat(text, today):
        saved = coach.staff.record_progress([{"goal": 1, "measurement": "82.5 kg"}], today)
        return {"reply": "Lekker bezig!", "change_request": "", "saved_progress": saved,
                "new_goal": "The athlete wants to run a sub-25 5 km."}

    async def parse(text, today):
        assert "sub-25" in text
        return {"races": [], "goals": [{"kind": "performance", "title": "5 km onder 25 min", "target": "<25:00",
                                        "target_date": "", "why": "", "start_test": "5 km tijdrit"}]}
    coach.staff.chat, coach.staff.parse_goals = chat, parse
    run(coach.panel_text("Ik woog vanochtend 82,5 en ik wil de 5 km onder 25 minuten lopen"))
    msgs = [m["text"] for m in coach.store.messages_since(0) if m["role"] == "coach"]
    assert msgs[0] == "Lekker bezig!"
    assert msgs[1] == '📏 Opgeslagen bij je doel "Afvallen": 82.5 kg'
    assert msgs[2].startswith("⏱️ Nieuw doel: 5 km onder 25 min") and "5 km tijdrit" in msgs[2]
    assert [g["title"] for g in coach.staff.active_goals()] == ["Afvallen", "5 km onder 25 min"]
