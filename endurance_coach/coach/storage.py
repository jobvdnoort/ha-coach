"""SQLite storage in /data (included in Home Assistant backups)."""

import json
import os
import sqlite3
import time
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS activities (
    id TEXT PRIMARY KEY,
    start_local TEXT,
    type TEXT,
    name TEXT,
    moving_time INTEGER,
    state TEXT,              -- seen | queued | asked | followup | done | skipped
    asked_at REAL,
    checkin_json TEXT,
    followup_question TEXT
);
CREATE TABLE IF NOT EXISTS chat (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role TEXT, content TEXT, ts REAL
);
CREATE TABLE IF NOT EXISTS plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at REAL,
    start_date TEXT, end_date TEXT,
    report TEXT, week_focus TEXT,
    pack_json TEXT, minutes_json TEXT,
    status TEXT              -- draft | written | discarded | superseded
);
CREATE TABLE IF NOT EXISTS workouts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id INTEGER, date TEXT, sport TEXT, name TEXT,
    duration_min INTEGER, description TEXT, purpose TEXT,
    approved INTEGER DEFAULT 1, event_id TEXT
);
CREATE TABLE IF NOT EXISTS meetings (week_key TEXT PRIMARY KEY, held_at REAL, plan_id INTEGER);
-- v0.11: the conversation as you see it, shown in the Home Assistant panel (rev changes on every insert/update)
CREATE TABLE IF NOT EXISTS conversation (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL, role TEXT, text TEXT, buttons TEXT, tg_message_id INTEGER, rev INTEGER
);
CREATE INDEX IF NOT EXISTS conversation_rev ON conversation(rev);
-- v0.14: the athlete's logbook, kept for years (never trimmed)
CREATE TABLE IF NOT EXISTS athlete_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    start_date TEXT, kind TEXT, status TEXT, title TEXT, details TEXT,
    until TEXT, resolved_date TEXT, updates TEXT, source TEXT, last_news TEXT
);
-- 1.4: the training diary: what went well and less well, comparisons and reflections, kept for years (never trimmed)
CREATE TABLE IF NOT EXISTS diary (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    day TEXT, kind TEXT, title TEXT, text TEXT, key TEXT, source TEXT, ts REAL
);
CREATE INDEX IF NOT EXISTS diary_day ON diary(day);
"""


class Store:
    def __init__(self, data_dir: str):
        os.makedirs(data_dir, exist_ok=True)
        self.db = sqlite3.connect(os.path.join(data_dir, "coach.db"), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        # v0.3: flexible / optional sessions
        cols = {r["name"] for r in self.db.execute("PRAGMA table_info(workouts)")}
        for col, ddl in [("flex_until", "TEXT"), ("optional", "INTEGER DEFAULT 0"), ("condition", "TEXT"),
                         ("advised_on", "TEXT"), ("fixed", "INTEGER DEFAULT 0"),
                         ("review_state", "TEXT"), ("removed_by", "INTEGER")]:
            if col not in cols:
                self.db.execute(f"ALTER TABLE workouts ADD COLUMN {col} {ddl}")
        if "missed_asked" not in cols:
            self.db.execute("ALTER TABLE workouts ADD COLUMN missed_asked INTEGER DEFAULT 0")
        # v0.9: one reminder for an unanswered training check-in
        if "reminded_at" not in {r["name"] for r in self.db.execute("PRAGMA table_info(activities)")}:
            self.db.execute("ALTER TABLE activities ADD COLUMN reminded_at REAL")
        # 1.4.3: life-changing events (a death, a birth, a broken bone) are always remembered
        if "major" not in {r["name"] for r in self.db.execute("PRAGMA table_info(athlete_log)")}:
            self.db.execute("ALTER TABLE athlete_log ADD COLUMN major INTEGER DEFAULT 0")
        self.db.commit()
        if not self.get("migrated:removed_by"):
            self._backfill_removed_by()
            self.set("migrated:removed_by", True)

    def _backfill_removed_by(self) -> None:
        """Before 1.0.1 the bot forgot which calendar workouts it removed for a newer plan. Find them back: they
        were on the calendar when that plan was made (its data pack) and have no calendar event anymore."""
        for kv in self.db.execute("SELECT key FROM kv WHERE key LIKE 'cleared:%'").fetchall():
            new_id = int(kv["key"].split(":")[1])
            plan = self.plan(new_id)
            if not plan:
                continue
            try:
                seen = json.loads(plan["pack_json"] or "{}").get("already_on_calendar_in_plan_window", [])
            except ValueError:
                continue
            # Each session that was on the calendar matches at most one workout: the newest version.
            candidates = self.db.execute(
                "SELECT * FROM workouts WHERE plan_id<? AND event_id IS NULL AND removed_by IS NULL AND approved=1 "
                "AND date>=? AND date<=? ORDER BY plan_id DESC, id", (new_id, plan["start_date"], plan["end_date"])
            ).fetchall()
            taken = set()
            for e in seen:
                name = (e.get("name") or "").lower()
                for w in candidates:
                    if w["id"] not in taken and w["date"] == e.get("date") and name.endswith(w["name"].lower()):
                        taken.add(w["id"])
                        self.db.execute("UPDATE workouts SET removed_by=? WHERE id=?", (new_id, w["id"]))
                        break
        self.db.commit()

    # --- key/value -------------------------------------------------------
    def get(self, key: str, default: Any = None) -> Any:
        row = self.db.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
        return json.loads(row["value"]) if row else default

    def set(self, key: str, value: Any) -> None:
        self.db.execute(
            "INSERT INTO kv(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, json.dumps(value)),
        )
        self.db.commit()

    def delete(self, key: str) -> None:
        self.db.execute("DELETE FROM kv WHERE key=?", (key,))
        self.db.commit()

    # --- profile: every earlier version is kept, so tidying it never loses anything ----------
    PROFILE_VERSIONS = 200

    def set_profile(self, text: str, reason: str = "") -> None:
        old = self.get("profile")
        if old == text:
            return
        if old:
            history = self.get("profile_history", [])
            history.append({"ts": time.time(), "profile": old, "reason": reason})
            self.set("profile_history", history[-self.PROFILE_VERSIONS:])
        self.set("profile", text)

    # --- training diary (kept for years) -----------------------------------
    def add_diary(self, day: str, kind: str, title: str, text: str, key: str = "", source: str = "") -> int:
        cur = self.db.execute("INSERT INTO diary(day, kind, title, text, key, source, ts) VALUES(?, ?, ?, ?, ?, ?, ?)",
                              (day, kind, title, text, key, source, time.time()))
        self.db.commit()
        return cur.lastrowid

    def append_diary(self, entry_id: int, text: str) -> None:
        row = self.db.execute("SELECT text FROM diary WHERE id=?", (entry_id,)).fetchone()
        if row:
            self.db.execute("UPDATE diary SET text=? WHERE id=?", (f"{row['text']}\n\n{text}".strip(), entry_id))
            self.db.commit()

    def diary_has(self, key: str) -> bool:
        return bool(key) and self.db.execute("SELECT 1 FROM diary WHERE key=?", (key,)).fetchone() is not None

    def diary_entries(self, kinds: tuple = (), since: str = "", limit: int = 0) -> list[dict]:
        sql, args = "SELECT * FROM diary WHERE day>=?", [since]
        if kinds:
            sql += f" AND kind IN ({','.join('?' * len(kinds))})"
            args += list(kinds)
        sql += " ORDER BY day DESC, id DESC" + (f" LIMIT {int(limit)}" if limit else "")
        return [dict(r) for r in reversed(self.db.execute(sql, args).fetchall())]

    def last_diary(self, kinds: tuple) -> dict | None:
        rows = self.diary_entries(kinds, limit=1)
        return rows[-1] if rows else None

    def missed_since(self, day: str) -> list[sqlite3.Row]:
        """Planned sessions the athlete was asked about because they weren't done (see the evening check)."""
        return self.db.execute("SELECT * FROM workouts WHERE missed_asked=1 AND date>=? ORDER BY date", (day,)).fetchall()

    # --- conversation (what the athlete sees, in Telegram and the panel) -------------
    def _next_rev(self) -> int:
        return (self.db.execute("SELECT MAX(rev) FROM conversation").fetchone()[0] or 0) + 1

    def log_message(self, role: str, text: str, buttons: list | None = None, tg_message_id: int | None = None) -> int:
        cur = self.db.execute(
            "INSERT INTO conversation(ts, role, text, buttons, tg_message_id, rev) VALUES(?, ?, ?, ?, ?, ?)",
            (time.time(), role, text, json.dumps(buttons) if buttons else None, tg_message_id, self._next_rev()))
        self.db.commit()
        return cur.lastrowid

    def set_message_buttons(self, log_id: int | None = None, tg_message_id: int | None = None,
                            buttons: list | None = None) -> None:
        where, arg = ("id=?", log_id) if log_id else ("tg_message_id=?", tg_message_id)
        if arg is None:
            return
        self.db.execute(f"UPDATE conversation SET buttons=?, rev=? WHERE {where}",
                        (json.dumps(buttons) if buttons else None, self._next_rev(), arg))
        self.db.commit()

    def message(self, log_id: int):
        return self.db.execute("SELECT * FROM conversation WHERE id=?", (log_id,)).fetchone()

    def messages_since(self, rev: int, limit: int = 300) -> list[dict]:
        if rev <= 0:  # first load: the most recent messages
            rows = self.db.execute("SELECT * FROM conversation ORDER BY id DESC LIMIT ?", (limit,)).fetchall()[::-1]
        else:
            rows = self.db.execute("SELECT * FROM conversation WHERE rev>? ORDER BY id", (rev,)).fetchall()
        return [{"id": r["id"], "ts": r["ts"], "role": r["role"], "text": r["text"], "rev": r["rev"],
                 "buttons": json.loads(r["buttons"]) if r["buttons"] else []} for r in rows]

    # --- logbook ------------------------------------------------------------------
    def _log_row(self, r) -> dict:
        d = dict(r)
        d["updates"] = json.loads(d["updates"] or "[]")
        return d

    def add_log(self, day: str, kind: str, status: str, title: str, details: str, until: str = "",
                source: str = "", major: bool = False) -> int:
        cur = self.db.execute(
            "INSERT INTO athlete_log(start_date, kind, status, title, details, until, updates, source, last_news, major) "
            "VALUES(?, ?, ?, ?, ?, ?, '[]', ?, ?, ?)",
            (day, kind, status, title, details, until or None, source, day, 1 if major else 0))
        self.db.commit()
        return cur.lastrowid

    def set_log_period(self, entry_id: int, start: str, until: str, day: str) -> None:
        self.db.execute("UPDATE athlete_log SET start_date=?, until=?, last_news=? WHERE id=?", (start, until, day, entry_id))
        self.db.commit()

    def set_log_major(self, entry_id: int) -> None:
        self.db.execute("UPDATE athlete_log SET major=1 WHERE id=?", (entry_id,))
        self.db.commit()

    def log_entry(self, entry_id: int) -> dict | None:
        r = self.db.execute("SELECT * FROM athlete_log WHERE id=?", (entry_id,)).fetchone()
        return self._log_row(r) if r else None

    def update_log(self, entry_id: int, day: str, text: str = "", resolve: bool = False) -> None:
        entry = self.log_entry(entry_id)
        if not entry:
            return
        updates = entry["updates"] + ([{"date": day, "text": text}] if text else [])
        status = "resolved" if resolve else entry["status"]
        self.db.execute("UPDATE athlete_log SET updates=?, status=?, resolved_date=?, last_news=? WHERE id=?",
                        (json.dumps(updates, ensure_ascii=False), status,
                         day if resolve else entry["resolved_date"], day, entry_id))
        self.db.commit()

    def log_entries(self, statuses: tuple = ("active", "lesson", "resolved")) -> list[dict]:
        rows = self.db.execute(
            f"SELECT * FROM athlete_log WHERE status IN ({','.join('?' * len(statuses))}) ORDER BY start_date, id",
            statuses).fetchall()
        return [self._log_row(r) for r in rows]

    def log_count(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM athlete_log").fetchone()[0]

    # --- activities / check-ins -----------------------------------------
    def has_activity(self, act_id: str) -> bool:
        return self.db.execute("SELECT 1 FROM activities WHERE id=?", (act_id,)).fetchone() is not None

    def add_activity(self, a: dict, state: str) -> None:
        self.db.execute(
            "INSERT OR IGNORE INTO activities(id, start_local, type, name, moving_time, state) VALUES(?,?,?,?,?,?)",
            (str(a["id"]), a.get("start_date_local"), a.get("type"), a.get("name"), a.get("moving_time") or 0, state),
        )
        self.db.commit()

    def activity(self, act_id: str) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM activities WHERE id=?", (act_id,)).fetchone()

    def set_activity_state(self, act_id: str, state: str, **fields: Any) -> None:
        sets = ["state=?"] + [f"{k}=?" for k in fields]
        self.db.execute(f"UPDATE activities SET {', '.join(sets)} WHERE id=?", (state, *fields.values(), act_id))
        self.db.commit()

    def pending_checkin(self) -> sqlite3.Row | None:
        return self.db.execute(
            "SELECT * FROM activities WHERE state IN ('asked','followup') ORDER BY start_local LIMIT 1"
        ).fetchone()

    def next_queued(self) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM activities WHERE state='queued' ORDER BY start_local LIMIT 1").fetchone()

    def checkins_since(self, start_local: str) -> dict[str, dict]:
        rows = self.db.execute(
            "SELECT id, checkin_json FROM activities WHERE checkin_json IS NOT NULL AND start_local >= ?",
            (start_local,),
        ).fetchall()
        return {r["id"]: json.loads(r["checkin_json"]) for r in rows}

    def latest_activity(self) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM activities ORDER BY start_local DESC LIMIT 1").fetchone()

    # --- chat history ----------------------------------------------------
    def delete_last_chat(self, role: str) -> None:
        self.db.execute("DELETE FROM chat WHERE id=(SELECT MAX(id) FROM chat WHERE role=?)", (role,))
        self.db.commit()

    def add_chat(self, role: str, content: str) -> None:
        self.db.execute("INSERT INTO chat(role, content, ts) VALUES(?,?,?)", (role, content, time.time()))
        self.db.execute("DELETE FROM chat WHERE id NOT IN (SELECT id FROM chat ORDER BY id DESC LIMIT 200)")
        self.db.commit()

    def athlete_spoke_since(self, ts: float) -> bool:
        return self.db.execute("SELECT 1 FROM chat WHERE role='user' AND ts > ? LIMIT 1", (ts,)).fetchone() is not None

    def chat_since(self, ts: float, limit: int = 30) -> list[dict]:
        """The coach's memory of the conversation since a moment, with times (oldest first)."""
        rows = self.db.execute("SELECT role, content, ts FROM chat WHERE ts >= ? ORDER BY id DESC LIMIT ?",
                               (ts, limit)).fetchall()
        return [{"role": r["role"], "content": r["content"], "ts": r["ts"]} for r in reversed(rows)]

    def recent_chat(self, n: int = 16) -> list[dict]:
        rows = self.db.execute("SELECT role, content FROM chat ORDER BY id DESC LIMIT ?", (n,)).fetchall()
        return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

    # --- plans -----------------------------------------------------------
    def create_plan(self, start: str, end: str, report: str, focus: str, pack: str, minutes: dict, workouts: list[dict]) -> int:
        # Only one draft per period: a newer plan replaces an unapproved one for the same days. A plan for a later
        # week leaves the draft of this week alone.
        self.db.execute("UPDATE plans SET status='superseded' WHERE status='draft' AND start_date<=? AND end_date>=?",
                        (end, start))
        cur = self.db.execute(
            "INSERT INTO plans(created_at, start_date, end_date, report, week_focus, pack_json, minutes_json, status) "
            "VALUES(?,?,?,?,?,?,?, 'draft')",
            (time.time(), start, end, report, focus, pack, json.dumps(minutes)),
        )
        plan_id = cur.lastrowid
        for w in workouts:
            self.db.execute(
                "INSERT INTO workouts(plan_id, date, sport, name, duration_min, description, purpose, flex_until, "
                "optional, condition, fixed, event_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (plan_id, w["date"], w["sport"], w["name"], w["duration_minutes"], w["description"], w["purpose"],
                 w.get("flexible_until") or None, int(bool(w.get("optional"))), w.get("optional_condition") or None,
                 int(bool(w.get("fixed"))), w.get("event_id") or None),
            )
        self.db.commit()
        return plan_id

    def plan(self, plan_id: int) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM plans WHERE id=?", (plan_id,)).fetchone()

    def latest_plan(self, statuses: tuple[str, ...] = ("draft", "written")) -> sqlite3.Row | None:
        q = f"SELECT * FROM plans WHERE status IN ({','.join('?' * len(statuses))}) ORDER BY id DESC LIMIT 1"
        return self.db.execute(q, statuses).fetchone()

    def active_plans(self, day: str) -> list[sqlite3.Row]:
        """The plans that still matter from `day` on (draft or written), oldest period first. A plan whose remaining
        days are all covered by a newer one (e.g. an earlier version) is left out."""
        rows = self.db.execute("SELECT * FROM plans WHERE status IN ('draft','written') AND end_date>=? ORDER BY id DESC",
                               (day,)).fetchall()
        kept: list[sqlite3.Row] = []
        for p in rows:
            first = max(p["start_date"], day)
            if not any(k["start_date"] <= first and k["end_date"] >= p["end_date"] for k in kept):
                kept.append(p)
        return sorted(kept, key=lambda p: (p["start_date"], p["id"]))

    def plan_covering(self, day: str) -> sqlite3.Row | None:
        """The newest draft or written plan whose days include `day`."""
        return self.db.execute("SELECT * FROM plans WHERE status IN ('draft','written') AND start_date<=? AND end_date>=? "
                               "ORDER BY id DESC LIMIT 1", (day, day)).fetchone()

    def set_plan_status(self, plan_id: int, status: str) -> None:
        self.db.execute("UPDATE plans SET status=? WHERE id=?", (status, plan_id))
        self.db.commit()

    def workouts(self, plan_id: int) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM workouts WHERE plan_id=? ORDER BY date, id", (plan_id,)).fetchall()

    def plan_sessions(self, plan) -> list[sqlite3.Row]:
        """What a plan holds now: once it's in the calendar without the sessions that were left out or taken out."""
        rows = self.workouts(plan["id"])
        if plan["status"] != "written":
            return rows
        return [w for w in rows if w["event_id"] or (w["approved"] and w["review_state"] != "skipped" and not w["removed_by"])]

    def workout(self, workout_id: int) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM workouts WHERE id=?", (workout_id,)).fetchone()

    def update_workout(self, workout_id: int, **fields: Any) -> None:
        sets = ", ".join(f"{k}=?" for k in fields)
        self.db.execute(f"UPDATE workouts SET {sets} WHERE id=?", (*fields.values(), workout_id))
        self.db.commit()

    def add_workout(self, plan_id: int, w: dict) -> int:
        """One more session in an existing plan."""
        cur = self.db.execute(
            "INSERT INTO workouts(plan_id, date, sport, name, duration_min, description, purpose) VALUES(?,?,?,?,?,?,?)",
            (plan_id, w["date"], w["sport"], w["name"], w["duration_minutes"], w["description"], w["purpose"]))
        self.db.commit()
        return cur.lastrowid

    def toggle_workout(self, workout_id: int) -> None:
        self.db.execute("UPDATE workouts SET approved = 1 - approved WHERE id=? AND event_id IS NULL", (workout_id,))
        self.db.commit()

    def set_event_id(self, workout_id: int, event_id: str) -> None:
        self.db.execute("UPDATE workouts SET event_id=? WHERE id=?", (event_id, workout_id))
        self.db.commit()

    def mark_removed(self, workout_id: int, by_plan: int) -> None:
        """The bot took this workout off the calendar for a newer plan; remembered so it can be put back."""
        self.db.execute("UPDATE workouts SET event_id=NULL, removed_by=? WHERE id=?", (by_plan, workout_id))
        self.db.commit()

    def removed_workouts(self, from_day: str) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM workouts WHERE removed_by IS NOT NULL AND event_id IS NULL AND date>=? "
                               "ORDER BY date, id", (from_day,)).fetchall()

    def forget_events(self, event_ids: list[str]) -> None:
        """These calendar events are gone (removed by hand in intervals.icu)."""
        self.db.executemany("UPDATE workouts SET event_id=NULL WHERE event_id=?", [(e,) for e in event_ids])
        self.db.commit()

    def flexible_on(self, day: str, until_at_least: str) -> list[sqlite3.Row]:
        """Calendar workouts scheduled on `day` whose window runs until `until_at_least` or later."""
        return self.db.execute(
            "SELECT * FROM workouts WHERE event_id IS NOT NULL AND date=? AND flex_until IS NOT NULL AND flex_until>=?",
            (day, until_at_least),
        ).fetchall()

    def scheduled_on(self, day: str) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM workouts WHERE event_id IS NOT NULL AND date=?", (day,)).fetchall()

    def move_workout(self, workout_id: int, day: str) -> None:
        self.db.execute("UPDATE workouts SET date=? WHERE id=?", (day, workout_id))
        self.db.commit()

    def optional_to_advise(self, day: str) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM workouts WHERE event_id IS NOT NULL AND optional=1 AND date=? "
            "AND (advised_on IS NULL OR advised_on<>?)", (day, day),
        ).fetchall()

    def mark_advised(self, workout_id: int, day: str) -> None:
        self.db.execute("UPDATE workouts SET advised_on=? WHERE id=?", (day, workout_id))
        self.db.commit()

    # --- meetings --------------------------------------------------------
    def meeting_held(self, week_key: str) -> bool:
        return self.db.execute("SELECT 1 FROM meetings WHERE week_key=?", (week_key,)).fetchone() is not None

    def record_meeting(self, week_key: str, plan_id: int) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO meetings(week_key, held_at, plan_id) VALUES(?,?,?)", (week_key, time.time(), plan_id)
        )
        self.db.commit()
