"""A new plan never wipes the calendar: only the approved session's earlier version is replaced, and /restore
puts back what was replaced."""

import asyncio
import json
from datetime import date

from test_panel import coach  # noqa: F401  (fixture)

from coach.storage import Store

TODAY = date(2026, 12, 1)  # Tuesday


class FakeIntervals:
    def __init__(self):
        self.cal, self.next = {}, 1

    async def create_workout_event(self, day, sport, name, description, minutes):
        eid = str(self.next)
        self.next += 1
        self.cal[eid] = (day, sport, name)
        return {"id": eid}

    async def delete_event(self, eid):
        self.cal.pop(eid)

    async def activities(self, oldest, newest):
        return []

    async def events(self, oldest, newest):
        return [{"id": k} for k, (d, _, _) in self.cal.items() if oldest <= d <= newest]

    def names(self):
        return sorted(f"{d} {n}" for d, _, n in self.cal.values())


def wk(day, sport, name, **kw):
    return {"date": day, "sport": sport, "name": name, "duration_minutes": 50, "description": "- 50m Z2",
            "purpose": "", **kw}


def old_plan(c):
    """The current week, already in the calendar."""
    pid = c.store.create_plan("2026-11-30", "2026-12-06", "r", "f", "{}", {}, [
        wk("2026-12-02", "Run", "3x2 km"), wk("2026-12-04", "Run", "Colleague run"),
        wk("2026-12-05", "Run", "Long run 90 min")])
    for w in c.store.workouts(pid):
        asyncio.run(c.staff.write_workout(w))
    c.store.set_plan_status(pid, "written")
    return pid


def setup(c):
    c.iv = c.staff.iv = FakeIntervals()
    c.today = lambda: TODAY
    c.staff.today = lambda: TODAY
    old = old_plan(c)
    new = c.store.create_plan("2026-12-02", "2026-12-13", "Report", "focus", "{}", {}, [
        wk("2026-12-02", "Run", "Easy 50 min"), wk("2026-12-03", "Ride", "Bike 60"),
        wk("2026-12-04", "Run", "Colleague run", fixed=True), wk("2026-12-09", "Run", "Next week run")])
    return old, new


def test_meeting_keeps_old_sessions_until_approved(coach):  # noqa: F811
    _, new = setup(coach)
    before = coach.iv.names()
    asyncio.run(coach.deliver_plan(coach.bot, new))
    # The fixed session is written, but nothing of the old week is removed.
    assert set(before) <= set(coach.iv.names())

    asyncio.run(coach.approve_current(coach.bot))  # OK on "Easy 50 min" (Wednesday)
    names = coach.iv.names()
    assert "2026-12-02 Easy 50 min" in names and "2026-12-02 3x2 km" not in names  # same day+sport replaced
    assert "2026-12-05 Long run 90 min" in names  # untouched

    asyncio.run(coach.skip_current(coach.bot))  # skip the bike
    asyncio.run(coach.skip_current(coach.bot))  # skip next week
    assert "2026-12-05 Long run 90 min" in coach.iv.names()
    text, markup = coach.bot.sent[-1]
    assert "Long run 90 min" in text and markup  # asked whether to remove the leftovers


def test_restore_puts_back_what_was_replaced(coach):  # noqa: F811
    _, new = setup(coach)
    asyncio.run(coach.deliver_plan(coach.bot, new))
    asyncio.run(coach.approve_current(coach.bot))
    assert coach.store.get("review")

    asyncio.run(coach.restore_calendar(coach.bot))
    names = coach.iv.names()
    assert "2026-12-02 3x2 km" in names and "2026-12-02 Easy 50 min" not in names
    assert "2026-12-05 Long run 90 min" in names
    assert not coach.store.get("review")
    assert "1" in coach.bot.sent[-1][0]

    asyncio.run(coach.restore_calendar(coach.bot))  # nothing left to put back
    assert coach.iv.names() == names


