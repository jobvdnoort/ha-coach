"""Loads the add-on options that Home Assistant writes to /data/options.json."""

import json
import os
from dataclasses import dataclass, field

DATA_DIR = os.environ.get("COACH_DATA_DIR", "/data")
OPTIONS_PATH = os.environ.get("COACH_OPTIONS", os.path.join(DATA_DIR, "options.json"))

DAY_NAMES = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


@dataclass
class Config:
    telegram_bot_token: str
    telegram_chat_id: int
    intervals_api_key: str
    intervals_athlete_id: str
    anthropic_api_key: str
    model: str = "claude-opus-5-5"
    language: str = "English"
    timezone: str = "Europe/Amsterdam"
    poll_minutes: int = 10
    meeting_days: list[str] = field(default_factory=lambda: ["sat", "sun"])
    long_session_minutes: int = 90
    fallback_meeting_time: str = "19:00"
    morning_time: str = "06:30"
    run_target: str = "pace"  # pace | heart_rate
    heart_rate_guidance: bool = True
    team: list[str] = field(default_factory=lambda: ["analyst", "recovery", "nutrition", "swim", "bike", "run", "triathlon"])
    wellbeing_days: list[str] = field(default_factory=lambda: ["mon", "thu"])
    wellbeing_time: str = "07:30"
    plan_review: str = "one_by_one"  # one_by_one | all_at_once
    reminder_hours: int = 3  # 0 = no reminders
    missed_check_time: str = "21:30"  # empty = off
    write_notes_to_intervals: bool = True
    ignore_types: list[str] = field(default_factory=lambda: ["Walk"])

    @property
    def meeting_weekdays(self) -> list[int]:
        """Meeting days as Python weekday numbers (Mon=0 .. Sun=6)."""
        return sorted(DAY_NAMES.index(d) for d in self.meeting_days if d in DAY_NAMES)


def load() -> Config:
    with open(OPTIONS_PATH, encoding="utf-8") as f:
        raw = json.load(f)
    known = {k: v for k, v in raw.items() if k in Config.__dataclass_fields__}
    cfg = Config(**known)
    cfg.telegram_chat_id = int(cfg.telegram_chat_id or 0)
    cfg.intervals_athlete_id = str(cfg.intervals_athlete_id or "0").strip()
    missing = [
        name
        for name in ("telegram_bot_token", "intervals_api_key", "anthropic_api_key")
        if not getattr(cfg, name)
    ]
    if missing:
        raise SystemExit(f"Missing required options: {', '.join(missing)}. Fill them in on the add-on Configuration tab.")
    return cfg
