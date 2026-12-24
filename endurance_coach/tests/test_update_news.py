"""1.8: after an update the coach says once what's new, in one message and at a decent moment."""

from pathlib import Path

import pytest
import yaml

from coach.coaching import NEWS
from test_coach_plans import TODAY, day, last_buttons, new_coach, race, run, with_plan
from test_intake_team import texts


def updated(tmp_path, review="the coach plans"):
    """An athlete who was already coached, on the first start of the new version."""
    c = new_coach(tmp_path, review)
    c.morning_to_come = lambda: False
    c.store.set("profile", "Loopt drie keer per week")
    c.store.set("greeted", True)
    c.store.set("initialized", True)
    with_plan(c)
    c.notice_update()
    return c


@pytest.fixture
def c(tmp_path):
    return updated(tmp_path)


def said(c, job):
    n = len(texts(c))
    run(job(c.ctx()))
    return texts(c)[n:]


def test_told_once_right_after_the_update(c):
    first = said(c, c.poll_job)
    assert len(first) == 1 and f"bijgewerkt naar versie {NEWS}" in first[0] and "sorry voor de verwarring" in first[0]
    assert all(x in first[0] for x in ("/seizoen", "/doelen", "/profiel", "intervals.icu"))
    assert last_buttons(c) == []  # this coach plans already
    assert "sorry voor de verwarring" in c.store.recent_chat(5)[-1]["content"]  # so "what's that test?" is understood
    c.notice_update()  # the next restart
    assert not any("bijgewerkt" in x for x in said(c, c.poll_job) + said(c, c.morning_job))


def test_with_the_question_whether_the_coach_may_plan(tmp_path):
    c = updated(tmp_path, "session by session")
    first = said(c, c.poll_job)
    assert len(first) == 1 and "Zal ik dat doen?" in first[0] and last_buttons(c) == ["pv:yes", "pv:no"]
    assert c.coach_plans_offer() == ("", [])


@pytest.mark.parametrize("moment", ["night", "before the morning message", "in the middle"])
def test_otherwise_in_the_one_morning_message(c, moment):
    c.cfg.wellbeing_days = []
    c.store.set("coach_week", "2026-W52")
    if moment == "night":
        c.quiet_now = lambda: True
    elif moment == "in the middle":
        c.in_the_middle = lambda: True
    else:
        c.morning_to_come = lambda: True
    assert not any("bijgewerkt" in x for x in said(c, c.poll_job))
    morning = said(c, c.morning_job)
    assert len(morning) == 1 and "bijgewerkt" in morning[0]


def test_not_on_race_day(c):
    race(c, 0)
    assert not any("bijgewerkt" in x for x in said(c, c.poll_job)) and c.store.get("news_due")
    c.store.set("races", [])
    assert "bijgewerkt" in said(c, c.poll_job)[0]


def test_a_new_athlete_isnt_told_about_an_update(tmp_path):
    c = new_coach(tmp_path)
    c.notice_update()
    c.store.set("profile", "Net begonnen")  # the intake is done
    c.notice_update()
    assert not c.store.get("news_due") and c.news_text() == ""


def test_the_start_of_the_coach_notices_it(tmp_path):
    c = new_coach(tmp_path)
    c.store.set("profile", "Loopt")
    c.cfg.ai_api_key = ""  # stops right after
    run(c.start())
    assert c.store.get("news_due") and c.store.get("news_seen") == NEWS


def test_the_news_is_about_this_version():
    version = yaml.safe_load((Path(__file__).parents[1] / "config.yaml").read_text())["version"]
    assert version.startswith(NEWS + "."), "a new version: is there news to tell (see NEWS in coaching.py)?"
    assert day(0) == TODAY.isoformat()