def test_chat_can_restore(coach):  # noqa: F811
    _, new = setup(coach)
    asyncio.run(coach.staff.replace_same_slot(new, coach.store.workouts(new)[0], TODAY))

    async def chat(text, today):
        return {"reply": "Ik zet ze terug.", "change_request": "", "restore_calendar": True}
    coach.staff.chat = chat
    msg = type("M", (), {"text": "zet mijn trainingen terug"})()
    update = type("U", (), {"message": msg})()
    asyncio.run(coach.on_text(update, type("C", (), {"bot": coach.bot})()))
    assert "2026-12-02 3x2 km" in coach.iv.names()


def test_backfill_finds_sessions_removed_by_older_versions(tmp_path):
    s = Store(str(tmp_path))
    old = s.create_plan("2026-11-30", "2026-12-06", "r", "f", "{}", {}, [wk("2026-12-05", "Run", "Long run 90 min"),
                                                                       wk("2026-12-06", "Run", "Never written")])
    s.set_plan_status(old, "superseded")
    pack = {"already_on_calendar_in_plan_window": [{"date": "2026-12-05", "name": "Long run 90 min"}]}
    new = s.create_plan("2026-12-02", "2026-12-13", "r", "f", json.dumps(pack), {}, [])
    s.set(f"cleared:{new}", True)
    s.delete("migrated:removed_by")
    s.db.close()

    s = Store(str(tmp_path))
    removed = s.removed_workouts("2026-12-01")
    assert [w["name"] for w in removed] == ["Long run 90 min"] and removed[0]["removed_by"] == new


def meeting_update(text="/meeting"):
    return type("U", (), {"message": type("M", (), {"text": text})()})()


def test_midweek_meeting_is_a_check(coach):  # noqa: F811
    coach.iv = coach.staff.iv = FakeIntervals()
    coach.today = lambda: TODAY
    old_plan(coach)
    before = coach.iv.names()
    seen = {}

    async def hold_check(today, plan_id, progress=None):
        seen["plan"] = plan_id
        return {"report": "Week gaat goed.", "change_summary": "Zaterdag 80 min i.p.v. 90.",
                "change_request": "Make Saturday's long run 80 min.", "memory_notes": "", "minutes": {}}

    async def hold_meeting(*a, **kw):
        raise AssertionError("no new plan mid-week")

    async def revise_and_send(bot, plan_id, feedback):
        seen["revised"] = (plan_id, feedback)
    coach.staff.hold_check, coach.staff.hold_meeting, coach.revise_and_send = hold_check, hold_meeting, revise_and_send

    asyncio.run(coach.cmd_meeting(meeting_update(), type("C", (), {"bot": coach.bot})()))
    assert seen["plan"] and coach.iv.names() == before  # nothing changed in the calendar
    assert not coach.store.meeting_held("2026-W49")  # the weekend meeting still happens
    text, markup = coach.bot.sent[-1]
    assert "80 min" in text and markup

    q = type("Q", (), {"data": f"m:{seen['plan']}", "message": type("M", (), {"chat": type("C", (), {"id": 42})(),
                                                                              "message_id": 1})()})()

    async def answer(*a, **kw):
        pass
    q.answer = answer
    asyncio.run(coach.on_button(type("U", (), {"callback_query": q})(), type("C", (), {"bot": coach.bot})()))
    assert seen["revised"] == (seen["plan"], "Make Saturday's long run 80 min.")


def test_meeting_new_or_without_running_plan_makes_a_plan(coach):  # noqa: F811
    coach.iv = coach.staff.iv = FakeIntervals()
    coach.today = lambda: TODAY
    called = []

    async def run_meeting(bot, intro, initial=False):
        called.append("meeting")
    coach.run_meeting = run_meeting
    ctx = type("C", (), {"bot": coach.bot})()
    asyncio.run(coach.cmd_meeting(meeting_update(), ctx))  # no plan yet
    old_plan(coach)
    asyncio.run(coach.cmd_meeting(meeting_update("/meeting nieuw"), ctx))
    assert called == ["meeting", "meeting"]


