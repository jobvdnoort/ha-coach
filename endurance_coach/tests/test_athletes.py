"""Several athletes in one add-on (1.1): who sees what, settings per athlete, nothing of the owner gets lost."""

import asyncio
import copy
import json
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
import yaml
from aiohttp.test_utils import TestClient, TestServer

from coach import config, panel
from coach.athletes import OWNER, Hub
from coach.bot import CoachBot
from coach.schedule import next_run
from coach.staff import Staff
from coach.storage import Store
from test_config import ADDON, check

JOB = {"X-Remote-User-Id": "aaaa1111", "X-Remote-User-Name": "job", "X-Remote-User-Display-Name": "Job"}
ANNE = {"X-Remote-User-Id": "bbbb2222", "X-Remote-User-Name": "anne", "X-Remote-User-Display-Name": "Anne"}
KID = {"X-Remote-User-Id": "cccc3333", "X-Remote-User-Name": "kid", "X-Remote-User-Display-Name": "Kid"}


def owner_options(**access):
    o = copy.deepcopy(config.DEFAULTS)
    o["intervals"]["api_key"] = "iv-owner"
    o["ai"]["api_key"] = "sk-shared"
    o["telegram"].update(bot_token="", chat_id=0)
    o["access"].update(access)
    return o


class FakeSupervisor:
    def __init__(self):
        self.saved = None

    def save_options(self, options):
        check(ADDON["schema"], options)  # the Supervisor rejects invalid options
        self.saved = copy.deepcopy(options)


class FakeHome:
    def __init__(self):
        self.sent = []

    async def notify(self, service, title, message):
        self.sent.append((service, title, message))

    async def notify_services(self):
        return ["mobile_app_pixel", "family_group"]

    async def start(self):
        pass

    async def close(self):
        pass

    async def users(self):
        raise RuntimeError("no websocket in tests")


@pytest.fixture(autouse=True)
def quiet_coaches(monkeypatch):
    """No jobs, no AI calls: only what the hub and the panel do."""
    async def no_intake(self, bot):
        self.store.log_message("coach", "intake starts")
    monkeypatch.setattr(CoachBot, "begin_intake", no_intake)
    monkeypatch.setattr(CoachBot, "schedule", lambda self: None)

    async def nothing(self):
        pass
    monkeypatch.setattr(CoachBot, "seed_log_quietly", nothing)
    monkeypatch.setattr(Staff, "_refresh_gaps_quietly", nothing)
    monkeypatch.setenv("COACH_PANEL_OPEN", "1")


@pytest.fixture
def existing(tmp_path):
    """The owner's data as version 1.0 left it in /data."""
    store = Store(str(tmp_path))
    store.set("greeted", True)
    store.set("profile", "Marathon in April")
    store.log_message("coach", "How did your long run go?")
    store.log_message("user", "Great, a bit tired")
    store.db.close()
    return tmp_path


def run(coro):
    return asyncio.run(coro)


async def started(hub):
    await hub.start()
    return hub


# ---------------------------------------------------------------- who is who
def test_identify_by_configured_names(tmp_path):
    hub = Hub(owner_options(owner="Job", users=["anne"]), str(tmp_path))
    assert hub.identify("aaaa1111", "job", "Job") == OWNER
    assert hub.identify("bbbb2222", "anne", "Anne") == "bbbb2222"
    assert hub.identify("bbbb2222", "anne.v", "Anne") == "bbbb2222"  # display name works too
    assert hub.identify("cccc3333", "kid", "Kid") is None
    assert hub.identify("", "", "") is None  # no user info while others have a coach: nobody


def test_without_users_everything_stays_as_before(tmp_path):
    hub = Hub(owner_options(), str(tmp_path))
    assert hub.identify("", "", "") == OWNER


def test_existing_coach_goes_to_the_home_assistant_owner(tmp_path):
    hub = Hub(owner_options(users=["anne"]), str(tmp_path))
    hub.ha_owner_id = "aaaa1111"
    assert hub.identify("cccc3333", "kid", "Kid") is None  # an administrator who isn't the owner
    assert hub.identify("bbbb2222", "anne", "Anne") == "bbbb2222"
    assert hub.identify("aaaa1111", "job", "Job") == OWNER
    # remembered, also after a restart and when the user list can't be read anymore
    hub2 = Hub(owner_options(users=["anne"]), str(tmp_path))
    assert hub2.identify("aaaa1111", "job", "Job") == OWNER
    assert hub2.identify("cccc3333", "kid", "Kid") is None


