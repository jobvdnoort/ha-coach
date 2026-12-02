"""The logbook: kept for years, filled from conversations, check-ins and what the coach already knew."""

import ast
import asyncio
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from coach import prompts, staff as staff_module, texts
from test_goals import FakeIntervals
from test_panel import coach  # noqa: F401  (fixture)

TODAY = date(2026, 12, 1)


def item(action="new", entry=0, kind="injury", status="active", title="Kuit links", details="Strak na tempoloop",
         until=""):
    return {"action": action, "entry": entry, "kind": kind, "status": status, "title": title, "details": details,
            "until": until}


class FakeLLM:
    def __init__(self):
        self.calls, self.log, self.chat_log = [], [], []

    async def json(self, system, messages, schema, **kw):
        self.calls.append((system, messages[-1]["content"], schema))
        if schema is prompts.LOG_SCHEMA:
            return {"log": self.log}
        if schema is prompts.CHAT_SCHEMA:
            return {"reply": "Sterkte!", "change_request": "", "team_note": "", "profile_note": "", "goal_progress": [],
                    "new_goal": "", "asked_about": "", "log": self.chat_log}
        if schema is prompts.CHECKIN_SCHEMA:
            return {"how_it_went": "goed", "pre_session_food": "", "fuel_during": "2 gels", "carbs_g": 50,
                    "fluid_ml": None, "body_issues": "maag van slag", "context": "", "follow_up_question": "",
                    "reply": "Goed gedaan!",
                    "log": [item(kind="nutrition", status="lesson", title="Gels op lange runs",
                                 details="Twee gels gaven maagklachten na 90 min")]}
        if schema is prompts.GAPS_SCHEMA:
            return {"missing": []}
        raise AssertionError(schema)

    async def text(self, system, messages, **kw):
        self.calls.append((system, messages[-1]["content"], None))
        return "Goedemorgen!"


class Intervals(FakeIntervals):
    async def activity(self, act_id):
        return {"id": act_id, "type": "Run", "name": "Lange duurloop", "moving_time": 6000, "distance": 18000}

    async def update_activity(self, act_id, fields):
        return {}


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def c(coach, monkeypatch):  # noqa: F811
    coach.iv = coach.staff.iv = Intervals()
    coach.today = coach.staff.today = lambda: TODAY
    coach.staff.llm = FakeLLM()
    coach.staff.chat = staff_module.Staff.chat.__get__(coach.staff)

    async def pack(*a, **k):
        return {"today": TODAY.isoformat()}
    monkeypatch.setattr(staff_module, "build_pack", pack)
    return coach


def test_new_update_resolve_without_doubles(c):
    s = c.staff
    s.apply_log([item()], TODAY, "chat")
    s.apply_log([item(details="Iets beter")], TODAY + timedelta(days=2), "chat")  # same title: news, not a new entry
    entry = c.store.log_entries()[0]
    assert len(c.store.log_entries()) == 1 and entry["updates"][0]["text"] == "Iets beter"
    s.apply_log([item(action="resolve", entry=entry["id"], details="Weer pijnvrij")], TODAY + timedelta(days=9), "chat")
    entry = c.store.log_entry(entry["id"])
    assert entry["status"] == "resolved" and entry["resolved_date"] == "2026-12-10"
    assert "History (resolved):" in s.log_text(TODAY) and "Kuit links: 2026-12-01 -> 2026-12-10" in s.log_text(TODAY)
    s.apply_log([item(details="Weer strak")], TODAY + timedelta(days=60), "chat")  # comes back: a new episode
    assert [e["status"] for e in c.store.log_entries()] == ["resolved", "active"]


def test_absence_ends_by_itself(c):
    c.staff.apply_log([item(kind="availability", title="Vakantie", details="Weg", until="2026-12-10")], TODAY, "chat")
    assert "until 2026-12-10" in c.staff.log_text(TODAY)
    assert "Vakantie: 2026-12-01 -> 2026-12-10" in c.staff.log_text(date(2026, 12, 11))


def test_kept_for_years(c):
    for i in range(300):
        c.store.add_log((TODAY - timedelta(days=5 * i)).isoformat(), "illness", "resolved", f"Verkoudheid {i}", "", "")
    c.staff.apply_log([item(status="lesson", kind="training", title="Knie na 3 zware weken")], TODAY, "chat")
    assert c.store.log_count() == 301  # nothing is trimmed
    text = c.staff.log_text(TODAY)
    assert "Knie na 3 zware weken" in text and text.count("[illness]") == 40  # the coaches see the recent history


def test_seed_from_what_the_coach_knew(c):
    c.store.set("profile", "Health & injuries: achillespees 2024, nu goed.")
    c.store.set("team_notes", [{"date": "2026-11-20", "note": "Slaapt slecht door drukte op werk"}])
    c.store.add_activity({"id": "a1", "start_date_local": "2026-10-04T09:00:00", "type": "Run", "name": "Halve marathon",
                          "moving_time": 6000}, "done")
    c.store.set_activity_state("a1", "done", checkin_json=json.dumps({"fuel_during": "3 gels, maag van slag"}))
    c.staff.llm.log = [item(title="(past) Achillespees", details="2024, nu goed"),
                       item(kind="wellbeing", title="Slecht slapen", details="Drukte op werk"),
                       item(kind="nutrition", status="lesson", title="Gels", details="3 gels: maag van slag")]
    assert run(c.staff.seed_log(TODAY)) == 3
    task = c.staff.llm.calls[-1][1]
    assert "achillespees 2024" in task and "Slaapt slecht" in task and "2026-10-04 Halve marathon: 3 gels" in task
    assert [(e["title"], e["status"]) for e in c.store.log_entries()] == [
        ("Achillespees", "resolved"), ("Slecht slapen", "active"), ("Gels", "lesson")]
    assert run(c.staff.seed_log(TODAY)) == 0  # only once