def test_several_plan_rounds_come_back_once(tmp_path):
    """Planning the same week several times: only the newest version of each session is found back."""
    s = Store(str(tmp_path))
    for _ in range(3):  # three rounds with the same session names
        pid = s.create_plan("2026-11-30", "2026-12-06", "r", "f", "{}", {}, [
            wk("2026-12-02", "Run", "3x2 km op wedstrijdtempo"), wk("2026-12-05", "Run", "Duurloop 90 min")])
        s.set_plan_status(pid, "superseded")
    pack = {"already_on_calendar_in_plan_window": [{"date": "2026-12-02", "name": "3x2 km op wedstrijdtempo"},
                                                   {"date": "2026-12-05", "name": "Duurloop 90 min"}]}
    new = s.create_plan("2026-12-02", "2026-12-13", "r", "f", json.dumps(pack), {}, [])
    s.set(f"cleared:{new}", True)
    s.delete("migrated:removed_by")
    s.db.close()
    s = Store(str(tmp_path))
    removed = s.removed_workouts("2026-12-01")
    assert len(removed) == 2 and {w["plan_id"] for w in removed} == {pid}


def test_restore_puts_one_version_back_per_session(coach):  # noqa: F811
    coach.iv = coach.staff.iv = FakeIntervals()
    coach.today = lambda: TODAY
    ids = []
    for _ in range(3):
        pid = coach.store.create_plan("2026-11-30", "2026-12-06", "r", "f", "{}", {}, [wk("2026-12-02", "Run", "3x2 km")])
        ids.append(pid)
    new = coach.store.create_plan("2026-12-02", "2026-12-13", "r", "f", "{}", {}, [])
    for pid in ids:
        coach.store.mark_removed(coach.store.workouts(pid)[0]["id"], new)
    asyncio.run(coach.restore_calendar(coach.bot))
    assert coach.iv.names() == ["2026-12-02 3x2 km"]


def test_removed_by_hand_is_forgotten(coach):  # noqa: F811
    coach.iv = coach.staff.iv = FakeIntervals()
    coach.today = lambda: date(2026, 12, 2)
    pid = old_plan(coach)
    wed = [w for w in coach.store.workouts(pid) if w["date"] == "2026-12-02"][0]
    del coach.iv.cal[wed["event_id"]]  # the athlete deletes it in intervals.icu
    asyncio.run(coach.missed_job(type("C", (), {"bot": coach.bot})()))
    assert coach.store.workout(wed["id"])["event_id"] is None
    assert not coach.store.get("open_question")  # no "you didn't do 3x2 km" question


def test_revised_plan_never_doubles_or_drops_a_fixed_session(coach):  # noqa: F811
    """1.3.2: a changed plan added the fixed Friday run again next to the one already in the calendar."""
    coach.iv = coach.staff.iv = FakeIntervals()
    coach.today = coach.staff.today = lambda: TODAY
    coach.store.set("fixed_sessions", [{"weekday": "fri", "sport": "Run", "name": "Lunchrun", "duration_minutes": 35,
                                        "description": "- 35m Z2", "notes": ""}])
    old = coach.store.create_plan("2026-12-02", "2026-12-13", "r", "f", "{}", {}, [
        wk("2026-12-03", "Ride", "Zwift"), wk("2026-12-04", "Run", "Lunchrun", fixed=True),
        wk("2026-12-11", "Run", "Lunchrun", fixed=True)])
    for w in coach.store.workouts(old):
        asyncio.run(coach.staff.write_workout(w))
    coach.store.set_plan_status(old, "written")

    # The new version: the coach copied the lunch run and moved a session to Friday 11 Dec.
    on_calendar = [{"id": k, "date": d, "name": n} for k, (d, _, n) in coach.iv.cal.items()]
    ws = coach.staff._with_fixed([wk("2026-12-03", "Ride", "Zwift 30"), wk("2026-12-04", "Run", "Lunchrun"),
                                  wk("2026-12-06", "Run", "Easy 40")],
                                 date(2026, 12, 2), date(2026, 12, 13), on_calendar)
    new = coach.store.create_plan("2026-12-02", "2026-12-13", "r", "f", "{}", {}, ws)
    asyncio.run(coach.deliver_plan(coach.bot, new))
    asyncio.run(coach.approve_current(coach.bot, rest=True))
    # Even "remove the leftovers" keeps the fixed sessions.
    asyncio.run(coach.staff.remove_leftovers(new, TODAY))
    names = coach.iv.names()
    assert names.count("2026-12-04 Lunchrun") == 1 and names.count("2026-12-11 Lunchrun") == 1
    assert "2026-12-03 Zwift 30" in names and "2026-12-03 Zwift" not in names and "2026-12-06 Easy 40" in names


