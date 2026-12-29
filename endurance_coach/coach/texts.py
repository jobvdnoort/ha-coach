"""Fixed texts the bot writes itself (not the coaches). English is the source; Dutch translations below."""

from datetime import date

NL_NAMES = ("nederlands", "dutch", "nl", "nl-nl", "nederlandse", "vlaams")

DAYS_NL = ["ma", "di", "wo", "do", "vr", "za", "zo"]
MONTHS_NL = ["jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"]

HELP_EN = """🏅 Your coaching staff

After every training I'll ask how it went. Just reply in your own words: how it felt, what you ate and drank, any niggles.

First time: the head coach starts with a short intake (health, goal and sports, time, data, points of attention, how much guidance you want) and proposes a team of coaches. Once intervals.icu is connected, the staff reviews your last two months and 12-month history, and you get a baseline assessment + first plan.

Busy weeks: sessions can be fixed (/fixed), flexible within a group of days (e.g. Mon or Tue) or optional. If you skip a flexible session, I move it to the next day of its window in the morning. For optional sessions you get a go/skip advice that morning.

The plan: I make the road to your goal (/season) and put the sessions in your calendar, always a few weeks ahead. You don't approve them one by one; tell me when something can't be done or should be different and I change it. In the weekend, after your long session, I look back at your week and adjust what's ahead. When you're ill I take sessions out, and I build up again afterwards. Every change can be undone, also with /restore. Would you rather approve each session first? Choose that under ⚙️ Settings → Plan review.

A few mornings a week I'll ask how you're doing. What you tell me reaches the whole team. The fixed staff joins every weekly meeting; the other coaches are on call: the head coach brings them in when there's a reason (a niggle, a dip, a race coming up). You choose the fixed staff under ⚙️ Settings in the Coach panel in Home Assistant, or ask for a proposal with /team.

Commands
/intake – (re)do the intake conversation
/team – let the head coach propose your fixed staff
/fixed – your fixed weekly sessions, e.g. "/fixed Friday social run with colleagues, 35 min at 6:15/km"
/profile – show your profile, or "/profile <text>" to add goals, races, availability, injuries…
/log – your logbook (injuries, illness, absences, lessons), or "/log <what>" to add something
/diary – your training diary: per week what went well and less well, comparisons with earlier sessions of the same kind, and reflections after a block, a race or a goal
/goals – your goals and progress, or "/goals <goal>", e.g. "/goals lose 5 kg before summer" or "/goals get fitter"
/races – your races, e.g. "/races Bruggenloop 15 km on 13 December, goal 1:15, main goal". Races and goals with a date go into your intervals.icu calendar by themselves
/meeting – staff meeting now. Mid-week the head coach checks how your week is going (the plan stays); "/meeting new" makes a new plan anyway; "/meeting 4" plans the next four weeks at once
/season – the road to your goal in phases; "/season new" works it out again
/plan – show the current plan
/change – change the current plan, e.g. "/change easy runs a bit faster"
/restore – put back sessions the coach removed from your calendar
/status – fitness, fatigue, form and this week's volume
/checkin – check in on your latest activity again
/skip – skip the current check-in
/help – this message

Any other message goes to the head coach."""

HELP_NL = """🏅 Je coachingstaf

Na elke training vraag ik hoe het ging. Antwoord gewoon in je eigen woorden: hoe het voelde, wat je at en dronk, eventuele pijntjes.

De eerste keer begint de hoofdcoach met een korte intake (gezondheid, doel en sporten, tijd, data, aandachtspunten, hoeveel begeleiding je wilt) en stelt hij een team van coaches voor. Zodra intervals.icu gekoppeld is, bekijkt de staf je laatste twee maanden en je afgelopen 12 maanden, en krijg je een nulmeting + eerste plan.

Drukke weken: trainingen kunnen vast zijn (/fixed), flexibel binnen een groep dagen (bijv. ma of di) of optioneel. Sla je een flexibele training over, dan schuif ik hem 's ochtends door naar de volgende dag. Voor optionele trainingen krijg je die ochtend een go/skip-advies.

Het plan: ik maak de weg naar je doel (/seizoen) en zet de trainingen in je kalender, altijd een paar weken vooruit. Je hoeft ze niet één voor één goed te keuren; zeg het als iets niet kan of anders moet, dan pas ik het aan. In het weekend, na je lange training, kijk ik terug op je week en stel ik bij wat er nog komt. Ben je ziek, dan haal ik trainingen eruit en daarna bouwen we weer op. Elke aanpassing kun je terugdraaien, ook met /herstel. Wil je liever eerst elke training goedkeuren? Kies dat bij ⚙️ Instellingen → Plan doornemen.

Een paar ochtenden per week vraag ik hoe het met je gaat. Wat je vertelt, hoort het hele team. De vaste staf zit bij elke weekmeeting; de andere coaches zijn op afroep: de hoofdcoach schakelt ze in als er een reden is (een pijntje, een dip, een wedstrijd in zicht). De vaste staf kies je bij ⚙️ Instellingen in het Coach-paneel in Home Assistant, of vraag een voorstel met /team.

Commando's
/intake – de intake (opnieuw) doen
/team – laat de hoofdcoach je vaste staf voorstellen
/fixed – je vaste wekelijkse trainingen, bijv. "/fixed vrijdag rustige run met collega's, 35 min op 6:15/km"
/profile – je profiel bekijken, of "/profile <tekst>" om doelen, wedstrijden, beschikbaarheid, blessures toe te voegen
/log – je logboek (blessures, ziekte, afwezigheid, lessen), of "/log <wat>" om iets toe te voegen
/dagboek – je trainingsdagboek: per week wat goed ging en wat minder, vergelijkingen met eerdere trainingen van dezelfde soort, en terugblikken na een blok, een wedstrijd of een doel
/goals – je doelen en voortgang, of "/goals <doel>", bijv. "/goals 5 kilo afvallen voor de zomer" of "/goals fitter worden"
/races – je wedstrijden, bijv. "/races Bruggenloop 15 km op 13 december, doel 1:15, hoofddoel". Wedstrijden en doelen met een datum komen vanzelf in je intervals.icu-kalender
/meeting – de stafvergadering nu. Midden in de week checkt de hoofdcoach hoe je week gaat (je plan blijft); "/meeting nieuw" maakt toch een nieuw plan; "/meeting 4" plant de komende vier weken in één keer
/seizoen – de weg naar je doel in fases; "/seizoen nieuw" werkt hem opnieuw uit
/plan – het huidige plan tonen
/change – het huidige plan aanpassen, bijv. "/change rustige runs iets sneller"
/restore (of /herstel) – trainingen terugzetten die de coach uit je kalender haalde
/status – fitheid, vermoeidheid, vorm en het volume van deze week
/checkin – opnieuw inchecken over je laatste activiteit
/skip – de huidige check-in overslaan
/help – dit bericht

Elk ander bericht gaat naar de hoofdcoach."""

