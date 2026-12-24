"""Loads the add-on options that Home Assistant writes to /data/options.json.

Since 0.10 the options are grouped (intervals, ai, telegram, coach, planning, targets). Settings saved by
an older version are carried over on the first start: Home Assistant leaves keys it no longer knows out of
options.json, so the add-on reads its stored options through the Supervisor API, converts them, keeps a
backup in /data and saves the converted options back to Home Assistant.
"""

import copy
import json
import logging
import os
import re
from dataclasses import dataclass, field

import httpx

from . import roles
from .models import CLAUDE_MODEL_LEVEL, LEVELS, PROVIDERS, model_for

log = logging.getLogger(__name__)

DATA_DIR = os.environ.get("COACH_DATA_DIR", "/data")
OPTIONS_PATH = os.environ.get("COACH_OPTIONS", os.path.join(DATA_DIR, "options.json"))
LEGACY_BACKUP = "options_before_0.10.json"
SUPERVISOR_URL = "http://supervisor"

DAY_NAMES = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
FALLBACK_TIMEZONE = "Europe/Amsterdam"

# Must match the options in config.yaml (a test checks this).
DEFAULTS: dict = {
    "intervals": {"api_key": "", "athlete_id": "0", "write_notes": True},
    "ai": {"provider": "anthropic", "api_key": "", "level": "recommended", "model": ""},
    "telegram": {"bot_token": "", "chat_id": 0},
    "coach": {"language": "English", "timezone": "auto"},
    "team": ["analyst", "recovery", "nutrition", "swim", "bike", "run"],
    "on_demand": True,
    "meeting_days": ["sat", "sun"],
    "wellbeing_days": ["mon", "thu"],
    "planning": {
        "meeting_time": "19:00",
        "long_session_minutes": 0,
        "morning_time": "08:00",
        "wellbeing_time": "08:00",
        "missed_check_time": "21:30",
        "reminder_hours": 3,
        "plan_review": "the coach plans",
        "poll_minutes": 25,
    },
    "targets": {"swim": "pace zone", "bike": "power range", "run": "pace range", "heart_rate_guidance": True},
    "ignore_types": ["Walk"],
    "notify": {"service": ""},
    "access": {"owner": "", "users": [], "share_ai_key": True},
}

# Settings that belong to one athlete. Everyone else sets these in the Coach panel; the owner's are the add-on
# options (the panel writes them back there). The rest (ai, access) is shared and only on the Configuration tab.
ATHLETE_GROUPS = ("intervals", "telegram", "coach", "team", "on_demand", "meeting_days", "wellbeing_days", "planning", "targets",
                  "ignore_types", "notify")
ROLES = list(roles.FIXED_ROLES)  # who can be on the fixed staff
# The team list in config.yaml also still accepts roles of earlier versions, so stored settings stay valid.
TEAM_SCHEMA_ROLES = ROLES + list(roles.LEGACY_ROLES)
TARGET_CHOICES = roles.target_choices()
PLAN_REVIEW = ["the coach plans", "session by session", "all at once"]

LANGUAGES = ["English", "Nederlands", "Deutsch", "Français", "Español", "Italiano"]
TIMEZONES = ["Europe/Amsterdam", "Europe/Brussels", "Europe/Luxembourg", "Europe/London", "Europe/Dublin",
             "Europe/Lisbon", "Europe/Paris", "Europe/Berlin", "Europe/Zurich", "Europe/Vienna", "Europe/Madrid",
             "Europe/Rome", "Europe/Copenhagen", "Europe/Oslo", "Europe/Stockholm", "Europe/Helsinki",
             "Europe/Warsaw", "Europe/Prague", "Europe/Athens", "Europe/Istanbul", "Atlantic/Canary",
             "America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles", "America/Toronto",
             "America/Sao_Paulo", "Africa/Johannesburg", "Asia/Dubai", "Asia/Singapore", "Asia/Tokyo",
             "Australia/Sydney", "Pacific/Auckland", "UTC"]

