# Endurance Coach

🇳🇱 **Nederlands** hieronder · 🇬🇧 **English** further down this page

---

# 🇳🇱 Handleiding

Endurance Coach is je eigen AI-coachingsteam voor zwemmen, fietsen en hardlopen. Een hoofdcoach en specialisten volgen je trainingen in intervals.icu, vragen na elke training hoe het ging, vergaderen één keer per week en maken met jou het plan voor de volgende week. Je praat met je coach via **Coach** in het zijmenu van Home Assistant, en als je wilt ook via **Telegram**; dat is hetzelfde gesprek. Meerdere mensen in huis kunnen elk een eigen coach hebben (zie *Meerdere gebruikers*).

## Wat heb je nodig

- Een **intervals.icu**-account (gratis) waar je horloge direct mee synchroniseert (bijv. Garmin, Coros, Polar, Suunto, Wahoo).
- Een **API-sleutel van een AI-aanbieder**: Anthropic (Claude), OpenAI (GPT), Google (Gemini) of Mistral. Je betaalt de aanbieder voor wat de coach gebruikt: ongeveer €1–10 per maand, afhankelijk van de aanbieder (zie stap 3).
- Optioneel: **Telegram** op je telefoon, om ook daar met je coach te praten. Zonder Telegram praat je in Home Assistant en krijg je meldingen via de Home Assistant-app.

Het instellen duurt ongeveer 10 minuten. Houd een notitie open om de codes in te plakken.

## Instellen

### 1. Telegram-bot (optioneel)
Wil je alleen in Home Assistant met je coach praten (met meldingen via de Home Assistant-app)? Sla deze stap dan over.

1. Open Telegram en zoek **@BotFather** (de echte heeft een blauw vinkje).
2. Tik op **Start** en stuur `/newbot`.
3. BotFather vraagt een **naam**: wat je wilt, bijv. `Mijn Coach`.
4. Daarna een **gebruikersnaam**: die moet op `bot` eindigen, bijv. `jan_coach_bot`. Bezet? Probeer een andere.
5. BotFather antwoordt met je **bot-token**, een lange code zoals `7123456789:AAH4x...`. Kopieer die.
   - Kwijt? Stuur `/mybots` naar BotFather → kies je bot → **API Token**.
   - Houd het token geheim: wie het heeft, kan je bot besturen.
6. Open je nieuwe bot (BotFather geeft een link, of zoek de gebruikersnaam) en tik op **Start**. Een bot kan je pas berichten sturen als je dat één keer hebt gedaan.

Gebruik een nieuwe bot, niet een die Home Assistant of iets anders al gebruikt. Je **chat-ID** komt later (stap 5): de bot vertelt het je.

### 2. intervals.icu (API-sleutel en atleet-ID)
1. Log in op intervals.icu en ga naar **Settings** (tandwiel of je naam).
2. Scroll helemaal naar beneden naar **Developer Settings**.
3. Klik bij **API Key** op **View** (of **Generate** als er nog geen is) en kopieer de sleutel.
4. Je **Athlete ID** staat op dezelfde plek, bijv. `i123456`. Je mag ook `0` invullen: dat betekent "de eigenaar van deze sleutel".
5. Aanrader: zet onder **Settings** bij je horlogemerk (bijv. **Garmin Connect**) het importeren van wellness, slaap en HRV aan. Dan heeft de herstelcoach die gegevens.

### 3. AI-sleutel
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

Kosten per maand met **recommended**, ongeveer: Claude €5–10, GPT €3–5, Gemini €4–7, Mistral €1–2. De wekelijkse vergadering is het grootste deel; check-ins en chatberichten kosten centen. Goedkopere niveaus geven minder grondige plannen. Wil je een specifiek model, vul dan het model-ID in bij **AI → Eigen model**; dat gaat dan voor het niveau.

### 4. De app installeren
1. In Home Assistant: **Instellingen → Apps** (oudere versies: **Add-ons**) → **App store** → ⋮ (rechtsboven) → **Repositories**, en voeg `https://github.com/jobvdnoort/ha-coach` toe.
2. Open **Endurance Coach** in de store en klik op **Installeren**. Home Assistant bouwt de app op je eigen systeem; dat duurt een paar minuten.

