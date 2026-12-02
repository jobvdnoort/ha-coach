"""The Coach panel in the Home Assistant sidebar (ingress). Everyone sees only their own conversation and settings.

Home Assistant's ingress proxy tells the add-on who is looking (X-Remote-User-* headers); the hub decides which
athlete that is, or that they have no coach.
"""

import asyncio
import logging
import os
import time
from pathlib import Path

from aiohttp import web

from . import config, roles
from .models import LEVELS, PROVIDERS

log = logging.getLogger(__name__)

PORT = 8099
# Home Assistant's ingress proxy; only it may open the panel.
INGRESS_PROXY = "172.30.32.2"
PAGE = Path(__file__).with_name("panel.html")
SECRET_FIELDS = (("intervals", "api_key"), ("telegram", "bot_token"), ("ai", "api_key"))


def user_of(request: web.Request) -> tuple[str, str, str]:
    h = request.headers
    return (h.get("X-Remote-User-Id", ""), h.get("X-Remote-User-Name", ""), h.get("X-Remote-User-Display-Name", ""))


def public_settings(settings: dict) -> dict:
    """Settings for the browser: secrets are never sent back, only whether they are set."""
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in settings.items()}
    for group, key in SECRET_FIELDS:
        if isinstance(out.get(group), dict):
            out[group][key + "_set"] = bool(out[group].get(key))
            out[group][key] = ""
    return out


