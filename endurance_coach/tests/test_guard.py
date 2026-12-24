"""1.8: the safety limits. Whatever the AI plans, what goes into the calendar stays within fixed limits."""

from datetime import date, timedelta

import pytest

from coach import prompts
from coach.guard import Facts, Guard, described_minutes, match_duration, shorten, steps
from coach.staff import Staff
from test_coach_plans import TODAY, change, day, new_coach, run, session, with_plan

MONDAY = TODAY - timedelta(days=TODAY.weekday())


def easy(s, minutes):
    return {**s, "name": "Rustig", "duration_minutes": minutes, "description": f"- {minutes}m Z2 Pace", "hard": False}


def history(weeks=8, runs=(50, 50, 80), kind="Run", until=TODAY, **kw):
    """The same training every week: on Monday, Wednesday and Saturday."""
    out = []
    for w in range(weeks):
        for offset, minutes in zip((0, 2, 5), runs):
            d = MONDAY - timedelta(days=7 * w) + timedelta(days=offset)
            if d < until:
                out.append({"id": f"{kind}{w}{offset}", "type": kind, "start_date_local": f"{d}T08:00:00",
                            "moving_time": minutes * 60, "distance": minutes * 170, **kw})
    return out


def facts(weeks=8, runs=(50, 50, 80), **kw):
    done = [{"date": a["start_date_local"][:10], "group": "run", "minutes": a["moving_time"] / 60, "hard": False}
            for a in history(weeks, runs)]
    return Facts(TODAY, done, True, {"run": 1000 / 300}, 250, **kw)


def plan(*items):
    return [{**session(day(n), name, sport, minutes, **{"description": f"- {minutes}m Z2", **kw}), "locked": kw.get("fixed", False)} for n, name, sport, minutes, kw in items]


def kinds(f, sessions):
    return [p.kind for p in Guard(f).problems(sessions)]


# --- reading a workout ---------------------------------------------------------------------------
@pytest.mark.parametrize("text, minutes", [
    ("- 45m Z2 Pace", 45), ("- 1h20m 60-70%", 80), ("- 90min Z2 HR", 90), ("Warmup\n- 15m 55%\n\nMain Set 4x\n- 8m 90-95%\n- 4m 55%\n\n"
                                                                       "Cooldown\n- 10m 50%", 73),
    ("- 10km 6:00/km Pace", 60), ("Kern 3x\n- 2km 5:00-5:00/km Pace\n- 2m Z1 Pace", 36), ("- 400mtr Z2 Pace", None),
    ("Kern 8x\n- 30s Z5\n- 90s Z1", 16), ("- 6x 3m 95%", 18), ("gewoon lekker lopen", None), ("", None)])
def test_how_long_a_workout_takes(text, minutes):
    assert described_minutes(text, "run") == minutes


def test_the_minutes_follow_the_steps_on_the_watch():
    ws = Staff._clean_workouts([session(day(1), "Lang", minutes=60, description="- 100m Z2 Pace")], TODAY, TODAY + timedelta(days=9))
    assert ws[0]["duration_minutes"] == 100
    swim = match_duration(session(day(1), "Zwem", "Swim", 40, description="- 300m Z1 Pace\n\nKern 4x\n- 200m Z3 Pace\n- 30s rust"))
    assert "- 300mtr Z1" in swim["description"] and "- 200mtr Z3" in swim["description"] and "- 30s rust" in swim["description"]
    odd = match_duration(session(day(1), "Raar", minutes=30, description="- 9h Z2"))
    assert odd["duration_minutes"] == 30


@pytest.mark.parametrize("name, text, hard", [
    ("Duurloop", "- 60m Z2 Pace", False), ("Versnellingen", "- 40m Z2 Pace\n\nKern 6x\n- 20s Z5 Pace\n- 1m Z1 Pace", False),
    ("Blokken", "- 10m Z1 Pace\n\nKern 4x\n- 5m Z4 Pace\n- 2m Z1 Pace", True), ("Drempelloop", "- 40m 5:00-5:10/km Pace", True),
    ("Duurloop", "- 60m 6:00-6:20/km Pace", False), ("Tempoloop", "- lekker doorlopen", True), ("Rustig", "- 50m rustig", False),
    ("Tempo", "- 40m Z2 Pace", False)])
def test_what_counts_as_hard(name, text, hard):
    assert Guard(facts()).is_hard(session(day(1), name, description=text)) is hard


# --- the limits ------------------------------------------------------------------------------------
def test_a_sensible_plan_passes():
    f = facts()  # 3 hours a week
    assert kinds(f, plan((6, "Rustig", "Run", 55, {}), (8, "Blokken", "Run", 50, {"description": "Kern 4x\n- 5m Z4\n- 2m Z1"}),
                         (11, "Lang", "Run", 88, {}))) == []


