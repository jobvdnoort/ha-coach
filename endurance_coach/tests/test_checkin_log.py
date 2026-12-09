"""1.4.10: the coach log after a check-in has no doubled answers, says more, and the coach doesn't ask twice."""

import json
import time

from coach import prompts
from coach.staff import dedupe_parts, merge_field
from test_intake_team import TODAY, make_coach, run
from test_intervals_detail import RUN, Intervals

SAID = "Voelde goed (RPE 3), maar door tegenwind moest ze aan het eind wat meer moeite doen."


def test_dedupe_and_merge():
    assert dedupe_parts(f"{SAID}; {SAID}") == SAID
    assert dedupe_parts("Tegenwind; Tegenwind, vooral op het laatste deel.") == "Tegenwind, vooral op het laatste deel."
    assert dedupe_parts("Tegenwind; dorst") == "Tegenwind; dorst"
    assert merge_field(SAID, SAID) == SAID
    assert merge_field("goed", "kuit wat stijf") == "goed; kuit wat stijf"
    assert merge_field("goed", "") == "goed" and merge_field(None, 500) == 500


class CheckinLLM:
    def __init__(self, *answers):
        self.answers = list(answers)

    async def json(self, system, messages, schema, **kw):
        assert schema is prompts.CHECKIN_SCHEMA
        return self.answers.pop(0)


def answer(**kw):
    base = {"how_it_went": "", "pre_session_food": "", "fuel_during": "", "carbs_g": None, "fluid_ml": None,
            "body_issues": "", "context": "", "coach_view": "", "follow_up_question": "", "reply": "Top!",
            "comparison": "", "log": []}
    return {**base, **kw}


def coach_with_run(tmp_path):
    c = make_coach(tmp_path, intervals_key="iv")
    iv = Intervals()
    notes = []

    async def update_activity(act_id, fields):
        notes.append(fields["description"])
        return {}
    iv.update_activity = update_activity
    c.iv = c.staff.iv = iv
    c.store.add_activity(RUN, "asked")
    return c, notes


def test_a_repeated_answer_to_the_follow_up_is_logged_once_with_the_coach_view(tmp_path):
    c, notes = coach_with_run(tmp_path)
    c.staff.llm = CheckinLLM(
        answer(how_it_went=SAID, context="Tegenwind, vooral op het laatste deel.",
               coach_view="Kilometers strak tussen 6:39 en 6:49/km; hartslag liep op van 140 naar 165 door de wind.",
               follow_up_question="Voelde de kuit goed?"),
        answer(how_it_went=SAID, context="Tegenwind, vooral op het laatste deel."))
    _, done = run(c.staff.handle_checkin("i1", "Er was wat tegenwind", False))
    assert not done
    _, done = run(c.staff.handle_checkin("i1", "Hebben we het hier net niet over gehad?", True))
    assert done
    stored = json.loads(c.store.activity("i1")["checkin_json"])
    assert stored["how_it_went"] == SAID and stored["context"] == "Tegenwind, vooral op het laatste deel."
    assert notes[-1].count(SAID) == 1 and "Coach: Kilometers strak" in notes[-1]


def test_no_how_did_it_go_reminder_after_the_follow_up_question(tmp_path):
    c, _ = coach_with_run(tmp_path)
    c.cfg.reminder_hours = 1
    c.quiet_now = lambda: False
    c.store.set_activity_state("i1", "followup", asked_at=time.time() - 4 * 3600,
                               checkin_json=json.dumps({"how_it_went": "goed"}), followup_question="Kuit ok?")
    sent = []

    async def send(bot, text, markup=None):
        sent.append(text)
    c.send = send
    run(c.remind(None))
    assert sent == []
    # an unanswered first question gets a reminder that doesn't repeat the (often cut-off) title
    c.store.set_activity_state("i1", "asked", asked_at=time.time() - 4 * 3600)
    run(c.remind(None))
    assert len(sent) == 1 and RUN["name"] not in sent[0] and "training" in sent[0]


def test_an_unanswered_follow_up_still_writes_the_log(tmp_path):
    c, notes = coach_with_run(tmp_path)
    c.store.set_activity_state("i1", "followup", asked_at=1, checkin_json=json.dumps({"how_it_went": "goed"}))
    run(c.staff.close_checkin(c.store.activity("i1")))
    assert c.store.activity("i1")["state"] == "done" and "goed" in notes[-1]


def test_once_after_the_update_doubled_logs_are_repaired(tmp_path):
    c, notes = coach_with_run(tmp_path)
    c.today = c.staff.today = lambda: TODAY
    c.store.set_activity_state("i1", "done", checkin_json=json.dumps({"how_it_went": f"{SAID}; {SAID}"}))
    run(c.repair_checkin_logs())
    run(c.repair_checkin_logs())
    assert json.loads(c.store.activity("i1")["checkin_json"])["how_it_went"] == SAID
    assert len(notes) == 1 and notes[0].count(SAID) == 1
