"""1.4.9: the go/skip advice for an optional session knows the day's other sessions, today's advice is given once more
after the update, and the morning message tips about notifications when they aren't set up."""

import time
import pytest

from coach import prompts
from test_logbook import TODAY, run
from test_logbook import Intervals
from test_panel import coach  # noqa: F401  (fixture)


class AdviceLLM:
    def __init__(self):
        self.tasks = []

    async def json(self, system, messages, schema, **kw):
        assert schema is prompts.OPTIONAL_CHECK_SCHEMA
        self.tasks.append(messages[-1]["content"])
        return {"go": True, "message": "✅ Doen, na het loslopen van vanavond."}


@pytest.fixture
def c(coach):  # noqa: F811
    async def nothing(*a, **k):
        return []

    _c = coach
    _c.iv = _c.staff.iv = Intervals()
    _c.today = _c.staff.today = lambda: TODAY

    _c.staff.sync_calendar = lambda *a: nothing()
    _c.iv.wellness = _c.iv.activities = nothing
    _c.staff.llm = AdviceLLM()
    day = TODAY.isoformat()
    w = dict(description="", purpose="", date=day)
    _c.store.create_plan(day, day, "", "", "{}", {}, [
        dict(w, sport="Run", name="Rustig loslopen Lelystad (avond)", duration_minutes=30, event_id="e1"),
        dict(w, sport="Workout", name="Lichte mobiliteit (hotelset)", duration_minutes=15, event_id="e2",
             optional=True, optional_condition="alleen als je je goed voelt")])
    return _c


def test_optional_advice_knows_the_other_sessions(c):
    out = run(c.staff.optional_advice(TODAY))
    assert "Rustig loslopen Lelystad (avond)" in c.staff.llm.tasks[0]
    assert "Never write as if the optional" in c.staff.llm.tasks[0]
    assert "Rustig loslopen Lelystad (avond) (30 min)" in out[0] and "mobiliteit" in out[1]


def test_advice_is_given_again_once_after_the_update(c):
    run(c.staff.optional_advice(TODAY))  # this morning
    c.cfg.morning_time = "00:00"
    run(c.redo_morning_advice())
    run(c.redo_morning_advice())
    assert len(c.staff.llm.tasks) == 2
    assert sum("🔁" in t for t, _ in c.bot.sent) == 1


def test_no_redo_for_sessions_that_were_never_advised(c):
    c.cfg.morning_time = "00:00"
    run(c.redo_morning_advice())
    assert c.staff.llm.tasks == []


def test_notification_tip_when_not_set_up(c):
    c.home, c.cfg.notify_service = object(), ""
    assert "💡" in c.notify_tip()
    assert c.notify_tip() == ""  # not again within a week
    c.store.set("notify_tip", {"count": 1, "last": time.time() - 8 * 86400})
    assert c.notify_tip()
    c.cfg.notify_service = "mobile_app_pixel"
    c.store.delete("notify_tip")
    assert c.notify_tip() == ""