def test_a_week_that_is_too_much_gets_smaller():
    f = facts()
    heavy = plan((6, "Rustig", "Run", 80, {}), (7, "Extra", "Run", 60, {"optional": True}), (8, "Rustig 2", "Run", 80, {}),
                 (11, "Lang", "Run", 90, {}), (10, "Fiets", "Ride", 90, {}))
    assert "run_week" in kinds(f, heavy) and "week" in kinds(f, heavy)
    fixed, found = Guard(f).repair(heavy, easy)
    total = sum(s["duration_minutes"] for s in fixed)
    assert "Extra" not in [s["name"] for s in fixed] and total <= 252 + 10
    assert all(s["description"] == f"- {s['duration_minutes']}m Z2" for s in fixed)
    assert {p.kind for p in found} == {"run_week", "week"}


def test_growth_is_judged_week_after_week():
    """Every week 10% more is fine, 25% more isn't, and a too heavy week isn't the new normal."""
    f = facts(runs=(80, 80, 140))  # 5 hours
    def block(step, light=9):
        rest = plan((1, "Deze week", "Ride", 80, {"fixed": True}), (4, "Deze week 2", "Ride", 140, {"fixed": True}))
        return rest + [s for w in range(4) for s in plan(*[(6 + 7 * w + d, f"L{w}{d}", "Ride", round(100 * step ** (w + 1) * (
            0.6 if w == light else 1)), {}) for d in (0, 2, 4)])]
    f.done = [{**x, "group": "bike"} for x in f.done]
    assert "week" not in kinds(f, block(1.08))
    weeks = [p.day for p in Guard(f).problems(block(1.25)) if p.kind == "week"]
    assert len(weeks) == 4
    # Weeks without a lighter one: the first one of the plan has to be it (after eight the same).
    assert "light" in kinds(f, block(1.0)) and "light" not in kinds(f, block(1.0, light=0))


def test_the_longest_session_grows_in_steps():
    f = facts()  # longest 80
    long = plan((4, "Lang", "Run", 150, {"description": "- 10m Z1 Pace\n- 140m Z2 Pace"}))
    p = next(p for p in Guard(f).problems(long) if p.kind == "long")
    assert (p.limit, p.usual) == (95, 80)
    fixed, _ = Guard(f).repair(long, easy)
    assert fixed[0]["duration_minutes"] <= 95 and fixed[0]["description"].startswith("- 10m Z1 Pace\n- ")
    assert described_minutes(fixed[0]["description"], "run") == pytest.approx(fixed[0]["duration_minutes"], abs=2)


def test_no_hard_days_in_a_row():
    f, blocks = facts(), {"description": "Kern 4x\n- 5m Z4 Pace\n- 2m Z1 Pace"}
    two = plan((2, "A", "Run", 40, blocks), (3, "B", "Ride", 40, {"description": "- 40m 95%"}), (5, "C", "Run", 40, blocks))
    fixed, found = Guard(f).repair(two, easy)
    assert [s["name"] for s in fixed] == ["A", "Rustig", "C"] and [p.kind for p in found] == ["hard"]
    # What can't change stays: then the other day gives way. Swimming doesn't count, a race does.
    two[1]["locked"] = True
    assert [s["name"] for s in Guard(f).repair(two, easy)[0]] == ["Rustig", "B", "C"]
    swim = plan((2, "A", "Run", 40, blocks), (3, "B", "Swim", 40, {"description": "Kern 8x\n- 2m Z5 Pace"}))
    assert kinds(f, swim) == []
    f.races = {day(6)}
    assert kinds(f, plan((5, "C", "Run", 40, blocks))) == ["hard"]


def test_a_race_is_not_made_shorter_and_doesnt_push_the_rest_out():
    """The race itself doesn't belong in the plan, but an AI may put it there anyway."""
    f = facts(races={day(11)})
    ws = plan((7, "Rustig", "Run", 45, {}), (9, "Los", "Run", 30, {}), (11, "Marathon", "Run", 240, {}))
    fixed, found = Guard(f).repair(ws, easy)
    assert fixed == ws and found == []
    # A marathon run two weeks ago isn't the longest training to build on.
    f = facts(races={day(-14)})
    f.done.append({"date": day(-14), "group": "run", "minutes": 230, "hard": True})
    assert next(p.limit for p in Guard(f).problems(plan((4, "Lang", "Run", 180, {}))) if p.kind == "long") == 95


def test_a_lighter_week_that_is_due_is_known_beforehand(c):
    c.iv.acts = history(runs=(80, 80, 140))
    run(c.iv.create_event({"category": "WORKOUT", "type": "Run", "name": "Eigen loop", "start_date_local": f"{day(3)}T00:00:00",
                           "moving_time": 13500}))
    text = run(c.staff.limits_text(run(c.staff.safety_facts(TODAY)), date.fromisoformat(day(6))))
    assert "The week of 2026-12-28 has to be that lighter week: at most 4." in text