### 5. Instellen en starten
1. Open de tab **Configuratie** en vul in:
   - **intervals.icu** → API-sleutel en Atleet-ID (stap 2)
   - **AI** → aanbieder, API-sleutel (stap 3) en niveau
   - **Coach** → je taal (bijv. Nederlands) en tijdzone (`auto` = die van Home Assistant)
   - **Gebruikers** → bij **Jij** je eigen gebruikersnaam in Home Assistant (en bij **Andere gebruikers** wie er nog meer een coach krijgt, zie *Meerdere gebruikers*)
   - Alleen met Telegram: **Telegram** → Bot-token (stap 1). Laat **Chat-ID** voorlopig op `0`.

   Klik op **Opslaan**. De andere instellingen kun je laten staan; ze staan hieronder uitgelegd, en je kunt ze later ook aanpassen bij ⚙️ Instellingen in het paneel.
2. Ga naar de tab **Info**, zet **In zijbalk tonen** aan en klik op **Starten**.
3. Open **Coach** in het zijmenu. De coach zegt hallo en begint met de intake. Kies bij ⚙️ Instellingen → Meldingen je telefoon als je een melding wilt krijgen als de coach iets vraagt.
4. Alleen met Telegram: stuur je bot een bericht (bijv. `hoi`). Hij antwoordt met **"Hi! Your chat id is 123456789"**. Vul dat nummer in bij ⚙️ Instellingen → Telegram → Chat-ID (of op de tab Configuratie, en herstart dan de app) en sla op. Vanaf nu praat de bot alleen met jou; het gesprek is hetzelfde als in het zijmenu.

Werkt iets niet? Kijk op de tab **Log**, en bij ⚙️ Instellingen: daar staat wat er nog ontbreekt. Zie ook **Problemen oplossen** onderaan.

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

- **Na elke training** stuurt de coach je de cijfers en vraagt hoe het ging, wat je vooraf en onderweg at en dronk, en of er iets pijn doet. Antwoord gewoon in je eigen woorden. Je antwoord gaat naar het team en wordt bewaard bij de activiteit in intervals.icu (onder "— Coach log —").
- **Ochtendvraag**: op de ingestelde dagen begint de hoofdcoach een kort gesprekje ("hoe voelen de benen na zondag?"). Alles wat je vertelt (slecht geslapen, drukte, een pijntje) hoort het hele team.
- **Avondcheck**: 's avonds kijkt de coach of de trainingen van vandaag gedaan zijn. Zo niet, dan vraagt hij of alles goed is. Zeg je bijvoorbeeld "schuif hem naar morgen", dan maakt hij een aangepast plan voor je.
- **Herinnering**: geef je geen antwoord op een check-in, dan vraagt de coach het een paar uur later nog één keer. Nooit 's nachts.
- **Weekvergadering**: na je lange training op een meetingdag vergadert het team. Was er geen lange training, dan op de laatste meetingdag op de meetingtijd. Je krijgt een terugblik en een plan voor de volgende week.
- **Het plan doorlopen**: de coach laat de trainingen één voor één zien. Zeg "ok" (of tik ✅ Akkoord) en de training staat direct in je intervals.icu-kalender, als gestructureerde training voor je horloge. Stel een vraag of zeg wat je anders wilt ("10 minuten korter", "kan dit op donderdag?") en je krijgt een aangepaste versie. "De rest ook akkoord" zet de overige trainingen er in één keer in. Zonder jouw akkoord komt er niets in of uit je kalender: een goedgekeurde training vervangt alleen de vorige versie van dezelfde training (zelfde dag, zelfde sport). Blijven er trainingen uit je vorige plan over, dan vraagt de coach of ze mogen blijven staan. `/herstel` (of `/restore`, of gewoon "zet mijn trainingen terug") zet terug wat de coach heeft vervangen.
- **Plan aanpassen**: kan altijd, ook als het al in je kalender staat. Zeg het gewoon ("deze week geen woensdag"), gebruik `/change <wat>`, of tik op **✏️ Plan aanpassen**. Bij akkoord worden de oude trainingen vanaf vandaag vervangen; voorbije dagen blijven staan.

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

