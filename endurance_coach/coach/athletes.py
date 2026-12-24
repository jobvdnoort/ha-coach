"""Several athletes in one add-on: who is who, their data and settings, and one coach each.

The owner keeps everything where it always was (/data/coach.db, the settings on the Configuration tab).
Every other athlete gets a folder /data/athletes/<Home Assistant user id> with their own database, in which their
settings are kept too. Nobody sees anyone else's conversation.
"""

import asyncio
import copy
import json
import logging
import os
import re

from . import config
from .bot import CoachBot
from .intervals import Intervals
from .storage import Store

log = logging.getLogger(__name__)

OWNER = "owner"
ACCESS_FILE = "access.json"


def _norm(name) -> str:
    return str(name or "").strip().lower()


class Hub:
    def __init__(self, options: dict, data_dir: str, home=None, supervisor=None):
        self.options = config._merged(options)
        self.data_dir = data_dir
        self.home = home
        self.supervisor = supervisor
        self.coaches: dict[str, CoachBot] = {}
        self.stores: dict[str, Store] = {}
        self.meta: dict[str, dict] = {}
        self.ha_owner_id: str | None = None
        self.locks: dict[str, asyncio.Lock] = {}
        self.access = self._read_access()

    # ---------------------------------------------------------------- files
    def _read_access(self) -> dict:
        try:
            with open(os.path.join(self.data_dir, ACCESS_FILE), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def _write_access(self) -> None:
        path = os.path.join(self.data_dir, ACCESS_FILE)
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(self.access, f, indent=2)
        os.replace(path + ".tmp", path)

    def athlete_dir(self, key: str) -> str:
        return self.data_dir if key == OWNER else os.path.join(self.data_dir, "athletes", key)

    def store(self, key: str) -> Store:
        if key not in self.stores:
            self.stores[key] = Store(self.athlete_dir(key))
        return self.stores[key]

    # ---------------------------------------------------------------- who is who
    @property
    def owner_name(self) -> str:
        return _norm(self.options["access"].get("owner"))

    @property
    def user_names(self) -> set[str]:
        return {_norm(u) for u in self.options["access"].get("users") or [] if _norm(u)}

    def identify(self, user_id: str, username: str, display_name: str) -> str | None:
        """The athlete key for a Home Assistant user, or None when the owner hasn't given them a coach."""
        user_id = re.sub(r"[^A-Za-z0-9_-]", "", user_id or "")
        names = {_norm(username), _norm(display_name)} - {""}
        if not user_id and not names:
            # No user info (only when testing, or a very old Supervisor): one athlete, as before.
            return OWNER if not self.user_names else None
        if self.owner_name:
            if self.owner_name in names:
                return OWNER
        else:
            claimed = self.access.get("owner") or {}
            if claimed.get("id") and claimed["id"] == user_id:
                return OWNER
            if not claimed.get("id") and user_id and not (names & self.user_names):
                # The existing conversation belongs to Home Assistant's owner account; when that can't be looked
                # up, to the first person who opens the panel (as before this version only administrators could).
                if self.ha_owner_id is None or self.ha_owner_id == user_id:
                    self.access["owner"] = {"id": user_id, "username": username}
                    self._write_access()
                    log.info("The existing coach belongs to Home Assistant user %s", username or user_id)
                    return OWNER
        if user_id and names & self.user_names:
            return user_id
        return None

    async def learn_users(self) -> None:
        if not self.home or self.owner_name or (self.access.get("owner") or {}).get("id"):
            return
        try:
            users = await self.home.users()
            self.ha_owner_id = next((u["id"] for u in users if u["is_owner"]), None)
        except Exception as e:
            log.info("Could not list the Home Assistant users (%s); the first person to open the panel gets the "
                     "existing coach. Set access → owner to choose.", e)

    # ---------------------------------------------------------------- settings
    def settings(self, key: str) -> dict:
        if key == OWNER:
            return config.athlete_part(self.options)
        # Someone new starts with the household's language and timezone.
        return self.store(key).get("settings") or {"coach": copy.deepcopy(self.options["coach"])}

    def full_options(self, key: str) -> dict:
        if key == OWNER:
            return self.options
        return config.for_athlete(self.options, self.settings(key))

    def cfg(self, key: str) -> config.Config:
        return config.from_options(self.full_options(key))

    def token_in_use(self, key: str, token: str) -> bool:
        if not token:
            return False
        for other, coach in self.coaches.items():
            if other != key and coach.cfg.telegram_bot_token == token:
                return True
        return False

    async def save_settings(self, key: str, data: dict) -> list[str]:
        async with self.locks.setdefault(key, asyncio.Lock()):
            if key == OWNER and isinstance(data, dict):
                data = {k: v for k, v in data.items() if k != "ai"}  # the owner's AI is on the Configuration tab
            new, errors = config.clean_settings(data, self.settings(key))
            if self.token_in_use(key, new["telegram"]["bot_token"]):
                errors.append("telegram.in_use")
            if errors:
                return errors
            if ((data.get("planning") or {}).get("plan_review") == config.PLAN_REVIEW[0]):
                self.store(key).set("coach_plans_chosen", True)  # chosen, not just the default
            if key == OWNER:
                options = copy.deepcopy(self.options)
                options.update({k: new[k] for k in config.ATHLETE_GROUPS})
                if self.supervisor:
                    try:
                        await asyncio.to_thread(self.supervisor.save_options, options)
                    except Exception as e:
                        log.warning("Saving the settings in Home Assistant failed: %s", e)
                        return ["save"]
                else:
                    self._write_local_options(options)
                self.options = options
            else:
                self.store(key).set("settings", new)
            await self.restart(key)
            return []

    def _write_local_options(self, options: dict) -> None:
        """Outside Home Assistant (testing): keep the owner's settings in the options file."""
        try:
            with open(config.OPTIONS_PATH, "w", encoding="utf-8") as f:
                json.dump(options, f, indent=2, ensure_ascii=False)
        except OSError:
            log.warning("Could not write %s", config.OPTIONS_PATH)

    # ---------------------------------------------------------------- coaches
    def _meta_path(self, key: str) -> str:
        return os.path.join(self.athlete_dir(key), "athlete.json")

    def remember(self, key: str, user_id: str, username: str, display_name: str) -> None:
        if key == OWNER:
            return
        meta = {"id": user_id, "username": username, "name": display_name}
        if self.meta.get(key) != meta:
            os.makedirs(self.athlete_dir(key), exist_ok=True)
            with open(self._meta_path(key), "w", encoding="utf-8") as f:
                json.dump(meta, f, indent=2, ensure_ascii=False)
            self.meta[key] = meta

    def allowed(self, key: str) -> bool:
        if key == OWNER:
            return True
        meta = self.meta.get(key) or {}
        return bool({_norm(meta.get("username")), _norm(meta.get("name"))} & self.user_names)

    async def coach(self, key: str) -> CoachBot:
        if key not in self.coaches:
            async with self.locks.setdefault(key, asyncio.Lock()):
                if key not in self.coaches:
                    await self._start(key)
        return self.coaches[key]

    async def _start(self, key: str) -> None:
        name = OWNER if key == OWNER else (self.meta.get(key) or {}).get("username") or key
        coach = CoachBot(self.cfg(key), self.store(key), self.home, name)
        coach.on_settings = lambda data: self.save_settings(key, data)
        self.coaches[key] = coach
        try:
            await coach.start()
        except Exception:
            log.exception("%s: starting the coach failed", name)

    async def restart(self, key: str) -> None:
        old = self.coaches.pop(key, None)
        if old:
            await old.stop()
        await self._start(key)
        new = self.coaches[key]
        if old:
            new.last_viewed, new.last_active, new.last_notified = old.last_viewed, old.last_active, old.last_notified

    async def start(self) -> None:
        if self.home:
            await self.home.start()
        await self.learn_users()
        await self.coach(OWNER)
        root = os.path.join(self.data_dir, "athletes")
        for key in sorted(os.listdir(root)) if os.path.isdir(root) else []:
            try:
                with open(self._meta_path(key), encoding="utf-8") as f:
                    self.meta[key] = json.load(f)
            except (OSError, ValueError):
                continue
            if self.allowed(key):
                await self.coach(key)
            else:
                log.info("%s is no longer in access → users: their coach is paused (their data stays).",
                         self.meta[key].get("username") or key)

    async def stop(self) -> None:
        for coach in list(self.coaches.values()):
            await coach.stop()
        if self.home:
            await self.home.close()

    # ---------------------------------------------------------------- panel helpers
    async def test_intervals(self, key: str, api_key: str, athlete_id: str) -> dict:
        current = self.settings(key).get("intervals") or {}
        iv = Intervals(api_key.strip() or current.get("api_key") or "", athlete_id.strip() or "0")
        try:
            profile = await iv.athlete_profile()
            return {"ok": True, "name": profile.get("name") or profile.get("firstname") or ""}
        except Exception as e:
            status = getattr(getattr(e, "response", None), "status_code", None)
            return {"ok": False, "error": "key" if status in (401, 403) else "network"}
        finally:
            await iv.http.aclose()
