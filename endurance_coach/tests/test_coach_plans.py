"""1.6: the coach plans. The road to the goal is known, the sessions are in the calendar without approving each one, and
the coach adjusts them (ill, busy, ahead or behind). One message in the morning."""

import asyncio
import copy
import re
from datetime import date, timedelta
from types import SimpleNamespace

import httpx
import pytest

from coach import config, prompts
from coach.athletes import OWNER, Hub
from coach.bot import CoachBot
from coach.llm import LLMError
from coach.storage import Store
from test_athletes import FakeSupervisor, owner_options
from test_intake_team import texts

TODAY = date(2026, 12, 22)  # Tuesday


def run(coro):
    return asyncio.run(coro)


def day(n: int) -> str:
    return (TODAY + timedelta(days=n)).isoformat()


class Calendar:
    """intervals.icu with everything the coach uses of the calendar."""

    def __init__(self):
        self.cal, self.next, self.acts, self.fail = {}, 1, [], False
        self.no_sick = False

    def _add(self, payload):
        if self.fail:
            raise RuntimeError("intervals.icu is down")
        eid = str(self.next)
        self.next += 1
        self.cal[eid] = {"id": eid, **payload}
        return {"id": eid}

    async def create_workout_event(self, d, sport, name, description, minutes):
        return self._add({"category": "WORKOUT", "start_date_local": f"{d}T00:00:00", "type": sport, "name": name,
                          "description": description, "moving_time": minutes * 60})

    async def create_event(self, payload):
        if self.no_sick and payload["category"] == "SICK":
            request = httpx.Request("POST", "https://x")
            raise httpx.HTTPStatusError("no", request=request, response=httpx.Response(422, request=request))
        return self._add(payload)

    async def update_event(self, eid, fields):
        if eid not in self.cal:
            request = httpx.Request("PUT", "https://x")
            raise httpx.HTTPStatusError("gone", request=request, response=httpx.Response(404, request=request))
        self.cal[eid].update(fields)

    async def update_workout_event(self, eid, sport, name, description, minutes):
        self.cal[eid].update(type=sport, name=name, description=description, moving_time=minutes * 60)

    async def move_event(self, eid, d):
        self.cal[eid]["start_date_local"] = f"{d}T00:00:00"

    async def delete_event(self, eid):
        if eid not in self.cal:
            raise RuntimeError("404 not found")
        del self.cal[eid]

    async def events(self, oldest, newest):
        return [e for e in self.cal.values() if oldest <= e["start_date_local"][:10] <= newest]

    async def activities(self, oldest, newest):
        return [a for a in self.acts if oldest <= a["start_date_local"][:10] <= newest]

    async def wellness(self, oldest, newest):
        return []

    async def athlete_profile(self):
        return {}

    def names(self, category="WORKOUT"):
        return sorted(f"{e['start_date_local'][:10]} {e['name']}" for e in self.cal.values() if e["category"] == category)


class LLM:
    def __init__(self):
        self.asked, self.changes, self.message, self.fail = [], [], "Ik pas het aan.", False
        self.chat, self.check, self.season, self.judge = {}, {}, None, {}

    async def text(self, system, messages, **kw):
        return "Hoe voel je je vanochtend?"

    async def json(self, system, messages, schema, **kw):
        content = messages[-1]["content"]
        task = content if isinstance(content, str) else content[-1]["text"]
        if schema is prompts.GAPS_SCHEMA:
            return {"missing": []}
        name = next(k for k, v in vars(prompts).items() if v is schema)
        self.asked.append((name, task))
        if self.fail:
            raise LLMError("AI down")
        if schema is prompts.CHAT_SCHEMA:
            return {"reply": "Oké.", "change_request": "", "log": [], **self.chat}
        if schema is prompts.ADJUST_SCHEMA:
            return {"message": self.message, "changes": self.changes}
        if schema is prompts.SEASON_SCHEMA:
            return self.season or {"summary": "Rustig opbouwen.", "phases": []}
        if schema is prompts.CHECK_PLANS_SCHEMA:
            return {"report": "Goede week.", "change_summary": "", "change_request": "", "memory_notes": "",
                    "follow_up": {"question": "", "when": "none"}, **self.check}
        if schema is prompts.TEST_JUDGE_SCHEMA:
            return {"outcome": "unclear", "average": "", "analysis": "", "change_request": "", **self.judge}
        if schema is prompts.OUTLINE_SCHEMA:
            return {"report": "Blok.", "week_focus": "opbouw", "memory_notes": "", "weeks": []}
        if schema is prompts.PLAN_SCHEMA:
            a, b = (re.search(r"between (\d{4}-\d\d-\d\d) and\s+(\d{4}-\d\d-\d\d)", task)
                    or re.search(r": (\d{4}-\d\d-\d\d) \(\w+\) up to and including (\d{4}-\d\d-\d\d)", task)).groups()
            return {"report": "Week.", "week_focus": "f", "memory_notes": "", "workouts": [
                session(d, f"Run {d}") for d in (a, b)]}
        raise AssertionError(name)

    def tasks(self, name):
        return [t for n, t in self.asked if n == name]