class EditableIntervals(FakeIntervals):
    async def update_workout_event(self, eid, sport, name, description, minutes):
        day = self.cal[eid][0]
        self.cal[eid] = (day, sport, name)
        self.desc = getattr(self, "desc", {})
        self.desc[eid] = description
        return {"id": eid}


def test_changing_a_fixed_session_updates_the_calendar_in_place(coach):  # noqa: F811
    coach.iv = coach.staff.iv = EditableIntervals()
    coach.today = coach.staff.today = lambda: TODAY
    coach.store.set("fixed_sessions", [{"weekday": "fri", "sport": "Run", "name": "Lunchrun", "duration_minutes": 35,
                                        "description": "- 35m Z2 HR", "notes": ""}])
    pid = coach.store.create_plan("2026-12-02", "2026-12-13", "r", "f", "{}", {}, [
        wk("2026-12-04", "Run", "Lunchrun", fixed=True), wk("2026-12-11", "Run", "Lunchrun", fixed=True)])
    for w in coach.store.workouts(pid):
        asyncio.run(coach.staff.write_workout(w))
    # A later version links the same events (two rows, one event each).
    coach.store.create_plan("2026-12-03", "2026-12-13", "r", "f", "{}", {}, [
        {**wk("2026-12-04", "Run", "Lunchrun"), "fixed": True, "event_id": "1"}])

    async def parse(system, messages, schema, **kw):
        return {"weekday": "fri", "sport": "Run", "name": "Lunchrun", "duration_minutes": 35,
                "description": "- 35m 6:00-6:30/km Pace", "notes": ""}
    coach.staff.llm.json = parse
    f, updated, errors = asyncio.run(coach.staff.change_fixed("lunchrun 6:00-6:30/km", TODAY))
    assert updated == 2 and not errors
    assert sorted(coach.iv.cal) == ["1", "2"]  # same events, nothing added or removed
    assert set(coach.iv.desc.values()) == {"- 35m 6:00-6:30/km Pace"}
    assert coach.store.get("fixed_sessions")[0]["description"] == "- 35m 6:00-6:30/km Pace"


def test_a_revision_without_sessions_keeps_the_plan(coach):  # noqa: F811
    """1.3.1: 'I miss the Friday runs' gave a new plan with 0 sessions and offered to remove the whole old plan."""
    _, new = setup(coach)
    asyncio.run(coach.deliver_plan(coach.bot, new))
    asyncio.run(coach.approve_current(coach.bot, rest=True))
    before = coach.iv.names()

    async def plan(system, messages, schema, **kw):
        return {"report": "De lunchruns staan er al.", "week_focus": "", "workouts": [], "memory_notes": []}
    coach.staff.llm.json = plan

    async def no_pack(*a, **kw):
        return {"already_on_calendar_in_plan_window": []}
    import coach.staff as staff_mod
    orig = staff_mod.build_pack
    staff_mod.build_pack = no_pack
    try:
        asyncio.run(coach.revise_and_send(coach.bot, new, "Ik mis de lunchloopjes op vrijdag"))
    finally:
        staff_mod.build_pack = orig
    assert coach.iv.names() == before
    assert coach.store.latest_plan()["id"] == new
    assert "blijft" in coach.bot.sent[-1][0] or "stays" in coach.bot.sent[-1][0]


