"""Turns raw intervals.icu data into a compact data pack the coaches read."""

import asyncio
import json
import logging
from collections import defaultdict
from datetime import date, datetime, timedelta

from . import roles
from .intervals import Intervals
from .storage import Store

log = logging.getLogger(__name__)

NOTE_MARKER = "— Coach log —"  # what the coach saves with an activity comes below this
FEEL_LABELS = {1: "Strong", 2: "Good", 3: "Normal", 4: "Poor", 5: "Weak"}
SPORT_GROUP = roles.activity_groups()  # intervals.icu activity type -> sport


def _r(x, n=1):
    return round(x, n) if isinstance(x, (int, float)) else None


def pace_str(a: dict) -> str | None:
    speed = a.get("average_speed") or (a["distance"] / a["moving_time"] if a.get("distance") and a.get("moving_time") else None)
    if not speed:
        return None
    group = SPORT_GROUP.get(a.get("type", ""), "")
    if group == "run":
        s = 1000 / speed
        return f"{int(s // 60)}:{int(s % 60):02d}/km"
    if group == "swim":
        s = 100 / speed
        return f"{int(s // 60)}:{int(s % 60):02d}/100m"
    return f"{speed * 3.6:.1f} km/h"


MAX_INTERVALS = 40


def summarize_intervals(a: dict) -> list[dict]:
    """The blocks of a session (work and recovery) as intervals.icu gives them, so a coach can judge the intervals
    themselves and not only the average over the whole session. Empty when there's no interval data."""
    out = []
    for i in a.get("icu_intervals") or []:
        if not isinstance(i, dict):
            continue
        block = {"type": a.get("type"), "distance": i.get("distance"), "moving_time": i.get("moving_time") or i.get("elapsed_time"),
                 "average_speed": i.get("average_speed")}
        item = {
            "kind": (i.get("type") or "").lower() or None,  # work / recovery / warmup / cooldown
            "label": i.get("label"),
            "km": _r((i.get("distance") or 0) / 1000, 2),
            "time": _mmss(block["moving_time"]) if block["moving_time"] else None,
            "pace_or_speed": pace_str(block),
            "avg_hr": _r(i.get("average_heartrate"), 0),
            "max_hr": _r(i.get("max_heartrate"), 0),
            "avg_power": _r(i.get("average_watts"), 0),
            "cadence": _r(i.get("average_cadence"), 0),
            "elevation_m": _r(i.get("total_elevation_gain"), 0),
        }
        out.append({k: v for k, v in item.items() if v not in (None, "", 0)})
    if len(out) > MAX_INTERVALS:  # e.g. very many auto-laps: the work blocks matter most
        work = [x for x in out if x.get("kind") == "work"]
        out = work[:MAX_INTERVALS] if work else out[:MAX_INTERVALS]
    return out


def summarize_activity(a: dict, checkin: dict | None = None) -> dict:
    out = {
        "id": str(a.get("id")),
        "date": (a.get("start_date_local") or "")[:16],
        "type": a.get("type"),
        "name": a.get("name"),
        "duration_min": _r((a.get("moving_time") or 0) / 60, 0),
        "distance_km": _r((a.get("distance") or 0) / 1000, 2),
        "pace_or_speed": pace_str(a),
        "load": a.get("icu_training_load"),
        "intensity": _r(a.get("icu_intensity")),
        "avg_hr": a.get("average_heartrate"),
        "max_hr": a.get("max_heartrate"),
        "avg_power": a.get("icu_average_watts"),
        "norm_power": a.get("icu_weighted_avg_watts"),
        "elevation_m": a.get("total_elevation_gain"),
        "indoor": a.get("trainer"),
        "feel": FEEL_LABELS.get(a.get("feel"), a.get("feel")),
        "rpe": a.get("icu_rpe") or a.get("perceived_exertion"),
        "notes": (a.get("description") or "")[:600] or None,
        "intervals": summarize_intervals(a) or None,
        "planned": a.get("_planned") or None,
        "athlete_checkin": checkin,
    }
    return {k: v for k, v in out.items() if v not in (None, "", 0) or k == "athlete_checkin" and v}


