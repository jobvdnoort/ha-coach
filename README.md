# Endurance Coach – Home Assistant app repository

🇳🇱 **Nederlands?** Lees de [Nederlandse versie](endurance_coach/README.nl.md) en de [Nederlandse handleiding](endurance_coach/DOCS.nl.md).

An AI triathlon coaching staff in Home Assistant, optionally in Telegram too (head coach, sports scientist, recovery, nutrition, swim, bike, run, triathlon, strength and mental coaches), working from your intervals.icu data.

<img src="endurance_coach/images/en/chat.png" alt="Your coach in Home Assistant" width="360">

- Intake conversation and baseline assessment of your last 2 months and 12-month history
- A check-in after every training: how it went, food and drink, niggles
- A weekend staff meeting with a review and a proposed plan for next week
- Nothing goes on your intervals.icu calendar until you approve it
- Notifications through the Home Assistant app when your coach asks something
- Several people in a household can each have their own coach, with their own conversation and settings

## Install

[![Add the repository to your Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fjobvdnoort%2Fha-coach)

1. Click the button above, or in Home Assistant go to **Settings → Apps** (older versions: **Add-ons**) **→ App store → ⋮ → Repositories** and add `https://github.com/jobvdnoort/ha-coach`.
2. Install **Endurance Coach** and follow the step-by-step guide on its Documentation tab (also in [endurance_coach/DOCS.md](endurance_coach/DOCS.md)).

## Screenshots

The screenshots in the documentation come from the real app with example data: `tools/screenshots/` (see the comments in `demo_server.py` and `shoot.js`).
