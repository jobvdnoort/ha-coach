"""1.8: threshold tests (planned, read, and into intervals.icu after a yes), and a profile that is complete and stays so."""

import time
from datetime import date, timedelta

import pytest

from coach import prompts
from coach.datapack import summarize_basics, summarize_thresholds
from coach.guard import described_minutes
from test_coach_plans import TODAY, day, last_buttons, new_coach, race, run, session, tap, with_plan
from test_guard import answers, history
from test_intake_team import texts

START, END = TODAY + timedelta(days=6), TODAY + timedelta(days=12)
HARD = {"description": "- 15m Z2 Pace\n\nKern 4x\n- 5m Z4 Pace\n- 2m Z1 Pace\n\n- 7m Z1 Pace"}


@pytest.fixture
def c(tmp_path):
    c = new_coach(tmp_path)
    c.iv.acts = history()
    c.settings = [{"id": 7, "types": ["Run", "TrailRun"], "threshold_pace": 1000 / 305}, {"id": 8, "types": ["Ride"], "ftp": 240}]
    c.sent = []

    async def profile():
        return {"sportSettings": c.settings, "icu_date_of_birth": "1984-06-03", "sex": "M", "height": 1.84, "icu_weight": 78.4}

    async def update(settings_id, fields):
        c.sent.append((settings_id, fields))
        next(s for s in c.settings if s["id"] == settings_id).update(fields)

    async def activity(act_id, intervals=False):
        return next(a for a in c.iv.acts if a["id"] == act_id)
    c.iv.athlete_profile, c.iv.update_sport_settings, c.iv.activity = profile, update, activity
    c.morning_to_come = lambda: False
    c.store.set("initialized", True)
    c.store.set("seen_events", {})
    for a in c.iv.acts:
        c.store.add_activity(a, "done")  # nothing left to ask about
    return c


def meeting(c, start=START, end=END):
    return c.store.workouts(run(c.staff.hold_meeting(TODAY, period=(start, end))))


# --- planning a test ----------------------------------------------------------------------------------
def test_a_test_is_planned_instead_of_a_hard_session(c):
    answers(c, [session(day(6), "Rustig", minutes=50), session(day(8), "Blokken", **HARD), session(day(11), "Lang", minutes=60,
                                                                                                    description="- 60m Z2 Pace")])
    ws = {w["date"]: w for w in meeting(c)}
    assert "threshold test for run is due" in c.staff.llm.tasks("PLAN_SCHEMA")[0]
    test = ws[day(8)]
    assert test["name"] == "Drempeltest lopen" and "- 20m zo hard als je gelijkmatig volhoudt" in test["description"]
    assert described_minutes(test["description"], "run") == test["duration_min"] == 46
    assert ws[day(6)]["name"] == "Rustig"


def test_the_test_goes_where_the_head_coach_put_it_and_stays_free_of_hard_days(c):
    answers(c, [session(day(8), "Blokken", **HARD), session(day(9), "Drempeltest lopen", minutes=50, description="- 50m hard")])
    ws = meeting(c)
    assert [w["name"] for w in ws] == ["Rustige duurloop", "Drempeltest lopen"] and "- 20m" in ws[1]["description"]


def test_when_there_is_no_test(c):
    def due(start=START, end=END):
        f = run(c.staff.safety_facts(TODAY))
        return c.staff.test_due(start, end, f)
    assert due() == ("run", day(8))
    c.store.set("fitness_tests", [{"id": 1, "date": day(-20), "sport": "run", "old": 0, "new": 3.3, "state": "set"}])
    assert due() is None and due(end=TODAY + timedelta(days=30)) == ("run", day(22))  # six weeks later
    c.store.set("fitness_tests", [])
    entry = c.store.add_log(day(-3), "injury", "active", "Kuit", "", "", "chat")
    assert due() is None
    c.store.update_log(entry, day(0), resolve=True)
    c.store.set("goals", [{"id": "g", "title": "5 km", "status": "active", "start_test": "5 km op tijd", "start": {}}])
    assert due() is None  # the start test of a goal comes first
    c.store.set("goals", [])
    c.store.set("profile_gaps", {"key": "x", "missing": [], "hold": "hartklachten"})
    assert due() is None
    c.store.set("profile_gaps", {})
    race(c, 16)
    assert not c.staff._good_test_day(day(8)) and c.staff._good_test_day(day(4))
    c.iv.acts = c.iv.acts[:2]
    assert due() is None  # hardly runs


