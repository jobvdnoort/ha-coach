"""Talking to Home Assistant itself (through the Supervisor): app notifications and the list of users."""

import logging
import os

import aiohttp

log = logging.getLogger(__name__)

SUPERVISOR = "http://supervisor"


class Home:
    """Home Assistant through the Supervisor proxy. Every call fails quietly: the coach works without it."""

    def __init__(self, token: str | None = None, socket: str | None = None):
        self.token, self.socket = token, socket
        self.panel_path = ""  # where the Coach panel opens in the Home Assistant app
        self._session: aiohttp.ClientSession | None = None

    @classmethod
    def from_env(cls) -> "Home | None":
        token, socket = os.environ.get("SUPERVISOR_TOKEN"), os.environ.get("SUPERVISOR_SOCKET")
        if token or (socket and os.path.exists(socket)):
            return cls(token=token, socket=socket if socket and os.path.exists(socket) else None)
        return None

    def session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            connector = aiohttp.UnixConnector(path=self.socket) if self.socket and not self.token else None
            headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
            self._session = aiohttp.ClientSession(connector=connector, headers=headers,
                                                  timeout=aiohttp.ClientTimeout(total=15))
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def _json(self, method: str, path: str, **kw):
        async with self.session().request(method, SUPERVISOR + path, **kw) as r:
            r.raise_for_status()
            return await r.json(content_type=None)

    async def start(self) -> None:
        try:
            info = (await self._json("GET", "/addons/self/info")).get("data") or {}
            if info.get("slug"):
                # The add-on's sidebar panel lives at /<slug>; /hassio/ingress/<slug> is no longer a frontend
                # route, and the companion app shows "Unable to connect" when a notification opens it.
                self.panel_path = f"/{info['slug']}"
        except Exception as e:
            log.info("Could not read the add-on info from the Supervisor: %s", e)

    # --- notifications -------------------------------------------------------------
    async def notify_services(self) -> list[str]:
        """The notify services of phones with the Home Assistant app (mobile_app_…) first, then the others."""
        services = await self._json("GET", "/core/api/services")
        names = sorted(next((d.get("services") or {} for d in services if d.get("domain") == "notify"), {}))
        names = [n for n in names if n not in ("notify", "persistent_notification", "send_message")]
        return sorted(names, key=lambda n: (not n.startswith("mobile_app_"), n))

    async def notify(self, service: str, title: str, message: str) -> None:
        data = {"group": "endurance-coach", "tag": "endurance-coach"}
        if self.panel_path:
            data.update(url=self.panel_path, clickAction=self.panel_path)
        await self._json("POST", f"/core/api/services/notify/{service}",
                         json={"title": title, "message": message, "data": data})

    # --- users -------------------------------------------------------------------------
    async def users(self) -> list[dict]:
        """Home Assistant's users (id, username, name, is_owner, is_admin). Needs the websocket API."""
        url = "ws://supervisor/core/websocket"
        async with self.session().ws_connect(url) as ws:
            msg = await ws.receive_json()
            if msg.get("type") == "auth_required":
                await ws.send_json({"type": "auth", "access_token": self.token or ""})
                msg = await ws.receive_json()
            if msg.get("type") != "auth_ok":
                raise RuntimeError(f"websocket: {msg.get('type')}")
            await ws.send_json({"id": 1, "type": "config/auth/list"})
            while True:
                msg = await ws.receive_json()
                if msg.get("id") == 1:
                    break
            if not msg.get("success"):
                raise RuntimeError(str(msg.get("error")))
        out = []
        for u in msg.get("result") or []:
            if u.get("system_generated") or not u.get("is_active", True):
                continue
            out.append({"id": u.get("id"), "username": u.get("username") or "", "name": u.get("name") or "",
                        "is_owner": bool(u.get("is_owner")),
                        "is_admin": "system-admin" in (u.get("group_ids") or [])})
        return out
