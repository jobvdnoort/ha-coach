"""1.7: the coach sees what the athlete puts in intervals.icu himself: races, notes, own sessions, days off or ill, moved
and deleted sessions, and what they write with an activity or a day. And how each goal is going, measured every week."""

import json
import logging
import re
from datetime import date, timedelta

from . import prompts
from .datapack import GOAL_METRICS, NOTE_MARKER, SPORT_GROUP, coach_event_ids, event_days, metrics_snapshot

log = logging.getLogger(__name__)


class WatchMixin:
    """Part of Staff."""

    WATCH_BACK, WATCH_AHEAD = 7, 400  # days of the calendar that are watched (races are put in long before)
    OWN_MARKS = ("🏁", "🎯", "🧭", "🤒")  # what the coach writes himself
    AWAY = {"SICK": "illness", "INJURED": "injury", "HOLIDAY": "availability"}
    WRITTEN_MAX = 1500

    async def look_around(self, today: date) -> dict:
        """What the athlete did in intervals.icu since the last look. Returns {lines, races_gone, goals}: what to tell,
        races that disappeared from the calendar, and whether the races changed. Sessions that may have to change are
        queued (see queue_adapt). Costs an AI call only when the athlete wrote something."""
        out: dict = {"lines": [], "races_gone": [], "goals": False}
        first, last = (today - timedelta(days=self.WATCH_BACK)).isoformat(), (today + timedelta(days=self.WATCH_AHEAD)).isoformat()
        events = await self.iv.events(first, last)
        known: dict | None = self.store.get("seen_events")
        baseline = known is None  # the first look: only what matters for the road ahead, not everything that's there
        known = known or {}
        signals: list[str] = []
        texts = self.store.get("unread_texts", [])
        by_id = {str(e.get("id")): e for e in events if e.get("id") is not None}

        await self._own_sessions(by_id, today, signals)
        self._races_moved(by_id, today, out)

        own = coach_event_ids(self.store)
        linked = {str(r["event_id"]) for r in self.races() if r.get("event_id")}
        added: list[str] = []
        now: dict = {}
        for eid, e in by_id.items():
            if eid in own or self._coach_wrote(e):
                continue
            start, end = event_days(e)
            category = str(e.get("category") or "")
            facts = self._facts(e)
            now[eid] = facts
            if known.get(eid) == facts:
                continue
            if category.startswith("RACE"):
                if eid not in linked and start >= today.isoformat():
                    self._race_seen(e, out)
            elif category in self.AWAY:
                self._away_seen(eid, e, today, out)
            elif baseline or start < today.isoformat():
                continue
            elif category == "WORKOUT":
                added.append(f"{self.day_label(start)} {e.get('type') or ''} {e.get('name') or ''}"
                             f" {round((e.get('moving_time') or 0) / 60)} min" + (" (changed)" if eid in known else ""))
            else:
                text = ": ".join(x for x in (e.get("name"), e.get("description")) if x)
                if text.strip():
                    until = f" up to and including {end}" if end > start else ""
                    texts.append(f"In the calendar on {self.day_label(start)}{until} ({category.lower()}): {text}")
        for eid, facts in known.items():
            if eid not in by_id and facts[2] >= today.isoformat():
                if facts[1] < first:  # started before the days looked at: not seen isn't the same as removed
                    now[eid] = facts
                    continue
                if facts[0] == "WORKOUT":
                    signals.append(f"The athlete removed their own session of {self.day_label(facts[1])}: {facts[3]}.")
                elif facts[0] in self.AWAY:
                    self._away_gone(eid, today, signals)
        self._away_over(today)
        if added:
            more = f" and {len(added) - 15} more" if len(added) > 15 else ""
            signals.append("The athlete put these sessions in the calendar themselves (theirs, not yours): "
                           + "; ".join(added[:15]) + more + ".")
            out["lines"].append(self.t("📅 {n} session(s) you planned yourself: I take them into account.", n=len(added)))
        self.store.set("seen_events", now)

        texts += await self._written(today)
        self.store.set("unread_texts", texts[-20:])
        if signals:
            self.queue_adapt("\n".join(signals))
        await self._read_texts(today, out)
        return out

    @staticmethod
    def _facts(e: dict) -> list[str]:
        """What is remembered of an item of the athlete, to see whether they changed it."""
        return [str(e.get("category") or ""), *event_days(e), e.get("name") or "", e.get("description") or "", e.get("type") or ""]

    def own_seen(self, event_id: str, event: dict | None) -> None:
        """The coach moved or took out a session of the athlete's own because they asked: not news at the next look."""
        known = self.store.get("seen_events")
        if known is None:
            return
        known.pop(event_id, None)
        if event:
            known[event_id] = self._facts(event)
        self.store.set("seen_events", known)

    # --- the calendar is the plan ----------------------------------------------------------
    LEAD_DAYS = 14  # for these days the calendar in intervals.icu is what counts, read again for every conversation

    async def follow_calendar(self, today: date) -> None:
        """Brings what the coach remembers of his sessions in line with intervals.icu before he talks about them. A session
        the athlete moved or deleted is followed at once, and the days around it are looked at after the message."""
        try:
            events = await self.iv.events((today - timedelta(days=self.WATCH_BACK)).isoformat(),
                                          (today + timedelta(days=self.WATCH_AHEAD)).isoformat())
        except Exception:
            log.warning("Could not read the calendar before answering", exc_info=True)
            return
        signals: list[str] = []
        await self._own_sessions({str(e["id"]): e for e in events if e.get("id") is not None}, today, signals)
        if signals:
            self.queue_adapt("\n".join(signals))

    async def schedule_text(self, today: date, back: int = 0, detail: bool = False) -> str:
        """The sessions ahead for the coach. The coming two weeks come from intervals.icu itself, never from what the coach
        remembers; after that what he planned further ahead. `back`: also this many days before today."""
        first, last = (today - timedelta(days=back)).isoformat(), (today + timedelta(days=self.LEAD_DAYS)).isoformat()

        def line(day, sport, name, minutes, text, tag=""):
            steps = " | ".join(x.strip() for x in (text or "").split("\n") if x.strip())[:800] if detail else ""
            return " ".join(x for x in ("-", self.day_label(day), sport, name, f"{minutes} min" if minutes else "", tag) if x) \
                + (f": {steps}" if steps else "")
        rows = self.store.db.execute("SELECT * FROM workouts WHERE event_id IS NOT NULL AND date>=? ORDER BY date, id",
                                     (first,)).fetchall()
        mine = {w["event_id"]: w for w in rows}  # a fixed session can be in several plans, with the same event
        remembered = lambda ws: [line(w["date"], w["sport"], w["name"], w["duration_min"], w["description"],  # noqa: E731
                                      "(fixed)" if w["fixed"] else "") for w in ws]
        try:
            coach, near = coach_event_ids(self.store), []
            for e in sorted(await self.iv.events(first, last), key=lambda e: str(e.get("start_date_local") or "")):
                category, (start, end) = str(e.get("category") or ""), event_days(e)
                if category != "WORKOUT" and not category.startswith("RACE") and category not in self.AWAY:
                    continue
                w = mine.get(str(e.get("id")))
                tags = [category.lower() if category != "WORKOUT" else "", f"up to and including {end}" if end > start else "",
                        "fixed" if w and w["fixed"] else "", "" if str(e.get("id")) in coach else "put in by the athlete"]
                tag = ", ".join(x for x in tags if x)
                near.append(line(start, e.get("type") or "", e.get("name") or "", round((e.get("moving_time") or 0) / 60),
                                 e.get("description"), f"({tag})" if tag else ""))
            head = prompts.SCHEDULE_LIVE.format(first=self.day_label(first), last=self.day_label(last))
        except Exception:
            log.warning("Could not read the calendar for the sessions ahead", exc_info=True)
            near, head = remembered(w for w in mine.values() if w["date"] <= last), prompts.SCHEDULE_OFFLINE
        text = head + "\n" + ("\n".join(near) or "(no sessions)")
        later = remembered(w for w in mine.values() if w["date"] > last)
        if later:
            text += "\n\n" + prompts.SCHEDULE_LATER + "\n" + "\n".join(later)
        return text

    def _coach_wrote(self, e: dict) -> bool:
        """Something of the coach whose number isn't stored (yet): recognised by its mark, or by day and name."""
        name, (day, _) = (e.get("name") or "").strip(), event_days(e)
        if name.startswith(self.OWN_MARKS):
            return True
        if e.get("category") != "WORKOUT" or not name:
            return False
        rows = self.store.db.execute("SELECT name FROM workouts WHERE date=?", (day,)).fetchall()
        return any(name.lower().endswith(w["name"].lower()) for w in rows)

    async def _own_sessions(self, by_id: dict, today: date, signals: list[str]) -> None:
        """The coach's sessions the athlete moved or deleted: their decision, followed at once."""
        until = (today + timedelta(days=60)).isoformat()
        rows = {w["event_id"]: w for w in self.store.db.execute(
            "SELECT * FROM workouts WHERE event_id IS NOT NULL AND date>=? AND date<=? ORDER BY id",
            (today.isoformat(), until))}
        gone = [w for eid, w in rows.items() if eid not in by_id]
        if gone and not by_id:
            log.warning("The calendar came back empty; not reading that as %d deleted sessions", len(gone))
            return
        moved = [(w, event_days(by_id[eid])[0]) for eid, w in rows.items() if eid in by_id]
        moved = [(w, day) for w, day in moved if day and day != w["date"]]
        if gone:
            signals.append("The athlete deleted these sessions from the calendar themselves; don't put them back: "
                           + "; ".join(f"{self.day_label(w['date'])} {w['name']}" for w in gone) + ".")
            for w in gone:
                self._set_by_event(w["event_id"], approved=0, review_state="skipped", event_id=None)
        if moved:
            signals.append("The athlete moved these sessions themselves; leave them on their new day: " + "; ".join(
                f"{w['name']} from {self.day_label(w['date'])} to {self.day_label(day)}" for w, day in moved) + ".")
            for w, day in moved:
                self._set_by_event(w["event_id"], date=day, flex_until=None)

    # --- races ----------------------------------------------------------------------------
    def race_of_event(self, e: dict) -> dict:
        clock = str(e.get("start_date_local") or "")[11:16]
        meters = next((e[k] for k in ("distance", "distance_target") if isinstance(e.get(k), (int, float)) and e[k] > 0), None)
        letter = str(e.get("category"))[-1]
        return {"date": event_days(e)[0], "name": str(e.get("name") or self.t("Race")).lstrip("🏁 ").strip(),
                "sport": {v: k for k, v in self.RACE_TYPE.items() if k != "Other"}.get(e.get("type"), "Other"),
                "distance_km": round(meters / 1000, 1) if meters else None, "priority": letter if letter in "ABC" else "B",
                "goal": "", "start_time": "" if clock in ("", "00:00") else clock, "notes": e.get("description") or ""}

    def _race_seen(self, e: dict, out: dict) -> None:
        new = self.race_of_event(e)
        same_day = [r for r in self.races() if r["date"] == new["date"]]
        if not same_day:  # otherwise the coach knows it already, from the chat
            self.store_races([new])
        races = self.races()
        for r in races:
            if r["date"] == new["date"] and not r.get("event_id"):
                r["event_id"], r["dirty"] = str(e.get("id")), False
                break
        self.store.set("races", races)
        if same_day:
            return
        out["goals"] = True
        out["lines"].append(self.t("🏁 {name} on {day} ({p} race): it's in your goals now. What would you like to achieve "
                                   "there?", name=new["name"], day=self.t.day(new["date"]), p=new["priority"]))

    def _races_moved(self, by_id: dict, today: date, out: dict) -> None:
        races, changed = self.races(), False
        for r in races:
            eid = str(r.get("event_id") or "")
            if not eid or r.get("dirty") or r["date"] < today.isoformat() or not by_id:
                continue
            if eid not in by_id:
                if not r.get("gone_asked"):
                    r["gone_asked"] = changed = True
                    out["races_gone"].append({"event_id": eid, "name": r["name"], "date": r["date"]})
                continue
            day = event_days(by_id[eid])[0]
            if day and day != r["date"]:
                out["lines"].append(self.t("🏁 {name} moved to {day}: I'll plan towards that.", name=r["name"],
                                           day=self.t.day(day)))
                r["date"] = day
                out["goals"] = changed = True
        if changed:
            self.store.set("races", sorted(races, key=lambda r: r["date"]))

    def race_gone(self, event_id: str, cancelled: bool) -> dict | None:
        """The answer to 'your race is no longer in the calendar': it's off, or it goes back in."""
        races = self.races()
        race = next((r for r in races if str(r.get("event_id")) == event_id), None)
        if not race:
            return None
        if cancelled:
            races.remove(race)
        else:
            race["event_id"] = None
            race.pop("gone_asked", None)
        self.store.set("races", races)
        return race

    # --- ill, injured, away -------------------------------------------------------------------
    def _away_seen(self, eid: str, e: dict, today: date, out: dict) -> None:
        """A sick, injured or holiday period the athlete put in: into the logbook, so every coach plans around it."""
        kind = self.AWAY[e["category"]]
        start, end = event_days(e)
        links = self.store.get("calendar_log", {})
        entry = self.store.log_entry(links[eid]) if eid in links else None
        if end < today.isoformat():
            return  # over already
        period = self.t.day(start) + (f" – {self.t.day(end)}" if end > start else "")
        title = (e.get("name") or "").strip() or self.t({"illness": "Ill", "injury": "Injured", "availability": "Away"}[kind])
        if entry and entry["status"] == "active":
            self.store.set_log_period(entry["id"], start, end, today.isoformat())
        else:
            open_ones = [x for x in self.store.log_entries(("active",)) if x["kind"] == kind]
            same = next((x for x in open_ones if x["title"].lower() == title.lower()), None)
            if kind == "illness":
                same = same or (self.active_illness() if start <= today.isoformat() else None)
            if same:
                entry_id = same["id"]
                self.store.set_log_period(entry_id, min(start, same["start_date"] or start), end, today.isoformat())
            else:
                entry_id = self.store.add_log(start, kind, "active", title, (e.get("description") or "").strip(), end,
                                              "calendar")
            links[eid] = entry_id
            self.store.set("calendar_log", links)
            if kind == "illness":  # the athlete's own period is in the calendar: no second one
                sick = self.store.get("sick_events", {})
                sick.setdefault(str(entry_id), {"event": "", "end": end})
                self.store.set("sick_events", sick)
        out["lines"].append(f"{ {'illness': '🤒', 'injury': '🩹', 'availability': '🏖️'}[kind] } {title} · {period}")
        self.queue_adapt(f"The athlete put this in the calendar themselves ({kind}): {title}, {start} up to and including "
                         f"{end}. {e.get('description') or ''}")

    def _away_gone(self, eid: str, today: date, signals: list[str]) -> None:
        links = self.store.get("calendar_log", {})
        entry = self.store.log_entry(links.pop(eid)) if eid in links else None
        self.store.set("calendar_log", links)
        if entry and entry["status"] == "active":
            self.store.update_log(entry["id"], today.isoformat(), resolve=True)
            signals.append(f"The athlete took this out of the calendar, so it's over or doesn't go ahead ({entry['kind']}): "
                           f"{entry['title']}.")

    def _away_over(self, today: date) -> None:
        """A period the athlete set himself is over on the day after its last day."""
        for entry_id in self.store.get("calendar_log", {}).values():
            e = self.store.log_entry(entry_id)
            if e and e["status"] == "active" and e["kind"] in ("illness", "injury") and e.get("until") \
                    and e["until"] < today.isoformat():
                self.store.update_log(e["id"], today.isoformat(), resolve=True)
                self.queue_adapt(f"The period the athlete set for this is over ({e['kind']}): {e['title']}, until {e['until']}.")

    # --- what the athlete writes -----------------------------------------------------------------
    async def _written(self, today: date) -> list[str]:
        """New texts of the athlete with a day (wellness) or an activity, of the last week."""
        known: dict | None = self.store.get("seen_written")
        found: dict = {}
        since = (today - timedelta(days=self.WATCH_BACK)).isoformat()
        try:
            for w in await self.iv.wellness(since, today.isoformat()):
                if (w.get("comments") or "").strip():
                    found[f"day:{w.get('id')}"] = (f"With the day {self.day_label(str(w.get('id')))}", w["comments"].strip())
            acts = await self.iv.activities(since, today.isoformat())
        except Exception:
            log.warning("Could not read what the athlete wrote", exc_info=True)
            return []
        self._came_in_later(acts, today)
        for a in acts:
            text = self._own_words(a)
            row = self.store.activity(str(a.get("id")))
            if text and not (row and row["state"] == "queued"):  # a new session is asked about; its text goes along
                found[f"act:{a['id']}"] = (f"With the session {a.get('name')} of {self.day_label((a.get('start_date_local') or '')[:10])}",
                                           text)
        self.store.set("seen_written", {k: v[1] for k, v in found.items()})
        if known is None:
            return []
        return [f"{where}: {text[:self.WRITTEN_MAX]}" for k, (where, text) in found.items() if known.get(k) != text]

    @staticmethod
    def _own_words(a: dict) -> str:
        return (a.get("description") or "").split(NOTE_MARKER)[0].strip()

    def words_known(self, a: dict) -> None:
        """The check-in about this session already took along what the athlete wrote with it."""
        if self._own_words(a):
            self.store.set("seen_written", {**(self.store.get("seen_written") or {}), f"act:{a['id']}": self._own_words(a)})

    def _came_in_later(self, acts: list[dict], today: date) -> None:
        """A 'missed' session that was logged afterwards (by hand, or a late sync) isn't missed."""
        done: dict = {}
        for a in acts:
            key = ((a.get("start_date_local") or "")[:10], SPORT_GROUP.get(a.get("type") or "", a.get("type")))
            done[key] = done.get(key, 0) + 1
        since = (today - timedelta(days=self.WATCH_BACK)).isoformat()
        missed = self.store.missed_since(since)
        for key in {(w["date"], SPORT_GROUP.get(w["sport"], w["sport"])) for w in missed}:
            planned = [w for w in self.store.scheduled_on(key[0]) if SPORT_GROUP.get(w["sport"], w["sport"]) == key[1]]
            if done.get(key, 0) >= max(1, len(planned)):
                for w in missed:
                    if (w["date"], SPORT_GROUP.get(w["sport"], w["sport"])) == key:
                        self.store.update_workout(w["id"], missed_asked=2)

    async def _read_texts(self, today: date, out: dict) -> None:
        """The head coach reads what the athlete wrote: into the logbook, the team notes and the goals, and the sessions
        ahead when it matters for them. Kept for the next look when the AI can't be reached."""
        texts = self.store.get("unread_texts", [])
        if not texts:
            return
        task = prompts.WRITTEN_TASK.format(today=self.day_label(today.isoformat()), language=self.language,
                                           texts="\n".join(f"- {t}" for t in texts), log_rules=prompts.LOG_RULES)
        try:
            result = await self.llm.json(self.system(), [{"role": "user", "content": task}], prompts.WRITTEN_SCHEMA,
                                         effort="low", max_tokens=2500)
        except Exception:
            log.warning("Could not read what the athlete wrote; trying again later", exc_info=True)
            return
        self.store.delete("unread_texts")
        self.add_team_note(str(result.get("team_note") or ""), today)
        self.add_profile_note(result.get("profile_note"), today, "intervals.icu")
        saved = self.apply_log(result.get("log") or [], today, "calendar")
        self.record_progress(result.get("goal_progress") or [], today)
        change = str(result.get("change_request") or "").strip()
        if change:
            self.queue_adapt("From what the athlete wrote in intervals.icu: " + change)
        reply = str(result.get("reply") or "").strip()
        if reply:
            out["lines"].append(reply)
        if saved:
            out["lines"].append(self.log_confirmation(saved))
        out["new_goal"] = str(result.get("new_goal") or "").strip()

    # --- how the goals are going ------------------------------------------------------------------------
    TRACK_DAYS = 7
    TRACK_METRIC = (("weight_kg", ("weight", "gewicht")), ("bike_ftp_w", ("ftp",)),
                    ("resting_hr", ("resting", "rusthartslag", "rustpols")))

    async def track_goals(self, today: date) -> None:
        """Once a week the numbers of every goal, so progress is measured and not only told."""
        track = self.store.get("goal_track", {})
        goals = self.active_goals()
        due = [g for g in goals if not track.get(g["id"])
               or track[g["id"]][-1]["date"] <= (today - timedelta(days=self.TRACK_DAYS)).isoformat()]
        if not due:
            return
        now = await metrics_snapshot(self.iv, today)
        for g in due:
            keys = GOAL_METRICS.get(g.get("kind"), GOAL_METRICS["other"])
            metrics = {k: now[k] for k in keys if k in now}
            if metrics:
                track[g["id"]] = (track.get(g["id"], []) + [{"date": today.isoformat(), "metrics": metrics}])[-60:]
        self.store.set("goal_track", track)

    def _tracked_metric(self, g: dict) -> str:
        what = f"{g.get('measure') or ''} {g.get('target_value') or ''}".lower()
        for key, words in self.TRACK_METRIC:
            if any(w in what for w in words):
                return key
        return "weight_kg" if g.get("kind") == "weight" else ""

    def goal_schedule(self, g: dict, today: date) -> dict | None:
        """Where the athlete is against a straight line from start to target: {metric, now, expected, target, state}.
        None when the goal has no number, date or measurement to compare."""
        key = self._tracked_metric(g)
        start = g.get("start") or {}
        first = (start.get("metrics") or {}).get(key)
        rows = [r for r in self.store.get("goal_track", {}).get(g.get("id"), []) if key in r["metrics"]]
        number = re.search(r"\d+(?:[.,]\d+)?", str(g.get("target_value") or g.get("target") or ""))
        if not key or not isinstance(first, (int, float)) or not rows or not number:
            return None
        target, now = float(number.group().replace(",", ".")), rows[-1]["metrics"][key]
        try:
            begin, end = date.fromisoformat(start["date"]), date.fromisoformat((g.get("target_date") or "")[:10])
        except (KeyError, ValueError):
            return None
        # "5 kg less" isn't a value on the scale: then there is nothing sensible to compare.
        if end <= begin or target == first or not 0.6 * first <= target <= 1.6 * first:
            return None
        share = min(1.0, max(0.0, (today - begin).days / (end - begin).days))
        expected = first + (target - first) * share
        ahead = (now - expected) * (1 if target > first else -1)
        margin = abs(target - first) * 0.1
        state = "ahead" if ahead > margin else "behind" if ahead < -margin else "on schedule"
        return {"metric": key, "now": now, "expected": round(expected, 1), "target": target, "state": state}

    def track_text(self, g: dict, today: date) -> list[str]:
        """For the coaches: the measured course of a goal."""
        rows = self.store.get("goal_track", {}).get(g.get("id"), [])
        lines = []
        if rows:
            picked = rows[-1:] if len(rows) == 1 else [rows[max(0, len(rows) - 5)], rows[-1]]
            lines.append("   Measured: " + " -> ".join(
                f"{r['date']} " + json.dumps(r["metrics"], ensure_ascii=False).strip("{}").replace('"', "") for r in picked))
        s = self.goal_schedule(g, today)
        if s:
            lines.append(f"   Against the schedule: {s['metric']} {s['now']}, a straight line to {s['target']:g} would be at "
                         f"{s['expected']:g} now: {s['state'].upper()}")
        return lines