def make_app(hub) -> web.Application:
    open_panel = os.environ.get("COACH_PANEL_OPEN") == "1"  # for local testing only

    @web.middleware
    async def only_ingress(request: web.Request, handler):
        if not open_panel and request.remote != INGRESS_PROXY:
            raise web.HTTPForbidden()
        return await handler(request)

    def key_of(request: web.Request) -> str | None:
        user_id, username, display = user_of(request)
        key = hub.identify(user_id, username, display)
        if key:
            hub.remember(key, user_id, username, display)
        return key

    async def athlete(request: web.Request):
        key = key_of(request)
        if not key:
            raise web.HTTPForbidden(text='{"error": "no_access"}', content_type="application/json")
        return key, await hub.coach(key)

    async def page(request: web.Request) -> web.Response:
        return web.Response(text=PAGE.read_text(encoding="utf-8"), content_type="text/html",
                            headers={"Cache-Control": "no-store"})

    async def messages(request: web.Request) -> web.Response:
        key = key_of(request)
        if not key:
            _, username, display = user_of(request)
            return web.json_response({"error": "no_access", "user": display or username}, status=403)
        coach = await hub.coach(key)
        try:
            rev = int(request.query.get("rev", "0"))
        except ValueError:
            rev = 0
        if request.query.get("visible") == "1":
            coach.last_viewed = time.time()
        _, username, display = user_of(request)
        return web.json_response({"messages": coach.store.messages_since(rev), "lang": "nl" if coach.t.nl else "en",
                                  "user": display or username, "owner": key == "owner",
                                  "missing": coach.missing(), **coach.panel_state()})

    async def send(request: web.Request) -> web.Response:
        key, coach = await athlete(request)
        body = await request.json()
        text = str(body.get("text") or "").strip()[:4000]
        if not coach.can_talk():
            return web.json_response({"error": "setup", "missing": coach.missing()}, status=409)
        if text:
            coach.busy += 1  # show "typing" right away; panel_text takes over
            asyncio.create_task(_run(coach, coach.panel_text(text)))
        return web.json_response({"ok": True})

    async def button(request: web.Request) -> web.Response:
        key, coach = await athlete(request)
        body = await request.json()
        if not coach.can_talk():
            return web.json_response({"error": "setup", "missing": coach.missing()}, status=409)
        try:
            log_id, data = int(body["id"]), str(body["data"])
        except (KeyError, TypeError, ValueError):
            raise web.HTTPBadRequest()
        coach.busy += 1
        asyncio.create_task(_run(coach, coach.panel_button(log_id, data)))
        return web.json_response({"ok": True})

    async def get_settings(request: web.Request) -> web.Response:
        key, coach = await athlete(request)
        owner = key == "owner"
        settings = hub.settings(key)
        if not owner:
            settings.setdefault("ai", {"own": False, "provider": "anthropic", "api_key": "", "level": "recommended",
                                       "model": ""})
        shared = hub.options["ai"]
        if coach.telegram_on:
            telegram = "connected" if coach.chat_id else "chat_id"
        elif coach.cfg.telegram_bot_token:
            telegram = coach.telegram_error or "connecting"
        else:
            telegram = "off"
        shown = config.athlete_part(hub.full_options(key))
        shown["team"] = roles.clean_team(shown["team"]) or list(config.ROLES)  # as the coach uses it (empty = everyone)
        return web.json_response({
            "settings": public_settings(shown | ({"ai": settings["ai"]} if not owner else {})),
            "owner": owner,
            "shared_ai": bool(hub.options["access"]["share_ai_key"] and shared.get("api_key")),
            "shared_provider": PROVIDERS.get(shared.get("provider"), {}).get("label", shared.get("provider")),
            "telegram": telegram,
            "missing": coach.missing(),
            "notifications": bool(hub.home),
            "lang": "nl" if coach.t.nl else "en",
            "choices": {
                "languages": config.LANGUAGES, "timezones": ["auto", *config.TIMEZONES],
                "roles": [{"id": r, "title": roles.ROLES[r].title, "emoji": roles.ROLES[r].emoji} for r in config.ROLES],
                "providers": [{"id": p, "label": v["label"]} for p, v in PROVIDERS.items()], "levels": LEVELS,
                "targets": config.TARGET_CHOICES, "plan_review": config.PLAN_REVIEW, "days": config.DAY_NAMES,
            },
        })

    async def post_settings(request: web.Request) -> web.Response:
        key, _ = await athlete(request)
        try:
            body = await request.json()
        except ValueError:
            raise web.HTTPBadRequest()
        errors = await hub.save_settings(key, body.get("settings") if isinstance(body, dict) else None)
        if errors:
            return web.json_response({"ok": False, "errors": errors}, status=400)
        return web.json_response({"ok": True, "missing": (await hub.coach(key)).missing()})

    async def test_intervals(request: web.Request) -> web.Response:
        key, _ = await athlete(request)
        body = await request.json()
        return web.json_response(await hub.test_intervals(key, str(body.get("api_key") or ""),
                                                          str(body.get("athlete_id") or "")))

    async def devices(request: web.Request) -> web.Response:
        await athlete(request)
        if not hub.home:
            return web.json_response({"devices": [], "available": False})
        try:
            return web.json_response({"devices": await hub.home.notify_services(), "available": True})
        except Exception as e:
            log.info("Could not list the notify services: %s", e)
            return web.json_response({"devices": [], "available": False})

    async def test_notify(request: web.Request) -> web.Response:
        _, coach = await athlete(request)
        body = await request.json()
        service = str(body.get("service") or "").strip().removeprefix("notify.")
        if not hub.home or not service:
            return web.json_response({"ok": False}, status=400)
        try:
            await hub.home.notify(service, "🏃 " + coach.t("Your coach"),
                                  coach.t("This is how your coach lets you know there's a message for you."))
            return web.json_response({"ok": True})
        except Exception as e:
            log.info("Test notification via notify.%s failed: %s", service, e)
            return web.json_response({"ok": False})

    app = web.Application(middlewares=[only_ingress], client_max_size=64 * 1024)
    app.add_routes([web.get("/", page), web.get("/api/messages", messages),
                    web.post("/api/send", send), web.post("/api/button", button),
                    web.get("/api/settings", get_settings), web.post("/api/settings", post_settings),
                    web.post("/api/test-intervals", test_intervals), web.get("/api/devices", devices),
                    web.post("/api/test-notify", test_notify)])
    return app


async def _run(coach, coro) -> None:
    try:
        await coro
    except Exception:
        log.exception("Panel action failed")
    finally:
        coach.busy -= 1


async def start(hub) -> web.AppRunner:
    runner = web.AppRunner(make_app(hub), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", PORT).start()
    log.info("Coach panel listening on port %s", PORT)
    return runner
