"""Checks the 0.10 options layout and the carry-over of settings from 0.9.

Run from endurance_coach/: python -m pytest tests
"""

import json
import os
import re
from pathlib import Path

import pytest
import yaml

from coach import config

ROOT = Path(__file__).resolve().parents[1]
ADDON = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))

# Options as the 0.9 Configuration tab saved them (Home Assistant stores every field on save).
OLD_09 = {
    "telegram_bot_token": "123:abc",
    "telegram_chat_id": 24440558,
    "intervals_api_key": "iv-key",
    "intervals_athlete_id": "i25416",
    "anthropic_api_key": "sk-ant-key",
    "model": "claude-opus-5-5",
    "language": "Nederlands",
    "timezone": "Europe/Amsterdam",
    "poll_minutes": 10,
    "meeting_days": ["sat", "sun"],
    "long_session_minutes": 120,
    "fallback_meeting_time": "18:00",
    "morning_time": "06:30",
    "run_target": "pace",
    "heart_rate_guidance": False,
    "team": ["analyst", "recovery", "run"],
    "wellbeing_days": ["mon"],
    "wellbeing_time": "07:00",
    "plan_review": "all_at_once",
    "reminder_hours": 2,
    "missed_check_time": "",
    "write_notes_to_intervals": True,
    "ignore_types": ["Walk", "Yoga"],
}

# Same element syntax the Supervisor uses.
RE_ELEMENT = re.compile(r"^(?:|bool|email|url|port|str(?:\((\d+)?,(\d+)?\))?|password(?:\((\d+)?,(\d+)?\))?"
                        r"|int(?:\((?P<i_min>-?\d+)?,(?P<i_max>-?\d+)?\))?|float(?:\(.*\))?"
                        r"|match\((?P<match>.*)\)|list\((?P<list>.+)\))\??$")


def check(schema, value, path="") -> None:
    """A small version of the Supervisor's option validation; raises AssertionError when invalid."""
    if isinstance(schema, dict):
        assert isinstance(value, dict), path
        for key, sub in schema.items():
            if key in value:
                check(sub, value[key], f"{path}.{key}")
            else:
                assert _optional(sub), f"{path}.{key} missing"
        return
    if isinstance(schema, list):
        assert isinstance(value, list), path
        for item in value:
            check(schema[0], item, path)
        return
    m = RE_ELEMENT.match(schema)
    assert m, f"bad schema {schema}"
    if schema.startswith("bool"):
        assert isinstance(value, bool), path
    elif schema.startswith("int"):
        assert isinstance(value, int) and not isinstance(value, bool), path
        if m["i_min"]:
            assert int(m["i_min"]) <= value <= int(m["i_max"]), path
    elif m["list"]:
        assert str(value) in m["list"].split("|"), f"{path}: {value!r}"
    elif m["match"]:
        assert re.match(m["match"], str(value)), f"{path}: {value!r}"
    else:
        assert isinstance(value, (str, int)), path


def _optional(sub) -> bool:
    return isinstance(sub, str) and sub.endswith("?")


def supervisor_options_json(stored: dict) -> dict:
    """What the Supervisor writes to options.json: defaults merged with stored options, unknown keys left out."""
    merged = {**ADDON["options"], **stored}
    return {k: v for k, v in merged.items() if k in ADDON["schema"]}


def test_defaults_match_config_yaml():
    assert config.DEFAULTS == ADDON["options"]


def test_defaults_are_valid():
    check(ADDON["schema"], ADDON["options"])


def test_lists_in_code_match_schema():
    s = ADDON["schema"]
    assert s["coach"]["language"] == f"list({'|'.join(config.LANGUAGES)})"
    assert s["ai"]["level"] == f"list({'|'.join(config.LEVELS)})"
    assert s["ai"]["provider"] == f"list({'|'.join(config.PROVIDERS)})"
    assert s["coach"]["timezone"] == f"list(auto|{'|'.join(config.TIMEZONES)})"


@pytest.mark.parametrize("lang", ["en", "nl"])
def test_every_option_has_a_translation(lang):
    tr = yaml.safe_load((ROOT / "translations" / f"{lang}.yaml").read_text(encoding="utf-8"))["configuration"]
    for key, sub in ADDON["schema"].items():
        assert tr[key]["name"], key
        if isinstance(sub, dict):
            assert set(tr[key]["fields"]) == set(sub), key


