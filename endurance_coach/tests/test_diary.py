"""1.4: the training diary, comparisons with earlier sessions, reflection moments, a profile that stays current
without losing anything, and races and goals in the intervals.icu calendar by themselves."""

import asyncio
import json
import sqlite3
from datetime import date, timedelta

import pytest

from coach import prompts, staff as staff_module
from coach.storage import Store
from test_panel import coach  # noqa: F401  (fixture)

TODAY = date(2026, 12, 2)


def run(coro):
    return asyncio.run(coro)


class Cal:
    """intervals.icu with a calendar and a training history."""

    def __init__(self, acts=None):
        self.events_, self.next, self.acts = {}, 1, acts or []
        self.created = []

    async def events(self, oldest, newest):
        return [e for e in self.events_.values() if oldest <= e["start_date_local"][:10] <= newest]

    async def create_event(self, payload):
        eid = str(self.next)
        self.next += 1
        self.events_[eid] = {**payload, "id": eid}
        self.created.append(payload)
        return {"id": eid}

    async def delete_event(self, eid):
        self.events_.pop(eid)

    async def activities(self, oldest, newest):
        return [a for a in self.acts if oldest <= a["start_date_local"][:10] <= newest]

    async def activity(self, act_id, intervals=False):
        a = next(a for a in self.acts if str(a["id"]) == str(act_id))
        if intervals:
            return {**a, "icu_intervals": [{"type": "WORK", "distance": 2000, "moving_time": 590,
                                            "average_speed": 2000 / 590}]}
        return a


class Answers:
    """Answers per schema (schemas are dicts, so they can't be keys)."""

    def __init__(self):
        self.items = []

    def __setitem__(self, schema, answer):
        self.items = [(s, a) for s, a in self.items if s is not schema] + [(schema, answer)]


class LLM:
    def __init__(self):
        self.calls = []
        self.answers = Answers()

    async def json(self, system, messages, schema, **kw):
        self.calls.append((system, messages[-1]["content"], schema))
        for s, answer in self.answers.items:
            if schema is s:
                return answer(messages[-1]["content"]) if callable(answer) else answer
        raise AssertionError(schema)

    async def text(self, system, messages, **kw):
        self.calls.append((system, messages[-1]["content"], None))
        return "Hoe gaat het?"


@pytest.fixture
def c(coach):  # noqa: F811
    coach.iv = coach.staff.iv = Cal()
    coach.today = coach.staff.today = lambda: TODAY
    coach.staff.llm = LLM()
    return coach


def act(i, day, name, minutes, km, intensity=None, type_="Run", **kw):
    return {"id": i, "start_date_local": f"{day}T08:00:00", "type": type_, "name": name, "moving_time": minutes * 60,
            "distance": km * 1000, "icu_intensity": intensity, **kw}


# --- nothing is lost on an update ----------------------------------------------------------------------------------
def test_update_keeps_every_byte_of_an_old_database(tmp_path):
    db = sqlite3.connect(tmp_path / "coach.db")
    db.executescript("""
        CREATE TABLE kv (key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE athlete_log (id INTEGER PRIMARY KEY AUTOINCREMENT, start_date TEXT, kind TEXT, status TEXT,
            title TEXT, details TEXT, until TEXT, resolved_date TEXT, updates TEXT, source TEXT, last_news TEXT);
        INSERT INTO kv VALUES ('profile', '"Goals: Bruggenloop"'), ('races', '[{"date": "2026-12-13", "name": "B"}]');
        INSERT INTO athlete_log(start_date, kind, status, title, details, updates) VALUES
            ('2026-11-26', 'illness', 'resolved', 'Griep', '3 dagen', '[]');
    """)
    db.commit()
    db.close()
    store = Store(str(tmp_path))
    assert store.get("profile") == "Goals: Bruggenloop" and store.get("races")[0]["name"] == "B"
    assert store.log_entries()[0]["title"] == "Griep"
    assert store.diary_entries() == []
    store.add_diary("2026-12-01", "week", "Week 49", "✅ alles gedaan", "week:2026-W49")
    assert Store(str(tmp_path)).diary_has("week:2026-W49")  # and it survives a restart


