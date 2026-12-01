# Endurance Coach

🇳🇱 **Nederlands?** Lees de [Nederlandse versie op GitHub](https://github.com/jobvdnoort/ha-coach/blob/main/endurance_coach/README.nl.md).

**Your own AI coaching staff for swimming, cycling and running.** A head coach and a team of specialists follow your training in intervals.icu, ask after every session how it went, meet once a week and plan your next week with you. Right in Home Assistant, and in Telegram if you like.

<img src="https://raw.githubusercontent.com/jobvdnoort/ha-coach/main/endurance_coach/images/en/chat.png" alt="Your coach in Home Assistant" width="360">

## What it does

- **Check-in after every training.** As soon as a session lands in intervals.icu, the coach asks how it went, what you ate and drank and whether anything hurts. Your answer is saved with the activity.
- **A weekly staff meeting.** After your long session the team reviews your week: load, form, recovery, nutrition and each sport. You get a short review and a plan for the next week.
- **You decide.** The coach goes through the plan with you session by session. Agree, ask for a change ("10 minutes shorter", "can this be on Thursday?") or skip it. Only what you approve goes into your intervals.icu calendar, as structured workouts for your watch.
- **A conversation, not a form.** Morning check-ins, an evening check when a session is missing, one reminder when you didn't answer. What you share (sleep, stress, a niggle) reaches the whole team.
- **Starts with a proper intake.** Health first (with the standard PAR-Q questions), then goals and motivation, experience, lifestyle and what's practical. What's still missing, the coach asks later.
- **Your goals, not just races.** Losing weight, getting fitter, a faster 5 km: the coach makes the goal SMART, records where you start and shows your progress.
- **A logbook that lasts for years.** Injuries, illness, holidays and what works for your fuelling: every coach remembers, and plans around it.
- **Built around your life.** Fixed sessions (the Friday social run), flexible sessions that move with your week, optional sessions with advice based on HRV and sleep, and your races as A, B or C goals.
- **In Home Assistant, and in Telegram if you like.** Open **Coach** in the Home Assistant sidebar (also in the app on your phone), with a notification when the coach asks something. If you use Telegram too, it's the same conversation.
- **For the whole household.** Everyone with their own Home Assistant account can get their own coach, e.g. your partner. Everyone has their own conversation and settings, and only sees their own.

![A week with your coaching staff](https://raw.githubusercontent.com/jobvdnoort/ha-coach/main/endurance_coach/images/en/week.png)

## You decide what goes in your calendar

The coach goes through next week's plan with you, session by session. Tap **✅ OK** and it's in your intervals.icu calendar as a structured workout for your watch, or just say what you'd like different.

<img src="https://raw.githubusercontent.com/jobvdnoort/ha-coach/main/endurance_coach/images/en/plan.png" alt="Going through next week's plan" width="360">

## Your team

The head coach is always there. You choose the rest:

| | |
|---|---|
| 📊 Sports scientist | load, trends, thresholds |
| 😴 Recovery coach | HRV, sleep, resting heart rate, how you feel |
| 🍌 Nutrition coach | food and drink before, during and after sessions |
| 🏊 🚴 🏃 Swim, bike and run coaches | each sport in detail |
| 🏅 Triathlon coach | the whole picture towards your race |
| 🏋️ Strength & mobility coach | short strength and mobility routines |
| 🧠 Mental coach | motivation, stress, race nerves |

Choose your coaches, days, times and notifications yourself under **⚙️ Settings** in the app:

<img src="https://raw.githubusercontent.com/jobvdnoort/ha-coach/main/endurance_coach/images/en/team-notifications.png" alt="Settings: your team and notifications" width="360">

## What you need

- **Home Assistant OS** or a **Supervised** installation
- An **intervals.icu** account that your watch syncs to (free)
- An **AI key** from Anthropic (Claude), OpenAI (GPT), Google (Gemini) or Mistral: roughly €1–10 a month depending on the provider
- Recommended: the **Home Assistant app** on your phone, for notifications
- Optional: **Telegram**, if you'd like to talk to your coach there too

## Get started

[![Add the repository to your Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fjobvdnoort%2Fha-coach)

The **Documentation** tab takes you through the installation step by step (about 15 minutes). The coach is not a doctor: with pain or doubt, see a doctor or physiotherapist.
