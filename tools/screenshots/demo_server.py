"""Runs the real Coach panel with example data, for the screenshots in the documentation.

    python tools/screenshots/demo_server.py en 8101
    python tools/screenshots/demo_server.py nl 8102

Each Home Assistant "user" (sent as X-Remote-User-Name by shoot.js) is one scene:
  job   the owner: check-ins and chat           anne  a new user: the first-time setup
  plan  going through next week's plan          kid   someone without a coach
The coach messages are made by the app's own code where possible (check-in, plan review, buttons);
what the AI would write is an example text below. Nothing is sent anywhere.
"""

import asyncio
import copy
import os
import sys
import tempfile
import time
from datetime import date, datetime

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "endurance_coach")
sys.path.insert(0, ROOT)
os.environ["COACH_PANEL_OPEN"] = "1"

from aiohttp import web  # noqa: E402

from coach import config, panel  # noqa: E402
from coach.athletes import Hub  # noqa: E402
from coach.bot import CoachBot, NoTelegram  # noqa: E402
from coach.staff import Staff  # noqa: E402

TODAY = date(2026, 12, 1)

TEXT = {
    "en": {
        "language": "English",
        "morning": "Good morning! How do the legs feel after Sunday's long ride? And how did you sleep?",
        "morning_answer": "Legs a bit heavy, but I slept well.",
        "morning_reply": "Good to hear you slept well. Heavy legs after a long ride are normal; today's easy swim "
                         "will help. Enjoy it!",
        "answer": "Went well, the last km was hard. Only a banana before, water during. Left calf a bit tight.",
        "reply": "Nice work: 5:06/km is right in your threshold range 💪 That tight calf: roll it out tonight and "
                 "keep tomorrow easy. I've passed it on to the recovery coach and the run coach.",
        "report": "📋 Review of your week\n\nA solid week: 6 h 40 min, load 412, nicely in line with your plan. "
                  "Your threshold pace improved again (5:06/km on Tuesday). The calf settled after two easy days.\n\n"
                  "Next week: one more step up in volume, with the long run to 1 h 45 min. Then an easier week.",
        "sessions": [("Run", "Easy run", 45, "Recovery after the long ride, keep it relaxed for the calf.",
                      "- 10m Z1 Pace\n- 30m 5:50-6:10/km Pace\n- 5m Z1 Pace"),
                     ("Swim", "Technique swim", 40, "Catch and breathing, easy aerobic.",
                      "- 300m Z1 Pace\n- 8x50m drills 20s rest\n- 1000m Z2 Pace\n- 200m Z1 Pace"),
                     ("Run", "Threshold intervals", 55, "Your key session: 3 x 10 min at threshold.",
                      "- 15m Z1 Pace\n3x\n- 10m 5:00-5:10/km Pace\n- 3m Z1 Pace\n- 10m Z1 Pace"),
                     ("Ride", "Endurance ride", 90, "Aerobic base on the bike.", "- 90m 65-75% Power"),
                     ("Run", "Long run", 105, "Time on your feet towards the half marathon.",
                      "- 105m 5:55-6:15/km Pace")],
        "question": "Can the easy run be 10 minutes shorter? Busy day.",
        "moved": "Of course: 35 minutes, still enough to flush the legs after the long ride.",
    },
    "nl": {
        "language": "Nederlands",
        "morning": "Goedemorgen! Hoe voelen je benen na de lange rit van zondag? En hoe heb je geslapen?",
        "morning_answer": "Benen wat zwaar, maar goed geslapen.",
        "morning_reply": "Fijn dat je goed geslapen hebt. Zware benen na een lange rit zijn normaal; het rustige "
                         "zwemmen van vandaag helpt. Geniet ervan!",
        "answer": "Ging goed, de laatste km was zwaar. Alleen een banaan vooraf, water onderweg. Linkerkuit wat strak.",
        "reply": "Goed gedaan: 5:06/km zit precies in je drempelzone 💪 Die strakke kuit: vanavond even losrollen "
                 "en morgen rustig aan. Ik heb het doorgegeven aan de herstelcoach en de loopcoach.",
        "report": "📋 Terugblik op je week\n\nEen sterke week: 6 u 40 min, belasting 412, mooi volgens plan. Je "
                  "drempeltempo is weer beter (5:06/km op dinsdag). De kuit is na twee rustige dagen hersteld.\n\n"
                  "Volgende week: nog één stap meer volume, met de lange duurloop naar 1 u 45 min. Daarna een "
                  "rustigere week.",
        "sessions": [("Run", "Rustige duurloop", 45, "Herstel na de lange rit, ontspannen voor de kuit.",
                      "- 10m Z1 Pace\n- 30m 5:50-6:10/km Pace\n- 5m Z1 Pace"),
                     ("Swim", "Techniek zwemmen", 40, "Insteek en ademhaling, rustig aeroob.",
                      "- 300m Z1 Pace\n- 8x50m drills 20s rust\n- 1000m Z2 Pace\n- 200m Z1 Pace"),
                     ("Run", "Drempelintervallen", 55, "Je kerntraining: 3 x 10 min op drempel.",
                      "- 15m Z1 Pace\n3x\n- 10m 5:00-5:10/km Pace\n- 3m Z1 Pace\n- 10m Z1 Pace"),
                     ("Ride", "Duurrit", 90, "Aerobe basis op de fiets.", "- 90m 65-75% Power"),
                     ("Run", "Lange duurloop", 105, "Tijd op de benen richting de halve marathon.",
                      "- 105m 5:55-6:15/km Pace")],
        "question": "Kan de rustige duurloop 10 minuten korter? Drukke dag.",
        "moved": "Natuurlijk: 35 minuten, nog steeds genoeg om de benen los te maken na de lange rit.",
    },
}