# --- races and goals in the calendar --------------------------------------------------------------------------------
def test_races_and_goals_go_into_the_calendar_by_themselves(c):
    s = c.staff
    s.store_races([
        {"date": "2026-12-13", "name": "Bruggenloop", "sport": "Run", "distance_km": 15, "priority": "A", "goal": "1:15",
         "notes": ""},
        {"date": "2027-03-13", "name": "Halve Zolen trail", "sport": "Run", "distance_km": 20, "priority": "C",
         "goal": "", "notes": ""},
        {"date": "2027-09-05", "name": "Ironman 70.3 Maastricht", "sport": "Triathlon", "distance_km": None,
         "priority": "A", "goal": "", "notes": ""}])
    c.store.set("goals", [
        {"id": "g1", "title": "Onder 90 kg", "target": "van 93 naar 89 kg", "target_date": "2027-06-01",
         "status": "active"},
        {"id": "g2", "title": "Bruggenloop in 1:15", "target_date": "2026-12-13", "status": "active"},  # = race day
        {"id": "g3", "title": "Fitter worden", "target_date": "", "status": "active"}])
    written, errors = run(s.sync_goal_calendar(TODAY))
    assert errors == [] and written == 4
    cal = sorted((e["start_date_local"][:10], e["category"], e["name"]) for e in c.iv.events_.values())
    assert cal == [("2026-12-13", "RACE_A", "🏁 Bruggenloop"), ("2027-03-13", "RACE_C", "🏁 Halve Zolen trail"),
                   ("2027-06-01", "NOTE", "🎯 Onder 90 kg"), ("2027-09-05", "RACE_A", "🏁 Ironman 70.3 Maastricht")]
    # a second sync writes nothing twice
    assert run(s.sync_goal_calendar(TODAY)) == (0, [])
    # a removed goal's note comes off the calendar; the goal itself is kept in the history
    s.set_goal_status(1, "removed")
    run(s.sync_goal_calendar(TODAY))
    assert "🎯 Onder 90 kg" not in [e["name"] for e in c.iv.events_.values()]
    assert [g["title"] for g in c.store.get("removed_goals")] == ["Onder 90 kg"]


def test_a_race_the_athlete_added_by_hand_is_linked_not_doubled(c):
    run(c.iv.create_event({"category": "RACE_A", "start_date_local": "2026-12-13T00:00:00", "name": "Bruggenloop"}))
    c.staff.store_races([{"date": "2026-12-13", "name": "Bruggenloop", "sport": "Run", "distance_km": 15,
                          "priority": "A", "goal": "", "notes": ""}])
    run(c.staff.sync_goal_calendar(TODAY))
    assert len(c.iv.events_) == 1 and c.staff.races()[0]["event_id"] == "1"


def test_races_from_the_command_are_written_right_away(c):
    async def parse(text, today):
        return [{"date": "2027-04-04", "name": "40 van Breda", "sport": "Run", "distance_km": 40, "priority": "C",
                 "goal": "", "notes": ""}]
    c.staff.parse_races = parse
    run(c.panel_text("/races 40 van Breda op 4 april, C"))
    assert [e["name"] for e in c.iv.events_.values()] == ["🏁 40 van Breda"]


def test_the_coach_knows_it_puts_races_in_the_calendar():
    assert "never ask the athlete to add them by hand" in prompts.CHAT_TASK
    assert "only say you saved, changed or removed something when you fill the matching field" in prompts.CHAT_TASK


