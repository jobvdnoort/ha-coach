# Endurance Coach – Handleiding

🇬🇧 **English?** The English guide is on the [Documentation tab of the app](https://github.com/jobvdnoort/ha-coach/blob/main/endurance_coach/DOCS.md).

Endurance Coach is je eigen AI-coachingsteam voor zwemmen, fietsen, hardlopen en kracht. Een hoofdcoach en specialisten volgen je trainingen in intervals.icu, vragen na elke training hoe het ging, vergaderen één keer per week en maken met jou het plan voor de volgende week. Je praat met je coach via **Coach** in het zijmenu van Home Assistant (ook in de Home Assistant-app op je telefoon), en als je wilt ook via **Telegram**.

<img src="images/nl/chat.png" alt="Het Coach-paneel in Home Assistant" width="360">

**Inhoud:** [Wat heb je nodig](#wat-heb-je-nodig) · [Installatie, stap voor stap](#installatie-stap-voor-stap) · [De intake](#de-intake-kennismaken) · [Je team](#je-team-vaste-staf-en-coaches-op-afroep) · [Zo werkt het](#zo-werkt-het-week-na-week) · [Doelen](#doelen) · [Logboek](#logboek-blijft-jaren-bewaard) · [Trainingsdagboek](#trainingsdagboek-en-reflectiemomenten) · [Meerdere gebruikers](#meerdere-gebruikers) · [Instellingen](#instellingen) · [Commando's](#commandos) · [Problemen oplossen](#problemen-oplossen)

De tabs **Info** en **Documentatie** van de app in Home Assistant zijn in het Engels; de tab **Configuratie** is Nederlands als je Home Assistant in het Nederlands staat. Voor de coach zelf (de chat en ⚙️ Instellingen) kies je bij stap 4 **Nederlands**.

## Wat heb je nodig

- **Home Assistant OS** of een **Supervised**-installatie (nodig voor apps, vroeger add-ons genoemd).
- Een **intervals.icu**-account (gratis) waar je horloge direct mee synchroniseert (bijv. Garmin, Coros, Polar, Suunto, Wahoo).
- Een **API-sleutel van een AI-aanbieder**: Anthropic (Claude), OpenAI (GPT), Google (Gemini) of Mistral. Je betaalt de aanbieder voor wat de coach gebruikt: van ongeveer €2 tot €25 per maand, afhankelijk van de aanbieder, het niveau en hoeveel je chat (zie stap 2).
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
| **recommended** (aanbevolen) | claude-opus-5-5 ($4/$20) | gpt-6.2-sol ($2/$10) | gemini-4-neon ($3/$15) | mistral-large-latest ($0,70/$2,10) |
| **most capable** (krachtigst) | claude-fable-5-2 ($8/$40) | gpt-6.2-astra ($8/$40) | gemini-4-carbon ($4/$20) | mistral-large-latest ($0,70/$2,10) |
| **cheaper** (goedkoper) | claude-sonnet-5-5 ($2/$10) | gpt-6.1-terra ($1/$5) | gemini-4-hydrogen ($1,50/$7,50) | mistral-small-latest ($0,15/$0,60) |
| **cheapest** (goedkoopst) | claude-haiku-5-5 ($0,10/$0,50) | gpt-6-luna ($0,10/$0,50) | gemini-3.5-flash-lite ($0,30/$2,50) | mistral-small-latest ($0,15/$0,60) |

Wat het kost hangt vooral af van hoeveel je chat. Schattingen met Claude op **recommended** (je echte kosten zie je in het dashboard van je aanbieder):

| Wat | Ongeveer |
|---|---|
| De eerste vergadering (eenmalig, met je geschiedenis van 12 maanden) | €1–2 |
| De wekelijkse stafvergadering, met het doorlopen van het plan | €0,75–1,50 |
| De check halverwege de week | €0,20 |
| Een check-in na een training | €0,05–0,10 |
| Een chatvraag (de eerste; de coach leest dan je hele dossier) | €0,10–0,15 |
| Nog een vraag binnen een paar minuten (uit de cache) | €0,02–0,05 |
| De ochtendronde en ochtendvraag | een paar cent |

Per maand met **recommended**: Claude €8–15 als je een paar keer per week chat, €15–25 als je elke dag met de coach praat. GPT kost ongeveer de helft daarvan, Gemini ongeveer driekwart, Mistral €2–5. **cheaper** kost ongeveer de helft van **recommended**, **cheapest** ongeveer €1–2 per maand. Goedkopere niveaus geven minder grondige plannen en antwoorden. Wil je een specifiek model, vul dan bij stap 4 het model-ID in bij **AI → Eigen model (optioneel)**; dat gaat dan voor het niveau.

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
Klik op **Coach** in het zijmenu van Home Assistant (op je telefoon: het menu ☰ in de Home Assistant-app). Je hoofdcoach zegt hallo en begint meteen met de **intake**: een kort eerste gesprek, zoals met een nieuwe coach. Antwoord gewoon in je eigen woorden. Aan het eind stelt de hoofdcoach je team voor; tik op **✅ Zo starten** of **✏️ Aanpassen**.

![Het Coach-paneel op een computer](images/nl/chat-desktop.png)

Rechtsboven opent **⚙️ Instellingen** je eigen instellingen. De knoppen boven het tekstvak zijn snelkoppelingen: 🎯 Doelen, 📅 Mijn plan, 📓 Logboek, 📊 Hoe sta ik ervoor, 📌 Vaste trainingen, 👤 Profiel, 👥 Stafvergadering, ❓ Uitleg.

### Stap 7: Meldingen op je telefoon (aanrader)
Zo weet je wanneer je coach iets vraagt (bijv. hoe je training ging):
1. Installeer de **Home Assistant-app** op je telefoon en log in op je Home Assistant.
2. Open in Coach **⚙️ Instellingen → Meldingen** en kies je telefoon. Alle telefoons die in de Home Assistant-app zijn ingelogd, staan erin.
3. Tik op **Stuur een test**: er hoort een melding op je telefoon te verschijnen.
4. Scroll naar beneden en tik op **Opslaan**.

<img src="images/nl/team-notifications.png" alt="Je vaste staf, de coaches op afroep en je telefoon voor meldingen" width="360">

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
Bij de eerste start praat alleen de **hoofdcoach** met je, in een kort **intakegesprek** (meestal 4 tot 6 berichten), zoals een eerste afspraak met een nieuwe coach. Is intervals.icu al gekoppeld, dan heeft hij je laatste 12 maanden bekeken en vraagt hij door op wat hij ziet. Het gesprek gaat over:

1. **Gezondheid** (het belangrijkst): de 7 standaard **PAR-Q**-gezondheidsvragen (antwoord "allemaal nee" of de nummers die "ja" zijn). Bij een "ja", een hartaandoening of medicijnen die je hartslag beïnvloeden (bijv. bètablokkers) vraagt de coach of een arts je groen licht heeft gegeven.
2. **Doel en sporten**: wat je wilt bereiken en wanneer, waarom het belangrijk voor je is, en welke sporten je doet (zwemmen, fietsen, lopen, kracht).
3. **Tijd**: uren per week, welke dagen, minuten per training, en trainingen die altijd op dezelfde dag zijn.
4. **Data**: waarmee je je trainingen vastlegt (intervals.icu, een horloge, vermogensmeter, hartslagband, slaap of HRV).
5. **Aandachtspunten**: slaap, pijntjes en eerdere blessures, voeding (gewoonten, allergieën, maagklachten).
6. **Begeleiding**: hoeveel je wilt: **licht** (een weekplan en verder weinig), **normaal** of **intensief** (meer check-ins en vervolgvragen, een groter team), en hoe direct je coach mag zijn.

<img src="images/nl/intake.png" alt="De intake door de hoofdcoach, met het voorstel voor je team" width="360">

Je mag elke vraag overslaan. De rest (je sportverleden, wat je leuk vindt, werk en stress, waar je traint) vraagt de coach later, één ding tegelijk.

**Je team.** Aan het eind stelt de hoofdcoach je **vaste staf** voor, met per coach een reden, en de begeleiding die je koos. Tik op **✅ Zo starten** en het staat in je instellingen (net alsof je ⚙️ Instellingen zelf opslaat), of op **✏️ Aanpassen** en zeg wat je anders wilt (een coach erbij of eraf, meer of minder begeleiding): de hoofdcoach maakt dan een nieuw voorstel. Je kunt het ook zelf wijzigen bij ⚙️ Instellingen → Vaste staf. Lichte begeleiding = een ochtendvraag op maandag en geen herinneringen; normaal = maandag en donderdag, een herinnering na 3 uur; intensief = maandag, woensdag en vrijdag, een herinnering na 2 uur. Je kunt dit later allemaal aanpassen.

**Nog niet gekoppeld aan intervals.icu?** De intake kan toch beginnen. Koppel intervals.icu bij ⚙️ Instellingen (plak nooit een sleutel in de chat); zodra dat werkt, leest de hoofdcoach je geschiedenis.

Na de intake (en zodra intervals.icu gekoppeld is) bekijkt het hele team je **laatste twee maanden tegen je historie van 12 maanden** en stuurt een **nulmeting**: waar je staat, wat goed gaat (en moet blijven), wat je beperkt, of je doelen realistisch zijn, en je eerste plan. Niet gereageerd op het teamvoorstel? Dan begint de staf de volgende ochtend toch, met het team zoals het is.

**Ontbreekt er iets?** De coach controleert je profiel op deze onderwerpen. Wat ontbreekt, vraagt hij later: één ding tegelijk, gezondheid eerst, bij een ochtendvraag of als het in een gesprek past, en niet vaker dan om de paar dagen. Alles in één keer aanvullen? Vraag de coach: "Wat wil je nog van me weten?".

Is een PAR-Q-antwoord "ja", heb je een hartaandoening of medicijnen die je hartslag of bloeddruk beïnvloeden, en heeft een arts nog geen groen licht gegeven? Dan houdt het team de intensiteit laag en raadt de coach aan eerst langs een arts te gaan. Met bètablokkers krijg je geen hartslagdoelen.

**Wat de coach van je weet**: `/profiel` laat je profiel zien, wat uit intervals.icu komt (leeftijd, lengte, gewicht, rusthartslag) en wat de coach nog niet weet. Eén keer per week leest de coach ook terug wat je schreef en vult hij blijvende feiten aan die ontbreken (de eerste keer over alles wat je ooit schreef). In het ochtendbericht lees je wat erbij kwam; klopt iets niet, zeg het dan.

`/intake` doet de intake opnieuw (je krijgt een nieuw profiel; wat in het oude stond en niet in het nieuwe, blijft bewaard en wordt de volgende ochtend uitgezocht; doelen, wedstrijden, vaste trainingen en je logboek blijven). Met `/profile <tekst>` voeg je later iets toe. `/team` vraagt de hoofdcoach om een nieuw teamvoorstel.

## Je team: vaste staf en coaches op afroep
De **hoofdcoach** is er altijd en is niet aan een sport gebonden. Hij bewaakt je doelen, het seizoensplan en de trainingsfase, de balans tussen je sporten en tussen training en leven, en schakelt specialisten in. Combineert je doel sporten (een triatlon, duatlon…), dan zorgt hij ook voor wedstrijdspecifieke training en bricks; er is geen aparte triatloncoach meer.

| Coach | Terrein |
|---|---|
| 📊 Sportwetenschapper (`analyst`) | belasting, trends, drempels, wat je van het plan deed |
| 😴 Herstelcoach (`recovery`) | HRV, slaap, vermoeidheid, hoe je je voelt, pijntjes en blessures (fysiovragen), mobiliteit |
| 🍌 Voedingscoach (`nutrition`) | dagelijkse voeding, eten en drinken tijdens trainingen, wedstrijdvoeding |
| 🧠 Mentale coach (`mental`) | motivatie, stress, wedstrijdzenuwen, balans met je leven |
| 🏊 🚴 🏃 🏋️ Zwem-, fiets-, loop- en krachtcoach | elke sport in detail |

- **Vaste staf**: de coaches die jij kiest (of die de hoofdcoach voorstelde). Zij zitten bij **elke weekmeeting**. Minder coaches = goedkopere meetings.
- **Op afroep**: alle andere coaches. Ze zitten niet bij de weekmeeting, maar de hoofdcoach schakelt ze in als er een concrete reden is. In de chat (een kramperige kuit → herstelcoach, een dip → mentale coach, een vraag over je zwemslag → zwemcoach), als er iets nieuws in je logboek komt (een blessure of ziekte → herstelcoach, een periode van stress → mentale coach), en als **gast in de weekmeeting** (een A- of B-wedstrijd binnen drie weken → voedingscoach). Je ziet eerst "😴 Ik leg het even voor aan de herstelcoach…", daarna **"Advies van de herstelcoach: …"**. Dat advies ziet de hele staf vanaf dat moment.
- De kosten blijven laag: een coach op afroep wordt hooguit één keer per dag gevraagd, en nooit twee keer voor hetzelfde logboekitem. `/status` laat zien hoe vaak deze week. Wil je het niet? Zet **⚙️ Instellingen → Op afroep → De hoofdcoach mag coaches op afroep inschakelen** uit.

Sporten zijn modules: nu zwemmen, fietsen, lopen en kracht; andere (bijv. Hyrox) kunnen later worden toegevoegd. Er komt een **vorm- en videoanalist**: stuur in Telegram een foto of video (je squat, zwemslag, fietshouding) en de coach vraagt je voorlopig om het in woorden te beschrijven.

## Zo werkt het, week na week

![Een week met je coachingsteam](images/nl/week.png)

- **Na elke training** meldt de coach zich ("Ik zie dat je je rustige run gedaan hebt!"), geeft zijn kijk op de training en vraagt wat hij wil weten: hoe het ging, en als het ertoe doet wat je at en dronk of of er iets pijn doet. Antwoord gewoon in je eigen woorden. Je antwoord gaat naar het team en wordt bewaard bij de activiteit in intervals.icu (onder "— Coach log —"), met de kijk van de coach op de training en, na een kerntraining, de vergelijking met een eerdere. De coach kijkt ook naar de blokken van de training (de intervallen die intervals.icu vond of je horloge vastlegde: tempo, hartslag, vermogen per blok) en legt ze naast de geplande doelen, dus je hoeft je splits niet door te geven. Ook bij de trainingen van de afgelopen week zien de coaches die blokken, met de geplande training ernaast: vraag gewoon "hoe vond je dat mijn training ging?" en de coach kijkt zelf naar de data.
- **Ochtendvraag**: op de ingestelde dagen begint de hoofdcoach een kort gesprekje ("hoe voelen de benen na zondag?"). Alles wat je vertelt (slecht geslapen, drukte, een pijntje) hoort het hele team. Heb je die dag al met de coach gepraat, dan komt hij niet: je hebt je contact al gehad, en de coach vraagt niet opnieuw wat je net vertelde. Je krijgt één bericht per ochtend: op deze dagen met de vraag erin, op de *Tijd ochtendvraag*.
- **Avondcheck**: 's avonds kijkt de coach of de trainingen van vandaag gedaan zijn. Zo niet, dan vraagt hij of alles goed is. Zeg je bijvoorbeeld "schuif hem naar morgen", dan maakt hij een aangepast plan voor je.
- **Herinnering**: geef je geen antwoord op een check-in, dan vraagt de coach het een paar uur later nog één keer. Nooit 's nachts.
- **Weekvergadering**: na je lange training op een meetingdag vergadert de vaste staf (plus een coach op afroep als gast als daar een reden voor is). Was er geen lange training, dan op de laatste meetingdag op de meetingtijd. Je krijgt een terugblik en een plan voor de volgende week.
- **Midden in de week**: `/meeting` terwijl je plan nog loopt is een check door de hoofdcoach: hoe gaat je week, het plan blijft, hooguit één voorstel voor een aanpassing.
- **Vervolgvragen**: mist de hoofdcoach iets wat hij nodig heeft (hoe je kuit voelt na de loop van vandaag), dan mag hij het later die dag of de volgende ochtend vragen. Nooit 's nachts, hooguit één open vraag, en niet midden in een check-in. Voordat hij vraagt, kijkt de coach naar wat je sindsdien zei: heeft je check-in na de training het al beantwoord, dan vraagt hij het niet; staat er nog iets open, dan vraagt hij alleen dat. Een vraag voor de volgende ochtend zit in het ochtendbericht van die dag en komt niet als los bericht.
- **Het plan doorlopen**: de coach laat de trainingen één voor één zien. Zeg "ok" (of tik ✅ Akkoord) en de training staat direct in je intervals.icu-kalender, als gestructureerde training voor je horloge. Stel een vraag of zeg wat je anders wilt ("10 minuten korter", "kan dit op donderdag?") en je krijgt een aangepaste versie. "De rest ook akkoord" zet de overige trainingen er in één keer in. Zonder jouw akkoord komt er niets in of uit je kalender: een goedgekeurde training vervangt alleen de vorige versie van dezelfde training (zelfde dag, zelfde sport). Blijven er trainingen uit je vorige plan over, dan vraagt de coach of ze mogen blijven staan. `/herstel` (of `/restore`, of gewoon "zet mijn trainingen terug") zet terug wat de coach heeft vervangen.
- **Meer berichten achter elkaar**: de coach beantwoordt één bericht tegelijk. Wat je stuurt terwijl hij nog antwoordt, beantwoordt hij daarna samen, in één antwoord.
- **Plan aanpassen**: kan altijd, ook als het al in je kalender staat. Zeg het gewoon ("deze week geen woensdag"), gebruik `/change <wat>`, of tik op **✏️ Plan aanpassen**. Bij akkoord worden de oude trainingen vanaf vandaag vervangen; voorbije dagen blijven staan.
- **Een latere week plannen**: zeg "plan volgende week", "de week daarna" of "plan 14 t/m 20 december" (maximaal twee weken in één keer, tot acht weken vooruit). De staf maakt een apart plan voor die dagen, met goedkeurknoppen; je huidige week blijft zoals hij is.
- **Meerdere weken tegelijk plannen** (tot vijf): zeg "plan de komende vier weken", tik op **🗓️ Plan de komende 4 weken** in het zondagbericht, of gebruik `/meeting 4`. De hoofdcoach schetst eerst het hele blok, met je wedstrijden en doelen in beeld: wat eerst moet, welke weken opbouwen, waar een rustiger week of een taper hoort, en hoe feestdagen, feestjes, reisjes en drukke dagen erin passen (hij vraagt je één keer naar je agenda in die weken, tenzij je die al vertelde). Daarna wordt elke week uitgewerkt vanuit die schets. Je krijgt de terugblik, de schets per week en één overzicht met alle trainingen per week; tik op een nummer om een training weg te laten en schrijf de rest in één keer naar je kalender. Daarna kun je **zelf dagen verschuiven in intervals.icu**: de coach volgt een training die naar een andere dag is verplaatst. Tijdens het blok plant de staf in het weekend niet opnieuw: op de laatste meetingdag kijkt de hoofdcoach terug op je week en of de volgende nog past (je plan blijft staan, tenzij je met een aanpassing akkoord gaat).
- **Nog geen plan?** Op de ochtend van de laatste meetingdag (standaard zondag) biedt de coach aan om de komende week meteen te plannen; je kunt dan ook zeggen waar hij rekening mee moet houden. Zonder lange training begint de vergadering die avond op de meetingtijd. Staat er maandagochtend nog steeds geen plan voor deze week (of wacht het nog op je akkoord), dan neemt de coach contact op.
- **Wedstrijddag**: op de ochtend van een wedstrijd krijg je het dagplan in plaats van "komende week plannen?": eten en snack met tijden, warming-up, tempoplan voor je doel en wat daarna, rond je starttijd. De coach vraagt alleen naar de starttijd als die niet bij de wedstrijd staat en je hem ook niet onlangs al noemde, en vraagt het één keer. De komende week wordt 's avonds gepland, minstens drie uur na de start, niet meteen na je wedstrijd.

<img src="images/nl/plan.png" alt="Het plan voor volgende week training voor training doornemen" width="360">

### De coach plant
Staat **Planbespreking** op *the coach plans* (in het paneel: *de coach plant*; de standaard bij een nieuwe installatie), dan keur je geen trainingen goed. De coach heeft het plan in handen; jij zegt wat niet past.

- **De weg naar je doel** (`/seizoen`): van vandaag tot je volgende A-wedstrijd (anders een B-wedstrijd, een doel met een datum, of twaalf weken), in fases met per fase de focus, de belasting, de belangrijkste trainingen en een mijlpaal. Het begin van elke fase staat als notitie in je intervals.icu-kalender. Komt er een nieuwe wedstrijd of een nieuw doel, of gaat het heel anders dan verwacht? Dan werkt de coach de weg opnieuw uit en laat hij het je weten.
- **Altijd zo'n twee weken of meer aan uitgewerkte trainingen vooruit.** De staf werkt ze uit in blokken van vier weken, vanuit die weg, en zet ze direct in je kalender. Wat na een wedstrijd komt, wordt gepland als je hem gelopen hebt. Eerdere trainingen van de coach op dezelfde dagen gaan eruit (`/herstel` zet ze terug); wat je zelf in de kalender zette, je vaste trainingen en wat al gedaan is, blijven staan.
- **Je intervals.icu-kalender is het plan.** Voor de komende twee weken leest de coach die bij elk gesprek opnieuw, dus hij gaat uit van de dag waarop een training echt staat. Een wijziging die je vraagt, ook terwijl je over je training vertelt, wordt daar meteen doorgevoerd. Trainingen die je er zelf in zette, verplaatst of verwijdert hij alleen als je daarom vraagt. Training gemist? Zeg "ik wil de run van gisteren vandaag doen" en hij wordt verplaatst (tot zeven dagen terug).
- **Kan iets niet of moet het anders?** Zeg het gewoon ("vrijdag lukt niet", "iets korter"). De coach past alleen die trainingen aan in je kalender en laat zien wat er veranderd is, met een knop **↩️ Terugdraaien**.
- **Ziek, geblesseerd of weg?** Vertel het de coach. Ziekte komt als ziekteperiode in je kalender en groeit mee tot je beter bent; trainingen die niet doorgaan, gaan eruit. Ben je beter, dan bouwt de coach stap voor stap weer op. Heeft niemand een week lang iets over de ziekte gezegd, dan groeit de periode niet verder.
- **De coach houdt het in de gaten**: elk weekend legt hij je week en je vooruitgang (tempo, gewicht, herstel) naast de weg naar je doel en stelt hij bij wat er nog komt. 's Ochtends kijkt hij ook als er een reden is: nog ziek, twee gemiste trainingen in een week, of twee dagen achter elkaar een duidelijk hogere rusthartslag en lagere HRV.

Werd je al gecoacht vóór 1.6? Dan verandert er niets tot jij het zegt: de coach vraagt één keer in een ochtendbericht of hij voortaan mag plannen. Je kunt het ook zelf kiezen bij ⚙️ Instellingen → Plan doornemen. Met *session by session* of *all at once* blijft alles hierboven over goedkeuren gelden.

### Na een update
Brengt een nieuwe versie iets waar je wat van merkt, dan vertelt de coach één keer wat hij nu kan: meteen na de update, of in het eerstvolgende ochtendbericht als het nacht is of jullie ergens middenin zitten. Op een wedstrijddag wacht hij ermee.

### Veiligheidsgrenzen
Elk plan wordt naast vaste regels gelegd voordat het in je kalender komt. Die worden berekend uit wat je echt gedaan hebt; de AI verzint ze niet:

| | Meer mag de coach niet plannen |
|---|---|
| Een week (zwemmen, fietsen en lopen samen) | 10% meer dan je grootste van de laatste vier weken, en 30% meer dan het gemiddelde daarvan. Tot 4 uur per week mag altijd |
| Lopen in een week | 15% meer dan je grootste van de laatste vier weken, en 35% meer dan het gemiddelde daarvan. Tot 2 uur mag altijd |
| De langste loop / rit / zwemtraining | 15% / 25% / 25% langer dan je langste van de laatste zes weken (of 15 / 30 / 15 minuten erbij, als dat meer is) |
| Zware trainingen | drie per week en nooit twee dagen achter elkaar (zwemmen telt niet mee) |
| Rustigere week | na hooguit vier weken, als je meer dan 4 uur per week traint |
| Na een ziekte | drie tot zeven dagen niets zwaars en hooguit 60 minuten, zo lang als je ziek was |
| Hartaandoening of hartmedicijnen zonder akkoord van een arts | niets zwaars |

Een plan dat eroverheen gaat, gaat één keer terug naar de hoofdcoach. Wat dan nog te veel is, wordt korter of rustiger gemaakt, en onder 🛡️ lees je wat en waarom. Je eigen trainingen en vaste trainingen tellen mee, maar veranderen niet. **Vroeg je er zelf om?** Dan doet de coach het, met een waarschuwing. Komt een deel van je trainingen van Strava (dat andere apps niet kunnen lezen), dan kan de coach de opbouw niet beoordelen: dan gelden alleen de regels voor zware dagen en ziekte en de uiterste grens per training.

### Drempeltests
Zones en trainingsdoelen kloppen alleen als je drempel klopt. Elke zes tot acht weken plant de coach een test voor een sport die je minstens één keer per week doet: 20 minuten zo hard als je gelijkmatig volhoudt (lopen, of fietsen met een vermogensmeter), of 400 en 200 meter (zwemmen). Niet rond een wedstrijd, en niet als je geblesseerd of net ziek geweest bent; een wedstrijd in die sport telt als test.

Daarna leest de coach de uitslag en vertelt hij hoe je het deed ten opzichte van vorige keer. **✅ Ja, pas aan** zet de nieuwe drempel in intervals.icu, en komende trainingen worden erop aangepast. Geen goede dag? **Laat zo**. Moest je eerder stoppen? Vertel het gewoon in de check-in: de coach weegt wat je deed en wat je vertelde, met de wetenschap dat de test niet compleet was, en gebruikt dat voor de komende trainingen. Je drempel blijft zoals hij is, en een nieuwe test kan snel volgen. Kan de coach uit je gegevens en je verhaal niet opmaken hoe het ging, dan vraagt hij naar je gemiddelde (bijv. `4:45` of `245 watt`). Neemt intervals.icu de nieuwe waarde niet aan, dan vertelt de coach waar je hem zelf invult.

### Wat je zelf in intervals.icu zet
De coach kijkt net zo vaak naar je intervals.icu-kalender en notities als naar nieuwe activiteiten (standaard elke 25 minuten; niet 's nachts, en 's ochtends hoort het bij het ochtendbericht).

| Dit doe je in intervals.icu | De coach |
|---|---|
| Een wedstrijd toevoegen (A, B of C) | zet hem bij je doelen, vraagt wat je er wilt halen en werkt de weg ernaartoe uit. Verplaatst: hij schuift mee. Weggehaald: hij vraagt of de wedstrijd niet doorgaat. |
| Een periode vakantie, ziek of geblesseerd aangeven | zet die met de datums in je logboek en past de trainingen aan. Haal je hem weg of loopt hij af, dan wordt hij afgesloten. |
| Een eigen training toevoegen | laat hem staan en plant eromheen. |
| Een training van de coach verplaatsen of verwijderen | volgt jou en past de rest erop aan. |
| Een notitie in de kalender, een opmerking bij een dag (wellness) of bij een activiteit schrijven | leest het: wat belangrijk is gaat naar het logboek, de teamnotities of je doelen. |

Zelf trainingen aanpassen doet de coach als *Planbespreking* op *the coach plans* staat; anders ziet hij het en houdt hij er in het volgende plan rekening mee. Activiteiten die intervals.icu van Strava krijgt, zijn voor andere apps niet te lezen, dus die ziet de coach niet.

**De voortgang op je doelen** wordt elke week gemeten. `/doelen` laat zien of je 🚀 voor, ✅ op of 🐢 achter op schema ligt, bij doelen met een streefgetal en een datum (gewicht, FTP, rusthartslag).

### Vaste, flexibele en optionele trainingen
Vertel de coach je weekschema in de intake of later met `/profile`, bijvoorbeeld:

```
ma of di: 1 training (flexibel)
wo of do: 1 training (flexibel)
vr: rondje met collega's (vast)
za of zo: lange duurloop
weekend: rustige loop, alleen als de belasting het toelaat (optioneel)
```

- **Vast** verandert nooit. Instellen met `/fixed`, bijv. `/fixed vrijdag rondje met collega's, 35 min op 6:15/km`. Ze komen in elk plan (gemarkeerd 📌) en het team plant eromheen. `/fixed` toont ze, `/fixed remove 1` verwijdert er een. Aanpassen? Zeg het gewoon ("de lunchrun op vrijdag is 6:00–6:30/km") of gebruik `/fixed` opnieuw: het wordt opgeslagen en de trainingen die al in je kalender staan worden vanaf vandaag bijgewerkt. Een vaste training die al in je kalender staat, blijft daar één keer staan: een aangepast plan zet hem er niet nog eens in, en hij wordt nooit aangeboden om weg te halen.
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
Wedstrijden komen vanzelf op hun datum in je intervals.icu-kalender, als echte wedstrijd (A = hoofddoel, B = belangrijk, C = trainingswedstrijd), ook als ze maanden vooruit liggen. Doelen met een streefdatum krijgen een 🎯-notitie op die datum (niet als er die dag al een wedstrijd staat die het doel draagt). Verwijder je een doel, dan gaat de notitie ook uit je kalender.
- `/races` toont je wedstrijden en het aantal dagen tot de start.
- `/races Bruggenloop 15 km op 13 december, doel 1:15, hoofddoel` voegt toe of wijzigt; `/races remove 2` verwijdert (ook uit de kalender als de bot hem erin zette).
- Een wedstrijd die al in intervals.icu staat, wordt gekoppeld, niet dubbel aangemaakt.
- Noem je een bekend evenement ("de marathon van Enschede"), dan stelt de coach voor wanneer die meestal is en vraagt hij welke afstand, als er meer zijn. Hij slaat hem op zodra je datum en afstand hebt bevestigd. De coach zoekt het niet online op, dus check de datum op de site van het evenement.

## Logboek (blijft jaren bewaard)
Wat er over langere tijd toe doet, komt in je **logboek** en blijft daar, jarenlang:
- **Blessures en ziekte**, **welzijn** (een periode slecht slapen of stress), **afwezigheid** (vakantie, een drukke week, met een einddatum) en **privézaken**: *actief* zolang het speelt. Alle coaches zien het, het plan past zich aan (minder belasting bij een blessure, geen trainingen in je vakantie) en de coach vraagt na een paar dagen hoe het gaat. Is het over, dan gaat het naar de geschiedenis; zo herkent de coach een klacht die terugkomt.
- **Ingrijpende gebeurtenissen** ⭐: het overlijden van iemand dichtbij, de geboorte van een kind, een gebroken been, een operatie, een ernstige diagnose, een verhuizing. De coach markeert die zelf en onthoudt ze altijd, ook jaren nadat ze voorbij zijn; een verkoudheid of een drukke week verdwijnt na een tijd uit het zicht van de coach (in je logboek blijft het staan). Blijkt iets later ernstig (een pijntje dat een stressfractuur is), dan krijgt het alsnog de ⭐.
- **Lessen**: wat voor jou werkt en wat niet, bijv. "2 gels per uur op lange ritten werkt goed" of "kniepijn na meer dan 3 zware weken". Die blijven altijd in beeld.

De coach vult het logboek vanzelf uit je gesprekken, ochtendvragen en check-ins; je krijgt dan een kort "📓 In je logboek: …". Alleen wat je in je nieuwste bericht zegt wordt gelogd, dus iets van eerder in het gesprek komt er niet twee keer in. De eerste keer start hij het met wat hij al wist (je check-ins van het afgelopen jaar, notities en profiel). `/log` (of `/logboek`, of 📓 Logboek in het zijmenu) toont het, met een knop **✅ Opgelost** per actief punt. Zelf iets toevoegen: `/log vakantie 20 t/m 27 juli`.

## Profiel: altijd actueel
De coach houdt je profiel bij in plaats van er alleen dingen aan toe te voegen. Een notitie uit de chat komt onder het juiste kopje; als je iets corrigeert ("ik reis niet veel, alleen af en toe een nacht in een hotel") wordt de oude regel vervangen; en wat voorbij is (een ziekte die in je logboek is opgelost, een verzoek dat gedaan is) gaat eruit. Ongeveer eens per week, en zodra er in je logboek iets is opgelost, leest de coach het hele profiel opnieuw; staat er iets dat misschien niet meer klopt, dan vraagt hij het je bij een ochtendvraag. **Er gaat niets verloren**: elke eerdere versie van je profiel blijft bewaard.

## Trainingsdagboek en reflectiemomenten
Naast het logboek (wat over langere tijd speelt) houdt de coach een **trainingsdagboek** bij: concreet wat goed ging en wat minder, jarenlang bewaard, zodat je later kunt terugkijken op schema's, blokken en doelen.
- **Elke week** (voor de weekmeeting, of op maandag als die er niet was): gepland tegenover gedaan, ✅ wat goed ging, ⚠️ wat minder ging, 📝 bijzonderheden. Concreet, met trainingen, tempo's en wat je zelf zei; geen vage samenvatting.
- **🔁 Weer dezelfde soort training**: na een belangrijke training (intervallen, tempo, een lange training, een test) zoekt de coach er een van dezelfde soort van minstens zo'n drie weken terug en vergelijkt hij de waarden: tempo of vermogen per blok, hartslag bij dat tempo, hoe gelijkmatig, RPE, gevoel en omstandigheden. Het belangrijkste hoor je in de check-in; de vergelijking gaat in het dagboek.
- **🪞 Reflectiemomenten**, niet meteen maar als het zinvol is: een nabespreking een dag of twee na een wedstrijd (en een terugblik op de aanloop), na de datum van een doel of als je het behaald meldt, als je een paar trainingen hebt gemist (om samen de reden te vinden, niet als verwijt), als een blessure of ziekte voorbij is, en ongeveer elke vier weken een terugblik op het blok. Hooguit één per paar dagen, en niet in de laatste week voor een A- of B-wedstrijd. Jouw antwoord komt bij hetzelfde stuk in het dagboek; blijvende lessen gaan in je logboek.
- `/dagboek` (of `/diary`, of 📔 Dagboek in het zijmenu) toont de laatste stukken; `/dagboek <wat>` voegt zelf iets toe.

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
2. Opent **Coach** in het zijmenu. Met een gedeelde AI-sleutel begint de hoofdcoach meteen met de intake in de chat. Zonder gaan eerst de instellingen open, met een welkom.
3. Bij **⚙️ Instellingen**: plakt de intervals.icu-**API-sleutel**, tikt op **Verbinding testen**, kiest de AI-sleutel (gedeeld of eigen), de taal en een telefoon voor meldingen, en tikt op **Opslaan**. De vaste staf volgt uit het voorstel van de hoofdcoach na de intake.
4. Zodra intervals.icu gekoppeld is, maakt de staf de eerste beoordeling en het eerste plan.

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
| **Vaste staf** (`team`) | | De coaches in elke weekmeeting: `analyst` (sportwetenschapper), `recovery` (herstel), `nutrition` (voeding), `swim`, `bike`, `run`, `strength` (kracht & mobiliteit), `mental` (mentaal). De hoofdcoach is er altijd. Minder coaches = goedkopere vergaderingen. (`triathlon` wordt van oudere versies nog geaccepteerd, maar niet meer gebruikt: dat doet de hoofdcoach nu.) |
| **Coaches op afroep** (`on_demand`) | | Aan (standaard): de hoofdcoach mag de andere coaches inschakelen als er een reden is. Uit: alleen de vaste staf. |
| **Meetingdagen** | | Op deze dagen vergadert het team direct na je lange training (standaard za en zo). |
| **Dagen voor de ochtendvraag** | | Ochtenden waarop de hoofdcoach vraagt hoe het gaat (standaard ma en do). Leeg = uit. |
| **Planning** | Meetingtijd zonder lange training | Kwam er geen lange training binnen, dan begint de vergadering op de laatste meetingdag op deze tijd (standaard 19:00). |
| | Lange training (minuten) | `0` (standaard) = automatisch: 80% van je gebruikelijke langste training per week over de laatste 8 weken. Of een vast aantal minuten. |
| | Ochtendtijd | Het tijdstip van het ene ochtendbericht: aanpassingen, doorgeschoven trainingen en het advies voor optionele trainingen (standaard 08:00). |
| | Tijd ochtendvraag | Op de dagen met een ochtendvraag komt datzelfde bericht op dit tijdstip, met de vraag erin (standaard 08:00). Vanaf 12:00 is het een aparte vraag later op de dag. |
| | Avondcheck | Tijd waarop de coach kijkt of de trainingen van vandaag gedaan zijn (standaard 21:30). Leeg = uit. |
| | Herinnering na (uren) | Na zoveel uur zonder antwoord vraagt de coach het nog één keer (standaard 3; nooit tussen 22:00 en 08:00). `0` = uit. |
| | Planbespreking | `the coach plans` (standaard): direct in je kalender, jij zegt wat niet past. `session by session`: de trainingen één voor één. `all at once`: het hele plan met vinkjes. |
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
| `/seizoen` of `/season` | De weg naar je doel, in fases; `/seizoen nieuw` werkt hem opnieuw uit. |
| `/plan` | Het huidige plan tonen. |
| `/change <wat>` | Het plan aanpassen, bijv. `/change rustige runs iets sneller`. |
| `/goals` of `/doelen` | Je doelen en voortgang; `/goals <doel>` voegt er een toe. |
| `/log` of `/logboek` | Je logboek; `/log <wat>` voegt iets toe. |
| `/dagboek` of `/diary` | Je trainingsdagboek; `/dagboek <wat>` voegt iets toe. |
| `/races` | Je wedstrijden; `/races <omschrijving>` voegt toe of wijzigt. |
| `/fixed` | Je vaste wekelijkse trainingen; `/fixed <omschrijving>` voegt toe. |
| `/status` | Fitheid, vermoeidheid, vorm en het volume van deze week. |
| `/profiel` of `/profile` | Wat de coach van je weet en wat nog niet; `/profile <tekst>` voegt iets toe. |
| `/meeting` | De weekvergadering nu houden (terugblik + nieuw plan). Loopt je plan nog een paar dagen (midden in de week), dan is het een **check**: de hoofdcoach kijkt hoe je week gaat, je plan blijft staan en je krijgt hooguit een voorstel voor een aanpassing (✅ Aanpassen / 👍 Laat maar zo). `/meeting nieuw` maakt toch een nieuw plan. `/meeting 4` plant de komende vier weken in één keer (2 tot 5 kan ook). |
| `/checkin` | Opnieuw inchecken over je laatste training. |
| `/skip` | De openstaande check-in overslaan. |
| `/team` | De hoofdcoach stelt je vaste staf voor, met ✅ Zo starten / ✏️ Aanpassen. |
| `/intake` | De intake opnieuw doen. |
| `/help` | Alle uitleg in het kort. |

Elk ander bericht gaat naar de hoofdcoach. Zolang er een check-in openstaat, telt je volgende bericht als antwoord; gebruik `/skip` om over iets anders te praten.

## Updates en je gegevens
- Alles (profiel, doelen, logboek, plannen, check-ins, het gesprek) staat in de datamap van de app en gaat mee in de **back-ups** van Home Assistant. Dat van andere gebruikers staat in een eigen map per persoon (`/data/athletes/`).
- Bij een **update** blijven je gegevens en instellingen staan. Verandert de indeling van de instellingen, dan zet de app ze bij de eerste start zelf om. Maak voor de zekerheid vóór een update een back-up.
- Vanaf **1.2/1.3**: je coaches worden je vaste staf, precies zoals ze waren (zonder de triatloncoach, wiens werk de hoofdcoach overnam). Werd je al gecoacht, dan krijg je geen nieuwe intake; `/team` geeft een voorstel als je dat wilt.
- Vanaf **1.4**: er wordt niets omgezet; het trainingsdagboek is een nieuwe tabel naast je gegevens, en elke eerdere versie van je profiel blijft bewaard. Bij de eerste start komen je wedstrijden en doelen met een datum in je intervals.icu-kalender (wedstrijden die je er zelf al in had gezet, worden gekoppeld, niet dubbel aangemaakt).
- **Verwijder je de app**, dan worden ook je gegevens gewist. Zet bij opnieuw installeren een back-up terug.

## Privacy en veiligheid
- Je gegevens staan lokaal in Home Assistant. Voor elke vraag aan de coach stuurt de app de benodigde gegevens naar de **AI-aanbieder** die je kiest: je trainingsdata en wellness uit intervals.icu, je profiel (ook gezondheidsinformatie), je doelen, je logboek en je berichten. Lees het privacybeleid van je aanbieder.
- Foto's en video's die je in Telegram stuurt, worden niet gedownload of bewaard (de vorm- en videoanalist is er nog niet).
- Berichten via Telegram gaan via de servers van Telegram. Het chatvenster in Home Assistant loopt via je eigen Home Assistant (en via de cloud als je die gebruikt om op afstand in te loggen, bijv. Nabu Casa).
- De coach is **geen arts** en geeft geen medisch advies. Bij pijn, ziekte of twijfel: ga naar een arts of fysiotherapeut.

## Problemen oplossen
- **De app start niet of stopt meteen**: kijk op de tab **Logboek** van de app.
- **Beveiligingsscore**: de app heeft een eigen AppArmor-profiel (score 8). Voorlopig logt het alleen wat het zou blokkeren (in het logboek van de host, met `profile=endurance_coach`), dus het kan de app niet tegenhouden.
- **Het paneel vraagt om instellingen**: vul een AI-sleutel in bij ⚙️ Instellingen als die niet gedeeld wordt. **"Koppel intervals.icu"**: de hoofdcoach kan al praten, maar heeft je intervals.icu-sleutel (⚙️ Instellingen) nodig voor alles met je trainingen.
- **"Je hebt nog geen coach"**: de beheerder moet je gebruikersnaam toevoegen bij Configuratie → Gebruikers → Andere gebruikers.
- **Na de update ziet de verkeerde persoon het bestaande gesprek**: vul bij Configuratie → Gebruikers → Jij je eigen gebruikersnaam in en herstart de app.
- **"API key was rejected"**: de sleutel van intervals.icu of de AI-aanbieder klopt niet, of er is geen tegoed.
- **De Telegram-bot antwoordt niet**: is de app gestart? Wat zegt ⚙️ Instellingen → Telegram? Klopt het Chat-ID? Gebruikt een andere app of computer hetzelfde bot-token? Dat kan maar op één plek tegelijk.
- **Geen check-in na een training**: activiteiten die alleen via Strava in intervals.icu komen, zijn niet via de API beschikbaar. Koppel je horloge direct aan intervals.icu. Bij de eerste start slaat de bot bestaande activiteiten over en checkt hij alleen in bij nieuwe.
- **"… returned an empty answer"**: de AI-aanbieder (vooral Mistral) stuurt soms niets terug. De coach heeft het zelf al opnieuw geprobeerd; stuur je bericht nog een keer.
- **Een training staat dubbel in je kalender**: sinds 1.3.2 haalt de coach een dubbele vaste training zelf weg (alleen als hij ze er zelf in zette). Iets anders: verwijder er één in intervals.icu; de coach merkt dat op.
- **Instellingen kwijt**: instellingen bij ⚙️ Instellingen blijven alleen bewaard na **Opslaan**. Het paneel toont "Nog niet opgeslagen" en waarschuwt als je weggaat zonder op te slaan.
- **Workouts zien er raar uit op je horloge**: controleer na het eerste plan één training in intervals.icu.
- **Coach niet in het zijmenu**: zet **In zijbalk tonen** aan op de tab Info.
