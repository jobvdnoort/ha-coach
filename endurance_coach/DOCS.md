# Endurance Coach

Your AI coaching staff (head coach, data analyst, recovery, nutrition, swim, bike, run and triathlon coach) on Telegram, working from your intervals.icu data.

- **After every training**: a Telegram message with the session stats asks how it went and what you ate and drank. Your answer is saved to the activity in intervals.icu (under "— Coach log —") and used by the staff.
- **Weekend meeting**: after your long session on a meeting day (or at the fallback time on the last meeting day) the staff meets. You get a weekly review plus a proposed plan.
- **You approve**: tick the workouts you want and tap *Write ✅ to intervals.icu*. Nothing goes on your calendar without that tap. Use *Request changes* to tell the head coach what to adjust.
- **Chat**: any other message goes to the head coach, who sees your recent data and plan.

## Setup

### 1. Create the Telegram bot
1. In Telegram, open **@BotFather** and send `/newbot`.
2. Choose a name and a username. BotFather gives you a **bot token**.
3. Use a new bot for this add-on, not one Home Assistant already uses.

### 2. intervals.icu API key
1. intervals.icu → **Settings** → **Developer Settings**.
2. Generate an **API key**. Your athlete id (e.g. `i123456`) is shown there too. You can also leave the athlete id as `0`, which means "the owner of this key".
3. Optional: under Settings → Garmin Connect, turn on wellness/sleep/HRV import so the recovery coach gets that data.

### 3. Claude API key
1. Go to console.anthropic.com, add credit, and create an API key.
2. Expected cost: roughly €5–10 a month (about €0.50–1 per weekend meeting, a few cents per check-in or chat message).

### 4. Install the add-on
1. **Settings → Add-ons → Add-on Store** → ⋮ (top right) → **Repositories**, and add `https://github.com/jobvdnoort/ha-coach`.
2. Open **Endurance Coach** in the store and click **Install**. Home Assistant builds it on your machine, which takes a few minutes.
3. On the **Configuration** tab, fill in the bot token, intervals.icu API key and athlete id, and the Claude API key. Leave `telegram_chat_id` at `0` for now.
4. **Start** the add-on and send any message to your bot. It replies with your **chat id**.
5. Put that chat id in `telegram_chat_id`, save and **restart** the add-on. From then on the bot only talks to you.

### 5. Intake
On first start the head coach opens an **intake conversation**: your goals and races, your history in each sport, how the last months went, availability, health, nutrition and how you like to be coached. It has already looked at your last 12 months in intervals.icu and asks about what it sees.

When the intake is done, the whole staff reviews your **last two months against your 12-month history** and sends a **baseline assessment**: where you stand, what's going well (and should stay), limiters, whether your goals are realistic, and your first plan. If you're already training well, they'll say so and keep what works.

You can redo the intake anytime with `/intake`, or add details later with `/profile <text>`.

### Busy weeks: fixed, flexible and optional sessions
Tell the coach your weekly template in the intake, or later with `/profile`. For example:

```
Mon or Tue: 1 session (flexible)
Wed or Thu: 1 session (flexible)
Fri: run with colleagues (fixed)
Sat or Sun: long run
Weekend: easy run, only if the load allows it (optional)
```

- **Fixed** sessions never change. Set them with `/fixed`, e.g. `/fixed Friday social run with colleagues, 35 min at 6:15/km`. They are added to every plan exactly like that (marked 📌), and the staff counts their load and plans around them. `/fixed` lists them and `/fixed remove 1` removes one. The intake also picks them up when you mention them. To skip one in a particular week, untick it in that week's plan.
- **Flexible** sessions appear in the plan as e.g. *Mon 30 Nov – Tue 01 Dec 🔀*. They go on the calendar on the first day. If you didn't do it, the coach moves it to the next day of its window at `morning_time` (default 06:30) and tells you. Hard sessions are planned so they stay apart whichever day you pick.
- **Optional** sessions are marked *❔ optional* with their condition. That morning the recovery coach looks at your form, HRV, sleep and recent sessions and sends ✅ go or ⏸️ skip.

### Changing a plan
You can change a plan before **and after** it is written to your calendar:
- Just tell the coach in a normal message, e.g. "put all runs in pace" or "I can't train on Wednesday".
- Or use `/change <what you want>`, or tap **✏️ Change this plan** under the plan (`/plan` shows it).

The head coach makes a new version and sends it for approval. When you tap **Write**, the workouts of the old version from today onwards are removed from your intervals.icu calendar and replaced. Days that are already past, and a session you already did today, are left alone.

### A conversation, not a form
- **Your team**: pick the coaches you want with the `team` option. Only they join the weekly meeting.
- **Morning check-ins**: on `wellbeing_days` the head coach starts a short conversation ("how do the legs feel after Sunday?"). Just answer like you would to a person. Anything relevant (bad sleep, stress at work, a niggle, a cold) is passed on to the whole team and taken into account in the next plan and the go/skip advice.
- **Going through the plan**: after the review the coach shows session 1. Say "ok" (or tap ✅ Akkoord) and it's in your calendar; ask a question or say what you want different ("10 minutes shorter", "can this be on Thursday?") and you get an adjusted version to agree on. Then session 2, and so on. "De rest ook akkoord" puts the remaining sessions in at once. Fixed sessions go in automatically.