# --- the training diary --------------------------------------------------------------------------------------------
def test_week_diary_holds_what_went_well_and_less_well(c):
    c.iv.acts = [act(1, "2026-11-28", "Lange duurloop", 100, 18), act(2, "2026-11-30", "Tempo 3x2 km", 50, 10, 88)]
    run(c.iv.create_event({"category": "WORKOUT", "start_date_local": "2026-11-28T00:00:00", "name": "Lange duurloop",
                           "type": "Run", "moving_time": 6000}))
    run(c.iv.create_event({"category": "WORKOUT", "start_date_local": "2026-12-01T00:00:00", "name": "Rustig 40 min",
                           "type": "Run"}))
    c.store.set("team_notes", [{"date": "2026-11-29", "note": "Slept 5 h, baby awake"}])
    c.staff.llm.answers[prompts.WEEK_DIARY_SCHEMA] = {
        "went_well": ["Lange duurloop 18 km op 5:33/km, voelde makkelijk"],
        "less_well": ["Rustige run van di gemist (korte nacht)"], "notes": "Griep is over.", "lessons": []}
    entry_id = run(c.staff.write_week_diary(TODAY))
    entry = c.store.diary_entries()[-1]
    assert entry["id"] == entry_id and entry["kind"] == "week"
    assert entry["text"].splitlines() == ["Planned 2 · done 2 (2.5 h, 28 km)",
                                          "✅ Lange duurloop 18 km op 5:33/km, voelde makkelijk",
                                          "⚠️ Rustige run van di gemist (korte nacht)", "📝 Griep is over."]
    task = c.staff.llm.calls[-1][1]
    assert "Rustig 40 min" in task and "Slept 5 h" in task and "Tempo 3x2 km" in task
    assert run(c.staff.write_week_diary(TODAY)) is None  # once per week
    # every coach reads the diary from now on
    assert "Lange duurloop 18 km op 5:33/km" in c.staff.system()


# --- comparing with an earlier session of the same kind ----------------------------------------------------------
def test_a_key_session_is_compared_with_one_of_the_same_kind_weeks_ago(c):
    now = act(10, "2026-12-01", "Tempo 3x2 km", 52, 10.5, 87)
    c.iv.acts = [
        act(1, "2026-11-03", "Tempo 3x2 km", 50, 10, 86, average_speed=3.3),  # same kind, four weeks ago
        act(2, "2026-11-10", "Rustige duurloop", 50, 8.5, 68),  # same length, but easy
        act(3, "2026-11-12", "Tempo fiets", 50, 25, 86, type_="Ride"),  # other sport
        act(4, "2026-11-25", "Tempo 3x2 km", 50, 10, 86),  # too recent to learn from
        now]
    c.store.add_activity({"id": 1, "start_date_local": "2026-11-03T08:00:00", "type": "Run", "name": "Tempo 3x2 km",
                          "moving_time": 3000}, "done")
    c.store.set_activity_state("1", "done", checkin_json=json.dumps({"how_it_went": "zwaar, wind"}))
    similar = run(c.staff.similar_sessions(now))
    assert [s["id"] for s in similar] == ["1"]
    assert similar[0]["athlete_checkin"] == {"how_it_went": "zwaar, wind"} and similar[0]["intervals"]
    # an easy half hour isn't worth comparing
    assert run(c.staff.similar_sessions(act(11, "2026-12-01", "Rustig", 30, 5, 65))) == []


def test_the_comparison_goes_into_the_diary(c):
    now = act(10, "2026-12-01", "Tempo 3x2 km", 52, 10.5, 87)
    c.iv.acts = [act(1, "2026-11-03", "Tempo 3x2 km", 50, 10, 86), now]
    c.store.add_activity(now, "asked")
    c.staff.llm.answers[prompts.CHECKIN_SCHEMA] = {
        "how_it_went": "goed", "pre_session_food": "", "fuel_during": "", "carbs_g": None, "fluid_ml": None,
        "body_issues": "", "context": "", "follow_up_question": "", "reply": "Sterk! 10 s/km sneller dan 4 weken terug.",
        "comparison": "Blokken 4:52 tegen 5:02/km vier weken eerder, bij gelijke RPE 7.", "log": []}
    reply, done = run(c.staff.handle_checkin("10", "ging lekker", False))
    assert done and "sneller" in reply
    session = json.loads(c.staff.llm.calls[-1][1].split("Session (with", 1)[1].split(":\n", 1)[1].split("\n\nEarlier", 1)[0])
    assert session["earlier_similar"][0]["date"].startswith("2026-11-03")
    entry = c.store.diary_entries(("comparison",))[0]
    assert entry["title"] == "Tempo 3x2 km" and "4:52" in entry["text"] and entry["day"] == "2026-12-01"
    assert "comparison" not in json.loads(c.store.activity("10")["checkin_json"])


