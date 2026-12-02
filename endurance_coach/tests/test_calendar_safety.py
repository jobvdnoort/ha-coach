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
