# Roadmap: versie 1.2 en 1.3

Doel: de hoofdcoach doet de intake en stelt het team voor; specialisten zitten óf vast in de weekmeeting óf
worden op afroep ingeschakeld; sporten zijn losse modules; de beveiligingsscore gaat van 7 naar 8.

Status: **1.2.0 en 1.3.0 gebouwd**, met fixes in 1.3.1 (Mistral-model) en 1.3.2 (zie CHANGELOG). Open: het AppArmor-profiel van "complain" naar afdwingen zodra de logs op echte installaties schoon zijn; de vorm- en videoanalist echt laten analyseren; een uploadknop voor foto's in het paneel. Bewust niet gedaan: wedstrijddata online opzoeken (kan per aanbieder anders, kost extra).

## 0. Uitgangspunt: wie dit al draait merkt niets

Dit gaat vóór alles. Elke stap wordt hieraan getoetst voordat hij uitkomt.

- [x] **Geen data kwijt.** Gesprek, profiel, doelen, wedstrijden, logboek, plannen, check-ins en vaste trainingen
      blijven waar ze staan (`/data` en `/data/athletes/…`). Alleen nieuwe sleutels erbij, niets hernoemd of verwijderd.
- [x] **Instellingen blijven geldig.** Home Assistant weigert opgeslagen opties met een waarde die niet meer in
      `config.yaml` staat. Daarom blijft `triathlon` in de keuzelijst van `team` staan (verborgen in het paneel);
      de code haalt hem pas bij het laden uit het team. Nieuwe opties krijgen een standaardwaarde, zodat oude
      `options.json`-bestanden zonder die opties gewoon werken.
- [x] ~~**Back-up vóór elke omzetting**~~ Niet nodig gebleken: er wordt niets omgezet of herschreven. Opgeslagen
      instellingen blijven precies zoals ze zijn; `triathlon` wordt alleen bij het lezen overgeslagen. Pas als je zelf
      opslaat, verdwijnt hij uit je instellingen.
- [x] **Geen nieuwe intake voor bestaande gebruikers.** Wie al een profiel heeft, krijgt geen gedwongen vragenronde.
- [x] **Hetzelfde gedrag.** Het team van bestaande gebruikers blijft zoals het was (min de triatloncoach, waarvan
      de hoofdcoach de taken overneemt). Weekmeeting, check-ins, ochtendvraag, commando's en knoppen werken zoals nu.
      "Op afroep" staat aan, maar doet alleen iets bij een duidelijke aanleiding.
- [x] **Upgrade-tests**: opgeslagen 1.1.1-instellingen (eigenaar en huisgenoot) zijn geldig voor Home Assistant en
      worden zonder `triathlon` gelezen (`test_roles.py`); een atleet die al gecoacht wordt krijgt bij de start geen
      intake, geen voorstel en geen eerste meeting, en oude notulen met de triatloncoach blijven zichtbaar
      (`test_intake_team.py`, `test_existing_athlete_notices_nothing`).
- [ ] Nog doen vóór de release: een kopie van een echte `/data`-map van je eigen installatie starten met de nieuwe versie.
- [ ] De AppArmor-regels (punt 5) worden getest op een echte Home Assistant vóór de release; blokkeert het profiel
      iets, dan start de app niet. Liever een release later dan een app die niet start.

---

# Versie 1.2.0: modulair team en beveiliging

## 1. Rollen en sporten als modules

- [x] Nieuw `coach/roles.py` met één register in plaats van de lijsten in `prompts.ROLES`, `config.ROLES`,
      `TARGET_CHOICES`, `SPORT_GROUP` en de sportlijsten in workouts, vaste trainingen en wedstrijden.
  - **Rol**: id, titel, emoji, focus, opdracht voor de weekmeeting, korte opdracht op afroep, wanneer nodig (`triggers`).
  - **Sport**: id, intervals.icu-types, sporttypes voor workouts, keuzes en regels voor trainingsdoelen, eigen sportcoach.
- [x] Sporten: **Swim, Bike, Run, Strength**. Mobiliteit gaat naar de herstelcoach.
- [x] Specialisten: **analyst** (sportwetenschapper), **recovery** (herstelcoach, ook blessures en fysio-vragen),
      **nutrition**, **mental**, en gereserveerd **form** (punt 9).
- [x] Een test controleert dat `config.yaml` en de vertalingen bij het register passen.
- [x] Een nieuwe sport (Hyrox, CrossFit) = één regel in het register + vertalingen + keuzelijst in `config.yaml`.