# --- reflection moments ----------------------------------------------------------------------------------------------
def race(day, name="Bruggenloop", priority="A"):
    return {"date": day, "name": name, "sport": "Run", "distance_km": 15, "priority": priority, "goal": "1:15",
            "notes": ""}


def test_after_a_race_comes_a_debrief(c):
    c.staff.store_races([race("2026-11-29", "Zevenheuvelenloop"), race("2027-03-13", "Halve Zolen", "C")])
    due = c.staff.due_reflection(TODAY)
    assert due["kind"] == "race" and due["title"] == "Zevenheuvelenloop"
    # four days later it's no longer a debrief
    assert c.staff.due_reflection(TODAY + timedelta(days=2)) is None


def test_no_looking_back_in_the_week_before_an_a_race(c):
    c.store.create_plan("2026-10-01", "2026-10-07", "r", "f", "{}", {}, [])  # coached since October: a block is due
    assert c.staff.due_reflection(TODAY)["kind"] == "block"
    c.staff.store_races([race("2026-12-06")])
    assert c.staff.due_reflection(TODAY) is None


def test_several_missed_sessions_get_a_reflection(c):
    pid = c.store.create_plan("2026-11-23", "2026-12-06", "r", "f", "{}", {}, [
        {"date": "2026-11-27", "sport": "Run", "name": "Tempo", "duration_minutes": 50, "description": "", "purpose": ""},
        {"date": "2026-11-30", "sport": "Run", "name": "Lange duurloop", "duration_minutes": 90, "description": "",
         "purpose": ""}])
    ws = c.store.workouts(pid)
    c.store.update_workout(ws[0]["id"], missed_asked=1)
    assert c.staff.due_reflection(TODAY) is None  # one missed session is life
    c.store.update_workout(ws[1]["id"], missed_asked=1)
    due = c.staff.due_reflection(TODAY)
    assert due["kind"] == "missed" and "Tempo" in due["topic"] and "Lange duurloop" in due["topic"]


def test_an_illness_that_is_over_gets_a_look_back(c):
    s = c.staff
    s.apply_log([{"action": "new", "entry": 0, "kind": "illness", "status": "active", "title": "Griep",
                  "details": "3 dagen", "until": ""}], date(2026, 11, 26), "chat")
    s.apply_log([{"action": "resolve", "entry": 1, "kind": "illness", "status": "active", "title": "Griep",
                  "details": "helemaal over", "until": ""}], date(2026, 11, 30), "chat")
    assert c.store.get("profile_review_due")  # the profile may still mention it
    due = s.due_reflection(TODAY)
    assert due["kind"] == "log" and due["title"] == "Griep"


def test_reflection_is_kept_and_the_answer_joins_it(c):
    c.staff.store_races([race("2026-11-29", "Zevenheuvelenloop")])
    c.iv.acts = [act(5, "2026-11-29", "Zevenheuvelenloop", 75, 15, 95)]
    c.staff.llm.answers[prompts.REFLECT_SCHEMA] = {
        "message": "Gefeliciteerd! Km 1-10 op 4:58, daarna 5:10. Hoe voelde de laatste 5 km?",
        "diary": "Zevenheuvelenloop 15 km in 1:15:40. Vlakke start, verval na km 10.", "lessons": []}
    due = c.staff.due_reflection(TODAY)
    message = run(c.staff.reflect(TODAY, due))
    assert message.startswith("Gefeliciteerd")
    task = c.staff.llm.calls[-1][1]
    assert "race_day" in task and "Zevenheuvelenloop" in task
    assert c.staff.due_reflection(TODAY) is None  # done, and nothing else right after
    open_r = c.staff.open_reflection(TODAY)
    c.staff.save_diary_note("Te snel gestart, volgende keer eerste 5 km op 5:05.", TODAY, open_r)
    entry = c.store.diary_entries(("reflection",))[0]
    assert entry["title"] == "Race: Zevenheuvelenloop"
    assert "verval na km 10" in entry["text"] and "Te snel gestart" in entry["text"]
    assert c.staff.open_reflection(TODAY) is None