def session(d, name, sport="Run", minutes=50, **kw):
    return {"date": d, "sport": sport, "name": name, "duration_minutes": minutes, "purpose": "p",
            "description": "- 50m Z2", "flexible_until": "", "optional": False, "optional_condition": "", **kw}


def change(id_, action, **kw):
    return {"id": id_, "action": action, "date": "", "sport": "", "name": "", "duration_minutes": 0, "purpose": "",
            "description": "", **kw}


def new_coach(tmp_path, review="the coach plans"):
    o = copy.deepcopy(config.DEFAULTS)
    o["ai"]["api_key"], o["intervals"]["api_key"], o["coach"]["language"] = "sk", "iv", "Nederlands"
    o["planning"]["plan_review"] = review
    c = CoachBot(config.from_options(o), Store(str(tmp_path)))
    c.today = c.staff.today = lambda: TODAY
    c.staff.llm = LLM()
    c.iv = c.staff.iv = Calendar()
    c.staff.team, c.staff.on_demand = ["analyst"], False
    c.quiet_now = lambda: False
    return c


@pytest.fixture
def c(tmp_path):
    return new_coach(tmp_path)


def with_plan(c, *sessions, end=26):
    """A plan of the coach in the calendar."""
    ws = list(sessions) or [session(day(0), "Rustig"), session(day(1), "Interval"), session(day(3), "Duurloop", minutes=90)]
    pid = c.store.create_plan(day(0), day(end), "Verslag", "f", "{}", {}, ws)
    run(c.put_in_calendar(c.bot, pid))
    return {w["name"]: w["id"] for w in c.store.workouts(pid)}


def ill(c, action="new", details="Koorts"):
    c.staff.llm.chat = {"log": [{"action": action, "entry": 1, "kind": "illness", "status": "active", "title": "Griep",
                                 "details": details, "until": "", "major": False}]}


def last_buttons(c):
    return [b["data"] for m in c.store.messages_since(0)[-1:] for row in m["buttons"] or [] for b in row]


def tap(c, data):
    async def go():
        done = []

        async def answer(*a, **k):
            done.append(a)
        q = SimpleNamespace(data=data, message=SimpleNamespace(chat=SimpleNamespace(id=c.chat_id), message_id=None),
                            answer=answer, edit_message_reply_markup=answer)
        await c.on_button(SimpleNamespace(callback_query=q), c.ctx())
    run(go())


# --- the plan goes into the calendar -----------------------------------------------------------
def test_a_new_plan_goes_straight_into_the_calendar(c):
    run(c.iv.create_event({"category": "NOTE", "start_date_local": f"{day(1)}T00:00:00", "name": "Eigen notitie"}))
    with_plan(c)
    assert c.iv.names() == [f"{day(0)} Rustig", f"{day(1)} Interval", f"{day(3)} Duurloop"]
    assert not c.store.get("review")
    assert "Zeg het gewoon" in texts(c)[-1] and "Akkoord" not in "\n".join(texts(c))

    new = c.store.create_plan(day(1), day(6), "Nieuw", "f", "{}", {}, [session(day(1), "Tempo"), session(day(2), "Fiets", "Ride")])
    run(c.deliver_plan(c.bot, new))
    assert c.iv.names() == [f"{day(0)} Rustig", f"{day(1)} Tempo", f"{day(2)} Fiets"]  # the old ones for those days went out
    assert c.iv.names("NOTE") == [f"{day(1)} Eigen notitie"]  # what the athlete made stays
    assert "/herstel" in texts(c)[-1]
    run(c.restore_calendar(c.bot))
    assert f"{day(3)} Duurloop" in c.iv.names() and f"{day(1)} Interval" in c.iv.names()


