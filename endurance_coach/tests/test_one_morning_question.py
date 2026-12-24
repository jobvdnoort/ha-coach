"""1.5.2: one question per morning, in the words of that morning, and nothing said gets lost or stored twice.
The case: Thursday 24 December, a go/skip advice at 08:00, "are you free of symptoms tomorrow morning (Thu 24/12)?" at
08:16 and the morning question at 09:02."""

import json
from datetime import timedelta

import pytest

from coach import prompts, staff as staff_module
from coach.config import DAY_NAMES
from coach.llm import LLMError
from test_intake_team import make_coach, run, texts

QUESTION = "Ben je morgenochtend (do 24/12) helemaal klachtenvrij?"


class LLM:
    def __init__(self):
        self.tasks, self.fail, self.answers = [], False, {}

    async def text(self, system, messages, **kw):
        self.tasks.append(messages[-1]["content"])
        if self.fail:
            raise LLMError("down")
        return "Ben je vanochtend klachtenvrij?"

    async def json(self, system, messages, schema, **kw):
        self.system, self.messages = system, messages
        if self.fail:
            raise LLMError("down")
        if schema is prompts.FOLLOW_UP_RECHECK_SCHEMA:
            self.tasks.append(messages[-1]["content"])
            return {"question": "Ben je vanochtend klachtenvrij?"}
        if schema is prompts.GAPS_SCHEMA:
            return {"missing": []}
        return dict(self.answers)


@pytest.fixture
def c(tmp_path, monkeypatch):
    c = make_coach(tmp_path, intervals_key="iv")
    c.staff.llm = LLM()
    real_now = c.local_now()
    c.clock = real_now.replace(hour=8, minute=0, second=0, microsecond=0)
    c.local_now = c.staff.now = lambda: c.clock
    c.today = c.staff.today = lambda: c.clock.date()
    c.cfg.morning_time, c.cfg.wellbeing_time = "08:00", "09:00"
    c.cfg.wellbeing_days = [DAY_NAMES[real_now.weekday()]]
    monkeypatch.setattr(c, "quiet_now", lambda: False)

    async def pack(*a, **k):
        return {}
    monkeypatch.setattr(staff_module, "build_pack", pack)

    async def advice(today):
        return ["Optioneel vandaag: FTP-test (45 min)\n⏸️ Rust vandaag."]

    async def nothing(*a, **k):
        return []
    c.staff.optional_advice = advice
    c.staff.roll_flexible = c.staff.review_profile = c.staff.write_week_diary = nothing
    c.check_week_planned = c.offer_weekend_plan = nothing
    asked = c.clock - timedelta(hours=12)
    c.store.set("follow_up", {"question": QUESTION, "when": "tomorrow", "asked": asked.timestamp(),
                              "date": asked.date().isoformat()})
    return c


def at(c, hour, minute=0):
    c.clock = c.clock.replace(hour=hour, minute=minute)


def test_one_message_with_the_advice_and_the_planned_question(c):
    """1.6: always one message, on a question day at the time of the question (09:00), whatever the two times are."""
    run(c.ask_follow_up(c.bot))
    at(c, 8, 16)
    run(c.ask_follow_up(c.bot))
    assert texts(c) == []  # nothing at 08:00 or 08:16
    at(c, 9)
    run(c.morning_job(c.ctx()))
    at(c, 9, 40)
    run(c.ask_follow_up(c.bot))
    assert QUESTION in c.staff.llm.tasks[-1] and "THE question of this message" in c.staff.llm.tasks[-1]
    assert len(texts(c)) == 1 and "FTP-test" in texts(c)[0] and texts(c)[0].endswith("Ben je vanochtend klachtenvrij?")
    assert c.store.get("follow_up") is None


