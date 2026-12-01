# Endurance Coach

Your AI coaching staff (head coach, sports scientist, recovery, nutrition, swim, bike, run and triathlon coach) on Telegram, working from your intervals.icu data.

- **After every training**: a Telegram message with the session stats asks how it went and what you ate and drank. Your answer is saved to the activity in intervals.icu (under "— Coach log —") and used by the staff.
- **Weekend meeting**: after your long session on a meeting day (or at the fallback time on the last meeting day) the staff meets. You get a weekly review plus a proposed plan.
- **You approve**: tick the workouts you want and tap *Write ✅ to intervals.icu*. Nothing goes on your calendar without that tap. Use *Request changes* to tell the head coach what to adjust.
- **Chat**: any other message goes to the head coach, who sees your recent data and plan.

## Setup

You need three things before you start: a Telegram bot, an intervals.icu API key and an AI API key. It takes about 10 minutes. Keep a note open to paste the values into.

### 1. Telegram bot (bot token)
1. Open Telegram on your phone or computer and search for **@BotFather** (the official one has a blue check mark).
2. Tap **Start** and send `/newbot`.
3. BotFather asks for a **name**: anything you like, e.g. `My Coach`.
4. Then a **username**: it must end in `bot`, e.g. `jan_coach_bot`. If it's taken, try another.
5. BotFather replies with a message containing your **bot token**, a long code like `7123456789:AAH4x...`. Copy it.
   - Lost it? Send `/mybots` to BotFather → choose your bot → **API Token**.
   - Keep the token secret: anyone with it can control your bot.
6. Open your new bot (BotFather links to it, or search its username) and tap **Start**. Telegram bots can only message you after you've done this once.

Use a new bot for this add-on, not one Home Assistant or something else already uses.

Your **chat ID** comes later (step 4): the bot tells you.

### 2. intervals.icu (API key and athlete ID)
1. Log in at intervals.icu and click your name / the gear icon → **Settings**.
2. Scroll all the way down to **Developer Settings**.
3. Next to **API Key**, click **View** (or **Generate** if there is none yet) and copy the key.
4. Your **Athlete ID** is shown in the same place, e.g. `i123456`. It's also in the address bar when you look at your own profile. You can also use `0`, which means "the owner of this key".
5. Optional: under **Settings → Garmin Connect** (or your watch brand), turn on the import of wellness, sleep and HRV, so the recovery coach gets that data.

### 3. AI API key
Pick one provider and get an API key there. You pay the provider for what the coach uses.

| Provider | Where | Notes |
|---|---|---|
| **anthropic** (Claude) | console.anthropic.com → Billing (add credit) → API Keys → Create Key | Key starts with `sk-ant-`. |
| **openai** (GPT) | platform.openai.com → Billing → API keys → Create new secret key | |
| **gemini** (Google) | aistudio.google.com → Get API key | Has a free tier for some models (with low limits). |
| **mistral** | console.mistral.ai → Billing → API Keys → Create new key | European provider, cheapest. |

Then choose a **level**. The add-on picks the provider's model for it (prices per 1M tokens in/out, December 2026):

| Level | anthropic | openai | gemini | mistral |
|---|---|---|---|---|
| **recommended** | claude-opus-5-5 ($4/$20) | gpt-6.2-sol ($2/$10) | gemini-4-neon ($3/$15) | mistral-large ($0.70/$2.10) |
| **most capable** | claude-fable-5-2 ($8/$40) | gpt-6.2-astra ($8/$40) | gemini-4-carbon ($4/$20) | mistral-large ($0.70/$2.10) |
| **cheaper** | claude-sonnet-5-5 ($2/$10) | gpt-6.1-terra ($1/$5) | gemini-4-hydrogen ($1.50/$7.50) | mistral-small-latest ($0.15/$0.60) |
| **cheapest** | claude-haiku-5-5 ($0.10/$0.50) | gpt-6-luna ($0.10/$0.50) | gemini-3.5-flash-lite ($0.30/$2.50) | mistral-small-latest ($0.15/$0.60) |

Rough monthly cost with **recommended**: Claude €5–10, GPT €3–5, Gemini €4–7, Mistral €1–2 (a weekend meeting is the biggest part; check-ins and chat cost cents). The coach was developed and tested most with Claude; other providers work, but plans may differ in quality. Cheaper levels give less thorough plans.