class DemoHome:
    """Home Assistant as the panel sees it: two phones with the companion app."""
    panel_path = ""

    async def start(self):
        pass

    async def close(self):
        pass

    async def users(self):
        raise RuntimeError("demo")

    async def notify_services(self):
        return ["mobile_app_pixel_8", "mobile_app_iphone_15"]

    async def notify(self, *a):
        pass


def at(hh: int, mm: int, day: date = TODAY) -> float:
    return datetime(day.year, day.month, day.day, hh, mm).timestamp()


def stamp(store, ts: float) -> None:
    """Gives the last message a fixed time, so the screenshots don't show when they were made."""
    store.db.execute("UPDATE conversation SET ts=? WHERE id=(SELECT MAX(id) FROM conversation)", (ts,))
    store.db.commit()


async def owner_scene(coach: CoachBot, t: dict) -> None:
    s = coach.store
    await coach.send(coach.bot, t["morning"]); stamp(s, at(8, 0))
    s.log_message("user", t["morning_answer"]); stamp(s, at(8, 12))
    await coach.send(coach.bot, t["morning_reply"]); stamp(s, at(8, 12))
    a = {"id": "i1", "type": "Run", "name": "Tempo run" if t["language"] == "English" else "Tempoloop",
         "start_date_local": "2026-12-01T18:05:00", "distance": 10200, "moving_time": 3130,
         "average_heartrate": 158, "icu_training_load": 92, "icu_rpe": 7}
    await coach.send(coach.bot, coach.checkin_text(a)); stamp(s, at(19, 14))
    s.log_message("user", t["answer"]); stamp(s, at(19, 31))
    await coach.send(coach.bot, t["reply"] + "\n\n" + coach.t("📝 Saved to your training log.")); stamp(s, at(19, 31))


async def plan_scene(coach: CoachBot, t: dict) -> None:
    s = coach.store
    days = ["2026-12-07", "2026-12-08", "2026-12-10", "2026-12-12", "2026-12-13"]
    workouts = [{"date": d, "sport": sp, "name": n, "duration_minutes": m, "purpose": p, "description": desc}
                for d, (sp, n, m, p, desc) in zip(days, t["sessions"])]
    plan_id = s.create_plan("2026-12-07", "2026-12-13", t["report"], "", "{}", {}, workouts)
    await coach.deliver_plan(coach.bot, plan_id)
    s.db.execute("UPDATE conversation SET ts=?", (at(17, 42, date(2026, 12, 6)),))
    s.db.commit()
    first = s.workouts(plan_id)[0]
    s.log_message("user", t["question"]); stamp(s, at(17, 44, date(2026, 12, 6)))
    s.update_workout(first["id"], duration_min=35, description="- 5m Z1 Pace\n- 25m 5:50-6:10/km Pace\n- 5m Z1 Pace")
    await coach.send(coach.bot, t["moved"]); stamp(s, at(17, 44, date(2026, 12, 6)))
    await coach.present_workout(coach.bot, s.workout(first["id"])); stamp(s, at(17, 44, date(2026, 12, 6)))


async def build(lang: str, data_dir: str) -> Hub:
    t = TEXT[lang]
    # Only what the screenshots need: no jobs, no AI, no Telegram.
    CoachBot.schedule = lambda self: None

    async def nothing(self, *a):
        pass
    CoachBot.seed_log_quietly = nothing
    Staff._refresh_gaps_quietly = nothing
    CoachBot.begin_intake = nothing

    opts = copy.deepcopy(config.DEFAULTS)
    opts["intervals"]["api_key"] = "demo"
    opts["ai"]["api_key"] = "demo"
    opts["coach"]["language"] = t["language"]
    opts["notify"]["service"] = "mobile_app_pixel_8"
    opts["access"].update(owner="job", users=["anne", "plan"])
    hub = Hub(opts, data_dir, DemoHome())
    for key, name in (("plan", "plan"),):
        store = hub.store(key)
        store.set("greeted", True)
        store.set("profile", "demo")
        store.set("settings", config.clean_settings(
            {"intervals": {"api_key": "demo"}, "coach": {"language": t["language"]}}, {})[0])
        hub.remember(key, key, name, name.capitalize())
    owner = hub.store("owner")
    owner.set("greeted", True)
    owner.set("profile", "demo")
    await hub.start()
    await owner_scene(hub.coaches["owner"], t)
    plan = await hub.coach("plan")
    plan.today = plan.staff.today = lambda: date(2026, 12, 6)
    await plan_scene(plan, t)
    for c in hub.coaches.values():
        c.bot = NoTelegram()
    return hub


async def main(lang: str, port: int) -> None:
    hub = await build(lang, tempfile.mkdtemp(prefix=f"coach-demo-{lang}-"))
    runner = web.AppRunner(panel.make_app(hub), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    print(f"demo {lang} on http://127.0.0.1:{port}", flush=True)
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], int(sys.argv[2])))