def test_the_clock_has_one_morning_message_per_day(c):
    jobs = []

    class Clock:
        def __init__(self, *a):
            pass

        def repeating(self, *a, **k):
            pass

        def daily(self, fn, at, days=None):
            jobs.append((fn.__name__, at, days))
    from coach import bot as bot_module
    schedule = bot_module.CoachBot.schedule.__get__(c)
    today = c.today().weekday()
    original, bot_module.Scheduler = bot_module.Scheduler, Clock
    try:
        schedule()
        morning = [(at, days) for name, at, days in jobs if name in ("morning_job", "wellbeing_job")]
        assert morning == [("09:00", (today,)), ("08:00", tuple(d for d in range(7) if d != today))]
        jobs.clear()
        c.cfg.wellbeing_time = "20:00"  # a question in the evening stays a message of its own
        schedule()
        assert [(n, at) for n, at, d in jobs if d != () and n in ("morning_job", "wellbeing_job")] == [
            ("morning_job", "08:00"), ("wellbeing_job", "20:00")]
    finally:
        bot_module.Scheduler = original


def test_no_reminder_of_yesterday_next_to_the_morning_message(c):
    asked = (c.clock - timedelta(hours=11)).timestamp()
    c.store.set("open_question", {"kind": "missed", "ts": asked, "reminded": False})
    c.cfg.reminder_hours = 3
    c.store.db.execute("DELETE FROM kv WHERE key='follow_up'")
    run(c.remind(c.bot))
    assert texts(c) == []


def test_same_time_is_one_message(c):
    c.cfg.wellbeing_time = "08:00"
    run(c.morning_job(c.ctx()))
    assert len(texts(c)) == 1
    assert "FTP-test" in texts(c)[0] and texts(c)[0].endswith("Ben je vanochtend klachtenvrij?")
    assert "right below this morning's advice" in c.staff.llm.tasks[-1]
    assert [m["content"].count("klachtenvrij") for m in c.store.recent_chat(5)] == [0, 1]  # remembered once


def test_on_another_day_it_goes_under_the_advice(c):
    c.cfg.wellbeing_days = []
    run(c.morning_job(c.ctx()))
    at(c, 8, 16)
    run(c.ask_follow_up(c.bot))
    assert len(texts(c)) == 1 and texts(c)[0].endswith("Ben je vanochtend klachtenvrij?")


def test_no_second_question_while_one_is_open(c):
    at(c, 9)
    c.open_question("reflection")
    run(c.wellbeing_job(c.ctx()))
    at(c, 9, 30)
    run(c.ask_follow_up(c.bot))
    assert texts(c) == [] and c.store.get("follow_up")["question"] == QUESTION  # waits for the answer


def test_the_question_survives_an_ai_failure(c):
    c.staff.llm.fail = True
    at(c, 9)
    run(c.wellbeing_job(c.ctx()))
    at(c, 9, 20)
    run(c.ask_follow_up(c.bot))
    assert texts(c) == [] and c.store.get("follow_up")["question"] == QUESTION
    c.staff.llm.fail = False
    run(c.ask_follow_up(c.bot))
    assert texts(c) == ["Ben je vanochtend klachtenvrij?"]


def test_a_newer_planned_question_is_not_thrown_away(c):
    old = c.store.get("follow_up")
    c.store.set("follow_up", {**old, "question": "nieuw", "asked": old["asked"] + 60})
    assert not c.staff.drop_follow_up(old) and c.store.get("follow_up")["question"] == "nieuw"


def test_the_chat_knows_when_things_were_said(c):
    c.store.add_chat("user", "Hoofdpijn")
    c.store.add_chat("assistant", QUESTION)
    c.store.db.execute("UPDATE chat SET ts=ts-86400")
    c.store.add_chat("assistant", "Goedemorgen!")
    stamp = c.staff._when(c.clock.timestamp())
    c.staff.llm.answers = {"reply": f"[{stamp}] Fijn!"}
    result = run(c.staff.chat("Ja", c.today()))
    assert result["reply"] == "Fijn!"  # a stamp the model imitates is taken off
    turns = c.staff.llm.messages
    assert [m["role"] for m in turns] == ["user", "assistant", "user", "assistant", "user"]
    assert all(set(m) == {"role", "content"} for m in turns)
    assert turns[0]["content"][:10] != turns[2]["content"][:10] and "you wrote first" in turns[2]["content"]
    assert turns[-1]["content"] == f"[{stamp}] Ja"