## Coach in het zijmenu van Home Assistant
De app zet **Coach** in het zijmenu van Home Assistant (zet **In zijbalk tonen** aan op de tab Info als je het niet ziet). Daar praat je met je coach. Gebruik je ook Telegram, dan is het hetzelfde gesprek:
- Wat de coach stuurt en wat jij in Telegram schrijft, staat er ook (vanaf versie 0.11; Telegram laat bots geen oudere berichten teruglezen).
- Wat je daar typt, wordt verwerkt alsof je het in Telegram stuurde, en verschijnt in Telegram als "🏠 Jij (in Home Assistant): …". Knoppen werken op beide plekken.
- De knoppen boven het tekstvak zijn snelkoppelingen met een korte uitleg: 🎯 Doelen, 📅 Mijn plan, 📓 Logboek, 📊 Hoe sta ik ervoor, 📌 Vaste trainingen, 👤 Profiel, 👥 Stafvergadering, ❓ Uitleg.
- Werkt ook in de Home Assistant-app op je telefoon.
- Rechtsboven zit **⚙️ Instellingen**: daar pas je je eigen instellingen aan (intervals.icu, team, dagen en tijden, trainingsdoelen, meldingen, Telegram). Voor de eigenaar zijn dat dezelfde instellingen als op de tab Configuratie.

## Meerdere gebruikers
Iedereen in huis met een eigen Home Assistant-account kan een eigen coach krijgen, bijvoorbeeld je partner. Ieder heeft een eigen gesprek, eigen gegevens (profiel, doelen, logboek, plannen) en eigen instellingen, en ziet alleen die van zichzelf.

1. Ga naar de tab **Configuratie** van de app, groep **Gebruikers**:
   - **Jij (de eigenaar)**: je eigen gebruikersnaam in Home Assistant. Het bestaande gesprek en de instellingen op de tab Configuratie zijn van jou. Laat je het leeg, dan is dat het eigenaar-account van Home Assistant.
   - **Andere gebruikers**: de gebruikersnaam van je partner (en wie er nog meer een coach krijgt). Je vindt gebruikersnamen bij Instellingen → Personen → Gebruikers.
   - **AI-sleutel delen**: aan = de anderen gebruiken jouw AI-sleutel (de kosten lopen via jouw account). Ze kunnen in hun instellingen ook een eigen sleutel invullen. Uit = ze moeten een eigen sleutel gebruiken.
2. Sla op en herstart de app.
3. Je partner opent **Coach** in het zijmenu (ook als ze geen beheerder is) en vult bij ⚙️ Instellingen haar eigen intervals.icu-sleutel in (een eigen intervals.icu-account is nodig), kiest haar coaches en eventueel een telefoon voor meldingen, en slaat op. De coach zegt hallo en begint met de intake.

Iemand die niet in de lijst staat, ziet in het zijmenu de melding dat hij nog geen coach heeft. Haal je iemand uit de lijst, dan stopt zijn coach, maar blijven zijn gegevens bewaard (in `/data/athletes/`), voor als je hem terugzet.

## Meldingen in de Home Assistant-app
Kies bij ⚙️ Instellingen → Meldingen je telefoon (alle telefoons waarop de Home Assistant-app is ingelogd, staan erin) en tik op **Stuur een test**. Als de coach je iets stuurt terwijl je niet in de chat zit, bijvoorbeeld de vraag hoe je training ging, krijg je een melding; tik erop en de chat gaat open. Zit je in de chat of heb je net iets geschreven, dan komt er geen melding, en tijdens een vergadering krijg je er niet één per bericht.

## Instellingen
Elke instelling heeft ook een korte uitleg op de tab Configuratie zelf.