def test_ill_and_just_better():
    f = facts(ill_until=day(2), easy_until=day(5))
    ws = plan((1, "Rustig", "Run", 40, {}), (3, "Blokken", "Run", 50, {"description": "Kern 4x\n- 6m Z4 Pace\n- 2m Z1 Pace"}),
              (4, "Lang", "Run", 80, {}), (6, "Weer gewoon", "Run", 60, {}))
    fixed, found = Guard(f).repair(ws, easy)
    assert [(s["date"], s["duration_minutes"]) for s in fixed] == [(day(3), 50), (day(4), 60), (day(6), 60)]
    assert not any(Guard(f).is_hard(s) for s in fixed)


def test_without_visible_history_only_the_outer_limits():
    f = Facts(TODAY)
    assert kinds(f, plan((2, "Lang", "Run", 150, {}), (4, "Lang", "Run", 150, {}))) == []
    assert kinds(f, plan((2, "Lang", "Run", 400, {}))) == ["long"]


def test_a_shorter_session_keeps_its_shape():
    s = session(day(1), "Blokken", minutes=73, description="Warmup\n- 15m 55-65%\n\nMain Set 4x\n- 8m 90-95%\n- 4m 55%\n\nCooldown\n- 10m 50%",
                sport="Ride")
    out = shorten(s, 45, easy, True)
    assert "Main Set" in out["description"] and "90-95%" in out["description"] and out["duration_minutes"] == 45
    assert described_minutes(out["description"], "bike") == pytest.approx(45, abs=6)
    km = shorten(session(day(1), "Duurloop", minutes=120, description="- 20km 6:00-6:00/km Pace"), 60, easy, False)
    assert km["description"] == "- 10km 6:00-6:00/km Pace"
    assert steps("- 2,5km 6:00/km", "run")[0].seconds == 900


# --- in the coach -------------------------------------------------------------------------------------
@pytest.fixture
def c(tmp_path):
    c = new_coach(tmp_path)
    c.iv.acts = history()
    return c


def answers(c, *plans):
    """The head coach's plans, one after the other (the last one is repeated)."""
    left, llm = list(plans), c.staff.llm
    old = llm.json

    async def json(system, messages, schema, **kw):
        if schema is prompts.PLAN_SCHEMA:
            content = messages[-1]["content"]
            llm.asked.append(("PLAN_SCHEMA", content if isinstance(content, str) else content[-1]["text"]))
            ws = left.pop(0) if len(left) > 1 else left[0]
            return {"report": f"Verslag {len(llm.tasks('PLAN_SCHEMA'))}.", "week_focus": "f", "memory_notes": "", "workouts": ws}
        return await old(system, messages, schema, **kw)
    llm.json = json


HEAVY = [session(day(n), f"Loop {n}", minutes=110, description="- 110m Z2 Pace") for n in (6, 8, 10, 12)]
FINE = [session(day(n), f"Loop {n}", minutes=50, description="- 50m Z2 Pace") for n in (6, 8, 10)]


def meeting(c):
    pid = run(c.staff.hold_meeting(TODAY, period=(date.fromisoformat(day(6)), date.fromisoformat(day(12)))))
    return c.store.plan(pid), c.store.workouts(pid)


def test_the_head_coach_knows_the_limits_and_gets_one_chance(c):
    answers(c, HEAVY, FINE)
    p, ws = meeting(c)
    first, second = c.staff.llm.tasks("PLAN_SCHEMA")
    assert "Safety limits" in first and "at most 3.5 h" in first and "Longest run: at most 95 min" in first
    assert "doesn't pass" in second and "110 min, at most 95 min" in second and "Running" not in second
    assert [w["duration_min"] for w in ws] == [50, 50, 50] and p["report"] == "Verslag 2."


def test_what_stays_wrong_is_made_right_here_and_told(c):
    answers(c, HEAVY)
    p, ws = meeting(c)
    assert sum(w["duration_min"] for w in ws) <= 207 + 10 and len(ws) == 4
    assert "🛡️ Veiligheidscheck" in p["report"] and "Lopen in de week van ma 28 dec: van 7,3 naar" in p["report"]
    assert all(w["description"] == f"- {w['duration_min']}m Z2 Pace" for w in ws)


def test_a_failing_second_answer_doesnt_stop_the_plan(c):
    answers(c, HEAVY, [])
    p, ws = meeting(c)
    assert len(ws) == 4 and "🛡️" in p["report"] and p["report"].startswith("Verslag 1.")


