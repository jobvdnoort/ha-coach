"""The final check: after the update the coach can say what it misses, and saves what you tell it; a new athlete's
intake stores everything that matters."""

import asyncio
from datetime import date

import pytest

from coach import prompts, staff as staff_module
from test_goals import FakeIntervals
from test_panel import coach  # noqa: F401  (fixture)

TODAY = date(2026, 12, 1)
OLD_PROFILE = ("Goals & races: marathon Rotterdam in April, goal 3:45.\nHistory & level: running 6 years.\n"
               "Availability: 4 days a week.\nHealth & injuries: old knee issue, fine now.")


class ScriptedLLM:
    """Answers like the AI would, and records what the coach was asked."""

    def __init__(self):
        self.calls, self.missing = [], ["parq", "medication", "sleep", "equipment"]

    async def json(self, system, messages, schema, **kw):
        self.calls.append(("json", system, messages[-1]["content"], schema))
        if schema is prompts.GAPS_SCHEMA:
            return {"missing": list(self.missing)}
        if schema is prompts.CHAT_SCHEMA:
            text = messages[-1]["content"]
            if "mis je" in text.lower():
                return {"reply": "Ik mis nog een paar dingen: de 7 gezondheidsvragen, ...", "change_request": "",
                        "team_note": "", "profile_note": "", "goal_progress": [], "new_goal": "",
                        "asked_about": "parq"}
            return {"reply": "Dank je, genoteerd!", "change_request": "", "team_note": "", "goal_progress": [],
                    "new_goal": "", "asked_about": "",
                    "profile_note": "PAR-Q: all no. No medication. Sleeps about 7 h, well. Trains outdoors and at a "
                                    "gym with a treadmill."}
        if schema is prompts.INTAKE_SCHEMA:
            return {"reply": "Dank je! De staf gaat aan de slag.", "done": True,
                    "profile": "Health & medical: PAR-Q all no; no medication; knee surgery 2019, fine now.\n"
                               "Goals & motivation: lose 4 kg and get fitter, for more energy with the kids.",
                    "fixed_sessions": [{"weekday": "fri", "sport": "Run", "name": "Social run", "duration_minutes": 35,
                                        "description": "- 35m 6:15/km Pace", "notes": ""}],
                    "races": [{"date": "2027-04-11", "name": "Rotterdam marathon", "sport": "Run",
                               "distance_km": 42.2, "priority": "A", "goal": "3:45", "notes": ""}],
                    "goals": [{"kind": "weight", "title": "4 kilo afvallen", "target": "Van 83 naar 79 kg",
                               "target_date": "2027-04-01", "why": "meer energie", "start_test": "",
                               "measure": "gewicht (kg)", "start_value": "83.2 kg", "target_value": "79 kg",
                               "start_date": "2026-12-01", "realistic": "Veilig tempo.", "smart_missing": [],
                               "proposal": None}]}
        if schema is prompts.PROFILE_TIDY_SCHEMA:
            return {"profile": self.tidy(messages[-1]["content"], "\n\nLogbook"), "removed": [], "question": ""}
        raise AssertionError(schema)

    def tidy(self, task, end):
        profile = task.split("Current profile:\n", 1)[1].split(end, 1)[0]
        notes = [line for line in profile.splitlines() if "(noted" in line]
        tidy = [line for line in profile.splitlines() if "(noted" not in line]
        tidy.insert(0, "Health & medical: " + " ".join(n.split("- ", 1)[1].split(" (noted")[0] for n in notes))
        self.missing = ["equipment"] if "gym" not in profile else []
        return "\n".join(tidy)

    async def text(self, system, messages, **kw):
        task = messages[-1]["content"]
        self.calls.append(("text", system, task, None))
        return self.tidy(task, "\n\nNew information")


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def c(coach, monkeypatch):  # noqa: F811
    coach.iv = coach.staff.iv = FakeIntervals()
    coach.today = coach.staff.today = lambda: TODAY
    coach.staff.llm = ScriptedLLM()
    coach.staff.chat = staff_module.Staff.chat.__get__(coach.staff)

    async def pack(*a, **k):
        return {"today": TODAY.isoformat()}
    monkeypatch.setattr(staff_module, "build_pack", pack)
    return coach