Want a specific model? Put its ID in **AI → Own model**; it overrides the level.

### 4. Install and configure the add-on
1. In Home Assistant: **Settings → Apps** (older versions: **Add-ons**) → **App store** (Add-on Store) → ⋮ (top right) → **Repositories**, and add `https://github.com/jobvdnoort/ha-coach`.
2. Open **Endurance Coach** in the store and click **Install**. Home Assistant builds it on your machine, which takes a few minutes.
3. Open the **Configuration** tab and fill in:
   - **intervals.icu** → API key and Athlete ID (step 2)
   - **AI** → provider, API key (step 3) and level
   - **Telegram** → Bot token (step 1). Leave **Chat ID** at `0` for now.
   - **Coach** → your language
   
   Click **Save**.
4. Go to the **Info** tab and click **Start**. Then send any message (e.g. `hi`) to your bot in Telegram. It replies with **"Hi! Your chat id is 123456789"**.
5. Back on the **Configuration** tab, put that number in **Telegram → Chat ID**, click **Save**, and on the **Info** tab click **Restart**. From then on the bot only talks to you, and the intake starts.

Something not working? Open the **Log** tab: the add-on says there which setting is missing or rejected.

### 5. Intake
On first start the head coach opens an **intake conversation**, like a first meeting with a new coach. It has already looked at your last 12 months in intervals.icu and asks about what it sees. It covers:

1. **Health & medical** (most important): the 7 standard **PAR-Q** health questions (answer "all no" or the numbers that are yes), current pains, earlier injuries or operations, medical conditions (heart, asthma, diabetes, blood pressure, joints) and medication that affects heart rate or recovery (e.g. beta blockers). If a PAR-Q answer is yes and no doctor has cleared you, the staff keeps the intensity low and advises you to see a doctor first.
2. **Goals & motivation**: what you want to achieve and by when, why it matters to you, and what worked or didn't before.
3. **Experience & preferences**: sport history, current level, what you enjoy and what you don't.
4. **Lifestyle & recovery**: desk or physical work, sleep, stress, eating habits, allergies and diet wishes.
5. **Practical**: days per week and minutes per session, your weekly template, where you train and what you have, and how often and how you want contact.

You can skip any question. When the intake is done, the whole staff reviews your **last two months against your 12-month history** and sends a **baseline assessment**: where you stand, what's going well (and should stay), limiters, whether your goals are realistic, and your first plan.

**Missing something?** The coach checks your profile against these topics. What's missing (for example the PAR-Q if you did the intake before version 0.13), it asks later: one thing at a time, health first, in a morning check-in or when it fits in a conversation, and not more than once every few days. Want to fill it in at once? Ask the coach "what do you still want to know about me?".

You can redo the intake anytime with `/intake`, or add details later with `/profile <text>`.