# --- the result ------------------------------------------------------------------------------------------
def tested(c, sport="Run", name="Drempeltest lopen", **activity):
    with_plan(c, session(day(0), name, sport))
    c.iv.acts.append({"id": "t", "type": sport, "name": "Test", "start_date_local": f"{day(0)}T08:00:00", "moving_time": 2800, **activity})
    c.store.add_activity(c.iv.acts[-1], "done")
    c.store.set("adapt_queue", [])


def poll(c):
    n = len(texts(c))
    run(c.poll_job(c.ctx()))
    return texts(c)[n:]


def test_a_better_result_goes_into_intervals_after_a_yes(c):
    tested(c, icu_intervals=[{"moving_time": 720, "distance": 2000}, {"moving_time": 1200, "distance": 1200 * 1000 / 280},
                             {"moving_time": 600, "distance": 1500}])
    said = poll(c)
    assert len(said) == 1 and "van 5:05/km naar 4:55/km, 3,5% beter" in said[0]
    assert last_buttons(c) == ["ft:yes:1", "ft:no:1"] and not c.sent
    assert poll(c) == []  # once
    tap(c, "ft:yes:1")
    assert c.sent[0][0] == 7 and c.sent[0][1]["threshold_pace"] == pytest.approx(1000 / 280 * 0.95, abs=0.001)
    assert "4:55/km staat nu in intervals.icu" in "\n".join(texts(c)[-2:])
    assert "new threshold for run" in c.staff.llm.tasks("ADJUST_SCHEMA")[-1]
    assert "run " + day(0) + ": 4:55/km (was 5:05/km; in use)" in c.staff.staff_context()
    tap(c, "ft:yes:1")
    assert len(c.sent) == 1


def test_a_lower_result_can_be_left_and_power_works_the_same(c):
    tested(c, "Ride", "FTP-test fietsen", icu_intervals=[{"moving_time": 1205, "distance": 9000, "average_watts": 236}])
    said = poll(c)
    assert "komt uit op 224 W. Dat was 240 W, dus 6,7% lager" in said[0]
    tap(c, "ft:no:1")
    assert not c.sent and c.staff.fitness_tests()[0]["state"] == "kept" and "laat je drempel" in texts(c)[-1]


def test_from_the_recording_when_the_watch_made_no_laps(c):
    tested(c, icu_intervals=[{"moving_time": 2800, "distance": 8000}])

    async def streams(act_id, types):
        assert types == ["time", "distance"]
        speed = lambda s: 1000 / 285 if 800 <= s < 2010 else 2.5  # noqa: E731
        out, total = [], 0.0
        for s in range(2800):
            total += speed(s)
            out.append(total)
        return {"time": list(range(2800)), "distance": out}
    c.iv.streams = streams
    assert "naar 5:00/km" in poll(c)[0]


def test_unreadable_then_the_athlete_says_it(c):
    tested(c)
    assert poll(c) == [] and poll(c) == []  # intervals.icu may still be busy
    assert "Bijvoorbeeld: 4:45" in poll(c)[0]
    assert c.staff.test_answer("ging lekker hoor", TODAY) is None and c.staff.test_answer("2:10", TODAY) is None
    assert c.staff.test_answer("morgen loop ik om 5:15", TODAY) is None

    async def go():
        await c.handle_text("4:45", c.ctx())
    run(go())
    assert "5:05/km naar 5:00/km" in texts(c)[-1]


CUT = {"outcome": "cut_short", "analysis": "Na 8 minuten op 252 W gestopt, vlak na ziekte: zegt weinig over de FTP."}


def recorded(c, *parts):
    """A recording on the bike: (minutes, watts) after each other."""
    watts = [w for minutes, w in parts for _ in range(minutes * 60)]

    async def streams(act_id, types):
        return {"time": list(range(len(watts))), "watts": watts}
    c.iv.streams = streams


