"""The Coach panel in the Home Assistant sidebar (ingress): the same conversation as in Telegram."""

import asyncio
import logging
import os
from pathlib import Path

from aiohttp import web

log = logging.getLogger(__name__)

PORT = 8099
# Home Assistant's ingress proxy; only it may open the panel.
INGRESS_PROXY = "172.30.32.2"
PAGE = Path(__file__).with_name("panel.html")


def make_app(coach) -> web.Application:
    open_panel = os.environ.get("COACH_PANEL_OPEN") == "1"  # for local testing only

    @web.middleware
    async def only_ingress(request: web.Request, handler):
        if not open_panel and request.remote != INGRESS_PROXY:
            raise web.HTTPForbidden()
        return await handler(request)

    async def page(request: web.Request) -> web.Response:
        return web.Response(text=PAGE.read_text(encoding="utf-8"), content_type="text/html",
                            headers={"Cache-Control": "no-store"})

    async def messages(request: web.Request) -> web.Response:
        try:
            rev = int(request.query.get("rev", "0"))
        except ValueError:
            rev = 0
        return web.json_response({"messages": coach.store.messages_since(rev),
                                  "lang": "nl" if coach.t.nl else "en", **coach.panel_state()})

    async def send(request: web.Request) -> web.Response:
        body = await request.json()
        text = str(body.get("text") or "").strip()[:4000]
        if not coach.chat_id:
            return web.json_response({"error": "telegram"}, status=409)
        if text:
            coach.busy += 1  # show "typing" right away; panel_text takes over
            asyncio.create_task(_run(coach, coach.panel_text(text)))
        return web.json_response({"ok": True})

    async def button(request: web.Request) -> web.Response:
        body = await request.json()
        if not coach.chat_id:
            return web.json_response({"error": "telegram"}, status=409)
        try:
            log_id, data = int(body["id"]), str(body["data"])
        except (KeyError, TypeError, ValueError):
            raise web.HTTPBadRequest()
        coach.busy += 1
        asyncio.create_task(_run(coach, coach.panel_button(log_id, data)))
        return web.json_response({"ok": True})

    app = web.Application(middlewares=[only_ingress], client_max_size=64 * 1024)
    app.add_routes([web.get("/", page), web.get("/api/messages", messages),
                    web.post("/api/send", send), web.post("/api/button", button)])
    return app


async def _run(coach, coro) -> None:
    try:
        await coro
    except Exception:
        log.exception("Panel action failed")
    finally:
        coach.busy -= 1


async def start(coach) -> web.AppRunner:
    runner = web.AppRunner(make_app(coach), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", PORT).start()
    log.info("Coach panel listening on port %s", PORT)
    return runner