def test_doubled_fixed_sessions_are_cleaned_up_once(coach):  # noqa: F811
    coach.iv = coach.staff.iv = FakeIntervals()
    coach.today = coach.staff.today = lambda: TODAY
    coach.iv.cal["99"] = ("2026-12-04", "Run", "Lunchrun")  # the athlete's own: never touched... unless the bot wrote it
    a = coach.store.create_plan("2026-12-02", "2026-12-13", "r", "f", "{}", {}, [wk("2026-12-04", "Run", "Lunchrun", fixed=True)])
    b = coach.store.create_plan("2026-12-03", "2026-12-13", "r", "f", "{}", {}, [wk("2026-12-04", "Run", "Lunchrun", fixed=True)])
    for pid in (a, b):
        for w in coach.store.workouts(pid):
            asyncio.run(coach.staff.write_workout(w))
    assert coach.iv.names().count("2026-12-04 Lunchrun") == 3
    assert asyncio.run(coach.staff.dedupe_fixed(TODAY)) == 1
    assert coach.iv.names().count("2026-12-04 Lunchrun") == 2  # one of the bot's, plus the athlete's own
    assert "99" in coach.iv.cal
    ids = {w["event_id"] for pid in (a, b) for w in coach.store.workouts(pid)}
    assert len(ids) == 1 and ids <= set(coach.iv.cal)  # both plans point at the one that stays
    assert asyncio.run(coach.staff.dedupe_fixed(TODAY)) == 0


def test_colleagues_calendar_after_the_update(coach):  # noqa: F811
    """The state 1.3.1 left behind: 'Lunchrun met werk' twice on both Fridays without a pace, while /fixed already
    stored it as 'Lunchrun met Job' at 6:00-6:30/km. After the update: once per Friday, with the pace, and a new plan
    version doesn't add it again."""
    coach.iv = coach.staff.iv = EditableIntervals()
    coach.today = coach.staff.today = lambda: TODAY
    old = {"weekday": "fri", "sport": "Run", "name": "Lunchrun met werk", "duration_minutes": 35,
           "description": "- 35m easy", "notes": ""}
    coach.store.set("fixed_sessions", [old])
    plans = []
    for start in ("2026-12-02", "2026-12-03"):
        pid = coach.store.create_plan(start, "2026-12-13", "r", "f", "{}", {}, [
            wk("2026-12-03", "Ride", "Zwift"), wk("2026-12-04", "Run", "Lunchrun met werk", fixed=True),
            wk("2026-12-11", "Run", "Lunchrun met werk", fixed=True)])
        for w in coach.store.workouts(pid):
            asyncio.run(coach.staff.write_workout(w))
        coach.store.set_plan_status(pid, "written")
        plans.append(pid)
    coach.store.set("fixed_sessions", [{**old, "name": "Lunchrun met Job", "description": "- 35m 6:00-6:30/km Pace"}])
    assert coach.iv.names().count("2026-12-04 Lunchrun met werk") == 2

    asyncio.run(coach.staff.tidy_fixed(TODAY))  # what the coach does when it starts
    names = coach.iv.names()
    assert names.count("2026-12-04 Lunchrun met Job") == 1 and names.count("2026-12-11 Lunchrun met Job") == 1
    assert not [n for n in names if "met werk" in n]
    assert {coach.iv.desc[e] for e, (_, _, n) in coach.iv.cal.items() if "Lunchrun" in n} == {"- 35m 6:00-6:30/km Pace"}

    # A new plan version: the Fridays are in it, linked, and nothing is written twice or left over.
    on_calendar = [{"id": k, "date": d, "name": n} for k, (d, _, n) in coach.iv.cal.items()]
    ws = coach.staff._with_fixed([wk("2026-12-06", "Run", "Easy 40")], date(2026, 12, 3), date(2026, 12, 13), on_calendar)
    new = coach.store.create_plan("2026-12-03", "2026-12-13", "r", "f", "{}", {}, ws)
    asyncio.run(coach.deliver_plan(coach.bot, new))
    asyncio.run(coach.approve_current(coach.bot, rest=True))
    assert not [w for w in coach.staff.leftovers(new, TODAY) if w["fixed"]]
    names = coach.iv.names()
    assert names.count("2026-12-04 Lunchrun met Job") == 1 and names.count("2026-12-11 Lunchrun met Job") == 1