def stopped_early(c, minutes=8):
    tested(c, "Ride", "FTP-test fietsen", icu_intervals=[
        {"moving_time": 900, "distance": 6000, "average_watts": 130}, {"moving_time": minutes * 60, "distance": 4000, "average_watts": 252},
        {"moving_time": 660, "distance": 4000, "average_watts": 120}])
    recorded(c, (15, 130), (minutes, 252), (11, 120))


def test_a_test_that_was_cut_short_is_judged_with_what_the_athlete_said(c):
    stopped_early(c)
    c.staff.llm.judge = CUT
    c.store.set_activity_state("t", "asked", asked_at=time.time())
    assert poll(c) == [] and not c.staff.llm.tasks("TEST_JUDGE_SCHEMA") and not c.staff.fitness_tests()  # first hear how it went
    c.store.set_activity_state("t", "followup", checkin_json='{"how_it_went": "te zwaar, na de helft gestopt"}')
    c.store.add_chat("user", "Ik trok het niet nog 10 minuten")
    for _ in range(4):
        assert poll(c) == []  # no question about an average over 20 minutes
    task, = c.staff.llm.tasks("TEST_JUDGE_SCHEMA")
    assert "te zwaar, na de helft gestopt" in task and "Ik trok het niet nog 10 minuten" in task
    assert "240 W" in task and " ".join(["252"] * 7) in task
    assert c.staff.fitness_tests()[0]["state"] == "cut_short" and not c.sent
    assert "cut short, so no new threshold; 240 W stays in use. Na 8 minuten" in c.staff.staff_context()
    assert c.staff.test_answer("252 watt", TODAY) is None  # nothing is being asked
    assert not c.staff.llm.tasks("ADJUST_SCHEMA")


def test_cut_short_late_is_not_read_as_a_lower_threshold(c):
    """15 of the 20 minutes: the best 20 minutes would give a believable, but wrong, lower FTP."""
    stopped_early(c, 15)
    c.staff.llm.judge = CUT
    assert poll(c) == [] and c.staff.fitness_tests()[0]["state"] == "cut_short"


def test_one_lap_of_20_minutes_with_the_effort_gone_halfway(c):
    tested(c, "Ride", "FTP-test fietsen", icu_intervals=[{"moving_time": 1200, "distance": 9000, "average_watts": 219}])
    recorded(c, (15, 130), (15, 252), (5, 120), (10, 110))
    c.staff.llm.judge = CUT
    assert poll(c) == [] and c.staff.fitness_tests()[0]["state"] == "cut_short"


def test_an_even_recording_still_gives_the_result_without_the_ai(c):
    tested(c, "Ride", "FTP-test fietsen", icu_intervals=[{"moving_time": 2700, "distance": 9000, "average_watts": 180}])
    recorded(c, (15, 130), (10, 275), (10, 255), (10, 110))
    assert "van 240 W naar 252 W" in poll(c)[0] and not c.staff.llm.tasks("TEST_JUDGE_SCHEMA")


def test_the_analysis_can_change_the_sessions_ahead(c):
    stopped_early(c)
    c.staff.llm.judge = {**CUT, "change_request": "Plan een nieuwe test na een rustige week."}
    poll(c)
    task = c.staff.llm.tasks("ADJUST_SCHEMA")[-1]
    assert "was cut short. Na 8 minuten op 252 W" in task and "Plan een nieuwe test" in task


def test_the_ai_is_tried_again_and_never_makes_up_a_threshold(c):
    stopped_early(c)
    c.staff.llm.fail = True
    assert poll(c) == [] and not c.staff.fitness_tests()
    c.staff.llm.fail, c.staff.llm.judge = False, {"outcome": "complete", "average": "900 watt"}
    assert "Wat was je gemiddelde vermogen" in poll(c)[0] and c.staff.fitness_tests()[0]["new"] == 0


def test_complete_after_all_by_what_the_athlete_said(c):
    stopped_early(c)
    c.staff.llm.judge = {"outcome": "complete", "average": "260 watt"}
    assert "van 240 W naar 247 W" in poll(c)[0] and last_buttons(c) == ["ft:yes:1", "ft:no:1"]


