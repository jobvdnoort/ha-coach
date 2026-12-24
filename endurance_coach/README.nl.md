# Endurance Coach

🇬🇧 **English?** Read the [English version](https://github.com/jobvdnoort/ha-coach/blob/main/endurance_coach/README.md) (also on the Info tab of the app).

**Je eigen AI-coachingsteam voor zwemmen, fietsen, hardlopen en kracht.** Een hoofdcoach en een team specialisten volgen je trainingen in intervals.icu, vragen na elke training hoe het ging, vergaderen één keer per week en maken met jou het plan voor de volgende week. Gewoon in Home Assistant, en als je wilt ook in Telegram.

<img src="images/nl/chat.png" alt="Je coach in Home Assistant" width="360">

## Wat het doet

- **Check-in na elke training.** Zodra een training in intervals.icu staat, vraagt de coach hoe het ging, wat je at en dronk en of er iets pijn doet. Je antwoord wordt bij de activiteit bewaard. De coach bekijkt je intervallen blok voor blok, niet alleen het gemiddelde.
- **Elke week een teamvergadering.** Na je lange training bekijkt het team je week: belasting, vorm, herstel, voeding en elke sport. Je krijgt een korte terugblik en een plan voor de volgende week.
- **De coach plant, jij stuurt bij.** De coach maakt de weg naar je doel en zet de trainingen weken vooruit in je intervals.icu-kalender, als gestructureerde training voor je horloge. Ben je ziek of druk, of gaat het sneller of langzamer dan gedacht, dan past de coach ze aan; past er iets niet, dan zeg je het gewoon. Liever eerst elke training goedkeuren? Dat is een instelling.
- **Ziet wat je zelf doet.** Zet een wedstrijd, vakantie, eigen training of notitie in je intervals.icu-kalender, of schrijf iets bij een activiteit: de coach pikt het op en plant ermee.
- **Veilig opbouwen, met vaste regels.** Elk plan wordt gelegd naast wat je echt gedaan hebt: weken en lange trainingen groeien in stappen, geen zware dagen achter elkaar, op tijd een rustigere week. Elke zes tot acht weken laat een test zien hoeveel je vooruitging en blijven je zones kloppen.
- **Een gesprek, geen formulier.** Ochtendvragen, een avondcheck als een training ontbreekt, één herinnering als je niet antwoordde. Wat je vertelt (slaap, stress, een pijntje), hoort het hele team.
- **Begint met een korte intake door de hoofdcoach.** Gezondheid eerst (met de standaard PAR-Q-vragen), dan je doel en sporten, je tijd, je data, aandachtspunten (slaap, blessures, voeding) en hoeveel begeleiding je wilt. Daarna stelt de hoofdcoach je team voor. Wat nog ontbreekt, vraagt de coach later.
- **Je eigen doelen, niet alleen wedstrijden.** Afvallen, fitter worden, een snellere 5 km: de coach maakt het doel SMART, legt vast waar je begint en laat je vooruitgang zien.
- **Een logboek dat jaren meegaat.** Blessures, ziekte, vakanties en wat voor jou werkt met voeding: elke coach onthoudt het en plant eromheen.
- **Past in je leven.** Vaste trainingen (het rondje op vrijdag), flexibele trainingen die met je week meeschuiven, optionele trainingen met een advies op basis van HRV en slaap, en je wedstrijden als A-, B- of C-doel.
- **In Home Assistant, en als je wilt in Telegram.** Open **Coach** in het zijmenu van Home Assistant (ook in de app op je telefoon), met een melding als de coach iets vraagt. Gebruik je ook Telegram, dan is het hetzelfde gesprek.
- **Voor het hele huishouden.** Iedereen met een eigen Home Assistant-account kan een eigen coach krijgen, bijvoorbeeld je partner. Ieder heeft een eigen gesprek en eigen instellingen, en ziet alleen die van zichzelf.

![Een week met je coachingsteam](images/nl/week.png)

## Liever per training beslissen?

Met *Plan doornemen* op *training voor training* komt er niets in je kalender zonder jouw akkoord. De coach loopt het plan voor volgende week training voor training met je door. Tik op **✅ Akkoord** en hij staat in je intervals.icu-kalender als gestructureerde training voor je horloge, of zeg gewoon wat je anders wilt.

<img src="images/nl/plan.png" alt="Het plan voor volgende week doornemen" width="360">

## Je team

De **hoofdcoach** is er altijd en is niet aan een sport gebonden: hij bewaakt je doelen, het seizoensplan en de balans tussen je sporten en je leven, en schakelt specialisten in. Na de intake stelt de hoofdcoach je team voor; jij beslist.

- **Vaste staf**: deze coaches zitten bij elke weekmeeting.
- **Op afroep**: de andere coaches. De hoofdcoach schakelt ze alleen in als er een reden is: een kramperige kuit → herstelcoach, een dip → mentale coach, een wedstrijd in zicht → voedingscoach. Je krijgt hun advies meteen, en het kost alleen iets als het nodig is.

| | |
|---|---|
| 📊 Sportwetenschapper | belasting, trends, drempels |
| 😴 Herstelcoach | HRV, slaap, rusthartslag, hoe je je voelt, pijntjes en blessures |
| 🍌 Voedingscoach | voeding voor, tijdens en na trainingen |
| 🧠 Mentale coach | motivatie, stress, wedstrijdzenuwen |
| 🏊 🚴 🏃 🏋️ Zwem-, fiets-, loop- en krachtcoach | elke sport in detail |

Sporten zijn modules: nu zwemmen, fietsen, lopen en kracht, later meer. Een vorm- en videoanalist (voor een foto of video van je squat, zwemslag of fietshouding) komt eraan.

Je vaste staf, dagen, tijden en meldingen kies je zelf bij **⚙️ Instellingen** in de app:

<img src="images/nl/team-notifications.png" alt="Instellingen: vaste staf en coaches op afroep" width="360">

## Wat heb je nodig

- **Home Assistant OS** of een **Supervised**-installatie
- Een **intervals.icu**-account waar je horloge mee synchroniseert (gratis)
- Een **AI-sleutel** van Anthropic (Claude), OpenAI (GPT), Google (Gemini) of Mistral: van ongeveer €2 tot €25 per maand, afhankelijk van de aanbieder, het niveau en hoeveel je chat
- Aanrader: de **Home Assistant-app** op je telefoon, voor meldingen
- Optioneel: **Telegram**, als je ook daar met je coach wilt praten

## Aan de slag

[![Repository toevoegen aan je Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fjobvdnoort%2Fha-coach)

De [Nederlandse handleiding](DOCS.nl.md) neemt je stap voor stap mee door de installatie (ongeveer 15 minuten). De coach is geen arts: bij pijn of twijfel ga je naar een arts of fysiotherapeut.
