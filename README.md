# Endurance Coach – Home Assistant app repository

🇳🇱 **Nederlands?** Lees de [Nederlandse versie](endurance_coach/README.nl.md) en de [Nederlandse handleiding](endurance_coach/DOCS.nl.md).

An AI coaching staff for swim, bike, run and strength in Home Assistant, optionally in Telegram too, working from your intervals.icu data. A head coach (who doesn't depend on a sport) with a fixed staff for the weekly meeting and coaches on call (sports scientist, recovery, nutrition, mental, and a coach per sport).

<img src="endurance_coach/images/en/chat.png" alt="Your coach in Home Assistant" width="360">

- A short intake by the head coach, a proposal for your team, and a baseline assessment of your last 2 months and 12-month history
- Coaches on call: the head coach brings in a specialist when there's a reason (a niggle, a dip, a race coming up)
- A check-in after every training: how it went, food and drink, niggles
- A weekend staff meeting with a review and a proposed plan for next week
- The coach plans up to your goal, puts the sessions in your intervals.icu calendar and adjusts them; or choose to approve each session first
- Notifications through the Home Assistant app when your coach asks something
- Several people in a household can each have their own coach, with their own conversation and settings

## Install

[![Add the repository to your Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fjobvdnoort%2Fha-coach)

1. Click the button above, or in Home Assistant go to **Settings → Apps** (older versions: **Add-ons**) **→ App store → ⋮ → Repositories** and add `https://github.com/jobvdnoort/ha-coach`.
2. Install **Endurance Coach** and follow the step-by-step guide on its Documentation tab (also in [endurance_coach/DOCS.md](endurance_coach/DOCS.md)).

## Screenshots

The screenshots in the documentation come from the real app with example data: `tools/screenshots/` (see the comments in `demo_server.py` and `shoot.js`).
