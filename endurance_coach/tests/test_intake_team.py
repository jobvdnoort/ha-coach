"""1.3: the intake by the head coach, before intervals.icu is connected, and the proposal for the fixed staff."""

import asyncio
import copy
from datetime import date, timedelta


from coach import config, prompts
from coach.athletes import Hub
from coach.bot import CoachBot
from coach.staff import NOT_CONNECTED, Staff
from coach.storage import Store
from test_goals import FakeIntervals

TODAY = date(2026, 12, 1)


class IntakeLLM:
    """The head coach: one question, then done with a team proposal."""

    def __init__(self):
        self.systems, self.turns = [], 0

    async def json(self, system, messages, schema, **kw):
        self.systems.append(system)
        self.messages = messages
        if schema is prompts.INTAKE_SCHEMA:
            self.turns += 1
            if self.turns == 1:
                return {"reply": "Wat is je doel?", "done": False, "profile": "", "fixed_sessions": [], "races": [],
                        "goals": [], "sports": [], "guidance": "normal", "team_proposal": []}
            return {"reply": "Dank je! Ik stel nu een team voor.", "done": True, "profile": "Goals: 10 km onder 50 min",
                    "fixed_sessions": [], "races": [], "goals": [], "sports": ["run", "strength"], "guidance": "light",
                    "team_proposal": [{"role": "run", "reason": "je loopdoel"},
                                      {"role": "recovery", "reason": "je kuit"},
                                      {"role": "triathlon", "reason": "x"}]}
        if schema is prompts.TEAM_SCHEMA:
            return {"sports": ["run"], "guidance": "close",
                    "team_proposal": [{"role": "run", "reason": "lopen"}, {"role": "mental", "reason": "stress"}]}
        if schema is prompts.GAPS_SCHEMA:
            return {"missing": []}
        raise AssertionError(schema)


class Intervals(FakeIntervals):
    async def activities(self, oldest, newest):
        return []


class NoIntervals(FakeIntervals):
    async def activities(self, oldest, newest):
        raise AssertionError("intervals.icu is not connected")


def run(coro):
    return asyncio.run(coro)


def make_coach(tmp_path, intervals_key="", **opts):
    o = copy.deepcopy(config.DEFAULTS)
    o["ai"]["api_key"] = "sk"
    o["intervals"]["api_key"] = intervals_key
    o["coach"]["language"] = "Nederlands"
    o.update(opts)
    c = CoachBot(config.from_options(o), Store(str(tmp_path)))
    c.today = c.staff.today = lambda: TODAY
    c.staff.llm = IntakeLLM()
    c.iv = c.staff.iv = Intervals() if intervals_key else NoIntervals()
    c.schedule = lambda: None
    c.meetings = []

    async def meeting(bot, intro, initial=False):
        c.meetings.append(initial)
        return True
    c.run_meeting = meeting

    async def nothing(*a, **k):
        return None
    c.ask_next = nothing
    c.seed_log_quietly = nothing
    c.staff._refresh_gaps_quietly = nothing
    return c


async def settle(c):
    for _ in range(30):
        await asyncio.sleep(0.01)


def texts(c):
    return [m["text"] for m in c.store.messages_since(0) if m["role"] == "coach"]


def buttons(c):
    return [b["data"] for m in c.store.messages_since(0) for row in (m.get("buttons") or []) for b in row]


def test_intake_starts_without_intervals(tmp_path):
    c = make_coach(tmp_path)
    assert c.missing() == ["intervals"] and c.can_talk() and c.panel_state()["ready"]

    async def go():
        await c.start()
        await settle(c)
    run(go())
    msgs = texts(c)
    assert msgs[0].startswith("🤝 Hoi, ik ben je hoofdcoach.") and msgs[1] == "Wat is je doel?"
    assert c.store.get("intake_overview") == NOT_CONNECTED
    assert "Never ask for an API key" in c.staff.llm.systems[0]
    # commands that need data explain how to connect
    run(c.panel_text("/plan"))
    assert "Koppel eerst intervals.icu" in texts(c)[-1]


def test_intake_done_proposes_team_and_waits_for_intervals(tmp_path):
    c = make_coach(tmp_path)
    c.store.set("greeted", True)
    run(c.staff.start_intake(TODAY, connected=False))
    saved = []

    async def on_settings(data):
        saved.append(data)
    c.on_settings = on_settings
    run(c.panel_text("10 km onder de 50 minuten"))
    msgs = texts(c)
    proposal = c.store.get("team_proposal")
    assert proposal["team"] == ["recovery", "run"] and proposal["guidance"] == "light"  # unknown roles left out
    assert "👥 Mijn voorstel voor je vaste staf" in msgs[-1] and "Herstelcoach: je kuit" in msgs[-1]
    assert "Op afroep" in msgs[-1] and "licht:" in msgs[-1]
    assert buttons(c)[-2:] == ["tm:ok", "tm:edit"]
    assert c.store.get("first_meeting_pending") == TODAY.isoformat()

    async def ok():
        msg = [m for m in c.store.messages_since(0) if m.get("buttons")][-1]
        await c.panel_button(msg["id"], "tm:ok")
        await settle(c)
    run(ok())
    assert saved == [{"team": ["recovery", "run"], "wellbeing_days": ["mon"],
                      "planning": {"reminder_hours": 0, "missed_check_time": ""}}]
    assert "Koppel" not in texts(c)[-1] and "Zodra je intervals.icu koppelt" in texts(c)[-1]
    assert c.meetings == [] and not c.store.get("team_proposal")


