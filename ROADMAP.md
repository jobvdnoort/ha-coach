# Roadmap: versie 1.0.0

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
- Idee: actieve blessures en vakanties ook als notitie in de intervals.icu-kalender zetten.
