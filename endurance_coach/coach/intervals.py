"""Minimal async client for the intervals.icu REST API."""

import httpx

BASE = "https://intervals.icu/api/v1"


class Intervals:
    def __init__(self, api_key: str, athlete_id: str):
        self.athlete = athlete_id or "0"  # "0" = the athlete that owns the API key
        self.hidden: list[str] = []  # days with an activity that can't be read (see activities)
        self.http = httpx.AsyncClient(
            base_url=BASE,
            auth=httpx.BasicAuth("API_KEY", api_key),
            timeout=httpx.Timeout(30.0),
            headers={"User-Agent": "endurance-coach-addon"},
        )

    async def _get(self, path: str, **params) -> object:
        r = await self.http.get(path, params=params)
        r.raise_for_status()
        return r.json()

    async def athlete_profile(self) -> dict:
        return await self._get(f"/athlete/{self.athlete}")

    async def activities(self, oldest: str, newest: str) -> list[dict]:
        data = await self._get(f"/athlete/{self.athlete}/activities", oldest=oldest, newest=newest)
        # Activities synced from Strava are not exposed via the API and come back as stubs.
        inside = lambda d: oldest[:10] <= d <= newest[:10]  # noqa: E731
        stubs = [(a.get("start_date_local") or "")[:10] for a in data if not a.get("type")]
        self.hidden = sorted([d for d in self.hidden if not inside(d)] + [d for d in stubs if d])[-200:]
        return [a for a in data if a.get("type")]

    async def activity(self, act_id: str, intervals: bool = False) -> dict:
        """With intervals=True the reply also holds icu_intervals: the laps/intervals intervals.icu found or the
        watch recorded (pace, heart rate, power per block)."""
        if intervals:
            return await self._get(f"/activity/{act_id}", intervals="true")
        return await self._get(f"/activity/{act_id}")

    async def streams(self, act_id: str, types: list[str]) -> dict:
        """The recording of an activity: a list of values per type (time, distance, watts)."""
        data = await self._get(f"/activity/{act_id}/streams.json", types=",".join(types))
        return {s["type"]: s["data"] for s in data if isinstance(s, dict) and isinstance(s.get("data"), list)}

    async def update_sport_settings(self, settings_id, fields: dict) -> None:
        r = await self.http.put(f"/athlete/{self.athlete}/sport-settings/{settings_id}", params={"recalcHrZones": "false"},
                                json=fields)
        r.raise_for_status()

    async def update_activity(self, act_id: str, fields: dict) -> dict:
        r = await self.http.put(f"/activity/{act_id}", json=fields)
        r.raise_for_status()
        return r.json()

    async def wellness(self, oldest: str, newest: str) -> list[dict]:
        return await self._get(f"/athlete/{self.athlete}/wellness", oldest=oldest, newest=newest)

    async def events(self, oldest: str, newest: str) -> list[dict]:
        return await self._get(f"/athlete/{self.athlete}/events", oldest=oldest, newest=newest)

    async def create_workout_event(self, date: str, sport: str, name: str, description: str, duration_min: int) -> dict:
        payload = {
            "category": "WORKOUT",
            "start_date_local": f"{date}T00:00:00",
            "type": sport,
            "name": name,
            "description": description,
            "moving_time": int(duration_min) * 60,
        }
        r = await self.http.post(f"/athlete/{self.athlete}/events", json=payload)
        r.raise_for_status()
        return r.json()

    async def create_event(self, payload: dict) -> dict:
        r = await self.http.post(f"/athlete/{self.athlete}/events", json=payload)
        r.raise_for_status()
        return r.json()

    async def update_event(self, event_id: str, fields: dict) -> dict:
        r = await self.http.put(f"/athlete/{self.athlete}/events/{event_id}", json=fields)
        r.raise_for_status()
        return r.json()

    async def move_event(self, event_id: str, date: str) -> dict:
        r = await self.http.put(f"/athlete/{self.athlete}/events/{event_id}", json={"start_date_local": f"{date}T00:00:00"})
        r.raise_for_status()
        return r.json()

    async def update_workout_event(self, event_id: str, sport: str, name: str, description: str,
                                   duration_min: int) -> dict:
        """Changes a workout in place (same event, same day): nothing is added or removed."""
        r = await self.http.put(f"/athlete/{self.athlete}/events/{event_id}", json={
            "type": sport, "name": name, "description": description, "moving_time": int(duration_min) * 60})
        r.raise_for_status()
        return r.json()

    async def delete_event(self, event_id: str) -> None:
        r = await self.http.delete(f"/athlete/{self.athlete}/events/{event_id}")
        r.raise_for_status()

    async def close(self) -> None:
        await self.http.aclose()