def test_no_missed_question_when_the_athlete_already_said_so(coach):  # noqa: F811
    """The athlete said in the evening they had no time to ride; half an hour later the coach asked whether everything
    was OK because the ride wasn't done. Now the coach reads today's conversation first."""
    coach.iv = coach.staff.iv = FakeIntervals()
    coach.today = coach.staff.today = lambda: date(2026, 12, 2)
    pid = old_plan(coach)
    coach.store.add_chat("user", "Ik heb geen tijd om te trainen vandaag. Wel een actieve dag.")
    coach.store.add_chat("assistant", "Geen probleem, een actieve dag telt ook mee.")
    asked = []

    class LLM:
        async def json(self, system, messages, schema, **kw):
            asked.append(messages[-1]["content"])
            return {"question": ""}
    coach.staff.llm = LLM()
    sent = len(coach.bot.sent)
    asyncio.run(coach.missed_job(type("C", (), {"bot": coach.bot})()))
    assert asked and "geen tijd" in asked[0]
    assert len(coach.bot.sent) == sent and not coach.store.get("open_question")
    wed = [w for w in coach.store.workouts(pid) if w["date"] == "2026-12-02"][0]
    assert coach.store.workout(wed["id"])["missed_asked"]  # and it isn't asked later either


def test_a_change_on_a_plan_that_ends_today_plans_the_coming_week(coach):  # noqa: F811
    """1.4.6: on Sunday the plan ended that day, so 'put the race week in my calendar' only gave a new version
    of Sunday ("nothing new to approve"). Now the staff plans the coming week with the athlete's wishes."""
    sunday = date(2026, 12, 6)
    coach.iv = coach.staff.iv = FakeIntervals()
    coach.today = coach.staff.today = lambda: sunday
    pid = coach.store.create_plan("2026-11-30", "2026-12-06", "r", "f", "{}", {},
                                  [wk("2026-12-06", "Run", "Duurloop 90 min")])
    seen = {}

    async def hold_meeting(today, progress=None, initial=False, wishes="", period=None):
        seen["meeting"] = (today, wishes)
        return coach.store.create_plan("2026-12-07", "2026-12-13", "r", "f", "{}", {},
                                       [wk("2026-12-07", "Run", "30 min rustig")])

    async def revise_plan(*a, **kw):
        raise AssertionError("no new version of a plan that ends today")
    coach.staff.hold_meeting, coach.staff.revise_plan = hold_meeting, revise_plan
    asyncio.run(coach.revise_and_send(coach.bot, pid, "Race week: Mon 30 min easy, Tue 30 min, ..."))
    assert seen["meeting"] == (sunday, "Race week: Mon 30 min easy, Tue 30 min, ...")
    assert coach.store.latest_plan()["start_date"] == "2026-12-07"


def test_no_monday_fallback_meeting_after_a_weekend_plan(coach):  # noqa: F811
    monday = date(2026, 12, 7)
    coach.today = coach.staff.today = lambda: monday
    coach.store.create_plan("2026-12-07", "2026-12-13", "r", "f", "{}", {}, [])
    called = []

    async def run_meeting(*a, **kw):
        called.append(1)
    coach.run_meeting = run_meeting
    asyncio.run(coach.fallback_meeting_job(type("C", (), {"bot": coach.bot})()))
    assert not called


def fake_meetings(coach):
    seen = []

    async def hold_meeting(today, progress=None, initial=False, wishes="", period=None):
        seen.append((wishes, period))
        start, end = (d.isoformat() for d in period) if period else ("2026-12-07", "2026-12-13")
        return coach.store.create_plan(start, end, "r", "f", "{}", {}, [wk(start, "Run", "30 min rustig")])
    coach.staff.hold_meeting = hold_meeting
    return seen