# Keys that only exist in the flat options of 0.9 and older.
LEGACY_KEYS = {"telegram_bot_token", "telegram_chat_id", "intervals_api_key", "intervals_athlete_id",
               "anthropic_api_key", "model", "language", "timezone", "poll_minutes", "long_session_minutes",
               "fallback_meeting_time", "morning_time", "run_target", "heart_rate_guidance", "wellbeing_time",
               "plan_review", "reminder_hours", "missed_check_time", "write_notes_to_intervals"}
# Defaults of 0.9 that changed: someone who never touched them gets the new default.
OLD_DEFAULTS = {"poll_minutes": 10, "morning_time": "06:30", "wellbeing_time": "07:30", "long_session_minutes": 90}

LANGUAGE_ALIASES = {
    "English": {"english", "engels", "en", "en-gb", "en-us"},
    "Nederlands": {"nederlands", "dutch", "nl", "nl-nl", "nl-be", "vlaams", "flemish"},
    "Deutsch": {"deutsch", "german", "duits", "de"},
    "Français": {"français", "francais", "french", "frans", "fr"},
    "Español": {"español", "espanol", "spanish", "spaans", "es"},
    "Italiano": {"italiano", "italian", "italiaans", "it"},
}


@dataclass
class Config:
    """The options of one athlete in the flat form the rest of the code uses."""
    telegram_bot_token: str = ""
    telegram_chat_id: int = 0
    intervals_api_key: str = ""
    intervals_athlete_id: str = "0"
    ai_api_key: str = ""
    ai_provider: str = "anthropic"
    model: str = "claude-opus-5-5"
    language: str = "English"
    timezone: str = FALLBACK_TIMEZONE
    poll_minutes: int = 25
    meeting_days: list[str] = field(default_factory=lambda: ["sat", "sun"])
    long_session_minutes: int = 0  # 0 = automatic, from the athlete's own long sessions
    meeting_time: str = "19:00"
    morning_time: str = "08:00"
    swim_target: str = "pace zone"
    bike_target: str = "power range"
    run_target: str = "pace range"
    heart_rate_guidance: bool = True
    team: list[str] = field(default_factory=lambda: list(DEFAULTS["team"]))
    on_demand: bool = True  # the head coach may bring in coaches who aren't on the fixed staff
    wellbeing_days: list[str] = field(default_factory=lambda: ["mon", "thu"])
    wellbeing_time: str = "08:00"
    plan_review: str = "one_by_one"  # coach_plans | one_by_one | all_at_once
    reminder_hours: int = 3  # 0 = no reminders
    missed_check_time: str = "21:30"  # empty = off
    write_notes_to_intervals: bool = True
    ignore_types: list[str] = field(default_factory=lambda: ["Walk"])
    notify_service: str = ""  # e.g. mobile_app_pixel_8: Home Assistant companion app notifications

    @property
    def coach_plans(self) -> bool:
        """The coach puts the plan in the calendar and changes it himself; the athlete says what doesn't fit."""
        return self.plan_review == "coach_plans"

    @property
    def meeting_weekdays(self) -> list[int]:
        """Meeting days as Python weekday numbers (Mon=0 .. Sun=6)."""
        return sorted(DAY_NAMES.index(d) for d in self.meeting_days if d in DAY_NAMES)


# ------------------------------------------------------------------ Supervisor API
class Supervisor:
    """The few Supervisor calls the add-on needs. Only available when running as a Home Assistant add-on.

    Newer Supervisors give each add-on a Unix socket (SUPERVISOR_SOCKET); older ones a token for http://supervisor.
    """

    def __init__(self, socket: str | None = None, token: str | None = None):
        if socket:
            self.client = httpx.Client(base_url=SUPERVISOR_URL, timeout=10, transport=httpx.HTTPTransport(uds=socket))
        else:
            self.client = httpx.Client(base_url=SUPERVISOR_URL, timeout=10,
                                       headers={"Authorization": f"Bearer {token}"})

    @classmethod
    def from_env(cls) -> "Supervisor | None":
        socket, token = os.environ.get("SUPERVISOR_SOCKET"), os.environ.get("SUPERVISOR_TOKEN")
        if socket and os.path.exists(socket):
            return cls(socket=socket)
        return cls(token=token) if token else None

    def _get(self, path: str) -> dict:
        r = self.client.get(path)
        r.raise_for_status()
        return r.json().get("data") or {}

    def stored_options(self) -> dict:
        """The options Home Assistant has stored for this add-on, including keys of older versions."""
        return self._get("/addons/self/info").get("options") or {}

    def save_options(self, options: dict) -> None:
        r = self.client.post("/addons/self/options", json={"options": options})
        r.raise_for_status()