def test_first_visitor_claims_when_owner_unknown(tmp_path):
    hub = Hub(owner_options(users=["anne"]), str(tmp_path))
    assert hub.identify("bbbb2222", "anne", "Anne") == "bbbb2222"  # a listed user never claims the owner's coach
    assert hub.identify("aaaa1111", "job", "Job") == OWNER
    assert hub.identify("cccc3333", "kid", "Kid") is None


def test_configured_owner_wins_over_earlier_claim(tmp_path):
    hub = Hub(owner_options(users=["anne"]), str(tmp_path))
    assert hub.identify("cccc3333", "kid", "Kid") == OWNER  # wrong person first
    hub.options["access"]["owner"] = "job"
    assert hub.identify("cccc3333", "kid", "Kid") is None
    assert hub.identify("aaaa1111", "job", "Job") == OWNER


# ---------------------------------------------------------------- nothing of the owner gets lost
def test_owner_keeps_conversation_and_data(existing):
    hub = run(started(Hub(owner_options(owner="job", users=["anne"]), str(existing))))

    async def go():
        async with TestClient(TestServer(panel.make_app(hub))) as client:
            mine = await (await client.get("/api/messages?rev=0", headers=JOB)).json()
            hers = await (await client.get("/api/messages?rev=0", headers=ANNE)).json()
            kid = await client.get("/api/messages?rev=0", headers=KID)
            return mine, hers, kid.status, await kid.json()
    mine, hers, kid_status, kid = run(go())
    assert [m["text"] for m in mine["messages"]] == ["How did your long run go?", "Great, a bit tired"]
    assert mine["owner"] and mine["missing"] == [] and mine["ready"]
    assert hub.store(OWNER).get("profile") == "Marathon in April"
    assert (existing / "coach.db").exists()  # the owner's database stays where it was
    # Anne starts empty, in her own folder; she can't use the coach before her settings are in
    assert hers["messages"] == [] and not hers["owner"] and hers["missing"] == ["intervals"]
    assert (existing / "athletes" / "bbbb2222" / "coach.db").exists()
    assert json.loads((existing / "athletes" / "bbbb2222" / "athlete.json").read_text())["username"] == "anne"
    assert kid_status == 403 and kid == {"error": "no_access", "user": "Kid"}
    assert hub.coaches[OWNER].store.get("greeted") is True  # no second greeting for the owner


def test_partner_sets_up_her_own_coach(existing):
    hub = run(started(Hub(owner_options(owner="job", users=["anne"]), str(existing))))

    async def go():
        async with TestClient(TestServer(panel.make_app(hub))) as client:
            # with the shared AI key the head coach already talks (the intake); the rest waits for intervals.icu
            assert (await client.post("/api/send", json={"text": "/plan"}, headers=ANNE)).status == 200
            await asyncio.sleep(0.1)
            settings = {"intervals": {"api_key": "iv-anne", "athlete_id": "i42"}, "coach": {"language": "Nederlands"},
                        "team": ["run", "nutrition", "mental"], "meeting_days": ["sun"],
                        "notify": {"service": "mobile_app_pixel"}, "ai": {"own": False}}
            r = await client.post("/api/settings", json={"settings": settings}, headers=ANNE)
            assert r.status == 200 and (await r.json()) == {"ok": True, "missing": []}
            got = await (await client.get("/api/settings", headers=ANNE)).json()
            msgs = await (await client.get("/api/messages?rev=0", headers=ANNE)).json()
            mine = await (await client.get("/api/messages?rev=0", headers=JOB)).json()
            return got, msgs, mine
    got, msgs, mine = run(go())
    anne = hub.coaches["bbbb2222"]
    assert anne.cfg.intervals_api_key == "iv-anne" and anne.cfg.intervals_athlete_id == "i42"
    assert anne.cfg.ai_api_key == "sk-shared" and anne.cfg.team == ["nutrition", "run", "mental"]
    assert anne.cfg.language == "Nederlands" and anne.cfg.meeting_days == ["sun"]
    assert anne.cfg.notify_service == "mobile_app_pixel" and anne.cfg.telegram_bot_token == ""
    # her settings are in her own database, never in the add-on options
    assert hub.store("bbbb2222").get("settings")["intervals"]["api_key"] == "iv-anne"
    assert hub.options["intervals"]["api_key"] == "iv-owner"
    # the browser never gets keys back
    assert got["settings"]["intervals"] == {"api_key": "", "api_key_set": True, "athlete_id": "i42", "write_notes": True}
    assert got["shared_ai"] and not got["owner"] and got["lang"] == "nl" and got["telegram"] == "off"
    assert "sk-shared" not in json.dumps(got) and "iv-anne" not in json.dumps(got)
    # her coach starts the intake in her conversation only, and asks for intervals.icu for the rest
    texts = [m["text"] for m in msgs["messages"]]
    assert texts[0] == "intake starts" and texts[1] == "/plan"
    assert "intervals.icu" in texts[2] and "Settings" in texts[2]
    assert len(mine["messages"]) == 2