def test_when_writing_fails_the_old_sessions_stay(c):
    with_plan(c)
    new = c.store.create_plan(day(2), day(6), "Nieuw", "f", "{}", {}, [session(day(2), "Fiets", "Ride")])
    c.iv.fail = True
    run(c.deliver_plan(c.bot, new))
    assert f"{day(3)} Duurloop" in c.iv.names() and last_buttons(c) == [f"a:{new}"]
    c.iv.fail = False
    tap(c, f"a:{new}")
    assert c.iv.names() == [f"{day(0)} Rustig", f"{day(1)} Interval", f"{day(2)} Fiets"]


def test_own_sessions_are_nothing_to_plan_around(c):
    with_plan(c)
    run(c.iv.create_workout_event(day(2), "Ride", "Zelf ingepland", "", 60))
    run(c.staff.hold_meeting(TODAY, period=(date.fromisoformat(day(1)), date.fromisoformat(day(20)))))
    pack = c.store.latest_plan()["pack_json"]
    assert "Zelf ingepland" in pack.split("already_on_calendar_in_plan_window")[1]
    assert "Interval" not in pack.split("already_on_calendar_in_plan_window")[1]


# --- ill -------------------------------------------------------------------------------------------
def test_ill_goes_into_the_calendar_and_sessions_come_out(c):
    ids = with_plan(c)
    ill(c)
    c.staff.llm.changes = [change(ids["Rustig"], "remove"), change(ids["Interval"], "remove"),
                           change(ids["Duurloop"], "change", name="Kort proberen", duration_minutes=25, description="- 25m Z1")]
    run(c.panel_text("Ik heb griep"))
    assert c.iv.names() == [f"{day(3)} Kort proberen"]
    assert c.iv.names("SICK") == [f"{day(0)} 🤒 Griep"]
    assert "Aangepast in je kalender" in texts(c)[-1] and "❌" in texts(c)[-1] and "Duurloop · 90 min → Kort proberen" in texts(c)[-1]
    assert last_buttons(c) == ["u:1"]
    assert len(c.staff.llm.tasks("ADJUST_SCHEMA")) == 1 and "Griep" in c.staff.llm.tasks("ADJUST_SCHEMA")[0]

    plan = c.store.latest_plan()
    assert "Interval" not in c.staff.plan_text(plan) and "Kort proberen" in c.staff.plan_text(plan)
    run(c.send_plan(c.bot, plan["id"], with_report=False))
    assert "Interval" not in texts(c)[-1]

    tap(c, "u:1")  # undo: all three as they were
    assert c.iv.names() == [f"{day(0)} Rustig", f"{day(1)} Interval", f"{day(3)} Duurloop"]
    w = c.store.workout(ids["Duurloop"])
    assert (w["duration_min"], w["description"]) == (90, "- 50m Z2")
    tap(c, "u:1")
    assert "niets meer terug" in texts(c)[-1]


def test_the_sick_period_grows_and_closes(c):
    with_plan(c)
    ill(c)
    run(c.panel_text("Ik heb griep"))
    sick = next(e for e in c.iv.cal.values() if e["category"] == "SICK")
    assert sick["end_date_local"] == f"{day(1)}T00:00:00"
    run(c.staff.sync_sick(TODAY + timedelta(days=2)))
    assert sick["end_date_local"] == f"{day(3)}T00:00:00"
    c.today = c.staff.today = lambda: TODAY + timedelta(days=3)
    ill(c, "resolve", "Weer beter")
    run(c.panel_text("Ik ben beter"))
    assert "over now" in c.staff.llm.tasks("ADJUST_SCHEMA")[-1]
    assert sick["end_date_local"] == f"{day(4)}T00:00:00" and len(c.iv.names("SICK")) == 1
    run(c.staff.sync_sick(TODAY + timedelta(days=6)))
    assert sick["end_date_local"] == f"{day(4)}T00:00:00"


