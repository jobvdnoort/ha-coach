"""1.5.0: the staff can plan several weeks at once (e.g. the coming four weeks), as a block: first an outline of the
whole block, then every week written out from it. Days the athlete moves by hand in intervals.icu are followed."""

import asyncio
import re
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from coach import prompts, staff as staff_module
from coach.config import DAY_NAMES
from test_calendar_safety import FakeIntervals, meeting_update, wk
from test_panel import coach  # noqa: F401  (fixture)

TODAY = date(2026, 12, 19)  # Saturday
SUNDAY = date(2026, 12, 20)


class BlockLLM:
    """Answers the coach reports as text, the outline and the weeks as JSON. Records what it was asked."""

    def __init__(self, sessions_per_week=3):
        self.per_week, self.outline_tasks, self.week_tasks, self.report_tasks = sessions_per_week, [], [], []
        self.asked = []

    async def text(self, system, messages, **kw):
        self.report_tasks.append(messages[-1]["content"][-1]["text"])
        return "Report."

    async def json(self, system, messages, schema, **kw):
        content = messages[-1]["content"]
        task = content if isinstance(content, str) else content[-1]["text"]  # a retry is a plain string
        if schema is prompts.OUTLINE_SCHEMA:
            self.outline_tasks.append(task)
            weeks = re.findall(r"^\d\. (\d{4}-\d\d-\d\d) .*? up to and including (\d{4}-\d\d-\d\d)", task, re.M)
            return {"report": "Blok: eerst opbouw, kerst rustig.", "week_focus": "Week 1: rustig\nWeek 2: opbouw",
                    "memory_notes": "blok van 4 weken",
                    "weeks": [{"start": a, "end": b, "focus": f"focus {i}", "load": "build", "considerations": "",
                               "days": "di 45 min, do 60 min, za lang"} for i, (a, b) in enumerate(weeks, 1)]}
        assert schema is prompts.PLAN_SCHEMA
        self.week_tasks.append(task)
        self.asked.append(task)
        start, end = (re.search(r"between (\d{4}-\d\d-\d\d) and\s+(\d{4}-\d\d-\d\d)", task)
                      or re.search(r": (\d{4}-\d\d-\d\d) \(\w+\) up to and including (\d{4}-\d\d-\d\d)", task)).groups()
        first = date.fromisoformat(start)
        days = [first + timedelta(days=2 * i) for i in range(self.per_week)]
        days = [d for d in days if d <= date.fromisoformat(end)]
        return {"report": "Week.", "week_focus": "focus", "memory_notes": "",
                "workouts": [{"date": d.isoformat(), "sport": "Run", "name": f"Run {d.isoformat()}",
                              "duration_minutes": 45, "purpose": "rustig", "description": "- 45m Z2",
                              "flexible_until": "", "optional": False, "optional_condition": ""} for d in days]}


@pytest.fixture
def c(coach):  # noqa: F811
    async def nothing(*a, **k):
        return []

    coach.iv = coach.staff.iv = FakeIntervals()
    async def profile():
        return {}
    coach.iv.wellness = nothing
    coach.iv.athlete_profile = profile
    coach.today = coach.staff.today = lambda: TODAY
    coach.staff.llm = BlockLLM()
    coach.cfg.meeting_days = ["sun"]
    coach.store.create_plan("2026-12-14", "2026-12-20", "r", "f", "{}", {}, [])  # not the first plan
    return coach


def test_windows_and_weeks():
    assert staff_module.plan_window(TODAY) == (SUNDAY, date(2026, 12, 27))
    assert staff_module.plan_window(TODAY, 4) == (SUNDAY, date(2027, 1, 17))
    assert not staff_module.is_long_plan(*staff_module.plan_window(TODAY, 2))  # two weeks: one answer, as before
    assert staff_module.is_long_plan(*staff_module.plan_window(TODAY, 3))
    # Weeks run Monday to Sunday; a start on a Sunday joins the first full week instead of being a week of one day.
    assert staff_module.split_weeks(*staff_module.plan_window(TODAY, 4)) == [
        (SUNDAY, date(2026, 12, 27)), (date(2026, 12, 28), date(2027, 1, 3)),
        (date(2027, 1, 4), date(2027, 1, 10)), (date(2027, 1, 11), date(2027, 1, 17))]
    assert staff_module.split_weeks(date(2026, 12, 21), date(2027, 1, 17))[0] == (date(2026, 12, 21), date(2026, 12, 27))