def weekly_totals(activities: list[dict]) -> list[dict]:
    weeks: dict[str, dict] = defaultdict(lambda: defaultdict(lambda: {"sessions": 0, "hours": 0.0, "km": 0.0, "load": 0}))
    for a in activities:
        d = datetime.fromisoformat(a["start_date_local"][:19]).date()
        monday = (d - timedelta(days=d.weekday())).isoformat()
        g = SPORT_GROUP.get(a.get("type", ""), "other")
        w = weeks[monday][g]
        w["sessions"] += 1
        w["hours"] += (a.get("moving_time") or 0) / 3600
        w["km"] += (a.get("distance") or 0) / 1000
        w["load"] += a.get("icu_training_load") or 0
    result = []
    for monday in sorted(weeks):
        sports = {g: {k: _r(v, 1) for k, v in vals.items()} for g, vals in weeks[monday].items()}
        result.append({
            "week_starting": monday,
            "total_hours": _r(sum(v["hours"] for v in weeks[monday].values())),
            "total_load": sum(v["load"] for v in weeks[monday].values()),
            "by_sport": sports,
        })
    return result


def monthly_totals(activities: list[dict]) -> list[dict]:
    months: dict[str, dict] = defaultdict(lambda: defaultdict(lambda: {"sessions": 0, "hours": 0.0, "km": 0.0}))
    for a in activities:
        g = SPORT_GROUP.get(a.get("type", ""), "other")
        m = months[a["start_date_local"][:7]][g]
        m["sessions"] += 1
        m["hours"] += (a.get("moving_time") or 0) / 3600
        m["km"] += (a.get("distance") or 0) / 1000
    return [
        {"month": k, "total_hours": _r(sum(v["hours"] for v in months[k].values())),
         "by_sport": {g: {kk: _r(vv, 1) for kk, vv in v.items()} for g, v in months[k].items()}}
        for k in sorted(months)
    ]


async def history_overview(iv: Intervals, today: date) -> dict:
    """Long-term picture for the intake: 12 months by month, the last 9 weeks by week, fitness trend."""
    acts = await iv.activities((today - timedelta(days=365)).isoformat(), today.isoformat())
    oldest_weeks = (today - timedelta(days=63)).isoformat()
    wellness = await iv.wellness(oldest_weeks, today.isoformat())
    fitness = [{"date": w.get("id"), "ctl": _r(w.get("ctl")), "atl": _r(w.get("atl"))}
               for w in wellness[::7] + wellness[-1:] if w.get("ctl") is not None]
    profile = await iv.athlete_profile()
    return {
        "today": today.isoformat(),
        "athlete_basics": summarize_basics(profile, today),
        "athlete_thresholds": summarize_thresholds(profile),
        "monthly_totals_last_12_months": monthly_totals(acts),
        "weekly_totals_last_9_weeks": weekly_totals([a for a in acts if a["start_date_local"][:10] >= oldest_weeks]),
        "fitness_trend_weekly": fitness,
        "activity_count_last_12_months": len(acts),
    }


def summarize_wellness(rows: list[dict]) -> list[dict]:
    keep = ["ctl", "atl", "rampRate", "weight", "restingHR", "hrv", "sleepScore", "sleepQuality", "avgSleepingHR",
            "soreness", "fatigue", "stress", "mood", "motivation", "injury", "readiness", "spO2", "kcalConsumed", "bodyFat", "hydration", "menstrualPhase", "comments"]
    out = []
    for w in rows:
        row = {"date": w.get("id")}
        for k in keep:
            if w.get(k) not in (None, ""):
                row[k] = _r(w[k]) if isinstance(w[k], float) else w[k]
        if w.get("ctl") is not None and w.get("atl") is not None:
            row["form_tsb"] = _r(w["ctl"] - w["atl"])
        if w.get("sleepSecs"):
            row["sleep_h"] = _r(w["sleepSecs"] / 3600)
        out.append(row)
    return out


def _mmss(sec: float) -> str:
    sec = int(round(sec))
    return f"{sec // 60}:{sec % 60:02d}"


