"""One athlete's coach: check-ins after each training, chat, weekly meeting and plan approval.
The athlete talks to it in the Home Assistant panel and, if they set it up, in Telegram (same conversation)."""

import asyncio
import json
import logging
import re
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from types import SimpleNamespace

from telegram import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import BadRequest, InvalidToken
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

from . import roles
from .coaching import CoachingMixin
from .config import DAY_NAMES, Config, missing_settings
from .datapack import FEEL_LABELS, SPORT_GROUP, metrics_snapshot, pace_str, summarize_wellness, weekly_totals
from .intervals import Intervals
from .llm import LLMError, make_llm
from .schedule import Scheduler
from .staff import GUIDANCE, MAX_PLAN_DAYS, NOT_CONNECTED, Staff, is_long_plan, plan_window, split_weeks, week_key
from .storage import Store
from .texts import Texts

log = logging.getLogger(__name__)

SPORT_EMOJI = {"Swim": "🏊", "OpenWaterSwim": "🏊", "Ride": "🚴", "VirtualRide": "🚴", "GravelRide": "🚴",
               "Run": "🏃", "VirtualRun": "🏃", "TrailRun": "🏃", "WeightTraining": "🏋️", "Workout": "🤸"}
METRIC_LABELS = {"weight_kg": ("Weight", "{} kg"), "resting_hr": ("Resting heart rate", "{} bpm"), "hrv": ("HRV", "{} ms"),
                 "fitness_ctl": ("Fitness (CTL)", "{}"), "bike_ftp_w": ("FTP", "{} W"),
                 "run_threshold_pace": ("Threshold pace run", "{}"), "swim_threshold_pace": ("Threshold pace swim", "{}"),
                 "hours_per_week": ("Hours per week", "{} h"), "sessions_per_week": ("Sessions per week", "{}")}
GOAL_EMOJI = {"weight": "⚖️", "fitness": "💪", "performance": "⏱️", "health": "❤️", "habit": "📆", "other": "🎯"}
# The menu Telegram shows next to the text box.
MENU_COMMANDS = [("goals", "Your goals and progress: races, weight, getting fitter"),
                 ("season", "The road to your goal, in phases"),
                 ("plan", "This week's sessions"),
                 ("log", "Your logbook: injuries, illness, lessons, over the years"),
                 ("diary", "Your training diary: what went well and less well, reflections"),
                 ("status", "How you're doing: fitness, fatigue, volume"),
                 ("change", "Change the plan"),
                 ("restore", "Put back sessions the coach removed from your calendar"),
                 ("fixed", "Sessions that are the same every week"),
                 ("races", "Your races"),
                 ("profile", "What the coach knows about you"),
                 ("meeting", "Staff meeting now (mid-week: a check, the plan stays)"),
                 ("checkin", "Check in on your latest training again"),
                 ("skip", "Skip the current check-in"),
                 ("team", "Your fixed staff: let the head coach propose one"),
                 ("intake", "Do the intake conversation again"),
                 ("help", "All commands explained")]
CHECKIN_TIMEOUT_H = 24
QUIET_HOURS = (22, 8)  # no reminders between 22:00 and 08:00
WEEK_WORDS = {"twee": 2, "drie": 3, "vier": 4, "vijf": 5, "two": 2, "three": 3, "four": 4, "five": 5}
RACE_DONE_H = 3  # on race day the coming week is planned no sooner than this many hours after the start
# Home Assistant app notifications: not while the athlete is in the chat, and not one per message of a meeting.
ACTIVE_S = 120  # wrote or tapped something this recently: they're in the conversation
VIEWING_S = 20  # the panel was open in front of them this recently
NOTIFY_GAP_S = 300


class NoTelegram:
    """Stands in for the Telegram bot for athletes who only use the Home Assistant panel."""

    async def send_message(self, *a, **k):
        return SimpleNamespace(message_id=None)

    async def edit_message_reply_markup(self, *a, **k):
        return None

    async def send_chat_action(self, *a, **k):
        return None




def chunks(text: str, size: int = 3900) -> list[str]:
    out, buf = [], ""
    for para in text.split("\n"):
        if len(buf) + len(para) + 1 > size and buf:
            out.append(buf)
            buf = ""
        buf += para + "\n"
    if buf.strip():
        out.append(buf)
    return out or [""]




def buttons_of(markup) -> list | None:
    """Inline buttons as [[{text, data}]] for the panel."""
    if not markup:
        return None
    return [[{"text": b.text, "data": b.callback_data} for b in row] for row in markup.inline_keyboard] or None


class PanelQuery:
    """Stands in for a Telegram button press when a button is clicked in the Home Assistant panel."""

    def __init__(self, coach: "CoachBot", data: str, log_id: int, tg_message_id: int | None):
        self.coach, self.data, self.log_id = coach, data, log_id
        self.message = SimpleNamespace(chat=SimpleNamespace(id=coach.chat_id), message_id=tg_message_id)

    async def answer(self, text: str | None = None, **_) -> None:
        if text:
            self.coach.store.log_message("notice", text)

    async def edit_message_reply_markup(self, markup) -> None:
        if self.message.message_id and self.coach.telegram_on:
            await self.coach.bot.edit_message_reply_markup(self.coach.chat_id, self.message.message_id,
                                                           reply_markup=markup)


# Commands that work before intervals.icu is connected.
NO_DATA_COMMANDS = {"start", "help", "intake", "profile", "profiel", "team"}


def clock_of(text: str) -> tuple[int, int]:
    h, m = text.split(":")[:2]
    return int(h), int(m)