def test_weekday_and_tomorrow_are_written_out(c):
    assert c.staff.day_label(c.today().isoformat()).endswith("(today)")
    assert c.staff.day_label((c.today() + timedelta(days=1)).isoformat()).endswith("(tomorrow)")
    assert c.staff.day_label("onbekend") == "onbekend"


def _checkin(c, reply, question):
    c.store.add_activity({"id": "a1", "start_date_local": "2026-12-01T12:00:00", "type": "Run", "name": "Duurloop",
                          "moving_time": 1800}, "asked")

    async def activity(*a, **k):
        return {"id": "a1", "type": "Run", "name": "Duurloop", "moving_time": 1800,
                "start_date_local": "2026-12-01T12:00:00"}
    c.staff.activity_with_intervals = activity
    c.staff.llm.answers = {"reply": reply, "follow_up_question": question, "how_it_went": "goed", "log": []}
    return run(c.staff.handle_checkin("a1", "Ging goed", False))


def test_a_follow_up_question_left_out_of_the_reply_is_still_asked(c):
    reply, done = _checkin(c, "Mooi gelopen.", "Hoe voelde je kuit?")
    assert reply == "Mooi gelopen.\n\nHoe voelde je kuit?" and not done
    assert c.store.recent_chat(1)[0]["content"] == reply


def test_a_follow_up_question_is_not_doubled(c):
    reply, done = _checkin(c, "Mooi gelopen. Hoe voelde je kuit?", "Hoe voelde je kuit?")
    assert reply.count("kuit") == 1 and not done
    assert c.store.recent_chat(1)[0]["content"].count("kuit") == 1


def test_logbook_news_with_a_wrong_number_is_kept(c):
    item = {"action": "new", "entry": 0, "kind": "illness", "status": "active", "title": "Griep", "details": "Koorts",
            "until": "eind december", "major": False}
    c.staff.apply_log([item], c.today(), "chat")
    assert not c.store.log_entry(1)["until"]
    c.staff.apply_log([{**item, "action": "update", "entry": "#1", "details": "Koorts weg"}], c.today(), "chat")
    c.staff.apply_log([{**item, "action": "update", "entry": 99, "details": "Nog hoofdpijn"}], c.today(), "chat")
    assert [u["text"] for u in c.store.log_entry(1)["updates"]] == ["Koorts weg", "Nog hoofdpijn"]
    c.staff.apply_log([{**item, "action": "update", "entry": 0, "title": "Knie", "kind": "knee",
                        "details": "Zeurt"}], c.today(), "chat")
    assert [(e["title"], e["kind"]) for e in c.store.log_entries()] == [("Griep", "illness"), ("Knie", "life")]


def test_what_is_said_during_the_plan_review_is_remembered(c):
    c.store.set("review", {"plan_id": 1, "workout_id": 1, "history": [], "ts": 0})
    answer = {"reply": "Snap ik.", "action": "discuss"}

    async def turn(*a):
        return dict(answer)

    async def nothing(*a, **k):
        return None
    c.staff.review_turn, c.approve_current = turn, nothing
    run(c.review_text(c.bot, "Vrijdag heb ik een feest"))
    answer["action"] = "approve"
    run(c.review_text(c.bot, "ok"))
    assert [m["content"] for m in c.store.recent_chat(5)] == ["Vrijdag heb ik een feest", "Snap ik."]


def test_a_message_the_ai_could_not_answer_is_remembered_once(c):
    c.staff.llm.fail = True
    for _ in range(2):
        run(c.panel_text("Ik heb weer hoofdpijn"))
    assert json.dumps(c.store.recent_chat(9)).count("hoofdpijn") == 1