NL = {
    HELP_EN: HELP_NL,
    # calendar / plan texts
    "Flexible: any day {window}. If you don't do it that day, the coach moves it to the next day of the window.":
        "Flexibel: elke dag {window}. Doe je hem die dag niet, dan schuift de coach hem door naar de volgende dag.",
    "Optional: {cond}. You get a go/skip advice that morning.": "Optioneel: {cond}. Je krijgt die ochtend een go/skip-advies.",
    "only if recovery allows": "alleen als je herstel het toelaat",
    "(optional)": "(optioneel)",
    "Fixed session": "Vaste training",
    "Proposed plan": "Voorgesteld plan",
    "Your plan (in your calendar)": "Je plan (staat in je kalender)",
    "Focus": "Focus",
    "Only if": "Alleen als",
    "fixed": "vast", "flexible": "flexibel", "optional": "optioneel",
    "Tap a number to include/exclude it, then write the ✅ workouts to your calendar.":
        "Tik op een nummer om een training aan of uit te zetten, en zet dan de ✅ trainingen in je kalender.",
    "Writing replaces the earlier version of the same sessions only. Anything else already in your calendar stays unless you say otherwise.":
        "Dit vervangt alleen de vorige versie van dezelfde trainingen. De rest van je kalender blijft staan, tenzij je anders zegt.",
    "These sessions from your previous plan are still in your calendar:":
        "Deze trainingen uit je vorige plan staan nog in je kalender:",
    "I'll leave them unless you want them removed.": "Ik laat ze staan, tenzij je ze weg wilt hebben.",
    "👍 Keep them": "👍 Laten staan",
    "🗑️ Remove them": "🗑️ Weghalen",
    "👍 They stay in your calendar.": "👍 Ze blijven in je kalender staan.",
    "🗑️ Removed. Changed your mind? /restore puts them back.": "🗑️ Weggehaald. Toch terug? /herstel zet ze terug.",
    "Nothing left to remove.": "Er is niets meer om weg te halen.",
    "I haven't removed anything from your calendar that I can put back.":
        "Ik heb niets uit je kalender gehaald dat ik kan terugzetten.",
    "↩️ Put back {n} session(s) in your intervals.icu calendar, as they were before.":
        "↩️ {n} training(en) teruggezet in je intervals.icu-kalender, zoals ze eerst stonden.",
    "⚠️ Some failed (use /restore again to retry):": "⚠️ Sommige lukten niet (gebruik /herstel nog eens):",
    "🧑‍🤝‍🧑 Mid-week check: the head coach looks at how your week is going. Your plan stays as it is; a new plan follows at the weekend meeting. (Want a new plan now anyway? Use /meeting new.)":
        "🧑‍🤝‍🧑 Tussentijdse check: de hoofdcoach kijkt hoe je week gaat. Je plan blijft zoals het is; een nieuw plan "
        "volgt bij de weekendmeeting. (Toch nu een nieuw plan? Gebruik /meeting nieuw.)",
    "🧠 The head coach is looking at how your week is going…": "🧠 De hoofdcoach bekijkt hoe je week gaat…",
    "🗣️ The team is looking at how your week is going…": "🗣️ Het team bekijkt hoe je week gaat…",
    "✅ Change it": "✅ Aanpassen",
    "👍 Keep it as it is": "👍 Laat maar zo",
    "👍 Your plan stays as it is.": "👍 Je plan blijft zoals het is.",
    "Put back sessions the coach removed from your calendar": "Trainingen terugzetten die de coach uit je kalender haalde",
    "Want something different? Tap \"Change this plan\", use /change <what>, or just tell me.":
        "Wil je iets anders? Tik op \"Plan aanpassen\", gebruik /change <wat>, of zeg het gewoon.",
    "Status": "Status",
    # buttons
    "📅 Write ✅ to intervals.icu": "📅 Zet ✅ in intervals.icu",
    "✏️ Request changes": "✏️ Wijzigingen vragen",
    "🗑️ Discard": "🗑️ Weggooien",
    "✏️ Change this plan": "✏️ Plan aanpassen",
    "🗒️ Staff notes": "🗒️ Notities van de staf",
    "Skip": "Overslaan",
    # check-in & log
    "How did it go? What did you eat and drink before and during? Any niggles?":
        "Hoe ging het? Wat heb je vooraf en onderweg gegeten en gedronken? Pijntjes?",
    "Feel": "Gevoel",
    "📝 Saved to your training log.": "📝 Opgeslagen in je trainingslog.",
    "How it went": "Hoe ging het", "Before": "Vooraf", "Fuel": "Voeding", "Carbs (g)": "Koolhydraten (g)",
    "Fluid (ml)": "Vocht (ml)", "Body": "Lichaam", "Context": "Context", "Coach": "Coach",
    "Compared with before": "Vergeleken met eerder",
    "I see you've done your training of {day}!": "Ik zie dat je je training van {day} gedaan hebt!",
    # morning
    "☀️ Good morning!": "☀️ Goedemorgen!",
    "↪️ {name} ({min} min) moved to today{last}.": "↪️ {name} ({min} min) is doorgeschoven naar vandaag{last}.",
    " (last day of its window)": " (laatste mogelijke dag)",
    "Optional today": "Optioneel vandaag",
    "Planned today": "Gepland vandaag",
    "🔁 This morning's advice again, now with all of today's sessions:":
        "🔁 Het advies van vanochtend nog een keer, nu met al je trainingen van vandaag erbij:",
    "none": "geen",
    "💡 Tip: turn on notifications, so you see it on your phone when I write. In Home Assistant: open Coach in the "
    "sidebar → ⚙️ Settings → Notifications, pick your phone and tap \"Send a test\".":
        "💡 Tip: zet meldingen aan, dan zie je het op je telefoon als ik je schrijf. In Home Assistant: open Coach in de "
        "zijbalk → ⚙️ Instellingen → Meldingen, kies je telefoon en tik op \"Stuur een test\".",
    # meeting & plan flow
    "📊 The data analyst is going through your numbers…": "📊 De data-analist duikt in je cijfers…",
    "🧠 The head coach is putting the plan together…": "🧠 De hoofdcoach zet het plan in elkaar…",
    "🧠 The head coach is making a new version of the plan…": "🧠 De hoofdcoach maakt een nieuwe versie van het plan…",
    "The staff is already in a meeting, hang on…": "De staf zit al in een vergadering, even geduld…",
    "⚠️ The meeting failed: {e}": "⚠️ De vergadering is mislukt: {e}",
    "Great work on the long session! 💪 The staff is meeting now, the review and plan follow in a few minutes.":
        "Goed gedaan, die lange training! 💪 De staf vergadert nu, terugblik en plan volgen over een paar minuten.",
    "🗓️ Time for the weekly staff meeting. Review and plan follow in a few minutes.":
        "🗓️ Tijd voor de wekelijkse stafvergadering. Terugblik en plan volgen over een paar minuten.",
    "📅 Your plan for this week is still waiting for your approval, so nothing is in your calendar yet. Have a look:":
        "📅 Je plan voor deze week wacht nog op je akkoord, dus er staat nog niets in je kalender. Kijk je even?",
    "📅 There's no plan for this week yet: the staff meeting didn't happen this weekend. Shall I have the staff plan "
    "the week now? Tell me if there's anything to take into account. Otherwise it happens automatically at {time}.":
        "📅 Er staat nog geen plan voor deze week: de stafvergadering is dit weekend niet doorgegaan. Zal ik de staf "
        "de week nu laten plannen? Laat het weten als ik ergens rekening mee moet houden. Anders gebeurt het om {time} "
        "vanzelf.",
    "📅 Plan this week now": "📅 Plan deze week nu",
    "Your plan for the coming days is already there. /plan shows it.":
        "Je plan voor de komende dagen staat er al. /plan laat het zien.",
    "📅 Today the staff plans your coming week: after your long session, or otherwise at {time}. Want it now? Tap the "
    "button, or tell me first what to take into account (a race, busy days, a trip).":
        "📅 Vandaag plant de staf je komende week: na je lange training, of anders om {time}. Wil je het nu al? Tik op "
        "de knop, of vertel me eerst waar ik rekening mee moet houden (een wedstrijd, drukke dagen, een reis).",
    "📅 Plan the coming week now": "📅 Plan komende week nu",
    "🔁 This morning's message again, now with your race in mind:":
        "🔁 Het bericht van vanochtend nog een keer, nu met je wedstrijd in gedachten:",
    "What time do you start today? Then I'll make your plan for the day around it 🏁":
        "Hoe laat start je vandaag? Dan maak ik je dagplan daaromheen 🏁",
    "⚠️ The plan came back without any sessions, so nothing went into your calendar. Please ask again (for example "
    "\"plan next week\"); if it keeps happening, the app log shows why.":
        "⚠️ Het plan kwam terug zonder trainingen, dus er is niets in je kalender gezet. Vraag het nog een keer "
        "(bijvoorbeeld \"plan volgende week\"); gebeurt het vaker, dan staat in het app-logboek waarom.",
    "🧑‍🤝‍🧑 The staff is planning {first} up to and including {last}, with what you asked. The plan follows in a few "
    "minutes.":
        "🧑‍🤝‍🧑 De staf plant {first} t/m {last}, met wat je vroeg. Het plan volgt over een paar minuten.",
    "🧑‍🤝‍🧑 Your current plan ends today, so the staff is planning the coming week now, with what you asked. "
    "The plan follows in a few minutes.":
        "🧑‍🤝‍🧑 Je huidige plan loopt vandaag af, dus de staf plant nu meteen de komende week, met wat je vroeg. "
        "Het plan volgt over een paar minuten.",
    "🧑‍🤝‍🧑 Calling the staff together. The review and plan follow in a few minutes.":
        "🧑‍🤝‍🧑 Ik roep de staf bij elkaar. Terugblik en plan volgen over een paar minuten.",
    "🧑‍🤝‍🧑 The staff is reviewing your last two months and history. Your first assessment and plan follow in a few minutes.":
        "🧑‍🤝‍🧑 De staf bekijkt je laatste twee maanden en je historie. Je nulmeting en eerste plan volgen over een paar minuten.",
    "📅 Added {n} workout(s) to your intervals.icu calendar.": "📅 {n} training(en) in je intervals.icu-kalender gezet.",
    "⚠️ Some failed (tap the button again to retry):": "⚠️ Een paar zijn mislukt (tik nog eens op de knop om het opnieuw te proberen):",
    "Writing to intervals.icu…": "Bezig met intervals.icu…",
    "This plan can no longer be changed.": "Dit plan kan niet meer worden aangepast.",
    "This plan is not open anymore.": "Dit plan staat niet meer open.",
    "Plan discarded": "Plan weggegooid",
    "Skipped": "Overgeslagen", "Skipped.": "Overgeslagen.",
    "✏️ What should change? For example: \"I can't swim on Tuesday\", \"move the long ride to Saturday\" or \"make the week a bit lighter\".":
        "✏️ Wat moet er anders? Bijvoorbeeld: \"dinsdag kan ik niet zwemmen\", \"lange rit naar zaterdag\" of \"maak de week wat lichter\".",
    "✏️ What should change?": "✏️ Wat moet er anders?",
    "There's no current plan to change. Use /meeting to make one.": "Er is geen actueel plan om aan te passen. Gebruik /meeting om er een te maken.",
    "No plan yet. Use /meeting to have the staff make one.": "Nog geen plan. Gebruik /meeting om de staf er een te laten maken.",
    "I don't know that command. To change the plan: /change <what you want>, or just tell me in a normal message. /help shows all commands.":
        "Dat commando ken ik niet. Plan aanpassen: /change <wat je wilt>, of zeg het gewoon in een normaal bericht. /help toont alle commando's.",
    "⚠️ Something went wrong: {e}": "⚠️ Er ging iets mis: {e}",
    "No open check-in.": "Geen openstaande check-in.",
    "📝 Updating your profile…": "📝 Je profiel wordt bijgewerkt…",
    "✅ Profile updated:": "✅ Profiel bijgewerkt:",
    "🤝 Let's start with an intake, like a first meeting with a new coach. We've had a look at your last 12 months in intervals.icu…":
        "🤝 We beginnen met een intake, zoals een eerste gesprek met een nieuwe coach. We hebben je laatste 12 maanden in intervals.icu al bekeken…",
    "👋 Your coaching staff is online.": "👋 Je coachingstaf is online.",
    "This week": "Deze week", "No training logged yet this week.": "Deze week nog geen trainingen gelogd.",
    "Goal": "Doel", "goal": "doel",
    "🏁 Races": "🏁 Wedstrijden",
    "in calendar": "in kalender", "not in calendar yet": "nog niet in kalender",
    "📅 Add races to intervals.icu": "📅 Zet wedstrijden in intervals.icu",
    "📅 Added {n} race(s) to your intervals.icu calendar.": "📅 {n} wedstrijd(en) in je intervals.icu-kalender gezet.",
    "No races yet. Example:\n/races Bruggenloop 15 km on 13 December, goal 1:15, main goal":
        "Nog geen wedstrijden. Voorbeeld:\n/races Bruggenloop 15 km op 13 december, doel 1:15, hoofddoel",
    "Add or change: /races <description>\nRemove: /races remove <number>":
        "Toevoegen of wijzigen: /races <omschrijving>\nVerwijderen: /races remove <nummer>",
    "🗑️ Removed: {name}": "🗑️ Verwijderd: {name}",
    "Use /races remove <number> (see /races).": "Gebruik /races remove <nummer> (zie /races).",
    "🔎 Looking for races in your profile…": "🔎 Ik zoek de wedstrijden in je profiel…",
    "📊 The sports scientist is going through your numbers…": "📊 De sportwetenschapper duikt in je cijfers…",
    "🗣️ The rest of the team is giving their input…": "🗣️ De rest van het team geeft input…",
    "Let's go through the {n} sessions of the new plan one by one.": "Laten we de {n} trainingen van het nieuwe plan één voor één doornemen.",
    "OK like this, or would you like something different?": "Is dit goed zo, of wil je iets anders?",
    "✅ OK": "✅ Akkoord",
    "⏭️ Don't schedule": "⏭️ Niet inplannen",
    "✅ The rest is fine too": "✅ De rest ook akkoord",
    "✅ Done: nothing new went into your calendar.": "✅ Klaar: er is niets nieuws in je kalender gezet.",
    "✅ Done, this is in your calendar:": "✅ Klaar, dit staat in je kalender:",
    "Not scheduled:": "Niet ingepland:",
    "Have a good training week!": "Fijne trainingsweek!",
    "Just checking in about your training of today 🙂 How did it go?": "Nog even over je training van vandaag 🙂 Hoe ging het?",
    "Just checking in about your training of {day} 🙂 How did it go?": "Nog even over je training van {day} 🙂 Hoe ging het?",
    "Still curious about the missed session. All good with you?": "Nog even over de gemiste training: alles goed met je?",
    "Curious how you're doing 🙂 Got a moment to let me know?": "Ben benieuwd hoe het met je gaat 🙂 Laat je even iets weten?",
    "I see {names} from today isn't done (or hasn't come in yet). Everything OK?":
        "Ik zie dat je {names} van vandaag nog niet gedaan hebt (of hij is nog niet binnengekomen). Alles oké?",
    " and ": " en ",
    "You (in Home Assistant)": "Jij (in Home Assistant)",
    "Your coach": "Je coach",
    "This is how your coach lets you know there's a message for you.": "Zo laat je coach weten dat er een bericht voor je is.",
    # Telegram command menu
    "Your goals and progress: races, weight, getting fitter": "Je doelen en voortgang: wedstrijd, gewicht, fitter worden",
    "This week's sessions": "De trainingen van deze week",
    "How you're doing: fitness, fatigue, volume": "Hoe je ervoor staat: fitheid, vermoeidheid, volume",
    "Change the plan": "Het plan aanpassen",
    "Sessions that are the same every week": "Trainingen die elke week hetzelfde zijn",
    "Your races": "Je wedstrijden",
    "What the coach knows about you": "Wat de coach van je weet",
    "Staff meeting now (mid-week: a check, the plan stays)": "Stafvergadering nu (midweek: een check, je plan blijft)",
    "Check in on your latest training again": "Opnieuw inchecken over je laatste training",
    "Skip the current check-in": "De huidige check-in overslaan",
    "Do the intake conversation again": "De intake opnieuw doen",
    "All commands explained": "Alle commando's uitgelegd",
    # logbook
    "Your logbook: injuries, illness, lessons, over the years": "Je logboek: blessures, ziekte, lessen, over de jaren",
    "📓 Your logbook": "📓 Je logboek", "Now": "Nu", "Lessons": "Lessen", "History": "Geschiedenis", "since": "sinds",
    "Resolved": "Opgelost", "new": "nieuw", "updated": "bijgewerkt", "resolved": "opgelost",
    "In your logbook: {items}": "In je logboek: {items}",
    "This is not open anymore.": "Dit staat niet meer open.",
    "{title} is resolved. It stays in your logbook's history.": "{title} is opgelost. Het blijft in de geschiedenis van je logboek staan.",
    "…and {n} earlier": "…en {n} eerder",
    "Still empty. When you tell me about an injury, illness, a busy period or something that works for you (or doesn't), I'll keep it here, for years.":
        "Nog leeg. Vertel je me over een blessure, ziekte, een drukke periode of iets wat voor jou werkt (of juist niet), dan bewaar ik het hier, jarenlang.",
    "Add something: /log <what>, e.g. \"/log holiday 20 to 27 July\" or \"/log gels on long runs give me stomach trouble\"":
        "Iets toevoegen: /log <wat>, bijv. \"/log vakantie 20 t/m 27 juli\" of \"/log gels op lange runs geven maagklachten\"",
    "I couldn't find anything for the logbook in that.": "Daar kon ik niets voor het logboek in vinden.",
    # goals
    "Measured by": "Gemeten met", "start still unknown": "start nog onbekend",
    "specific": "specifiek", "measurable": "meetbaar", "acceptable": "acceptabel", "realistic": "realistisch",
    "time_bound": "tijdgebonden",
    "This goal isn't SMART yet ({missing}). My proposal:": "Dit doel is nog niet SMART ({missing}). Mijn voorstel:",
    "✅ Take this proposal": "✅ Neem dit voorstel over",
    "✏️ I'll adjust it": "✏️ Ik pas het aan",
    "Keep my goal": "Laat mijn doel zo",
    "SMART: specific, measurable, realistic and with a date.": "SMART: specifiek, meetbaar, realistisch en met een datum.",
    "This goal is not open anymore.": "Dit doel staat niet meer open.",
    "Goal set: {title}": "Doel vastgelegd: {title}",
    "OK, we keep your goal as you said it. You can always sharpen it later.":
        "Oké, we houden je doel zoals je het zei. Je kunt het later altijd nog scherper maken.",
    "What would you like to change? For example the target, the date, or how we measure it.":
        "Wat wil je aanpassen? Bijvoorbeeld het doel zelf, de datum, of hoe we het meten.",
    "⚠️ Not SMART yet: a proposal is waiting for you.": "⚠️ Nog niet SMART: er staat een voorstel voor je klaar.",
    "🎯 Your goals": "🎯 Je doelen",
    "Weight": "Gewicht", "Resting heart rate": "Rusthartslag", "Fitness (CTL)": "Fitheid (CTL)",
    "Threshold pace run": "Drempeltempo lopen", "Threshold pace swim": "Drempeltempo zwemmen",
    "Hours per week": "Uur per week", "Sessions per week": "Trainingen per week",
    "now": "nu", "start": "start", "Start": "Start", "Start test": "Starttest", "still to do": "nog te doen",
    "No goals yet. Tell me what you want to achieve: a race, losing weight, getting fitter, a faster 5 km…":
        "Nog geen doelen. Vertel me wat je wilt bereiken: een wedstrijd, afvallen, fitter worden, een snellere 5 km…",
    "New goal: /goals <what you want>, e.g. \"/goals lose 5 kg before summer\"\nReached: /goals done <number> · Remove: /goals remove <number> · Races: /races":
        "Nieuw doel: /goals <wat je wilt>, bijv. \"/goals 5 kilo afvallen voor de zomer\"\nBehaald: /goals done <nummer> · Verwijderen: /goals remove <nummer> · Wedstrijden: /races",
    "New goal: {title}": "Nieuw doel: {title}",
    "📏 Start measurement from intervals.icu:": "📏 Startmeting uit intervals.icu:",
    "To see your progress, start with a test: {test}. The coach plans it in the coming week; done it already? Tell me the result.":
        "Om je vooruitgang te zien, begin je met een test: {test}. De coach plant hem de komende week; al gedaan? Vertel me de uitslag.",
    "I couldn't find numbers for this in intervals.icu. Where are you starting from? (e.g. your weight now)":
        "Hiervoor vond ik geen cijfers in intervals.icu. Waar begin je? (bijv. je gewicht nu)",
    "I couldn't find a goal in that. Example: /goals lose 5 kg before summer":
        "Daar kon ik geen doel in vinden. Voorbeeld: /goals 5 kilo afvallen voor de zomer",
    "There's no goal {n}. /goals shows the numbers.": "Er is geen doel {n}. /goals toont de nummers.",
    "Goal reached: {title}. Well done!": "Doel behaald: {title}. Goed gedaan!",
    "Saved for your goal \"{title}\": {m}": "Opgeslagen bij je doel \"{title}\": {m}",
    "Fitness": "Fitheid", "Fatigue": "Vermoeidheid", "Form": "Vorm", "sleep": "slaap",
    # coaches on call
    "Sports scientist": "Sportwetenschapper", "Recovery coach": "Herstelcoach", "Nutrition coach": "Voedingscoach",
    "Swim coach": "Zwemcoach", "Bike coach": "Fietscoach", "Run coach": "Hardloopcoach",
    "Strength & mobility coach": "Kracht- en mobiliteitscoach", "Mental coach": "Mentale coach",
    "I'm asking the {title} about this…": "Ik leg het even voor aan de {title}…",
    "Advice from the {title}:": "Advies van de {title}:",
    "⚠️ The {title} couldn't be reached right now; I'll keep an eye on it myself.":
        "⚠️ De {title} is nu even niet bereikbaar; ik houd het zelf in de gaten.",
    "Joining as a guest: {title}": "Schuift aan als gast: {title}",
    "Coaches on call this week": "Coaches op afroep deze week",
    # intake & team
    "🤝 Hi, I'm your head coach. Let's start with a short intake, like a first meeting with a new coach. Afterwards I'll propose a team of coaches for you.":
        "🤝 Hoi, ik ben je hoofdcoach. We beginnen met een korte intake, zoals een eerste gesprek met een nieuwe coach. Daarna stel ik een team van coaches voor je voor.",
    "✓ intervals.icu is connected. I'm looking at your training history now, so I'll take it into account.":
        "✓ intervals.icu is gekoppeld. Ik kijk nu naar je trainingsgeschiedenis en neem die mee.",
    "📈 For this I need your training data. Connect intervals.icu first: in Home Assistant open the Coach panel → ⚙️ Settings → intervals.icu (API key and athlete ID, with a test button). Then I'll get going right away.":
        "📈 Hiervoor heb ik je trainingsdata nodig. Koppel eerst intervals.icu: open in Home Assistant het Coach-paneel → ⚙️ Instellingen → intervals.icu (API-sleutel en atleet-ID, met een testknop). Dan ga ik meteen aan de slag.",
    "📈 As soon as you connect intervals.icu (Coach panel in Home Assistant → ⚙️ Settings → intervals.icu), the staff looks at your last two months and you get a first assessment and plan.":
        "📈 Zodra je intervals.icu koppelt (Coach-paneel in Home Assistant → ⚙️ Instellingen → intervals.icu), kijkt de staf naar je laatste twee maanden en krijg je een eerste beoordeling en plan.",
    "light: a weekly plan, a morning question on Mondays, no reminders":
        "licht: een weekplan, een ochtendvraag op maandag, geen herinneringen",
    "normal: check-ins after training, a morning question on Monday and Thursday, a reminder after 3 hours":
        "normaal: check-ins na de training, een ochtendvraag op maandag en donderdag, een herinnering na 3 uur",
    "close: check-ins after training, a morning question on Monday, Wednesday and Friday, a reminder after 2 hours":
        "intensief: check-ins na de training, een ochtendvraag op maandag, woensdag en vrijdag, een herinnering na 2 uur",
    "👥 My proposal for your fixed staff (they join every weekly meeting):":
        "👥 Mijn voorstel voor je vaste staf (zij zitten bij elke weekmeeting):",
    "On call, when there's a reason: {names}.": "Op afroep, als er een reden is: {names}.",
    "Guidance": "Begeleiding",
    "✅ Start like this": "✅ Zo starten", "✏️ Adjust": "✏️ Aanpassen",
    "What would you like different? For example a coach added or removed, or more or less guidance. Tell me and I'll "
    "make a new proposal.":
        "Wat wil je anders? Bijvoorbeeld een coach erbij of eraf, of meer of minder begeleiding. Vertel het me en ik maak "
        "een nieuw voorstel.",
    "This proposal is no longer open. /team makes a new one.": "Dit voorstel staat niet meer open. /team maakt een nieuw voorstel.",
    "👍 Done, that's your team. You can change it any time under ⚙️ Settings in the Coach panel.":
        "👍 Geregeld, dit is je team. Je kunt het altijd aanpassen onder ⚙️ Instellingen in het Coach-paneel.",
    "I couldn't make a proposal; tell me a bit more about your goals first.":
        "Ik kon geen voorstel maken; vertel me eerst wat meer over je doelen.",
    "Your fixed staff: let the head coach propose one": "Je vaste staf: laat de hoofdcoach een voorstel doen",
    "(photo or video)": "(foto of video)",
    "📌 Fixed every {day}: {name} · {min} min": "📌 Vast elke {day}: {name} · {min} min",
    "Updated in your calendar: {n}×.": "Bijgewerkt in je kalender: {n}×.",
    "The coach returned an incomplete answer, please try again.":
        "De coach gaf een onvolledig antwoord, probeer het nog eens.",
    "⚠️ I couldn't get this done after all: nothing changes in your calendar. Tell me once more which session it's about and which day you want it on.":
        "⚠️ Dit is me toch niet gelukt: er verandert niets in je kalender. Zeg nog eens om welke training het gaat en op welke "
        "dag je die wilt.",
    "Your plan stays as it is; nothing changes in your calendar.":
        "Je plan blijft zoals het is; er verandert niets in je kalender.",
    "Your plan is in your calendar; there's nothing new to approve.":
        "Je plan staat in je kalender; er is niets nieuws om goed te keuren.",
    # 1.4: training diary, reflection moments, races and goals in the calendar
    "Your training diary: what went well and less well, reflections": "Je trainingsdagboek: wat goed ging en wat minder, terugblikken",
    "📅 Put {n} race(s) and goal(s) in your intervals.icu calendar.": "📅 {n} wedstrijd(en) en doel(en) in je intervals.icu-kalender gezet.",
    "📔 Your training diary": "📔 Je trainingsdagboek",
    "…and {n} earlier entries, all kept.": "…en {n} eerdere stukken, allemaal bewaard.",
    "Still empty. Every week I write down what went well and what less, I compare key sessions with earlier ones of the same kind, and after a block, a race or a goal we look back together. It's all kept here, for years.":
        "Nog leeg. Elke week schrijf ik op wat goed ging en wat minder, ik vergelijk belangrijke trainingen met eerdere van dezelfde soort, en na een blok, een wedstrijd of een doel kijken we samen terug. Het blijft hier allemaal bewaard, jarenlang.",
    "Add something yourself: /diary <what>, e.g. \"/diary the long run felt easy after a good night's sleep\"":
        "Zelf iets toevoegen: /dagboek <wat>, bijv. \"/dagboek de lange duurloop ging makkelijk na een goede nacht\"",
    "📔 Saved in your training diary.": "📔 Bewaard in je trainingsdagboek.",
    "Planned {p} · done {d} ({h} h, {km} km)": "Gepland {p} · gedaan {d} ({h} u, {km} km)",
    "Week {n}": "Week {n}",
    "Missed sessions": "Gemiste trainingen",
    "Race: {title}": "Wedstrijd: {title}",
    "Goal: {title}": "Doel: {title}",
    "{title}": "{title}",
    "Over: {title}": "Voorbij: {title}",
    "Block {title}": "Blok {title}",
    "Your reflection": "Jouw terugblik",
    # 1.5: plan several weeks at once
    "🗓️ The head coach is outlining your {n} weeks…": "🗓️ De hoofdcoach schetst je {n} weken…",
    "✍️ Writing out the sessions week by week…": "✍️ De trainingen worden per week uitgewerkt…",
    "🗓️ Plan the next 4 weeks": "🗓️ Plan de komende 4 weken",
    "🧑‍🤝‍🧑 The staff is planning your next {n} weeks. That takes a few minutes more than a week; the plan follows.":
        "🧑‍🤝‍🧑 De staf plant je komende {n} weken. Dat duurt een paar minuten langer dan een week; het plan volgt.",
    "Once they're in your calendar you can move days yourself in intervals.icu: I follow along. The full workouts are in your calendar.":
        "Staan ze eenmaal in je kalender, dan kun je zelf dagen verschuiven in intervals.icu: ik volg dat. De volledige trainingen staan in je kalender.",
    "⚠️ The plan came back without any sessions, so nothing went into your calendar. Please ask again (for example \"plan the next four weeks\"); if it keeps happening, the app log shows why.":
        "⚠️ Het plan kwam terug zonder trainingen, dus er ging niets in je kalender. Vraag het nog eens (bijvoorbeeld \"plan de komende vier weken\"); gebeurt het steeds weer, dan staat in het logboek van de app waarom.",
    "🧑‍🤝‍🧑 Weekend check: your plan covers the coming weeks, so the staff doesn't plan again. The head coach looks back at your week and at whether next week still fits. Your plan stays as it is unless you agree to a change.":
        "🧑‍🤝‍🧑 Weekendcheck: je plan loopt nog een aantal weken door, dus de staf plant niet opnieuw. De hoofdcoach kijkt terug op je week en of volgende week nog past. Je plan blijft zoals het is, tenzij je met een aanpassing akkoord gaat.",
    "🧑‍🤝‍🧑 Mid-week check: the head coach looks at how your week is going. Your plan for the coming weeks stays as it is. (Want a new plan now anyway? Use /meeting new.)":
        "🧑‍🤝‍🧑 Check halverwege de week: de hoofdcoach kijkt hoe je week gaat. Je plan voor de komende weken blijft zoals het is. (Toch nu een nieuw plan? Gebruik /meeting new.)",
    "Thanks! Looking at photos and videos (your squat, swim stroke or bike position) is coming soon: our form & video analyst is getting ready for it. For now, could you describe in words what you'd like me to look at?":
        "Dank je! Foto's en video's bekijken (je squat, zwemslag of fietshouding) komt binnenkort: onze vorm- en videoanalist maakt zich er klaar voor. Kun je voor nu in woorden beschrijven waar ik naar moet kijken?",
    # 1.6: the coach plans
    "📅 The plan for {first} – {last} is in your calendar.":
        "📅 Het plan voor {first} – {last} staat in je kalender.",
    "↩️ Undone: {n} session(s) are as they were before.":
        "↩️ Teruggedraaid: {n} training(en) staan weer zoals ze stonden.",
    "There's nothing left to undo here.":
        "Hier valt niets meer terug te draaien.",
    "🆕 I can also do the planning for you from now on: the whole road to your goal, with the sessions straight in your calendar. I adjust them when you're ill, busy, or progressing faster or slower. You no longer approve sessions; you just tell me what doesn't fit. Shall I?":
        "🆕 Ik kan het plannen voortaan ook helemaal voor je doen: de hele weg naar je doel, met de trainingen direct in je kalender. Ik pas ze aan als je ziek of druk bent, of als het sneller of langzamer gaat dan gedacht. Je hoeft geen trainingen meer goed te keuren; je zegt alleen wat niet past. Zal ik dat doen?",
    "🧭 I'm working out the road to your goal…":
        "🧭 Ik werk de weg naar je doel uit…",
    "🔄 {n} session(s) of the previous plan went out of your calendar. /restore puts them back.":
        "🔄 {n} training(en) van het vorige plan zijn uit je kalender gehaald. /herstel zet ze terug.",
    "👍 Deal: I plan, you tell me what doesn't fit. I'll start with the road to your goal.":
        "👍 Afgesproken: ik plan, jij zegt wat niet past. Ik begin met de weg naar je doel.",
    "👍 We keep going through the plan together. You can change it any time: ⚙️ Settings → Plan review.":
        "👍 We blijven het plan samen doornemen. Je kunt het altijd aanpassen: ⚙️ Instellingen → Plan doornemen.",
    "⚠️ That didn't work right now. I'll try again at the next meeting, or use /season.":
        "⚠️ Dat lukte nu niet. Ik probeer het opnieuw bij de volgende vergadering, of gebruik /seizoen.",
    "🧑‍🤝‍🧑 The staff is writing out {first} up to and including {last}. That takes a few minutes.":
        "🧑‍🤝‍🧑 De staf werkt {first} t/m {last} uit. Dat duurt een paar minuten.",
    "↩️ Undo":
        "↩️ Terugdraaien",
    "✅ Yes, you plan":
        "✅ Ja, plan jij maar",
    "Keep it as it is":
        "Laat zoals het is",
    "⚠️ Not everything went into your calendar:":
        "⚠️ Niet alles is in je kalender gekomen:",
    "⚠️ Changing your plan didn't work: {e}\nNothing changed in your calendar. Ask me again in a moment.":
        "⚠️ Je plan aanpassen lukte niet: {e}\nEr is niets veranderd in je kalender. Vraag het me zo nog eens.",
    "⚠️ This didn't work in your calendar:":
        "⚠️ Dit lukte niet in je kalender:",
    "📅 Changed in your calendar:":
        "📅 Aangepast in je kalender:",
    "🔁 Try again":
        "🔁 Opnieuw proberen",
    "Getting fitter":
        "Fitter worden",
    "Base":
        "Basis",
    "Easy volume, regularity, strength":
        "Rustige omvang, regelmaat, kracht",
    "Build":
        "Opbouw",
    "Longer sessions and threshold work":
        "Langere trainingen en werk rond je drempel",
    "Peak":
        "Piek",
    "Goal-specific sessions at goal intensity":
        "Trainingen gericht op je doel, op doelintensiteit",
    "Taper":
        "Taper",
    "Less volume, stay sharp, rest":
        "Minder omvang, scherp blijven, rusten",
    "{n} weeks to go":
        "Nog {n} weken",
    "You're ill, so first rest. I'll look at the days after that later.":
        "Je bent ziek, dus eerst rust. Naar de dagen daarna kijk ik later.",
    "content changed":
        "inhoud aangepast",
    "Your road to":
        "Jouw weg naar",
    "📅 Your plan for this week is still waiting for your approval, so nothing is in your calendar yet.":
        "📅 Je plan voor deze week wacht nog op je akkoord, dus er staat nog niets in je kalender.",
    "It's in your calendar, with the full workouts. Does something not fit, or would you like it different? Just tell me and I'll change it.":
        "Het staat in je kalender, met de volledige trainingen. Past er iets niet of wil je iets anders? Zeg het gewoon, dan pas ik het aan.",
    "🧑‍🤝‍🧑 The head coach is looking back at your week and at whether what's ahead still fits you and your goal.":
        "🧑‍🤝‍🧑 De hoofdcoach kijkt terug op je week en of wat er nog komt bij jou en je doel past.",
    "📅 Show the plan":
        "📅 Toon het plan",
    "The road to your goal, in phases":
        "De weg naar je doel, in fases",
    # 1.7: what the athlete does in intervals.icu
    "📅 {n} session(s) you planned yourself: I take them into account.":
        "📅 {n} training(en) die je zelf hebt ingepland: ik houd er rekening mee.",
    "🏁 {name} on {day} ({p} race): it's in your goals now. What would you like to achieve there?":
        "🏁 {name} op {day} ({p}-wedstrijd): staat nu bij je doelen. Wat wil je daar halen?",
    "🏁 {name} moved to {day}: I'll plan towards that.":
        "🏁 {name} is verplaatst naar {day}: daar plan ik naartoe.",
    "Race":
        "Wedstrijd",
    "Ill":
        "Ziek",
    "Injured":
        "Geblesseerd",
    "Away":
        "Weg",
    "🏁 {name} ({day}) is no longer in your calendar. Is it off?":
        "🏁 {name} ({day}) staat niet meer in je kalender. Gaat hij niet door?",
    "Yes, it's off":
        "Klopt, gaat niet door",
    "No, put it back":
        "Nee, zet terug",
    "👀 Seen in intervals.icu:":
        "👀 Gezien in intervals.icu:",
    "👍 {name} is back in your calendar.":
        "👍 {name} staat weer in je kalender.",
    "Ahead of schedule":
        "Voor op schema",
    "Behind schedule":
        "Achter op schema",
    "On schedule":
        "Op schema",
    "expected now {x}":
        "verwacht nu {x}",
    # 1.8: safety limits, threshold tests, the profile
    "🧪 Your test: your {name} is {new}. Shall I put it in intervals.icu? Then your zones and targets are based on it.":
        "🧪 Je test: je {name} is {new}. Zal ik het in intervals.icu zetten? Dan zijn je zones en trainingen daarop gebaseerd.",
    "🧪 Your test: your {name} is {new}, just as it was. Your zones are still right.":
        "🧪 Je test: je {name} is {new}, net als eerst. Je zones kloppen dus nog.",
    "🎉 Your test: your {name} went from {old} to {new}, {n}% better! Shall I put it in intervals.icu? Then your zones and targets are right again.":
        "🎉 Je test: je {name} ging van {old} naar {new}, {n}% beter! Zal ik het in intervals.icu zetten? Dan kloppen je zones en trainingen weer.",
    "🧪 Your test: your {name} comes out at {new}. It was {old}, so {n}% lower. That can be tiredness or a day off, or your old value was too high. Shall I change it, or do we leave it as it is?":
        "🧪 Je test: je {name} komt uit op {new}. Dat was {old}, dus {n}% lager. Dat kan vermoeidheid of een mindere dag zijn, of je oude waarde was te hoog. Zal ik het aanpassen, of laten we het zo?",
    "🧪 I can't read your test from your watch. What was your average pace over the 20 minutes? For example: 4:45":
        "🧪 Ik kan je test niet uit je horloge halen. Wat was je gemiddelde tempo over de 20 minuten? Bijvoorbeeld: 4:45",
    "🧪 I can't read your test from your data. What was your average power over the 20 minutes? For example: 245 watt":
        "🧪 Ik kan je test niet uit je gegevens halen. Wat was je gemiddelde vermogen over de 20 minuten? Bijvoorbeeld: 245 watt",
    "🧪 I can't read your test from your watch. What were your times for the 400 and the 200 metres? For example: 6:40 and 3:05":
        "🧪 Ik kan je test niet uit je horloge halen. Wat waren je tijden op de 400 en de 200 meter? Bijvoorbeeld: 6:40 en 3:05",
    "threshold pace for running":
        "drempeltempo bij het lopen",
    "FTP":
        "FTP",
    "threshold pace for swimming":
        "drempeltempo bij het zwemmen",
    "👍 I leave your threshold as it was.":
        "👍 Ik laat je drempel zoals die was.",
    "✅ {value} is in intervals.icu now. I use it from here on.":
        "✅ {value} staat nu in intervals.icu. Daar reken ik vanaf nu mee.",
    "⚠️ I couldn't put it in intervals.icu. Please do it yourself: intervals.icu → Settings → your sport → fill in {value} as your threshold. I use the new value in the meantime.":
        "⚠️ Het lukte niet om het in intervals.icu te zetten. Doe het even zelf: intervals.icu → Settings → je sport → vul {value} in als drempel. Ik reken intussen al met de nieuwe waarde.",
    "✅ Yes, change it":
        "✅ Ja, pas aan",
    "Leave it":
        "Laat zo",
    "⚠️ Take care: {what}. I did what you asked; ease off if it feels like too much.":
        "⚠️ Let op: {what}. Ik heb gedaan wat je vroeg; doe rustiger aan als het te veel voelt.",
    "Easy on purpose, so your body can recover and adapt.":
        "Bewust rustig, zodat je lichaam kan herstellen en sterker wordt.",
    "easy":
        "rustig",
    "rest":
        "rust",
    "quick":
        "vlot",
    "Test":
        "Test",
    "Warm-up":
        "Warming-up",
    "Cool-down":
        "Cooling-down",
    "Short and quick":
        "Kort en vlot",
    "as hard as you can hold evenly":
        "zo hard als je gelijkmatig volhoudt",
    "as fast as you can hold":
        "zo snel als je volhoudt",
    "Safety check: I made this lighter.":
        "Veiligheidscheck: dit heb ik lichter gemaakt.",
    "… and {n} more, see /profile":
        "… en nog {n}, zie /profiel",
    "{n} years":
        "{n} jaar",
    "resting heart rate {n}":
        "rusthartslag {n}",
    "Something wrong? Just tell me.":
        "Klopt er iets niet? Zeg het gewoon.",
    "Answer as much as you like in one message; otherwise I'll ask now and then.":
        "Vertel zoveel je wilt in één bericht; anders vraag ik er af en toe naar.",
    "👤 I read back what you told me and added this to your profile:":
        "👤 Ik heb teruggelezen wat je me vertelde en dit aan je profiel toegevoegd:",
    "man":
        "man",
    "woman":
        "vrouw",
    "I know everything I need to coach you well. Something changed? Just tell me.":
        "Ik weet alles wat ik nodig heb om je goed te coachen. Is er iets veranderd? Zeg het gewoon.",
    "From intervals.icu":
        "Uit intervals.icu",
    "What I don't know yet:":
        "Wat ik nog niet weet:",
    "No profile yet. Send /profile followed by your goals, availability, background, injuries and food preferences, or do the intake with /intake.":
        "Nog geen profiel. Stuur /profiel met je doelen, beschikbaarheid, achtergrond, blessures en voedingsvoorkeuren, of doe de intake met /intake.",
    "Threshold test run":
        "Drempeltest lopen",
    "FTP test bike":
        "FTP-test fietsen",
    "CSS test swim":
        "CSS-test zwemmen",
    "The average pace of the 20 minutes gives your threshold pace, and with it all your pace zones.":
        "Het gemiddelde tempo van de 20 minuten geeft je drempeltempo, en daarmee al je tempozones.",
    "The average power of the 20 minutes gives your FTP, and with it all your power zones.":
        "Het gemiddelde vermogen van de 20 minuten geeft je FTP, en daarmee al je vermogenszones.",
    "Your times for 400 and 200 metres give your threshold pace in the water.":
        "Je tijden op 400 en 200 meter geven je drempeltempo in het water.",
    "Start calmly, on a flat course, and only when you feel well and rested. Not a good day? Tell me and we move it.":
        "Begin rustig, op een vlak parcours, en alleen als je je fit en uitgerust voelt. Geen goede dag? Zeg het, dan verplaatsen we hem.",
    "Easy run":
        "Rustige duurloop",
    "Easy ride":
        "Rustige rit",
    "Easy swim":
        "Rustig zwemmen",
    "Easy session":
        "Rustige training",
    "Week of {day}: from {was} to {now} hours. You trained about {usual} hours a week lately.":
        "Week van {day}: van {was} naar {now} uur. Je trainde de laatste weken zo'n {usual} uur per week.",
    "Running in the week of {day}: from {was} to {now} hours. You ran about {usual} hours a week lately.":
        "Lopen in de week van {day}: van {was} naar {now} uur. Je liep de laatste weken zo'n {usual} uur per week.",
    "Week of {day}: a lighter week, from {was} to {now} hours, after four weeks in a row without one.":
        "Week van {day}: een rustigere week, van {was} naar {now} uur, na vier weken zonder.",
    "{name} on {day} is out: you're ill then.":
        "{name} op {day} is eruit: je bent dan ziek.",
    "{name} on {day} is short and easy: you're only just getting over being ill.":
        "{name} op {day} is kort en rustig: je bent net ziek geweest.",
    "{name} on {day} is easy: your profile says \"{medical}\" and I don't see a doctor's OK. Do you have that? Tell me.":
        "{name} op {day} is rustig: in je profiel staat \"{medical}\" en ik zie geen akkoord van een arts. Heb je dat wel? Zeg het me.",
    "{name} on {day} is easy: it was right next to another hard day.":
        "{name} op {day} is rustig: hij viel direct naast een andere zware dag.",
    "{name} on {day} is easy: there were more than three hard sessions that week.":
        "{name} op {day} is rustig: er zaten meer dan drie zware trainingen in die week.",
    "{name} on {day}: {limit} instead of {was} minutes. Your longest lately was {usual}.":
        "{name} op {day}: {limit} in plaats van {was} minuten. Je langste was de laatste tijd {usual}.",
    "{name} on {day}: {limit} instead of {was} minutes.":
        "{name} op {day}: {limit} in plaats van {was} minuten.",
    "you're ill on {day}":
        "je bent ziek op {day}",
    "you've only just been ill":
        "je bent net ziek geweest",
    "I don't see a doctor's OK for hard sessions in your profile":
        "ik zie in je profiel geen akkoord van een arts voor zware trainingen",
    "{name} on {day} is right next to another hard day":
        "{name} op {day} valt direct naast een andere zware dag",
    "there are more than three hard sessions in the week of {day}":
        "er zitten meer dan drie zware trainingen in de week van {day}",
    "{name} is {was} minutes, and your longest lately was {usual}":
        "{name} duurt {was} minuten, en je langste was de laatste tijd {usual}",
    "you'd run {hours} hours in the week of {day}, and about {average} is what you're used to":
        "je loopt dan {hours} uur in de week van {day}, en je bent zo'n {average} gewend",
    "you'd train {hours} hours in the week of {day}, and about {average} is what you're used to":
        "je traint dan {hours} uur in de week van {day}, en je bent zo'n {average} gewend",
    "the week of {day} should have been a lighter one":
        "de week van {day} had een rustigere week moeten zijn",
    "the 7 health questions":
        "de 7 gezondheidsvragen",
    "medical conditions":
        "medische aandoeningen",
    "medication you use":
        "medicijnen die je gebruikt",
    "injuries and pains, also earlier ones":
        "blessures en pijntjes, ook van vroeger",
    "your age, sex and height":
        "je leeftijd, geslacht en lengte",
    "why your goals matter to you":
        "waarom je doelen belangrijk voor je zijn",
    "what worked and didn't work in earlier training":
        "wat eerder wel en niet werkte in je training",
    "your sport history and best results":
        "je sportverleden en beste prestaties",
    "how much you train now":
        "hoeveel je nu traint",
    "what kind of training you like and dislike":
        "welke trainingen je leuk vindt en welke niet",
    "your work: sitting or physical":
        "je werk: zittend of lichamelijk",
    "how much and how well you sleep":
        "hoeveel en hoe goed je slaapt",
    "how busy or stressful life is now":
        "hoe druk of stressvol je leven nu is",
    "how you eat and drink around training":
        "hoe je eet en drinkt rond je training",
    "allergies and what you don't eat":
        "allergieën en wat je niet eet",
    "which days you can train and for how long":
        "op welke dagen je kunt trainen en hoe lang",
    "where you train and with what":
        "waar je traint en waarmee",
    "how often and how directly you want to hear from me":
        "hoe vaak en hoe direct je van me wilt horen",
    # after an update
    "🆕 I've been updated to version {version}!":
        "🆕 Ik ben bijgewerkt naar versie {version}!",
    "First of all: sorry for the confusion now and then. I sometimes sent several messages in one morning and mixed up today and tomorrow. That has been fixed: in the morning you get one message, with at most one question.":
        "Eerst even dit: sorry voor de verwarring af en toe. Ik stuurde soms meerdere berichten op één ochtend en haalde vandaag en morgen door elkaar. Dat is opgelost: 's ochtends krijg je één bericht, met hooguit één vraag.",
    "This is what I can do now:":
        "Dit kan ik nu:",
    "🗺️ Plan the road to your goal, in phases: /season":
        "🗺️ De weg naar je doel uitstippelen, in fases: /seizoen",
    "🤒 Adjust your sessions when you're ill, busy or away: just tell me":
        "🤒 Je trainingen aanpassen als je ziek, druk of weg bent: zeg het gewoon",
    "📅 See what you put in intervals.icu yourself: races, holidays, own sessions and notes":
        "📅 Zien wat je zelf in intervals.icu zet: wedstrijden, vakantie, eigen trainingen en notities",
    "🎯 Measure your goals every week: /goals":
        "🎯 Je doelen elke week meten: /doelen",
    "🛡️ Build up safely: every plan stays within fixed limits, based on what you really trained":
        "🛡️ Veilig opbouwen: elk plan blijft binnen vaste grenzen, op basis van wat je echt getraind hebt",
    "🧪 Plan a test every six to eight weeks, so your zones are right and you see your progress":
        "🧪 Elke zes tot acht weken een test plannen, zodat je zones kloppen en je je vooruitgang ziet",
    "👤 Know you better: /profile shows what I know about you and what I'm still missing":
        "👤 Je beter kennen: /profiel laat zien wat ik van je weet en wat ik nog mis",
    "Is something not right, or doesn't it suit you? Just tell me.":
        "Klopt er iets niet, of past het niet bij je? Zeg het gewoon.",
}


class Texts:
    def __init__(self, language: str):
        self.nl = language.strip().lower() in NL_NAMES

    def __call__(self, s: str, **kw) -> str:
        out = NL.get(s, s) if self.nl else s
        return out.format(**kw) if kw else out

    @property
    def help(self) -> str:
        return self(HELP_EN)

    def weekday(self, key: str) -> str:
        """'fri' -> 'Friday' / 'vrijdag'."""
        keys = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
        en = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        nl = ["maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"]
        i = keys.index(key) if key in keys else 0
        return (nl if self.nl else en)[i]

    def number(self, x: float) -> str:
        """6.5 -> '6.5' / '6,5'; whole numbers without a decimal."""
        return f"{x:g}".replace(".", "," if self.nl else ".")

    def hours(self, minutes: float) -> str:
        return self.number(round(minutes / 60, 1))

    def day(self, iso: str) -> str:
        d = date.fromisoformat(iso[:10])
        if self.nl:
            return f"{DAYS_NL[d.weekday()]} {d.day} {MONTHS_NL[d.month - 1]}"
        return d.strftime("%a %d %b")