def test_a_later_week_can_be_planned_from_the_chat(coach):  # noqa: F811
    """'Plan next week' or a date range while this week's plan still runs: a separate plan for those days."""
    coach.iv = coach.staff.iv = FakeIntervals()
    coach.today = coach.staff.today = lambda: TODAY  # Tuesday 1 December
    this_week = coach.store.create_plan("2026-11-30", "2026-12-06", "r", "f", "{}", {},
                                        [wk("2026-12-03", "Run", "3x1 km")])
    coach.store.set_plan_status(this_week, "written")
    seen = fake_meetings(coach)
    period = coach.asked_period("2026-12-14", "2026-12-20")
    asyncio.run(coach.change_plan(coach.bot, "Race week as agreed.", period))
    assert seen == [("Race week as agreed.", (date(2026, 12, 14), date(2026, 12, 20)))]
    assert coach.store.plan(this_week)["status"] == "written"  # this week stays as it is
    assert [p["start_date"] for p in coach.store.active_plans(TODAY.isoformat())] == ["2026-11-30", "2026-12-14"]
    assert coach.running_plan()["id"] == this_week
    assert not coach.store.meeting_held("2026-W49")  # the weekend meeting still comes


def test_asked_period_is_made_safe(coach):  # noqa: F811
    coach.today = lambda: TODAY
    assert coach.asked_period("", "") is None
    assert coach.asked_period("2026-11-20", "2026-11-22") == (TODAY, TODAY)  # never in the past
    assert coach.asked_period("2026-12-07", "") == (date(2026, 12, 7), date(2026, 12, 13))  # up to Sunday
    assert coach.asked_period("2026-12-07", "2027-01-31")[1] == date(2027, 1, 10)  # at most five weeks (35 days)
    assert coach.asked_period("2026-12-20", "2027-01-17") == (date(2026, 12, 20), date(2027, 1, 17))  # four weeks
    assert coach.asked_period("2027-06-01", "2027-06-07") is None


def test_sunday_fallback_meeting_and_morning_offer(coach):  # noqa: F811
    sunday = date(2026, 12, 6)
    coach.iv = coach.staff.iv = FakeIntervals()
    coach.today = coach.staff.today = lambda: sunday
    old = coach.store.create_plan("2026-11-30", "2026-12-06", "r", "f", "{}", {}, [])
    coach.store.set_plan_status(old, "written")
    coach.store.record_meeting("2026-W49", old)  # e.g. last Monday's meeting: not this weekend's
    asyncio.run(coach.offer_weekend_plan(coach.bot))
    text, markup = coach.bot.sent[-1]
    assert "19:00" in text and markup
    seen = fake_meetings(coach)
    asyncio.run(coach.fallback_meeting_job(type("C", (), {"bot": coach.bot})()))
    assert len(seen) == 1
    n = len(coach.bot.sent)
    asyncio.run(coach.offer_weekend_plan(coach.bot))  # planned now: no offer
    asyncio.run(coach.fallback_meeting_job(type("C", (), {"bot": coach.bot})()))
    assert len(seen) == 1 and len(coach.bot.sent) == n


def test_monday_contact_without_a_plan(coach):  # noqa: F811
    monday = date(2026, 12, 7)
    coach.today = coach.staff.today = lambda: monday
    old = coach.store.create_plan("2026-11-30", "2026-12-06", "r", "f", "{}", {}, [])
    coach.store.set_plan_status(old, "written")
    asyncio.run(coach.check_week_planned(coach.bot))
    text, markup = coach.bot.sent[-1]
    assert markup and ("plan" in text.lower())


def test_sloppy_plan_answers_are_repaired(coach):  # noqa: F811
    """Models without a strict schema: a date with a time, '30 min' as duration, 'Running' as sport."""
    dropped = []
    ws = coach.staff._clean_workouts([
        {"date": "2026-12-07T00:00:00", "sport": "Running", "name": "Rustig", "duration_minutes": "30 min"},
        {"date": "2026-12-10", "sport": "run", "name": "3x1 km", "duration_minutes": 45.0, "description": "- 10m Z2"},
        {"date": "2026-12-20", "sport": "Run", "name": "Te laat", "duration_minutes": 30},
        "rest"], date(2026, 12, 7), date(2026, 12, 13), dropped)
    assert [(w["date"], w["sport"], w["duration_minutes"]) for w in ws] == [("2026-12-07", "Run", 30),
                                                                            ("2026-12-10", "Run", 45)]
    assert len(dropped) == 2


