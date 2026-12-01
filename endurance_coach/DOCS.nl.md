# Endurance Coach – Handleiding

🇬🇧 **English?** The English guide is on the [Documentation tab of the app](https://github.com/jobvdnoort/ha-coach/blob/main/endurance_coach/DOCS.md).

Endurance Coach is je eigen AI-coachingsteam voor zwemmen, fietsen en hardlopen. Een hoofdcoach en specialisten volgen je trainingen in intervals.icu, vragen na elke training hoe het ging, vergaderen één keer per week en maken met jou het plan voor de volgende week. Je praat met je coach via **Coach** in het zijmenu van Home Assistant (ook in de Home Assistant-app op je telefoon), en als je wilt ook via **Telegram**.

<img src="images/nl/chat.png" alt="Het Coach-paneel in Home Assistant" width="360">

**Inhoud:** [Wat heb je nodig](#wat-heb-je-nodig) · [Installatie, stap voor stap](#installatie-stap-voor-stap) · [De intake](#de-intake-kennismaken) · [Zo werkt het](#zo-werkt-het-week-na-week) · [Doelen](#doelen) · [Logboek](#logboek-blijft-jaren-bewaard) · [Meerdere gebruikers](#meerdere-gebruikers) · [Instellingen](#instellingen) · [Commando's](#commandos) · [Problemen oplossen](#problemen-oplossen)

De tabs **Info** en **Documentatie** van de app in Home Assistant zijn in het Engels; de tab **Configuratie** is Nederlands als je Home Assistant in het Nederlands staat. Voor de coach zelf (de chat en ⚙️ Instellingen) kies je bij stap 4 **Nederlands**.

## Wat heb je nodig

- **Home Assistant OS** of een **Supervised**-installatie (nodig voor apps, vroeger add-ons genoemd).
- Een **intervals.icu**-account (gratis) waar je horloge direct mee synchroniseert (bijv. Garmin, Coros, Polar, Suunto, Wahoo).
- Een **API-sleutel van een AI-aanbieder**: Anthropic (Claude), OpenAI (GPT), Google (Gemini) of Mistral. Je betaalt de aanbieder voor wat de coach gebruikt: ongeveer €1–10 per maand (zie stap 2).
- Aanrader: de **Home Assistant-app** op je telefoon, voor meldingen als je coach iets vraagt.
- Optioneel: **Telegram**, als je ook daar met je coach wilt praten.

Het instellen duurt ongeveer 15 minuten. Houd een notitie open om de sleutels in te plakken.

## Installatie, stap voor stap

### Stap 1: intervals.icu-sleutel
1. Zorg dat je horloge **direct** met intervals.icu synchroniseert (intervals.icu → **Settings** → koppel bijv. **Garmin Connect**). Activiteiten die alleen via Strava binnenkomen, kan de coach niet lezen.
2. Aanrader: zet daar ook het importeren van **wellness, slaap en HRV** aan. Dan heeft de herstelcoach die gegevens.
3. Ga in intervals.icu naar **Settings** (tandwiel of je naam) en scroll helemaal naar beneden naar **Developer Settings**.
4. Klik bij **API Key** op **View** (of **Generate** als er nog geen is) en kopieer de sleutel naar je notitie.
5. Je **Athlete ID** staat op dezelfde plek, bijv. `i123456`. Je mag ook `0` invullen: dat betekent "de eigenaar van deze sleutel".

### Stap 2: AI-sleutel
Kies één aanbieder en maak daar een API-sleutel.

| Aanbieder | Waar | Opmerking |
|---|---|---|
| **anthropic** (Claude) | console.anthropic.com → Billing (tegoed toevoegen) → API Keys → Create Key | Sleutel begint met `sk-ant-`. Hiermee is de coach het meest getest. |
| **openai** (GPT) | platform.openai.com → Billing → API keys → Create new secret key | |
| **gemini** (Google) | aistudio.google.com → Get API key | Heeft een gratis laag voor sommige modellen (met lage limieten). |
| **mistral** | console.mistral.ai → Billing → API Keys → Create new key | Europese aanbieder, het goedkoopst. |

Daarna kies je een **niveau**; de app kiest het model van de aanbieder (prijzen per 1 miljoen tokens in/uit, december 2026):

| Niveau | anthropic | openai | gemini | mistral |
|---|---|---|---|---|
| **recommended** (aanbevolen) | claude-opus-5-5 ($4/$20) | gpt-6.2-sol ($2/$10) | gemini-4-neon ($3/$15) | mistral-large ($0,70/$2,10) |
| **most capable** (krachtigst) | claude-fable-5-2 ($8/$40) | gpt-6.2-astra ($8/$40) | gemini-4-carbon ($4/$20) | mistral-large ($0,70/$2,10) |
| **cheaper** (goedkoper) | claude-sonnet-5-5 ($2/$10) | gpt-6.1-terra ($1/$5) | gemini-4-hydrogen ($1,50/$7,50) | mistral-small-latest ($0,15/$0,60) |
| **cheapest** (goedkoopst) | claude-haiku-5-5 ($0,10/$0,50) | gpt-6-luna ($0,10/$0,50) | gemini-3.5-flash-lite ($0,30/$2,50) | mistral-small-latest ($0,15/$0,60) |

Kosten per maand met **recommended**, ongeveer: Claude €5–10, GPT €3–5, Gemini €4–7, Mistral €1–2. De wekelijkse vergadering is het grootste deel; check-ins en chatberichten kosten centen. Goedkopere niveaus geven minder grondige plannen. Wil je een specifiek model, vul dan bij stap 4 het model-ID in bij **AI → Eigen model (optioneel)**; dat gaat dan voor het niveau.

### Stap 3: De app installeren
1. Klik op deze knop om de repository aan je Home Assistant toe te voegen, en klik dan op **Toevoegen**:

   [![Repository toevoegen aan je Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fjobvdnoort%2Fha-coach)

   Of met de hand: ga in Home Assistant naar **Instellingen → Apps** (oudere versies: **Add-ons**) → **App store** (**Add-on store**) → ⋮ (rechtsboven) → **Repositories**, plak `https://github.com/jobvdnoort/ha-coach`, klik op **Toevoegen** en **Sluiten**.
2. Ververs de store (⋮ → **Controleren op updates** als hij er niet tussen staat). Scroll naar **Endurance Coach** en open hem.
3. Klik op **Installeren**. Home Assistant bouwt de app op je eigen systeem; dat duurt een paar minuten.

### Stap 4: De instellingen invullen
Open de tab **Configuratie** van de app en vul in:

| Groep | Wat vul je in |
|---|---|
| **intervals.icu** | **API-sleutel** en **Atleet-ID** uit stap 1. |
| **AI** | **Aanbieder**, **API-sleutel** en **Niveau** uit stap 2. |
| **Coach** | Je **taal** (`Nederlands`) en **tijdzone** (`auto` = die van Home Assistant). |
| **Gebruikers** | Bij **Jij (de eigenaar)** je eigen gebruikersnaam in Home Assistant (Instellingen → Personen → Gebruikers). Anderen komen later (stap 8). |

Laat **Telegram** voorlopig leeg. Klik op **Opslaan**. De andere instellingen kun je laten staan; ze staan uitgelegd bij [Instellingen](#instellingen), en je kunt ze later ook in de app zelf aanpassen.

### Stap 5: De app starten
1. Ga naar de tab **Info**.
2. Zet **Starten bij opstarten**, **Watchdog** en **In zijbalk tonen** aan.
3. Klik op **Starten**. Na een paar seconden staat op de tab **Logboek** van de app `Coach panel listening on port 8099`.

### Stap 6: Kennismaken met je coach
Klik op **Coach** in het zijmenu van Home Assistant (op je telefoon: het menu ☰ in de Home Assistant-app). Je coach zegt hallo en begint meteen met de **intake**: een eerste gesprek, zoals met een nieuwe coach. Antwoord gewoon in je eigen woorden.

![Het Coach-paneel op een computer](images/nl/chat-desktop.png)

Rechtsboven opent **⚙️ Instellingen** je eigen instellingen. De knoppen boven het tekstvak zijn snelkoppelingen: 🎯 Doelen, 📅 Mijn plan, 📓 Logboek, 📊 Hoe sta ik ervoor, 📌 Vaste trainingen, 👤 Profiel, 👥 Stafvergadering, ❓ Uitleg.

### Stap 7: Meldingen op je telefoon (aanrader)
Zo weet je wanneer je coach iets vraagt (bijv. hoe je training ging):
1. Installeer de **Home Assistant-app** op je telefoon en log in op je Home Assistant.
2. Open in Coach **⚙️ Instellingen → Meldingen** en kies je telefoon. Alle telefoons die in de Home Assistant-app zijn ingelogd, staan erin.
3. Tik op **Stuur een test**: er hoort een melding op je telefoon te verschijnen.
4. Scroll naar beneden en tik op **Opslaan**.

<img src="images/nl/team-notifications.png" alt="Je coaches en je telefoon voor meldingen kiezen" width="360">

Je krijgt een melding als de coach schrijft terwijl je niet in de chat zit. Tik erop en de chat gaat open. Zit je in de chat of heb je net iets geschreven, dan komt er geen melding, en tijdens een vergadering krijg je er niet één per bericht.

### Stap 8: Een coach voor je partner (optioneel)
Iedereen in huis met een eigen Home Assistant-account kan een eigen coach krijgen. Zie [Meerdere gebruikers](#meerdere-gebruikers).

### Stap 9: Telegram (optioneel)
Wil je ook via Telegram met je coach praten? Het is hetzelfde gesprek als in Home Assistant.
1. Open Telegram en zoek **@BotFather** (de echte heeft een blauw vinkje).
2. Tik op **Start** en stuur `/newbot`.
3. BotFather vraagt een **naam**: wat je wilt, bijv. `Mijn Coach`.
4. Daarna een **gebruikersnaam**: die moet op `bot` eindigen, bijv. `jan_coach_bot`. Bezet? Probeer een andere.
5. BotFather antwoordt met je **bot-token**, een lange code zoals `7123456789:AAH4x...`. Kopieer die.
   - Kwijt? Stuur `/mybots` naar BotFather → kies je bot → **API Token**.
   - Houd het token geheim: wie het heeft, kan je bot besturen.
6. Open je nieuwe bot (BotFather geeft een link, of zoek de gebruikersnaam) en tik op **Start**. Een bot kan je pas berichten sturen als je dat één keer hebt gedaan.

   Gebruik een nieuwe bot, niet een die Home Assistant of iets anders al gebruikt.
7. Open in Coach **⚙️ Instellingen → Telegram**, plak het **Bot-token**, laat **Chat-ID** op `0` en tik op **Opslaan**.
8. Stuur je bot een bericht (bijv. `hoi`). Hij antwoordt met **"Hi! Your chat id is 123456789"**.
9. Vul dat nummer in bij **Chat-ID** en tik op **Opslaan**. Vanaf nu praat de bot alleen met jou.

<img src="images/nl/telegram.png" alt="Telegram-instellingen" width="360">

Werkt iets niet? Kijk op de tab **Logboek** van de app, en bij **⚙️ Instellingen**: daar staat wat er nog ontbreekt. Zie ook [Problemen oplossen](#problemen-oplossen).

## De intake: kennismaken
Bij de eerste start begint de hoofdcoach een **intakegesprek**, zoals een eerste afspraak met een nieuwe coach. Hij heeft je laatste 12 maanden in intervals.icu al bekeken en vraagt door op wat hij ziet. Het gesprek gaat over:

1. **Gezondheid** (het belangrijkst): de 7 standaard **PAR-Q**-gezondheidsvragen (antwoord "allemaal nee" of de nummers die "ja" zijn), pijntjes, eerdere blessures of operaties, aandoeningen (hart, astma, diabetes, bloeddruk, gewrichten) en medicijnen die je hartslag of herstel beïnvloeden (bijv. bètablokkers).
2. **Doelen en motivatie**: wat je wilt bereiken en wanneer, waarom het belangrijk voor je is, en wat eerder wel of niet werkte.
3. **Ervaring en voorkeuren**: je sportverleden, je huidige niveau, welke trainingen je leuk vindt en welke niet.
4. **Leefstijl en herstel**: zittend of fysiek werk, slaap, stress, eetgewoonten, allergieën en dieetwensen.
5. **Praktisch**: dagen per week en minuten per training, je weekschema, waar je traint en wat je hebt (sportschool, zwembad, fietstrainer), en hoe vaak en hoe je contact wilt.

Je mag elke vraag overslaan. Na de intake bekijkt het hele team je **laatste twee maanden tegen je historie van 12 maanden** en stuurt een **nulmeting**: waar je staat, wat goed gaat (en moet blijven), wat je beperkt, of je doelen realistisch zijn, en je eerste plan.

**Ontbreekt er iets?** De coach controleert je profiel op deze onderwerpen. Wat ontbreekt, vraagt hij later: één ding tegelijk, gezondheid eerst, bij een ochtendvraag of als het in een gesprek past, en niet vaker dan om de paar dagen. Alles in één keer aanvullen? Vraag de coach: "Wat wil je nog van me weten?".

Is een PAR-Q-antwoord "ja", heb je een hartaandoening of medicijnen die je hartslag of bloeddruk beïnvloeden, en heeft een arts nog geen groen licht gegeven? Dan houdt het team de intensiteit laag en raadt de coach aan eerst langs een arts te gaan. Met bètablokkers krijg je geen hartslagdoelen.

`/intake` doet de intake opnieuw (je profiel wordt dan vervangen; doelen, wedstrijden, vaste trainingen en je logboek blijven). Met `/profile <tekst>` voeg je later iets toe.

## Zo werkt het, week na week

![Een week met je coachingsteam](images/nl/week.png)

- **Na elke training** stuurt de coach je de cijfers en vraagt hoe het ging, wat je vooraf en onderweg at en dronk, en of er iets pijn doet. Antwoord gewoon in je eigen woorden. Je antwoord gaat naar het team en wordt bewaard bij de activiteit in intervals.icu (onder "— Coach log —").
- **Ochtendvraag**: op de ingestelde dagen begint de hoofdcoach een kort gesprekje ("hoe voelen de benen na zondag?"). Alles wat je vertelt (slecht geslapen, drukte, een pijntje) hoort het hele team.
- **Avondcheck**: 's avonds kijkt de coach of de trainingen van vandaag gedaan zijn. Zo niet, dan vraagt hij of alles goed is. Zeg je bijvoorbeeld "schuif hem naar morgen", dan maakt hij een aangepast plan voor je.
- **Herinnering**: geef je geen antwoord op een check-in, dan vraagt de coach het een paar uur later nog één keer. Nooit 's nachts.
- **Weekvergadering**: na je lange training op een meetingdag vergadert het team. Was er geen lange training, dan op de laatste meetingdag op de meetingtijd. Je krijgt een terugblik en een plan voor de volgende week.
- **Het plan doorlopen**: de coach laat de trainingen één voor één zien. Zeg "ok" (of tik ✅ Akkoord) en de training staat direct in je intervals.icu-kalender, als gestructureerde training voor je horloge. Stel een vraag of zeg wat je anders wilt ("10 minuten korter", "kan dit op donderdag?") en je krijgt een aangepaste versie. "De rest ook akkoord" zet de overige trainingen er in één keer in. Zonder jouw akkoord komt er niets in of uit je kalender: een goedgekeurde training vervangt alleen de vorige versie van dezelfde training (zelfde dag, zelfde sport). Blijven er trainingen uit je vorige plan over, dan vraagt de coach of ze mogen blijven staan. `/herstel` (of `/restore`, of gewoon "zet mijn trainingen terug") zet terug wat de coach heeft vervangen.
- **Plan aanpassen**: kan altijd, ook als het al in je kalender staat. Zeg het gewoon ("deze week geen woensdag"), gebruik `/change <wat>`, of tik op **✏️ Plan aanpassen**. Bij akkoord worden de oude trainingen vanaf vandaag vervangen; voorbije dagen blijven staan.

<img src="images/nl/plan.png" alt="Het plan voor volgende week training voor training doornemen" width="360">

### Vaste, flexibele en optionele trainingen
Vertel de coach je weekschema in de intake of later met `/profile`, bijvoorbeeld:

```
ma of di: 1 training (flexibel)
wo of do: 1 training (flexibel)
vr: rondje met collega's (vast)
za of zo: lange duurloop
weekend: rustige loop, alleen als de belasting het toelaat (optioneel)
```

- **Vast** verandert nooit. Instellen met `/fixed`, bijv. `/fixed vrijdag rondje met collega's, 35 min op 6:15/km`. Ze komen in elk plan (gemarkeerd 📌) en het team plant eromheen. `/fixed` toont ze, `/fixed remove 1` verwijdert er een.
- **Flexibel** staat in het plan als bijv. *ma 30 nov – di 1 dec 🔀* en komt op de eerste dag in je kalender. Niet gedaan? Dan schuift de coach hem op de **ochtendtijd** door naar de volgende dag en laat het je weten.
- **Optioneel** staat er als *❔ optioneel* met een voorwaarde. Die ochtend kijkt de herstelcoach naar je vorm, HRV, slaap en recente trainingen en stuurt ✅ doen of ⏸️ overslaan.

### Tempo's
Voor hardloopschema's kiezen de coaches tempo's op basis van wat je echt loopt: al je runs van de laatste 3 weken (tempo, RPE, gevoel, je check-ins) en je tempozones uit intervals.icu. Hoe trainingsstappen worden ingesteld (tempo, vermogen of hartslag, als zone of als bereik) kies je per sport bij **Trainingsdoelen**.

### Voorkeuren
Wat je de coach als blijvende voorkeur vertelt ("geen hartslagadvies", "altijd tempo", "mijn rustige runs zijn rond 6:00/km") wordt in je profiel bewaard en gaat voor de standaardinstellingen van de coaches. `/profile` laat zien wat er bewaard is.

## Doelen
Niet iedereen traint voor een wedstrijd. Een doel kan een wedstrijd zijn, maar ook afvallen, fitter worden, een snellere 5 km, een lagere rusthartslag of drie keer per week trainen.

- Vertel het de coach in een gewoon bericht ("ik wil voor de zomer 5 kilo afvallen"), in de intake, of met `/goals <doel>`.
- **SMART**: doelen die geen wedstrijd zijn, worden getoetst: **S**pecifiek (wat precies), **M**eetbaar (een maat met een start- en doelwaarde), **A**cceptabel (past in je leven en jij gaat akkoord), **R**ealistisch (haalbaar met je tijd, niveau en cijfers, bijv. 0,5–1% lichaamsgewicht per week afvallen) en **T**ijdgebonden (een start- en einddatum). Is een doel nog niet SMART ("fitter worden"), dan doet de coach een voorstel ("5 km hardlopen zonder te stoppen in minder dan 30 minuten, vóór 1 maart, gemeten met een 5 km-test") met drie knoppen: **✅ Neem dit voorstel over**, **✏️ Ik pas het aan** of **Laat mijn doel zo**.
- **Startmeting**: bij een nieuw doel legt de coach vast waar je begint, met je cijfers uit intervals.icu: gewicht, rusthartslag, HRV, fitheid (CTL), FTP, drempeltempo's, uren en trainingen per week (wat relevant en beschikbaar is). Staat iets niet in intervals.icu (bijv. je gewicht), dan vraagt hij ernaar.
- **Starttest**: bij fitheid- en prestatiedoelen stelt de coach een eenvoudige test voor (bijv. 5 km in een stevig, gelijkmatig tempo) en plant hem in. Na 6–8 weken volgt een herhaling.
- Nieuwe metingen kun je altijd doorgeven ("ik woog vanochtend 82,5"); ze worden bij het doel bewaard.
- `/goals` (of `/doelen`, of 🎯 Doelen in het zijmenu) toont per doel de start → nu en je metingen. `/goals done 2` markeert doel 2 als behaald, `/goals remove 2` verwijdert het.

### Wedstrijden
Wedstrijden komen na jouw akkoord als echte wedstrijd in je intervals.icu-kalender (A = hoofddoel, B = belangrijk, C = trainingswedstrijd).
- `/races` toont je wedstrijden en het aantal dagen tot de start.
- `/races Bruggenloop 15 km op 13 december, doel 1:15, hoofddoel` voegt toe of wijzigt; `/races remove 2` verwijdert (ook uit de kalender als de bot hem erin zette).
- Een wedstrijd die al in intervals.icu staat, wordt gekoppeld, niet dubbel aangemaakt.

## Logboek (blijft jaren bewaard)
Wat er over langere tijd toe doet, komt in je **logboek** en blijft daar, jarenlang:
- **Blessures en ziekte**, **welzijn** (een periode slecht slapen of stress), **afwezigheid** (vakantie, een drukke week, met een einddatum) en **privézaken**: *actief* zolang het speelt. Alle coaches zien het, het plan past zich aan (minder belasting bij een blessure, geen trainingen in je vakantie) en de coach vraagt na een paar dagen hoe het gaat. Is het over, dan gaat het naar de geschiedenis; zo herkent de coach een klacht die terugkomt.
- **Lessen**: wat voor jou werkt en wat niet, bijv. "2 gels per uur op lange ritten werkt goed" of "kniepijn na meer dan 3 zware weken". Die blijven altijd in beeld.

De coach vult het logboek vanzelf uit je gesprekken, ochtendvragen en check-ins; je krijgt dan een kort "📓 In je logboek: …". De eerste keer start hij het met wat hij al wist (je check-ins van het afgelopen jaar, notities en profiel). `/log` (of `/logboek`, of 📓 Logboek in het zijmenu) toont het, met een knop **✅ Opgelost** per actief punt. Zelf iets toevoegen: `/log vakantie 20 t/m 27 juli`.

## Meerdere gebruikers
Iedereen in huis met een eigen Home Assistant-account kan een eigen coach krijgen, bijvoorbeeld je partner. Ieder heeft een eigen gesprek, eigen gegevens (profiel, doelen, logboek, plannen) en eigen instellingen, en ziet alleen die van zichzelf. Beheerder zijn is niet nodig.

**Als eigenaar:**
1. Open de tab **Configuratie** van de app, groep **Gebruikers**.
2. Controleer dat bij **Jij (de eigenaar)** je eigen gebruikersnaam staat.
3. Voeg bij **Andere gebruikers** de gebruikersnaam van je partner toe (Instellingen → Personen → Gebruikers → open de persoon: **Gebruikersnaam**).
4. **AI-sleutel delen**: aan = de anderen gebruiken jouw AI-sleutel (de kosten lopen via jouw account); ze kunnen ook een eigen sleutel invullen. Uit = ze moeten een eigen sleutel gebruiken.
5. Klik op **Opslaan** en herstart de app (tab **Info** → **Herstarten**).

**Je partner:**
1. Heeft een eigen **intervals.icu**-account en -sleutel nodig (stap 1).
2. Opent **Coach** in het zijmenu. De eerste keer gaan de instellingen open, met een welkom.
3. Plakt de intervals.icu-**API-sleutel**, tikt op **Verbinding testen**, kiest de AI-sleutel (gedeeld of eigen), de taal, de coaches en een telefoon voor meldingen, en tikt op **Opslaan**.
4. De coach zegt hallo in de chat en begint met de intake.

<img src="images/nl/setup.png" alt="De eerste keer instellen voor een nieuwe gebruiker" width="360">

Wie niet in de lijst staat, ziet dat hij nog geen coach heeft:

<img src="images/nl/no-access.png" alt="Iemand zonder coach" width="360">

Haal je iemand uit de lijst, dan stopt zijn coach, maar blijven zijn gegevens bewaard (in `/data/athletes/`), voor als je hem terugzet.

## Instellingen
Elke instelling heeft ook een korte uitleg op de tab Configuratie zelf (in het Engels). Alles behalve **AI** en **Gebruikers** pas je ook in de app aan: **⚙️ Instellingen**.

| Groep | Instelling | Betekenis |
|---|---|---|
| **intervals.icu** (verplicht) | API-sleutel, Atleet-ID | Uit intervals.icu → Settings → Developer Settings. Atleet-ID `0` = de eigenaar van de sleutel. |
| | Notities naar intervals.icu schrijven | Je check-in-antwoorden bewaren in de beschrijving van de activiteit. |
| **AI** (verplicht) | Aanbieder, API-sleutel | `anthropic`, `openai`, `gemini` of `mistral`. |
| | Niveau | `recommended`, `most capable`, `cheaper` of `cheapest`; zie stap 2 voor het model per aanbieder. |
| | Eigen model | Optioneel: een model-ID van de aanbieder in plaats van het niveau. |
| **Telegram** (optioneel) | Bot-token, Chat-ID | Zie stap 9. Leeg = alleen via Home Assistant. |
| **Coach** | Taal | English, Nederlands, Deutsch, Français, Español of Italiano. De coaches schrijven in die taal; in het Nederlands zijn ook knoppen, kalendernotities en datums Nederlands. |
| | Tijdzone | `auto` = de tijdzone van Home Assistant. |
| **Team** | | Je coaches: `analyst` (sportwetenschapper), `recovery` (herstel), `nutrition` (voeding), `swim`, `bike`, `run`, `triathlon`, `strength` (kracht & mobiliteit), `mental` (mentaal). De hoofdcoach is er altijd. Minder coaches = goedkopere vergaderingen. |
| **Meetingdagen** | | Op deze dagen vergadert het team direct na je lange training (standaard za en zo). |
| **Dagen voor de ochtendvraag** | | Ochtenden waarop de hoofdcoach vraagt hoe het gaat (standaard ma en do). Leeg = uit. |
| **Planning** | Meetingtijd zonder lange training | Kwam er geen lange training binnen, dan begint de vergadering op de laatste meetingdag op deze tijd (standaard 19:00). |
| | Lange training (minuten) | `0` (standaard) = automatisch: 80% van je gebruikelijke langste training per week over de laatste 8 weken. Of een vast aantal minuten. |
| | Ochtendtijd | Dan schuiven flexibele trainingen door en krijgen optionele trainingen hun advies (standaard 08:00). |
| | Tijd ochtendvraag | Standaard 08:00. |
| | Avondcheck | Tijd waarop de coach kijkt of de trainingen van vandaag gedaan zijn (standaard 21:30). Leeg = uit. |
| | Herinnering na (uren) | Na zoveel uur zonder antwoord vraagt de coach het nog één keer (standaard 3; nooit tussen 22:00 en 08:00). `0` = uit. |
| | Planbespreking | `session by session` (standaard): de trainingen één voor één. `all at once`: het hele plan met vinkjes. |
| | Nieuwe activiteiten checken elke (minuten) | Standaard 25. |
| **Trainingsdoelen** | Zwemmen, Fietsen, Hardlopen | Hoe trainingsstappen worden ingesteld: tempo (zwemmen per 100 m, lopen per km), vermogen (fietsen, % van FTP) of hartslag, als **zone** (bijv. `Z2 Pace`) of **bereik** (bijv. `4:45-5:00/km Pace`). Standaard: zwemmen tempozone, fietsen vermogensbereik, lopen tempobereik. |
| | Hartslagadvies | Uit = geen hartslagdoelen, -grenzen of -advies. De coaches gebruiken hartslag en HRV wel stil als signaal van vermoeidheid of ziekte. |
| **Geen check-in voor** | | Activiteitsoorten zonder check-in (bijv. `Walk`). |
| **Meldingen in de Home Assistant-app** | Meldingsdienst | Bijv. `mobile_app_pixel_8`. Makkelijker te kiezen bij ⚙️ Instellingen in het paneel. |
| **Gebruikers** | Jij, Andere gebruikers, AI-sleutel delen | Zie *Meerdere gebruikers*. |

## Commando's
Commando's werken in het zijmenu (de knoppen boven het tekstvak, of typ ze) en in Telegram (tik op **/** of de menuknop voor de lijst met uitleg).

| Commando | Wat het doet |
|---|---|
| `/plan` | Het huidige plan tonen. |
| `/change <wat>` | Het plan aanpassen, bijv. `/change rustige runs iets sneller`. |
| `/goals` of `/doelen` | Je doelen en voortgang; `/goals <doel>` voegt er een toe. |
| `/log` of `/logboek` | Je logboek; `/log <wat>` voegt iets toe. |
| `/races` | Je wedstrijden; `/races <omschrijving>` voegt toe of wijzigt. |
| `/fixed` | Je vaste wekelijkse trainingen; `/fixed <omschrijving>` voegt toe. |
| `/status` | Fitheid, vermoeidheid, vorm en het volume van deze week. |
| `/profile` | Wat de coach van je weet; `/profile <tekst>` voegt iets toe. |
| `/meeting` | De weekvergadering nu houden (terugblik + nieuw plan). Loopt je plan nog een paar dagen (midden in de week), dan is het een **check**: het team kijkt hoe je week gaat, je plan blijft staan en je krijgt hooguit een voorstel voor een aanpassing (✅ Aanpassen / 👍 Laat maar zo). `/meeting nieuw` maakt toch een nieuw plan. |
| `/checkin` | Opnieuw inchecken over je laatste training. |
| `/skip` | De openstaande check-in overslaan. |
| `/intake` | De intake opnieuw doen. |
| `/help` | Alle uitleg in het kort. |

Elk ander bericht gaat naar de hoofdcoach. Zolang er een check-in openstaat, telt je volgende bericht als antwoord; gebruik `/skip` om over iets anders te praten.

## Updates en je gegevens
- Alles (profiel, doelen, logboek, plannen, check-ins, het gesprek) staat in de datamap van de app en gaat mee in de **back-ups** van Home Assistant. Dat van andere gebruikers staat in een eigen map per persoon (`/data/athletes/`).
- Bij een **update** blijven je gegevens en instellingen staan. Verandert de indeling van de instellingen, dan zet de app ze bij de eerste start zelf om. Maak voor de zekerheid vóór een update een back-up.
- **Verwijder je de app**, dan worden ook je gegevens gewist. Zet bij opnieuw installeren een back-up terug.

## Privacy en veiligheid
- Je gegevens staan lokaal in Home Assistant. Voor elke vraag aan de coach stuurt de app de benodigde gegevens naar de **AI-aanbieder** die je kiest: je trainingsdata en wellness uit intervals.icu, je profiel (ook gezondheidsinformatie), je doelen, je logboek en je berichten. Lees het privacybeleid van je aanbieder.
- Berichten via Telegram gaan via de servers van Telegram. Het chatvenster in Home Assistant loopt via je eigen Home Assistant (en via de cloud als je die gebruikt om op afstand in te loggen, bijv. Nabu Casa).
- De coach is **geen arts** en geeft geen medisch advies. Bij pijn, ziekte of twijfel: ga naar een arts of fysiotherapeut.

## Problemen oplossen
- **De app start niet of stopt meteen**: kijk op de tab **Logboek** van de app.
- **Het paneel vraagt om instellingen**: vul je intervals.icu-sleutel in bij ⚙️ Instellingen (en een AI-sleutel als die niet gedeeld wordt).
- **"Je hebt nog geen coach"**: de beheerder moet je gebruikersnaam toevoegen bij Configuratie → Gebruikers → Andere gebruikers.
- **Na de update ziet de verkeerde persoon het bestaande gesprek**: vul bij Configuratie → Gebruikers → Jij je eigen gebruikersnaam in en herstart de app.
- **"API key was rejected"**: de sleutel van intervals.icu of de AI-aanbieder klopt niet, of er is geen tegoed.
- **De Telegram-bot antwoordt niet**: is de app gestart? Wat zegt ⚙️ Instellingen → Telegram? Klopt het Chat-ID? Gebruikt een andere app of computer hetzelfde bot-token? Dat kan maar op één plek tegelijk.
- **Geen check-in na een training**: activiteiten die alleen via Strava in intervals.icu komen, zijn niet via de API beschikbaar. Koppel je horloge direct aan intervals.icu. Bij de eerste start slaat de bot bestaande activiteiten over en checkt hij alleen in bij nieuwe.
- **Workouts zien er raar uit op je horloge**: controleer na het eerste plan één training in intervals.icu.
- **Coach niet in het zijmenu**: zet **In zijbalk tonen** aan op de tab Info.
