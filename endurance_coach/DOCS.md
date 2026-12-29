# Endurance Coach – Guide

🇳🇱 **Nederlands?** Lees de [Nederlandse handleiding op GitHub](https://github.com/jobvdnoort/ha-coach/blob/main/endurance_coach/DOCS.nl.md).

Endurance Coach is your own AI coaching staff for swimming, cycling, running and strength. A head coach and specialists follow your training in intervals.icu, ask after every session how it went, meet once a week and plan your next week with you. You talk to your coach in **Coach** in the Home Assistant sidebar (also in the Home Assistant app on your phone), and if you like in **Telegram** too.

<img src="https://raw.githubusercontent.com/jobvdnoort/ha-coach/main/endurance_coach/images/en/chat.png" alt="The Coach panel in Home Assistant" width="360">

**Contents:** [What you need](#what-you-need) · [Installation, step by step](#installation-step-by-step) · [The intake](#the-intake-getting-to-know-you) · [Your team](#your-team-fixed-staff-and-coaches-on-call) · [How it works](#how-it-works-week-by-week) · [Goals](#goals) · [Logbook](#logbook-kept-for-years) · [Training diary](#training-diary-and-reflection-moments) · [Several users](#several-users) · [Settings](#settings) · [Commands](#commands) · [Troubleshooting](#troubleshooting)

## What you need

- **Home Assistant OS** or a **Supervised** installation (needed for apps, formerly called add-ons).
- An **intervals.icu** account (free) that your watch syncs to directly (e.g. Garmin, Coros, Polar, Suunto, Wahoo).
- An **API key from an AI provider**: Anthropic (Claude), OpenAI (GPT), Google (Gemini) or Mistral. You pay the provider for what the coach uses: from about €2 to €25 a month, depending on the provider, the level and how much you chat (see step 2).
- Recommended: the **Home Assistant app** on your phone, for notifications when your coach asks something.
- Optional: **Telegram**, if you'd like to talk to your coach there too.

Setting up takes about 15 minutes. Keep a note open to paste the keys into.

## Installation, step by step

### Step 1: intervals.icu key
1. Make sure your watch syncs to intervals.icu **directly** (intervals.icu → **Settings** → connect e.g. **Garmin Connect**). Activities that only arrive through Strava can't be read by the coach.
2. Recommended: in the same place, turn on the import of **wellness, sleep and HRV**, so the recovery coach gets that data.
3. In intervals.icu, go to **Settings** (gear icon or your name) and scroll all the way down to **Developer Settings**.
4. Next to **API Key**, click **View** (or **Generate** if there is none yet) and copy the key into your note.
5. Your **Athlete ID** is shown in the same place, e.g. `i123456`. You can also use `0`, which means "the owner of this key".

### Step 2: AI key
Pick one provider and create an API key there.

| Provider | Where | Notes |
|---|---|---|
| **anthropic** (Claude) | console.anthropic.com → Billing (add credit) → API Keys → Create Key | Key starts with `sk-ant-`. The coach was tested most with this one. |
| **openai** (GPT) | platform.openai.com → Billing → API keys → Create new secret key | |
| **gemini** (Google) | aistudio.google.com → Get API key | Has a free tier for some models (with low limits). |
| **mistral** | console.mistral.ai → Billing → API Keys → Create new key | European provider, cheapest. |

Then choose a **level**; the app picks the provider's model (prices per 1M tokens in/out, December 2026):

| Level | anthropic | openai | gemini | mistral |
|---|---|---|---|---|
| **recommended** | claude-opus-5-5 ($4/$20) | gpt-6.2-sol ($2/$10) | gemini-4-neon ($3/$15) | mistral-large-latest ($0.70/$2.10) |
| **most capable** | claude-fable-5-2 ($8/$40) | gpt-6.2-astra ($8/$40) | gemini-4-carbon ($4/$20) | mistral-large-latest ($0.70/$2.10) |
| **cheaper** | claude-sonnet-5-5 ($2/$10) | gpt-6.1-terra ($1/$5) | gemini-4-hydrogen ($1.50/$7.50) | mistral-small-latest ($0.15/$0.60) |
| **cheapest** | claude-haiku-5-5 ($0.10/$0.50) | gpt-6-luna ($0.10/$0.50) | gemini-3.5-flash-lite ($0.30/$2.50) | mistral-small-latest ($0.15/$0.60) |

What it costs depends mostly on how much you chat. Estimates with Claude at **recommended** (your own costs show in your provider's dashboard):

| What | About |
|---|---|
| The first meeting (once, with your 12-month history) | €1–2 |
| The weekly staff meeting, with going through the plan | €0.75–1.50 |
| The mid-week check | €0.20 |
| A check-in after a training | €0.05–0.10 |
| A chat question (the first one; every coach reads your whole file) | €0.10–0.15 |
| Another question within a few minutes (read from the cache) | €0.02–0.05 |
| The morning round and morning check-in | a few cents |

Per month with **recommended**: Claude €8–15 when you chat a few times a week, €15–25 when you talk with the coach every day. GPT costs about half of that, Gemini about three quarters, Mistral €2–5. **cheaper** costs about half of **recommended**, **cheapest** about €1–2 a month. Cheaper levels give less thorough plans and answers. Want a specific model? Put its ID in **AI → Own model (optional)** in step 4; it overrides the level.

### Step 3: Install the app
1. Click this button to add the repository to your Home Assistant, then click **Add**:

   [![Add the repository to your Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fjobvdnoort%2Fha-coach)

   Or by hand: in Home Assistant go to **Settings → Apps** (older versions: **Add-ons**) → **App store** (**Add-on store**) → ⋮ (top right) → **Repositories**, paste `https://github.com/jobvdnoort/ha-coach`, click **Add** and **Close**.
2. Refresh the store page (⋮ → **Check for updates** if it doesn't show up). Scroll down to **Endurance Coach** and open it.
3. Click **Install**. Home Assistant builds the app on your own system; this takes a few minutes.

### Step 4: Fill in the settings
Open the **Configuration** tab of the app and fill in:

| Group | What to fill in |
|---|---|
| **intervals.icu** | **API key** and **Athlete ID** from step 1. |
| **AI** | **Provider**, **API key** and **Level** from step 2. |
| **Coach** | Your **language** and **timezone** (`auto` = the timezone of Home Assistant). |
| **Users** | Under **You (the owner)** your own Home Assistant username (Settings → People → Users). Others come later (step 8). |

Leave **Telegram** empty for now. Click **Save**. The other settings can stay as they are; they're explained under [Settings](#settings), and you can also change them later in the app itself.

### Step 5: Start the app
1. Go to the **Info** tab.
2. Turn on **Start on boot**, **Watchdog** and **Show in sidebar**.
3. Click **Start**. After a few seconds the **Log** tab shows `Coach panel listening on port 8099`.

### Step 6: Meet your coach
Click **Coach** in the Home Assistant sidebar (on your phone: the menu ☰ in the Home Assistant app). Your head coach says hello and starts the **intake** right away: a short first conversation, like with a new coach. Just answer in your own words. At the end the head coach proposes your team; tap **✅ Start like this** or **✏️ Adjust**.

![The Coach panel on a computer](https://raw.githubusercontent.com/jobvdnoort/ha-coach/main/endurance_coach/images/en/chat-desktop.png)

At the top right, **⚙️ Settings** opens your own settings. The buttons above the text box are shortcuts: 🎯 Goals, 📅 My plan, 📓 Logbook, 📊 How am I doing, 📌 Fixed sessions, 👤 Profile, 👥 Staff meeting, ❓ Help.

### Step 7: Notifications on your phone (recommended)
So you know when your coach asks something (e.g. how your training went):
1. Install the **Home Assistant app** on your phone and log in to your Home Assistant.
2. In Coach, open **⚙️ Settings → Notifications** and pick your phone. Every phone logged in to the Home Assistant app is listed.
3. Tap **Send a test**: a notification should appear on your phone.
4. Scroll down and tap **Save**.

<img src="https://raw.githubusercontent.com/jobvdnoort/ha-coach/main/endurance_coach/images/en/team-notifications.png" alt="Your fixed staff, the coaches on call and your phone for notifications" width="360">

You get a notification when the coach writes while you're not in the chat. Tap it to open the chat. While you're in the chat or just wrote something, there's no notification, and during a meeting you don't get one per message.

### Step 8: A coach for your partner (optional)
Everyone in the household with their own Home Assistant account can get their own coach. See [Several users](#several-users).

### Step 9: Telegram (optional)
Want to talk to your coach in Telegram too? It's the same conversation as in Home Assistant.
1. Open Telegram and search for **@BotFather** (the real one has a blue check mark).
2. Tap **Start** and send `/newbot`.
3. BotFather asks for a **name**: anything you like, e.g. `My Coach`.
4. Then a **username**: it must end in `bot`, e.g. `jan_coach_bot`. Taken? Try another.
5. BotFather replies with your **bot token**, a long code like `7123456789:AAH4x...`. Copy it.
   - Lost it? Send `/mybots` to BotFather → choose your bot → **API Token**.
   - Keep the token secret: anyone with it can control your bot.
6. Open your new bot (BotFather links to it, or search its username) and tap **Start**. A bot can only message you after you've done this once.

   Use a new bot, not one that Home Assistant or something else already uses.
7. In Coach, open **⚙️ Settings → Telegram**, paste the **Bot token**, leave **Chat ID** at `0` and tap **Save**.
8. Send your bot a message (e.g. `hi`). It replies with **"Hi! Your chat id is 123456789"**.
9. Fill in that number under **Chat ID** and tap **Save**. From then on the bot only talks to you.

<img src="https://raw.githubusercontent.com/jobvdnoort/ha-coach/main/endurance_coach/images/en/telegram.png" alt="Telegram settings" width="360">

Something not working? Look at the **Log** tab, and at **⚙️ Settings**: it shows what's still missing. See also [Troubleshooting](#troubleshooting).

## The intake: getting to know you
On first start only the **head coach** talks to you, in a short **intake conversation** (usually 4 to 6 messages), like a first meeting with a new coach. If intervals.icu is already connected, the head coach has looked at your last 12 months and asks about what it sees. It covers:

1. **Health** (most important): the 7 standard **PAR-Q** health questions (answer "all no" or the numbers that are yes). With a "yes", a heart condition or medication that affects your heart rate (e.g. beta blockers), the coach asks whether a doctor has cleared you.
2. **Goal and sports**: what you want to achieve and by when, why it matters to you, and which sports you do (swimming, cycling, running, strength).
3. **Time**: hours per week, which days, minutes per session, and sessions that are always on the same day.
4. **Data**: what you record your training with (intervals.icu, a watch, power meter, heart-rate strap, sleep or HRV).
5. **Points of attention**: sleep, niggles and earlier injuries, nutrition (habits, allergies, stomach issues).
6. **Guidance**: how much you want: **light** (a weekly plan and little else), **normal** or **close** (more check-ins and follow-ups, a bigger team), and how direct your coach may be.

<img src="https://raw.githubusercontent.com/jobvdnoort/ha-coach/main/endurance_coach/images/en/intake.png" alt="The intake by the head coach, with the proposal for your team" width="360">

You can skip any question. The rest (your sport history, what you enjoy, work and stress, where you train) the coach asks later, one thing at a time.

**Your team.** At the end the head coach proposes your **fixed staff**, with a reason per coach, and the guidance you chose. Tap **✅ Start like this** and it's saved in your settings (like saving ⚙️ Settings yourself), or **✏️ Adjust** and say what you'd like different (a coach added or removed, more or less guidance): the head coach makes a new proposal. You can also change it yourself under ⚙️ Settings → Fixed staff. Light guidance = a morning question on Mondays and no reminders; normal = Monday and Thursday, a reminder after 3 hours; close = Monday, Wednesday and Friday, a reminder after 2 hours. You can change all of this later.

**Not connected to intervals.icu yet?** The intake can start anyway. Connect intervals.icu under ⚙️ Settings (never paste a key in the chat); once that works, the head coach reads your history.

After the intake (and once intervals.icu is connected) the whole staff reviews your **last two months against your 12-month history** and sends a **baseline assessment**: where you stand, what's going well (and should stay), what limits you, whether your goals are realistic, and your first plan. Didn't answer the team proposal? Then the staff starts the next morning anyway, with the team as it is.

**Missing something?** The coach checks your profile against these topics. What's missing, it asks later: one thing at a time, health first, in a morning check-in or when it fits in a conversation, and not more than once every few days. Want to fill it in at once? Ask the coach: "What do you still want to know about me?".

Is a PAR-Q answer "yes", do you have a heart condition or medication that affects your heart rate or blood pressure, and has no doctor cleared you yet? Then the staff keeps the intensity low and the coach advises you to see a doctor first. With beta blockers you get no heart-rate targets.

**What the coach knows about you**: `/profile` shows your profile, what comes from intervals.icu (age, height, weight, resting heart rate) and what the coach doesn't know yet. Once a week the coach also reads back what you wrote and adds lasting facts that are missing (the first time over everything you ever wrote). The morning message tells you what was added; say so when it's wrong.

`/intake` redoes the intake (you get a new profile; what was in the old one and isn't in the new one is kept and sorted out the next morning; goals, races, fixed sessions and your logbook stay). `/profile <text>` adds something later. `/team` asks the head coach for a new team proposal.

## Your team: fixed staff and coaches on call
The **head coach** is always there and doesn't depend on a sport. It guards your goals, the season plan and the training phase, the balance between your sports and between training and life, and brings in specialists. When your goal combines sports (a triathlon, duathlon…) it also takes care of race-specific work and bricks; there's no separate triathlon coach anymore.

| Coach | Field |
|---|---|
| 📊 Sports scientist (`analyst`) | load, trends, thresholds, compliance |
| 😴 Recovery coach (`recovery`) | HRV, sleep, fatigue, how you feel, niggles and injuries (physio questions), mobility |
| 🍌 Nutrition coach (`nutrition`) | daily food, fuelling during sessions, race nutrition |
| 🧠 Mental coach (`mental`) | motivation, stress, race nerves, balance with life |
| 🏊 🚴 🏃 🏋️ Swim, bike, run and strength coaches | each sport in detail |

- **Fixed staff**: the coaches you choose (or that the head coach proposed). They join **every weekly meeting**. Fewer coaches = cheaper meetings.
- **On call**: all other coaches. They don't join the weekly meeting, but the head coach brings them in when there's a concrete reason. In the chat (a cramping calf → recovery coach, a dip → mental coach, a question about swim technique → swim coach), when something new goes into your logbook (an injury or illness → recovery coach, a period of stress → mental coach), and as a **guest in the weekly meeting** (an A or B race within three weeks → nutrition coach). You first see "😴 I'm asking the recovery coach about this…", then **"Advice from the recovery coach: …"**. The whole staff sees that advice from then on.
- Costs stay low: a coach on call is asked at most once a day, and never twice for the same logbook item. `/status` shows how often this week. Don't want it? Turn off **⚙️ Settings → On call → The head coach may bring in coaches on call**.

Sports are modules: swim, bike, run and strength now; others (e.g. Hyrox) can be added later. A **form & video analyst** is coming: send a photo or video in Telegram (your squat, swim stroke, bike position) and for now the coach asks you to describe it in words.

## How it works, week by week

![A week with your coaching staff](https://raw.githubusercontent.com/jobvdnoort/ha-coach/main/endurance_coach/images/en/week.png)

- **After every training** the coach gets in touch ("I see you've done your easy run!"), gives its view on the session and asks what it wants to know: how it went, and when it matters what you ate and drank or whether anything hurts. Just answer in your own words. Your answer goes to the team and is saved with the activity in intervals.icu (under "— Coach log —"), with the coach's view on the session and, after a key session, the comparison with an earlier one. The coach also looks at the blocks of the session (the intervals intervals.icu found or your watch recorded: pace, heart rate, power per block) and holds them against the planned targets, so you don't have to report your splits. The coaches see these blocks, with the planned workout, for the sessions of the last week too: just ask "how did my training go?" and the coach looks at the data itself.
- **Morning check-in**: on the set days the head coach starts a short conversation ("how do the legs feel after Sunday?"). Everything you share (bad sleep, a busy week, a niggle) reaches the whole team. When you've already talked with the coach that day, it isn't sent: you've had your contact, and the coach doesn't ask again what you just told. You get one message per morning: on these days with the question in it, at the *Morning check-in time*.
- **Evening check**: in the evening the coach looks whether today's sessions were done. If not, it asks if everything is OK. Say e.g. "move it to tomorrow" and it makes an adjusted plan for you.
- **Reminder**: no answer to a check-in? The coach asks once more a few hours later. Never at night.
- **Weekly meeting**: after your long session on a meeting day the fixed staff meets (plus a coach on call as a guest when there's a reason). No long session? Then on the last meeting day at the meeting time. You get a review and a plan for next week.
- **Mid-week**: `/meeting` while your plan still runs is a check by the head coach: how is your week going, the plan stays, at most one proposed change.
- **Follow-up questions**: when the head coach misses something it needs (how your calf feels after today's run), it may ask you later that day or the next morning. Never at night, at most one open question, and not in the middle of a check-in. Before asking, the coach looks at what you said since: if your check-in after the session already answered it, the question isn't asked; if something is still open, it asks only that. A question for the next morning is part of that morning's message, not a message of its own.
- **Going through the plan**: the coach shows the sessions one at a time. Say "ok" (or tap ✅ OK) and the session goes straight into your intervals.icu calendar, as a structured workout for your watch. Ask a question or say what you'd like different ("10 minutes shorter", "can this be on Thursday?") and you get an adjusted version. "The rest is fine too" puts the remaining sessions in at once. Nothing goes on or comes off your calendar without your approval: an approved session only replaces the earlier version of that same session (same day, same sport). If sessions from your previous plan are left over, the coach asks whether to keep them. `/restore` (or just "put my sessions back") puts back what the coach replaced.
- **Several messages in a row**: the coach answers one message at a time. What you send while it's still answering is answered together afterwards, in one reply.
- **Changing a plan**: always possible, also when it's already in your calendar. Just say it ("no Wednesday this week"), use `/change <what>`, or tap **✏️ Change this plan**. On approval the old sessions from today on are replaced; past days stay.
- **Planning a later week**: say "plan next week", "the week after" or "plan 14 to 20 December" (up to two weeks in one go, at most eight weeks ahead). The staff makes a separate plan for those days, with approve buttons; your current week stays as it is.
- **Planning several weeks at once** (up to five): say "plan the coming four weeks", tap **🗓️ Plan the next 4 weeks** in the Sunday message, or use `/meeting 4`. The head coach first outlines the whole block, looking at your races and goals: what comes first, which weeks build, where a lighter week or a taper belongs, and how holidays, parties, trips and busy days fit (it asks you once for your agenda in those weeks, unless you already told it). Then every week is written out from that outline. You get the review, the outline per week and one overview with all sessions per week; tap a number to leave a session out and write the rest to your calendar in one go. Afterwards you can **move days yourself in intervals.icu**: the coach follows a session that moved to another day. During the block the staff doesn't plan again at the weekend: on the last meeting day the head coach looks back at your week and at whether the next one still fits (your plan stays unless you agree to a change).
- **No plan yet?** On the morning of the last meeting day (Sunday by default) the coach offers to plan the coming week right away, so you can also say what to take into account. Without a long session the meeting starts that evening at the meeting time. Is there still no plan for this week on Monday morning (or is it waiting for your approval), the coach gets in touch.
- **Race day**: on the morning of a race you get the plan for the day instead of "plan the coming week?": meals and snack with times, warm-up, pacing for your goal and afterwards, built around the start time. The coach only asks for the start time when it isn't in the race data or in what you told lately, and asks it once. The coming week is planned in the evening, at least three hours after the start, not right after your race.

<img src="https://raw.githubusercontent.com/jobvdnoort/ha-coach/main/endurance_coach/images/en/plan.png" alt="Going through next week's plan, session by session" width="360">

### The coach plans
With **Plan review** on *the coach plans* (the default for a new installation) you don't approve sessions. The coach owns the plan; you say what doesn't fit.

- **The road to your goal** (`/season`): from today to your next A race (else a B race, a goal with a date, or twelve weeks), in phases with a focus, the load, the key sessions and a milestone per phase. The start of each phase is a note in your intervals.icu calendar. A new race or goal, or progress that differs a lot from what was expected? Then the coach works the road out again and tells you.
- **Always about two weeks or more of written-out sessions ahead.** The staff writes them out in blocks of four weeks, from that road, and puts them straight in your calendar. What comes after a race is planned once you've run it. Earlier sessions of the coach for the same days go out (`/restore` puts them back); what you put in the calendar yourself, your fixed sessions and what's already done stay.
- **Your intervals.icu calendar is the plan.** For the coming two weeks the coach reads it again every time you talk, so it goes by the day a session is really on. A change you ask for, also while answering about your training, is made there right away. Sessions you put in yourself are moved or taken out only when you ask for it. Missed a session? Say "I want to do yesterday's run today" and it moves (up to seven days back).
- **Something can't be done or should be different?** Just say it ("Friday doesn't work", "a bit shorter"). The coach changes only those sessions in your calendar and lists what changed, with an **↩️ Undo** button.
- **Ill, injured or away?** Tell the coach. An illness goes into your calendar as a sick period that grows until you're better; sessions that don't go ahead come out. When you're better the coach builds up again step by step. When nobody has said anything about the illness for a week, the period stops growing.
- **The coach keeps watch**: every weekend it holds your week and your progress (pace, weight, recovery) against the road to your goal and adjusts what's ahead. In the morning it also looks when there's a reason: still ill, two missed sessions in a week, or two days in a row with a clearly higher resting heart rate and lower HRV.

Were you already coached before 1.6? Then nothing changes until you say so: the coach asks once in a morning message whether it may plan from now on. You can also choose it under ⚙️ Settings → Plan review. With *session by session* or *all at once* everything above about approving still applies.

### After an update
When a new version brings something you'll notice, the coach tells you once what it can do now: right after the update, or in the next morning message when it's night or you're in the middle of something. On a race day it waits.

### Safety limits
Every plan is held against fixed rules before it goes into your calendar. They're calculated from what you really did, not made up by the AI:

| | The most the coach may plan |
|---|---|
| A week (swim, bike and run together) | 10% more than your biggest of the last four weeks, and 30% more than their average. Up to 4 hours a week is always allowed |
| Running in a week | 15% more than your biggest of the last four weeks, and 35% more than their average. Up to 2 hours is always allowed |
| The longest run / ride / swim | 15% / 25% / 25% longer than your longest of the last six weeks (or 15 / 30 / 15 minutes more, if that's longer) |
| Hard sessions | three a week and never two days in a row (swimming not counted) |
| Lighter week | after at most four weeks, when you train more than 4 hours a week |
| After an illness | nothing hard and at most 60 minutes for three to seven days, as long as you were ill |
| Heart condition or heart medication without a doctor's OK | nothing hard |

A plan that goes over gets back to the head coach once. What's still too much is made shorter or easier, and you read what and why under 🛡️. Your own sessions and fixed sessions count, but aren't changed. **Asked for it yourself?** Then the coach does it, and warns you. When part of your training comes from Strava (which other apps can't read), the coach can't judge growth: then only the rules for hard days, illness and the outer limits per session apply.

### Threshold tests
Zones and targets are only right when your threshold is. Every six to eight weeks the coach plans a test for a sport you train at least once a week: 20 minutes as hard as you can hold evenly (running or cycling with a power meter), or 400 and 200 metres (swimming). Not around a race, and not when you're injured or just ill; a race of that sport counts as a test.

Afterwards the coach reads the result and tells you how it compares. **✅ Yes, change it** puts the new threshold in intervals.icu, and sessions ahead are adjusted to it. Not a good day? **Leave it**. Had to stop early? Just say so in the check-in: the coach weighs what you did and what you told, knowing that the test wasn't complete, and uses that for the coming sessions. Your threshold stays as it is, and a new test can follow soon. Can't the coach tell from the data or from your words how it went, then it asks for your average (e.g. `4:45` or `245 watt`). If intervals.icu doesn't accept the new value, the coach tells you where to fill it in.

### What you put in intervals.icu yourself
The coach looks at your intervals.icu calendar and notes as often as it checks for new activities (default every 25 minutes; not at night, and in the morning it's part of the morning message).

| You do this in intervals.icu | The coach |
|---|---|
| Add a race (A, B or C) | puts it in your goals, asks what you want to achieve and works out the road to it. Moved: it moves along. Removed: it asks whether the race is off. |
| Mark a holiday, sick or injured period | puts it in your logbook with its dates and adjusts the sessions. Remove it or let it end, and it's closed. |
| Add your own session | leaves it alone and plans around it. |
| Move or delete a session of the coach | follows you and fits the rest around it. |
| Write a note in the calendar, a comment with a day (wellness) or notes with an activity | reads it: what matters goes to the logbook, the team notes or your goals. |

Adjusting sessions by itself happens when *Plan review* is on *the coach plans*; otherwise the coach sees it and takes it into account in the next plan. Activities that intervals.icu gets from Strava can't be read by other apps, so the coach doesn't see those.

**Progress on your goals** is measured every week. `/goals` shows 🚀 ahead of, ✅ on or 🐢 behind schedule for goals with a target number and a date (weight, FTP, resting heart rate).

### Fixed, flexible and optional sessions
Tell the coach your weekly template in the intake or later with `/profile`, for example:

```
Mon or Tue: 1 session (flexible)
Wed or Thu: 1 session (flexible)
Fri: run with colleagues (fixed)
Sat or Sun: long run
Weekend: easy run, only if the load allows it (optional)
```

- **Fixed** never changes. Set it with `/fixed`, e.g. `/fixed Friday social run with colleagues, 35 min at 6:15/km`. It's in every plan (marked 📌) and the staff plans around it. `/fixed` lists them, `/fixed remove 1` removes one. To change one, just say it ("the Friday lunch run is 6:00–6:30/km") or use `/fixed` again: it's saved and the sessions already in your calendar are updated from today on. A fixed session that's already in your calendar stays there once: changing the plan doesn't add it again, and it's never offered for removal.
- **Flexible** shows in the plan as e.g. *Mon 30 Nov – Tue 01 Dec 🔀* and goes on your calendar on the first day. Not done? At the **morning time** the coach moves it to the next day and tells you.
- **Optional** is marked *❔ optional* with a condition. That morning the recovery coach looks at your form, HRV, sleep and recent sessions and sends ✅ go or ⏸️ skip.

### Paces
For run plans the coaches choose paces from what you actually run: all your runs of the last 3 weeks (pace, RPE, feel, your check-ins) and your pace zones from intervals.icu. How workout steps are set (pace, power or heart rate, as a zone or a range) you choose per sport under **Training targets**.

### Preferences
What you tell the coach as a lasting preference ("no heart-rate advice", "always pace", "my easy runs are around 6:00/km") is saved in your profile and overrides the coaches' defaults. `/profile` shows what's saved.

## Goals
Not everyone trains for a race. A goal can be a race, but also losing weight, getting fitter, a faster 5 km, a lower resting heart rate or training three times a week.

- Tell the coach in a normal message ("I want to lose 5 kg before summer"), in the intake, or with `/goals <goal>`.
- **SMART**: goals that aren't races are checked: **S**pecific (what exactly), **M**easurable (a measure with a start and target value), **A**cceptable (fits your life and you agree), **R**ealistic (achievable with your time, level and numbers, e.g. losing 0.5–1% of your body weight per week) and **T**ime-bound (a start and end date). Is a goal not SMART yet ("get fitter"), the coach makes a proposal ("run 5 km without stopping in under 30 minutes by 1 March, measured with a 5 km test") with three buttons: **✅ Take this proposal**, **✏️ I'll adjust it** or **Keep my goal**.
- **Start measurement**: for a new goal the coach records where you start, with your numbers from intervals.icu: weight, resting heart rate, HRV, fitness (CTL), FTP, threshold paces, hours and sessions per week (whatever is relevant and available). Is something not in intervals.icu (e.g. your weight), it asks.
- **Start test**: for fitness and performance goals the coach proposes a simple test (e.g. 5 km at a hard, even effort) and plans it. After 6–8 weeks it's repeated.
- Tell the coach new measurements anytime ("I weighed 82.5 this morning"); they're saved with the goal.
- `/goals` (or 🎯 Goals in the sidebar) shows each goal with start → now and your measurements. `/goals done 2` marks goal 2 as reached, `/goals remove 2` removes it.

### Races
Races go into your intervals.icu calendar by themselves, on their date, as real race events (A = main goal, B = important, C = training race), also races months ahead. Goals with a target date get a 🎯 note on that date (not when a race on that day already carries it). Removing a goal also takes its note off the calendar.
- `/races` shows your races and how many days to go.
- `/races Bruggenloop 15 km on 13 December, goal 1:15, main goal` adds or changes one; `/races remove 2` removes one (also from the calendar if the bot put it there).
- A race that's already in intervals.icu is linked, not duplicated.
- Name a known event ("the Enschede marathon") and the coach suggests when it's usually held and asks which distance, if there are several. It's saved once you've confirmed the date and distance. The coach doesn't look it up online, so check the date on the event's website.

## Logbook (kept for years)
What matters over a longer time goes into your **logbook** and stays there, for years:
- **Injuries and illness**, **wellbeing** (a period of bad sleep or stress), **absences** (holiday, a busy week, with an end date) and **life events**: *active* while they're going on. Every coach sees them, the plan adapts (less load with an injury, no sessions during a holiday) and the coach asks after a few days how it's going. When it's over it moves to the history, so the coach recognises a niggle that comes back.
- **Life-changing events** ⭐: the death of someone close, the birth of a child, a broken bone, surgery, a serious diagnosis, a move. The coach marks these itself and always remembers them, also years after they're over; a cold or a busy week drops out of the coach's view after a while (it stays in your logbook). Something that turns out to be serious later (a niggle that is a stress fracture) gets the ⭐ then.
- **Lessons**: what works for you and what doesn't, e.g. "two gels per hour on long rides work well" or "knee pain after more than 3 hard weeks". They always stay in view.

The coach fills the logbook from your conversations, morning check-ins and check-ins after training; you then get a short "📓 In your logbook: …". Only what you say in your newest message is logged, so something from earlier in the conversation isn't logged twice. The first time, it starts it with what it already knew (your check-ins of the last year, notes and profile). `/log` (or 📓 Logbook in the sidebar) shows it, with a **✅ Resolved** button per active item. Add something yourself: `/log holiday 20 to 27 July`.

## Profile: always up to date
The coach keeps your profile current instead of only adding to it. A note from the chat goes under the right heading; when you correct something ("I don't travel a lot, just a night in a hotel now and then") the old line is replaced; and what is over (an illness that's resolved in your logbook, a request that's done) goes. About once a week, and whenever something in your logbook is resolved, the coach reads the whole profile again, and when a line may be outdated it asks you about it in a morning check-in. **Nothing is lost**: every earlier version of your profile is kept.

## Training diary and reflection moments
Next to the logbook (what plays over a longer time) the coach keeps a **training diary**: a concrete record of what went well and what less, kept for years, so you can look back on plans, blocks and goals later.
- **Every week** (before the weekly meeting, or on Monday when there was none): planned against done, ✅ what went well, ⚠️ what went less well, 📝 notes. Concrete, with sessions, paces and what you said; not a vague summary.
- **🔁 The same kind of session again**: after a key session (intervals, tempo, a long session, a test) the coach looks for one of the same kind from at least about three weeks ago and compares the values: pace or power per block, heart rate at that pace, how even it was, RPE, feel and circumstances. You hear the main point in the check-in; the comparison goes into the diary.
- **🪞 Reflection moments**, not right away but when it makes sense: a debrief a day or two after a race (and a look back at the build-up), after a goal's date or when you mark it reached, when you've missed several sessions (to find the reason together, not as a reproach), when an injury or illness is over, and about every four weeks a look back at the block. At most one every few days, and none in the last week before an A or B race. Your answer is added to the same diary entry; lasting lessons go into your logbook.
- `/diary` (or `/dagboek`, or 📔 Diary in the sidebar) shows the latest entries; `/diary <what>` adds something yourself.

## Several users
Everyone in the household with their own Home Assistant account can get their own coach, e.g. your partner. Everyone has their own conversation, their own data (profile, goals, logbook, plans) and settings, and only sees their own. They don't need to be an administrator.

**As the owner:**
1. Open the app's **Configuration** tab, group **Users**.
2. Check that **You (the owner)** is your own username.
3. Under **Other users**, add your partner's Home Assistant username (Settings → People → Users → open the person: **Username**).
4. **Share the AI key**: on = the others use your AI key (the costs are on your account); they can also enter their own key. Off = they must use their own key.
5. Click **Save** and restart the app (**Info** tab → **Restart**).

**Your partner:**
1. Needs their own **intervals.icu** account and key (step 1).
2. Opens **Coach** in the sidebar. With a shared AI key the head coach starts the intake right away in the chat. Without one, the settings open first with a welcome.
3. Under **⚙️ Settings**: pastes the intervals.icu **API key**, taps **Test connection**, chooses the AI key (shared or their own), language and a phone for notifications, and taps **Save**. The fixed staff follows from the head coach's proposal after the intake.
4. Once intervals.icu is connected, the staff makes the first assessment and plan.

<img src="https://raw.githubusercontent.com/jobvdnoort/ha-coach/main/endurance_coach/images/en/setup.png" alt="A new user's first-time setup" width="360">

Someone who isn't on the list sees that they don't have a coach yet:

<img src="https://raw.githubusercontent.com/jobvdnoort/ha-coach/main/endurance_coach/images/en/no-access.png" alt="Someone without a coach" width="360">

Take someone off the list and their coach stops, but their data is kept (in `/data/athletes/`) in case you add them again.

## Settings
Every setting also has a short explanation on the Configuration tab itself. Everything except **AI** and **Users** can also be changed in the app: **⚙️ Settings**.

| Group | Setting | Meaning |
|---|---|---|
| **intervals.icu** (required) | API key, Athlete ID | From intervals.icu → Settings → Developer Settings. Athlete ID `0` = the owner of the key. |
| | Write notes to intervals.icu | Save your check-in answers in the activity description. |
| **AI** (required) | Provider, API key | `anthropic`, `openai`, `gemini` or `mistral`. |
| | Level | `recommended`, `most capable`, `cheaper` or `cheapest`; see step 2 for the model per provider. |
| | Own model | Optional: a model ID of the provider instead of the level. |
| **Telegram** (optional) | Bot token, Chat ID | See step 9. Empty = only through Home Assistant. |
| **Coach** | Language | English, Nederlands, Deutsch, Français, Español or Italiano. The coaches write in it; in Dutch the buttons, calendar notes and dates are Dutch too. |
| | Timezone | `auto` = the timezone of Home Assistant. |
| **Fixed staff** (`team`) | | The coaches in every weekly meeting: `analyst` (sports scientist), `recovery`, `nutrition`, `swim`, `bike`, `run`, `strength` (strength & mobility), `mental`. The head coach is always there. Fewer coaches = cheaper meetings. (`triathlon` is still accepted from older versions, but no longer used: the head coach does that now.) |
| **Coaches on call** (`on_demand`) | | On (default): the head coach may bring in the other coaches when there's a reason. Off: only the fixed staff. |
| **Meeting days** | | On these days the staff meets right after your long session (default Sat and Sun). |
| **Morning check-in days** | | Mornings on which the head coach asks how you're doing (default Mon and Thu). Empty = off. |
| **Planning** | Meeting time without a long session | No long session came in? Then the meeting starts on the last meeting day at this time (default 19:00). |
| | Long session (minutes) | `0` (default) = automatic: 80% of your usual longest session per week over the last 8 weeks. Or a fixed number of minutes. |
| | Morning time | The time of the one morning message: changes, moved sessions and the advice for optional ones (default 08:00). |
| | Morning check-in time | On the morning check-in days that same message comes at this time, with the question in it (default 08:00). From 12:00 on it's a separate question later in the day. |
| | Evening check | When the coach checks whether today's sessions were done (default 21:30). Empty = off. |
| | Reminder after (hours) | After this many hours without an answer the coach asks once more (default 3; never between 22:00 and 08:00). `0` = off. |
| | Plan review | `the coach plans` (default): straight into your calendar, you say what doesn't fit. `session by session`: the sessions one at a time. `all at once`: the whole plan with tick boxes. |
| | Check for new activities every (minutes) | Default 25. |
| **Training targets** | Swim, Bike, Run | How workout steps are set: pace (swim per 100 m, run per km), power (bike, % of FTP) or heart rate, as a **zone** (e.g. `Z2 Pace`) or a **range** (e.g. `4:45-5:00/km Pace`). Defaults: swim pace zone, bike power range, run pace range. |
| | Heart-rate advice | Off = no heart-rate targets, caps or advice. The coaches still use heart rate and HRV quietly as a sign of fatigue or illness. |
| **No check-in for** | | Activity types without a check-in (e.g. `Walk`). |
| **Notifications in the Home Assistant app** | Notify service | E.g. `mobile_app_pixel_8`. Easier to pick under ⚙️ Settings in the panel. |
| **Users** | You, Other users, Share the AI key | See *Several users*. |

## Commands
Commands work in the sidebar (the buttons above the text box, or type them) and in Telegram (tap **/** or the menu button for the list with explanations).

| Command | What it does |
|---|---|
| `/season` | The road to your goal, in phases; `/season new` works it out again. |
| `/plan` | Show the current plan. |
| `/change <what>` | Change the plan, e.g. `/change easy runs a bit faster`. |
| `/goals` | Your goals and progress; `/goals <goal>` adds one. |
| `/log` | Your logbook; `/log <what>` adds something. |
| `/diary` | Your training diary; `/diary <what>` adds something. |
| `/races` | Your races; `/races <description>` adds or changes one. |
| `/fixed` | Your fixed weekly sessions; `/fixed <description>` adds one. |
| `/status` | Fitness, fatigue, form and this week's volume. |
| `/profile` | What the coach knows about you and what it doesn't know yet; `/profile <text>` adds something. |
| `/meeting` | Hold the weekly meeting now (review + new plan). While your plan still has a few days to go (mid-week) it's a **check**: the head coach looks at how your week is going, your plan stays and at most you get a proposed change (✅ Change it / 👍 Keep it as it is). `/meeting new` makes a new plan anyway. `/meeting 4` plans the next four weeks at once (2 to 5 works too). |
| `/checkin` | Check in on your latest training again. |
| `/skip` | Skip the open check-in. |
| `/team` | The head coach proposes your fixed staff, with ✅ Start like this / ✏️ Adjust. |
| `/intake` | Redo the intake. |
| `/help` | A short explanation of everything. |

Any other message goes to the head coach. While a check-in is open, your next message counts as the answer; use `/skip` to talk about something else.

## Updates and your data
- Everything (profile, goals, logbook, plans, check-ins, the conversation) is stored in the app's data folder and included in Home Assistant **backups**. Other users' data is in a folder per person (`/data/athletes/`).
- An **update** keeps your data and settings. When the layout of the settings changes, the app converts them by itself on the first start. To be safe, make a backup before an update.
- From **1.2/1.3**: your coaches become your fixed staff, exactly as they were (without the triathlon coach, whose work the head coach took over). If you were already coached you get no new intake; `/team` gives a proposal if you'd like one.
- From **1.4**: nothing is converted; the training diary is a new table next to your data, and every earlier version of your profile is kept. On the first start your races and goals with a date go into your intervals.icu calendar (races you already added there yourself are linked, not doubled).
- **Uninstalling the app** also deletes your data. When you reinstall, restore a backup.

## Privacy and safety
- Your data is stored locally in Home Assistant. For every question to the coach, the app sends the data it needs to the **AI provider** you chose: your training data and wellness from intervals.icu, your profile (including health information), your goals, your logbook and your messages. Read your provider's privacy policy.
- Photos and videos you send in Telegram aren't downloaded or kept (the form & video analyst isn't there yet).
- Telegram messages go through Telegram's servers. The chat in Home Assistant goes through your own Home Assistant (and through the cloud if you use one for remote access, e.g. Nabu Casa).
- The coach is **not a doctor** and gives no medical advice. With pain, illness or doubt: see a doctor or physiotherapist.

## Troubleshooting
- **The app doesn't start or stops right away**: look at the **Log** tab.
- **Security rating**: the app has its own AppArmor profile (rating 8). For now it only logs what it would block (in the host's log, with `profile=endurance_coach`), so it can't stop the app.
- **The panel asks for settings**: fill in an AI key under ⚙️ Settings if it isn't shared. **"Connect intervals.icu"**: the head coach can talk already, but needs your intervals.icu key (⚙️ Settings) for everything with your training.
- **"You don't have a coach yet"**: the administrator has to add your username under Configuration → Users → Other users.
- **After the update the wrong person sees the existing conversation**: fill in your own username under Configuration → Users → You (the owner) and restart the app.
- **"API key was rejected"**: the intervals.icu or AI provider key is wrong, or there's no credit.
- **The Telegram bot doesn't answer**: is the app started? What does ⚙️ Settings → Telegram say? Is the Chat ID right? Does another app or computer use the same bot token? That only works in one place at a time.
- **No check-in after a training**: activities that reach intervals.icu only through Strava aren't available via its API. Connect your watch to intervals.icu directly. On first start the bot skips existing activities and only checks in on new ones.
- **"… returned an empty answer"**: the AI provider (Mistral in particular) sometimes sends back nothing. The coach already tried again by itself; send your message once more.
- **A session twice in your calendar**: since 1.3.2 the coach removes a doubled fixed session by itself (only ones it put there). Anything else: remove one by hand in intervals.icu; the coach notices.
- **Settings gone**: settings in ⚙️ Settings are only kept after **Save**. The panel shows "Not saved yet" and warns when you leave without saving.
- **Workouts look odd on your watch**: after the first plan, check one workout in intervals.icu.
- **Coach not in the sidebar**: turn on **Show in sidebar** on the Info tab.