def test_an_illness_nobody_mentions_any_more_stops_growing(c):
    c.store.add_log(day(0), "illness", "active", "Griep", "", "", "chat")
    run(c.staff.sync_sick(TODAY))
    run(c.staff.sync_sick(TODAY + timedelta(days=20)))
    assert next(iter(c.iv.cal.values()))["end_date_local"] == f"{day(1)}T00:00:00"
    c.today = c.staff.today = lambda: TODAY + timedelta(days=20)
    assert c.staff.active_illness() is None


def test_sick_as_a_note_when_intervals_refuses_and_not_again_when_removed_by_hand(c):
    c.iv.no_sick = True
    c.store.add_log(day(0), "illness", "active", "Griep", "", "", "chat")
    run(c.staff.sync_sick(TODAY))
    assert c.iv.names("NOTE") == [f"{day(0)} 🤒 Griep"]
    c.iv.cal.clear()
    for n in (1, 2):
        run(c.staff.sync_sick(TODAY + timedelta(days=n)))
    assert not c.iv.cal


def test_ill_while_the_ai_is_down_still_means_rest(c):
    with_plan(c)
    c.store.add_log(day(0), "illness", "active", "Griep", "Koorts", "", "chat")
    c.staff.queue_adapt("New in the logbook (illness): Griep")
    c.staff.llm.fail = True
    run(c.run_adapt(c.bot))
    assert c.iv.names() == [f"{day(3)} Duurloop"] and "eerst rust" in texts(c)[-1]


# --- changes ------------------------------------------------------------------------------------------
def test_a_change_from_the_chat_is_carried_out(c):
    ids = with_plan(c)
    before = len(texts(c))
    c.staff.llm.chat = {"change_request": "Duurloop op vrijdag kan niet, verplaats"}
    c.staff.llm.changes = [change(ids["Duurloop"], "move", date=day(4)), change(0, "add", date=day(5), sport="Ride",
                           name="Los fietsen", duration_minutes=40, purpose="herstel", description="- 40m Z1")]
    run(c.panel_text("Vrijdag kan ik niet"))
    assert c.iv.names() == [f"{day(0)} Rustig", f"{day(1)} Interval", f"{day(4)} Duurloop", f"{day(5)} Los fietsen"]
    assert len(texts(c)) == before + 2  # the reply and what changed; no new plan to go through
    assert not c.staff.llm.tasks("PLAN_SCHEMA")
    run(c.restore_calendar(c.bot))  # "put it back" undoes the last thing the coach did
    assert c.iv.names() == [f"{day(0)} Rustig", f"{day(1)} Interval", f"{day(3)} Duurloop"]


def test_nonsense_from_the_model_changes_nothing(c):
    with_plan(c)
    before = copy.deepcopy(c.iv.cal)
    c.staff.llm.changes = ["weg", change(999, "remove"), change("x", "move", date="vrijdag"), {"id": 1},
                           change(1, "dance"), change(1, "move", date=day(-3)), change(1, "move", date=day(200)),
                           change(0, "add", name="", date=day(2))]
    run(c.change_sessions(c.bot, "iets"))
    assert c.iv.cal == before and "er verandert niets in je kalender" in texts(c)[-1] and not last_buttons(c)
    c.staff.llm.changes = None
    run(c.change_sessions(c.bot, "iets"))
    assert c.iv.cal == before


def test_what_is_done_today_is_left_alone(c):
    ids = with_plan(c)
    c.iv.acts = [{"id": "a", "type": "Run", "start_date_local": f"{day(0)}T07:00:00"}]
    c.staff.llm.changes = [change(ids["Rustig"], "remove")]
    run(c.change_sessions(c.bot, "alles eruit"))
    assert f"{day(0)} Rustig" in c.iv.names()


def test_a_signal_is_tried_again_when_the_ai_was_down(c):
    ids = with_plan(c)
    before = len(texts(c))
    c.staff.queue_adapt("New in the logbook (injury): Kuit")
    c.staff.llm.fail = True
    run(c.run_adapt(c.bot))
    assert len(texts(c)) == before and c.store.get("adapt_queue")[0]["tries"] == 1
    c.staff.llm.fail, c.staff.llm.changes = False, [change(ids["Interval"], "remove")]
    run(c.run_adapt(c.bot))
    assert f"{day(1)} Interval" not in c.iv.names() and not c.store.get("adapt_queue")


