"""Roles and sports in one register (1.2), and upgrading from 1.1 without anyone noticing."""

import copy

from coach import config, prompts, roles
from coach.datapack import SPORT_GROUP
from test_config import ADDON, check, supervisor_options_json

# The options Home Assistant stored for a 1.1.1 install that never changed the team (shallow-merged by the Supervisor).
STORED_111 = {k: copy.deepcopy(v) for k, v in config.DEFAULTS.items() if k != "on_demand"}
STORED_111["team"] = ["analyst", "recovery", "nutrition", "swim", "bike", "run", "triathlon"]
STORED_111["intervals"].update(api_key="iv", athlete_id="i1")
STORED_111["ai"].update(api_key="sk")


def test_team_schema_matches_register():
    assert ADDON["schema"]["team"] == [f"list({'|'.join(config.TEAM_SCHEMA_ROLES)})"]
    assert set(config.ROLES) == set(roles.ROLES)
    assert "triathlon" in config.TEAM_SCHEMA_ROLES  # stored settings of 1.1 stay valid


def test_targets_match_register():
    for sport, choices in roles.target_choices().items():
        assert ADDON["schema"]["targets"][sport] == f"list({'|'.join(choices)})"
        assert ADDON["options"]["targets"][sport] == roles.SPORTS[sport].default_target
        assert set(prompts.TARGET_RULES[sport]) == set(choices)


def test_every_sport_has_a_coach():
    for sport in roles.SPORTS.values():
        assert roles.ROLES[sport.coach].sport == sport.id


def test_sport_groups_as_before():
    assert SPORT_GROUP["VirtualRide"] == "bike" and SPORT_GROUP["TrailRun"] == "run"
    assert SPORT_GROUP["OpenWaterSwim"] == "swim" and SPORT_GROUP["Workout"] == "strength"
    assert SPORT_GROUP["Yoga"] == "mobility"
    assert prompts.RACE["properties"]["sport"]["enum"] == ["Swim", "Ride", "Run", "Triathlon", "Other"]


def test_head_coach_does_the_triathlon_work():
    assert "triathlon" not in roles.ROLES
    assert "bricks" in prompts.HEAD_COACH and "{sports}" not in prompts.HEAD_COACH_TASK
    # minutes of old meetings still show the triathlon coach
    assert roles.title_emoji("triathlon") == ("Triathlon coach", "🏅")


def test_upgrade_from_111_is_valid_and_quiet():
    options = supervisor_options_json(STORED_111)
    check(ADDON["schema"], options)  # Home Assistant still starts the app
    cfg = config.from_options(options)
    assert cfg.team == ["analyst", "recovery", "nutrition", "swim", "bike", "run"]
    assert cfg.on_demand is True
    # nothing is rewritten on disk just by starting
    assert config.upgrade_options(STORED_111) == (STORED_111, False)


def test_upgrade_other_athlete_settings():
    settings = config.athlete_part(STORED_111)
    del settings["on_demand"]
    settings["team"] = ["recovery", "triathlon", "mental"]
    cfg = config.from_options(config.for_athlete(STORED_111, settings))
    assert cfg.team == ["recovery", "mental"] and cfg.on_demand


def test_panel_save_keeps_other_settings():
    old = config.athlete_part(STORED_111)
    new, errors = config.clean_settings({"team": ["run", "triathlon", "analyst"], "on_demand": False}, old)
    assert not errors
    assert new["team"] == ["analyst", "run"] and new["on_demand"] is False
    assert {k: v for k, v in new.items() if k not in ("team", "on_demand")} == \
        {k: v for k, v in old.items() if k not in ("team", "on_demand")}
    check(ADDON["schema"], {**STORED_111, **new})