class CoachBot(CoachingMixin):
    def __init__(self, cfg: Config, store: Store, home=None, name: str = ""):
        self.cfg = cfg
        self.store = store
        if cfg.coach_plans and not store.get("coach_plans_chosen"):
            if store.latest_plan() or store.get("profile"):
                # Coached since before 1.6, and the setting is only the new default: nothing goes into the calendar
                # without approval until the athlete says so (see coach_plans_offer).
                cfg.plan_review = "one_by_one"
            else:
                store.set("coach_plans_chosen", True)
        self.home = home  # Home Assistant, for app notifications
        self.name = name or "owner"
        self.tz = ZoneInfo(cfg.timezone)
        self.iv = Intervals(cfg.intervals_api_key, cfg.intervals_athlete_id)
        self.staff = Staff(make_llm(cfg.ai_provider, cfg.ai_api_key, cfg.model), self.iv, store, cfg.language,
                           cfg.write_notes_to_intervals,
                           {"swim": cfg.swim_target, "bike": cfg.bike_target, "run": cfg.run_target},
                           cfg.heart_rate_guidance, cfg.team, cfg.on_demand)
        self.meeting_lock = asyncio.Lock()
        self.ahead_lock = asyncio.Lock()  # the coach's weekly round
        self.look_lock = asyncio.Lock()  # looking at what the athlete did in intervals.icu
        self.adapt_lock = asyncio.Lock()  # one change to the sessions at a time
        self.chat_lock = asyncio.Lock()  # one chat message at a time, so replies don't cross each other
        self.inbox: list[str] = []  # messages that came in while the coach was still answering
        self.chat_id = cfg.telegram_chat_id
        self.t = Texts(cfg.language)
        self.staff.today = self.today
        self.staff.coach_plans = cfg.coach_plans
        self.staff.now = lambda: datetime.now(self.tz)
        self.commands: dict = {}
        for name, fn in [("start", self.cmd_help), ("help", self.cmd_help), ("meeting", self.cmd_meeting),
                         ("plan", self.cmd_plan), ("status", self.cmd_status), ("profile", self.cmd_profile),
                         ("skip", self.cmd_skip), ("checkin", self.cmd_checkin), ("intake", self.cmd_intake),
                         ("fixed", self.cmd_fixed), ("change", self.cmd_change), ("races", self.cmd_races),
                         ("goals", self.cmd_goals), ("doelen", self.cmd_goals),
                         ("log", self.cmd_log), ("logboek", self.cmd_log),
                         ("diary", self.cmd_diary), ("dagboek", self.cmd_diary),
                         ("season", self.cmd_season), ("seizoen", self.cmd_season), ("profiel", self.cmd_profile),
                         ("restore", self.cmd_restore), ("herstel", self.cmd_restore), ("team", self.cmd_team)]:
            self.commands[name] = fn if name in NO_DATA_COMMANDS else self.needs_data(fn)
        self.typing_until = 0.0
        self.busy = 0  # panel messages being handled
        self.bot = NoTelegram()
        self.app: Application | None = None  # Telegram, when set up
        self.telegram_on = False
        self.telegram_error = ""
        self.scheduler: Scheduler | None = None
        self.tasks: set[asyncio.Task] = set()
        self.last_active = 0.0  # the athlete wrote or tapped something (panel or Telegram)
        self.last_viewed = 0.0  # the panel was open and visible
        self.last_notified = 0.0
        self.on_settings = None  # set by the hub: saves settings like the panel does (and restarts this coach)

    def today(self) -> date:
        return datetime.now(self.tz).date()

    def needs_data(self, fn):
        """A command that needs intervals.icu: explains how to connect it when that isn't done yet."""
        async def run(update, ctx):
            if not self.connected():
                await self.need_intervals(ctx.bot)
                return
            await fn(update, ctx)
        run.__name__ = fn.__name__
        return run

    def missing(self) -> list[str]:
        """Settings the athlete still has to fill in (intervals, ai)."""
        return missing_settings(self.cfg)

    def can_talk(self) -> bool:
        """With an AI key the head coach can already talk (the intake); intervals.icu is needed for the rest."""
        return "ai" not in self.missing()

    def connected(self) -> bool:
        return "intervals" not in self.missing()

    async def send(self, bot, text: str, markup=None) -> None:
        """Sends a coach message to Telegram (if used) and adds it to the conversation shown in the panel."""
        self.typing_until = 0.0
        parts = chunks(text)
        for i, part in enumerate(parts):
            last = i == len(parts) - 1
            tg_id = None
            if self.telegram_on and self.chat_id:
                try:
                    msg = await bot.send_message(self.chat_id, part, reply_markup=markup if last else None)
                    tg_id = msg.message_id
                except Exception:
                    log.exception("Could not send a message to Telegram")
            self.store.log_message("coach", part.strip(), buttons_of(markup) if last else None, tg_id)
        self.notify_soon(text)

    async def tell(self, bot, text: str, markup=None) -> None:
        """Sends a message the head coach has to remember: what he said or asked, or what changed in the calendar."""
        self.store.add_chat("assistant", text.strip())
        await self.send(bot, text, markup)

    def notify_soon(self, text: str) -> None:
        """A notification in the Home Assistant app, unless the athlete is in the conversation right now."""
        if not self.home or not self.cfg.notify_service:
            return
        now = time.time()
        if now - self.last_active < ACTIVE_S or now - self.last_viewed < VIEWING_S or now - self.last_notified < NOTIFY_GAP_S:
            return
        self.last_notified = now
        body = " ".join(text.split())
        body = body if len(body) <= 240 else body[:237].rstrip() + "…"
        self.spawn(self._notify(body))

    async def _notify(self, body: str) -> None:
        try:
            await self.home.notify(self.cfg.notify_service, "🏃 " + self.t("Your coach"), body)
        except Exception as e:
            log.warning("%s: could not send a notification via notify.%s: %s", self.name, self.cfg.notify_service, e)

    def spawn(self, coro) -> None:
        try:
            task = asyncio.get_running_loop().create_task(coro)
        except RuntimeError:
            coro.close()
            return
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    async def typing(self, bot) -> None:
        self.typing_until = time.time() + 60
        if self.telegram_on and self.chat_id:
            try:
                await bot.send_chat_action(self.chat_id, "typing")
            except Exception:
                pass

    async def set_markup(self, q, markup) -> None:
        """Changes the buttons under a message, in Telegram and in the panel."""
        try:
            await q.edit_message_reply_markup(markup)
        except BadRequest as e:
            if "not modified" not in str(e).lower():
                log.warning("Could not change buttons: %s", e)
        except Exception as e:
            log.warning("Could not change buttons: %s", e)
        self.store.set_message_buttons(getattr(q, "log_id", None), q.message.message_id, buttons_of(markup))

    # ---------------------------------------------------------------- the same conversation from the panel
    async def log_incoming(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        self.last_active = time.time()
        if update.message and update.message.text:
            self.store.log_message("user", update.message.text.strip())

    async def panel_text(self, text: str) -> None:
        """A message typed in the Home Assistant panel, handled exactly like one sent in Telegram."""
        text = text.strip()
        if not text:
            return
        self.last_active = time.time()
        self.store.log_message("user", text)
        if self.telegram_on and self.chat_id:
            try:
                await self.bot.send_message(self.chat_id, "🏠 " + self.t("You (in Home Assistant)") + ": " + text)
            except Exception:
                log.warning("Could not mirror the panel message to Telegram")
        update = SimpleNamespace(message=SimpleNamespace(text=text), callback_query=None, effective_chat=None)
        if text.startswith("/"):
            name = text[1:].split(maxsplit=1)[0].split("@")[0].lower() if len(text) > 1 else ""
            handler = self.commands.get(name, self.unknown_command)
        else:
            handler = self.on_text
        await self._run_from_panel(handler, update)

    async def panel_button(self, log_id: int, data: str) -> None:
        row = self.store.message(log_id)
        if not row:
            return
        self.last_active = time.time()
        label = next((b["text"] for r in json.loads(row["buttons"] or "[]") for b in r if b["data"] == data), None)
        if label is None:
            return  # the buttons have changed in the meantime
        self.store.log_message("user", label)
        update = SimpleNamespace(callback_query=PanelQuery(self, data, log_id, row["tg_message_id"]), message=None)
        await self._run_from_panel(self.on_button, update)

    async def _run_from_panel(self, handler, update) -> None:
        self.busy += 1
        try:
            await handler(update, SimpleNamespace(bot=self.bot))
        except Exception as e:
            log.exception("Handling a panel message failed")
            await self.send(self.bot, self.t("⚠️ Something went wrong: {e}", e=e))
        finally:
            self.busy -= 1

    def panel_state(self) -> dict:
        working = self.busy > 0 or self.meeting_lock.locked() or self.chat_lock.locked()  # also a meeting in the background
        return {"typing": working or time.time() < self.typing_until, "ready": self.can_talk()}

    # ---------------------------------------------------------------- setup
    def build(self) -> Application | None:
        """The Telegram side, when the athlete has a bot token. Without a chat id the bot only tells its chat id."""
        if not self.cfg.telegram_bot_token:
            return None
        app = Application.builder().token(self.cfg.telegram_bot_token).concurrent_updates(True).build()
        self.app = app
        if not self.chat_id:
            app.add_handler(MessageHandler(filters.ALL, self.setup_reply))
            return app

        me = filters.Chat(chat_id=self.chat_id)
        app.add_handler(MessageHandler(filters.TEXT & me, self.log_incoming), group=-1)
        for name, fn in self.commands.items():
            app.add_handler(CommandHandler(name, fn, filters=me))
        app.add_handler(CallbackQueryHandler(self.on_button))
        app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & me, self.on_text))
        media = filters.PHOTO | filters.VIDEO | filters.VIDEO_NOTE | filters.Document.IMAGE | filters.Document.VIDEO
        app.add_handler(MessageHandler(media & me, self.on_media))
        app.add_handler(MessageHandler(filters.COMMAND & me, self.unknown_command))
        app.add_error_handler(self.on_error)
        return app

    def ctx(self) -> SimpleNamespace:
        """What the scheduled jobs get instead of Telegram's context."""
        return SimpleNamespace(bot=self.bot)

    def schedule(self) -> Scheduler:
        cfg, sch = self.cfg, Scheduler(self.tz, self.name)

        def job(fn):
            async def run():
                await fn(self.ctx())
            run.__name__ = fn.__name__
            return run

        sch.repeating(job(self.poll_job), every_s=max(2, cfg.poll_minutes) * 60, first_s=20)
        if cfg.meeting_weekdays:  # the meeting without a long session: on the last meeting day, and the day after
            # as a safety net (it only runs when there's still no plan)
            last = cfg.meeting_weekdays[-1]
            sch.daily(job(self.fallback_meeting_job), cfg.meeting_time, (last, (last + 1) % 7))
        # One message per morning: on the question days at the time of the question, on the others at the morning time.
        asking = self.question_days()
        sch.daily(job(self.morning_job), cfg.wellbeing_time, asking)
        sch.daily(job(self.morning_job), cfg.morning_time, tuple(d for d in range(7) if d not in asking))
        if cfg.missed_check_time:
            sch.daily(job(self.missed_job), cfg.missed_check_time)
        days = tuple(DAY_NAMES.index(d) for d in cfg.wellbeing_days if d in DAY_NAMES)
        if days and not asking:  # a question later in the day is a message of its own
            sch.daily(job(self.wellbeing_job), cfg.wellbeing_time, days)
        return sch

    # ---------------------------------------------------------------- one question at a time
    MORNING_GRACE_MIN = 15  # the morning message takes the AI a few minutes

    def question_days(self) -> tuple[int, ...]:
        """The weekdays on which the morning message has the question. None when the question is set to the afternoon."""
        if clock_of(self.cfg.wellbeing_time) >= (12, 0):
            return ()
        return tuple(DAY_NAMES.index(d) for d in self.cfg.wellbeing_days if d in DAY_NAMES)

    def morning_clock(self, day: date) -> tuple[int, int]:
        """The time of that day's one morning message."""
        return clock_of(self.cfg.wellbeing_time if day.weekday() in self.question_days() else self.cfg.morning_time)

    def asked_today(self) -> bool:
        """The coach asked something today that isn't answered yet: no second question on top of it."""
        q = self.store.get("open_question")
        return bool(q) and q["ts"] >= self.start_of_day()

    def start_of_day(self) -> float:
        return self.local_now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()

    def in_the_middle(self) -> bool:
        """Busy with something else: the intake, going through a plan, or a check-in after training."""
        return bool(self.staff.intake_active() or self.reviewing() or self.store.pending_checkin())

    def morning_to_come(self) -> bool:
        """True while this morning's message still has to come: a question planned for today goes along with it."""
        now = self.local_now()
        at = self.morning_clock(now.date())
        return now < now.replace(hour=at[0], minute=at[1], second=0, microsecond=0) \
            + timedelta(minutes=self.MORNING_GRACE_MIN)

    async def start(self) -> None:
        """Starts this athlete's coach: Telegram (if set up) and the jobs, once the settings are complete."""
        self.notice_update()
        if self.cfg.telegram_bot_token:
            self.spawn(self._start_telegram())
        if not self.can_talk():
            log.info("%s: waiting for settings (%s) before coaching", self.name, ", ".join(self.missing()))
            return
        if not self.connected():
            # The head coach can already hold the intake; the rest waits for intervals.icu.
            log.info("%s: intervals.icu not connected yet; only the intake for now", self.name)
            if not self.store.get("greeted") and not self.store.get("profile"):
                self.store.set("greeted", True)
                self.spawn(self.begin_intake(self.bot))
            return
        self.scheduler = self.schedule()
        if self.store.get("profile"):
            self.spawn(self.staff._refresh_gaps_quietly())
            self.spawn(self.seed_log_quietly())
            self.spawn(self.staff.tidy_fixed(self.today()))
            self.spawn(self.sync_goal_calendar())
            self.spawn(self.redo_morning_advice())
            self.spawn(self.repair_checkin_logs())
            self.spawn(self.redo_race_day_morning())
            if not self.cfg.coach_plans:
                self.store.delete("coach_plans_adopted")
            elif not self.store.get("coach_plans_adopted") and not self.staff.intake_active() \
                    and not self.store.get("first_meeting_pending"):
                self.spawn(self.adopt_coach_plans())
        if not self.store.get("greeted"):
            self.store.set("greeted", True)
            await self.send(self.bot, self.t("👋 Your coaching staff is online.") + "\n\n" + self.t.help)
            if not self.store.get("profile"):
                self.spawn(self.begin_intake(self.bot))
        elif self.staff.intake_active() and self.store.get("intake_overview") == NOT_CONNECTED:
            self.spawn(self.connected_during_intake())
        elif self.store.get("first_meeting_pending") and not self.store.get("team_proposal"):
            self.spawn(self.first_meeting())

    async def _start_telegram(self) -> None:
        delay = 30
        while True:
            app = self.build()
            try:
                await app.initialize()
                await self.post_init(app)
                await app.start()
                await app.updater.start_polling(allowed_updates=["message", "callback_query"])
                self.bot, self.telegram_on, self.telegram_error = app.bot, True, ""
                log.info("%s: Telegram connected", self.name)
                if not self.chat_id:
                    log.info("%s: no Telegram chat id yet: send the bot a message to get it.", self.name)
                return
            except InvalidToken:
                self.telegram_error = "token"
                log.error("%s: Telegram refused the bot token. The panel keeps working.", self.name)
                return
            except asyncio.CancelledError:
                raise
            except Exception as e:
                self.telegram_error = "network"
                log.warning("%s: could not connect to Telegram (%s); trying again in %s s", self.name, e, delay)
                try:
                    await app.shutdown()
                except Exception:
                    pass
                self.app = None
                await asyncio.sleep(delay)
                delay = min(delay * 2, 600)

    async def stop(self) -> None:
        if self.scheduler:
            self.scheduler.stop()
            self.scheduler = None
        for task in list(self.tasks):
            task.cancel()
        app, self.app, self.telegram_on = self.app, None, False
        self.bot = NoTelegram()
        if app:
            for step in (lambda: app.updater.stop() if app.updater and app.updater.running else None,
                         lambda: app.stop() if app.running else None, app.shutdown):
                try:
                    result = step()
                    if result is not None:
                        await result
                except Exception:
                    log.debug("Stopping Telegram", exc_info=True)

    async def wellbeing_job(self, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        """A short 'how are you?' from the head coach; the answer flows into the normal chat and reaches the team."""
        text = await self.morning_question()
        if text:
            await self.send(ctx.bot, text)

    async def morning_question(self, below: str = "") -> str:
        """The text of the morning question, or empty when there's no reason to ask one now. `below`: the morning
        advice it comes under, when both go in one message."""
        if self.in_the_middle():
            return ""
        if self.store.athlete_spoke_since(self.start_of_day()):
            log.info("No wellbeing check-in: the athlete already talked with the coach today")
            return ""
        if self.asked_today():
            log.info("No wellbeing check-in: another question of today is still open")
            return ""
        if self.store.get("race_day_briefed") == self.today().isoformat():
            return ""  # race day: the plan for the day was this morning's message
        try:
            text = await self.staff.wellbeing_opener(self.today(), below=below)
        except Exception:
            log.exception("Wellbeing check-in failed")
            return ""
        self.open_question("wellbeing")
        return text

    def notify_tip(self) -> str:
        """No app notifications set up yet? Then a tip in the morning message, at most once a week and three times in all."""
        if not self.home or self.cfg.notify_service:
            return ""
        shown = self.store.get("notify_tip") or {"count": 0, "last": 0}
        if shown["count"] >= 3 or time.time() - shown["last"] < 7 * 86400:
            return ""
        self.store.set("notify_tip", {"count": shown["count"] + 1, "last": time.time()})
        return self.t("💡 Tip: turn on notifications, so you see it on your phone when I write. In Home Assistant: open "
                      "Coach in the sidebar → ⚙️ Settings → Notifications, pick your phone and tap \"Send a test\".")

    async def redo_morning_advice(self) -> None:
        """Once after the update to 1.4.9: today's go/skip advice again, now with the day's other sessions in view."""
        if self.store.get("morning_advice_redone"):
            return
        self.store.set("morning_advice_redone", True)
        now = datetime.now(self.tz)
        if (now.hour, now.minute) < self.morning_clock(now.date()):
            return  # the morning round still comes today
        try:
            messages = await self.staff.optional_advice(self.today(), again=True)
        except Exception:
            log.exception("Redoing the optional-session advice failed")
            return
        if messages:
            text = "\n\n".join([self.t("🔁 This morning's advice again, now with all of today's sessions:")] + messages)
            self.store.add_chat("assistant", text)
            await self.send(self.bot, text)

    async def repair_checkin_logs(self) -> None:
        """Once after the update to 1.4.10: check-in answers saved twice are saved once, also in intervals.icu."""
        if self.store.get("checkin_logs_repaired"):
            return
        self.store.set("checkin_logs_repaired", True)
        try:
            n = await self.staff.repair_checkin_logs()
            if n:
                log.info("Repaired the coach log of %d session(s)", n)
        except Exception:
            log.exception("Repairing the coach logs failed")

    RACE_REDO_UNTIL = 15  # after this hour a race-day plan for today no longer helps

    def local_now(self) -> datetime:
        return datetime.now(self.tz)

    async def redo_race_day_morning(self) -> None:
        """Once after the update to 1.4.11: on race day this morning's 'plan the coming week?' becomes the race-day
        message (the plan for today, or one question for the start time)."""
        if self.store.get("race_day_redone"):
            return
        self.store.set("race_day_redone", True)
        today = self.today()
        now = self.local_now()
        if (now.hour, now.minute) < self.morning_clock(now.date()) or self.store.get("race_day_briefed") == today.isoformat():
            return  # the morning round still comes today, or already gave the race-day message
        try:
            race = await self.staff.find_race_today(today)
            if not race or self.race_started(race) or now.hour >= self.RACE_REDO_UNTIL:
                return  # the race is (likely) over: no plan for the day and no 'what time do you start?' any more
            if SPORT_GROUP.get(race.get("sport") or "Run", race.get("sport")) in await self.staff.done_today(today):
                return  # already run (the start time wasn't known)
            await self.race_day_morning(self.bot, race, again=True)
        except Exception:
            log.exception("Redoing the race-day morning failed")

    def race_started(self, race: dict, hours: float = 0) -> bool:
        """True once the race's start time (plus some hours) has passed; False when the start time isn't known."""
        start = race.get("start_time") or ""
        if not start:
            return False
        h, m = (int(x) for x in start.split(":")[:2])
        now = datetime.now(self.tz)
        return now >= now.replace(hour=h, minute=m, second=0, microsecond=0) + timedelta(hours=hours)

    async def race_day_morning(self, bot, race: dict, again: bool = False) -> None:
        """Race day: no 'plan the coming week?' but the plan for today, built around the start time. Only when the
        start time is nowhere to be found the coach asks for it, once. The coming week is planned in the evening."""
        message = await self.race_day_text(race, again)
        if message:
            await self.send(bot, message)

    async def race_day_text(self, race: dict, again: bool = False) -> str:
        if self.staff.intake_active() or self.reviewing():
            return ""
        today = self.today()
        self.store.set("race_day_briefed", today.isoformat())
        start, message = await self.staff.race_day_message(today, race)
        if not message:
            return ""
        if again:
            message = self.t("🔁 This morning's message again, now with your race in mind:") + "\n\n" + message
        self.store.add_chat("assistant", message)  # so the answer to it is understood
        if not start:
            self.open_question("race_start", race=race["date"])
        return message

    async def race_start_answer(self, bot, text: str) -> bool:
        """The answer to 'what time do you start?': the race-day plan follows. False when it held no start time
        (then it's an ordinary chat message)."""
        today = self.today()
        race = self.staff.race_today(today)
        if not race:
            return False
        start, message = await self.staff.race_day_message(today, race, answer=text)
        if not start or not message:
            return False
        self.store.add_chat("assistant", message)
        await self.send(bot, message)
        return True

    async def morning_job(self, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        """The one message of the morning: what changed in the sessions ahead, go/skip advice for an optional session, and
        one question."""
        today = self.today()
        pending = self.store.get("first_meeting_pending")
        if pending and not self.staff.intake_active() and str(pending) < today.isoformat():
            # The team proposal wasn't answered: the staff starts anyway, with the team as it is.
            self.store.delete("team_proposal")
            self.spawn(self.first_meeting())
        race = None
        try:
            race = await self.staff.find_race_today(today)
        except Exception:
            log.exception("Checking for a race today failed")
        news = "" if race else self.news_text()
        parts: list[str] = [news] if news else []  # everything of this morning goes in one message
        rows: list = []
        try:
            parts += await self.staff.roll_flexible(today)
        except Exception:
            log.exception("Rolling flexible workouts failed")
        seen, buttons = await self.look()
        parts += [seen] if seen else []
        rows += buttons
        changed, buttons = await self.morning_adapt()  # before the advice: it may take out or change today's session
        parts += [changed] if changed else []
        rows += buttons
        try:
            parts += await self.staff.optional_advice(today)
        except Exception:
            log.exception("Optional-session advice failed")
        if not race:
            offer, buttons = "", []
            if self.cfg.meeting_weekdays and today.weekday() == self.cfg.meeting_weekdays[-1]:
                offer, buttons = self.weekend_offer()
            elif today.weekday() == self.fallback_weekday():
                offer, buttons = self.week_unplanned()
            if not offer:
                offer, buttons = self.coach_plans_offer()
            parts += [offer] if offer else []
            rows += buttons
        learned = self.staff.learned_text()
        parts += [learned] if learned else []
        tip = self.notify_tip()
        parts += [tip] if tip else []
        text = "\n\n".join([self.t("☀️ Good morning!")] + parts) if parts else ""
        if text:
            self.store.add_chat("assistant", text)  # so the head coach knows what he advised this morning
        question = await self.question_of_the_morning(race, text)
        if text or question:
            await self.send(ctx.bot, "\n\n".join(x for x in (text, question) if x),
                            InlineKeyboardMarkup(rows) if rows else None)
        await self.sync_goal_calendar()
        try:
            await self.staff.track_goals(today)
        except Exception:
            log.warning("Measuring the goals failed", exc_info=True)
        try:  # a week without a staff meeting still gets its diary entry
            yesterday = today - timedelta(days=1)
            if today.weekday() == 0 and self.store.latest_plan():
                await self.staff.write_week_diary(yesterday)
        except Exception:
            log.warning("Writing the week in the training diary failed", exc_info=True)
        try:
            await self.staff.complete_profile(today)  # what it finds is in tomorrow's morning message
        except Exception:
            log.warning("Reading back the conversation for the profile failed", exc_info=True)
        try:
            await self.staff.review_profile(today, force=False)
        except Exception:
            log.warning("Reviewing the profile failed", exc_info=True)

    async def question_of_the_morning(self, race: dict | None, advice: str) -> str:
        """The one thing this morning is about, at the end of the morning message: the race of today, a moment to look
        back, or how it's going (with the question the coach had planned for now)."""
        if race:  # the plan for today; the coming week is planned this evening
            try:
                return await self.race_day_text(race)
            except Exception:
                log.exception("The race-day message failed")
                return ""
        text = await self.reflection_text()
        if text:
            return text
        if self.today().weekday() in self.question_days():
            return await self.morning_question(below=advice)
        return await self.planned_question()

    async def reflection_moment(self, bot) -> bool:
        text = await self.reflection_text()
        if text:
            await self.send(bot, text)
        return bool(text)

    async def reflection_text(self) -> str:
        """A moment to look back: after a race, a goal, missed sessions, an injury or illness that is over, or a block.
        Not in the middle of something else."""
        if self.in_the_middle() or self.asked_today():
            return ""
        due = self.staff.due_reflection(self.today())
        if not due:
            return ""
        try:
            message = await self.staff.reflect(self.today(), due)
        except Exception:
            log.exception("The reflection moment failed")
            return ""
        if not message:
            return ""
        self.open_question("reflection")
        return "🪞 " + message

    async def sync_goal_calendar(self) -> str:
        """Races and goals with a date into intervals.icu. Returns a short line for the athlete ('' when nothing new)."""
        if not self.connected():
            return ""
        try:
            written, errors = await self.staff.sync_goal_calendar(self.today())
        except Exception:
            log.warning("Putting races and goals in the calendar failed", exc_info=True)
            return ""
        msg = self.t("📅 Put {n} race(s) and goal(s) in your intervals.icu calendar.", n=written) if written else ""
        if errors:
            log.warning("Some races or goals could not be written: %s", errors)
        return msg

    async def post_init(self, app: Application) -> None:
        try:
            await app.bot.set_my_commands([BotCommand(c, self.t(d)) for c, d in MENU_COMMANDS])
        except Exception:
            log.warning("Could not set the Telegram command menu")

    async def begin_intake(self, bot) -> None:
        if self.connected():
            await self.send(bot, self.t("🤝 Let's start with an intake, like a first meeting with a new coach. "
                                        "We've had a look at your last 12 months in intervals.icu…"))
        else:
            await self.send(bot, self.t("🤝 Hi, I'm your head coach. Let's start with a short intake, like a first "
                                        "meeting with a new coach. Afterwards I'll propose a team of coaches for you."))
        try:
            await self.send(bot, await self.staff.start_intake(self.today(), self.connected()))
        except Exception as e:
            log.exception("Starting intake failed")
            await self.send(bot, f"⚠️ Could not start the intake: {e}\nTry again with /intake.")

    async def connected_during_intake(self) -> None:
        """intervals.icu was connected while the intake was going on: the head coach reads the history now."""
        try:
            await self.staff.load_intake_overview(self.today())
        except Exception:
            log.exception("Reading the training history failed")
            return
        await self.send(self.bot, self.t("✓ intervals.icu is connected. I'm looking at your training history now, "
                                         "so I'll take it into account."))

    async def first_meeting(self) -> None:
        """The staff's first look at the last two months, with a baseline assessment and a first plan."""
        if not self.connected():
            return
        if self.store.latest_plan():  # a plan came some other way meanwhile (e.g. /meeting)
            self.store.delete("first_meeting_pending")
            return
        if self.cfg.coach_plans:
            await self.refresh_season(self.bot)
            self.store.set("coach_plans_adopted", True)
        # The mark goes only once there's a plan: if the app restarts halfway (an update, saved settings), the
        # first meeting starts again instead of never coming.
        if await self.run_meeting(self.bot, "🧑‍🤝‍🧑 The staff is reviewing your last two months and history. "
                                            "Your first assessment and plan follow in a few minutes.", initial=True):
            self.store.delete("first_meeting_pending")
            await self.ask_next(self.bot)

    async def after_intake(self, bot) -> None:
        await self.sync_goal_calendar()
        if self.staff.upcoming_races(self.today()) or self.staff.active_goals():
            await self.send_goals(bot)
        for g in self.staff.active_goals():
            if not g.get("smart_ok", True) and g.get("proposal"):
                await self.present_goal(bot, g, new=False)
        if not self.store.latest_plan():
            self.store.set("first_meeting_pending", self.today().isoformat())
        proposal = self.store.get("team_proposal")
        if proposal:
            await self.present_team(bot, proposal)
        elif self.store.get("first_meeting_pending"):
            await self.start_first_meeting(bot)

    async def start_first_meeting(self, bot) -> None:
        if self.connected():
            await self.first_meeting()
        else:
            await self.send(bot, self.t("📈 As soon as you connect intervals.icu (Coach panel in Home Assistant → ⚙️ "
                                        "Settings → intervals.icu), the staff looks at your last two months and you get "
                                        "a first assessment and plan."))

    def guidance_text(self, guidance: str) -> str:
        return {"light": self.t("light: a weekly plan, a morning question on Mondays, no reminders"),
                "normal": self.t("normal: check-ins after training, a morning question on Monday and Thursday, a "
                                 "reminder after 3 hours"),
                "close": self.t("close: check-ins after training, a morning question on Monday, Wednesday and Friday, "
                                "a reminder after 2 hours")}.get(guidance, guidance)

    async def present_team(self, bot, proposal: dict) -> None:
        lines = [self.t("👥 My proposal for your fixed staff (they join every weekly meeting):")]
        for r in proposal["team"]:
            role = roles.ROLES[r]
            reason = proposal["reasons"].get(r, "")
            lines.append(f"{role.emoji} {self.t(role.title)}" + (f": {reason}" if reason else ""))
        on_call = [r for r in roles.ROLES if r not in proposal["team"]]
        if on_call:
            lines.append("")
            lines.append(self.t("On call, when there's a reason: {names}.",
                                names=", ".join(f"{roles.ROLES[r].emoji} {self.t(roles.ROLES[r].title)}" for r in on_call)))
        lines.append("")
        lines.append(self.t("Guidance") + ": " + self.guidance_text(proposal["guidance"]))
        await self.send(bot, "\n".join(lines), InlineKeyboardMarkup([[
            InlineKeyboardButton(self.t("✅ Start like this"), callback_data="tm:ok"),
            InlineKeyboardButton(self.t("✏️ Adjust"), callback_data="tm:edit")]]))

    async def accept_team(self, bot) -> None:
        proposal = self.store.get("team_proposal")
        if not proposal:
            await self.send(bot, self.t("This proposal is no longer open. /team makes a new one."))
            return
        self.store.delete("team_proposal")
        g = GUIDANCE.get(proposal["guidance"], GUIDANCE["normal"])
        data = {"team": proposal["team"], "wellbeing_days": g["wellbeing_days"], "planning": dict(g["planning"])}
        await self.send(bot, self.t("👍 Done, that's your team. You can change it any time under ⚙️ Settings in the "
                                    "Coach panel."))
        if self.on_settings:
            # Saving restarts this coach with the new settings; the new one holds the first meeting when it's due.
            asyncio.get_running_loop().create_task(self.on_settings(data))
            if not self.connected() and self.store.get("first_meeting_pending"):
                await self.start_first_meeting(bot)
            return
        self.staff.team = roles.clean_team(proposal["team"])
        if self.store.get("first_meeting_pending"):
            await self.start_first_meeting(bot)

    async def edit_team(self, bot) -> None:
        if not self.store.get("team_proposal"):
            await self.send(bot, self.t("This proposal is no longer open. /team makes a new one."))
            return
        self.store.set("awaiting_team_edit", True)
        await self.send(bot, self.t("What would you like different? For example a coach added or removed, or more or "
                                    "less guidance. Tell me and I'll make a new proposal."))

    async def revise_team(self, bot, feedback: str) -> None:
        proposal = await self.staff.propose_team(self.today(), feedback=feedback,
                                                 previous=self.store.get("team_proposal"))
        if proposal:
            await self.present_team(bot, proposal)
        else:
            await self.send(bot, self.t("I couldn't make a proposal; tell me a bit more about your goals first."))

    async def cmd_team(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        bot = ctx.bot
        await self.typing(bot)
        try:
            proposal = await self.staff.propose_team(self.today())
        except LLMError as e:
            await self.send(bot, f"⚠️ {self.t(str(e))}")
            return
        if proposal:
            await self.present_team(bot, proposal)
        else:
            await self.send(bot, self.t("I couldn't make a proposal; tell me a bit more about your goals first."))

    async def need_intervals(self, bot) -> None:
        await self.send(bot, self.t("📈 For this I need your training data. Connect intervals.icu first: in Home "
                                    "Assistant open the Coach panel → ⚙️ Settings → intervals.icu (API key and "
                                    "athlete ID, with a test button). Then I'll get going right away."))

    async def setup_reply(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        if update.effective_chat:
            await update.effective_chat.send_message(
                f"Hi! Your chat id is {update.effective_chat.id}.\n"
                "Put it in the Coach panel in Home Assistant: ⚙️ Settings → Telegram → Chat ID.")

    async def on_error(self, update: object, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        log.error("Unhandled error", exc_info=ctx.error)

    # ---------------------------------------------------------------- polling & check-ins
    async def poll_job(self, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        today = self.today()
        try:
            acts = await self.iv.activities((today - timedelta(days=2)).isoformat(), today.isoformat())
        except Exception:
            log.exception("Polling intervals.icu failed")
            return
        first_run = not self.store.get("initialized")
        for a in sorted(acts, key=lambda a: a.get("start_date_local") or ""):
            if self.store.has_activity(str(a["id"])):
                continue
            ignored = a.get("type") in self.cfg.ignore_types
            self.store.add_activity(a, "seen" if first_run or ignored else "queued")
        if first_run:
            self.store.set("initialized", True)

        pending = self.store.pending_checkin()
        if pending and pending["asked_at"] and time.time() - pending["asked_at"] > CHECKIN_TIMEOUT_H * 3600:
            await self.staff.close_checkin(pending)
        # What the athlete put or wrote in intervals.icu; in the morning that goes in the morning message.
        if not self.quiet_now() and not self.morning_to_come():
            if await self.news_round(ctx.bot):
                return  # one message at a time: the rest comes with the next round
            await self.look_round(ctx.bot)
        await self.remind(ctx.bot)
        await self.ask_next(ctx.bot)
        if not self.quiet_now() and self.connected():
            await self.test_round(ctx.bot)
        # After the check-ins: a new session is asked about first, and the planned question can take it into account.
        await self.ask_follow_up(ctx.bot)

    async def ask_follow_up(self, bot) -> None:
        """A question the head coach planned himself (later today or tomorrow). Not at night, not in the middle of
        something else, and one from an earlier day not before this morning's message, which takes it along."""
        planned = self.store.get("follow_up")
        if not planned or self.quiet_now():
            return
        if planned["date"] < self.local_now().date().isoformat() and self.morning_to_come():
            return
        question = await self.planned_question()
        if question:
            await self.send(bot, question)

    async def planned_question(self) -> str:
        """The planned question that is due, in the words of now; empty when there's nothing to ask. It's only
        forgotten once it's asked or answered: when the AI can't be reached, the next round tries again."""
        if self.in_the_middle() or self.asked_today():
            return ""
        planned = self.store.get("follow_up")
        question = self.staff.follow_up_due(self.local_now())
        if not planned or not question:
            return ""
        started = time.time()
        question = await self.staff.recheck_follow_up(question, float(planned["asked"]))
        if question is None or self.chat_lock.locked() or self.store.athlete_spoke_since(started):
            return ""  # the athlete is talking right now: look again with what they say
        if not self.staff.drop_follow_up(planned) or not question:
            return ""
        self.store.add_chat("assistant", question)  # so the head coach knows what the answer is about
        self.open_question("follow_up")
        return question

    # ---------------------------------------------------------------- reminders & open questions
    def quiet_now(self) -> bool:
        h = datetime.now(self.tz).hour
        return h >= QUIET_HOURS[0] or h < QUIET_HOURS[1]

    def open_question(self, kind: str, **extra) -> None:
        """Remember that the coach asked something, so we can nudge once if there's no answer."""
        self.store.set("open_question", {"kind": kind, "ts": time.time(), "reminded": False, **extra})

    async def remind(self, bot) -> None:
        """One friendly nudge, a few hours after an unanswered question. Never at night."""
        hours = self.cfg.reminder_hours
        if not hours or self.quiet_now() or self.staff.intake_active():
            return
        now = time.time()
        # One message in the morning is enough: a reminder about something from before today waits until noon.
        too_early = self.local_now().hour < 12
        pending = self.store.pending_checkin()
        if pending and too_early and (pending["asked_at"] or now) < self.start_of_day():
            return
        if pending and pending["state"] == "followup":
            # The athlete already told how it went; asking "how did it go?" again about a follow-up question looks like
            # the coach forgot. It closes by itself.
            pending = None
        if pending and pending["asked_at"] and not pending["reminded_at"] and now - pending["asked_at"] > hours * 3600:
            self.store.db.execute("UPDATE activities SET reminded_at=? WHERE id=?", (now, pending["id"]))
            self.store.db.commit()
            day = (pending["start_local"] or "")[:10]
            text = (self.t("Just checking in about your training of today 🙂 How did it go?")
                    if day == self.today().isoformat() else
                    self.t("Just checking in about your training of {day} 🙂 How did it go?", day=self.t.day(day)))
            self.store.add_chat("assistant", text)  # so the coach knows what the answer is about
            await self.send(bot, text,
                            InlineKeyboardMarkup([[InlineKeyboardButton(self.t("Skip"), callback_data=f"s:{pending['id']}")]]))
            return
        q = self.store.get("open_question")
        if not q:
            return
        if now - q["ts"] > CHECKIN_TIMEOUT_H * 3600:
            self.store.delete("open_question")
        elif too_early and q["ts"] < self.start_of_day():
            return
        elif not q["reminded"] and now - q["ts"] > hours * 3600:
            text = (self.t("Still curious about the missed session. All good with you?") if q["kind"] == "missed"
                    else self.t("What time do you start today? Then I'll make your plan for the day around it 🏁")
                    if q["kind"] == "race_start"
                    else self.t("Curious how you're doing 🙂 Got a moment to let me know?"))
            q["reminded"] = True
            self.store.set("open_question", q)
            self.store.add_chat("assistant", text)
            await self.send(bot, text)

    async def missed_job(self, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        """Evening check: was a planned session not done today? Then ask if everything is OK."""
        if self.staff.intake_active() or self.reviewing():
            return
        if self.cfg.coach_plans and self.staff.active_illness():
            return  # ill: of course nothing was done
        await self.staff.sync_calendar(self.today(), self.today())
        today = self.today().isoformat()
        planned = [w for w in self.store.scheduled_on(today)
                   if not w["optional"] and not w["missed_asked"] and (not w["flex_until"] or w["flex_until"] <= today)]
        if not planned:
            return
        try:
            acts = await self.iv.activities(today, today)
        except Exception:
            log.exception("Missed-session check failed")
            return
        group = lambda t: SPORT_GROUP.get(t or "", t)  # noqa: E731
        done: dict[str, int] = {}
        for a in acts:
            done[group(a.get("type"))] = done.get(group(a.get("type")), 0) + 1
        # Count everything on the calendar today per sport, flexible ones still in their window included.
        scheduled: dict[str, list] = {}
        for w in self.store.scheduled_on(today):
            scheduled.setdefault(group(w["sport"]), []).append(w)
        planned_ids = {w["id"] for w in planned}
        missed = []
        for g, ws in scheduled.items():
            n_missed = len(ws) - done.get(g, 0)
            # Flexible sessions whose window continues just move to tomorrow: count those as the missed ones first.
            n_missed -= len([w for w in ws if w["id"] not in planned_ids and not w["optional"]])
            n_missed -= len([w for w in ws if w["optional"]])  # skipping an optional session is fine
            if n_missed > 0:
                missed += [w for w in ws if w["id"] in planned_ids][-n_missed:]
        if not missed:
            return
        for w in missed:
            self.store.update_workout(w["id"], missed_asked=1)
        names = self.t(" and ").join(w["name"] for w in missed)
        text = self.t("I see {names} from today isn't done (or hasn't come in yet). Everything OK?", names=names)
        # The athlete may already have said so today ("no time to ride today"): then asking makes it look like the
        # coach forgot. Let the coach check the conversation of today first.
        start_of_day = self.start_of_day()
        if self.store.athlete_spoke_since(start_of_day):
            text = await self.staff.recheck_follow_up(text, start_of_day)
        if not text:
            log.info("No missed-session question: the athlete already talked about it today")
            return
        self.store.add_chat("assistant", text)
        self.open_question("missed", workouts=[w["id"] for w in missed])
        await self.send(ctx.bot, text)

    async def ask_next(self, bot) -> None:
        if self.store.pending_checkin() or self.staff.intake_active() or self.reviewing():
            return
        row = self.store.next_queued()
        if not row:
            return
        try:
            a = await self.iv.activity(row["id"])
        except Exception:
            log.exception("Could not load activity %s", row["id"])
            return
        text = self.checkin_text(a, await self.staff.checkin_opener(row["id"]))
        self.staff.words_known(a)
        await self.send(bot, text,
                        InlineKeyboardMarkup([[InlineKeyboardButton(self.t("Skip"), callback_data=f"s:{row['id']}")]]))
        self.store.add_chat("assistant", text)  # so the head coach knows the check-in that follows
        self.store.set_activity_state(row["id"], "asked", asked_at=time.time())

    def checkin_text(self, a: dict, opener: str = "") -> str:
        """The stats line, then the coach's own view and questions; the standard questions when there is none."""
        emoji = SPORT_EMOJI.get(a.get("type"), "💪")
        stats = []
        if a.get("distance"):
            stats.append(f"{a['distance'] / 1000:.1f} km")
        if a.get("moving_time"):
            m = a["moving_time"] // 60
            stats.append(f"{m // 60}h{m % 60:02d}" if m >= 60 else f"{m} min")
        if p := pace_str(a):
            stats.append(p)
        if a.get("icu_average_watts"):
            stats.append(f"{a['icu_average_watts']} W")
        if a.get("average_heartrate"):
            stats.append(f"HR {a['average_heartrate']}")
        if a.get("icu_training_load"):
            stats.append(f"load {a['icu_training_load']}")
        if opener:  # the coach opens like a person, with the numbers that matter in his own words
            return opener
        lines = [f"{emoji} " + self.t("I see you've done your training of {day}!", day=self.t.day(a.get("start_date_local", ""))),
                 " · ".join(stats)]
        feel, rpe = a.get("feel"), a.get("icu_rpe") or a.get("perceived_exertion")
        if feel or rpe:
            lines.append(" · ".join(x for x in [f"{self.t('Feel')}: {FEEL_LABELS.get(feel, feel)}" if feel else "",
                                                 f"RPE {rpe}" if rpe else ""] if x))
        lines.append("\n" + self.t("How did it go? What did you eat and drink before and during? Any niggles?"))
        return "\n".join(lines)

    async def after_checkin(self, bot, row) -> None:
        await self.ask_next(bot)
        today = self.today()
        started = (row["start_local"] or "")[:10]
        if (today.weekday() in self.cfg.meeting_weekdays and started == today.isoformat()
                and (row["moving_time"] or 0) >= await self.long_session_minutes(today) * 60
                and not self.staff.race_today(today)  # after a race: the coming week is planned in the evening
                and (not self.week_done() if self.cfg.coach_plans else
                     not self.store.meeting_held(week_key(today)) and not self.coming_plan(today))):
            if self.cfg.coach_plans:
                await self.weekly_round(bot)
                return
            await self.run_meeting(bot, "Great work on the long session! 💪 The staff is meeting now, "
                                        "the review and plan follow in a few minutes.")

    async def long_session_minutes(self, today: date) -> int:
        """The set number of minutes, or automatic: 80% of the usual longest session per week (last 8 weeks)."""
        if self.cfg.long_session_minutes:
            return self.cfg.long_session_minutes
        cached = self.store.get("long_session_auto") or {}
        if cached.get("date") == today.isoformat():
            return cached["minutes"]
        minutes = 90
        try:
            acts = await self.iv.activities((today - timedelta(days=56)).isoformat(), today.isoformat())
            longest: dict = {}
            for a in acts:
                if a.get("type") in self.cfg.ignore_types or not a.get("start_date_local"):
                    continue
                week = date.fromisoformat(a["start_date_local"][:10]).isocalendar()[:2]
                longest[week] = max(longest.get(week, 0), (a.get("moving_time") or 0) / 60)
            weeks = sorted(m for m in longest.values() if m >= 20)
            if len(weeks) >= 3:
                minutes = int(max(30, min(300, round(weeks[len(weeks) // 2] * 0.8 / 5) * 5)))
        except Exception:
            log.warning("Could not work out the long session from intervals.icu; using 90 minutes")
        self.store.set("long_session_auto", {"date": today.isoformat(), "minutes": minutes})
        return minutes

    # ---------------------------------------------------------------- meeting & plan
    async def fallback_meeting_job(self, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        today = self.today()
        if self.coming_plan(today) and not self.cfg.coach_plans:
            # the weekend meeting (or a plan asked for in the chat) already covers the coming days; with a plan for
            # several weeks the head coach does look back at the week instead
            await self.block_check_in(ctx.bot, today)
            return
        race = self.staff.race_today(today)
        if race and race.get("start_time") and not self.race_started(race, hours=RACE_DONE_H):
            # A late race: the coming week is planned a few hours after the start, not during the race.
            h, m = (int(x) for x in race["start_time"].split(":")[:2])
            now = datetime.now(self.tz)
            ready = now.replace(hour=h, minute=m, second=0, microsecond=0) + timedelta(hours=RACE_DONE_H)
            if ready.date() == now.date() and ready.hour < QUIET_HOURS[0]:
                self.spawn(self._meeting_at(ready))
            return  # otherwise the morning after takes care of it
        if self.cfg.coach_plans:
            await self.weekly_round(ctx.bot)
            return
        if today.weekday() in self.cfg.meeting_weekdays or not self.store.meeting_held(week_key(today)):
            await self.run_meeting(ctx.bot, "🗓️ Time for the weekly staff meeting. Review and plan follow in a few minutes.")

    async def block_check_in(self, bot, today: date) -> None:
        """On the last meeting day, when a block of weeks covers the coming days: no new plan, but the head coach looks
        back at the week and at whether the next one still fits. Once a week; the plan stays unless the athlete agrees."""
        plan = self.coming_plan(today)
        days = self.cfg.meeting_weekdays
        if (not self.is_block(plan) or plan["status"] != "written" or not days or today.weekday() != days[-1]
                or self.meeting_lock.locked() or self.staff.intake_active() or self.reviewing()
                or self.staff.race_today(today)):
            return
        key = f"block_check:{week_key(today)}"
        if self.store.get(key):
            return
        self.store.set(key, True)
        await self.run_check(bot, plan["id"], coming=True)

    async def _meeting_at(self, when: datetime) -> None:
        await asyncio.sleep(max(0.0, (when - datetime.now(self.tz)).total_seconds()))
        await self.fallback_meeting_job(self.ctx())

    @staticmethod
    def is_block(plan) -> bool:
        """A plan for more than two weeks, made as a block (an outline, then the weeks)."""
        return bool(plan) and is_long_plan(date.fromisoformat(plan["start_date"]), date.fromisoformat(plan["end_date"]))

    def block_period(self, today: date, weeks: int) -> tuple[date, date]:
        """The days of a plan for `weeks` weeks: from today (tomorrow on a meeting day, as that evening plans ahead) up
        to the Sunday that ends the last week."""
        start = today + timedelta(days=1) if today.weekday() in self.cfg.meeting_weekdays else today
        sunday = start + timedelta(days=6 - start.weekday())
        if (sunday - start).days < 3:
            sunday += timedelta(days=7)
        return start, sunday + timedelta(days=7 * (max(1, weeks) - 1))

    def coming_plan(self, today: date):
        """A plan (draft or written) for the coming days: from tomorrow at least five days on."""
        plan = self.store.plan_covering((today + timedelta(days=1)).isoformat())
        return plan if plan and plan["end_date"] >= (today + timedelta(days=5)).isoformat() else None

    def fallback_weekday(self) -> int:
        days = self.cfg.meeting_weekdays
        return (days[-1] + 1) % 7 if days else 0

    async def offer_weekend_plan(self, bot) -> None:
        """The morning of the last meeting day: no plan for the coming week yet? Then the athlete can have it made now
        (and say what to take into account), instead of waiting for a long session or the evening."""
        text, rows = self.weekend_offer()
        if text:
            await self.tell(bot, text, InlineKeyboardMarkup(rows))

    def weekend_offer(self) -> tuple[str, list]:
        today = self.today()
        if self.cfg.coach_plans or self.meeting_lock.locked() or self.staff.intake_active() \
                or self.store.get("first_meeting_pending") \
                or not self.store.latest_plan() or self.reviewing() or self.coming_plan(today):
            return "", []
        text = self.t("📅 Today the staff plans your coming week: after your long session, or otherwise at {time}. Want "
                      "it now? Tap the button, or tell me first what to take into account (a race, busy days, a "
                      "trip).", time=self.cfg.meeting_time)
        return text, [[InlineKeyboardButton(self.t("📅 Plan the coming week now"), callback_data="pw:")],
                      [InlineKeyboardButton(self.t("🗓️ Plan the next 4 weeks"), callback_data="pw:4")]]

    async def check_week_planned(self, bot) -> None:
        """The morning after the meeting days: is there a plan for this week? If not (the meeting didn't happen or
        the plan wasn't approved), the coach gets in touch instead of waiting for the evening."""
        text, rows = self.week_unplanned()
        if text:
            await self.tell(bot, text, InlineKeyboardMarkup(rows))

    def week_unplanned(self) -> tuple[str, list]:
        today = self.today()
        if self.cfg.coach_plans or self.meeting_lock.locked() or self.staff.intake_active() \
                or self.store.get("first_meeting_pending") \
                or not self.store.latest_plan() or self.reviewing():
            return "", []
        plan = self.store.plan_covering(today.isoformat())
        if plan and plan["status"] == "written" and plan["end_date"] >= (today + timedelta(days=5)).isoformat():
            return "", []
        draft = plan if plan and plan["status"] == "draft" else None
        if draft:
            return self.t("📅 Your plan for this week is still waiting for your approval, so nothing is in your calendar "
                          "yet."), [[InlineKeyboardButton(self.t("📅 Show the plan"), callback_data=f"sp:{draft['id']}")]]
        text = self.t("📅 There's no plan for this week yet: the staff meeting didn't happen this weekend. Shall I have "
                      "the staff plan the week now? Tell me if there's anything to take into account. Otherwise it "
                      "happens automatically at {time}.", time=self.cfg.meeting_time)
        return text, [[InlineKeyboardButton(self.t("📅 Plan this week now"), callback_data="pw:")],
                      [InlineKeyboardButton(self.t("🗓️ Plan the next 4 weeks"), callback_data="pw:4")]]

    async def run_meeting(self, bot, intro: str, initial: bool = False, wishes: str = "",
                          period: tuple[date, date] | None = None) -> bool:
        """Returns True when the meeting produced a plan."""
        if self.meeting_lock.locked():
            await self.send(bot, self.t("The staff is already in a meeting, hang on…"))
            return False
        async with self.meeting_lock:
            await self.send(bot, self.t(intro))
            try:
                plan_id = await self.staff.hold_meeting(self.today(), progress=lambda t: self.send(bot, t), initial=initial,
                                                        wishes=wishes, period=period)
            except LLMError as e:
                await self.tell(bot, self.t("⚠️ The meeting failed: {e}", e=e))
                return False
            except Exception as e:
                log.exception("Meeting failed")
                await self.tell(bot, self.t("⚠️ The meeting failed: {e}", e=e))
                return False
            await self.deliver_plan(bot, plan_id)
            return True

    # ---------------------------------------------------------------- going through the plan one by one
    def reviewing(self) -> bool:
        """True while we're going through a plan session by session (and the athlete was active recently)."""
        r = self.store.get("review")
        return bool(r) and time.time() - r.get("ts", 0) < 6 * 3600

    async def deliver_plan(self, bot, plan_id: int) -> None:
        plan = self.store.plan(plan_id)
        report = ((plan["report"] if plan else "") or "").strip()
        if report:  # so the chat and the reflection know what the staff already said about the week (and the race)
            self.store.add_chat("assistant", report)
        if self.cfg.coach_plans and self.store.workouts(plan_id):
            await self.put_in_calendar(bot, plan_id)
            return
        if self.cfg.plan_review != "one_by_one" or self.is_block(plan):
            # A block of weeks (20+ sessions) is shown at once: the athlete can leave sessions out and move days later.
            if not self.store.workouts(plan_id):
                self.store.set_plan_status(plan_id, "discarded")
                await self.tell(bot, self.t("⚠️ The plan came back without any sessions, so nothing went into your "
                                            "calendar. Please ask again (for example \"plan the next four weeks\"); if it "
                                            "keeps happening, the app log shows why."))
                return
            await self.send_plan(bot, plan_id, with_report=True)
            return
        await self.send(bot, plan["report"], InlineKeyboardMarkup(
            [[InlineKeyboardButton(self.t("🗒️ Staff notes"), callback_data=f"n:{plan_id}")]]))
        # Fixed sessions don't need discussing: they go straight into the calendar.
        await self.staff.tidy_fixed(self.today())
        fixed = [w for w in self.store.workouts(plan_id) if w["fixed"] and w["approved"] and not w["event_id"]]
        if fixed:
            for w in fixed:
                try:
                    await self.staff.write_workout(w)
                except Exception:
                    log.exception("Writing fixed workout failed")
        n = len([w for w in self.store.workouts(plan_id) if not w["fixed"]])
        if not self.store.workouts(plan_id):
            # Not even a fixed session: the AI answer had nothing usable. Say so, instead of "it's in your calendar".
            self.store.set_plan_status(plan_id, "discarded")
            await self.tell(bot, self.t("⚠️ The plan came back without any sessions, so nothing went into your calendar. "
                                        "Please ask again (for example \"plan next week\"); if it keeps happening, "
                                        "the app log shows why."))
            return
        if not n:
            # Only fixed sessions: nothing to go through, and nothing of an earlier plan is offered for removal.
            self.store.set_plan_status(plan_id, "written")
            await self.send(bot, self.t("Your plan is in your calendar; there's nothing new to approve."),
                            self.plan_markup(plan_id))
            return
        self.store.set("review", {"plan_id": plan_id, "workout_id": None, "history": [], "ts": time.time()})
        await self.send(bot, self.t("Let's go through the {n} sessions of the new plan one by one.", n=n))
        await self.present_next(bot)

    async def present_next(self, bot) -> None:
        r = self.store.get("review")
        if not r:
            return
        w = self.staff.next_to_review(r["plan_id"])
        if not w:
            await self.finish_review(bot)
            return
        r.update(workout_id=w["id"], history=[], ts=time.time())
        self.store.set("review", r)
        await self.present_workout(bot, w)

    async def present_workout(self, bot, w) -> None:
        ws = [x for x in self.store.workouts(w["plan_id"]) if not x["fixed"]]
        pos = next((i for i, x in enumerate(ws, 1) if x["id"] == w["id"]), 1)
        tags = ((f" · 🔀 {self.t('flexible')}" if w["flex_until"] else "") + (f" · ❔ {self.t('optional')}" if w["optional"] else ""))
        lines = [f"{pos}/{len(ws)} · {self.staff.window_label(w)} {SPORT_EMOJI.get(w['sport'], '💪')} {w['name']} · "
                 f"{w['duration_min']} min{tags}"]
        if w["optional"] and w["condition"]:
            lines.append(f"{self.t('Only if')}: {w['condition']}")
        lines += [w["purpose"], "", w["description"].strip(), "", self.t("OK like this, or would you like something different?")]
        markup = InlineKeyboardMarkup([
            [InlineKeyboardButton(self.t("✅ OK"), callback_data=f"v:ok:{w['id']}"),
             InlineKeyboardButton(self.t("⏭️ Don't schedule"), callback_data=f"v:skip:{w['id']}")],
            [InlineKeyboardButton(self.t("✅ The rest is fine too"), callback_data=f"v:rest:{w['id']}")]])
        await self.send(bot, "\n".join(lines), markup)

    async def approve_current(self, bot, rest: bool = False) -> None:
        r = self.store.get("review")
        if not r:
            return
        errors: list[str] = []
        targets = [self.store.workout(r["workout_id"])]
        if rest:
            targets = [w for w in self.store.workouts(r["plan_id"])
                       if w["approved"] and not w["event_id"] and w["review_state"] != "skipped"]
        for w in targets:
            try:
                errors += await self.staff.replace_same_slot(r["plan_id"], w, self.today())
                await self.staff.write_workout(w)
            except Exception as e:
                log.exception("Writing workout failed")
                errors.append(f"{w['date']} {w['name']}: {e}")
        if errors:
            await self.send(bot, self.t("⚠️ Some failed (tap the button again to retry):") + "\n" + "\n".join(errors))
        await self.present_next(bot)

    async def skip_current(self, bot) -> None:
        r = self.store.get("review")
        if r:
            self.store.update_workout(r["workout_id"], approved=0, review_state="skipped")
            await self.present_next(bot)

    async def finish_review(self, bot) -> None:
        r = self.store.get("review")
        self.store.delete("review")
        if not r:
            return
        ws = self.store.workouts(r["plan_id"])
        n = len([w for w in ws if w["event_id"]])
        self.store.set_plan_status(r["plan_id"], "written" if n else "discarded")
        text = self.review_summary(ws) if n else self.t("✅ Done: nothing new went into your calendar.")
        self.store.add_chat("assistant", text)  # so the coach knows what's in the calendar and what was skipped
        await self.send(bot, text, self.plan_markup(r["plan_id"]))
        if any(w["event_id"] and not w["fixed"] for w in ws):
            # Only when new sessions went in: a plan that was skipped entirely replaces nothing.
            await self.offer_leftovers(bot, r["plan_id"])

    def review_summary(self, ws) -> str:
        """What's in the calendar after going through the plan, by name: the fixed sessions (never discussed) apart,
        and what was left out. A bare count ('3 sessions') didn't match the 4 discussed ones."""
        def line(w) -> str:
            return f"• {self.t.day(w['date'])} {SPORT_EMOJI.get(w['sport'], '💪')} {w['name']} · {w['duration_min']} min"
        lines = [self.t("✅ Done, this is in your calendar:")]
        lines += [line(w) + (f" ({self.t('fixed')})" if w["fixed"] else "")
                  for w in sorted((w for w in ws if w["event_id"]), key=lambda w: w["date"])]
        skipped = [w for w in ws if not w["event_id"] and not w["fixed"]]
        if skipped:
            lines += ["", self.t("Not scheduled:")] + [line(w) for w in skipped]
        lines += ["", self.t("Have a good training week!")]
        return "\n".join(lines)

    async def offer_leftovers(self, bot, plan_id: int) -> None:
        """Sessions of an earlier plan that the new one didn't replace stay, unless the athlete says remove them."""
        plan = self.store.plan(plan_id)
        await self.staff.sync_calendar(self.today(), date.fromisoformat(plan["end_date"]))
        rows = await self.staff.open_leftovers(plan_id, self.today())
        if not rows:
            return
        lines = [self.t("These sessions from your previous plan are still in your calendar:")]
        lines += [f"• {self.t.day(w['date'])} {SPORT_EMOJI.get(w['sport'], '💪')} {w['name']} · {w['duration_min']} min"
                  for w in rows]
        lines.append(self.t("I'll leave them unless you want them removed."))
        await self.tell(bot, "\n".join(lines), InlineKeyboardMarkup([[
            InlineKeyboardButton(self.t("👍 Keep them"), callback_data=f"y:{plan_id}"),
            InlineKeyboardButton(self.t("🗑️ Remove them"), callback_data=f"x:{plan_id}")]]))

    async def restore_calendar(self, bot) -> None:
        """Stops any plan being discussed and puts back what the bot removed from the calendar."""
        r = self.store.get("review")
        if r:
            self.store.delete("review")
            if not any(w["event_id"] for w in self.store.workouts(r["plan_id"])):
                self.store.set_plan_status(r["plan_id"], "discarded")
        self.store.delete("awaiting_feedback")
        last = self.staff.last_adjustment()
        latest = self.store.latest_plan()
        if last and (not latest or last["ts"] > latest["created_at"]):  # the last thing he did was changing sessions
            await self.undo_adjustment(bot, last["id"])
            return
        restored, errors = await self.staff.restore_removed(self.today())
        await self.staff.tidy_fixed(self.today())
        if not restored and not errors:
            await self.send(bot, self.t("I haven't removed anything from your calendar that I can put back."))
            return
        msg = self.t("↩️ Put back {n} session(s) in your intervals.icu calendar, as they were before.", n=restored)
        if errors:
            msg += "\n\n" + self.t("⚠️ Some failed (use /restore again to retry):") + "\n" + "\n".join(errors)
        await self.tell(bot, msg)

    async def review_text(self, bot, text: str) -> None:
        r = self.store.get("review")
        result = await self.staff.review_turn(r["plan_id"], r["workout_id"], text, r.get("history", []))
        r = self.store.get("review") or r
        r["history"] = r.get("history", []) + [{"role": "athlete", "content": text}, {"role": "coach", "content": result["reply"]}]
        r["ts"] = time.time()
        self.store.set("review", r)
        if result["reply"].strip():
            await self.send(bot, result["reply"])
        action = result["action"]
        if action not in ("approve", "approve_rest", "skip"):
            # What the athlete says about a session (why a day doesn't work, a sore knee) isn't forgotten after the
            # review; a plain "ok" needn't be kept, the list at the end has it.
            self.store.add_chat("user", text)
            if result["reply"].strip():
                self.store.add_chat("assistant", result["reply"])
        if action == "restore_previous":
            await self.restore_calendar(bot)
        elif action == "approve":
            await self.approve_current(bot)
        elif action == "approve_rest":
            await self.approve_current(bot, rest=True)
        elif action == "skip":
            await self.skip_current(bot)
        elif action == "revise":
            await self.present_workout(bot, self.store.workout(r["workout_id"]))

    def plan_markup(self, plan_id: int) -> InlineKeyboardMarkup | None:
        plan = self.store.plan(plan_id)
        if plan and plan["status"] == "written" and plan["end_date"] >= self.today().isoformat():
            return InlineKeyboardMarkup([[InlineKeyboardButton(self.t("✏️ Change this plan"), callback_data=f"c:{plan_id}")]])
        if not plan or plan["status"] != "draft":
            return None
        if (self.store.get("review") or {}).get("plan_id") == plan_id:
            return None  # being discussed one by one
        ws = self.store.workouts(plan_id)
        toggles = [InlineKeyboardButton(f"{'✅' if w['approved'] else '⬜'} {i}", callback_data=f"t:{w['id']}")
                   for i, w in enumerate(ws, 1)]
        rows = [toggles[i:i + 4] for i in range(0, len(toggles), 4)]
        rows.append([InlineKeyboardButton(self.t("📅 Write ✅ to intervals.icu"), callback_data=f"a:{plan_id}")])
        rows.append([InlineKeyboardButton(self.t("✏️ Request changes"), callback_data=f"c:{plan_id}"),
                     InlineKeyboardButton(self.t("🗑️ Discard"), callback_data=f"d:{plan_id}")])
        return InlineKeyboardMarkup(rows)

    async def send_plan(self, bot, plan_id: int, with_report: bool) -> None:
        plan = self.store.plan(plan_id)
        if with_report:
            await self.send(bot, plan["report"], InlineKeyboardMarkup(
                [[InlineKeyboardButton(self.t("🗒️ Staff notes"), callback_data=f"n:{plan_id}")]]))
        title = self.t("Your plan (in your calendar)") if plan["status"] == "written" else self.t("Proposed plan")
        block = self.is_block(plan)
        focus = f"{self.t('Focus')}:\n{plan['week_focus']}" if block else f"{self.t('Focus')}: {plan['week_focus']}"
        lines = [f"📅 {title} {self.t.day(plan['start_date'])} – {self.t.day(plan['end_date'])}", focus, ""]
        weeks = split_weeks(date.fromisoformat(plan["start_date"]), date.fromisoformat(plan["end_date"])) if block else []
        shown = 0
        for i, w in enumerate(self.store.plan_sessions(plan), 1):
            if block:  # a header per week; the full workout text is in the calendar, so the overview stays readable
                n = next((k for k, (a, z) in enumerate(weeks, 1) if a.isoformat() <= w["date"] <= z.isoformat()), len(weeks))
                if n != shown:
                    shown = n
                    a, z = weeks[n - 1]
                    lines.append(f"━━ {self.t('Week {n}', n=n)} · {self.t.day(a.isoformat())} – {self.t.day(z.isoformat())}")
            tags = ((f" · 📌 {self.t('fixed')}" if w["fixed"] else "") + (f" · 🔀 {self.t('flexible')}" if w["flex_until"] else "")
                    + (f" · ❔ {self.t('optional')}" if w["optional"] else ""))
            lines.append(f"{i}. {self.staff.window_label(w)} {SPORT_EMOJI.get(w['sport'], '💪')} {w['name']} · "
                         f"{w['duration_min']} min{tags}")
            if w["optional"] and w["condition"]:
                lines.append(f"   {self.t('Only if')}: {w['condition']}")
            lines.append(f"   {w['purpose']}")
            if not block and not self.cfg.coach_plans:
                lines.append("   " + w["description"].strip().replace("\n", "\n   "))
            lines.append("")
        markup = self.plan_markup(plan_id)
        if plan["status"] == "draft" and markup:
            lines.append(self.t("Tap a number to include/exclude it, then write the ✅ workouts to your calendar."))
            if block:
                lines.append(self.t("Once they're in your calendar you can move days yourself in intervals.icu: I follow "
                                    "along. The full workouts are in your calendar."))
            if self.staff.replaces_calendar(plan_id, self.today()):
                lines.append(self.t("Writing replaces the earlier version of the same sessions only. Anything else "
                                    "already in your calendar stays unless you say otherwise."))
        elif plan["status"] == "written" and markup and self.cfg.coach_plans:
            lines.append(self.t("It's in your calendar, with the full workouts. Does something not fit, or would you like it "
                                "different? Just tell me and I'll change it."))
        elif plan["status"] == "written" and markup:
            lines.append(self.t("Want something different? Tap \"Change this plan\", use /change <what>, or just tell me."))
        else:
            lines.append(f"{self.t('Status')}: {plan['status']}")
        await self.send(bot, "\n".join(lines), markup)

    # ---------------------------------------------------------------- handlers
    async def on_button(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        q = update.callback_query
        if not q or q.message is None or q.message.chat.id != self.chat_id:
            return
        self.last_active = time.time()
        kind, _, arg = (q.data or "").partition(":")
        bot = ctx.bot

        if kind == "t":
            w = self.store.db.execute("SELECT plan_id FROM workouts WHERE id=?", (int(arg),)).fetchone()
            plan = self.store.plan(w["plan_id"]) if w else None
            if not plan or plan["status"] != "draft":
                await q.answer(self.t("This plan can no longer be changed."))
                return
            self.store.toggle_workout(int(arg))
            await q.answer()
            await self.set_markup(q, self.plan_markup(plan["id"]))

        elif kind == "a":
            plan_id = int(arg)
            plan = self.store.plan(plan_id)
            if not plan or plan["status"] != "draft":
                await q.answer(self.t("This plan is not open anymore."))
                return
            await q.answer(self.t("Writing to intervals.icu…"))
            if self.cfg.coach_plans:
                if await self.put_in_calendar(bot, plan_id, report=False):
                    await self.set_markup(q, None)
                return
            written, errors = await self.staff.write_plan(plan_id, self.today())
            msg = self.t("📅 Added {n} workout(s) to your intervals.icu calendar.", n=written)
            if errors:
                msg += "\n\n" + self.t("⚠️ Some failed (tap the button again to retry):") + "\n" + "\n".join(errors)
            else:
                await self.set_markup(q, self.plan_markup(plan_id))
            await self.tell(bot, msg)
            await self.offer_leftovers(bot, plan_id)

        elif kind == "u":
            await q.answer()
            await self.set_markup(q, None)
            await self.undo_adjustment(bot, int(arg))

        elif kind == "rg":
            await q.answer()
            await self.set_markup(q, None)
            answer, _, event_id = arg.partition(":")
            await self.race_gone(bot, event_id, answer == "off")

        elif kind == "ft":
            await q.answer()
            await self.set_markup(q, None)
            answer, _, number = arg.partition(":")
            await self.answer_test(bot, int(number or 0), answer == "yes")

        elif kind == "sp":
            await q.answer()
            await self.send_plan(bot, int(arg), with_report=False)

        elif kind == "pv":
            await q.answer()
            await self.set_markup(q, None)
            await self.answer_offer(bot, arg == "yes")

        elif kind in ("m", "k"):
            await q.answer()
            await self.set_markup(q, None)
            change = self.store.get("check_change") or {}
            self.store.delete("check_change")
            if kind == "k" or change.get("plan_id") != int(arg):
                await self.tell(bot, self.t("👍 Your plan stays as it is."))
                return
            await self.revise_and_send(bot, int(arg), change["request"])

        elif kind in ("x", "y"):
            await q.answer()
            await self.set_markup(q, None)
            if kind == "y":
                await self.tell(bot, self.t("👍 They stay in your calendar."))
                return
            n = len(await self.staff.open_leftovers(int(arg), self.today()))
            errors = await self.staff.remove_leftovers(int(arg), self.today())
            msg = self.t("🗑️ Removed. Changed your mind? /restore puts them back.") if n else self.t("Nothing left to remove.")
            if errors:
                msg += "\n\n" + "\n".join(errors)
            await self.tell(bot, msg)

        elif kind == "c":
            plan = self.store.plan(int(arg))
            if not plan or plan["status"] not in ("draft", "written") or plan["end_date"] < self.today().isoformat():
                await q.answer(self.t("This plan is not open anymore."))
                return
            self.store.set("awaiting_feedback", int(arg))
            await q.answer()
            await self.send(bot, self.t("✏️ What should change? For example: \"I can't swim on Tuesday\", "
                                        "\"move the long ride to Saturday\" or \"make the week a bit lighter\"."))

        elif kind == "pw":
            await q.answer()
            await self.set_markup(q, None)
            today = self.today()
            weeks = int(arg) if arg.isdigit() and 2 <= int(arg) <= 5 else 1
            coming = self.coming_plan(today)
            if coming and (weeks == 1 or self.is_block(coming)):
                await self.send(bot, self.t("Your plan for the coming days is already there. /plan shows it."))
                return
            period = None
            if weeks > 1:
                period = self.block_period(today, weeks)
            elif today.weekday() not in self.cfg.meeting_weekdays:  # e.g. Monday: today included, up to Sunday
                sunday = today + timedelta(days=6 - today.weekday())
                period = (today, sunday if (sunday - today).days >= 3 else sunday + timedelta(days=7))
            await self.run_meeting(bot, self.t("🧑‍🤝‍🧑 Calling the staff together. The review and plan follow in a few minutes.")
                                   if weeks == 1 else self.t("🧑‍🤝‍🧑 The staff is planning your next {n} weeks. That takes a few "
                                                             "minutes more than a week; the plan follows.", n=weeks),
                                   period=period)

        elif kind == "d":
            self.store.set_plan_status(int(arg), "discarded")
            await q.answer(self.t("Plan discarded"))
            await self.set_markup(q, None)

        elif kind == "v":
            action, _, wid = arg.partition(":")
            r = self.store.get("review")
            if not r or str(r.get("workout_id")) != wid:
                await q.answer(self.t("This plan is not open anymore."))
                return
            await q.answer()
            await self.set_markup(q, None)
            if action == "ok":
                await self.approve_current(bot)
            elif action == "rest":
                await self.approve_current(bot, rest=True)
            elif action == "skip":
                await self.skip_current(bot)

        elif kind == "r":
            await q.answer(self.t("Writing to intervals.icu…"))
            written, errors = await self.staff.write_races(self.today())
            msg = self.t("📅 Added {n} race(s) to your intervals.icu calendar.", n=written)
            if errors:
                msg += "\n\n" + self.t("⚠️ Some failed (tap the button again to retry):") + "\n" + "\n".join(errors)
            else:
                await self.set_markup(q, None)
            await self.send(bot, msg)

        elif kind == "tm":
            await q.answer()
            await self.set_markup(q, None)
            if arg == "ok":
                await self.accept_team(bot)
            else:
                await self.edit_team(bot)

        elif kind == "n":
            plan = self.store.plan(int(arg))
            await q.answer()
            minutes = json.loads(plan["minutes_json"] or "{}") if plan else {}
            for role, text in minutes.items():
                names = roles.title_emoji(role)
                if not names:
                    continue
                title, emoji = names
                await self.send(bot, f"{emoji} {title}\n\n{text}")

        elif kind == "l":
            entry = self.store.log_entry(int(arg)) if arg.isdigit() else None
            if not entry or entry["status"] != "active":
                await q.answer(self.t("This is not open anymore."))
                return
            self.store.update_log(entry["id"], self.today().isoformat(), resolve=True)
            await q.answer(self.t("Resolved"))
            await self.set_markup(q, self.log_markup())
            await self.send(bot, "✅ " + self.t("{title} is resolved. It stays in your logbook's history.",
                                                title=entry["title"]))
            if entry["kind"] in self.staff.ADAPT_KINDS:
                self.staff.queue_adapt(f"The athlete closed this in the logbook ({entry['kind']}, over now): {entry['title']}.")
                await self.run_adapt(bot)

        elif kind == "g":
            action, _, goal_id = arg.partition(":")
            goal = self.staff.goal_by_id(goal_id)
            if not goal or goal.get("status", "active") != "active":
                await q.answer(self.t("This goal is not open anymore."))
                return
            await q.answer()
            await self.set_markup(q, None)
            if action == "a":
                goal = self.staff.accept_proposal(goal_id)
                if goal:
                    await self.send(bot, "✅ " + self.t("Goal set: {title}", title=goal["title"]) + "\n\n"
                                    + "\n".join(self.smart_lines(goal)))
            elif action == "k":
                self.staff.keep_goal(goal_id)
                await self.send(bot, self.t("OK, we keep your goal as you said it. You can always sharpen it later."))
            elif action == "e":
                self.store.set("awaiting_goal_edit", goal_id)
                await self.send(bot, self.t("What would you like to change? For example the target, the date, or how "
                                            "we measure it."))

        elif kind == "s":
            row = self.store.activity(arg)
            if row and row["state"] in ("asked", "followup", "queued"):
                self.store.set_activity_state(arg, "skipped")
                await q.answer(self.t("Skipped"))
                await self.set_markup(q, None)
                await self.after_checkin(bot, row)
            else:
                await q.answer()

    async def on_text(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        """Messages are answered one at a time. What comes in while the coach is still answering is answered
        together afterwards, so the coach sees everything at once instead of replying to each part separately."""
        self.inbox.append(update.message.text.strip())
        if self.chat_lock.locked():
            return
        async with self.chat_lock:
            while self.inbox:
                text, self.inbox = "\n\n".join(self.inbox), []
                await self.handle_text(text, ctx)

    async def handle_text(self, text: str, ctx) -> None:
        bot = ctx.bot
        question = self.store.get("open_question") or {}
        self.store.delete("open_question")  # the athlete answered
        await self.typing(bot)
        try:
            if self.staff.intake_active():
                await self.send(bot, await self.staff.intake_turn(text))
                if not self.staff.intake_active():
                    await self.after_intake(bot)
                return

            test = self.staff.test_answer(text, self.today())  # the average of a test that couldn't be read
            if test:
                await self.tell_test(bot, test)
                return

            if self.store.get("awaiting_team_edit"):
                self.store.delete("awaiting_team_edit")
                if self.store.get("team_proposal"):  # gone when the staff started without an answer
                    await self.revise_team(bot, text)
                    return

            if not self.connected():
                await self.need_intervals(bot)
                return

            if self.store.get("review") and not self.store.get("awaiting_feedback"):
                await self.review_text(bot, text)
                return

            goal_id = self.store.get("awaiting_goal_edit")
            if goal_id:
                self.store.delete("awaiting_goal_edit")
                goal = await self.staff.revise_goal(goal_id, text, self.today())
                if goal:
                    await self.present_goal(bot, goal, new=False)
                    await self.sync_goal_calendar()
                return

            plan_id = self.store.get("awaiting_feedback")
            if plan_id:
                self.store.delete("awaiting_feedback")
                await self.revise_and_send(bot, plan_id, text)
                return

            pending = self.store.pending_checkin()
            if pending:
                await self.follow_calendar()
                reply, done = await self.staff.handle_checkin(pending["id"], text, pending["state"] == "followup")
                await self.send(bot, reply + ("\n\n" + self.t("📝 Saved to your training log.") if done else ""))
                await self.run_consults(bot)
                change = self.store.get("checkin_change")
                self.store.delete("checkin_change")
                if change and self.cfg.coach_plans:
                    await self.change_sessions(bot, change)
                else:
                    await self.run_adapt(bot)
                    if change:
                        await self.change_plan(bot, change, None)
                if done:
                    await self.after_checkin(bot, pending)
                return

            if question.get("kind") == "race_start" and question.get("race") == self.today().isoformat():
                self.store.add_chat("user", text)
                if await self.race_start_answer(bot, text):
                    return
                self.store.delete_last_chat("user")  # staff.chat saves it itself

            await self.follow_calendar()
            result = await self.staff.chat(text, self.today())
            await self.send(bot, result["reply"])
            for p in result.get("saved_progress") or []:
                await self.send(bot, "📏 " + self.t("Saved for your goal \"{title}\": {m}", title=p["goal"]["title"],
                                                     m=p["measurement"]))
            if result.get("log_saved"):
                await self.send(bot, self.staff.log_confirmation(result["log_saved"]))
            await self.run_consults(bot)
            if (result.get("new_goal") or "").strip():
                await self.add_goals_from_text(bot, result["new_goal"], announce_only=True)
            if result.get("restore_calendar"):
                await self.restore_calendar(bot)
                return
            if (result.get("fixed_change") or "").strip():
                await self.apply_fixed_change(bot, result["fixed_change"].strip())
            change = result["change_request"].strip()
            period = self.asked_period(result.get("plan_start", ""), result.get("plan_end", ""))
            if self.cfg.coach_plans and not period:
                if change:
                    await self.change_sessions(bot, change)
                else:
                    await self.run_adapt(bot)  # e.g. ill, or better again: what was said may change the sessions
                return
            await self.run_adapt(bot)
            if change or period:
                await self.change_plan(bot, change or "Plan these days as usual.", period)
        except LLMError as e:
            self.keep_unanswered(text)
            await self.send(bot, f"⚠️ {self.t(str(e))}")
        except Exception as e:
            log.exception("Handling message failed")
            self.keep_unanswered(text)
            await self.send(bot, self.t("⚠️ Something went wrong: {e}", e=e))

    def keep_unanswered(self, text: str) -> None:
        """The AI failed on this message: the coach still knows it was said, so "try again" is enough."""
        said = [m["content"] for m in self.store.chat_since(0, 10) if m["role"] == "user"]
        if not self.staff.intake_active() and text not in said[-1:]:
            self.store.add_chat("user", text)

    async def on_media(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        """A photo or video: for the form & video analyst, which isn't ready yet. Nothing is downloaded or kept."""
        self.last_active = time.time()
        caption = ((update.message.caption or "").strip() if update.message else "")
        self.store.log_message("user", "📎 " + (caption or self.t("(photo or video)")))
        role = roles.MEDIA_ROLES["form"]
        await self.send(ctx.bot, f"{role.emoji} " + self.t(
            "Thanks! Looking at photos and videos (your squat, swim stroke or bike position) is coming soon: our form "
            "& video analyst is getting ready for it. For now, could you describe in words what you'd like me to look at?"))

    async def apply_fixed_change(self, bot, text: str) -> None:
        f, updated, errors = await self.staff.change_fixed(text, self.today())
        msg = self.t("📌 Fixed every {day}: {name} · {min} min", day=self.t.weekday(f["weekday"]), name=f["name"],
                     min=f["duration_minutes"]) + "\n" + f["description"].strip()
        if updated:
            msg += "\n\n" + self.t("Updated in your calendar: {n}×.", n=updated)
        if errors:
            msg += "\n\n" + self.t("⚠️ Some failed (tap the button again to retry):") + "\n" + "\n".join(errors)
        await self.send(bot, msg)

    def asked_period(self, start: str, end: str) -> tuple[date, date] | None:
        """The days the athlete asked to plan, made safe: from today, at most five weeks (35 days), at most 8 weeks
        ahead."""
        today = self.today()
        try:
            first = date.fromisoformat((start or "").strip())
        except ValueError:
            return None
        try:
            last = date.fromisoformat((end or "").strip())
        except ValueError:
            last = first + timedelta(days=6 - first.weekday())
        first = max(first, today)
        if first > today + timedelta(days=56):
            return None
        last = min(max(last, first), first + timedelta(days=MAX_PLAN_DAYS - 1))
        return first, last

    async def change_plan(self, bot, change: str, period: tuple[date, date] | None) -> None:
        """A change from the chat: to the plan that covers the asked days, or a new plan for those days."""
        today = self.today()
        if period:
            first, last = (d.isoformat() for d in period)
            covering = [p for p in self.store.active_plans(today.isoformat())
                        if max(p["start_date"], today.isoformat()) <= first and p["end_date"] >= last]
            if covering:
                await self.revise_and_send(bot, covering[-1]["id"], change)
                return
            await self.run_meeting(bot, self.t("🧑‍🤝‍🧑 The staff is planning {first} up to and including {last}, with "
                                               "what you asked. The plan follows in a few minutes.",
                                               first=self.t.day(first), last=self.t.day(last)),
                                   wishes=change, period=period)
            return
        plan = self.store.plan_covering(today.isoformat()) or self.store.latest_plan()
        if plan:
            await self.revise_and_send(bot, plan["id"], change)
        else:
            await self.run_meeting(bot, "🧑‍🤝‍🧑 Calling the staff together. The review and plan follow in a few minutes.",
                                   wishes=change)

    async def revise_and_send(self, bot, plan_id: int, feedback: str) -> None:
        if self.cfg.coach_plans:
            await self.change_sessions(bot, feedback)
            return
        plan = self.store.plan(plan_id)
        if plan and plan["end_date"] <= self.today().isoformat():
            # Nothing of this plan is left after today: a "new version" could only hold today. A change is then
            # about the coming week, so the staff plans that week now, with the athlete's wishes.
            await self.run_meeting(bot, "🧑‍🤝‍🧑 Your current plan ends today, so the staff is planning the coming week "
                                        "now, with what you asked. The plan follows in a few minutes.", wishes=feedback)
            return
        await self.send(bot, self.t("🧠 The head coach is making a new version of the plan…"))
        new_id, report = await self.staff.revise_plan(plan_id, feedback, self.today())
        if new_id is None:
            await self.tell(bot, report + "\n\n" + self.t("Your plan stays as it is; nothing changes in your calendar."))
            return
        await self.deliver_plan(bot, new_id)

    async def cmd_restore(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        try:
            await self.restore_calendar(ctx.bot)
        except Exception as e:
            log.exception("Restore failed")
            await self.send(ctx.bot, self.t("⚠️ Something went wrong: {e}", e=e))

    async def cmd_change(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        text = update.message.text.partition(" ")[2].strip()
        plan = self.store.latest_plan()
        if not plan:
            await self.send(ctx.bot, self.t("There's no current plan to change. Use /meeting to make one."))
            return
        if not text:
            self.store.set("awaiting_feedback", plan["id"])
            await self.send(ctx.bot, self.t("✏️ What should change?"))
            return
        try:
            await self.revise_and_send(ctx.bot, plan["id"], text)
        except LLMError as e:
            await self.send(ctx.bot, f"⚠️ {self.t(str(e))}")

    async def unknown_command(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        await self.send(ctx.bot, self.t("I don't know that command. To change the plan: /change <what you want>, "
                                        "or just tell me in a normal message. /help shows all commands."))

    async def send_races(self, bot) -> None:
        today = self.today()
        items = self.staff.upcoming_races(today)
        if not items:
            await self.send(bot, self.t("No races yet. Example:\n/races Bruggenloop 15 km on 13 December, goal 1:15, main goal"))
            return
        lines = [self.t("🏁 Races")]
        for i, r in enumerate(items, 1):
            dist = f" · {r['distance_km']:g} km" if r.get("distance_km") else ""
            goal = f" · {self.t('goal')} {r['goal']}" if r.get("goal") else ""
            state = f"✅ {self.t('in calendar')}" if r.get("event_id") and not r.get("dirty") else f"⬜ {self.t('not in calendar yet')}"
            days = (date.fromisoformat(r["date"]) - today).days
            lines.append(f"{i}. {self.t.day(r['date'])} (+{days}) · {r['name']}{dist} · {r['priority']}{goal} · {state}")
        lines.append("\n" + self.t("Add or change: /races <description>\nRemove: /races remove <number>"))
        markup = None
        if self.staff.unwritten_races(today):
            markup = InlineKeyboardMarkup([[InlineKeyboardButton(self.t("📅 Add races to intervals.icu"), callback_data="r:w")]])
        await self.send(bot, "\n".join(lines), markup)

    # ---------------------------------------------------------------- goals
    def metric(self, key: str, value) -> str:
        label, fmt = METRIC_LABELS.get(key, (key, "{}"))
        return f"{self.t(label)}: {fmt.format(value)}"

    async def send_goals(self, bot) -> None:
        today = self.today()
        races, goals = self.staff.upcoming_races(today), self.staff.active_goals()
        lines = [self.t("🎯 Your goals")]
        if races:
            lines.append("\n" + self.t("🏁 Races"))
            for i, r in enumerate(races, 1):
                dist = f" · {r['distance_km']:g} km" if r.get("distance_km") else ""
                goal = f" · {self.t('goal')} {r['goal']}" if r.get("goal") else ""
                days = (date.fromisoformat(r["date"]) - today).days
                lines.append(f"{i}. {self.t.day(r['date'])} (+{days}) · {r['name']}{dist} · {r['priority']}{goal}")
        now = await metrics_snapshot(self.iv, today) if goals else {}
        for j, g in enumerate(goals, 1):
            head = f"\n{GOAL_EMOJI.get(g.get('kind'), '🎯')} {j}. {g['title']}"
            if g.get("target") and g["target"].lower() != g["title"].lower():
                head += f": {g['target']}"
            if g.get("target_date"):
                try:
                    head += f" · {self.t.day(g['target_date'])} (+{(date.fromisoformat(g['target_date']) - today).days})"
                except ValueError:
                    pass
            lines.append(head)
            lines += ["   " + x for x in self.smart_lines(g) if not x.startswith("⚖️")]
            if not g.get("smart_ok", True) and not g.get("kept_as_is"):
                lines.append("   " + self.t("⚠️ Not SMART yet: a proposal is waiting for you."))
            start = g.get("start") or {}
            schedule = self.staff.goal_schedule(g, today)
            if schedule:
                label, fmt = METRIC_LABELS[schedule["metric"]]
                lines.append("   " + {"ahead": "🚀", "behind": "🐢", "on schedule": "✅"}[schedule["state"]] + " "
                             + self.t({"ahead": "Ahead of schedule", "behind": "Behind schedule",
                                       "on schedule": "On schedule"}[schedule["state"]])
                             + f" ({self.t(label)} {fmt.format(schedule['now'])}, "
                             + self.t("expected now {x}", x=fmt.format(schedule["expected"])) + ")")
            for key, value in (start.get("metrics") or {}).items():
                label, fmt = METRIC_LABELS.get(key, (key, "{}"))
                current = f" → {fmt.format(now[key])} {self.t('now')}" if key in now and now[key] != value else ""
                lines.append(f"   {self.t(label)}: {fmt.format(value)} ({self.t('start')}){current}")
            if start.get("manual"):
                lines.append(f"   {self.t('Start')}: {start['manual']}")
            if g.get("start_test"):
                result = start.get("test_result") or self.t("still to do")
                lines.append(f"   {self.t('Start test')}: {g['start_test']} → {result}")
            later = [p for p in g.get("progress") or [] if not p.get("start")][-3:]
            for p in later:
                lines.append(f"   📏 {self.t.day(p['date'])}: {p['measurement']}")
        if not races and not goals:
            lines.append(self.t("No goals yet. Tell me what you want to achieve: a race, losing weight, getting fitter, "
                                "a faster 5 km…"))
        lines.append("\n" + self.t("New goal: /goals <what you want>, e.g. \"/goals lose 5 kg before summer\"\n"
                                   "Reached: /goals done <number> · Remove: /goals remove <number> · Races: /races"))
        markup = None
        if self.staff.unwritten_races(today):
            markup = InlineKeyboardMarkup([[InlineKeyboardButton(self.t("📅 Add races to intervals.icu"), callback_data="r:w")]])
        await self.send(bot, "\n".join(lines), markup)

    def smart_lines(self, g: dict) -> list[str]:
        """The SMART parts of a goal, as the athlete sees them."""
        lines = []
        if g.get("measure") or g.get("target_value"):
            lines.append("📐 " + self.t("Measured by") + f": {g.get('measure') or '?'} · "
                         + (g.get("start_value") or self.t("start still unknown")) + " → " + (g.get("target_value") or "?"))
        if g.get("target_date"):
            start = (g.get("start") or {}).get("date") or g.get("start_date") or self.today().isoformat()
            lines.append("🗓️ " + self.t.day(start) + " → " + self.t.day(g["target_date"]))
        if g.get("realistic"):
            lines.append("⚖️ " + g["realistic"])
        return lines

    async def present_goal(self, bot, g: dict, new: bool = True) -> None:
        """A goal with its SMART check; when it isn't SMART yet, a proposal with buttons."""
        head = self.t("New goal: {title}", title=g["title"]) if new else g["title"]
        msg = [f"{GOAL_EMOJI.get(g.get('kind'), '🎯')} {head}" + (f"\n{g['target']}" if g.get("target") else "")]
        smart = self.smart_lines(g)
        if smart:
            msg.append("\n".join(smart))
        metrics = (g.get("start") or {}).get("metrics") or {}
        if metrics and new:
            msg.append(self.t("📏 Start measurement from intervals.icu:") + "\n"
                       + "\n".join("   " + self.metric(k, v) for k, v in metrics.items()))
        markup = None
        proposal = g.get("proposal")
        if not g.get("smart_ok", True) and proposal:
            missing = ", ".join(self.t(p) for p in g.get("smart_missing") or [])
            msg.append(self.t("This goal isn't SMART yet ({missing}). My proposal:", missing=missing) + "\n"
                       + f"👉 {proposal.get('target') or proposal.get('title')}"
                       + (f"\n📐 {proposal['measure']}: {proposal['target_value']}" if proposal.get("measure") else "")
                       + (f"\n🗓️ {self.t.day(proposal['target_date'])}" if proposal.get("target_date") else ""))
            markup = InlineKeyboardMarkup([
                [InlineKeyboardButton(self.t("✅ Take this proposal"), callback_data=f"g:a:{g['id']}")],
                [InlineKeyboardButton(self.t("✏️ I'll adjust it"), callback_data=f"g:e:{g['id']}"),
                 InlineKeyboardButton(self.t("Keep my goal"), callback_data=f"g:k:{g['id']}")]])
        elif g.get("smart_ok", True):
            msg.append("✅ " + self.t("SMART: specific, measurable, realistic and with a date."))
        if g.get("start_test") and not (g.get("start") or {}).get("test_result"):
            msg.append(self.t("To see your progress, start with a test: {test}. The coach plans it in the coming "
                              "week; done it already? Tell me the result.", test=g["start_test"]))
        elif not metrics and not g.get("start_value") and new:
            msg.append(self.t("I couldn't find numbers for this in intervals.icu. Where are you starting from? "
                              "(e.g. your weight now)"))
        await self.send(bot, "\n\n".join(msg), markup)

    async def add_goals_from_text(self, bot, text: str, announce_only: bool = False) -> None:
        today = self.today()
        parsed = await self.staff.parse_goals(text, today)
        if parsed.get("races"):
            self.staff.store_races(parsed["races"])
        added = await self.staff.add_goals(parsed.get("goals") or [], today, parsed.get("snapshot"))
        for g in added:
            await self.present_goal(bot, g)
        if parsed.get("races") or added:
            line = await self.sync_goal_calendar()
            if line and (announce_only or not parsed.get("races")):
                await self.send(bot, line)
        if parsed.get("races") and not announce_only:
            await self.send_races(bot)
        if parsed.get("races") or added:
            await self.goal_changed(bot)
        if not added and not parsed.get("races") and not announce_only:
            await self.send(bot, self.t("I couldn't find a goal in that. Example: /goals lose 5 kg before summer"))

    async def cmd_goals(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        arg = update.message.text.partition(" ")[2].strip()
        bot = ctx.bot
        word, _, num = arg.partition(" ")
        word = word.lower()
        if word in ("remove", "verwijder", "done", "klaar", "behaald") and num.strip().isdigit():
            n = int(num)
            status = "removed" if word in ("remove", "verwijder") else "achieved"
            goal = self.staff.set_goal_status(n, status)
            if goal:
                await self.sync_goal_calendar()
            if not goal:
                await self.send(bot, self.t("There's no goal {n}. /goals shows the numbers.", n=n))
            elif status == "achieved":
                await self.send(bot, "🏆 " + self.t("Goal reached: {title}. Well done!", title=goal["title"]))
            else:
                await self.send(bot, self.t("🗑️ Removed: {name}", name=goal["title"]))
            return
        if arg:
            await self.typing(bot)
            try:
                await self.add_goals_from_text(bot, arg)
            except LLMError as e:
                await self.send(bot, f"⚠️ {self.t(str(e))}")
                return
        await self.send_goals(bot)

    # ---------------------------------------------------------------- logbook
    LOG_EMOJI = {"injury": "🩹", "illness": "🤒", "wellbeing": "😴", "availability": "🧳", "nutrition": "🍌",
                 "training": "🏃", "life": "🏠"}

    async def seed_log_quietly(self) -> None:
        try:
            n = await self.staff.seed_log(self.today())
            if n:
                log.info("Started the logbook with %s entries", n)
        except Exception:
            log.warning("Starting the logbook failed; trying again at the next start", exc_info=True)

    def log_markup(self) -> InlineKeyboardMarkup | None:
        active = self.store.log_entries(("active",))
        if not active:
            return None
        return InlineKeyboardMarkup([[InlineKeyboardButton(f"✅ {self.t('Resolved')}: {e['title'][:40]}",
                                                           callback_data=f"l:{e['id']}")] for e in active])

    async def send_log(self, bot) -> None:
        today = self.today()
        self.staff.close_finished_absences(today)
        entries = self.store.log_entries()
        lines = [self.t("📓 Your logbook")]
        active = [e for e in entries if e["status"] == "active"]
        lessons = [e for e in entries if e["status"] == "lesson"]
        history = [e for e in entries if e["status"] == "resolved"]
        if active:
            lines.append("\n" + self.t("Now"))
            for e in active:
                until = f" → {self.t.day(e['until'])}" if e.get("until") else ""
                lines.append(f"{self.LOG_EMOJI.get(e['kind'], '•')} {'⭐ ' if e.get('major') else ''}{e['title']} ({self.t('since')} "
                             f"{self.t.day(e['start_date'])}{until})" + (f"\n   {e['details']}" if e["details"] else ""))
                if e["updates"]:
                    u = e["updates"][-1]
                    lines.append(f"   ↳ {self.t.day(u['date'])}: {u['text']}")
        if lessons:
            lines.append("\n" + self.t("Lessons"))
            lines += [f"{self.LOG_EMOJI.get(e['kind'], '•')} {e['title']}" + (f": {e['details']}" if e["details"] else "")
                      for e in lessons]
        if history:
            lines.append("\n" + self.t("History"))
            shown = [e for e in history if e.get("major")] + [e for e in history if not e.get("major")][-15:]
            shown.sort(key=lambda e: (e.get("start_date") or "", e["id"]))
            for e in shown[::-1]:
                when = self.t.day(e["start_date"]) if e.get("start_date") else ""
                end = f" – {self.t.day(e['resolved_date'])}" if e.get("resolved_date") else ""
                star = "⭐ " if e.get("major") else ""
                lines.append(f"{self.LOG_EMOJI.get(e['kind'], '•')} {star}{e['title']}" + (f" ({when}{end})" if when else ""))
            if len(history) > len(shown):
                lines.append(self.t("…and {n} earlier", n=len(history) - len(shown)))
        if not entries:
            lines.append(self.t("Still empty. When you tell me about an injury, illness, a busy period or something "
                                "that works for you (or doesn't), I'll keep it here, for years."))
        lines.append("\n" + self.t("Add something: /log <what>, e.g. \"/log holiday 20 to 27 July\" or "
                                   "\"/log gels on long runs give me stomach trouble\""))
        await self.send(bot, "\n".join(lines), self.log_markup())

    DIARY_EMOJI = {"week": "📅", "comparison": "🔁", "reflection": "🪞", "athlete": "💬"}
    DIARY_SHOWN = 8

    async def send_diary(self, bot) -> None:
        entries = self.store.diary_entries(limit=self.DIARY_SHOWN)
        lines = [self.t("📔 Your training diary")]
        for e in entries:
            text = e["text"].strip()
            if len(text) > 900:
                text = text[:900].rstrip() + "…"
            lines.append(f"\n{self.DIARY_EMOJI.get(e['kind'], '•')} {self.t.day(e['day'])} · {e['title']}\n{text}")
        total = self.store.db.execute("SELECT COUNT(*) FROM diary").fetchone()[0]
        if total > len(entries):
            lines.append("\n" + self.t("…and {n} earlier entries, all kept.", n=total - len(entries)))
        if not entries:
            lines.append(self.t("Still empty. Every week I write down what went well and what less, I compare key "
                                "sessions with earlier ones of the same kind, and after a block, a race or a goal we "
                                "look back together. It's all kept here, for years."))
        lines.append("\n" + self.t("Add something yourself: /diary <what>, e.g. \"/diary the long run felt easy "
                                    "after a good night's sleep\""))
        await self.send(bot, "\n".join(lines))

    async def cmd_diary(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        arg = update.message.text.partition(" ")[2].strip()
        if arg:
            today = self.today()
            self.staff.save_diary_note(arg, today, self.staff.open_reflection(today))
            await self.send(ctx.bot, self.t("📔 Saved in your training diary."))
            return
        await self.send_diary(ctx.bot)

    async def cmd_log(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        arg = update.message.text.partition(" ")[2].strip()
        bot = ctx.bot
        if arg:
            await self.typing(bot)
            try:
                saved = await self.staff.add_log_from_text(arg, self.today())
            except LLMError as e:
                await self.send(bot, f"⚠️ {self.t(str(e))}")
                return
            if saved:
                await self.send(bot, self.staff.log_confirmation(saved))
            else:
                await self.send(bot, self.t("I couldn't find anything for the logbook in that."))
        await self.send_log(bot)
        await self.run_consults(bot)
        await self.run_adapt(bot)

    async def run_consults(self, bot) -> None:
        """Coaches the head coach brought in give their advice, right after the message that gave the reason."""
        for q in self.staff.take_consults(self.today()):
            r = roles.ROLES[q["role"]]
            title = self.t(r.title)
            title = title[0].lower() + title[1:]
            await self.send(bot, f"{r.emoji} " + self.t("I'm asking the {title} about this…", title=title))
            await self.typing(bot)
            try:
                advice = await self.staff.consult(q["role"], q["reason"], self.today(), q["key"])
            except Exception:
                log.exception("Asking the %s failed", q["role"])
                await self.send(bot, self.t("⚠️ The {title} couldn't be reached right now; I'll keep an eye on it myself.",
                                            title=title))
                continue
            if advice:
                await self.send(bot, f"{r.emoji} " + self.t("Advice from the {title}:", title=title) + "\n\n" + advice)

    async def cmd_races(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        arg = update.message.text.partition(" ")[2].strip()
        bot, today = ctx.bot, self.today()
        try:
            if arg.lower().startswith("remove"):
                num = arg[6:].strip()
                removed = await self.staff.remove_race(int(num) - 1, today) if num.isdigit() else None
                await self.send(bot, self.t("🗑️ Removed: {name}", name=removed["name"]) if removed
                                else self.t("Use /races remove <number> (see /races)."))
                return
            if arg:
                await self.typing(bot)
                self.staff.store_races(await self.staff.parse_races(arg, today))
            elif not self.staff.races() and self.store.get("profile"):
                await self.send(bot, self.t("🔎 Looking for races in your profile…"))
                self.staff.store_races(await self.staff.parse_races(self.store.get("profile"), today))
        except LLMError as e:
            await self.send(bot, f"⚠️ {self.t(str(e))}")
            return
        await self.sync_goal_calendar()
        await self.send_races(bot)
        if arg:
            await self.goal_changed(bot)

    async def cmd_fixed(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        arg = update.message.text.partition(" ")[2].strip()
        bot = ctx.bot
        if arg.lower().startswith("remove"):
            num = arg[6:].strip()
            removed = self.staff.remove_fixed(int(num) - 1) if num.isdigit() else None
            await self.send(bot, f"🗑️ Removed: {removed['name']}" if removed else "Use /fixed remove <number> (see /fixed).")
            return
        if arg:
            await self.typing(bot)
            try:
                await self.apply_fixed_change(bot, arg)
            except LLMError as e:
                await self.send(bot, f"⚠️ {self.t(str(e))}")
            return
        items = self.staff.fixed_sessions()
        if not items:
            await self.send(bot, "No fixed sessions yet. Example:\n/fixed Friday social run with colleagues, 35 min at 6:15/km")
            return
        lines = ["📌 Fixed sessions"] + [
            f"{i}. {f['weekday'].capitalize()}: {SPORT_EMOJI.get(f['sport'], '💪')} {f['name']} · {f['duration_minutes']} min · "
            f"{f['description'].strip()}" for i, f in enumerate(items, 1)]
        lines.append("\nAdd or replace: /fixed <description>\nRemove: /fixed remove <number>")
        await self.send(bot, "\n".join(lines))

    async def cmd_intake(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        await self.begin_intake(ctx.bot)

    async def cmd_help(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        await self.send(ctx.bot, self.t.help)

    def running_plan(self):
        """The plan in your calendar that still has days to go (more than just tomorrow), if any."""
        today = self.today()
        plan = self.store.plan_covering(today.isoformat())
        plan = plan if plan and plan["status"] == "written" else None
        if plan and plan["end_date"] >= (today + timedelta(days=2)).isoformat() \
                and today.weekday() not in self.cfg.meeting_weekdays:
            return plan
        return None

    async def cmd_meeting(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        arg = (update.message.text.partition(" ")[2] if update.message else "").strip().lower()
        asked = re.match(r"^(?:plan\s+)?(\d|" + "|".join(WEEK_WORDS) + r")\s*(?:weeks?|weken|wk)?$", arg)
        if asked:  # "/meeting 4": the staff plans that many weeks at once
            n = int(asked.group(1)) if asked.group(1).isdigit() else WEEK_WORDS[asked.group(1)]
            if 2 <= n <= 5:
                await self.run_meeting(ctx.bot, self.t("🧑‍🤝‍🧑 The staff is planning your next {n} weeks. That takes a few "
                                                       "minutes more than a week; the plan follows.", n=n),
                                       period=self.block_period(self.today(), n))
                return
        plan = self.running_plan()
        if plan and arg not in ("new", "nieuw", "new plan", "nieuw plan"):
            await self.run_check(ctx.bot, plan["id"])
            return
        await self.run_meeting(ctx.bot, "🧑‍🤝‍🧑 Calling the staff together. The review and plan follow in a few minutes.")

    async def run_check(self, bot, plan_id: int, coming: bool = False) -> None:
        """Mid-week: the team checks how the week is going. The plan stays unless you agree to a change. With a plan for
        several weeks the check covers this week (`coming`: at the weekend, the coming week)."""
        if self.meeting_lock.locked():
            await self.send(bot, self.t("The staff is already in a meeting, hang on…"))
            return
        today = self.today()
        until = None
        if self.is_block(self.store.plan(plan_id)):
            until = plan_window(today)[1] if coming else today + timedelta(days=6 - today.weekday())
        async with self.meeting_lock:
            await self.staff.follow_calendar(today)
            if self.cfg.coach_plans:
                await self.send(bot, self.t("🧑‍🤝‍🧑 The head coach is looking back at your week and at whether what's ahead still "
                                            "fits you and your goal."))
            elif coming:
                await self.send(bot, self.t("🧑‍🤝‍🧑 Weekend check: your plan covers the coming weeks, so the staff doesn't plan "
                                            "again. The head coach looks back at your week and at whether next week "
                                            "still fits. Your plan stays as it is unless you agree to a change."))
            elif until:
                await self.send(bot, self.t("🧑‍🤝‍🧑 Mid-week check: the head coach looks at how your week is going. Your plan "
                                            "for the coming weeks stays as it is. (Want a new plan now anyway? Use "
                                            "/meeting new.)"))
            else:
                await self.send(bot, self.t("🧑‍🤝‍🧑 Mid-week check: the head coach looks at how your week is going. Your plan "
                                            "stays as it is; a new plan follows at the weekend meeting. (Want a new plan now "
                                            "anyway? Use /meeting new.)"))
            try:
                result = await self.staff.hold_check(today, plan_id, progress=lambda t: self.send(bot, t),
                                                    **({"until": until} if until else {}))
            except Exception as e:
                log.exception("Check failed")
                await self.tell(bot, self.t("⚠️ The meeting failed: {e}", e=e))
                return
        await self.tell(bot, result["report"])
        if self.cfg.coach_plans:
            season = str(result.get("season_change") or "").strip()
            if season:
                await self.refresh_season(bot, season)
            if str(result.get("change_request") or "").strip():
                self.staff.queue_adapt("Agreed in the check of the week: " + result["change_request"].strip())
            await self.run_adapt(bot)
            return
        if result["change_request"].strip():
            self.store.set("check_change", {"plan_id": plan_id, "request": result["change_request"]})
            await self.tell(bot, "💡 " + (result["change_summary"].strip() or result["change_request"]),
                            InlineKeyboardMarkup([[
                                InlineKeyboardButton(self.t("✅ Change it"), callback_data=f"m:{plan_id}"),
                                InlineKeyboardButton(self.t("👍 Keep it as it is"), callback_data=f"k:{plan_id}")]]))

    async def cmd_plan(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        plans = self.store.active_plans(self.today().isoformat()) or [p for p in [self.store.latest_plan()] if p]
        if not plans:
            await self.send(ctx.bot, self.t("No plan yet. Use /meeting to have the staff make one."))
        for plan in plans:
            await self.send_plan(ctx.bot, plan["id"], with_report=False)

    async def cmd_status(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        today = self.today()
        monday = today - timedelta(days=today.weekday())
        try:
            well = summarize_wellness(await self.iv.wellness((today - timedelta(days=1)).isoformat(), today.isoformat()))
            acts = await self.iv.activities(monday.isoformat(), today.isoformat())
        except Exception as e:
            await self.send(ctx.bot, f"⚠️ Could not reach intervals.icu: {e}")
            return
        lines = ["📊 Status"]
        if well:
            w = well[-1]
            lines.append(f"{self.t('Fitness')} (CTL) {w.get('ctl', '?')} · {self.t('Fatigue')} (ATL) {w.get('atl', '?')} · {self.t('Form')} {w.get('form_tsb', '?')}")
            extra = [f"HRV {w['hrv']}" if w.get("hrv") else "", f"RHR {w['restingHR']}" if w.get("restingHR") else "",
                     f"sleep {w['sleep_h']}h" if w.get("sleep_h") else ""]
            if any(extra):
                lines.append(" · ".join(x for x in extra if x))
        totals = weekly_totals(acts)
        if totals:
            t = totals[-1]
            lines.append(f"\n{self.t('This week')}: {t['total_hours']} h, load {t['total_load']}")
            for sport, v in t["by_sport"].items():
                lines.append(f"  {sport}: {v['sessions']}× · {v['hours']} h · {v['km']} km")
        else:
            lines.append("\n" + self.t("No training logged yet this week."))
        asked = self.staff.consults_this_week(today)
        if asked:
            lines.append("\n" + self.t("Coaches on call this week") + ": " + ", ".join(
                f"{roles.ROLES[r].emoji} {self.t(roles.ROLES[r].title)} {n}×" for r, n in asked.items() if r in roles.ROLES))
        await self.send(ctx.bot, "\n".join(lines))

    async def cmd_profile(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        text = update.message.text.partition(" ")[2].strip()
        if not text:
            profile = self.store.get("profile")
            if not profile:
                await self.send(ctx.bot, self.t("No profile yet. Send /profile followed by your goals, availability, background, "
                                                "injuries and food preferences, or do the intake with /intake."))
                return
            await self.staff._refresh_gaps_quietly()
            await self.send(ctx.bot, "\n\n".join(x for x in (profile, self.staff.knowledge_text()) if x))
            return
        await self.send(ctx.bot, self.t("📝 Updating your profile…"))
        try:
            profile = await self.staff.update_profile(text)
        except LLMError as e:
            await self.send(ctx.bot, f"⚠️ {self.t(str(e))}")
            return
        await self.send(ctx.bot, self.t("✅ Profile updated:") + "\n\n" + profile)

    async def cmd_skip(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        pending = self.store.pending_checkin()
        if not pending:
            await self.send(ctx.bot, self.t("No open check-in."))
            return
        self.store.set_activity_state(pending["id"], "skipped")
        await self.send(ctx.bot, self.t("Skipped."))
        await self.after_checkin(ctx.bot, pending)

    async def cmd_checkin(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        row = self.store.latest_activity()
        if not row:
            await self.send(ctx.bot, "I haven't seen any activities yet. They appear here a few minutes after they reach intervals.icu.")
            return
        pending = self.store.pending_checkin()
        if pending:
            self.store.set_activity_state(pending["id"], "skipped")
        self.store.set_activity_state(row["id"], "queued")
        await self.ask_next(ctx.bot)
