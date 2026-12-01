"""The long session follows the athlete's own long sessions unless a number is set."""

import asyncio
from datetime import date

from test_panel import coach  # noqa: F401  (fixture)

TODAY = date(2026, 12, 1)


class Acts:
    def __init__(self, longest_minutes):
        self.longest = longest_minutes

    async def activities(self, oldest, newest):
        out = []
        for week, minutes in enumerate(self.longest):
            day = date.fromordinal(TODAY.toordinal() - 7 * week - 1).isoformat()
            out += [{"type": "Run", "start_date_local": f"{day}T08:00:00", "moving_time": minutes * 60},
                    {"type": "Run", "start_date_local": f"{day}T18:00:00", "moving_time": 40 * 60},
                    {"type": "Walk", "start_date_local": f"{day}T12:00:00", "moving_time": 300 * 60}]
        return out


def test_automatic_from_own_long_sessions(coach):  # noqa: F811
    coach.iv = Acts([120, 125, 110, 130, 115, 120, 60, 120])  # usually about 2 hours; walks don't count
    assert asyncio.run(coach.long_session_minutes(TODAY)) == 95
    coach.iv = Acts([])  # cached for the day
    assert asyncio.run(coach.long_session_minutes(TODAY)) == 95


def test_too_little_data_or_set_by_hand(coach):  # noqa: F811
    coach.iv = Acts([100])
    assert asyncio.run(coach.long_session_minutes(TODAY)) == 90
    coach.cfg.long_session_minutes = 150
    assert asyncio.run(coach.long_session_minutes(TODAY)) == 150