def test_nothing_is_changed_by_itself_when_the_athlete_approves(tmp_path):
    c = new_coach(tmp_path, "session by session")
    c.store.add_log(day(0), "illness", "active", "Griep", "", "", "chat")
    c.staff.queue_adapt("x")
    run(c.staff.sync_sick(TODAY))
    assert not c.store.get("adapt_queue") and not c.iv.cal


# --- the road to the goal ---------------------------------------------------------------------------------
def race(c, days, name="Marathon", priority="A"):
    c.store.set("races", [{"name": name, "date": day(days), "sport": "Run", "priority": priority, "distance_km": 42.2,
                           "goal": "3:30", "notes": ""}])


def test_the_season_runs_without_gaps_up_to_the_race(c):
    race(c, 120)
    c.staff.llm.season = {"summary": "Marathon!", "phases": [
        {"name": "Opbouw", "start": "?", "end": day(80), "focus": "f", "load": "", "key_sessions": "", "milestone": "10 km"},
        {"name": "Basis", "start": "", "end": day(40), "focus": "f", "load": "5 u", "key_sessions": "", "milestone": ""},
        "rommel", {"name": "Taper", "end": day(300)}, {"name": "x", "end": "ooit"}]}
    assert run(c.refresh_season(c.bot))
    phases = c.staff.season()["phases"]
    assert [(p["name"], p["start"], p["end"]) for p in phases] == [
        ("Basis", day(0), day(40)), ("Opbouw", day(41), day(80)), ("Taper", day(81), day(120))]
    assert "Jouw weg naar Marathon" in texts(c)[-1] and "👉 Basis" in texts(c)[-1]
    assert c.iv.names("NOTE") == [f"{day(0)} 🧭 Basis", f"{day(41)} 🧭 Opbouw", f"{day(81)} 🧭 Taper"]
    assert "Basis <- NOW" in c.staff.staff_context()  # every coach works from it
    assert not run(c.refresh_season(c.bot))  # known, so not made again

    race(c, 90, "Halve")  # another race: worked out again, without double notes
    assert "goal changed" in c.staff.season_due(TODAY)
    c.staff.llm.season = None
    assert run(c.refresh_season(c.bot))
    assert [p["name"] for p in c.staff.season()["phases"]] == ["Basis", "Opbouw", "Piek", "Taper"]  # the standard build-up
    assert c.staff.season()["phases"][-1]["end"] == day(90) and len(c.iv.names("NOTE")) == 4


def test_a_goal_without_a_date_gets_twelve_weeks(c):
    run(c.refresh_season(c.bot))
    s = c.staff.season()
    assert s["goal"]["kind"] == "open" and s["end"] == day(84) and s["phases"][-1]["end"] == day(84)
    assert not c.staff.season_due(TODAY + timedelta(days=60)) and c.staff.season_due(TODAY + timedelta(days=75))


def test_the_next_weeks_are_written_out_in_time_but_not_past_the_race(c):
    assert c.next_block(TODAY) == (date.fromisoformat(day(1)), date(2027, 1, 17))
    with_plan(c, end=10)
    start, end = c.next_block(TODAY)
    assert start.isoformat() == day(11) and end.weekday() == 6 and (end - start).days <= 34
    with_plan(c, end=26)
    assert c.next_block(TODAY) is None  # enough ahead
    race(c, 12)
    run(c.staff.make_season(TODAY))
    c.store.db.execute("DELETE FROM plans")
    assert c.next_block(TODAY)[1].isoformat() == day(12)
    with_plan(c, end=12)
    assert c.next_block(TODAY) is None  # after the race the coach looks again


def test_the_weekly_round_plans_to_the_goal_once(c):
    c.cfg.meeting_days = ["tue"]
    race(c, 60)
    run(c.weekly_round(c.bot))
    assert c.staff.season() and c.staff.planned_until(TODAY) > TODAY + timedelta(days=14)
    assert len(c.iv.names()) > 4 and not last_buttons(c) == []
    n = len(texts(c))
    run(c.weekly_round(c.bot))
    assert len(texts(c)) == n
    # A week later: enough ahead, so only a look back; what he wants different he does right away.
    first = c.store.scheduled_on(day(1))[0]
    c.store.delete("coach_week")
    c.staff.llm.check = {"change_request": "Behind: ease off", "season_change": None}
    c.staff.llm.changes = [change(first["id"], "remove")]
    weeks = len(c.staff.llm.tasks("PLAN_SCHEMA"))
    run(c.weekly_round(c.bot))
    assert len(c.staff.llm.tasks("PLAN_SCHEMA")) == weeks and not c.store.scheduled_on(day(1))
    assert "Aangepast in je kalender" in texts(c)[-1] and last_buttons(c)[0].startswith("u:")