def recent_runs(acts: list[dict], since: str, checkins: dict) -> list[dict]:
    """Every run of the last weeks with pace, effort and how it felt: the basis for choosing paces."""
    out = []
    for a in acts:
        if SPORT_GROUP.get(a.get("type", "")) != "run" or (a.get("start_date_local") or "") < since:
            continue
        c = checkins.get(str(a.get("id"))) or {}
        out.append({k: v for k, v in {
            "date": a["start_date_local"][:10], "name": a.get("name"),
            "km": _r((a.get("distance") or 0) / 1000), "min": _r((a.get("moving_time") or 0) / 60, 0),
            "pace": pace_str(a), "avg_hr": a.get("average_heartrate"), "intensity": _r(a.get("icu_intensity")),
            "rpe": a.get("icu_rpe") or a.get("perceived_exertion"), "feel": FEEL_LABELS.get(a.get("feel"), a.get("feel")),
            "how_it_went": c.get("how_it_went"),
        }.items() if v not in (None, "", 0)})
    return out


def summarize_basics(profile: dict, today: date) -> dict:
    """Age, sex, height, weight and resting heart rate from intervals.icu. The date of birth itself stays there."""
    first = lambda *keys: next((profile[k] for k in keys if profile.get(k)), None)  # noqa: E731
    out: dict = {}
    try:
        born = date.fromisoformat(str(first("icu_date_of_birth", "date_of_birth", "birth_date", "dob") or "")[:10])
        age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        if 8 <= age <= 100:
            out["age"] = age
    except ValueError:
        pass
    if str(first("sex", "gender") or "")[:1].upper() in ("M", "F"):
        out["sex"] = str(first("sex", "gender"))[0].upper()
    height = first("height", "icu_height")
    if isinstance(height, (int, float)) and (1.2 <= height <= 2.3 or 120 <= height <= 230):
        out["height_cm"] = round(height * 100 if height < 3 else height)
    weight = first("icu_weight", "weight")
    if isinstance(weight, (int, float)) and 30 <= weight <= 250:
        out["weight_kg"] = _r(float(weight))
    if isinstance(first("icu_resting_hr", "resting_hr"), (int, float)):
        out["resting_hr"] = round(first("icu_resting_hr", "resting_hr"))
    return out


def _zone_ranges(names: list, limits: list, factor: float, unit: str) -> list[str]:
    """Zones as intervals.icu stores them (the top of each one) as ranges."""
    out, low = [], None
    for name, top in zip(names, limits):
        if not isinstance(top, (int, float)):
            return []
        value = round(top * factor)
        out.append(f"{name}: above {low}{unit}" if top >= 900 or name == names[-1] and low else
                   f"{name}: {low}-{value}{unit}" if low else f"{name}: up to {value}{unit}")
        low = value
    return out


def summarize_thresholds(profile: dict) -> list[dict]:
    out = []
    for s in profile.get("sportSettings") or []:
        item = {"types": s.get("types")}
        for k in ("ftp", "indoor_ftp", "lthr", "max_hr"):
            if s.get(k):
                item[k] = s[k]
        hr, power = s.get("hr_zones") or [], s.get("power_zones") or []
        if hr:
            item["hr_zones"] = _zone_ranges(s.get("hr_zone_names") or [f"Z{i + 1}" for i in range(len(hr))], hr, 1, " bpm")
        if power and s.get("ftp"):
            item["power_zones"] = _zone_ranges(s.get("power_zone_names") or [f"Z{i + 1}" for i in range(len(power))], power,
                                               s["ftp"] / 100, " W")
        v = s.get("threshold_pace")  # intervals.icu stores this in metres per second
        if v:
            types = " ".join(s.get("types") or [])
            per = 100 if "Swim" in types else 1000
            unit = "100m" if per == 100 else "km"
            item["threshold_pace"] = f"{_mmss(per / v)}/{unit}"
            # Pace zones are stored as % of threshold speed; turn them into pace ranges.
            zones = s.get("pace_zones") or []
            names = s.get("pace_zone_names") or [f"Z{i + 1}" for i in range(len(zones))]
            if zones:
                ranges, lower = [], None
                for name, pct in zip(names, zones):
                    fast = per / (v * pct / 100) if pct and pct < 900 else None
                    slow = per / (v * lower / 100) if lower else None
                    if fast and slow:
                        ranges.append(f"{name}: {_mmss(slow)}-{_mmss(fast)}/{unit}")
                    elif fast:
                        ranges.append(f"{name}: slower than {_mmss(fast)}/{unit}")
                    elif slow:
                        ranges.append(f"{name}: faster than {_mmss(slow)}/{unit}")
                    lower = pct
                item["pace_zones"] = ranges
        out.append(item)
    return out


def _weekday(day: str | None) -> str | None:
    try:
        return date.fromisoformat((day or "")[:10]).strftime("%a")
    except ValueError:
        return None