def test_migrate_09():
    new = config.migrate(OLD_09)
    check(ADDON["schema"], new)
    assert new["intervals"] == {"api_key": "iv-key", "athlete_id": "i25416", "write_notes": True}
    assert new["ai"] == {"provider": "anthropic", "api_key": "sk-ant-key", "level": "recommended", "model": ""}
    assert new["telegram"] == {"bot_token": "123:abc", "chat_id": 24440558}
    assert new["coach"] == {"language": "Nederlands", "timezone": "Europe/Amsterdam"}
    assert new["team"] == ["analyst", "recovery", "run"]
    assert new["wellbeing_days"] == ["mon"]
    assert new["ignore_types"] == ["Walk", "Yoga"]
    assert new["planning"] == {
        "meeting_time": "18:00", "long_session_minutes": 120,
        "morning_time": "08:00",  # untouched old default 06:30 -> new default
        "wellbeing_time": "07:00",  # changed by the user -> kept
        "missed_check_time": "", "reminder_hours": 2, "plan_review": "all at once",
        "poll_minutes": 25,  # untouched old default 10 -> new default
    }
    assert new["targets"] == {"swim": "pace zone", "bike": "power range", "run": "pace range",
                              "heart_rate_guidance": False}
    assert not config.is_legacy(new)


def test_migrate_odd_values():
    old = {**OLD_09, "language": "dutch", "timezone": "Asia/Kolkata", "model": "claude-opus-4-8",
           "run_target": "heart_rate", "plan_review": "one_by_one"}
    new = config.migrate(old)
    check(ADDON["schema"], new)
    assert new["coach"] == {"language": "Nederlands", "timezone": "auto"}
    assert new["ai"]["model"] == "claude-opus-4-8"  # not in the levels: kept as own model
    assert new["targets"]["run"] == "heart rate zone"
    assert new["planning"]["plan_review"] == "session by session"


def test_new_values_win_over_legacy():
    stored = {**OLD_09, "ai": {"provider": "mistral", "api_key": "new-key", "level": "cheaper", "model": ""}}
    new = config.migrate(stored)
    assert new["ai"] == {"provider": "mistral", "api_key": "new-key", "level": "cheaper", "model": ""}
    assert new["telegram"]["chat_id"] == 24440558


class FakeSupervisor:
    def __init__(self, stored):
        self.stored, self.saved = stored, None

    def stored_options(self):
        return self.stored

    def save_options(self, options):
        check(ADDON["schema"], options)  # the Supervisor rejects invalid options
        self.saved = options


@pytest.fixture
def addon_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(config, "OPTIONS_PATH", str(tmp_path / "options.json"))
    monkeypatch.setenv("TZ", "Europe/Brussels")
    return tmp_path


def test_upgrade_from_09_in_home_assistant(addon_dir, monkeypatch):
    # After the update Home Assistant still stores the 0.9 options, but options.json only has known keys.
    options_json = supervisor_options_json(OLD_09)
    check(ADDON["schema"], options_json)  # so the add-on starts
    assert "telegram_bot_token" not in json.dumps(options_json)
    (addon_dir / "options.json").write_text(json.dumps(options_json))
    sup = FakeSupervisor({**ADDON["options"], **OLD_09})
    monkeypatch.setattr(config.Supervisor, "from_env", classmethod(lambda cls: sup))

    cfg = config.load()

    assert (cfg.telegram_bot_token, cfg.telegram_chat_id) == ("123:abc", 24440558)
    assert (cfg.intervals_api_key, cfg.intervals_athlete_id) == ("iv-key", "i25416")
    assert (cfg.ai_api_key, cfg.model, cfg.language, cfg.timezone) == ("sk-ant-key", "claude-opus-5-5",
                                                                       "Nederlands", "Europe/Amsterdam")
    assert cfg.long_session_minutes == 120 and cfg.meeting_time == "18:00" and cfg.plan_review == "all_at_once"
    assert cfg.team == ["analyst", "recovery", "run"] and cfg.missed_check_time == ""
    assert sup.saved and not config.is_legacy(sup.saved)
    backup = json.loads((addon_dir / config.LEGACY_BACKUP).read_text())
    assert backup["anthropic_api_key"] == "sk-ant-key"
    assert oct(os.stat(addon_dir / config.LEGACY_BACKUP).st_mode)[-3:] == "600"

    # Next start: Home Assistant now stores the new layout, nothing is converted again.
    (addon_dir / "options.json").write_text(json.dumps(supervisor_options_json(sup.saved)))
    sup2 = FakeSupervisor({**ADDON["options"], **sup.saved})
    monkeypatch.setattr(config.Supervisor, "from_env", classmethod(lambda cls: sup2))
    cfg2 = config.load()
    assert sup2.saved is None
    assert cfg2 == cfg