# ------------------------------------------------------------------ migration from 0.9
def is_legacy(options: dict) -> bool:
    return bool(LEGACY_KEYS & set(options))


def normalize_language(value) -> str:
    text = str(value or "").strip().lower()
    for name, aliases in LANGUAGE_ALIASES.items():
        if text in aliases:
            return name
    if text:
        log.warning("Language %r is not in the list; using English. Pick your language on the Configuration tab.", value)
    return "English"


def migrate(old: dict) -> dict:
    """Turns flat 0.9 options into the grouped 0.10 options. New-style values that were already set win."""
    new = copy.deepcopy(DEFAULTS)
    for key, value in old.items():  # keep anything already in the new layout
        if key in new:
            new[key] = {**new[key], **value} if isinstance(new[key], dict) and isinstance(value, dict) else value

    def put(group: str, name: str, value) -> None:
        # Only fill in a legacy value where the new field still has its default.
        if value is not None and new[group][name] == DEFAULTS[group][name]:
            new[group][name] = value

    def legacy(key: str):
        value = old.get(key)
        if key in OLD_DEFAULTS and value == OLD_DEFAULTS[key]:
            return None  # an untouched old default: take the new default
        return value

    put("intervals", "api_key", old.get("intervals_api_key") or None)
    put("intervals", "athlete_id", str(old["intervals_athlete_id"]) if old.get("intervals_athlete_id") else None)
    put("intervals", "write_notes", old.get("write_notes_to_intervals"))

    put("ai", "api_key", old.get("anthropic_api_key") or None)
    if old.get("model"):
        if old["model"] in CLAUDE_MODEL_LEVEL:
            put("ai", "level", CLAUDE_MODEL_LEVEL[old["model"]])
        else:
            put("ai", "model", old["model"])  # kept as own model

    put("telegram", "bot_token", old.get("telegram_bot_token") or None)
    put("telegram", "chat_id", int(old["telegram_chat_id"]) if old.get("telegram_chat_id") else None)

    if old.get("language"):
        put("coach", "language", normalize_language(old["language"]))
    tz = old.get("timezone")
    if tz in TIMEZONES:
        put("coach", "timezone", tz)
    elif tz:
        log.warning("Timezone %r is not in the list; using Home Assistant's timezone.", tz)

    put("planning", "meeting_time", old.get("fallback_meeting_time"))
    put("planning", "long_session_minutes", legacy("long_session_minutes"))
    put("planning", "morning_time", legacy("morning_time"))
    put("planning", "wellbeing_time", legacy("wellbeing_time"))
    put("planning", "missed_check_time", old.get("missed_check_time"))
    put("planning", "reminder_hours", old.get("reminder_hours"))
    put("planning", "poll_minutes", legacy("poll_minutes"))
    if old.get("plan_review") in ("one_by_one", "all_at_once"):
        put("planning", "plan_review", "session by session" if old["plan_review"] == "one_by_one" else "all at once")

    if old.get("run_target") in ("pace", "heart_rate"):
        put("targets", "run", "pace range" if old["run_target"] == "pace" else "heart rate zone")
    put("targets", "heart_rate_guidance", old.get("heart_rate_guidance"))
    return new


