# Endurance Coach

🇳🇱 **Nederlands?** Lees de [Nederlandse versie op GitHub](https://github.com/jobvdnoort/ha-coach/blob/main/endurance_coach/README.nl.md).

**Your own AI coaching staff for swimming, cycling, running and strength.** A head coach and a team of specialists follow your training in intervals.icu, ask after every session how it went, meet once a week and plan your next week with you. Right in Home Assistant, and in Telegram if you like.

<img src="https://raw.githubusercontent.com/jobvdnoort/ha-coach/main/endurance_coach/images/en/chat.png" alt="Your coach in Home Assistant" width="360">

## What it does

- **Check-in after every training.** As soon as a session lands in intervals.icu, the coach asks how it went, what you ate and drank and whether anything hurts. Your answer is saved with the activity. The coach looks at your intervals block by block, not only at the average.
- **A weekly staff meeting.** After your long session the team reviews your week: load, form, recovery, nutrition and each sport. You get a short review and a plan for the next week.
- **The coach plans, you steer.** The coach makes the road to your goal and puts the sessions in your intervals.icu calendar, weeks ahead, as structured workouts for your watch. When you're ill, busy, or ahead or behind, the coach adjusts them; when something doesn't fit, you just say so. Would you rather approve each session first? That's a setting.
- **Sees what you do yourself.** Put a race, holiday, own session or note in your intervals.icu calendar, or write something with an activity: the coach picks it up and plans with it.
- **Safe build-up, by fixed rules.** Every plan is held against what you really did: weeks and long sessions grow in steps, no hard days in a row, a lighter week in time. Every six to eight weeks a test shows how much you gained and keeps your zones right.
- **A conversation, not a form.** Morning check-ins, an evening check when a session is missing, one reminder when you didn't answer. What you share (sleep, stress, a niggle) reaches the whole team.
- **Starts with a short intake by the head coach.** Health first (with the standard PAR-Q questions), then your goal and sports, your time, your data, points of attention (sleep, injuries, nutrition) and how much guidance you want. Then the head coach proposes your team. What's still missing, the coach asks later.
- **Your goals, not just races.** Losing weight, getting fitter, a faster 5 km: the coach makes the goal SMART, records where you start and shows your progress.
- **A logbook that lasts for years.** Injuries, illness, holidays and what works for your fuelling: every coach remembers, and plans around it.
- **Built around your life.** Fixed sessions (the Friday social run), flexible sessions that move with your week, optional sessions with advice based on HRV and sleep, and your races as A, B or C goals.
- **In Home Assistant, and in Telegram if you like.** Open **Coach** in the Home Assistant sidebar (also in the app on your phone), with a notification when the coach asks something. If you use Telegram too, it's the same conversation.
- **For the whole household.** Everyone with their own Home Assistant account can get their own coach, e.g. your partner. Everyone has their own conversation and settings, and only sees their own.

![A week with your coaching staff](https://raw.githubusercontent.com/jobvdnoort/ha-coach/main/endurance_coach/images/en/week.png)

## Rather decide per session?

With *Plan review* on *session by session* nothing goes into your calendar without your OK. The coach goes through next week's plan with you, session by session. Tap **✅ OK** and it's in your intervals.icu calendar as a structured workout for your watch, or just say what you'd like different.

<img src="https://raw.githubusercontent.com/jobvdnoort/ha-coach/main/endurance_coach/images/en/plan.png" alt="Going through next week's plan" width="360">

## Your team

The **head coach** is always there and doesn't depend on a sport: guards your goals, the season plan and the balance between your sports and your life, and brings in specialists. After the intake the head coach proposes your team; you decide.

- **Fixed staff**: these coaches join every weekly meeting.
- **On call**: the other coaches. The head coach brings them in only when there's a reason: a cramping calf → recovery coach, a dip → mental coach, a race coming up → nutrition coach. You get their advice right away, and it only costs something when it's needed.

| | |
|---|---|
| 📊 Sports scientist | load, trends, thresholds |
| 😴 Recovery coach | HRV, sleep, resting heart rate, how you feel, niggles and injuries |
| 🍌 Nutrition coach | food and drink before, during and after sessions |
| 🧠 Mental coach | motivation, stress, race nerves |
| 🏊 🚴 🏃 🏋️ Swim, bike, run and strength coaches | each sport in detail |

Sports are modules: swim, bike, run and strength now, more later. A form & video analyst (for a photo or video of your squat, swim stroke or bike position) is coming.

Choose your fixed staff, days, times and notifications yourself under **⚙️ Settings** in the app:

<img src="https://raw.githubusercontent.com/jobvdnoort/ha-coach/main/endurance_coach/images/en/team-notifications.png" alt="Settings: fixed staff and coaches on call" width="360">

## What you need

- **Home Assistant OS** or a **Supervised** installation
- An **intervals.icu** account that your watch syncs to (free)
- An **AI key** from Anthropic (Claude), OpenAI (GPT), Google (Gemini) or Mistral: from about €2 to €25 a month, depending on the provider, the level and how much you chat
- Recommended: the **Home Assistant app** on your phone, for notifications
- Optional: **Telegram**, if you'd like to talk to your coach there too

## Get started

[![Add the repository to your Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fjobvdnoort%2Fha-coach)

The **Documentation** tab takes you through the installation step by step (about 15 minutes). The coach is not a doctor: with pain or doubt, see a doctor or physiotherapist.
