"""Telegram bot: check-ins after each training, chat, weekly meeting and plan approval."""

import asyncio
import json
import logging
import time
from datetime import date, datetime, timedelta
from datetime import time as dtime
from zoneinfo import ZoneInfo

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

from . import prompts
from .config import Config
from .datapack import FEEL_LABELS, pace_str, summarize_wellness, weekly_totals
from .intervals import Intervals
from .llm import LLM, LLMError
from .staff import Staff, week_key
from .storage import Store

log = logging.getLogger(__name__)

SPORT_EMOJI = {"Swim": "🏊", "OpenWaterSwim": "🏊", "Ride": "🚴", "VirtualRide": "🚴", "GravelRide": "🚴",
               "Run": "🏃", "VirtualRun": "🏃", "TrailRun": "🏃", "WeightTraining": "🏋️", "Workout": "🤸"}
CHECKIN_TIMEOUT_H = 20

HELP = """🏅 Your coaching staff

After every training I'll ask how it went. Just reply in your own words: how it felt, what you ate and drank, any niggles.

Busy weeks: sessions can be fixed (e.g. Friday run with colleagues), flexible within a group of days (e.g. Mon or Tue) or optional. If you skip a flexible session, I move it to the next day of its window in the morning. For optional sessions you get a go/skip advice that morning.

Weekend: after your long session the staff meets and sends a review + plan. Tick the workouts you want and tap "Write to intervals.icu". Nothing goes on your calendar without your approval.

First time: the head coach starts with an intake (goals, history, availability, health, nutrition), the staff reviews your last two months and 12-month history, and you get a baseline assessment + first plan.

Commands
/intake – (re)do the intake conversation
/fixed – your fixed weekly sessions, e.g. "/fixed Friday social run with colleagues, 35 min at 6:15/km"
/profile – show your profile, or "/profile <text>" to add goals, races, availability, injuries…
/meeting – hold the staff meeting now
/plan – show the current plan
/change – change the current plan, e.g. "/change all runs with pace targets" (or just ask in a normal message)
/status – fitness, fatigue, form and this week's volume
/checkin – check in on your latest activity again
/skip – skip the current check-in
/help – this message

Any other message goes to the head coach."""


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


def fmt_day(iso: str) -> str:
    return date.fromisoformat(iso[:10]).strftime("%a %d %b")