def upgrade_options(options: dict) -> tuple[dict, bool]:
    """Small changes to grouped options of earlier versions. Returns (options, changed)."""
    new, changed = copy.deepcopy(options), False
    ai = new.get("ai")
    # 0.10/0.11 picked a Claude model from a list; since 0.12 you pick a level and the provider's model follows.
    if isinstance(ai, dict) and ai.get("model") in CLAUDE_MODEL_LEVEL and ai.get("provider", "anthropic") == "anthropic":
        ai["level"], ai["model"] = CLAUDE_MODEL_LEVEL[ai["model"]], ""
        changed = True
    # Up to 0.13 the long session was a fixed 90 minutes; since 0.14 it follows the athlete's own long sessions.
    pl = new.get("planning")
    if isinstance(pl, dict) and pl.get("long_session_minutes") == 90:
        pl["long_session_minutes"] = 0
        changed = True
    return (new, True) if changed else (options, False)


def carry_over(options: dict, supervisor: Supervisor | None) -> dict:
    """Migrates old-style options, keeps a backup and saves the result back to Home Assistant."""
    backup = os.path.join(DATA_DIR, LEGACY_BACKUP)
    if not os.path.exists(backup):
        try:
            with open(backup, "w", encoding="utf-8") as f:
                json.dump(options, f, indent=2, ensure_ascii=False)
            os.chmod(backup, 0o600)
        except OSError:
            log.exception("Could not write a backup of the old settings")
    new = migrate(options)
    log.info("Carried your settings over to the new layout (backup in %s).", backup)
    if supervisor:
        try:
            supervisor.save_options(new)
            log.info("Saved the converted settings in Home Assistant.")
        except Exception:
            log.exception("Could not save the converted settings in Home Assistant; they are converted again on "
                          "every start until you save the Configuration tab once.")
    return new


# ------------------------------------------------------------------ loading
def _merged(options: dict) -> dict:
    """Fills in defaults for anything missing (e.g. optional fields Home Assistant leaves out)."""
    out = copy.deepcopy(DEFAULTS)
    for key, value in options.items():
        if key in out and isinstance(out[key], dict) and isinstance(value, dict):
            out[key].update({k: v for k, v in value.items() if v is not None})
        elif key in out and value is not None:
            out[key] = value
    return out


def resolve_timezone(value: str) -> str:
    """'auto' = Home Assistant's timezone, which the Supervisor passes to the add-on as TZ."""
    if value and value != "auto":
        return value
    return os.environ.get("TZ") or FALLBACK_TIMEZONE


def from_options(options: dict) -> Config:
    o = _merged(upgrade_options(options)[0])
    iv, ai, tg, coach, pl, tg_ = o["intervals"], o["ai"], o["telegram"], o["coach"], o["planning"], o["targets"]
    if not tg_["heart_rate_guidance"]:  # no heart rate at all: heart-rate targets fall back to the default
        for sport in ("swim", "bike", "run"):
            if str(tg_[sport]).startswith("heart rate"):
                log.warning("Heart-rate guidance is off, so %s targets use %s instead of %s.",
                            sport, DEFAULTS["targets"][sport], tg_[sport])
                tg_[sport] = DEFAULTS["targets"][sport]
    return Config(
        telegram_bot_token=str(tg.get("bot_token") or "").strip(),
        telegram_chat_id=int(tg.get("chat_id") or 0),
        intervals_api_key=str(iv["api_key"] or "").strip(),
        intervals_athlete_id=str(iv["athlete_id"] or "0").strip(),
        ai_api_key=str(ai["api_key"] or "").strip(),
        ai_provider=ai["provider"],
        model=model_for(ai["provider"], ai["level"], ai.get("model") or ""),
        language=coach["language"],
        timezone=resolve_timezone(coach["timezone"]),
        poll_minutes=int(pl["poll_minutes"]),
        meeting_days=list(o["meeting_days"] or []),
        long_session_minutes=int(pl["long_session_minutes"]),
        meeting_time=pl["meeting_time"],
        morning_time=pl["morning_time"],
        swim_target=tg_["swim"],
        bike_target=tg_["bike"],
        run_target=tg_["run"],
        heart_rate_guidance=bool(tg_["heart_rate_guidance"]),
        team=roles.clean_team(o["team"]),
        on_demand=bool(o["on_demand"]),
        wellbeing_days=list(o["wellbeing_days"] or []),
        wellbeing_time=pl["wellbeing_time"],
        plan_review={"the coach plans": "coach_plans", "all at once": "all_at_once"}.get(pl["plan_review"], "one_by_one"),
        reminder_hours=int(pl["reminder_hours"]),
        missed_check_time=pl["missed_check_time"] or "",
        write_notes_to_intervals=bool(iv["write_notes"]),
        ignore_types=list(o["ignore_types"] or []),
        notify_service=str((o.get("notify") or {}).get("service") or "").strip().removeprefix("notify."),
    )


