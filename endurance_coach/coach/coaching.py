"""1.6: the coach plans, on the athlete's side: what he does by himself and how he tells it. The plan goes straight into
the calendar, the athlete says what doesn't fit, and every change can be undone with one tap."""

import asyncio
import logging
from datetime import date, timedelta

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from .staff import week_key

log = logging.getLogger(__name__)

# The version whose news the athlete hears once after updating (see CoachingMixin.news_text). With a next version that has
# something to tell: change this together with that text. Without a change nothing is sent.
NEWS = "1.8"


class CoachingMixin:
    """Part of CoachBot."""

    AHEAD_DAYS = 14  # there are always at least this many days of written-out sessions ahead
    BLOCK_WEEKS = 4

    # --- the road to the goal ---------------------------------------------------------------
    async def refresh_season(self, bot, reason: str = "") -> bool:
        """Makes the season plan when it's needed (none yet, another goal, over) or for `reason`. True when it's new."""
        today = self.today()
        reason = reason or self.staff.season_due(today)
        if not reason or not self.connected():
            return False
        await self.send(bot, self.t("🧭 I'm working out the road to your goal…"))
        await self.typing(bot)
        try:
            await self.staff.make_season(today, reason)
        except Exception:
            log.exception("Making the season plan failed")
            await self.tell(bot, self.t("⚠️ That didn't work right now. I'll try again at the next meeting, or use /season."))
            return False
        if self.cfg.coach_plans:
            await self.staff.write_season(today)
        await self.tell(bot, self.staff.season_message(today))
        return True

    async def goal_changed(self, bot) -> None:
        """After a new race or goal: the road is worked out again, and the sessions ahead are held against it."""
        if not self.cfg.coach_plans or self.staff.intake_active() or self.store.get("first_meeting_pending") \
                or not self.staff.season_due(self.today()):
            return
        if await self.refresh_season(bot):
            self.staff.queue_adapt("The goal changed, so there is a new season plan. Do the sessions ahead still fit it?")
            await self.run_adapt(bot)

    async def cmd_season(self, update, ctx) -> None:
        arg = (update.message.text.partition(" ")[2] if update.message else "").strip()
        if arg or self.staff.season_due(self.today()):
            asked = "" if arg.lower() in ("new", "nieuw") else arg
            await self.refresh_season(ctx.bot, f"The athlete asked for a new season plan. {asked}".strip())
            return
        await self.tell(ctx.bot, self.staff.season_message(self.today()))

    # --- planning ahead ---------------------------------------------------------------------
    def next_block(self, today: date) -> tuple[date, date] | None:
        """The days to write out now, or None while there's enough ahead. Never past the race: what comes after it is
        planned when it's run."""
        until = self.staff.planned_until(today)
        if until > today + timedelta(days=self.AHEAD_DAYS):
            return None
        start = max(today, until) + timedelta(days=1)
        sunday = start + timedelta(days=6 - start.weekday())
        if (sunday - start).days < 3:
            sunday += timedelta(days=7)
        end = sunday + timedelta(days=7 * (self.BLOCK_WEEKS - 1))
        season = self.staff.season()
        if season and season["goal"]["kind"] == "race" and season["goal"]["date"] == season["end"]:
            race = date.fromisoformat(season["end"])
            if today <= race < start:
                return None
            if race >= start:
                end = min(end, race)
        return start, end

    async def plan_ahead(self, bot, check: bool = True) -> None:
        """The coach's weekly round: the road to the goal, a look back at the week, and the next weeks when the plan
        gets short. Nothing waits for approval."""
        if self.ahead_lock.locked() or self.meeting_lock.locked():
            return
        async with self.ahead_lock:
            today = self.today()
            plan = self.coming_plan(today)
            if check and plan and plan["status"] == "written":
                await self.run_check(bot, plan["id"], coming=True)
            await self.refresh_season(bot)
            block = self.next_block(today)
            if block:
                await self.run_meeting(bot, self.t("🧑‍🤝‍🧑 The staff is writing out {first} up to and including {last}. That "
                                                   "takes a few minutes.", first=self.t.day(block[0].isoformat()),
                                                   last=self.t.day(block[1].isoformat())), period=block)

    async def weekly_round(self, bot) -> None:
        """Once per week, on a meeting day (after the long session or at the meeting time). The day after is only a
        safety net, for when nothing was planned."""
        today = self.today()
        if self.staff.intake_active() or self.store.get("first_meeting_pending"):
            return
        key = week_key(today)
        if today.weekday() in self.cfg.meeting_weekdays:
            if self.store.get("coach_week") == key:
                return
        elif self.staff.planned_until(today) >= today + timedelta(days=5):
            return
        self.store.set("coach_week", key)
        await self.plan_ahead(bot)

    def week_done(self) -> bool:
        return self.store.get("coach_week") == week_key(self.today())

    # --- a plan straight into the calendar -----------------------------------------------------
    async def put_in_calendar(self, bot, plan_id: int, report: bool = True) -> bool:
        """Writes the whole plan and takes the coach's own earlier sessions for those days out (remembered, so /restore
        can put them back). What the athlete put in the calendar and what's done already isn't touched."""
        today, plan = self.today(), self.store.plan(plan_id)
        if report and (plan["report"] or "").strip():
            await self.send(bot, plan["report"], InlineKeyboardMarkup(
                [[InlineKeyboardButton(self.t("🗒️ Staff notes"), callback_data=f"n:{plan_id}")]]))
        await self.staff.sync_calendar(today, date.fromisoformat(plan["end_date"]))
        await self.staff.tidy_fixed(today)
        _, errors = await self.staff.write_plan(plan_id, today)
        if errors:  # the earlier sessions stay until the new ones are all in
            await self.tell(bot, self.t("⚠️ Not everything went into your calendar:") + "\n" + "\n".join(errors),
                            InlineKeyboardMarkup([[InlineKeyboardButton(self.t("🔁 Try again"), callback_data=f"a:{plan_id}")]]))
            return False
        gone = await self.staff.open_leftovers(plan_id, today)
        errors = await self.staff.remove_leftovers(plan_id, today)
        await self.send_plan(bot, plan_id, with_report=False)
        n = len(gone) - len(errors)
        note = [self.t("🔄 {n} session(s) of the previous plan went out of your calendar. /restore puts them back.", n=n)] \
            if n > 0 else []
        if note or errors:
            await self.tell(bot, "\n".join(note + errors))
        plan = self.store.plan(plan_id)
        self.store.add_chat("assistant", self.t("📅 The plan for {first} – {last} is in your calendar.",
                                                first=self.t.day(plan["start_date"]), last=self.t.day(plan["end_date"])))
        return True

    # --- changing what's in the calendar --------------------------------------------------------
    def adjustment(self, result: dict, asked: bool) -> tuple[str, list]:
        """The message about an adjustment, and its buttons."""
        text = result["message"]
        if result["errors"]:
            failed = self.t("⚠️ This didn't work in your calendar:") + "\n" + "\n".join(result["errors"])
            if not result["lines"]:
                return failed, []
            result = {**result, "lines": result["lines"] + ["", failed]}
        if not result["lines"]:
            # Without a real change only an answer to the athlete is worth a message. The coach's words for a change
            # ("I've moved it") are left out then: only the reason why nothing changed, or that it didn't work.
            if not asked:
                return "", []
            if not result.get("why"):
                return self.t("⚠️ I couldn't get this done after all: nothing changes in your calendar. Tell me once more which "
                              "session it's about and which day you want it on."), []
            return f"{result['why']}\n\n📅 " + self.t("Your plan stays as it is; nothing changes in your calendar."), []
        text = "\n\n".join(x for x in (text, self.t("📅 Changed in your calendar:") + "\n" + "\n".join(result["lines"]),
                                       result.get("note")) if x)
        rows = [[InlineKeyboardButton(self.t("↩️ Undo"), callback_data=f"u:{result['id']}")]] if result["id"] else []
        return text, rows

    async def _adapt(self, asked: str = "", signal: str = "") -> tuple[str, list]:
        """Handles everything that may change the sessions ahead in one go. Returns the message and its buttons."""
        async with self.adapt_lock:
            today = self.today()
            queue = self.store.get("adapt_queue", [])
            self.store.delete("adapt_queue")
            await self.staff.sync_sick(today)
            reasons = [q["reason"] for q in queue] + [x for x in (signal, asked) if x]
            if not reasons or (not asked and self.staff.planned_until(today) < today):
                return "", []
            try:
                result = await self.staff.adapt(today, "\n".join(reasons), bool(asked))
            except Exception:
                again = [{**q, "tries": q["tries"] + 1} for q in queue if q["tries"] + 1 < self.staff.ADAPT_TRIES]
                if again:
                    self.store.set("adapt_queue", again + self.store.get("adapt_queue", []))
                raise
            return self.adjustment(result, bool(asked))

    async def run_adapt(self, bot, asked: str = "") -> None:
        """Right after a message: changes the sessions ahead when what was said asks for it, and says what changed."""
        if not self.cfg.coach_plans or not (asked or self.store.get("adapt_queue")):
            return
        await self.typing(bot)
        try:
            text, rows = await self._adapt(asked)
        except Exception as e:
            log.exception("Adjusting the plan failed")
            if asked:
                await self.tell(bot, self.t("⚠️ Changing your plan didn't work: {e}\nNothing changed in your calendar. Ask me "
                                            "again in a moment.", e=self.t(str(e))))
            return
        if text:
            await self.tell(bot, text, InlineKeyboardMarkup(rows) if rows else None)

    async def change_sessions(self, bot, request: str) -> None:
        """The athlete wants something different: straight into the calendar. Without a plan, the staff makes one."""
        if self.staff.planned_until(self.today()) < self.today():
            await self.run_meeting(bot, "🧑‍🤝‍🧑 Calling the staff together. The review and plan follow in a few minutes.",
                                   wishes=request)
            return
        await self.run_adapt(bot, asked=request)

    async def undo_adjustment(self, bot, adjustment_id: int) -> None:
        async with self.adapt_lock:
            n, errors = await self.staff.undo_adjustment(adjustment_id, self.today())
        msg = self.t("↩️ Undone: {n} session(s) are as they were before.", n=n) if n else \
            self.t("There's nothing left to undo here.")
        if errors:
            msg += "\n\n" + self.t("⚠️ Some failed (tap the button again to retry):") + "\n" + "\n".join(errors)
        await self.tell(bot, msg)

    # --- what the athlete does in intervals.icu -----------------------------------------------------
    def can_look(self) -> bool:
        """Not while a plan is being made or written: half-written sessions would look like the athlete's."""
        return not (self.staff.intake_active() or self.store.get("first_meeting_pending") or self.chat_lock.locked()
                    or self.meeting_lock.locked() or self.ahead_lock.locked() or self.adapt_lock.locked()
                    or self.look_lock.locked() or self.reviewing())

    async def follow_calendar(self) -> None:
        """Right before the coach answers: what the athlete moved or deleted in intervals.icu is known to him. Not while
        sessions are being written, for the same reason as in can_look."""
        if self.meeting_lock.locked() or self.ahead_lock.locked() or self.adapt_lock.locked() or self.look_lock.locked() \
                or self.reviewing():
            return
        async with self.look_lock:
            await self.staff.follow_calendar(self.today())

    async def look(self) -> tuple[str, list]:
        """What the athlete put, moved or wrote in intervals.icu. Returns what to say about it and the buttons."""
        if not self.can_look():
            return "", []
        async with self.look_lock:
            try:
                seen = await self.staff.look_around(self.today())
            except Exception:
                log.warning("Looking at the calendar failed", exc_info=True)
                return "", []
        lines, rows = list(seen["lines"]), []
        for r in seen["races_gone"]:
            lines.append(self.t("🏁 {name} ({day}) is no longer in your calendar. Is it off?", name=r["name"],
                                day=self.t.day(r["date"])))
            rows.append([InlineKeyboardButton(self.t("Yes, it's off"), callback_data=f"rg:off:{r['event_id']}"),
                         InlineKeyboardButton(self.t("No, put it back"), callback_data=f"rg:back:{r['event_id']}")])
        if seen["goals"]:
            self.store.set("goal_news", True)  # the road is worked out again in the next round, see goal_round
        if seen.get("new_goal"):
            self.store.set("written_goal", seen["new_goal"])
        if not lines:
            return "", []
        return self.t("👀 Seen in intervals.icu:") + "\n" + "\n".join(lines), rows

    async def look_round(self, bot) -> None:
        """The look between the morning messages: at most one message, with what changed because of it."""
        text, rows = await self.look()
        if self.cfg.coach_plans and self.store.get("adapt_queue") and self.can_look():
            try:
                changed, buttons = await self._adapt()
                text, rows = "\n\n".join(x for x in (text, changed) if x), rows + buttons
            except Exception:
                log.exception("Adjusting the plan failed")  # kept for the next round
        if text:
            await self.tell(bot, text, InlineKeyboardMarkup(rows) if rows else None)
        await self.goal_round(bot)

    async def goal_round(self, bot) -> None:
        """New goals and races the athlete wrote down in intervals.icu."""
        goal = self.store.get("written_goal")
        if goal:
            self.store.delete("written_goal")
            self.store.delete("goal_news")
            try:
                await self.add_goals_from_text(bot, goal, announce_only=True)
            except Exception:
                log.exception("Saving a goal from the calendar failed")
                self.store.set("written_goal", goal)
        elif self.store.get("goal_news"):
            self.store.delete("goal_news")
            await self.goal_changed(bot)

    # --- threshold tests ----------------------------------------------------------------------------
    async def test_round(self, bot) -> None:
        """The result of a threshold test, once, with the question whether the new threshold may go into intervals.icu."""
        try:
            done = await self.staff.read_tests(self.today())
        except Exception:
            log.warning("Reading a threshold test failed", exc_info=True)
            return
        for test in done:
            if test["state"] == "cut_short":
                # Talked about in the check-in already; the coaches have the analysis, and it may change what's ahead.
                if test.get("change"):
                    self.staff.queue_adapt(f"The threshold test for {test['sport']} on {test['date']} was cut short. "
                                           f"{test.get('analysis', '')} {test['change']}")
                    await self.run_adapt(bot)
                continue
            await self.tell_test(bot, test)

    async def tell_test(self, bot, test: dict) -> None:
        sport, text = test["sport"], self.staff.threshold_text
        name = self.t({"run": "threshold pace for running", "bike": "FTP", "swim": "threshold pace for swimming"}[sport])
        if test["state"] == "unclear":
            await self.tell(bot, self.t({
                "run": "🧪 I can't read your test from your watch. What was your average pace over the 20 minutes? For example: 4:45",
                "bike": "🧪 I can't read your test from your data. What was your average power over the 20 minutes? For example: "
                        "245 watt",
                "swim": "🧪 I can't read your test from your watch. What were your times for the 400 and the 200 metres? For "
                        "example: 6:40 and 3:05"}[sport]))
            return
        if test["state"] == "same":
            await self.tell(bot, self.t("🧪 Your test: your {name} is {new}, just as it was. Your zones are still right.", name=name,
                                        new=text(test["new"], sport)))
            return
        if not test["old"]:
            msg = self.t("🧪 Your test: your {name} is {new}. Shall I put it in intervals.icu? Then your zones and targets are "
                         "based on it.", name=name, new=text(test["new"], sport))
        else:
            change = round(abs(test["new"] / test["old"] - 1) * 100, 1)
            msg = self.t("🎉 Your test: your {name} went from {old} to {new}, {n}% better! Shall I put it in intervals.icu? "
                         "Then your zones and targets are right again." if test["new"] > test["old"] else
                         "🧪 Your test: your {name} comes out at {new}. It was {old}, so {n}% lower. That can be tiredness or a day "
                         "off, or your old value was too high. Shall I change it, or do we leave it as it is?",
                         name=name, old=text(test["old"], sport), new=text(test["new"], sport), n=self.t.number(change))
        await self.tell(bot, msg, InlineKeyboardMarkup([[
            InlineKeyboardButton(self.t("✅ Yes, change it"), callback_data=f"ft:yes:{test['id']}"),
            InlineKeyboardButton(self.t("Leave it"), callback_data=f"ft:no:{test['id']}")]]))

    async def answer_test(self, bot, test_id: int, yes: bool) -> None:
        test, done = await self.staff.set_threshold(test_id, yes)
        if not test:
            await self.send(bot, self.t("This is not open anymore."))
            return
        if not yes:
            await self.tell(bot, self.t("👍 I leave your threshold as it was."))
            return
        value = self.staff.threshold_text(test["new"], test["sport"])
        if done:
            await self.tell(bot, self.t("✅ {value} is in intervals.icu now. I use it from here on.", value=value))
        else:
            await self.tell(bot, self.t(
                "⚠️ I couldn't put it in intervals.icu. Please do it yourself: intervals.icu → Settings → your sport → fill in "
                "{value} as your threshold. I use the new value in the meantime.", value=value),
                InlineKeyboardMarkup([[InlineKeyboardButton(self.t("🔁 Try again"), callback_data=f"ft:yes:{test['id']}")]]))
        self.staff.queue_adapt(
            f"A test gave a new threshold for {test['sport']}: {value} (it was "
            f"{self.staff.threshold_text(test['old'], test['sport'])}). Sessions ahead of this sport with paces or watts written "
            "out are based on the old one: change those targets. Days and durations stay as they are.")
        await self.run_adapt(bot)

    async def race_gone(self, bot, event_id: str, cancelled: bool) -> None:
        race = self.staff.race_gone(event_id, cancelled)
        if not race:
            await self.send(bot, self.t("This is not open anymore."))
            return
        if cancelled:
            await self.tell(bot, self.t("🗑️ Removed: {name}", name=race["name"]))
            await self.goal_changed(bot)
            return
        await self.sync_goal_calendar()
        await self.tell(bot, self.t("👍 {name} is back in your calendar.", name=race["name"]))

    async def morning_adapt(self) -> tuple[str, list]:
        """This morning's look at the coming sessions, only when there's a reason. For the morning message."""
        if not self.cfg.coach_plans:
            return "", []
        today = self.today()
        try:
            signal = await self.staff.adapt_signal(today)
            text, rows = await self._adapt(signal=signal)
            if signal:
                self.staff.looked(today, signal)
            return text, rows
        except Exception:
            log.exception("Looking at the coming sessions failed")
            return "", []

    # --- going over to this way of working --------------------------------------------------------
    async def adopt_coach_plans(self) -> None:
        """Once, when the coach starts planning by himself: what was still waiting for approval goes in, and the plan is
        made up to the goal. Marked only when done, so a restart halfway doesn't leave the athlete without a plan."""
        self.store.delete("review")
        self.store.delete("awaiting_feedback")
        self.store.delete("check_change")
        try:
            for plan in self.store.active_plans(self.today().isoformat()):
                if plan["status"] == "draft":
                    await self.put_in_calendar(self.bot, plan["id"], report=False)
            await self.plan_ahead(self.bot, check=False)
        except Exception:
            log.exception("Starting to plan ahead failed")
            return
        self.store.set("coach_plans_adopted", True)

    def save_review(self, choice: str) -> None:
        # Not in self.tasks: saving restarts this coach, which cancels those.
        asyncio.get_running_loop().create_task(self.on_settings({"planning": {"plan_review": choice}}))

    # --- after an update ------------------------------------------------------------------------
    def notice_update(self) -> None:
        """At the start: an athlete who was coached before gets to hear once what is new. A new athlete doesn't."""
        if self.store.get("news_seen") == NEWS:
            return
        self.store.set("news_seen", NEWS)
        if self.store.get("profile"):
            self.store.set("news_due", True)

    def news_text(self) -> str:
        """What the coach can do since the update; empty when it was told already. See NEWS."""
        if not self.store.get("news_due") or self.staff.intake_active():
            return ""
        self.store.delete("news_due")
        t = self.t
        can = [t("🗺️ Plan the road to your goal, in phases: /season"),
               t("🤒 Adjust your sessions when you're ill, busy or away: just tell me"),
               t("📅 See what you put in intervals.icu yourself: races, holidays, own sessions and notes"),
               t("🎯 Measure your goals every week: /goals"),
               t("🛡️ Build up safely: every plan stays within fixed limits, based on what you really trained"),
               t("🧪 Plan a test every six to eight weeks, so your zones are right and you see your progress"),
               t("👤 Know you better: /profile shows what I know about you and what I'm still missing")]
        return "\n\n".join([
            t("🆕 I've been updated to version {version}!", version=NEWS),
            t("First of all: sorry for the confusion now and then. I sometimes sent several messages in one morning and mixed up "
              "today and tomorrow. That has been fixed: in the morning you get one message, with at most one question."),
            t("This is what I can do now:") + "\n" + "\n".join(f"• {x}" for x in can),
            t("Is something not right, or doesn't it suit you? Just tell me.")])

    async def news_round(self, bot) -> bool:
        """The news after an update, between the morning messages. True when it was sent. Not on race day and not in the
        middle of something; then it waits, at most until the next morning message."""
        if not self.store.get("news_due") or self.in_the_middle() or self.staff.race_today(self.today()):
            return False
        text = self.news_text()
        offer, rows = self.coach_plans_offer()
        await self.tell(bot, "\n\n".join(x for x in (text, offer) if x), InlineKeyboardMarkup(rows) if rows else None)
        return True

    def coach_plans_offer(self) -> tuple[str, list]:
        """Existing athletes keep going through the plan session by session, until they say the coach may plan. Asked
        once, in a morning message."""
        if self.cfg.coach_plans or self.store.get("coach_plans_offered") or not self.store.latest_plan():
            return "", []
        self.store.set("coach_plans_offered", True)
        return (self.t("🆕 I can also do the planning for you from now on: the whole road to your goal, with the sessions "
                       "straight in your calendar. I adjust them when you're ill, busy, or progressing faster or slower. "
                       "You no longer approve sessions; you just tell me what doesn't fit. Shall I?"),
                [[InlineKeyboardButton(self.t("✅ Yes, you plan"), callback_data="pv:yes"),
                  InlineKeyboardButton(self.t("Keep it as it is"), callback_data="pv:no")]])

    async def answer_offer(self, bot, yes: bool) -> None:
        if not yes:
            await self.tell(bot, self.t("👍 We keep going through the plan together. You can change it any time: ⚙️ Settings → "
                                        "Plan review."))
            if self.on_settings:
                self.save_review("session by session")
            return
        await self.tell(bot, self.t("👍 Deal: I plan, you tell me what doesn't fit. I'll start with the road to your goal."))
        if self.on_settings:  # saving restarts this coach; the new one starts planning (see start)
            self.save_review("the coach plans")
            return
        self.cfg.plan_review, self.staff.coach_plans = "coach_plans", True
        await self.adopt_coach_plans()