| Groep | Instelling | Betekenis |
|---|---|---|
| **intervals.icu** (verplicht) | API-sleutel, Atleet-ID | Uit intervals.icu → Settings → Developer Settings. Atleet-ID `0` = de eigenaar van de sleutel. |
| | Notities naar intervals.icu schrijven | Je check-in-antwoorden bewaren in de beschrijving van de activiteit. |
| **AI** (verplicht) | Aanbieder, API-sleutel | `anthropic`, `openai`, `gemini` of `mistral`. |
| | Niveau | `recommended`, `most capable`, `cheaper` of `cheapest`; zie stap 3 voor het model per aanbieder. |
| | Eigen model | Optioneel: een model-ID van de aanbieder in plaats van het niveau. |
| **Telegram** (optioneel) | Bot-token, Chat-ID | Zie stap 1 en 5. Leeg = alleen via Home Assistant. |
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
- **De app start niet of stopt meteen**: kijk op de tab **Log**.
- **Het paneel vraagt om instellingen**: vul je intervals.icu-sleutel in bij ⚙️ Instellingen (en een AI-sleutel als die niet gedeeld wordt).
- **"Je hebt nog geen coach"**: de beheerder moet je gebruikersnaam toevoegen bij Configuratie → Gebruikers → Andere gebruikers.
- **Na de update ziet de verkeerde persoon het bestaande gesprek**: vul bij Configuratie → Gebruikers → Jij je eigen gebruikersnaam in en herstart de app.
- **"API key was rejected"**: de sleutel van intervals.icu of de AI-aanbieder klopt niet, of er is geen tegoed.
- **De Telegram-bot antwoordt niet**: is de app gestart? Wat zegt ⚙️ Instellingen → Telegram? Klopt het Chat-ID? Gebruikt een andere app of computer hetzelfde bot-token? Dat kan maar op één plek tegelijk.
- **Geen check-in na een training**: activiteiten die alleen via Strava in intervals.icu komen, zijn niet via de API beschikbaar. Koppel je horloge direct aan intervals.icu. Bij de eerste start slaat de bot bestaande activiteiten over en checkt hij alleen in bij nieuwe.
- **Workouts zien er raar uit op je horloge**: controleer na het eerste plan één training in intervals.icu.
- **Coach niet in het zijmenu**: zet **In zijbalk tonen** aan op de tab Info.

---

# 🇬🇧 Guide

Endurance Coach is your own AI coaching staff for swimming, cycling and running. A head coach and specialists follow your training in intervals.icu, ask after every session how it went, meet once a week and plan your next week with you. You talk to your coach in **Coach** in the Home Assistant sidebar, and if you like in **Telegram** too; it's the same conversation. Several people in a household can each have their own coach (see *Several users*).

## What you need

- An **intervals.icu** account (free) that your watch syncs to directly (e.g. Garmin, Coros, Polar, Suunto, Wahoo).
- An **API key from an AI provider**: Anthropic (Claude), OpenAI (GPT), Google (Gemini) or Mistral. You pay the provider for what the coach uses: roughly €1–10 a month depending on the provider (see step 3).
- Optional: **Telegram** on your phone, to talk to your coach there too. Without Telegram you chat in Home Assistant and get notifications through the Home Assistant app.

Setting up takes about 10 minutes. Keep a note open to paste the codes into.

## Setup

### 1. Telegram bot (optional)
Only want to talk to your coach in Home Assistant (with notifications through the Home Assistant app)? Then skip this step.

1. Open Telegram and search for **@BotFather** (the real one has a blue check mark).
2. Tap **Start** and send `/newbot`.
3. BotFather asks for a **name**: anything you like, e.g. `My Coach`.
4. Then a **username**: it must end in `bot`, e.g. `jan_coach_bot`. Taken? Try another.
5. BotFather replies with your **bot token**, a long code like `7123456789:AAH4x...`. Copy it.
   - Lost it? Send `/mybots` to BotFather → choose your bot → **API Token**.
   - Keep the token secret: anyone with it can control your bot.
6. Open your new bot (BotFather links to it, or search its username) and tap **Start**. A bot can only message you after you've done this once.

Use a new bot, not one Home Assistant or something else already uses. Your **chat ID** comes later (step 5): the bot tells you.