## 2. Hoofdcoach sport-onafhankelijk, triatloncoach erin opgegaan

- [x] De hoofdcoach wordt een echte rol: bewaakt doelen, planning en trainingsfase, schakelt specialisten in.
      De gedeelde stukken uit `HEAD_COACH_TASK`, `CHAT_TASK`, `CHECK_TASK` en `INTAKE_TASK` op één plek.
- [x] De taken van de triatloncoach (fase, balans tussen sporten, bricks, wedstrijdspecifiek werk) gaan naar de
      hoofdcoach, en gelden alleen als het doel uit meerdere sporten bestaat.
- [x] `triathlon` gaat bij het laden uit het team (zie punt 0); in het paneel niet meer te zien.

## 3. Vaste staf en specialisten op afroep

- [x] **Vaste staf** = de bestaande `team`-lijst. Alleen zij doen mee aan de weekmeeting.
- [x] **Op afroep**: `Staff.consult(rol, reden)`, één korte AI-aanroep met profiel, logboek en een klein datapakket.
      Het advies komt via de hoofdcoach, als één stem: "Advies van de herstelcoach: …".
- [x] Wanneer de hoofdcoach iemand inschakelt:
  - in de chat (nieuw veld `consult` in `CHAT_SCHEMA`): kramperige kuit → herstelcoach, mentale dip → mental coach;
  - vaste regels, zonder AI-kosten: nieuwe blessure of ziekte in logboek of check-in → herstelcoach; dip in de
    ochtendvraag → mental coach; A- of B-wedstrijd binnen 3 weken → voedingscoach schuift aan bij de weekmeeting;
  - in de weekmeeting: maximaal 2 gasten, met de reden in de review ("🍌 Te gast: voedingscoach, wedstrijd over 12 dagen").
- [x] Wat een specialist adviseerde wordt bewaard (`consult_notes`), zodat het hele team het ziet.
- [x] Kosten begrensd: maximaal één consult per rol per dag, niet opnieuw voor dezelfde aanleiding; overzicht in `/status`.
- [x] Instellingen in het paneel:
  - *Vaste staf (in de weekmeeting)*: lijst met ✕ en **+ Toevoegen**;
  - *Op afroep*: de overige rollen, met de schakelaar "Hoofdcoach mag specialisten inschakelen" (nieuwe optie
    `on_demand`, standaard aan).

## 4. Vertalingen en tests voor 1.2

- [x] `en.yaml`, `nl.yaml`, `texts.py`, teksten in het paneel.
- [x] Tests: register tegen `config.yaml`, triatloncoach uit oude teams, regels voor op afroep, consult-limiet,
      opslaan van vaste staf en schakelaar, upgrade van 1.1.1-data (punt 0).

## 5. Beveiligingsscore van 7 naar 8

Home Assistant begint bij 5 en geeft nu +2 voor Ingress, dus 7. De hoogste score is 8.

- [x] Een eigen **AppArmor-profiel** (`apparmor.txt` naast `config.yaml`) geeft +1, dus 8. Het profiel staat
      alleen toe wat de app nodig heeft: Python en de app-bestanden lezen, `/data` lezen en schrijven, netwerk
      (intervals.icu, AI-aanbieder, Telegram, Supervisor) en de Supervisor-socket.
- [x] Controleren dat er niets is wat punten kost: geen host-netwerk, geen extra rechten, geen Docker-toegang,
      `hassio_role` blijft standaard. `hassio_api` en `homeassistant_api` blijven nodig (oude instellingen
      overnemen, meldingen in de app) en kosten geen punten.
- [x] Het profiel staat in "complain"-stand (alleen loggen, blokkeert niets) en is gecontroleerd met `apparmor_parser`.
- [ ] Op een echte Home Assistant de logs nakijken (`profile=endurance_coach`), daarna pas afdwingen.

---

# Versie 1.3.0: intake via de hoofdcoach

## 6. Intake: eerst alleen de hoofdcoach

- [x] Een nieuwe gebruiker (paneel of Telegram) praat eerst alleen met de hoofdcoach.
- [x] De intake kan beginnen zodra er een AI-sleutel is (bij huisgenoten meestal de gedeelde sleutel).
      intervals.icu koppel je **alleen via het instellingenscherm**: in het paneel geeft de coach een knop naar
      Instellingen → intervals.icu (met de bestaande verbindingstest), in Telegram de stappen. Geen sleutels in de chat.
      Meetings en check-ins wachten tot de koppeling werkt; daarna leest de coach de geschiedenis in en gaat verder.