def test_the_morning_sends_a_reflection_moment(c):
    c.staff.store_races([race("2026-11-29", "Zevenheuvelenloop")])
    c.staff.llm.answers[prompts.REFLECT_SCHEMA] = {"message": "Hoe kijk je terug op de race?", "diary": "d",
                                                   "lessons": []}

    async def nothing(today):
        return []
    c.staff.roll_flexible = c.staff.optional_advice = nothing
    run(c.morning_job(c.ctx()))
    assert any("Hoe kijk je terug op de race?" in m for m in [t for t, _ in c.bot.sent])
    assert c.store.get("open_question")["kind"] == "reflection"


def test_the_chat_hears_about_an_open_reflection(c, monkeypatch):
    c.staff.chat = staff_module.Staff.chat.__get__(c.staff)

    async def pack(*a, **k):
        return {"today": TODAY.isoformat()}
    monkeypatch.setattr(staff_module, "build_pack", pack)
    c.store.set("profile", "Goals: Bruggenloop")
    c.store.set("profile_gaps", {"key": "x", "missing": []})
    entry = c.store.add_diary(TODAY.isoformat(), "reflection", "Blok", "Vier weken: 3 van 4 lange duurlopen gedaan.")
    c.store.set("open_reflection", {"kind": "block", "title": "Blok", "date": TODAY.isoformat(), "diary_id": entry})
    c.staff.llm.answers[prompts.GAPS_SCHEMA] = {"missing": []}
    c.staff.llm.answers[prompts.CHAT_SCHEMA] = {
        "reply": "Herkenbaar!", "change_request": "", "fixed_change": "", "restore_calendar": False, "team_note": "",
        "profile_note": "", "diary_note": "Reizen naar Lelystad kost me de woensdagrun; die liever naar donderdag.",
        "goal_progress": [], "new_goal": "", "asked_about": "", "log": [], "consult": {"role": "", "reason": ""},
        "follow_up": {"question": "", "when": "none"}}
    run(c.staff.chat("Klopt, door Lelystad mis ik vaak woensdag", TODAY))
    assert "Open reflection: on 2026-12-02" in c.staff.llm.calls[-1][0]
    assert "Lelystad" in c.store.diary_entries(("reflection",))[0]["text"]


def test_diary_command_shows_and_adds(c):
    c.store.add_diary("2026-11-29", "week", "Week 48", "✅ alles gedaan")
    run(c.panel_text("/dagboek"))
    assert any("Week 48" in m and "alles gedaan" in m for m in [t for t, _ in c.bot.sent])
    run(c.panel_text("/dagboek lange duurloop ging makkelijk na goede nacht"))
    assert c.store.diary_entries(("athlete",))[0]["text"] == "lange duurloop ging makkelijk na goede nacht"


def test_diary_texts_are_translated():
    import ast
    from pathlib import Path

    from coach import texts
    src = Path(staff_module.__file__).read_text(encoding="utf-8")
    found = {n.args[0].value for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Call)
             and getattr(n.func, "attr", "") == "t" and n.args and isinstance(n.args[0], ast.Constant)}
    found |= set(staff_module.Staff.REFLECTION_TITLES.values())
    assert sorted(x for x in found if x not in texts.NL) == []


def test_a_race_reflection_builds_on_what_was_already_said(c):
    """The morning after the race the reflection asked again how it felt and why the gel was skipped, although the
    athlete had told it in the chat the evening before. Now it gets that conversation."""
    c.staff.store_races([race("2026-11-29", "Zevenheuvelenloop")])
    c.store.add_chat("user", "Chiptijd 1:12:45! Niet gegeten of gedronken onderweg, km 15 op het tandvlees.")
    c.staff.llm.answers[prompts.REFLECT_SCHEMA] = {"message": "m", "diary": "d", "lessons": []}
    run(c.staff.reflect(TODAY, c.staff.due_reflection(TODAY)))
    task = c.staff.llm.calls[-1][1]
    assert "Niet gegeten of gedronken onderweg" in task and "never ask what they already answered" in task