### 2. intervals.icu (API key and athlete ID)
1. Log in at intervals.icu and go to **Settings** (gear icon or your name).
2. Scroll all the way down to **Developer Settings**.
3. Next to **API Key**, click **View** (or **Generate** if there is none yet) and copy the key.
4. Your **Athlete ID** is shown in the same place, e.g. `i123456`. You can also use `0`, which means "the owner of this key".
5. Recommended: under **Settings**, for your watch brand (e.g. **Garmin Connect**), turn on the import of wellness, sleep and HRV, so the recovery coach gets that data.

### 3. AI key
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
| **recommended** | claude-opus-5-5 ($4/$20) | gpt-6.2-sol ($2/$10) | gemini-4-neon ($3/$15) | mistral-large ($0.70/$2.10) |
| **most capable** | claude-fable-5-2 ($8/$40) | gpt-6.2-astra ($8/$40) | gemini-4-carbon ($4/$20) | mistral-large ($0.70/$2.10) |
| **cheaper** | claude-sonnet-5-5 ($2/$10) | gpt-6.1-terra ($1/$5) | gemini-4-hydrogen ($1.50/$7.50) | mistral-small-latest ($0.15/$0.60) |
| **cheapest** | claude-haiku-5-5 ($0.10/$0.50) | gpt-6-luna ($0.10/$0.50) | gemini-3.5-flash-lite ($0.30/$2.50) | mistral-small-latest ($0.15/$0.60) |

Rough monthly cost with **recommended**: Claude €5–10, GPT €3–5, Gemini €4–7, Mistral €1–2. The weekly meeting is the biggest part; check-ins and chat messages cost cents. Cheaper levels give less thorough plans. Want a specific model? Put its ID in **AI → Own model**; it overrides the level.

### 4. Install the app
1. In Home Assistant: **Settings → Apps** (older versions: **Add-ons**) → **App store** → ⋮ (top right) → **Repositories**, and add `https://github.com/jobvdnoort/ha-coach`.
2. Open **Endurance Coach** in the store and click **Install**. Home Assistant builds the app on your own system; that takes a few minutes.

### 5. Configure and start
1. Open the **Configuration** tab and fill in:
   - **intervals.icu** → API key and Athlete ID (step 2)
   - **AI** → provider, API key (step 3) and level
   - **Coach** → your language and timezone (`auto` = the one of Home Assistant)
   - **Users** → under **You** your own Home Assistant username (and under **Other users** anyone else who gets a coach, see *Several users*)
   - Only with Telegram: **Telegram** → Bot token (step 1). Leave **Chat ID** at `0` for now.

   Click **Save**. You can leave the other settings as they are; they're explained below, and you can also change them later under ⚙️ Settings in the panel.
2. Go to the **Info** tab, turn on **Show in sidebar** and click **Start**.
3. Open **Coach** in the sidebar. The coach says hello and starts the intake. Pick your phone under ⚙️ Settings → Notifications if you want a notification when the coach asks something.
4. Only with Telegram: send your bot a message (e.g. `hi`). It replies with **"Hi! Your chat id is 123456789"**. Put that number in ⚙️ Settings → Telegram → Chat ID (or on the Configuration tab, then restart the app) and save. From then on the bot only talks to you; it's the same conversation as in the sidebar.

Something not working? Look at the **Log** tab, and at ⚙️ Settings: it shows what's still missing. See also **Troubleshooting** at the bottom.

## The intake: getting to know you
On first start the head coach opens an **intake conversation**, like a first meeting with a new coach. It has already looked at your last 12 months in intervals.icu and asks about what it sees. It covers:

1. **Health** (most important): the 7 standard **PAR-Q** health questions (answer "all no" or the numbers that are yes), pains, earlier injuries or operations, medical conditions (heart, asthma, diabetes, blood pressure, joints) and medication that affects your heart rate or recovery (e.g. beta blockers).
2. **Goals and motivation**: what you want to achieve and by when, why it matters to you, and what worked or didn't before.
3. **Experience and preferences**: your sport history, current level, which kinds of training you enjoy and which you don't.
4. **Lifestyle and recovery**: desk or physical work, sleep, stress, eating habits, allergies and diet wishes.
5. **Practical**: days per week and minutes per session, your weekly template, where you train and what you have (gym, pool, home trainer), and how often and how you want contact.