- [x] Korte vragen, 4 tot 6 rondes: doel en sport(en), beschikbare uren en dagen, gekoppelde data,
      aandachtspunten (slaap, blessures, voeding), PAR-Q (blijft, voor de veiligheid), gewenste begeleiding.
      De rest vraagt de coach later, één ding tegelijk (bestaand: ontbrekende profielonderwerpen).
- [x] **Begeleiding** licht / normaal / intensief: een vaste set voor de grootte van de vaste staf, de dagen van
      de ochtendvraag, herinneringen en de controle op gemiste trainingen.
- [x] De intake blijft belangrijk: wie hem overslaat, krijgt bij elk gesprek een vriendelijke herinnering tot hij gedaan is.

## 7. Voorstel voor het startteam

- [x] `INTAKE_SCHEMA` krijgt `sports`, `guidance` en `team_proposal` (rollen + korte reden per rol).
- [x] Na de intake: het voorstel met **✅ Zo starten** en **✏️ Aanpassen** (de hoofdcoach vraagt wat je anders wilt en maakt een nieuw voorstel; of zelf in het instellingenscherm).
      Bij ✅ opslaan via de bestaande instellingen-route (voor de eigenaar ook in de Home Assistant-opties), daarna
      de eerste meeting zoals nu.
- [x] Standaard als er nog geen voorstel is: hoofdcoach + sportwetenschapper + herstelcoach + de gekozen sportcoaches.
- [x] Bestaande gebruikers: niets verandert vanzelf. Nieuw commando `/team`: de hoofdcoach stelt een team voor
      op basis van het profiel, met dezelfde knoppen.

## 8. Halverwege de week: de hoofdcoach vraagt het zelf

- [x] De check halverwege de week roept niet meer de hele staf aan. De hoofdcoach vraagt hoe de week gaat, met
      de data erbij, en schakelt alleen bij een aanleiding een specialist in (punt 3).
- [x] Mist er informatie, dan mag de hoofdcoach zelf een vervolgvraag inplannen (later die dag of de volgende dag),
      binnen de bestaande rustige uren en maximaal één open vervolgvraag tegelijk. Bouwt voort op de bestaande
      vervolgvragen van het logboek.
- [x] `/meeting` halverwege de week blijft werken zoals je gewend bent (zelfde knoppen, plan blijft staan);
      `/meeting new` maakt nog steeds een nieuw plan.

## 9. Form/Video Analyst gereserveerd

- [x] Rol `form` in het register: alleen op afroep, niet als vaste staf te kiezen, alleen gestart door een foto of video.
- [x] Telegram en het paneel herkennen een foto of video en antwoorden voorlopig dat vormanalyse binnenkort komt,
      met de vraag het in woorden te beschrijven. Er wordt niets opgeslagen.
- [x] Later: foto's echt analyseren (`llm.py` moet plaatjes dan ook doorgeven bij OpenAI, Gemini en Mistral);
      video via losse beelden met ffmpeg, met limieten op grootte en lengte.

## 10. Documentatie, Nederlands en Engels

Na 1.3, als alles af is, alles bijwerken in beide talen:

- [x] `README.md` (repository) en `endurance_coach/README.md` / `README.nl.md`: geen "triathlon coaching staff"
      meer maar een coachingteam met sportmodules; hoofdcoach, vaste staf en op afroep.
- [x] `DOCS.md` / `DOCS.nl.md`: intake, teamvoorstel, vaste staf en op afroep, begeleiding, `/team`, foto's (binnenkort).
- [x] Beschrijving in `config.yaml` en de vertalingen van alle nieuwe instellingen.
- [x] `CHANGELOG.md` per versie, met nadruk op wat gelijk blijft voor bestaande gebruikers.
- [x] Nieuwe schermafbeeldingen (teamscherm, intake met voorstel) in `images/en` en `images/nl`.

---

## Volgorde van bouwen

1. Register voor rollen en sporten, hoofdcoach, triatloncoach erin (1, 2) — met upgradetest (0)
2. Vaste staf en op afroep, met instellingen in het paneel (3, 4)
3. AppArmor-profiel, eerst in "complain"-stand (5) — **1.2.0**
4. Intake en teamvoorstel (6, 7)
5. Check door de hoofdcoach met vervolgvragen (8)
6. Form/Video Analyst gereserveerd (9) — **1.3.0**
7. Alle documentatie in het Nederlands en Engels (10)

---

# Eerder: roadmap versie 1.0.0