def event_days(e: dict) -> tuple[str, str]:
    """First and last day of a calendar item. intervals.icu gives the day after the last one as its end."""
    start, end = (str(e.get(k) or "")[:10] for k in ("start_date_local", "end_date_local"))
    try:
        last = (date.fromisoformat(end) - timedelta(days=1)).isoformat()
    except ValueError:
        return start, start
    return start, max(start, last)


def coach_event_ids(store: Store) -> set[str]:
    """Everything in the calendar the coach put there himself."""
    ids = {r["event_id"] for r in store.db.execute("SELECT event_id FROM workouts WHERE event_id IS NOT NULL")}
    ids |= {str(x["event_id"]) for key in ("races", "goals") for x in store.get(key, []) if x.get("own") and x.get("event_id")}
    ids |= {str(x) for x in (store.get("season") or {}).get("events", [])}
    return ids | {str(x["event"]) for x in store.get("sick_events", {}).values() if x.get("event")}


def summarize_events(events: list[dict], own: set[str] | None = None) -> list[dict]:
    """`own`: the coach's items. The rest is the athlete's: marked as such, with what they wrote."""
    out = [
        {
            "id": e.get("id"),
            "date": (e.get("start_date_local") or "")[:10],
            "weekday": _weekday(e.get("start_date_local")),
            "category": e.get("category"),
            "type": e.get("type"),
            "name": e.get("name"),
            "planned_min": _r((e.get("moving_time") or 0) / 60, 0) or None,
            "planned_load": e.get("icu_training_load"),
        }
        for e in events
    ]
    for e, row in zip(events, out):
        start, end = event_days(e)
        if end > start:
            row["until"] = end
        if own is not None and str(e.get("id")) not in own:
            row["put_in_by_athlete"] = True
            if (e.get("description") or "").strip():
                row["description"] = e["description"].strip()[:400]
    return out


async def build_pack(iv: Intervals, store: Store, today: date, plan_start: date | None = None,
                     plan_end: date | None = None, detail_days: int = 14, trend_days: int = 42) -> dict:
    oldest_trend = (today - timedelta(days=trend_days)).isoformat()
    oldest_detail = (today - timedelta(days=detail_days)).isoformat()
    acts = await iv.activities(oldest_trend, today.isoformat())
    wellness = await iv.wellness(oldest_detail, today.isoformat())
    profile = await iv.athlete_profile()
    events_past = await iv.events(oldest_detail, today.isoformat())
    events_next = await iv.events(
        (plan_start or today).isoformat(), (plan_end or today + timedelta(days=8)).isoformat()
    )
    own = coach_event_ids(store)
    checkins = store.checkins_since((today - timedelta(days=21)).isoformat())
    runs = recent_runs(acts, (today - timedelta(days=21)).isoformat(), checkins)

    basics = summarize_basics(profile, today)
    if basics:
        store.set("basics", basics)
    recent = [a for a in acts if (a.get("start_date_local") or "") >= oldest_detail]
    await add_interval_detail(iv, recent, (today - timedelta(days=INTERVAL_DAYS)).isoformat())
    add_planned(recent, events_past, (today - timedelta(days=INTERVAL_DAYS)).isoformat())
    if trend_days > 42:
        # First meeting: weekly totals over the longer window plus the 12-month picture.
        return {
            **(await history_overview(iv, today)),
            "weekday": today.strftime("%A"),
            "recent_runs_21_days": runs,
            "activities_last_14_days": [summarize_activity(a, checkins.get(str(a.get("id")))) for a in recent],
            "wellness_last_14_days": summarize_wellness(wellness),
            "calendar_last_14_days": summarize_events(events_past, own),
            "already_on_calendar_in_plan_window": summarize_events(events_next, own),
        }
    return {
        "today": today.isoformat(),
        "weekday": today.strftime("%A"),
        "athlete_basics": basics,
        "athlete_thresholds": summarize_thresholds(profile),
        "weekly_totals_last_6_weeks": weekly_totals(acts),
        "recent_runs_21_days": runs,
        "activities_last_14_days": [summarize_activity(a, checkins.get(str(a.get("id")))) for a in recent],
        "wellness_last_14_days": summarize_wellness(wellness),
        "calendar_last_14_days": summarize_events(events_past, own),
        "already_on_calendar_in_plan_window": summarize_events(events_next, own),
    }