# --- one message in the morning -----------------------------------------------------------------------------
def quiet_morning(c):
    async def nothing(*a, **k):
        return []
    c.staff.review_profile = c.staff.write_week_diary = nothing
    c.store.set("coach_plans_offered", True)


def test_one_morning_message_with_everything_in_it(c):
    ids = with_plan(c)
    quiet_morning(c)
    c.store.add_log(day(0), "illness", "active", "Griep", "Koorts", "", "chat")
    c.staff.llm.changes = [change(ids["Rustig"], "remove"), change(ids["Interval"], "remove")]
    c.cfg.wellbeing_days = ["tue"]
    before = len(texts(c))
    run(c.morning_job(c.ctx()))
    assert len(texts(c)) == before + 1
    message = texts(c)[-1]
    assert message.startswith("☀️") and "❌" in message and message.endswith("Hoe voel je je vanochtend?")
    assert last_buttons(c) == ["u:1"] and c.iv.names() == [f"{day(3)} Duurloop"]
    assert c.iv.names("SICK")


def test_a_quiet_morning_costs_nothing(c):
    with_plan(c)
    quiet_morning(c)
    c.cfg.wellbeing_days = []
    n, asked = len(texts(c)), len(c.staff.llm.asked)
    run(c.morning_job(c.ctx()))
    assert len(texts(c)) == n and len(c.staff.llm.asked) == asked


def test_missed_sessions_are_looked_at_once(c):
    ids = with_plan(c, session(day(-3), "A"), session(day(-2), "B"), session(day(1), "C"))
    for name in "AB":
        c.store.update_workout(ids[name], missed_asked=1)
    assert "A" in run(c.staff.adapt_signal(TODAY))
    run(c.morning_adapt())
    assert run(c.staff.adapt_signal(TODAY + timedelta(days=1))) == ""
    due = c.staff.due_reflection(TODAY)
    assert not due or due["kind"] != "missed"


def test_poor_recovery_is_a_signal(c):
    async def wellness(oldest, newest):
        rows = [{"id": day(-n), "restingHR": 50, "hrv": 60} for n in range(20, 1, -1)]
        return rows + [{"id": day(-1), "restingHR": 57, "hrv": 45}, {"id": day(0), "restingHR": 58, "hrv": 44}]
    c.iv.wellness = wellness
    assert "Recovery looks poor" in run(c.staff.adapt_signal(TODAY))


# --- who gets it ------------------------------------------------------------------------------------------------
def test_an_existing_athlete_is_asked_once_and_yes_starts_it(tmp_path):
    first = new_coach(tmp_path)
    first.store.create_plan(day(0), day(5), "r", "f", "{}", {}, [session(day(2), "Wacht op akkoord")])
    first.store.delete("coach_plans_chosen")
    c = new_coach(tmp_path)  # the setting is only the new default
    assert c.cfg.plan_review == "one_by_one"
    text, rows = c.coach_plans_offer()
    assert "plannen" in text and rows[0][0].callback_data == "pv:yes"
    assert c.coach_plans_offer() == ("", [])
    tap(c, "pv:yes")
    assert c.staff.coach_plans and c.store.get("coach_plans_adopted")
    assert f"{day(2)} Wacht op akkoord" in c.iv.names()  # what was still waiting goes in
    assert c.staff.season() and c.staff.planned_until(TODAY) > TODAY + timedelta(days=14)


def test_choosing_it_in_the_settings_counts(tmp_path):
    hub = Hub(owner_options(), str(tmp_path))
    hub.supervisor = FakeSupervisor()  # checks against the add-on's own schema

    async def go():
        async def nothing(key):
            return None
        hub.restart = nothing
        return await hub.save_settings(OWNER, {"planning": {"plan_review": "the coach plans"}})
    assert run(go()) == [] and hub.store(OWNER).get("coach_plans_chosen")
    assert hub.supervisor.saved["planning"]["plan_review"] == "the coach plans"
    assert hub.supervisor.saved["planning"]["morning_time"] == config.DEFAULTS["planning"]["morning_time"]