def test_save_failure_still_starts(addon_dir, monkeypatch):
    (addon_dir / "options.json").write_text(json.dumps(supervisor_options_json(OLD_09)))
    sup = FakeSupervisor({**ADDON["options"], **OLD_09})
    sup.save_options = lambda options: (_ for _ in ()).throw(RuntimeError("denied"))
    monkeypatch.setattr(config.Supervisor, "from_env", classmethod(lambda cls: sup))
    assert config.load().ai_api_key == "sk-ant-key"


def test_fresh_install_auto_timezone(addon_dir, monkeypatch):
    opts = json.loads(json.dumps(ADDON["options"]))
    opts["intervals"]["api_key"] = opts["ai"]["api_key"] = "k"
    opts["telegram"]["bot_token"] = "t"
    (addon_dir / "options.json").write_text(json.dumps(opts))
    monkeypatch.setattr(config.Supervisor, "from_env", classmethod(lambda cls: None))
    cfg = config.load()
    assert cfg.timezone == "Europe/Brussels" and cfg.poll_minutes == 25 and cfg.morning_time == "08:00"


def test_missing_keys_dont_stop_the_add_on(addon_dir, monkeypatch):
    # Since 1.1 the panel shows what is missing; Telegram isn't needed at all.
    (addon_dir / "options.json").write_text(json.dumps(ADDON["options"]))
    monkeypatch.setattr(config.Supervisor, "from_env", classmethod(lambda cls: None))
    assert config.missing_settings(config.load()) == ["intervals", "ai"]


def test_no_heart_rate_means_no_heart_rate_targets():
    opts = json.loads(json.dumps(ADDON["options"]))
    opts["targets"].update(run="heart rate zone", heart_rate_guidance=False)
    assert config.from_options(opts).run_target == "pace range"


# 0.11 stored the model as a Claude model ID; 0.12 uses a level.
OPTIONS_011 = {**config.DEFAULTS,
               "intervals": {"api_key": "iv-key", "athlete_id": "i25416", "write_notes": True},
               "ai": {"provider": "anthropic", "api_key": "sk-ant-key", "model": "claude-sonnet-5-5"},
               "telegram": {"bot_token": "123:abc", "chat_id": 24440558}}


def test_upgrade_from_011(addon_dir, monkeypatch):
    stored = {**ADDON["options"], **OPTIONS_011}
    stored["ai"] = {**ADDON["options"]["ai"], **OPTIONS_011["ai"]}  # the Supervisor merges defaults into groups
    check(ADDON["schema"], stored)  # the add-on starts
    (addon_dir / "options.json").write_text(json.dumps(supervisor_options_json(stored)))
    sup = FakeSupervisor(stored)
    monkeypatch.setattr(config.Supervisor, "from_env", classmethod(lambda cls: sup))
    cfg = config.load()
    assert (cfg.ai_provider, cfg.model) == ("anthropic", "claude-sonnet-5-5")
    assert sup.saved["ai"] == {"provider": "anthropic", "api_key": "sk-ant-key", "level": "cheaper", "model": ""}
    assert sup.saved["telegram"]["chat_id"] == 24440558


@pytest.mark.parametrize("provider", list(config.PROVIDERS))
@pytest.mark.parametrize("level", config.LEVELS)
def test_every_provider_and_level_has_a_model(provider, level):
    opts = json.loads(json.dumps(ADDON["options"]))
    opts["ai"].update(provider=provider, level=level)
    check(ADDON["schema"], opts)
    assert config.from_options(opts).model == config.PROVIDERS[provider]["models"][level][0]


def test_own_model_wins():
    opts = json.loads(json.dumps(ADDON["options"]))
    opts["ai"].update(provider="mistral", model="magistral-medium-latest")
    assert config.from_options(opts).model == "magistral-medium-latest"


def test_long_session_90_becomes_automatic():
    opts = json.loads(json.dumps(ADDON["options"]))
    opts["planning"]["long_session_minutes"] = 90
    new, changed = config.upgrade_options(opts)
    assert changed and new["planning"]["long_session_minutes"] == 0
    opts["planning"]["long_session_minutes"] = 120  # your own choice stays
    assert config.upgrade_options(opts) == (opts, False)
    check(ADDON["schema"], new)