def test_an_answer_that_explains_is_judged_too(c):
    """As with the test of version 1.8.0 that was asked about while the athlete had told already."""
    stopped_early(c)
    c.store.set("fitness_tests", [{"id": 1, "date": day(0), "sport": "bike", "old": 240, "new": 0, "state": "unclear"}])
    assert c.staff.test_answer("ik hield 8 minuten 252 watt vol", TODAY) is None
    assert c.staff.test_answer("morgen wil ik 230 watt rijden", TODAY) is None
    assert poll(c) == [] and not c.staff.llm.tasks("TEST_JUDGE_SCHEMA")  # nothing said yet
    c.store.add_chat("user", "ik hield 8 minuten 252 watt vol")
    assert poll(c) == [] and len(c.staff.llm.tasks("TEST_JUDGE_SCHEMA")) == 1  # still unclear: not asked twice
    assert poll(c) == [] and len(c.staff.llm.tasks("TEST_JUDGE_SCHEMA")) == 1
    time.sleep(0.01)
    c.store.add_chat("user", "ik moest stoppen")
    c.staff.llm.judge = CUT
    assert poll(c) == [] and [t["state"] for t in c.staff.fitness_tests()] == ["cut_short"]


@pytest.mark.parametrize("text", ["245 watt", "Gemiddeld ongeveer 245 W over de 20 minuten", "Het was 245w denk ik."])
def test_a_plain_answer_counts_right_away(c, text):
    c.store.set("fitness_tests", [{"id": 1, "date": day(0), "sport": "bike", "old": 240, "new": 0, "state": "unclear"}])
    assert c.staff.test_answer(text, TODAY)["new"] == 233


def test_a_test_that_was_cut_short_doesnt_count_as_the_last_one(c):
    f = run(c.staff.safety_facts(TODAY))
    c.store.set("fitness_tests", [{"id": 1, "date": day(4), "sport": "run", "old": 0, "new": 0, "state": "cut_short"}])
    assert c.staff.test_due(START, END, f) == ("run", day(9))  # soon again, not after six weeks


def test_swim_by_two_times(c):
    c.settings.append({"id": 9, "types": ["Swim"], "threshold_pace": 100 / 112})
    tested(c, "Swim", "CSS-test zwemmen", icu_intervals=[{"moving_time": 400, "distance": 400}, {"moving_time": 186, "distance": 200}])
    assert "1:52/100m naar 1:47/100m" in poll(c)[0]


def test_when_intervals_refuses_the_new_value(c):
    tested(c, icu_intervals=[{"moving_time": 1200, "distance": 1200 * 1000 / 280}])
    poll(c)

    async def no(*a):
        raise RuntimeError("403")
    good, c.iv.update_sport_settings = c.iv.update_sport_settings, no
    tap(c, "ft:yes:1")
    said = "\n".join(texts(c)[-3:])
    assert "Doe het even zelf" in said and "4:55/km" in said and "not in intervals.icu yet" in c.staff.tests_text()
    c.iv.update_sport_settings = good
    tap(c, "ft:yes:1")
    assert c.staff.fitness_tests()[0]["state"] == "set"


# --- the profile ----------------------------------------------------------------------------------------------
def test_basics_and_zones_from_intervals():
    b = summarize_basics({"icu_date_of_birth": "1984-12-25", "sex": "F", "height": 172, "icu_weight": 61.24, "icu_resting_hr": 47,
                          "email": "x@y.z"}, TODAY)
    assert b == {"age": 41, "sex": "F", "height_cm": 172, "weight_kg": 61.2, "resting_hr": 47}
    assert summarize_basics({"sex": None, "height": "?", "dob": "x"}, TODAY) == {}
    s = summarize_thresholds({"sportSettings": [{"types": ["Ride"], "ftp": 250, "power_zones": [55, 75, 90, 105, 120, 150, 999],
                                                 "hr_zones": [120, 140, 155, 170, 185]}]})[0]
    assert s["power_zones"][:2] == ["Z1: up to 138 W", "Z2: 138-188 W"] and s["power_zones"][-1] == "Z7: above 375 W"
    assert s["hr_zones"][1] == "Z2: 120-140 bpm" and s["hr_zones"][-1] == "Z5: above 170 bpm"


PROFILE = """Health & medical
- PAR-Q: allemaal nee, geen medicijnen
- Allergisch voor pinda's
Preferences
- Loopt graag in het bos, een hekel aan de loopband"""