def test_chat_adds_to_logbook_and_confirms(c):
    c.staff.llm.chat_log = [item(kind="illness", title="Griep", details="Koorts sinds gisteren")]
    run(c.panel_text("Ik heb griep, koorts sinds gisteren"))
    msgs = [m["text"] for m in c.store.messages_since(0) if m["role"] == "coach"]
    assert msgs == ["Sterkte!", "📓 In je logboek: Griep (nieuw)"]
    system = c.staff.llm.calls[-1][0]
    assert "log: things worth keeping" in system  # the coach got the logbook rules
    assert "#1 [illness] Griep" in c.staff.system()  # and every coach sees it from now on


def test_checkin_lesson(c):
    c.store.add_activity({"id": "a2", "start_date_local": "2026-11-30T09:00:00", "type": "Run", "name": "Lange duurloop",
                          "moving_time": 6000}, "asked")
    reply, done = run(c.staff.handle_checkin("a2", "Ging goed maar 2 gels en mijn maag was van slag", False))
    assert done and reply.endswith("📓 In je logboek: Gels op lange runs (nieuw)")
    assert "log" not in json.loads(c.store.activity("a2")["checkin_json"])
    assert c.store.log_entries()[0]["status"] == "lesson"
    # the head coach sees the check-in in the conversation, so a later question doesn't ignore it
    assert [m["role"] for m in c.store.recent_chat(2)] == ["user", "assistant"]
    assert "maag was van slag" in c.store.recent_chat(2)[0]["content"]


def test_morning_checkin_asks_about_active_injury(c):
    c.store.set("profile", "x")
    c.staff.apply_log([item()], TODAY - timedelta(days=4), "chat")
    run(c.staff.wellbeing_opener(TODAY))
    assert "how this is going now" in c.staff.llm.calls[-1][1] and "Kuit links" in c.staff.llm.calls[-1][1]
    run(c.staff.wellbeing_opener(TODAY + timedelta(days=1)))
    assert "how this is going now" not in c.staff.llm.calls[-1][1]  # not every morning


def test_log_view_and_resolve_button(c):
    c.staff.apply_log([item(), item(kind="nutrition", status="lesson", title="Gels", details="maag")], TODAY, "chat")
    run(c.panel_text("/logboek"))
    msg = [m for m in c.store.messages_since(0) if m["role"] == "coach"][-1]
    assert "📓 Je logboek" in msg["text"] and "🩹 Kuit links (sinds di 1 dec)" in msg["text"] and "Lessen" in msg["text"]
    assert msg["buttons"] == [[{"text": "✅ Opgelost: Kuit links", "data": "l:1"}]]
    run(c.panel_button(msg["id"], "l:1"))
    assert c.store.log_entry(1)["status"] == "resolved"
    assert [m["text"] for m in c.store.messages_since(0)][-1] == \
        "✅ Kuit links is opgelost. Het blijft in de geschiedenis van je logboek staan."


def test_logbook_texts_are_translated():
    src = Path(texts.__file__).with_name("bot.py").read_text(encoding="utf-8")
    start, end = src.index("# ---------------------------------------------------------------- logbook"), \
        src.index("async def cmd_races")
    lines = src.splitlines(keepends=True)
    calls = [n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Call) and getattr(n.func, "attr", None) == "t"
             and n.args and isinstance(n.args[0], ast.Constant)]
    found = {n.args[0].value for n in calls
             if start <= sum(len(x) for x in lines[:n.lineno - 1]) + n.col_offset < end}
    found |= {"new", "updated", "resolved", "In your logbook: {items}", "This is not open anymore.",
              "{title} is resolved. It stays in your logbook's history."}
    assert sorted(x for x in found if x not in texts.NL) == []


def test_old_news_from_earlier_in_the_conversation_is_not_logged_again(c):
    """A chat about something else must not re-confirm an entry that was talked about earlier."""
    c.staff.apply_log([item(kind="nutrition", status="lesson", title="Geen paprika",
                            details="Paprika (rauw of gekookt) valt slecht; chilisaus en paprikapoeder gaan wel")],
                      TODAY, "chat")
    again = [item(action="update", entry=1, title="Geen paprika", details="Paprika (rauw of gekookt) valt slecht"),
             item(action="new", kind="nutrition", status="lesson", title="Geen paprika", details=""),
             item(action="update", entry=1, title="Geen paprika", details="")]
    assert c.staff.apply_log(again, TODAY + timedelta(days=1), "chat") == []
    assert c.store.log_entries()[0]["updates"] == []
    real_news = [item(action="update", entry=1, title="Geen paprika", details="Ook paprikapoeder geeft nu klachten")]
    assert c.staff.apply_log(real_news, TODAY + timedelta(days=2), "chat") == [{"action": "update", "title": "Geen paprika"}]


def test_log_rules_only_look_at_the_newest_message():
    assert "NEWEST message" in prompts.LOG_RULES