class CoachBot:
    def __init__(self, cfg: Config, store: Store):
        self.cfg = cfg
        self.store = store
        self.tz = ZoneInfo(cfg.timezone)
        self.iv = Intervals(cfg.intervals_api_key, cfg.intervals_athlete_id)
        self.staff = Staff(LLM(cfg.anthropic_api_key, cfg.model), self.iv, store, cfg.language,
                           cfg.write_notes_to_intervals, cfg.run_target)
        self.meeting_lock = asyncio.Lock()
        self.chat_id = cfg.telegram_chat_id

    def today(self) -> date:
        return datetime.now(self.tz).date()

    async def send(self, bot, text: str, markup=None) -> None:
        parts = chunks(text)
        for i, part in enumerate(parts):
            await bot.send_message(self.chat_id, part, reply_markup=markup if i == len(parts) - 1 else None)

    # ---------------------------------------------------------------- setup
    def build(self) -> Application:
        app = Application.builder().token(self.cfg.telegram_bot_token).concurrent_updates(True).post_init(self.post_init).build()
        if not self.chat_id:
            app.add_handler(MessageHandler(filters.ALL, self.setup_reply))
            return app

        me = filters.Chat(chat_id=self.chat_id)
        for name, fn in [("start", self.cmd_help), ("help", self.cmd_help), ("meeting", self.cmd_meeting),
                         ("plan", self.cmd_plan), ("status", self.cmd_status), ("profile", self.cmd_profile),
                         ("skip", self.cmd_skip), ("checkin", self.cmd_checkin), ("intake", self.cmd_intake),
                         ("fixed", self.cmd_fixed), ("change", self.cmd_change)]:
            app.add_handler(CommandHandler(name, fn, filters=me))
        app.add_handler(CallbackQueryHandler(self.on_button))
        app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & me, self.on_text))
        app.add_handler(MessageHandler(filters.COMMAND & me, self.unknown_command))
        app.add_error_handler(self.on_error)

        jq = app.job_queue
        jq.run_repeating(self.poll_job, interval=max(2, self.cfg.poll_minutes) * 60, first=20)
        if self.cfg.meeting_weekdays:
            hh, mm = (int(x) for x in self.cfg.fallback_meeting_time.split(":"))
            last_day = self.cfg.meeting_weekdays[-1]
            # python-telegram-bot numbers days 0=Sunday..6=Saturday
            jq.run_daily(self.fallback_meeting_job, time=dtime(hh, mm, tzinfo=self.tz), days=((last_day + 1) % 7,))
        mh, mm2 = (int(x) for x in self.cfg.morning_time.split(":"))
        jq.run_daily(self.morning_job, time=dtime(mh, mm2, tzinfo=self.tz))
        return app

    async def morning_job(self, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        """Moves unfinished flexible sessions forward and gives go/skip advice for optional sessions."""
        today = self.today()
        messages = []
        try:
            messages += await self.staff.roll_flexible(today)
        except Exception:
            log.exception("Rolling flexible workouts failed")
        try:
            messages += await self.staff.optional_advice(today)
        except Exception:
            log.exception("Optional-session advice failed")
        if messages:
            await self.send(ctx.bot, "☀️ Good morning!\n\n" + "\n\n".join(messages))

    async def post_init(self, app: Application) -> None:
        if self.chat_id and not self.store.get("greeted"):
            self.store.set("greeted", True)
            await self.send(app.bot, "👋 Your coaching staff is online.\n\n" + HELP)
            if not self.store.get("profile"):
                app.create_task(self.begin_intake(app.bot))

    async def begin_intake(self, bot) -> None:
        await self.send(bot, "🤝 Let's start with an intake, like a first meeting with a new coach. "
                             "We've had a look at your last 12 months in intervals.icu…")
        try:
            await self.send(bot, await self.staff.start_intake(self.today()))
        except Exception as e:
            log.exception("Starting intake failed")
            await self.send(bot, f"⚠️ Could not start the intake: {e}\nTry again with /intake.")

    async def setup_reply(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        if update.effective_chat:
            await update.effective_chat.send_message(
                f"Hi! Your chat id is {update.effective_chat.id}.\n"
                "Put it in the add-on configuration as telegram_chat_id and restart the add-on.")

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
            self.store.set_activity_state(pending["id"], "skipped")
        await self.ask_next(ctx.bot)

    async def ask_next(self, bot) -> None:
        if self.store.pending_checkin() or self.staff.intake_active():
            return
        row = self.store.next_queued()
        if not row:
            return
        try:
            a = await self.iv.activity(row["id"])
        except Exception:
            log.exception("Could not load activity %s", row["id"])
            return
        await self.send(bot, self.checkin_text(a),
                        InlineKeyboardMarkup([[InlineKeyboardButton("Skip", callback_data=f"s:{row['id']}")]]))
        self.store.set_activity_state(row["id"], "asked", asked_at=time.time())

    @staticmethod
    def checkin_text(a: dict) -> str:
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
        lines = [f"{emoji} {a.get('name') or a.get('type')} · {fmt_day(a.get('start_date_local', ''))}", " · ".join(stats)]
        feel, rpe = a.get("feel"), a.get("icu_rpe") or a.get("perceived_exertion")
        if feel or rpe:
            lines.append(" · ".join(x for x in [f"Feel: {FEEL_LABELS.get(feel, feel)}" if feel else "",
                                                 f"RPE {rpe}" if rpe else ""] if x))
        lines.append("\nHow did it go? What did you eat and drink before and during? Any niggles?")
        return "\n".join(lines)

    async def after_checkin(self, bot, row) -> None:
        await self.ask_next(bot)
        today = self.today()
        started = (row["start_local"] or "")[:10]
        if (today.weekday() in self.cfg.meeting_weekdays and started == today.isoformat()
                and (row["moving_time"] or 0) >= self.cfg.long_session_minutes * 60
                and not self.store.meeting_held(week_key(today))):
            await self.run_meeting(bot, "Great work on the long session! 💪 The staff is meeting now, "
                                        "the review and plan follow in a few minutes.")

    # ---------------------------------------------------------------- meeting & plan
    async def fallback_meeting_job(self, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        if not self.store.meeting_held(week_key(self.today())):
            await self.run_meeting(ctx.bot, "🗓️ Time for the weekly staff meeting. Review and plan follow in a few minutes.")

    async def run_meeting(self, bot, intro: str, initial: bool = False) -> None:
        if self.meeting_lock.locked():
            await self.send(bot, "The staff is already in a meeting, hang on…")
            return
        async with self.meeting_lock:
            await self.send(bot, intro)
            try:
                plan_id = await self.staff.hold_meeting(self.today(), progress=lambda t: self.send(bot, t), initial=initial)
            except LLMError as e:
                await self.send(bot, f"⚠️ The meeting failed: {e}")
                return
            except Exception as e:
                log.exception("Meeting failed")
                await self.send(bot, f"⚠️ The meeting failed: {e}")
                return
            await self.send_plan(bot, plan_id, with_report=True)

    def plan_markup(self, plan_id: int) -> InlineKeyboardMarkup | None:
        plan = self.store.plan(plan_id)
        if plan and plan["status"] == "written" and plan["end_date"] >= self.today().isoformat():
            return InlineKeyboardMarkup([[InlineKeyboardButton("✏️ Change this plan", callback_data=f"c:{plan_id}")]])
        if not plan or plan["status"] != "draft":
            return None
        ws = self.store.workouts(plan_id)
        toggles = [InlineKeyboardButton(f"{'✅' if w['approved'] else '⬜'} {i}", callback_data=f"t:{w['id']}")
                   for i, w in enumerate(ws, 1)]
        rows = [toggles[i:i + 4] for i in range(0, len(toggles), 4)]
        rows.append([InlineKeyboardButton("📅 Write ✅ to intervals.icu", callback_data=f"a:{plan_id}")])
        rows.append([InlineKeyboardButton("✏️ Request changes", callback_data=f"c:{plan_id}"),
                     InlineKeyboardButton("🗑️ Discard", callback_data=f"d:{plan_id}")])
        return InlineKeyboardMarkup(rows)

    async def send_plan(self, bot, plan_id: int, with_report: bool) -> None:
        plan = self.store.plan(plan_id)
        if with_report:
            await self.send(bot, plan["report"], InlineKeyboardMarkup(
                [[InlineKeyboardButton("🗒️ Staff notes", callback_data=f"n:{plan_id}")]]))
        title = "Your plan (in your calendar)" if plan["status"] == "written" else "Proposed plan"
        lines = [f"📅 {title} {fmt_day(plan['start_date'])} – {fmt_day(plan['end_date'])}",
                 f"Focus: {plan['week_focus']}", ""]
        for i, w in enumerate(self.store.workouts(plan_id), 1):
            tags = ((" · 📌 fixed" if w["fixed"] else "") + (" · 🔀 flexible" if w["flex_until"] else "")
                    + (" · ❔ optional" if w["optional"] else ""))
            lines.append(f"{i}. {Staff.window_label(w)} {SPORT_EMOJI.get(w['sport'], '💪')} {w['name']} · "
                         f"{w['duration_min']} min{tags}")
            if w["optional"] and w["condition"]:
                lines.append(f"   Only if: {w['condition']}")
            lines.append(f"   {w['purpose']}")
            lines.append("   " + w["description"].strip().replace("\n", "\n   "))
            lines.append("")
        markup = self.plan_markup(plan_id)
        if plan["status"] == "draft":
            lines.append("Tap a number to include/exclude it, then write the ✅ workouts to your calendar.")
            if self.staff.replaces_calendar(plan_id, self.today()):
                lines.append("Writing replaces the workouts of the previous version in these days.")
        elif plan["status"] == "written" and markup:
            lines.append("Want something different? Tap \"Change this plan\", use /change <what>, or just tell me.")
        else:
            lines.append(f"Status: {plan['status']}")
        await self.send(bot, "\n".join(lines), markup)

    # ---------------------------------------------------------------- handlers
    async def on_button(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        q = update.callback_query
        if not q or q.message is None or q.message.chat.id != self.chat_id:
            return
        kind, _, arg = (q.data or "").partition(":")
        bot = ctx.bot

        if kind == "t":
            w = self.store.db.execute("SELECT plan_id FROM workouts WHERE id=?", (int(arg),)).fetchone()
            plan = self.store.plan(w["plan_id"]) if w else None
            if not plan or plan["status"] != "draft":
                await q.answer("This plan can no longer be changed.")
                return
            self.store.toggle_workout(int(arg))
            await q.answer()
            await q.edit_message_reply_markup(self.plan_markup(plan["id"]))

        elif kind == "a":
            plan_id = int(arg)
            plan = self.store.plan(plan_id)
            if not plan or plan["status"] != "draft":
                await q.answer("This plan is not open anymore.")
                return
            await q.answer("Writing to intervals.icu…")
            written, errors = await self.staff.write_plan(plan_id, self.today())
            msg = f"📅 Added {written} workout(s) to your intervals.icu calendar."
            if errors:
                msg += "\n\n⚠️ Some failed (tap the button again to retry):\n" + "\n".join(errors)
            else:
                await q.edit_message_reply_markup(self.plan_markup(plan_id))
            await self.send(bot, msg)

        elif kind == "c":
            plan = self.store.plan(int(arg))
            if not plan or plan["status"] not in ("draft", "written") or plan["end_date"] < self.today().isoformat():
                await q.answer("This plan is not open anymore.")
                return
            self.store.set("awaiting_feedback", int(arg))
            await q.answer()
            await self.send(bot, "✏️ What should change? For example: \"I can't swim on Tuesday\", "
                                 "\"move the long ride to Saturday\" or \"make the week a bit lighter\".")

        elif kind == "d":
            self.store.set_plan_status(int(arg), "discarded")
            await q.answer("Plan discarded")
            await q.edit_message_reply_markup(None)

        elif kind == "n":
            plan = self.store.plan(int(arg))
            await q.answer()
            minutes = json.loads(plan["minutes_json"] or "{}") if plan else {}
            for role, text in minutes.items():
                title, emoji, _ = prompts.ROLES[role]
                await self.send(bot, f"{emoji} {title}\n\n{text}")

        elif kind == "s":
            row = self.store.activity(arg)
            if row and row["state"] in ("asked", "followup", "queued"):
                self.store.set_activity_state(arg, "skipped")
                await q.answer("Skipped")
                await q.edit_message_reply_markup(None)
                await self.after_checkin(bot, row)
            else:
                await q.answer()

    async def on_text(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        text = update.message.text.strip()
        bot = ctx.bot
        await bot.send_chat_action(self.chat_id, "typing")
        try:
            if self.staff.intake_active():
                await self.send(bot, await self.staff.intake_turn(text))
                if not self.staff.intake_active():
                    await self.run_meeting(bot, "🧑‍🤝‍🧑 The staff is reviewing your last two months and history. "
                                                "Your first assessment and plan follow in a few minutes.", initial=True)
                    await self.ask_next(bot)
                return

            plan_id = self.store.get("awaiting_feedback")
            if plan_id:
                self.store.delete("awaiting_feedback")
                await self.revise_and_send(bot, plan_id, text)
                return

            pending = self.store.pending_checkin()
            if pending:
                reply, done = await self.staff.handle_checkin(pending["id"], text, pending["state"] == "followup")
                await self.send(bot, reply + ("\n\n📝 Saved to your training log." if done else ""))
                if done:
                    await self.after_checkin(bot, pending)
                return

            result = await self.staff.chat(text, self.today())
            await self.send(bot, result["reply"])
            change = result["change_request"].strip()
            if change:
                plan = self.store.latest_plan()
                if plan and plan["end_date"] >= self.today().isoformat():
                    await self.revise_and_send(bot, plan["id"], change)
                else:
                    await self.send(bot, "There's no current plan to change. Use /meeting to make one.")
        except LLMError as e:
            await self.send(bot, f"⚠️ {e}")
        except Exception as e:
            log.exception("Handling message failed")
            await self.send(bot, f"⚠️ Something went wrong: {e}")

    async def revise_and_send(self, bot, plan_id: int, feedback: str) -> None:
        await self.send(bot, "🧠 The head coach is making a new version of the plan…")
        new_id = await self.staff.revise_plan(plan_id, feedback, self.today())
        await self.send_plan(bot, new_id, with_report=True)

    async def cmd_change(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        text = update.message.text.partition(" ")[2].strip()
        plan = self.store.latest_plan()
        if not plan or plan["end_date"] < self.today().isoformat():
            await self.send(ctx.bot, "There's no current plan to change. Use /meeting to make one.")
            return
        if not text:
            self.store.set("awaiting_feedback", plan["id"])
            await self.send(ctx.bot, "✏️ What should change?")
            return
        try:
            await self.revise_and_send(ctx.bot, plan["id"], text)
        except LLMError as e:
            await self.send(ctx.bot, f"⚠️ {e}")

    async def unknown_command(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        await self.send(ctx.bot, "I don't know that command. To change the plan: /change <what you want>, "
                                 "or just tell me in a normal message. /help shows all commands.")

    async def cmd_fixed(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        arg = update.message.text.partition(" ")[2].strip()
        bot = ctx.bot
        if arg.lower().startswith("remove"):
            num = arg[6:].strip()
            removed = self.staff.remove_fixed(int(num) - 1) if num.isdigit() else None
            await self.send(bot, f"🗑️ Removed: {removed['name']}" if removed else "Use /fixed remove <number> (see /fixed).")
            return
        if arg:
            await bot.send_chat_action(self.chat_id, "typing")
            try:
                f = await self.staff.add_fixed(arg)
            except LLMError as e:
                await self.send(bot, f"⚠️ {e}")
                return
            await self.send(bot, f"📌 Fixed every {f['weekday'].capitalize()}: {f['name']} · {f['duration_minutes']} min\n"
                                 f"{f['description'].strip()}\n\nIt's added to every plan exactly like this; the staff counts "
                                 "its load and plans around it.")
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
        await self.send(ctx.bot, HELP)

    async def cmd_meeting(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        await self.run_meeting(ctx.bot, "🧑‍🤝‍🧑 Calling the staff together. The review and plan follow in a few minutes.")

    async def cmd_plan(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        plan = self.store.latest_plan()
        if not plan:
            await self.send(ctx.bot, "No plan yet. Use /meeting to have the staff make one.")
        else:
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
            lines.append(f"Fitness (CTL) {w.get('ctl', '?')} · Fatigue (ATL) {w.get('atl', '?')} · Form {w.get('form_tsb', '?')}")
            extra = [f"HRV {w['hrv']}" if w.get("hrv") else "", f"RHR {w['restingHR']}" if w.get("restingHR") else "",
                     f"sleep {w['sleep_h']}h" if w.get("sleep_h") else ""]
            if any(extra):
                lines.append(" · ".join(x for x in extra if x))
        totals = weekly_totals(acts)
        if totals:
            t = totals[-1]
            lines.append(f"\nThis week: {t['total_hours']} h, load {t['total_load']}")
            for sport, v in t["by_sport"].items():
                lines.append(f"  {sport}: {v['sessions']}× · {v['hours']} h · {v['km']} km")
        else:
            lines.append("\nNo training logged yet this week.")
        await self.send(ctx.bot, "\n".join(lines))

    async def cmd_profile(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        text = update.message.text.partition(" ")[2].strip()
        if not text:
            profile = self.store.get("profile")
            await self.send(ctx.bot, profile or "No profile yet. Send /profile followed by your goals, races, "
                                                "availability, background, injuries and food preferences.")
            return
        await self.send(ctx.bot, "📝 Updating your profile…")
        try:
            profile = await self.staff.update_profile(text)
        except LLMError as e:
            await self.send(ctx.bot, f"⚠️ {e}")
            return
        await self.send(ctx.bot, "✅ Profile updated:\n\n" + profile)

    async def cmd_skip(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        pending = self.store.pending_checkin()
        if not pending:
            await self.send(ctx.bot, "No open check-in.")
            return
        self.store.set_activity_state(pending["id"], "skipped")
        await self.send(ctx.bot, "Skipped.")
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