def test_the_coach_knows_which_days_the_coming_four_weeks_are(c):
    assert "'The coming four weeks' (or 'next month') run from Sunday 20 December up to and including Sunday 17 January" \
        in c.staff.now_text()


def test_four_weeks_are_planned_as_a_block(c):
    period = (SUNDAY, date(2027, 1, 17))
    plan_id = asyncio.run(c.staff.hold_meeting(TODAY, period=period, wishes="Kerst bij familie op 25 en 26 december"))
    llm = c.staff.llm
    assert len(llm.outline_tasks) == 1 and len(llm.week_tasks) == 4  # an outline, then every week
    assert "next\n4 weeks" in llm.outline_tasks[0].replace("{", "") or "next 4 weeks" in " ".join(llm.outline_tasks[0].split())
    assert "Christmas" in llm.outline_tasks[0] and "races and goals" in llm.outline_tasks[0]
    assert "Kerst bij familie op 25 en 26 december" in llm.outline_tasks[0]  # what the athlete said reaches the outline…
    assert all("Kerst bij familie" in t for t in llm.week_tasks)  # …and every week
    assert all("focus 1" in t and "focus 4" in t for t in llm.week_tasks)  # every week sees the whole outline
    assert llm.report_tasks and all("plans 4 weeks in one go" in " ".join(t.split()) for t in llm.report_tasks)  # coaches know

    plan = c.store.plan(plan_id)
    assert (plan["start_date"], plan["end_date"]) == ("2026-12-20", "2027-01-17")
    assert plan["report"].startswith("Blok:") and plan["week_focus"].count("\n") == 1
    days = [w["date"] for w in c.store.workouts(plan_id)]
    assert days == sorted(days) and days[0] >= "2026-12-20" and days[-1] <= "2027-01-17"
    for first, last in staff_module.split_weeks(*period):  # sessions in every week of the block
        assert any(first.isoformat() <= d <= last.isoformat() for d in days), (first, last)
    assert not c.store.meeting_held(staff_module.week_key(TODAY))  # asked in the chat: not the weekend meeting
    assert "blok van 4 weken" in c.store.get("memory")[-1]["note"]


def test_a_week_that_comes_back_empty_is_asked_again(c):
    llm = c.staff.llm
    first = llm.json

    async def json(system, messages, schema, **kw):
        out = await first(system, messages, schema, **kw)
        content = messages[-1]["content"]
        text = content if isinstance(content, str) else content[-1]["text"]
        if schema is prompts.PLAN_SCHEMA and "week 2 of 4" in text and not hasattr(llm, "done"):
            llm.done = True
            return {**out, "workouts": []}  # a model that forgot the sessions of one week
        return out
    llm.json = json
    plan_id = asyncio.run(c.staff.hold_meeting(TODAY, period=(SUNDAY, date(2027, 1, 17))))
    assert any("2026-12-28" <= w["date"] <= "2027-01-03" for w in c.store.workouts(plan_id))


def test_a_block_is_sent_at_once_per_week_and_never_one_by_one(c):
    assert c.cfg.plan_review == "one_by_one"
    plan_id = asyncio.run(c.staff.hold_meeting(TODAY, period=(SUNDAY, date(2027, 1, 17))))
    asyncio.run(c.deliver_plan(c.bot, plan_id))
    assert not c.store.get("review")  # not session by session
    sent = [t for t, _ in c.bot.sent]
    text = "\n".join(sent)
    assert text.count("Week 1") >= 1 and "Week 4" in text
    assert "━━ Week 1" in text and "━━ Week 4" in text
    assert "- 45m Z2" not in text  # the overview doesn't repeat every workout text
    assert c.bot.sent[-1][1]  # with the buttons to include/exclude sessions and write them
    assert "move days yourself" in text or "dagen verschuiven" in text