You can skip any question. After the intake the whole staff reviews your **last two months against your 12-month history** and sends a **baseline assessment**: where you stand, what's going well (and should stay), what limits you, whether your goals are realistic, and your first plan.

**Missing something?** The coach checks your profile against these topics. What's missing, it asks later: one thing at a time, health first, in a morning check-in or when it fits in a conversation, and not more than once every few days. Want to fill it in at once? Ask the coach: "What do you still want to know about me?".

Is a PAR-Q answer "yes", do you have a heart condition or medication that affects your heart rate or blood pressure, and has no doctor cleared you yet? Then the staff keeps the intensity low and the coach advises you to see a doctor first. With beta blockers you get no heart-rate targets.

`/intake` redoes the intake (your profile is then replaced; goals, races, fixed sessions and your logbook stay). `/profile <text>` adds something later.

## How it works, week by week

- **After every training** the coach sends you the numbers and asks how it went, what you ate and drank before and during, and whether anything hurts. Just answer in your own words. Your answer goes to the team and is saved with the activity in intervals.icu (under "— Coach log —").
- **Morning check-in**: on the set days the head coach starts a short conversation ("how do the legs feel after Sunday?"). Everything you share (bad sleep, a busy week, a niggle) reaches the whole team.
- **Evening check**: in the evening the coach looks whether today's sessions were done. If not, it asks if everything is OK. Say e.g. "move it to tomorrow" and it makes an adjusted plan for you.
- **Reminder**: no answer to a check-in? The coach asks once more a few hours later. Never at night.
- **Weekly meeting**: after your long session on a meeting day the team meets. No long session? Then on the last meeting day at the meeting time. You get a review and a plan for next week.
- **Going through the plan**: the coach shows the sessions one at a time. Say "ok" (or tap ✅ OK) and the session goes straight into your intervals.icu calendar, as a structured workout for your watch. Ask a question or say what you'd like different ("10 minutes shorter", "can this be on Thursday?") and you get an adjusted version. "The rest is fine too" puts the remaining sessions in at once. Nothing goes on or comes off your calendar without your approval: an approved session only replaces the earlier version of that same session (same day, same sport). If sessions from your previous plan are left over, the coach asks whether to keep them. `/restore` (or just "put my sessions back") puts back what the coach replaced.
- **Changing a plan**: always possible, also when it's already in your calendar. Just say it ("no Wednesday this week"), use `/change <what>`, or tap **✏️ Change this plan**. On approval the old sessions from today on are replaced; past days stay.

### Fixed, flexible and optional sessions
Tell the coach your weekly template in the intake or later with `/profile`, for example:

```
Mon or Tue: 1 session (flexible)
Wed or Thu: 1 session (flexible)
Fri: run with colleagues (fixed)
Sat or Sun: long run
Weekend: easy run, only if the load allows it (optional)
```

- **Fixed** never changes. Set it with `/fixed`, e.g. `/fixed Friday social run with colleagues, 35 min at 6:15/km`. It's in every plan (marked 📌) and the staff plans around it. `/fixed` lists them, `/fixed remove 1` removes one.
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
After your approval, races go into your intervals.icu calendar as real race events (A = main goal, B = important, C = training race).
- `/races` shows your races and how many days to go.
- `/races Bruggenloop 15 km on 13 December, goal 1:15, main goal` adds or changes one; `/races remove 2` removes one (also from the calendar if the bot put it there).
- A race that's already in intervals.icu is linked, not duplicated.

## Logbook (kept for years)
What matters over a longer time goes into your **logbook** and stays there, for years:
- **Injuries and illness**, **wellbeing** (a period of bad sleep or stress), **absences** (holiday, a busy week, with an end date) and **life events**: *active* while they're going on. Every coach sees them, the plan adapts (less load with an injury, no sessions during a holiday) and the coach asks after a few days how it's going. When it's over it moves to the history, so the coach recognises a niggle that comes back.
- **Lessons**: what works for you and what doesn't, e.g. "two gels per hour on long rides work well" or "knee pain after more than 3 hard weeks". They always stay in view.