def test_partner_cannot_press_owners_buttons(existing):
    hub = run(started(Hub(owner_options(owner="job", users=["anne"]), str(existing))))
    hub.store("bbbb2222").set("settings", config.clean_settings({"intervals": {"api_key": "x"}}, {})[0])
    run(hub.restart("bbbb2222"))
    owner_msg = hub.store(OWNER).messages_since(0)[0]
    hub.store(OWNER).set_message_buttons(owner_msg["id"], buttons=[[{"text": "Discard", "data": "d:1"}]])
    run(hub.coaches["bbbb2222"].panel_button(owner_msg["id"], "d:1"))
    assert hub.store(OWNER).messages_since(0)[0]["buttons"] == [[{"text": "Discard", "data": "d:1"}]]


def test_own_or_shared_ai_key(tmp_path):
    shared = owner_options(users=["anne"])
    settings, _ = config.clean_settings({"intervals": {"api_key": "iv"}}, {})
    assert config.from_options(config.for_athlete(shared, settings)).ai_api_key == "sk-shared"
    own, errors = config.clean_settings({"ai": {"own": True, "provider": "mistral", "api_key": "m-key",
                                                "level": "cheaper"}}, settings)
    cfg = config.from_options(config.for_athlete(shared, own))
    assert not errors and cfg.ai_provider == "mistral" and cfg.ai_api_key == "m-key"
    assert cfg.model == config.PROVIDERS["mistral"]["models"]["cheaper"][0]
    # saving again without typing the key keeps it
    again, _ = config.clean_settings({"ai": {"own": True, "api_key": ""}, "intervals": {"api_key": ""}}, own)
    assert again["ai"]["api_key"] == "m-key" and again["intervals"]["api_key"] == "iv"
    # the owner doesn't share: only an own key works
    shared["access"]["share_ai_key"] = False
    assert config.missing_settings(config.from_options(config.for_athlete(shared, settings))) == ["ai"]


def test_settings_are_checked(tmp_path):
    _, errors = config.clean_settings({"planning": {"meeting_time": "25:00", "poll_minutes": 1},
                                       "targets": {"run": "power zone"}, "coach": {"language": "Klingon"}}, {})
    assert set(errors) == {"planning.meeting_time", "planning.poll_minutes", "targets.run", "coach.language"}


def test_owner_settings_go_to_the_configuration_tab(existing):
    sup = FakeSupervisor()
    hub = run(started(Hub(owner_options(owner="job"), str(existing), supervisor=sup)))
    errors = run(hub.save_settings(OWNER, {"team": ["run", "strength"], "planning": {"morning_time": "07:15"},
                                           "intervals": {"api_key": ""},
                                           "ai": {"own": True, "api_key": "sneaky"}}))
    assert errors == []
    assert sup.saved["team"] == ["run", "strength"] and sup.saved["planning"]["morning_time"] == "07:15"
    assert sup.saved["intervals"]["api_key"] == "iv-owner"  # empty = keep
    assert sup.saved["ai"]["api_key"] == "sk-shared" and sup.saved["access"]["owner"] == "job"
    assert hub.coaches[OWNER].cfg.team == ["run", "strength"]
    assert hub.store(OWNER).get("profile") == "Marathon in April"


def test_one_telegram_bot_per_athlete(existing):
    opts = owner_options(owner="job", users=["anne"])
    opts["telegram"] = {"bot_token": "123:owner", "chat_id": 0}
    hub = Hub(opts, str(existing))
    hub.coaches[OWNER] = CoachBot(hub.cfg(OWNER), hub.store(OWNER))
    hub.meta["bbbb2222"] = {"username": "anne"}
    assert run(hub.save_settings("bbbb2222", {"telegram": {"bot_token": "123:owner"}})) == ["telegram.in_use"]


