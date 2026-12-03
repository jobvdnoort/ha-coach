"""1.4.3: what matters is remembered: life-changing events for good, what the athlete said in passing for weeks."""

from datetime import timedelta

from coach import prompts
from test_logbook import TODAY, c, item, run  # noqa: F401  (fixture)
from test_panel import coach  # noqa: F401  (fixture)


def test_life_changing_event_is_never_forgotten(c):  # noqa: F811
    c.staff.apply_log([{**item(kind="life", title="Vader overleden", details="Begrafenis vrijdag"), "major": True}],
                      TODAY - timedelta(days=700), "chat")
    major_id = c.store.log_entries()[0]["id"]
    c.store.update_log(major_id, (TODAY - timedelta(days=650)).isoformat(), "Gaat weer beter", resolve=True)
    for i in range(60):  # lots of small things since, all over
        c.staff.apply_log([item(kind="illness", title=f"Verkoudheid {i}", details="snotneus")],
                          TODAY - timedelta(days=600 - i), "chat")
        e = c.store.log_entries(("active",))[-1]
        c.store.update_log(e["id"], (TODAY - timedelta(days=599 - i)).isoformat(), resolve=True)
    text = c.staff.log_text(TODAY)
    assert "Vader overleden" in text and "Begrafenis vrijdag" in text and "Gaat weer beter" in text
    assert "Life-changing events" in text
    assert "Verkoudheid 0:" not in text and "Verkoudheid 59" in text  # a cold drops off after a while
    run(c.send_log(c.bot))
    assert "⭐ Vader overleden" in c.bot.sent[-1][0]


def test_something_turns_out_serious(c):  # noqa: F811
    c.staff.apply_log([{**item(title="Pijn scheenbeen", details="na de 10 km"), "major": False}], TODAY, "chat")
    entry = c.store.log_entries()[0]
    assert not entry["major"]
    c.staff.apply_log([{**item(action="update", entry=entry["id"], title="Pijn scheenbeen",
                               details="Foto: stressfractuur"), "major": True}], TODAY, "chat")
    assert c.store.log_entry(entry["id"])["major"]
    assert "[life-changing] Pijn scheenbeen" in c.staff.log_text(TODAY)


def test_the_logbook_rules_explain_major():
    assert "major" in prompts.LOG_ITEM["required"]
    assert "a cold" in prompts.LOG_RULES and "broken bone" in prompts.LOG_RULES


def test_team_notes_of_four_weeks_are_all_seen(c):  # noqa: F811
    for i in range(35):  # several notes a day for almost three weeks
        c.staff.add_team_note(f"notitie {i}", TODAY - timedelta(days=20 - i // 2))
    text = c.staff.team_notes_text()
    assert "notitie 0" in text and "notitie 34" in text
    c.staff.add_team_note("veel later", TODAY + timedelta(days=100))
    assert [n["note"] for n in c.store.get("team_notes")] == ["veel later"]  # older than 90 days: gone