def test_the_button_and_command_plan_four_weeks(c):
    seen = []

    async def run_meeting(bot, intro, initial=False, wishes="", period=None):
        seen.append(period)
        return True
    c.run_meeting = run_meeting

    class Q:
        data = "pw:4"
        message = SimpleNamespace(chat=SimpleNamespace(id=42), message_id=1)

        async def answer(self, *a, **k):
            pass
    asyncio.run(c.on_button(SimpleNamespace(callback_query=Q()), SimpleNamespace(bot=c.bot)))
    assert seen == [(TODAY, date(2027, 1, 17))]  # Saturday: today included, up to and including the fourth Sunday

    c.today = c.staff.today = lambda: SUNDAY  # on the meeting day itself: from tomorrow
    asyncio.run(c.cmd_meeting(meeting_update("/meeting 4"), SimpleNamespace(bot=c.bot)))
    asyncio.run(c.cmd_meeting(meeting_update("/meeting vier weken"), SimpleNamespace(bot=c.bot)))
    assert seen[1:] == [(date(2026, 12, 21), date(2027, 1, 17))] * 2
    asyncio.run(c.cmd_meeting(meeting_update("/meeting 9"), SimpleNamespace(bot=c.bot)))
    assert seen[3:] == [None]  # nine weeks is not a thing: that falls through to the ordinary meeting


def test_asked_for_four_weeks_while_a_week_plan_runs(c):
    """The one-week plan that's already there doesn't stop a plan for four weeks (the weekly one does stop a second one)."""
    week = c.store.create_plan("2026-12-20", "2026-12-27", "r", "f", "{}", {}, [wk("2026-12-22", "Run", "Run")])
    c.store.set_plan_status(week, "written")
    seen = []

    async def run_meeting(bot, intro, initial=False, wishes="", period=None):
        seen.append(period)
    c.run_meeting = run_meeting

    def press(data):
        class Q:
            message = SimpleNamespace(chat=SimpleNamespace(id=42), message_id=1)

            async def answer(self, *a, **k):
                pass
        Q.data = data
        asyncio.run(c.on_button(SimpleNamespace(callback_query=Q()), SimpleNamespace(bot=c.bot)))
    press("pw:")
    assert seen == []  # one week is already planned
    press("pw:4")
    assert len(seen) == 1


def test_the_weekend_with_a_block_looks_back_instead_of_planning_again(c):
    block = c.store.create_plan("2026-12-21", "2027-01-17", "r", "f", "{}", {}, [wk("2026-12-22", "Run", "Run")])
    c.store.set_plan_status(block, "written")
    c.today = c.staff.today = lambda: SUNDAY
    checks = []

    async def run_check(bot, plan_id, coming=False):
        checks.append((plan_id, coming))

    async def hold_meeting(*a, **k):
        raise AssertionError("no new plan: the block covers the coming weeks")
    c.run_check, c.staff.hold_meeting = run_check, hold_meeting
    asyncio.run(c.fallback_meeting_job(SimpleNamespace(bot=c.bot)))
    asyncio.run(c.fallback_meeting_job(SimpleNamespace(bot=c.bot)))  # once a week
    assert checks == [(block, True)]
    c.today = c.staff.today = lambda: date(2026, 12, 23)  # not on a meeting day
    asyncio.run(c.fallback_meeting_job(SimpleNamespace(bot=c.bot)))
    assert checks == [(block, True)]