def test_a_fixed_session_and_the_athletes_own_are_left_alone_but_count(c):
    c.store.set("fixed_sessions", [{"weekday": "fri", "sport": "Run", "name": "Lunchloop", "duration_minutes": 100, "description":
                                    "- 100m Z2 Pace", "notes": ""}])
    run(c.iv.create_event({"category": "WORKOUT", "type": "Run", "name": "Met vrienden", "start_date_local": f"{day(11)}T00:00:00",
                           "moving_time": 6000}))
    answers(c, FINE)
    _, ws = meeting(c)
    assert {w["name"]: w["duration_min"] for w in ws if w["fixed"]} == {"Lunchloop": 100}
    assert sum(w["duration_min"] for w in ws if not w["fixed"]) <= 100  # 50 + 50 (one on Friday gave way) made shorter
    assert c.iv.names() == [f"{day(11)} Met vrienden"]


def test_a_block_has_only_the_wrong_weeks_written_again(c):
    old = c.staff.llm.json

    async def json(system, messages, schema, **kw):
        out = await old(system, messages, schema, **kw)
        if schema is prompts.PLAN_SCHEMA:
            task = messages[-1]["content"][-1]["text"]
            for w in out["workouts"]:
                w["duration_minutes"] = 50 if "didn't pass" in task or "week 2 of" not in task else 170
                w["description"] = f"- {w['duration_minutes']}m Z2 Pace"
        return out
    c.staff.llm.json = json
    pid = run(c.staff.hold_meeting(TODAY, period=(date.fromisoformat(day(6)), date.fromisoformat(day(26)))))
    asked = c.staff.llm.tasks("PLAN_SCHEMA")
    assert len(asked) == 4 and "170 min, at most" in asked[-1] and "Safety limits" in c.staff.llm.tasks("OUTLINE_SCHEMA")[0]
    assert {w["duration_min"] for w in c.store.workouts(pid)} == {50} and "🛡️" not in c.store.plan(pid)["report"]


def test_an_own_change_stays_within_the_limits(c):
    ids = with_plan(c, session(day(1), "Rustig"), session(day(3), "Duurloop", minutes=80))
    c.staff.llm.changes = [change(ids["Duurloop"], "change", duration_minutes=180, description="- 180m Z2 Pace"),
                           change(0, "add", date=day(2), sport="Run", name="Blokken", duration_minutes=40, purpose="p",
                                  description="Kern 4x\n- 6m Z4 Pace\n- 3m Z1 Pace")]
    r = run(c.staff.adapt(TODAY, "Hij gaat harder vooruit"))
    row = c.store.workout(ids["Duurloop"])
    assert row["duration_min"] <= 95 and row["description"] == f"- {row['duration_min']}m Z2 Pace"
    assert "🛡️" in r["note"] and "week van ma 21 dec: van 5,3 naar 3,4 uur" in r["note"]
    assert "🛡️" in c.adjustment(r, False)[0]


def test_what_the_athlete_asks_happens_with_a_warning(c):
    ids = with_plan(c, session(day(1), "Rustig"), session(day(3), "Duurloop", minutes=80))
    c.staff.llm.changes = [change(ids["Duurloop"], "change", duration_minutes=180, description="- 180m Z2 Pace")]
    r = run(c.staff.adapt(TODAY, "Maak er 3 uur van", asked=True))
    assert c.store.workout(ids["Duurloop"])["duration_min"] == 180
    assert "⚠️ Let op: Duurloop duurt 180 minuten, en je langste was de laatste tijd 80" in c.adjustment(r, True)[0]


def test_after_an_illness_nothing_hard_comes_back_too_soon(c):
    with_plan(c)
    c.store.add_log(day(-4), "illness", "active", "Griep", "", "", "chat")
    e = c.store.log_entries()[0]
    c.store.update_log(e["id"], TODAY.isoformat(), resolve=True)
    f = run(c.staff.safety_facts(TODAY))
    assert (f.ill_until, f.easy_until) == ("", day(4)) and "nothing hard" in run(c.staff.limits_text(f, TODAY))


def test_strava_only_sessions_mean_the_history_isnt_complete(c):
    c.iv.hidden = [day(-3)]
    f = run(c.staff.safety_facts(TODAY))
    assert not f.known and "at most 3 a week" in run(c.staff.limits_text(f, TODAY)) and "Longest" not in run(c.staff.limits_text(f, TODAY))


def test_when_everything_fails_there_is_still_a_plan(c):
    async def down(*a, **k):
        raise RuntimeError("down")
    real = c.iv.activities
    c.iv.activities = c.iv.athlete_profile = down
    f = run(c.staff.safety_facts(TODAY))
    c.iv.activities = real
    ws, note, _ = run(c.staff.make_safe(FINE, TODAY, TODAY + timedelta(days=12), TODAY, f))
    assert len(ws) == 3 and note == ""