def test_an_empty_plan_is_asked_again(coach):  # noqa: F811
    answers = [{"report": "Raceweek: ma 30 min...", "week_focus": "race", "workouts": [], "memory_notes": ""},
               {"report": "Raceweek", "week_focus": "race", "memory_notes": "",
                "workouts": [{"date": "2026-12-07", "sport": "Run", "name": "Rustig", "duration_minutes": 30,
                              "purpose": "", "description": "- 30m Z2", "flexible_until": "", "optional": False,
                              "optional_condition": ""}]}]
    asked = []

    async def plan(system, messages, schema, **kw):
        asked.append(messages)
        return answers[len(asked) - 1]
    coach.staff.llm.json = plan
    result, ws = asyncio.run(coach.staff._plan_answer([{"role": "user", "content": "plan"}],
                                                      date(2026, 12, 7), date(2026, 12, 13)))
    assert len(asked) == 2 and "workouts" in asked[1][-1]["content"]
    assert result["report"] == "Raceweek: ma 30 min..." and [w["name"] for w in ws] == ["Rustig"]


def test_a_plan_without_any_session_is_not_called_written(coach):  # noqa: F811
    coach.today = coach.staff.today = lambda: TODAY
    coach.iv = coach.staff.iv = FakeIntervals()
    pid = coach.store.create_plan("2026-12-07", "2026-12-13", "Raceweek", "f", "{}", {}, [])
    asyncio.run(coach.deliver_plan(coach.bot, pid))
    assert coach.store.plan(pid)["status"] == "discarded"
    assert "niets" in coach.bot.sent[-1][0] or "nothing" in coach.bot.sent[-1][0]


def test_the_end_of_the_review_names_what_is_in_the_calendar(coach):  # noqa: F811
    """'3 sessions in your calendar' after discussing 4 was confusing: the fixed one was counted, the skipped ones
    weren't named. Now the athlete sees what's in, with the fixed one marked, and what was left out."""
    coach.cfg.plan_review = "one_by_one"
    _, new = setup(coach)
    asyncio.run(coach.deliver_plan(coach.bot, new))
    assert any(m["content"] == "Report" for m in coach.store.recent_chat(10))  # the chat knows the meeting's review
    asyncio.run(coach.approve_current(coach.bot))  # Easy 50 min
    asyncio.run(coach.skip_current(coach.bot))  # Bike 60
    asyncio.run(coach.approve_current(coach.bot))  # Next week run
    done = next(m for m, _ in reversed(coach.bot.sent) if "Bike 60" in m).strip()
    head, _, rest = done.partition("\n\n")
    assert "Easy 50 min" in head and "Next week run" in head and "Colleague run" in head
    assert "Bike 60" in rest and "Bike 60" not in head
    assert done in [m["content"] for m in coach.store.recent_chat(5)]  # the coach knows what's in and what isn't


def test_todays_session_that_is_already_done_is_not_offered_for_removal(coach):  # noqa: F811
    """Planning in the evening after the race offered 'Bruggenloop (today) is still in your calendar, remove it?'."""
    coach.iv = coach.staff.iv = FakeIntervals()
    coach.today = coach.staff.today = lambda: TODAY
    old = coach.store.create_plan("2026-11-25", "2026-12-01", "r", "f", "{}", {}, [wk("2026-12-01", "Run", "Race")])
    asyncio.run(coach.staff.write_workout(coach.store.workouts(old)[0]))
    new = coach.store.create_plan("2026-12-01", "2026-12-07", "r", "f", "{}", {}, [wk("2026-12-03", "Run", "Easy")])
    assert [w["name"] for w in coach.staff.leftovers(new, TODAY)] == ["Race"]
    assert [w["name"] for w in asyncio.run(coach.staff.open_leftovers(new, TODAY))] == ["Race"]  # not run yet

    async def ran(oldest, newest):
        return [{"type": "Run", "start_date_local": "2026-12-01T15:00:00"}]
    coach.iv.activities = ran
    assert asyncio.run(coach.staff.open_leftovers(new, TODAY)) == []