### Missed sessions and reminders
- In the evening the coach looks at today's calendar. Was a planned session not done (or hasn't it come in yet)? Then you get "I see your tempo run from today isn't done. Everything OK?". Your answer goes into the normal conversation: the team hears about it, and if you say e.g. "move it to tomorrow" the coach makes an adjusted plan for you to approve. Flexible sessions whose window continues just move to the next day, and skipping an optional session is fine, so neither triggers the question.
- Didn't answer a check-in? A few hours later you get one short reminder. Never at night, never more than once.

### Races
Your races go into the intervals.icu calendar as real race events (A = main goal, B = important, C = training race), after you approve them:
- The intake saves every race with its date, distance, priority and goal, and offers a button to add them.
- `/races` shows your races and how many days to go. If you did the intake before this version, it reads the races from your profile the first time.
- `/races Bruggenloop 15 km on 13 December, goal 1:15, main goal` adds or changes a race; `/races remove 2` removes one (also from the calendar if the bot put it there).
- A race you already added in intervals.icu yourself is linked, not duplicated.

The coaches always see your upcoming races with the number of days to go, so they plan towards them (build, taper, recovery).

### Preferences
Anything you tell the coach as a lasting preference ("no heart-rate advice", "always pace", "my easy runs are around 6:00/km") is saved in your profile and overrides the coaches' defaults. `/profile` shows what's saved.

### Paces
For runs the coaches choose paces from what you actually run: every run of the last 3 weeks (pace, RPE, feel, your check-ins) and your pace zones from intervals.icu, converted to min/km. Easy and long runs follow your recent comfortable easy pace, and each type of run gets one consistent range per week. To have the current plan recalculated, ask e.g. "look at my runs of the last 3 weeks and adjust the paces".

### Updates
When a new version is pushed to the repository, Home Assistant shows an update for the add-on. Your data and settings are kept.

## Options

| Option | Meaning |
|---|---|
| `model` | Claude model used by the staff (default `claude-opus-5-5`). |
| `language` | Language the coaches write in, e.g. `English` or `Nederlands`. With `Nederlands` the bot's own texts (buttons, calendar notes, dates) are Dutch too. |
| `timezone` | Your timezone. |
| `poll_minutes` | How often to check intervals.icu for new activities. |
| `meeting_days` | Days on which a long session triggers the staff meeting. |
| `long_session_minutes` | Minimum duration that counts as the long session. |
| `fallback_meeting_time` | If no meeting was held yet, it happens at this time on the last meeting day. |
| `run_target` | `pace` (default): every run step gets a pace range like `- 2km 4:45-5:00/km Pace`. `heart_rate`: HR zones instead. |
| `team` | Which coaches are on your team: `analyst` (sports scientist), `recovery`, `nutrition`, `swim`, `bike`, `run`, `triathlon`, `strength` (strength & mobility), `mental` (mental coach). The head coach is always there. Fewer coaches = cheaper meetings. |
| `wellbeing_days` / `wellbeing_time` | Mornings on which the head coach asks how you're doing (default Monday and Thursday at 07:30). Leave the list empty to turn it off. |
| `reminder_hours` | If you don't answer a check-in, the coach asks once more after this many hours (default 3, never between 22:00 and 08:00). `0` turns reminders off. |
| `missed_check_time` | At this time (default 21:30) the coach checks whether today's planned sessions were done. If not, it asks if everything is OK. Empty = off. |
| `plan_review` | `one_by_one` (default): after the meeting the coach goes through the sessions with you one at a time; each one you approve goes into your calendar right away. `all_at_once`: the whole plan with tick boxes. |
| `heart_rate_guidance` | `true`: the coaches may give heart-rate caps (e.g. on easy runs). `false`: no heart-rate targets, caps or advice in plans and messages; they still use HR/HRV silently as a fatigue or illness signal. |
| `morning_time` | When flexible sessions are moved forward and optional sessions get their go/skip advice. |
| `write_notes_to_intervals` | Save your check-in answers in the activity description in intervals.icu. |
| `ignore_types` | Activity types that don't get a check-in (e.g. `Walk`). |

## Commands

`/races`, `/fixed`, `/intake`, `/profile`, `/meeting`, `/plan`, `/status`, `/checkin`, `/skip`, `/help`

## Notes
- Data is stored in the add-on's `/data` folder and is included in Home Assistant backups.
- Activities that reach intervals.icu only through Strava are not available via its API. Sync Garmin directly to intervals.icu.
- When the bot starts for the first time, it skips activities that already exist and only checks in on new ones.
- While a check-in is open, your next message is treated as the answer. Use `/skip` to chat about something else.
- After the first plan is written, check one workout in intervals.icu to make sure the structured steps look right.