INTERVAL_DAYS = 7  # sessions this recent get their interval blocks in the data pack
MAX_DETAILED = 8


async def add_interval_detail(iv: Intervals, acts: list[dict], since: str) -> None:
    """Fetches the interval blocks of the most recent sessions (in place). Failing is fine: then averages only."""
    todo = [a for a in acts if (a.get("start_date_local") or "") >= since and a.get("id")][-MAX_DETAILED:]

    async def one(a: dict) -> None:
        try:
            detail = await iv.activity(str(a["id"]), intervals=True)
        except Exception:
            log.debug("No interval detail for %s", a.get("id"), exc_info=True)
            return
        if isinstance(detail, dict) and detail.get("icu_intervals"):
            a["icu_intervals"] = detail["icu_intervals"]
    await asyncio.gather(*(one(a) for a in todo))


def add_planned(acts: list[dict], events: list[dict], since: str) -> None:
    """Puts the planned workout of that day and sport (with its targets) next to each recent session (in place), so
    a coach can tell whether the session went as planned."""
    for a in acts:
        day = (a.get("start_date_local") or "")[:10]
        if day < since:
            continue
        group = SPORT_GROUP.get(a.get("type") or "", a.get("type"))
        planned = [{"name": e.get("name"), "description": (e.get("description") or "")[:800] or None}
                   for e in events if e.get("category") == "WORKOUT"
                   and (e.get("start_date_local") or "")[:10] == day
                   and SPORT_GROUP.get(e.get("type") or "", e.get("type")) == group]
        if planned:
            a["_planned"] = [{k: v for k, v in w.items() if v} for w in planned]


def pack_json(pack: dict) -> str:
    return json.dumps(pack, ensure_ascii=False, separators=(",", ":"))


# Start measurement and progress for goals. Keys are stable: they are stored with each goal.
METRIC_KEYS = ["weight_kg", "resting_hr", "hrv", "fitness_ctl", "bike_ftp_w", "run_threshold_pace",
               "swim_threshold_pace", "hours_per_week", "sessions_per_week"]
GOAL_METRICS = {
    "weight": ["weight_kg", "hours_per_week"],
    "fitness": ["fitness_ctl", "resting_hr", "hrv", "bike_ftp_w", "run_threshold_pace", "swim_threshold_pace"],
    "performance": ["bike_ftp_w", "run_threshold_pace", "swim_threshold_pace", "fitness_ctl"],
    "health": ["resting_hr", "hrv", "weight_kg", "hours_per_week"],
    "habit": ["sessions_per_week", "hours_per_week"],
    "other": ["fitness_ctl", "hours_per_week", "sessions_per_week"],
}


async def metrics_snapshot(iv: Intervals, today: date) -> dict:
    """The athlete's current numbers from intervals.icu. Missing data is left out, never guessed."""
    out: dict = {}
    try:
        wellness = await iv.wellness((today - timedelta(days=14)).isoformat(), today.isoformat())
        for src, key in (("weight", "weight_kg"), ("restingHR", "resting_hr"), ("hrv", "hrv"), ("ctl", "fitness_ctl")):
            values = [w[src] for w in wellness if w.get(src) not in (None, "", 0)]
            if values:
                out[key] = _r(values[-1]) if isinstance(values[-1], float) else values[-1]
    except Exception:
        log.warning("Could not read wellness for the goal measurement")
    try:
        for s in summarize_thresholds(await iv.athlete_profile()):
            types = " ".join(s.get("types") or [])
            sport = "bike" if "Ride" in types else "run" if "Run" in types else "swim" if "Swim" in types else None
            if sport == "bike" and s.get("ftp"):
                out.setdefault("bike_ftp_w", s["ftp"])
            if sport and s.get("threshold_pace"):
                out.setdefault(f"{sport}_threshold_pace", s["threshold_pace"])
    except Exception:
        log.warning("Could not read thresholds for the goal measurement")
    try:
        acts = await iv.activities((today - timedelta(days=28)).isoformat(), today.isoformat())
        out["hours_per_week"] = _r(sum((a.get("moving_time") or 0) for a in acts) / 3600 / 4)
        out["sessions_per_week"] = _r(len(acts) / 4)
    except Exception:
        log.warning("Could not read activities for the goal measurement")
    return out