def test_removed_user_is_paused_but_keeps_data(existing):
    hub = run(started(Hub(owner_options(owner="job", users=["anne"]), str(existing))))
    hub.remember("bbbb2222", "bbbb2222", "anne", "Anne")
    hub.store("bbbb2222").log_message("coach", "hello Anne")
    run(hub.stop())
    later = run(started(Hub(owner_options(owner="job", users=[]), str(existing))))
    assert "bbbb2222" not in later.coaches
    assert later.identify("bbbb2222", "anne", "Anne") is None
    assert later.store("bbbb2222").messages_since(0)[0]["text"] == "hello Anne"


# ---------------------------------------------------------------- without Telegram, notifications
def coach_without_telegram(tmp_path, home=None, service="mobile_app_pixel"):
    opts = owner_options()
    opts["notify"]["service"] = service
    return CoachBot(config.from_options(opts), Store(str(tmp_path)), home)


def test_coach_works_without_telegram(tmp_path):
    c = coach_without_telegram(tmp_path)
    assert c.build() is None and not c.telegram_on
    run(c.send(c.bot, "Hello"))
    assert c.store.messages_since(0)[0]["text"] == "Hello"
    assert c.panel_state()["ready"]


def test_notifications_only_when_away(tmp_path):
    home = FakeHome()
    c = coach_without_telegram(tmp_path, home)

    async def go():
        await c.send(c.bot, "How did your run go?\nTell me!")
        await c.send(c.bot, "second message right after")  # not one notification per message
        await asyncio.sleep(0)
        c.last_notified = 0
        c.last_active = time.time()  # chatting right now
        await c.send(c.bot, "reply")
        c.last_active, c.last_viewed = 0, time.time()  # looking at the panel
        await c.send(c.bot, "reply")
        await asyncio.sleep(0)
    run(go())
    assert home.sent == [("mobile_app_pixel", "🏃 Your coach", "How did your run go? Tell me!")]


def test_no_notification_service_no_notifications(tmp_path):
    home = FakeHome()
    c = coach_without_telegram(tmp_path, home, service="")
    run(c.send(c.bot, "hi"))
    assert home.sent == []


def test_devices_and_test_notification(existing):
    home = FakeHome()
    hub = run(started(Hub(owner_options(owner="job"), str(existing), home=home)))

    async def go():
        async with TestClient(TestServer(panel.make_app(hub))) as client:
            devices = await (await client.get("/api/devices", headers=JOB)).json()
            ok = await (await client.post("/api/test-notify", json={"service": "notify.mobile_app_pixel"},
                                          headers=JOB)).json()
            return devices, ok
    devices, ok = run(go())
    assert devices == {"devices": ["mobile_app_pixel", "family_group"], "available": True}
    assert ok == {"ok": True} and home.sent[0][0] == "mobile_app_pixel"


# ---------------------------------------------------------------- the coach's own clock
def test_next_run_daily_and_weekdays():
    tz = ZoneInfo("Europe/Amsterdam")
    now = datetime(2026, 12, 1, 9, 0, tzinfo=tz)  # a Tuesday
    assert next_run(now, "08:00") == datetime(2026, 12, 2, 8, 0, tzinfo=tz)
    assert next_run(now, "19:00") == datetime(2026, 12, 1, 19, 0, tzinfo=tz)
    assert next_run(now, "08:00", (0, 3)) == datetime(2026, 12, 3, 8, 0, tzinfo=tz)  # Mon, Thu → Thursday
    assert next_run(now, "09:00", (1,)) == datetime(2026, 12, 8, 9, 0, tzinfo=tz)  # not right now: next week


def test_next_run_across_daylight_saving():
    tz = ZoneInfo("Europe/Amsterdam")
    now = datetime(2027, 3, 27, 20, 0, tzinfo=tz)  # the night the clocks go forward
    nxt = next_run(now, "08:00")
    assert nxt == datetime(2027, 3, 28, 8, 0, tzinfo=tz)
    assert nxt.timestamp() - now.timestamp() == 11 * 3600


def test_addon_config_lets_everyone_open_the_panel():
    addon = yaml.safe_load((panel.PAGE.parents[1] / "config.yaml").read_text(encoding="utf-8"))
    assert addon["panel_admin"] is False and addon["homeassistant_api"] is True