Doel: de add-on is te gebruiken zonder Telegram, met een AI-aanbieder naar keuze,
en heeft een configuratiescherm dat je snapt zonder de code te lezen.

Status: **1.0.0 klaar**. Configuratie zit in 0.10.0; info-pagina en chat in het zijmenu in 0.11.0; AI-aanbieders en doelen in 0.12.0.

---

## 1. Info-pagina en uiterlijk

- [x] `icon.png` en `logo.png` toevoegen, zodat de add-on in de store en op de Info-tab een eigen plaatje heeft.
- [x] `README.md` herschrijven als echte voorstelpagina: wat de coach doet, het team (sportwetenschapper,
      herstel-, voedings-, zwem-, fiets-, loop-, triatlon-, kracht- en mentale coach), een week in het leven
      van de coach (check-ins, ochtendvraag, staff meeting, plan in intervals.icu) en schermafbeeldingen.
      Plaatjes via een vaste URL, omdat de Info-tab relatieve paden niet altijd laadt.
- [x] De beschrijving noemt geen specifieke AI-aanbieder meer ("powered by intervals.icu and AI").

## 2. App in het zijmenu, met chat

- [x] Add-on krijgt een paneel in het Home Assistant-zijmenu (`ingress`, eigen icoon en titel "Coach").
- [x] In dat paneel een chatvenster: hetzelfde gesprek als op Telegram, dus check-ins, ochtendvraag,
      planbespreking en knoppen werken ook daar.
- [ ] (1.1) Telegram wordt optioneel. Zonder Telegram-gegevens draait de coach alleen in het paneel.
- [ ] (later) Los van 1.0: een dashboard-kaart (Lovelace card) met het plan van vandaag en de laatste
      berichten. Dat vraagt een aparte JavaScript-kaart, daarom eerst het paneel.

## 3. Configuratiescherm opnieuw ingedeeld

✅ Alle velden krijgen een leesbare naam en een uitlegregel onder het veld (via vertalingen in het Engels en
Nederlands), dus geen `_` meer in beeld. Velden die bij elkaar horen staan in een groep:

| Groep | Velden | Verplicht |
|---|---|---|
| **Telegram** | Bot-token, Chat-ID | Nee, samen of allebei leeg |
| **intervals.icu** | API-sleutel, Atleet-ID | Ja |
| **AI** | Aanbieder (keuzelijst), API-sleutel | Ja |
| **Coach** | Taal, Tijdzone, team | Ja |
| **Planning** | Meetingdagen, meetingtijd, ochtendtijd, ochtendvragen, avondcheck, herinneringen | Ja |
| **Trainingsdoelen** | per sport, zie punt 5 | Ja |
| **intervals.icu-notities** | Notities naar intervals.icu schrijven | Ja |

Losse wijzigingen:

- [x] **Taal**: keuzelijst (English, Nederlands, Deutsch, Français, Español, Italiano). De coaches schrijven in die taal; knoppen en
      kalendernotities zijn voorlopig alleen in het Engels en Nederlands vertaald.
- [x] **Tijdzone**: keuzelijst, standaard "Zelfde als Home Assistant".
- [x] **Polling**: standaard 25 minuten (was 10).
- [x] **Ochtendtijd**: standaard 08:00 (was 06:30).
- [x] **Meetingdagen**: uitleg erbij: "Op deze dagen houdt het team de weekmeeting direct na je lange
      training. Is er geen lange training, dan begint de meeting op de laatste meetingdag op de meetingtijd."
- [x] **Fallback meeting time** heet voortaan **Meetingtijd zonder lange training**, met dezelfde uitleg.
- [x] **Planbespreking**: leesbare keuzes ("session by session" / "all at once") met uitleg. De keuzes zelf kan Home Assistant niet vertalen.
- [x] **Notities naar intervals.icu schrijven**: blijft, standaard aan.
- [x] Bestaande instellingen uit 0.9 worden bij de eerste start overgenomen, zodat niemand opnieuw hoeft in
      te vullen.

## 4. Meerdere AI-aanbieders

- [x] Keuze uit **Anthropic, Mistral, OpenAI en Google Gemini**, elk met een eigen API-sleutel.
- [x] Modelkeuze uit een lijst met per model:
      - prijsindicatie (€ goedkoop, €€ midden, €€€ duur),
      - een label **Aanbevolen voor coaching** bij het model dat de planning en meetings het best doet.
- [x] Het configuratiescherm van Home Assistant kan een tweede keuzelijst niet laten afhangen van de eerste.
      Daarom: aanbieder en sleutel in de configuratie, het model kiezen in het paneel (punt 2), waar de lijst
      wel per aanbieder verandert. Zonder keuze gebruikt de coach het aanbevolen model van die aanbieder.
