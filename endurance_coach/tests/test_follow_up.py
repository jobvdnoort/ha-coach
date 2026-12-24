"""1.3: the mid-week check by the head coach, and follow-up questions he plans himself."""

import json
from datetime import datetime, timedelta

from coach import prompts
from test_intake_team import TODAY, make_coach, run, texts


class CheckLLM:
    def __init__(self):
        self.reports, self.tasks = [], []

    async def text(self, system, messages, **kw):
        self.reports.append(messages[-1]["content"][-1]["text"])
        return "Guest report"

    async def json(self, system, messages, schema, **kw):
        assert schema is prompts.CHECK_SCHEMA
        self.tasks.append(messages[-1]["content"][-1]["text"])
        return {"report": "Gaat goed", "change_summary": "", "change_request": "", "memory_notes": "",
                "follow_up": {"question": "Hoe voelde je kuit na het lopen?", "when": "later_today"}}


def test_check_is_done_by_the_head_coach(tmp_path, monkeypatch):
    from coach import staff as staff_module
    c = make_coach(tmp_path, intervals_key="iv", team=["analyst", "recovery", "run", "nutrition"])
    c.staff.llm = CheckLLM()
    c.staff.coach_plans = False  # the athlete approves; the other way is in test_coach_plans.py

    async def pack(*a, **k):
        return {}
    monkeypatch.setattr(staff_module, "build_pack", pack)
    plan_id = c.store.create_plan("2026-11-30", "2026-12-06", "r", "f", "{}", {}, [])
    result = run(c.staff.hold_check(TODAY, plan_id))
    assert c.staff.llm.reports == []  # nobody else is asked when there's no reason
    assert "Staff reports:\n(none)" in c.staff.llm.tasks[0] and result["report"] == "Gaat goed"
    assert c.store.get("follow_up")["question"] == "Hoe voelde je kuit na het lopen?"
    # with a reason, a coach on call joins as a guest
    c.staff.apply_log([{"action": "new", "entry": 0, "kind": "wellbeing", "status": "active", "title": "Stress",
                        "details": "", "until": ""}], TODAY, "chat")
    run(c.staff.hold_check(TODAY, plan_id))
    assert len(c.staff.llm.reports) == 1 and "guest" in c.staff.llm.reports[0]


def test_follow_up_later_today(tmp_path):
    c = make_coach(tmp_path, intervals_key="iv")
    asked = datetime(2026, 12, 1, 10, 0, tzinfo=c.tz)
    c.staff.plan_follow_up({"question": "Hoe ging je meeting?", "when": "later_today"}, asked)
    assert c.staff.follow_up_due(asked + timedelta(hours=2)) is None
    assert c.staff.follow_up_due(asked + timedelta(hours=4)) == "Hoe ging je meeting?"
    c.staff.plan_follow_up({"question": "", "when": "later_today"})  # nothing to ask: the planned one stays
    assert c.store.get("follow_up")["question"] == "Hoe ging je meeting?"


def test_follow_up_tomorrow_and_too_old(tmp_path):
    c = make_coach(tmp_path, intervals_key="iv")
    asked = datetime(2026, 12, 1, 20, 0, tzinfo=c.tz)
    c.staff.plan_follow_up({"question": "Goed geslapen?", "when": "tomorrow"}, asked)
    assert c.staff.follow_up_due(asked + timedelta(hours=3)) is None  # still today
    assert c.staff.follow_up_due(datetime(2026, 12, 2, 9, 0, tzinfo=c.tz)) == "Goed geslapen?"
    assert c.staff.follow_up_due(datetime(2026, 12, 5, 9, 0, tzinfo=c.tz)) is None
    assert c.store.get("follow_up") is None


def test_follow_up_is_sent_once_and_not_during_a_check_in(tmp_path, monkeypatch):
    c = make_coach(tmp_path, intervals_key="iv")
    yesterday = (datetime.now(c.tz).date() - timedelta(days=1)).isoformat()  # the job uses the real clock
    c.store.set("follow_up", {"question": "Hoe is de kuit?", "when": "tomorrow", "asked": 0, "date": yesterday})
    monkeypatch.setattr(c, "quiet_now", lambda: False)
    monkeypatch.setattr(c, "morning_to_come", lambda: False)
    c.staff.llm = RecheckLLM("Hoe is de kuit?")
    monkeypatch.setattr(c.store, "pending_checkin", lambda: {"id": "1"})
    run(c.ask_follow_up(c.bot))
    assert texts(c) == []
    monkeypatch.setattr(c.store, "pending_checkin", lambda: None)
    run(c.ask_follow_up(c.bot))
    run(c.ask_follow_up(c.bot))
    assert texts(c) == ["Hoe is de kuit?"] and c.store.get("open_question")["kind"] == "follow_up"
    assert c.store.recent_chat(1)[-1]["content"] == "Hoe is de kuit?"


class RecheckLLM:
    def __init__(self, answer):
        self.answer, self.seen = answer, []

    async def json(self, system, messages, schema, **kw):
        assert schema is prompts.FOLLOW_UP_RECHECK_SCHEMA
        self.seen.append(messages)
        return {"question": self.answer}


def _plan_training_question(c, monkeypatch):
    c.store.set("follow_up", {"question": "Hoe ging de training vandaag?", "when": "later_today",
                              "asked": 1000.0, "date": "2026-12-02"})
    monkeypatch.setattr(c, "quiet_now", lambda: False)
    monkeypatch.setattr(c, "morning_to_come", lambda: False)
    monkeypatch.setattr(c.staff, "follow_up_due", lambda now: "Hoe ging de training vandaag?")


def test_follow_up_answered_in_a_check_in_is_not_asked(tmp_path, monkeypatch):
    c = make_coach(tmp_path, intervals_key="iv")
    _plan_training_question(c, monkeypatch)
    c.store.add_chat("user", "Ging goed, laatste 800 m wind tegen. Geen pijntjes.")  # the check-in, after planning
    c.staff.llm = RecheckLLM("")
    run(c.ask_follow_up(c.bot))
    assert texts(c) == [] and c.store.get("follow_up") is None and c.store.get("open_question") is None
    assert "wind tegen" in json.dumps(c.staff.llm.seen[0], ensure_ascii=False)


def test_follow_up_turned_into_what_is_still_open(tmp_path, monkeypatch):
    c = make_coach(tmp_path, intervals_key="iv")
    _plan_training_question(c, monkeypatch)
    c.store.add_chat("user", "Ging goed, geen pijntjes.")
    c.staff.llm = RecheckLLM("Voel je je nog steeds goed na de 3x2 km?")
    run(c.ask_follow_up(c.bot))
    assert texts(c) == ["Voel je je nog steeds goed na de 3x2 km?"]


def test_follow_up_without_news_is_put_in_the_words_of_now(tmp_path, monkeypatch):
    """1.5.2: it was sent as written the day before ("are you free of symptoms tomorrow morning (Thu 24/12)?")."""
    c = make_coach(tmp_path, intervals_key="iv")
    _plan_training_question(c, monkeypatch)
    c.staff.llm = RecheckLLM("Hoe voel je je vanochtend?")
    run(c.ask_follow_up(c.bot))
    assert texts(c) == ["Hoe voel je je vanochtend?"]
    assert "what was \"tomorrow\" may be today" in c.staff.llm.seen[0][0]["content"]