def test_the_check_inside_a_block_only_looks_at_that_week(c):
    block = c.store.create_plan("2026-12-21", "2027-01-17", "r", "f", "{}", {}, [
        wk("2026-12-22", "Run", "A"), wk("2026-12-29", "Run", "B"), wk("2027-01-12", "Run", "C")])
    c.store.set_plan_status(block, "written")
    for w in c.store.workouts(block):
        c.store.db.execute("UPDATE workouts SET event_id=? WHERE id=?", (f"e{w['id']}", w["id"]))
    c.store.db.commit()
    c.today = c.staff.today = lambda: date(2026, 12, 23)
    tasks = []

    class CheckLLM:
        async def json(self, system, messages, schema, **kw):
            tasks.append(messages[-1]["content"][-1]["text"])
            return {"report": "ok", "change_summary": "", "change_request": "", "memory_notes": "", "follow_up": None}
    c.staff.llm = CheckLLM()
    asyncio.run(c.staff.hold_check(date(2026, 12, 23), block, until=date(2026, 12, 27)))
    assert "2026-12-22 Run A" not in tasks[0]  # before today
    assert "Run B" not in tasks[0] and "Run C" not in tasks[0]  # next weeks of the block aren't this week's business
    assert "up to and including 2026-12-27" in tasks[0]


def test_sessions_moved_by_hand_in_the_calendar_are_followed(c):
    """'I can move days myself': a session moved to another day in intervals.icu follows to that day, and one that's
    removed is forgotten as before."""
    pid = c.store.create_plan("2026-12-21", "2027-01-17", "r", "f", "{}", {}, [
        wk("2026-12-22", "Run", "Tuesday run", flexible_until="2026-12-23"), wk("2026-12-29", "Run", "Next Tuesday"),
        wk("2026-12-30", "Ride", "Gone")])
    for w in c.store.workouts(pid):
        asyncio.run(c.staff.write_workout(w))
    c.store.set_plan_status(pid, "written")
    ids = {w["name"]: w["event_id"] for w in c.store.workouts(pid)}
    # moved: Tuesday run to Friday (past its flexible window), next Tuesday to Wednesday; deleted: the ride
    c.iv.cal[ids["Tuesday run"]] = ("2026-12-25", "Run", "Tuesday run")
    c.iv.cal[ids["Next Tuesday"]] = ("2026-12-30", "Run", "Next Tuesday")
    del c.iv.cal[ids["Gone"]]

    async def events(oldest, newest):
        return [{"id": k, "start_date_local": f"{d}T00:00:00"} for k, (d, _, _) in c.iv.cal.items() if oldest <= d <= newest]
    c.iv.events = events
    asyncio.run(c.staff.sync_calendar(date(2026, 12, 22), date(2026, 12, 22)))
    by_name = {w["name"]: w for w in c.store.workouts(pid)}
    assert by_name["Tuesday run"]["date"] == "2026-12-25" and by_name["Tuesday run"]["event_id"] == ids["Tuesday run"]
    assert by_name["Tuesday run"]["flex_until"] is None  # its old window no longer applies
    assert by_name["Next Tuesday"]["date"] == "2026-12-30"  # a session far ahead is followed as well
    assert by_name["Gone"]["event_id"] == ids["Gone"]  # outside the asked days: not judged as removed
    asyncio.run(c.staff.sync_calendar(date(2026, 12, 30), date(2026, 12, 30)))
    assert {w["name"]: w["event_id"] for w in c.store.workouts(pid)}["Gone"] is None  # its day: forgotten
    assert [w["name"] for w in c.store.scheduled_on("2026-12-25")] == ["Tuesday run"]


def test_every_new_text_is_translated():
    import ast
    from pathlib import Path

    from coach import bot as bot_module, texts
    found = set()
    for module in (staff_module, bot_module):
        tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
        found |= {n.args[0].value for n in ast.walk(tree) if isinstance(n, ast.Call)
                  and getattr(n.func, "attr", "") == "t" and n.args and isinstance(n.args[0], ast.Constant)
                  and isinstance(n.args[0].value, str)}
    wanted = [s for s in found if "week" in s.lower() or "4" in s]
    assert wanted and sorted(s for s in wanted if s not in texts.NL) == []


def test_days_are_names_the_config_knows():
    assert DAY_NAMES[SUNDAY.weekday()] == "sun"
