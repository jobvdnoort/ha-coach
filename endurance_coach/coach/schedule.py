"""The coach's own clock: repeating and daily jobs, without Telegram (each athlete has their own)."""

import asyncio
import logging
import time
from datetime import datetime, timedelta
from datetime import time as dtime
from zoneinfo import ZoneInfo

log = logging.getLogger(__name__)


def next_run(now: datetime, at: str, weekdays: tuple[int, ...] | None = None) -> datetime:
    """The first moment after `now` at `at` (HH:MM, local time of `now`), on one of `weekdays` (Mon=0) if given."""
    hh, mm = (int(x) for x in at.split(":"))
    day = now.date()
    for _ in range(8):
        candidate = datetime.combine(day, dtime(hh, mm), tzinfo=now.tzinfo)
        if candidate > now and (weekdays is None or candidate.weekday() in weekdays):
            return candidate
        day += timedelta(days=1)
    raise ValueError("no weekdays")


class Scheduler:
    def __init__(self, tz: ZoneInfo, name: str = ""):
        self.tz, self.name = tz, name
        self.tasks: list[asyncio.Task] = []

    async def _call(self, fn) -> None:
        try:
            await fn()
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("%s: scheduled job %s failed", self.name, getattr(fn, "__name__", fn))

    def repeating(self, fn, every_s: float, first_s: float = 0) -> None:
        async def loop():
            await asyncio.sleep(first_s)
            while True:
                await self._call(fn)
                await asyncio.sleep(every_s)
        self.tasks.append(asyncio.create_task(loop()))

    def daily(self, fn, at: str, weekdays: tuple[int, ...] | None = None) -> None:
        if weekdays is not None and not weekdays:
            return

        async def loop():
            while True:
                when = next_run(datetime.now(self.tz), at, weekdays)
                # Sleep in steps, so a suspended host or clock change doesn't skip or delay a run much.
                while (left := when.timestamp() - time.time()) > 0:
                    await asyncio.sleep(min(left, 300))
                await self._call(fn)
        self.tasks.append(asyncio.create_task(loop()))

    def stop(self) -> None:
        for t in self.tasks:
            t.cancel()
        self.tasks = []