- [x] Een tussenlaag in de code zodat de coaches niet weten welke aanbieder er draait. Functies die alleen bij
      één aanbieder bestaan (zoals prompt caching) gebruikt de coach waar ze er zijn.
- [x] Prijzen en aanbevelingen worden bij het bouwen gecontroleerd en in de documentatie gedateerd.

## 5. Trainingsdoelen per sport

✅ In 0.10.0. `run_target` wordt **Trainingsdoelen**, met per sport een keuze:

| Sport | Keuzes |
|---|---|
| Zwemmen | tempo per 100 m, of hartslag |
| Fietsen | vermogen, of hartslag |
| Lopen | tempo per km, of hartslag |

Per sport ook **zone** (bijv. "Z2") of **bereik** (bijv. "4:45-5:00/km", "200-220 W").
De workouts in intervals.icu gebruiken die vorm. `heart_rate_guidance` blijft bestaan.

## 6. Lange training past zich aan

- [x] **Lange training (minuten)** staat standaard op **Automatisch**: de coach kijkt naar je langste
      trainingen van de afgelopen 6 tot 8 weken. Wie al vaker 2 uur traint, krijgt geen grens van 90 minuten.
- [x] Een vaste waarde invullen kan nog steeds.

## 7. Atleetlogboek: wat de hele staf moet weten

Nu: wat je tegen de bot zegt komt als teamnotitie of profielnotitie bij **alle** coaches terecht, ook bij de
voedings- en herstelcoach. Maar teamnotities verdwijnen na 4 weken, en een blessure is niet als blessure
herkenbaar.

Nieuw:

- [x] Een **logboek** met soorten: blessure, ziekte, welzijn (slaap, stress, werk), beschikbaarheid
      (vakantie, drukke week) en voeding.
- [x] Elk punt heeft een status: **actief** of **opgelost**. Actieve punten blijven bij alle coaches in beeld
      tot ze opgelost zijn, hoe lang dat ook duurt.
- [x] De coach vraagt bij een actief punt na een paar dagen hoe het gaat, en sluit het als het over is.
- [x] De planning houdt rekening met actieve punten (minder belasting bij een blessure, geen sessies tijdens
      vakantie).
- [x] Bekijken en aanpassen via `/log` op Telegram en in het paneel.

## 7b. Doelen naast wedstrijden (0.12.0)

- [x] Doelen als afvallen, fitter worden, een snellere 5 km, gezondheid of een gewoonte, naast wedstrijden.
- [x] Startmeting uit intervals.icu bij elk nieuw doel; starttest bij fitheid- en prestatiedoelen.
- [x] Voortgang (start → nu) via `/goals` en de knop 🎯 Doelen; metingen uit de chat worden bij het doel bewaard.
- [x] Duidelijkere knoppen in de chat, en een commandomenu met uitleg in Telegram.

Het model kies je via een **niveau** (recommended, most capable, cheaper, cheapest) in plaats van een modellijst, zodat het
configuratiescherm niet per aanbieder hoeft te veranderen. Een eigen model-ID kan in een apart veld.

## 8. Documentatie

- [x] `DOCS.md` bijgewerkt voor alle nieuwe instellingen, met uitleg over aanbieders, modellen en kosten.
- [x] `CHANGELOG.md` met een sectie 1.0.0 en welke instellingen hernoemd zijn.

---

## Volgorde van bouwen

1. ✅ Configuratie: groepen, vertalingen, keuzelijsten, nieuwe standaardwaarden, overnemen van oude instellingen, trainingsdoelen per sport (3, 5) — 0.10.0
2. ✅ Info-pagina, icoon en logo (1) — 0.11.0
3. Automatische lange training (6)
4. Atleetlogboek (7)
5. ✅ Tussenlaag voor AI-aanbieders, met Mistral, OpenAI en Gemini (4) — 0.12.0
6. ✅ Paneel met chat (2) — 0.11.0. Nog open: Telegram optioneel, modelkeuze in het paneel (2, 4)
7. Documentatie (8)

## Na 1.0

- ✅ 1.1: Telegram optioneel, meerdere gebruikers met elk een eigen coach, instellingen in het paneel, meldingen via de Home Assistant-app.
- Later: een dashboard-kaart met het plan van vandaag en de laatste berichten.
- Idee: actieve blessures en vakanties ook in de intervals.icu-kalender zetten (ziekte staat er sinds 1.6.0 in).