def load_options() -> dict:
    """The add-on options, with the settings of older versions carried over."""
    with open(OPTIONS_PATH, encoding="utf-8") as f:
        options = json.load(f)
    supervisor = Supervisor.from_env()
    if supervisor:
        try:
            stored = supervisor.stored_options()
            if is_legacy(stored):
                options = carry_over(stored, supervisor)
            else:
                upgraded, changed = upgrade_options(stored)
                if changed:
                    supervisor.save_options(upgraded)
                    log.info("Settings updated for this version.")
                    options = upgraded
        except Exception:
            log.exception("Could not read the stored settings from Home Assistant")
    if is_legacy(options):  # running outside Home Assistant with an old options file
        options = carry_over(options, None)
    return _merged(upgrade_options(options)[0])


def load() -> Config:
    """The owner's settings (the add-on options)."""
    cfg = from_options(load_options())
    log.info("AI: %s, model %s", PROVIDERS.get(cfg.ai_provider, {}).get("label", cfg.ai_provider), cfg.model)
    return cfg


def missing_settings(cfg: Config) -> list[str]:
    """What an athlete still has to fill in before the coach can work."""
    return [key for key, value in (("intervals", cfg.intervals_api_key), ("ai", cfg.ai_api_key)) if not value]


# ------------------------------------------------------------------ athletes
def athlete_part(options: dict) -> dict:
    """The athlete's own groups out of a full set of options."""
    o = _merged(options)
    return {k: copy.deepcopy(o[k]) for k in ATHLETE_GROUPS}


def for_athlete(shared: dict, settings: dict) -> dict:
    """Full options for an athlete other than the owner: their own settings, the shared AI unless they use their
    own key (or the owner doesn't share it)."""
    out = _merged({**{k: v for k, v in shared.items() if k not in ATHLETE_GROUPS},
                   **{k: v for k, v in (settings or {}).items() if k in ATHLETE_GROUPS}})
    own = (settings or {}).get("ai") or {}
    if own.get("own") and str(own.get("api_key") or "").strip():
        out["ai"] = {"provider": own.get("provider") or "anthropic", "api_key": own["api_key"],
                     "level": own.get("level") or "recommended", "model": own.get("model") or ""}
    elif not out["access"]["share_ai_key"]:
        out["ai"] = {**out["ai"], "api_key": ""}
    return out


TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def clean_settings(new: dict, old: dict) -> tuple[dict, list[str]]:
    """Checks athlete settings sent from the panel against the same rules as the Configuration tab.
    Secret fields left empty keep their old value. Returns (settings, errors)."""
    old = copy.deepcopy(old or {})
    base = _merged({k: v for k, v in old.items() if k in ATHLETE_GROUPS})
    out = {k: copy.deepcopy(base[k]) for k in ATHLETE_GROUPS}
    errors: list[str] = []
    new = new if isinstance(new, dict) else {}

    def group(name: str) -> dict:
        g = new.get(name)
        return g if isinstance(g, dict) else {}

    def secret(value, current: str) -> str:
        value = str(value or "").strip()
        return value or current

    iv = group("intervals")
    out["intervals"]["api_key"] = secret(iv.get("api_key"), out["intervals"]["api_key"])
    if "athlete_id" in iv:
        out["intervals"]["athlete_id"] = str(iv["athlete_id"] or "0").strip() or "0"
    if "write_notes" in iv:
        out["intervals"]["write_notes"] = bool(iv["write_notes"])

    tg = group("telegram")
    if tg.get("remove"):
        out["telegram"] = {"bot_token": "", "chat_id": 0}
    else:
        out["telegram"]["bot_token"] = secret(tg.get("bot_token"), out["telegram"]["bot_token"])
        if "chat_id" in tg:
            try:
                out["telegram"]["chat_id"] = int(str(tg["chat_id"] or 0).strip())
            except ValueError:
                errors.append("telegram.chat_id")

    co = group("coach")
    if co.get("language") in LANGUAGES:
        out["coach"]["language"] = co["language"]
    elif "language" in co:
        errors.append("coach.language")
    if co.get("timezone") in ["auto", *TIMEZONES]:
        out["coach"]["timezone"] = co["timezone"]
    elif "timezone" in co:
        errors.append("coach.timezone")

    if isinstance(new.get("team"), list):
        out["team"] = roles.clean_team(new["team"])
    if "on_demand" in new:
        out["on_demand"] = bool(new["on_demand"])
    for key in ("meeting_days", "wellbeing_days"):
        if isinstance(new.get(key), list):
            out[key] = [d for d in DAY_NAMES if d in new[key]]

    pl = group("planning")
    for key in ("meeting_time", "morning_time", "wellbeing_time"):
        if key in pl:
            if TIME_RE.match(str(pl[key])):
                out["planning"][key] = str(pl[key])
            else:
                errors.append(f"planning.{key}")
    if "missed_check_time" in pl:
        if not pl["missed_check_time"] or TIME_RE.match(str(pl["missed_check_time"])):
            out["planning"]["missed_check_time"] = str(pl["missed_check_time"] or "")
        else:
            errors.append("planning.missed_check_time")
    for key, low, high in (("long_session_minutes", 0, 600), ("reminder_hours", 0, 12), ("poll_minutes", 2, 120)):
        if key in pl:
            try:
                value = int(pl[key])
                if not low <= value <= high:
                    raise ValueError
                out["planning"][key] = value
            except (TypeError, ValueError):
                errors.append(f"planning.{key}")
    if "plan_review" in pl:
        if pl["plan_review"] in PLAN_REVIEW:
            out["planning"]["plan_review"] = pl["plan_review"]
        else:
            errors.append("planning.plan_review")

    ta = group("targets")
    for sport, choices in TARGET_CHOICES.items():
        if sport in ta:
            if ta[sport] in choices:
                out["targets"][sport] = ta[sport]
            else:
                errors.append(f"targets.{sport}")
    if "heart_rate_guidance" in ta:
        out["targets"]["heart_rate_guidance"] = bool(ta["heart_rate_guidance"])

    if isinstance(new.get("ignore_types"), list):
        out["ignore_types"] = [str(x).strip() for x in new["ignore_types"] if str(x).strip()][:30]

    if "notify" in new:
        out["notify"]["service"] = str(group("notify").get("service") or "").strip().removeprefix("notify.")

    # Someone else's own AI key (not part of the add-on options).
    ai_old = old.get("ai") if isinstance(old.get("ai"), dict) else {}
    ai = group("ai")
    if ai or ai_old:
        own = bool(ai.get("own", ai_old.get("own", False)))
        provider = ai.get("provider", ai_old.get("provider", "anthropic"))
        level = ai.get("level", ai_old.get("level", "recommended"))
        if provider not in PROVIDERS:
            errors.append("ai.provider")
            provider = ai_old.get("provider", "anthropic")
        if level not in LEVELS:
            errors.append("ai.level")
            level = ai_old.get("level", "recommended")
        key = secret(ai.get("api_key"), str(ai_old.get("api_key") or ""))
        if ai_old.get("provider") not in (None, provider) and not str(ai.get("api_key") or "").strip():
            key = ""  # a key of another provider doesn't work
        out["ai"] = {"own": own, "provider": provider, "api_key": key, "level": level,
                     "model": str(ai.get("model", ai_old.get("model", "")) or "").strip()}
    return out, errors