### Coach in the Home Assistant sidebar
The add-on adds a **Coach** item to the Home Assistant sidebar (turn on **Show in sidebar** on the Info tab if you don't see it). It's the same conversation as in Telegram:
- Everything the coach sends, and everything you write in Telegram, appears there too (from the moment you install version 0.11; Telegram doesn't let bots read older messages).
- What you type there is handled exactly as if you sent it in Telegram, and shows up in Telegram as "🏠 You (in Home Assistant): …". Buttons work the same way.
- The buttons above the text box are shortcuts, each with a short explanation: 🎯 Goals, 📅 My plan, 📊 How am I doing, 📌 Fixed sessions, 👤 Profile, 👥 Staff meeting, ❓ Help.
- It also works in the Home Assistant app on your phone.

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
- **Flexible** sessions appear in the plan as e.g. *Mon 30 Nov – Tue 01 Dec 🔀*. They go on the calendar on the first day. If you didn't do it, the coach moves it to the next day of its window at the **morning time** (default 08:00) and tells you. Hard sessions are planned so they stay apart whichever day you pick.
- **Optional** sessions are marked *❔ optional* with their condition. That morning the recovery coach looks at your form, HRV, sleep and recent sessions and sends ✅ go or ⏸️ skip.

### Changing a plan
You can change a plan before **and after** it is written to your calendar:
- Just tell the coach in a normal message, e.g. "put all runs in pace" or "I can't train on Wednesday".
- Or use `/change <what you want>`, or tap **✏️ Change this plan** under the plan (`/plan` shows it).

The head coach makes a new version and sends it for approval. When you tap **Write**, the workouts of the old version from today onwards are removed from your intervals.icu calendar and replaced. Days that are already past, and a session you already did today, are left alone.

### A conversation, not a form
- **Your team**: pick the coaches you want with the **Team** option. Only they join the weekly meeting.
- **Morning check-ins**: on the **morning check-in days** the head coach starts a short conversation ("how do the legs feel after Sunday?"). Just answer like you would to a person. Anything relevant (bad sleep, stress at work, a niggle, a cold) is passed on to the whole team and taken into account in the next plan and the go/skip advice.
- **Going through the plan**: after the review the coach shows session 1. Say "ok" (or tap ✅ Akkoord) and it's in your calendar; ask a question or say what you want different ("10 minutes shorter", "can this be on Thursday?") and you get an adjusted version to agree on. Then session 2, and so on. "De rest ook akkoord" puts the remaining sessions in at once. Fixed sessions go in automatically.

### Missed sessions and reminders
- In the evening the coach looks at today's calendar. Was a planned session not done (or hasn't it come in yet)? Then you get "I see your tempo run from today isn't done. Everything OK?". Your answer goes into the normal conversation: the team hears about it, and if you say e.g. "move it to tomorrow" the coach makes an adjusted plan for you to approve. Flexible sessions whose window continues just move to the next day, and skipping an optional session is fine, so neither triggers the question.
- Didn't answer a check-in? A few hours later you get one short reminder. Never at night, never more than once.

### Goals: races, weight, getting fitter
Not everyone trains for a race. Your goals can be anything: a race, losing weight, getting fitter, a faster 5 km, a lower resting heart rate, training three times a week.

- Tell the coach in a normal message ("I want to lose 5 kg before summer"), during the intake, or with `/goals <goal>`.
- **SMART**: goals that aren't races are checked: **S**pecific (what exactly), **M**easurable (a measure with a start and target value), **A**cceptable (it fits your life and you agree), **R**ealistic (achievable with your time, level and numbers, e.g. losing 0.5–1% of your body weight per week) and **T**ime-bound (a start and an end date). Is a goal not SMART yet ("get fitter"), the coach makes a SMART proposal ("run 5 km without stopping in under 30 minutes by 1 March, measured with a 5 km test") with three buttons: **✅ Take this proposal**, **✏️ I'll adjust it** (tell the coach what you'd like different) or **Keep my goal**.
- **Start measurement**: when a goal is added, the coach records where you start from intervals.icu: weight, resting heart rate, HRV, fitness (CTL), FTP, threshold paces, hours and sessions per week (whatever is relevant and available).
- **Start test**: for fitness and performance goals the coach proposes a simple test (e.g. 5 km at a hard, even effort) and plans it in the coming week. Tell the coach your result; that's your starting point. The staff plans a repeat after 6–8 weeks.
- No numbers in intervals.icu (e.g. no weight)? The coach asks where you start; the first value you tell becomes the start.
- Tell the coach new measurements anytime ("I weighed 82.5 this morning"); they're saved with the goal.
- `/goals` (or 🎯 Goals in the sidebar) shows each goal with start → now and your measurements. `/goals done 2` marks goal 2 as reached, `/goals remove 2` removes it.
- All coaches see your goals and plan towards them, e.g. the nutrition coach for a weight goal.

### Logbook (kept for years)
Everything that matters for your training over a longer time goes into your **logbook**, and stays there, for years:
- **Injuries and illness**, **wellbeing** (a period of bad sleep or stress), **absences** (holiday, a busy work week, with an end date) and **life events**: *active* while they're going on. Every coach sees them, the plan adapts (less load with an injury, no sessions during a holiday), and the coach asks after a few days how it's going. When it's over, it moves to the history, so the coach recognises a niggle that comes back.
- **Lessons**: what works for you and what doesn't, e.g. "two gels per hour on long rides work well" or "knee pain after more than 3 hard weeks". They stay in view always.

The coach fills it from your conversations, your morning check-ins and your check-ins after training; you get a short "📓 In your logbook: …" when it adds something. The first time, it starts the logbook from what it already knew (your check-ins of the last year, notes and profile). `/log` (or 📓 Logbook in the sidebar) shows it, with a **✅ Resolved** button per active item. `/log <text>` adds something yourself, e.g. `/log holiday 20 to 27 July`.

Your check-in answers are also still saved in the activity description in intervals.icu.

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

Version 0.10 groups the settings. On the first start after the update the add-on carries your old settings over to the new layout by itself and saves them in Home Assistant (a copy of the old settings stays in the add-on's data folder as `options_before_0.10.json`). Two old defaults change along the way, only if you never changed them: checking for activities every 10 → 25 minutes, and the morning time 06:30 → 08:00 (morning check-in 07:30 → 08:00).

## Options

Every option has a short explanation on the Configuration tab itself (in English or Dutch, following your Home Assistant language).

| Group | Option | Meaning |
|---|---|---|
| **intervals.icu** (required) | API key, Athlete ID | From intervals.icu → Settings → Developer Settings. Athlete ID `0` = the owner of the key. |
| | Write notes to intervals.icu | Save your check-in answers in the activity description in intervals.icu. |
| **AI** (required) | Provider, API key | The AI service that runs the staff: `anthropic`, `openai`, `gemini` or `mistral`. |
| | Level | `recommended`, `most capable`, `cheaper` or `cheapest`; see the table under step 3 for the model per provider. |
| | Own model | Optional: a model ID of the chosen provider instead of the level. |
| **Telegram** | Bot token, Chat ID | Fill in both to talk to your coach on Telegram. |
| **Coach** | Language | English, Nederlands, Deutsch, Français, Español or Italiano. The coaches write in it; with Nederlands the bot's own texts (buttons, calendar notes, dates) are Dutch too. |
| | Timezone | `auto` = the timezone of Home Assistant. |
| **Team** | | Which coaches are on your team: `analyst` (sports scientist), `recovery`, `nutrition`, `swim`, `bike`, `run`, `triathlon`, `strength` (strength & mobility), `mental` (mental coach). The head coach is always there. Fewer coaches = cheaper meetings. |
| **Meeting days** | | On these days the staff holds the weekly meeting right after your long session. No long session? Then the meeting starts on the last of these days at the meeting time. |
| **Morning check-in days** | | Mornings on which the head coach asks how you're doing (default Monday and Thursday). Empty = off. |
| **Planning** | Meeting time without a long session | See meeting days (default 19:00). |
| | Long session (minutes) | `0` (default) = automatic: 80% of your usual longest session per week over the last 8 weeks. Or a fixed number of minutes. A session on a meeting day this long or longer counts as the long session. |
| | Morning time | When flexible sessions move forward and optional sessions get their go/skip advice (default 08:00). |
| | Morning check-in time | Default 08:00. |
| | Evening check | At this time (default 21:30) the coach checks whether today's planned sessions were done. If not, it asks if everything is OK. Empty = off. |
| | Reminder after (hours) | If you don't answer a check-in, the coach asks once more after this many hours (default 3, never between 22:00 and 08:00). `0` = off. |
| | Plan review | `session by session` (default): after the meeting the coach goes through the sessions with you one at a time; each one you approve goes into your calendar right away. `all at once`: the whole plan with tick boxes. |
| | Check for new activities every (minutes) | Default 25. |
| **Training targets** | Swim, Bike, Run | How workout steps are set per sport: pace (swim per 100 m, run per km), power (bike, % of FTP) or heart rate, as a **zone** (e.g. `Z2 Pace`) or a **range** (e.g. `4:45-5:00/km Pace`). Defaults: swim pace zone, bike power range, run pace range. |
| | Heart-rate advice | Off: no heart-rate targets, caps or advice in plans and messages (heart-rate targets fall back to the default); the coaches still use HR/HRV silently as a fatigue or illness signal. |
| **No check-in for** | | Activity types that don't get a check-in (e.g. `Walk`). |

## Commands

`/log`, `/goals`, `/races`, `/fixed`, `/intake`, `/profile`, `/meeting`, `/plan`, `/status`, `/checkin`, `/skip`, `/help`

## Notes
- Data is stored in the add-on's `/data` folder and is included in Home Assistant backups.
- Activities that reach intervals.icu only through Strava are not available via its API. Sync Garmin directly to intervals.icu.
- When the bot starts for the first time, it skips activities that already exist and only checks in on new ones.
- While a check-in is open, your next message is treated as the answer. Use `/skip` to chat about something else.
- After the first plan is written, check one workout in intervals.icu to make sure the structured steps look right.