The coach fills the logbook from your conversations, morning check-ins and check-ins after training; you then get a short "📓 In your logbook: …". The first time, it starts it with what it already knew (your check-ins of the last year, notes and profile). `/log` (or 📓 Logbook in the sidebar) shows it, with a **✅ Resolved** button per active item. Add something yourself: `/log holiday 20 to 27 July`.

## Coach in the Home Assistant sidebar
The app adds **Coach** to the Home Assistant sidebar (turn on **Show in sidebar** on the Info tab if you don't see it). That's where you talk to your coach. If you use Telegram too, it's the same conversation:
- What the coach sends and what you write in Telegram appears there too (from version 0.11 on; Telegram doesn't let bots read older messages).
- What you type there is handled as if you sent it in Telegram, and shows up in Telegram as "🏠 You (in Home Assistant): …". Buttons work in both places.
- The buttons above the text box are shortcuts with a short explanation: 🎯 Goals, 📅 My plan, 📓 Logbook, 📊 How am I doing, 📌 Fixed sessions, 👤 Profile, 👥 Staff meeting, ❓ Help.
- It also works in the Home Assistant app on your phone.
- At the top right is **⚙️ Settings**: your own settings (intervals.icu, team, days and times, training targets, notifications, Telegram). For the owner these are the same settings as on the Configuration tab.

## Several users
Everyone in the household with their own Home Assistant account can get their own coach, e.g. your partner. Everyone has their own conversation, their own data (profile, goals, logbook, plans) and settings, and only sees their own.

1. Open the app's **Configuration** tab, group **Users**:
   - **You (the owner)**: your own Home Assistant username. The existing conversation and the settings on the Configuration tab are yours. Empty = Home Assistant's owner account.
   - **Other users**: your partner's username (and anyone else who gets a coach). Usernames are under Settings → People → Users.
   - **Share the AI key**: on = the others use your AI key (the costs are on your account). They can also enter their own key in their settings. Off = they must use their own key.
2. Save and restart the app.
3. Your partner opens **Coach** in the sidebar (also without being an administrator), fills in their own intervals.icu key under ⚙️ Settings (they need their own intervals.icu account), picks their coaches and optionally a phone for notifications, and saves. The coach says hello and starts the intake.

Someone who isn't on the list sees a message in the sidebar that they don't have a coach yet. Take someone off the list and their coach stops, but their data is kept (in `/data/athletes/`) in case you add them again.

## Notifications in the Home Assistant app
Under ⚙️ Settings → Notifications, pick your phone (every phone logged in to the Home Assistant app is listed) and tap **Send a test**. When the coach writes while you're not in the chat, e.g. to ask how your training went, you get a notification; tap it to open the chat. While you're in the chat or just wrote something, there's no notification, and during a meeting you don't get one per message.

## Settings
Every setting also has a short explanation on the Configuration tab itself.

| Group | Setting | Meaning |
|---|---|---|
| **intervals.icu** (required) | API key, Athlete ID | From intervals.icu → Settings → Developer Settings. Athlete ID `0` = the owner of the key. |
| | Write notes to intervals.icu | Save your check-in answers in the activity description. |
| **AI** (required) | Provider, API key | `anthropic`, `openai`, `gemini` or `mistral`. |
| | Level | `recommended`, `most capable`, `cheaper` or `cheapest`; see step 3 for the model per provider. |
| | Own model | Optional: a model ID of the provider instead of the level. |
| **Telegram** (optional) | Bot token, Chat ID | See steps 1 and 5. Empty = only through Home Assistant. |
| **Coach** | Language | English, Nederlands, Deutsch, Français, Español or Italiano. The coaches write in it; in Dutch the buttons, calendar notes and dates are Dutch too. |
| | Timezone | `auto` = the timezone of Home Assistant. |
| **Team** | | Your coaches: `analyst` (sports scientist), `recovery`, `nutrition`, `swim`, `bike`, `run`, `triathlon`, `strength` (strength & mobility), `mental`. The head coach is always there. Fewer coaches = cheaper meetings. |
| **Meeting days** | | On these days the staff meets right after your long session (default Sat and Sun). |
| **Morning check-in days** | | Mornings on which the head coach asks how you're doing (default Mon and Thu). Empty = off. |
| **Planning** | Meeting time without a long session | No long session came in? Then the meeting starts on the last meeting day at this time (default 19:00). |
| | Long session (minutes) | `0` (default) = automatic: 80% of your usual longest session per week over the last 8 weeks. Or a fixed number of minutes. |
| | Morning time | When flexible sessions move forward and optional sessions get their advice (default 08:00). |
| | Morning check-in time | Default 08:00. |
| | Evening check | When the coach checks whether today's sessions were done (default 21:30). Empty = off. |
| | Reminder after (hours) | After this many hours without an answer the coach asks once more (default 3; never between 22:00 and 08:00). `0` = off. |
| | Plan review | `session by session` (default): the sessions one at a time. `all at once`: the whole plan with tick boxes. |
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
| `/plan` | Show the current plan. |
| `/change <what>` | Change the plan, e.g. `/change easy runs a bit faster`. |
| `/goals` | Your goals and progress; `/goals <goal>` adds one. |
| `/log` | Your logbook; `/log <what>` adds something. |
| `/races` | Your races; `/races <description>` adds or changes one. |
| `/fixed` | Your fixed weekly sessions; `/fixed <description>` adds one. |
| `/status` | Fitness, fatigue, form and this week's volume. |
| `/profile` | What the coach knows about you; `/profile <text>` adds something. |
| `/meeting` | Hold the weekly meeting now (review + new plan). While your plan still has a few days to go (mid-week) it's a **check**: the team looks at how your week is going, your plan stays and at most you get a proposed change (✅ Change it / 👍 Keep it as it is). `/meeting new` makes a new plan anyway. |
| `/checkin` | Check in on your latest training again. |
| `/skip` | Skip the open check-in. |
| `/intake` | Redo the intake. |
| `/help` | A short explanation of everything. |

Any other message goes to the head coach. While a check-in is open, your next message counts as the answer; use `/skip` to talk about something else.

## Updates and your data
- Everything (profile, goals, logbook, plans, check-ins, the conversation) is stored in the app's data folder and included in Home Assistant **backups**. Other users' data is in a folder per person (`/data/athletes/`).
- An **update** keeps your data and settings. When the layout of the settings changes, the app converts them by itself on the first start. To be safe, make a backup before an update.
- **Uninstalling the app** also deletes your data. When you reinstall, restore a backup.

## Privacy and safety
- Your data is stored locally in Home Assistant. For every question to the coach, the app sends the data it needs to the **AI provider** you chose: your training data and wellness from intervals.icu, your profile (including health information), your goals, your logbook and your messages. Read your provider's privacy policy.
- Telegram messages go through Telegram's servers. The chat in Home Assistant goes through your own Home Assistant (and through the cloud if you use one for remote access, e.g. Nabu Casa).
- The coach is **not a doctor** and gives no medical advice. With pain, illness or doubt: see a doctor or physiotherapist.

## Troubleshooting
- **The app doesn't start or stops right away**: look at the **Log** tab.
- **The panel asks for settings**: fill in your intervals.icu key under ⚙️ Settings (and an AI key if it isn't shared).
- **"You don't have a coach yet"**: the administrator has to add your username under Configuration → Users → Other users.
- **After the update the wrong person sees the existing conversation**: fill in your own username under Configuration → Users → You and restart the app.
- **"API key was rejected"**: the intervals.icu or AI provider key is wrong, or there's no credit.
- **The Telegram bot doesn't answer**: is the app started? What does ⚙️ Settings → Telegram say? Is the Chat ID right? Does another app or computer use the same bot token? That only works in one place at a time.
- **No check-in after a training**: activities that reach intervals.icu only through Strava aren't available via its API. Connect your watch to intervals.icu directly. On first start the bot skips existing activities and only checks in on new ones.
- **Workouts look odd on your watch**: after the first plan, check one workout in intervals.icu.
- **Coach not in the sidebar**: turn on **Show in sidebar** on the Info tab.