def answer(c, schema, *results):
    left, old = list(results), c.staff.llm.json

    async def json(system, messages, wanted, **kw):
        if wanted is schema:
            c.staff.llm.asked.append(("HERE", messages[-1]["content"]))
            r = left.pop(0) if len(left) > 1 else left[0]
            if isinstance(r, Exception):
                raise r
            return r
        return await old(system, messages, wanted, **kw)
    c.staff.llm.json = json


def test_tidying_never_drops_a_line_without_a_word(c):
    c.store.set("profile", PROFILE)
    answer(c, prompts.PROFILE_TIDY_SCHEMA, {"profile": PROFILE.replace("- Allergisch voor pinda's\n", "").replace("bos", "bos en de duinen"),
                                            "removed": [], "question": ""})
    run(c.staff.review_profile(TODAY))
    assert "- Allergisch voor pinda's" in c.store.get("profile") and "duinen" in c.store.get("profile")


def test_profile_update_never_loses_the_rest(c):
    async def text(system, messages, **kw):
        return c.new
    c.staff.llm.text = text
    c.store.set("profile", PROFILE)
    c.new = "Ok!"
    assert run(c.staff.update_profile("Traint op dinsdag en donderdag")).startswith(PROFILE)
    assert "Traint op dinsdag en donderdag (noted" in c.store.get("profile")
    c.store.set("profile", PROFILE)
    c.new = PROFILE.replace("- Allergisch voor pinda's", "- Traint op dinsdag en donderdag")
    assert "Allergisch voor pinda's (from the earlier profile)" in run(c.staff.update_profile("Traint op dinsdag en donderdag"))
    c.store.set("profile", PROFILE)
    assert "pinda" not in run(c.staff.update_profile("Haal die pinda-allergie weg"))


def test_what_was_said_long_ago_gets_into_the_profile(c):
    c.store.set("profile", PROFILE)
    for text in ("Woensdag kan ik nooit, dan zijn de kinderen thuis", "ok", "/status en nog wat meer", "Ik heb sinds kort een Wahoo rollerbank"):
        c.store.log_message("user", text)
    c.store.log_message("coach", "Jij bent dol op zwemmen in de zee toch?")
    answer(c, prompts.PROFILE_READ_SCHEMA, {"facts": [
        {"fact": "Kan nooit op woensdag: kinderen thuis", "quote": "woensdag kan ik nooit, dan zijn de kinderen thuis"},
        {"fact": "Heeft een Wahoo-rollerbank", "quote": "een Wahoo rollerbank"},
        {"fact": "Is dol op zwemmen in zee", "quote": "dol op zwemmen in de zee"}, {"fact": "Is diabeet", "quote": ""}, "raar"]})
    added = run(c.staff.complete_profile(TODAY))
    assert added == ["Kan nooit op woensdag: kinderen thuis", "Heeft een Wahoo-rollerbank"]
    task = [t for n, t in c.staff.llm.asked if n == "HERE"][0]
    assert "Wahoo" in task and "/status" not in task and "dol op zwemmen" not in task
    assert "woensdag" in c.store.get("profile") and "zwemmen" not in c.store.get("profile") and "diabeet" not in c.store.get("profile")
    learned = c.staff.learned_text()
    assert "aan je profiel toegevoegd" in learned and "Wahoo" in learned and c.staff.learned_text() == ""
    # Once a week from then on, and only what's new.
    c.store.log_message("user", "Ik eet geen vlees meer sinds dit jaar")
    assert run(c.staff.complete_profile(TODAY + timedelta(days=3))) == [] and len([1 for n, _ in c.staff.llm.asked if n == "HERE"]) == 1
    time.sleep(0.01)
    run(c.staff.complete_profile(TODAY + timedelta(days=7)))
    task = [t for n, t in c.staff.llm.asked if n == "HERE"][-1]
    assert "geen vlees" in task and "Wahoo rollerbank" not in task


