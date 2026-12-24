"""The Home Assistant panel: the same conversation as Telegram. Telegram is replaced by a fake bot."""

import asyncio
import json
from types import SimpleNamespace

import pytest
from aiohttp.test_utils import TestClient, TestServer
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from coach import config, panel
from coach.athletes import Hub
from coach.bot import CoachBot
from coach.storage import Store


class FakeTelegram:
    def __init__(self):
        self.sent, self.edits, self.next_id = [], [], 100

    async def send_message(self, chat_id, text, reply_markup=None):
        self.next_id += 1
        self.sent.append((text, reply_markup))
        return SimpleNamespace(message_id=self.next_id)

    async def edit_message_reply_markup(self, chat_id, message_id, reply_markup=None):
        self.edits.append((message_id, reply_markup))

    async def send_chat_action(self, *a):
        pass


@pytest.fixture
def coach(tmp_path, request):
    opts = json.loads(json.dumps(config.DEFAULTS))
    if any(n in request.node.nodeid for n in ("test_goals", "test_smart_goals", "test_logbook", "test_on_call")):
        opts["coach"]["language"] = "Nederlands"
    opts["planning"]["plan_review"] = "session by session"  # how it works when the coach plans: test_coach_plans.py
    opts["intervals"]["api_key"] = opts["ai"]["api_key"] = "k"
    opts["telegram"].update(bot_token="123456:ABCdefGHIjklMNOpqrSTUvwxYZ", chat_id=42)
    c = CoachBot(config.from_options(opts), Store(str(tmp_path)))
    c.build()
    c.bot, c.telegram_on = FakeTelegram(), True
    c.options = opts

    async def chat(text, today):
        return {"reply": f"Coach heard: {text}", "change_request": ""}
    c.staff.chat = chat
    return c


async def settle(c):
    for _ in range(50):
        await asyncio.sleep(0.01)
        if not c.busy:
            return


def run(coro):
    return asyncio.run(coro)


def hub_for(coach, tmp_path=None):
    """A hub with this coach as the owner's."""
    hub = Hub(coach.options, coach.store.db.execute("PRAGMA database_list").fetchone()["file"].rsplit("/", 1)[0])
    hub.coaches["owner"], hub.stores["owner"] = coach, coach.store
    return hub


def test_panel_only_for_home_assistant(coach, monkeypatch):
    monkeypatch.delenv("COACH_PANEL_OPEN", raising=False)

    async def go():
        async with TestClient(TestServer(panel.make_app(hub_for(coach)))) as client:
            assert (await client.get("/")).status == 403
    run(go())


def test_text_from_panel_is_the_same_conversation(coach, monkeypatch):
    monkeypatch.setenv("COACH_PANEL_OPEN", "1")

    async def go():
        async with TestClient(TestServer(panel.make_app(hub_for(coach)))) as client:
            page = await client.get("/")
            assert page.status == 200 and "Endurance Coach" in await page.text()
            assert (await client.post("/api/send", json={"text": "Legs feel heavy"})).status == 200
            await settle(coach)
            data = await (await client.get("/api/messages?rev=0")).json()
            return data
    data = run(go())
    assert [(m["role"], m["text"]) for m in data["messages"]] == [
        ("user", "Legs feel heavy"), ("coach", "Coach heard: Legs feel heavy")]
    # Telegram shows it too: the mirrored message and the coach's reply
    assert coach.bot.sent[0][0].endswith("Legs feel heavy") and coach.bot.sent[1][0].strip() == "Coach heard: Legs feel heavy"
    assert data["typing"] is False and data["ready"] is True


def test_command_from_panel(coach, monkeypatch):
    monkeypatch.setenv("COACH_PANEL_OPEN", "1")
    run(coach.panel_text("/help"))
    msgs = coach.store.messages_since(0)
    assert msgs[0]["text"] == "/help" and "coaching staff" in msgs[1]["text"]
    run(coach.panel_text("/nonsense"))
    assert "don't know that command" in coach.store.messages_since(0)[-1]["text"]


def test_button_from_panel(coach):
    coach.store.db.execute("INSERT INTO plans(id, status, start_date, end_date) VALUES(7, 'draft', '2030-01-01', '2030-01-07')")
    markup = InlineKeyboardMarkup([[InlineKeyboardButton("🗑️ Discard", callback_data="d:7")]])
    run(coach.send(coach.bot, "Your plan", markup))
    msg = coach.store.messages_since(0)[-1]
    assert msg["buttons"] == [[{"text": "🗑️ Discard", "data": "d:7"}]]

    run(coach.panel_button(msg["id"], "d:7"))
    assert coach.store.plan(7)["status"] == "discarded"
    after = {m["id"]: m for m in coach.store.messages_since(0)}
    assert after[msg["id"]]["buttons"] == []  # buttons gone in the panel
    assert coach.bot.edits == [(101, None)]  # and in Telegram
    assert [m["text"] for m in coach.store.messages_since(0)][-2:] == ["🗑️ Discard", "Plan discarded"]
    # A stale click on a button that no longer exists does nothing
    run(coach.panel_button(msg["id"], "d:7"))
    assert len(coach.store.messages_since(0)) == 3


def test_telegram_button_updates_panel(coach):
    coach.store.db.execute("INSERT INTO plans(id, status, start_date, end_date) VALUES(8, 'draft', '2030-01-01', '2030-01-07')")
    run(coach.send(coach.bot, "Plan", InlineKeyboardMarkup([[InlineKeyboardButton("Discard", callback_data="d:8")]])))
    msg = coach.store.messages_since(0)[-1]
    rev_before = msg["rev"]

    class TelegramQuery:
        data = "d:8"
        message = SimpleNamespace(chat=SimpleNamespace(id=42), message_id=101)

        async def answer(self, *a, **k):
            pass

        async def edit_message_reply_markup(self, markup):
            pass

    run(coach.on_button(SimpleNamespace(callback_query=TelegramQuery()), SimpleNamespace(bot=coach.bot)))
    changed = coach.store.messages_since(rev_before)
    assert [(m["id"], m["buttons"]) for m in changed] == [(msg["id"], [])]


def test_telegram_down_still_reaches_panel(coach):
    async def broken(*a, **k):
        raise RuntimeError("network")
    coach.bot.send_message = broken
    run(coach.send(coach.bot, "Still here"))
    assert coach.store.messages_since(0)[-1]["text"] == "Still here"