def test_existing_athlete_after_update(c):
    c.store.set("profile", OLD_PROFILE)

    async def conversation():
        await c.panel_text("Je bent geüpdatet. Mis je nog informatie over mij?")
        await c.panel_text("PAR-Q allemaal nee, geen medicijnen, ik slaap 7 uur goed. Ik train buiten en in de sportschool.")
    run(conversation())
    # the notes are saved at once; tidying them under their heading waits for the morning round (saves a rewrite)
    assert "(noted" in c.store.get("profile") and c.store.get("profile_review_due")
    run(c.staff.review_profile(TODAY, force=False))
    run(c.staff.refresh_gaps())
    llm = c.staff.llm
    chat_system = next(call[1] for call in llm.calls if call[3] is prompts.CHAT_SCHEMA)
    # 1. the coach knew what's missing (checked before answering, not afterwards)
    assert llm.calls[0][3] is prompts.GAPS_SCHEMA
    assert "parq: the PAR-Q" in chat_system and "medication:" in chat_system
    assert "If the athlete asks what you still want to know" in chat_system
    assert "chest pain" in chat_system  # it has the 7 questions to ask
    # 2. the answers end up in the profile, under the right heading, nothing lost
    profile = c.store.get("profile")
    assert profile.startswith("Health & medical: PAR-Q: all no. No medication. Sleeps about 7 h")
    assert "marathon Rotterdam" in profile and "(noted" not in profile
    # 3. what's missing is checked again
    assert c.staff.profile_gaps() == []


def test_tidy_never_loses_the_profile(c):
    c.store.set("profile", OLD_PROFILE + "\n- No medication. (noted 2026-12-01)")

    async def short(*a, **k):
        return {"profile": "Health: ok", "removed": [], "question": ""}
    c.staff.llm.json = short
    run(c.staff._tidy_profile())
    assert c.store.get("profile").endswith("- No medication. (noted 2026-12-01)")


def test_every_earlier_profile_version_is_kept(c):
    """1.4: tidying may now remove what is over, but the old version is kept: nothing is ever lost."""
    c.store.set("profile", OLD_PROFILE)
    c.store.set_profile(OLD_PROFILE + "\nHealth: flu for three days, keep an eye on it.", "chat")
    tidy = OLD_PROFILE + "\nHealth: no current complaints."

    async def answer(system, messages, schema, **k):
        assert "Logbook (active and resolved)" in messages[-1]["content"]
        return {"profile": tidy, "removed": ["flu (over, see the logbook)"], "question": "Do you travel a lot?"}
    c.staff.llm.json = answer
    removed = run(c.staff.review_profile(TODAY))
    assert removed == ["flu (over, see the logbook)"]
    assert c.store.get("profile") == tidy
    history = c.store.get("profile_history")
    assert [h["profile"] for h in history] == [OLD_PROFILE, OLD_PROFILE + "\nHealth: flu for three days, keep an eye on it."]
    assert "flu" in history[-1]["reason"]
    assert c.store.get("profile_question") == "Do you travel a lot?"
    # the same question isn't asked twice
    c.store.delete("profile_question")
    run(c.staff.review_profile(TODAY))
    assert c.store.get("profile_question") is None


def test_new_athlete_intake_stores_everything(c):
    c.store.set("intake_active", True)
    run(c.panel_text("Mijn knie is in 2019 geopereerd, nu prima. Verder alle PAR-Q vragen nee."))
    store, staff = c.store, c.staff
    assert "PAR-Q all no" in store.get("profile") and "knee surgery" in store.get("profile")
    assert [f["name"] for f in staff.fixed_sessions()] == ["Social run"]
    assert [r["name"] for r in staff.races()] == ["Rotterdam marathon"]
    goal = staff.active_goals()[0]
    assert goal["title"] == "4 kilo afvallen" and goal["smart_ok"] and goal["start"]["metrics"]["weight_kg"] == 83.2
    assert not staff.intake_active()
    # every coach sees it: profile, races and goals are in the shared context
    context = staff.system()
    assert "PAR-Q all no" in context and "Rotterdam marathon" in context and "4 kilo afvallen" in context