def test_connecting_intervals_later_starts_the_first_meeting(tmp_path):
    c = make_coach(tmp_path)
    c.store.set("greeted", True)
    c.store.set("profile", "p")
    c.store.set("first_meeting_pending", TODAY.isoformat())
    c2 = make_coach(tmp_path, intervals_key="iv")

    async def go():
        await c2.start()
        await settle(c2)
    run(go())
    assert c2.meetings == [True] and not c2.store.get("first_meeting_pending")


def test_connecting_during_the_intake_reads_the_history(tmp_path):
    c = make_coach(tmp_path)
    c.store.set("greeted", True)
    run(c.staff.start_intake(TODAY, connected=False))
    c2 = make_coach(tmp_path, intervals_key="iv")

    async def go():
        await c2.start()
        await settle(c2)
    run(go())
    assert c2.store.get("intake_overview") != NOT_CONNECTED
    assert texts(c2)[-1].startswith("✓ intervals.icu is gekoppeld")


def test_adjust_instead(tmp_path):
    c = make_coach(tmp_path, intervals_key="iv")
    c.store.set("greeted", True)
    c.store.set("profile", "p")
    run(c.panel_text("/team"))
    assert c.store.get("team_proposal")["team"] == ["run", "mental"]
    assert "intensief:" in texts(c)[-1]

    async def edit():
        msg = [m for m in c.store.messages_since(0) if m.get("buttons")][-1]
        await c.panel_button(msg["id"], "tm:edit")
    run(edit())
    assert c.store.get("team_proposal") and texts(c)[-1].startswith("Wat wil je anders?")
    assert c.store.get("awaiting_team_edit")

    run(c.panel_text("Liever geen mental coach, wel een fietscoach"))
    task = c.staff.llm.messages[0]["content"]
    assert "Liever geen mental coach, wel een fietscoach" in task and "fixed staff run, mental, guidance close" in task
    assert not c.store.get("awaiting_team_edit")
    assert buttons(c)[-2:] == ["tm:ok", "tm:edit"]  # a new proposal to accept
    assert c.meetings == []  # /team for someone who already coaches: no first meeting


def test_unanswered_proposal_doesnt_block_the_first_meeting(tmp_path):
    c = make_coach(tmp_path, intervals_key="iv")
    c.store.set("first_meeting_pending", (TODAY - timedelta(days=1)).isoformat())
    c.store.set("team_proposal", {"team": ["run"], "reasons": {}, "guidance": "normal", "sports": [], "date": ""})

    async def go():
        c.staff.roll_flexible = c.staff.optional_advice = lambda today: _empty()
        await c.morning_job(c.ctx())
        await settle(c)
    run(go())
    assert c.meetings == [True] and not c.store.get("team_proposal")


async def _empty():
    return []


def test_existing_athlete_notices_nothing(tmp_path):
    """Someone who has been coached since 1.x: no intake, no proposal, no first meeting on start."""
    c = make_coach(tmp_path, intervals_key="iv")
    c.store.set("greeted", True)
    c.store.set("profile", "Marathon in April")
    plan_id = c.store.create_plan("2026-11-30", "2026-12-06", "r", "f", "{}", {"triathlon": "old minutes"}, [])
    c.store.delete("coach_plans_chosen")  # a database from before 1.6; planning by the coach is only the new default
    c = make_coach(tmp_path, intervals_key="iv")
    assert c.cfg.plan_review == "one_by_one" and not c.staff.coach_plans

    async def go():
        await c.start()
        await settle(c)
    run(go())
    assert texts(c) == [] and c.meetings == [] and not c.store.get("team_proposal")
    assert c.store.plan(plan_id)


def test_accept_saves_like_the_panel_and_starts_the_first_meeting(tmp_path, monkeypatch):
    from test_athletes import FakeSupervisor, owner_options
    meetings = []

    async def meeting(self, bot, intro, initial=False):
        meetings.append(initial)

    async def nothing(*a, **k):
        return None
    monkeypatch.setattr(CoachBot, "run_meeting", meeting)
    monkeypatch.setattr(CoachBot, "schedule", lambda self: None)
    monkeypatch.setattr(CoachBot, "ask_next", nothing)
    monkeypatch.setattr(CoachBot, "seed_log_quietly", nothing)
    monkeypatch.setattr(Staff, "_refresh_gaps_quietly", nothing)
    store = Store(str(tmp_path))
    store.set("greeted", True)
    store.set("profile", "p")
    store.set("first_meeting_pending", TODAY.isoformat())
    store.set("team_proposal", {"team": ["run", "mental"], "reasons": {}, "guidance": "close", "sports": [], "date": ""})
    store.db.close()
    sup = FakeSupervisor()
    hub = Hub(owner_options(), str(tmp_path), supervisor=sup)

    async def go():
        await hub.start()
        c = hub.coaches["owner"]
        await c.accept_team(c.bot)
        for _ in range(50):
            await asyncio.sleep(0.01)
    run(go())
    assert sup.saved["team"] == ["run", "mental"]  # valid for Home Assistant (FakeSupervisor checks the schema)
    assert sup.saved["wellbeing_days"] == ["mon", "wed", "fri"] and sup.saved["planning"]["reminder_hours"] == 2
    assert sup.saved["planning"]["morning_time"] == "08:00"  # the rest stays
    assert hub.coaches["owner"].cfg.team == ["run", "mental"]
    assert meetings == [True]