def test_it_is_told_in_the_one_morning_message(c):
    c.cfg.wellbeing_days = []
    with_plan(c)
    c.store.set("coach_week", "2026-W52")
    c.store.set("profile_learned", ["Traint nooit op woensdag"])
    n = len(texts(c))
    run(c.morning_job(c.ctx()))
    said = texts(c)[n:]
    assert len(said) == 1 and "Traint nooit op woensdag" in said[0]


def test_a_failing_ai_is_tried_again_the_next_day(c):
    c.store.set("profile", PROFILE)
    c.store.log_message("user", "Ik heb sinds kort een Wahoo rollerbank")
    answer(c, prompts.PROFILE_READ_SCHEMA, RuntimeError("down"), {"facts": []})
    with pytest.raises(RuntimeError):
        run(c.staff.complete_profile(TODAY))
    assert not c.store.get("profile_read")
    assert run(c.staff.complete_profile(TODAY)) == [] and c.store.get("profile_read")["day"] == TODAY.isoformat()


def test_a_second_intake_keeps_what_was_known(c):
    c.store.set("profile", PROFILE)
    new = c.staff.after_intake_profile("Health & medical\n- PAR-Q: allemaal nee, geen medicijnen\nGoals\n- Marathon onder de 3:30")
    assert "Marathon" in new and "- Allergisch voor pinda's (from the earlier profile)" in new and new.count("PAR-Q") == 1
    assert c.staff.after_intake_profile(PROFILE) == PROFILE


def test_what_the_coach_doesnt_know_is_shown_with_the_profile(c):
    c.store.set("profile", PROFILE)
    answer(c, prompts.GAPS_SCHEMA, {"missing": ["sleep", "availability", "onzin"], "medical_hold": ""})
    run(c.staff.chat("hoi", TODAY))  # reads intervals.icu
    from types import SimpleNamespace as N
    run(c.cmd_profile(N(message=N(text="/profile")), c.ctx()))
    said = texts(c)[-1]
    assert said.startswith("Health & medical") and "42 jaar · man · 184 cm · 78,4 kg" in said
    assert "• hoeveel en hoe goed je slaapt" in said and "• op welke dagen je kunt trainen en hoe lang" in said
    assert '"age":42' in [t for n, t in c.staff.llm.asked if n == "HERE"][-1].replace(" ", "")


def test_a_heart_condition_without_a_doctors_ok_takes_the_hard_sessions_out(c):
    c.store.set("profile", "Health\n- Gebruikt bètablokkers voor hoge bloeddruk\n- Knie soms stijf")
    answer(c, prompts.GAPS_SCHEMA, {"missing": [], "medical_hold": "Gebruikt bètablokkers voor hoge bloeddruk"},
           {"missing": [], "medical_hold": "Heeft een hartinfarct gehad"})
    run(c.staff.refresh_gaps())
    answers(c, [session(day(8), "Blokken", **HARD), session(day(10), "Rustig")])
    p = c.store.plan(run(c.staff.hold_meeting(TODAY, period=(START, END))))
    assert [w["name"] for w in c.store.workouts(p["id"])] == ["Rustige duurloop", "Rustig"]
    assert 'in je profiel staat "Gebruikt bètablokkers' in p["report"]
    # The next check quotes a line that isn't in the profile: then nothing is held back.
    c.store.set("profile", c.store.get("profile") + "\n- Cardioloog geeft akkoord voor intensief trainen")
    run(c.staff.refresh_gaps())
    assert c.staff.medical_hold() == ""


def test_lasting_facts_from_a_check_in(c):
    c.store.set("profile", PROFILE)
    c.iv.acts.append({"id": "x", "type": "Run", "name": "Duurloop", "start_date_local": f"{day(0)}T08:00:00", "moving_time": 3000})
    c.store.add_activity(c.iv.acts[-1], "asked")
    c.staff.write_notes = False
    answer(c, prompts.CHECKIN_SCHEMA, {"reply": "Mooi.", "how_it_went": "goed", "follow_up_question": "", "log": [], "comparison": "",
                                       "profile_note": "Loopt altijd nuchter"})
    run(c.staff.handle_checkin("x", "Ging goed, ik loop altijd nuchter", False))
    assert "- Loopt altijd nuchter (noted" in c.store.get("profile")
    assert "profile_note" not in c.store.activity("x")["checkin_json"]


def test_dates_are_dates():
    assert isinstance(START, date)