def test_photo_or_video_is_reserved_for_the_form_analyst(tmp_path):
    from types import SimpleNamespace
    from coach import roles
    c = make_coach(tmp_path, intervals_key="iv")
    assert "form" not in roles.ROLES and "form" not in c.staff.on_call() and "form" not in config.ROLES
    update = SimpleNamespace(message=SimpleNamespace(caption="mijn squat"))
    run(c.on_media(update, SimpleNamespace(bot=c.bot)))
    assert texts(c)[-1].startswith("🎥 Dank je! Foto's en video's bekijken")
    assert c.store.messages_since(0)[0]["text"] == "📎 mijn squat"


def test_the_coach_knows_the_day_and_time(tmp_path):
    from datetime import datetime
    c = make_coach(tmp_path)
    c.staff.now = lambda: datetime(2026, 12, 2, 10, 5)
    c.staff.today = lambda: date(2026, 12, 2)
    system = c.staff.system()
    # the time comes after the cached staff context, so the cache doesn't expire every hour
    from coach.llm import CACHE_SPLIT
    assert system.split(CACHE_SPLIT)[1].startswith("Now: Wednesday 2 December 2026, around 10:00")
    assert "Now:" not in system.split(CACHE_SPLIT)[0]
    assert "This week runs from Monday 30 November to Sunday 6 December; next week starts Monday 7 December" in system


def test_messages_sent_while_the_coach_answers_are_answered_together(tmp_path):
    c = make_coach(tmp_path)
    seen = []

    async def handle_text(text, ctx):
        seen.append(text)
        await asyncio.sleep(0.01)
    c.handle_text = handle_text

    async def go():
        await asyncio.gather(c.panel_text("Bruggenloop 13 december"), c.panel_text("En 15 kilometer"),
                             c.panel_text("Doel 1:15"))
    run(go())
    assert seen == ["Bruggenloop 13 december", "En 15 kilometer\n\nDoel 1:15"]


def test_fixed_session_already_on_the_calendar_isnt_planned_again(tmp_path):
    c = make_coach(tmp_path)
    c.staff.store.set("fixed_sessions", [{"weekday": "fri", "sport": "Run", "name": "Lunchrun met werk",
                                          "duration_minutes": 35, "description": "- 35m Z2", "notes": ""}])
    coach_ws = [{"date": "2026-12-04", "sport": "Run", "name": "Lunchrun met werk", "duration_minutes": 35,
                 "purpose": "", "description": "- 35m Z2", "flexible_until": "", "optional": False,
                 "optional_condition": ""},
                {"date": "2026-12-03", "sport": "Ride", "name": "Zwift", "duration_minutes": 45, "purpose": "",
                 "description": "- 45m Z2", "flexible_until": "", "optional": False, "optional_condition": ""}]
    on_calendar = [{"id": 1, "date": "2026-12-04", "name": "Lunchrun met werk"}]
    out = c.staff._with_fixed(coach_ws, date(2026, 12, 3), date(2026, 12, 13), on_calendar)
    fridays = [(w["date"], w["event_id"], w["fixed"]) for w in out if w["sport"] == "Run"]
    # Both in the plan, once each; 4 Dec is linked to the event already in the calendar, 11 Dec is still to write.
    assert fridays == [("2026-12-04", "1", True), ("2026-12-11", None, True)]
    assert [w["name"] for w in out if w["sport"] == "Ride"] == ["Zwift"]


def test_first_meeting_comes_back_when_it_didnt_finish(tmp_path):
    """The app restarted halfway the first meeting (an update, saved settings): it starts again, it isn't lost."""
    c = make_coach(tmp_path, intervals_key="iv")
    c.store.set("first_meeting_pending", TODAY.isoformat())

    async def interrupted(bot, intro, initial=False):
        return False
    c.run_meeting = interrupted
    run(c.first_meeting())
    assert c.store.get("first_meeting_pending")

    c.run_meeting = lambda bot, intro, initial=False: asyncio.sleep(0, True)
    run(c.first_meeting())
    assert not c.store.get("first_meeting_pending")


def test_the_panel_shows_typing_during_a_meeting(tmp_path):
    c = make_coach(tmp_path)

    async def go():
        async with c.meeting_lock:
            return c.panel_state()["typing"]
    assert run(go()) and not c.panel_state()["typing"]
