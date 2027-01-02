# Dashboard Crude - WTI ("hetkoershuis.")

Publiek olie-dashboard van een olie-trader. Taal van de pagina en van de gebruiker: Nederlands.
Gehost op GitHub Pages (repo `koershuis-dashboard`, branch `main`, map root) op het eigen domein `hetkoershuis.nl` (bestand `CNAME`; DNS en registratie bij mijn.host). Niet verwijderen. De worker staat alle adressen toe (`Access-Control-Allow-Origin: *`).

## Bestanden

- `index.html`: de startpagina (hetkoershuis.nl). Zie "Startpagina".
- `beeldmerk-licht.svg`, `beeldmerk-donker.svg`, `straat.svg`: de tekeningen van de startpagina als losse afbeeldingen. Niet als losse lijnen in de pagina zetten: Safari op iPhone schilderde de pagina dan niet. De loop wordt op een canvas getekend.
- `olie.html`: het oliedashboard, de hele pagina (HTML, CSS en JS in één bestand, geen build). Leest de gegevens uit `window.DATA`, geladen uit `data.js`.
- `update.py`: draait via GitHub Actions. Haalt WTI en Brent op met yfinance (van elk één maandcontract, `CL??.NYM` en `BZ??.NYM`, dat met de meeste handel over 5 dagen; `CL=F` en `BZ=F` alleen als terugval, want die plakken contracten aan elkaar), nieuws via RSS (Google News, daarna Bing News, daarna OilPrice.com als terugval), vertaalt en classificeert koppen met Gemini, berekent de sentimentscore en schrijft `data.json` en `data.js`.
- `.github/workflows/update.yml`: draait `update.py` elke 5 minuten. Het secret `GEMINI_API_KEY` staat in de repository-instellingen.
- `worker.js`: Cloudflare Worker (staat niet in GitHub, draait bij Cloudflare op `hetkoershuis.replay-et.workers.dev`). Geeft live koersen van Brent en WTI terug voor de Vernieuwen-knop. Geen GitHub-token nodig.

- `bitcoin.html`: Bitcoin-dashboard, zelfde opbouw en stijl als `index.html`. Leest `bitcoin.js` / `bitcoin.json`, gemaakt door `update_btc.py` (BTC-USD en BTC-EUR). Live koersen bij Vernieuwen komen van Coinbase.
- `goud.html`: goud-dashboard, zelfde opbouw en stijl. Leest `goud.js` / `goud.json`, gemaakt door `update_goud.py` (zelfde nieuwsselectie als olie). Prijzen per troy ounce in USD en EUR; candles van het meest verhandelde COMEX-maandcontract (`GC??.CMX`), euro via `EURUSD=X`. Live koers van Coinbase (`XAU-USD`, `XAU-EUR`, spot); `correctie` rekent die om naar het contract. In het weekend "GESLOTEN".
- In app-vorm op een iPhone vervaagt iOS de bovenrand: op alle pagina's staat de kop daarom lager (klasse `ios-app` via `navigator.standalone`, gezet in `overgang.js`; `env(safe-area-inset-top)` is daar 0).
- **Desktop (900px en breder): geen hamburger maar een navigatie** (`.bovenmenu`): Olie dashboard, Goud dashboard, Bitcoin dashboard als gewone tekstlinks, het actieve dashboard vet met een lijntje eronder; geen achtergrond of pil (dat vond de gebruiker te aanwezig). Op de dashboards staat "hetkoershuis." bovenaan in het midden (klikbaar, naar de startpagina), de themaswitch rechtsboven en de links op de regel van Vernieuwen (tussen 900 en 1239px op een eigen regel erboven). Op de startpagina staan de links in een groene balk over de hele breedte (56px, crème tekst); de inhoud van het eerste scherm staat verticaal midden in de ruimte onder de balk. Er is per menu één lijntje (in `overgang.js`; dashboards 1,5px, startpagina 1px): op de dashboards staat het onder het actieve item, veegt het bij hover naar dat woord en daarna terug; op de startpagina (crème) verschijnt het alleen bij hover. Nooit twee lijntjes. Het menu is nergens sticky: het schuift met de pagina mee weg (op de startpagina hoort het bij het eerste scherm).
- Mobiel: menu linksboven (hamburger) op alle pagina's: een subtitel "Dashboards" met daaronder Olie (Brent/WTI), Goud, Bitcoin (zonder het woord "dashboard"; de desktopnavigatie houdt dat wel). Geen item voor de startpagina: daarheen ga je op de dashboards door op "hetkoershuis." bovenaan te tikken. **Volgorde altijd: olie, goud, bitcoin.**
- Links naar de startpagina zijn `href="./"` (nooit `index.html`: dat hoort niet in de adresbalk). Alle pagina's zetten Safari's eigen donker maken uit (`color-scheme: only light` in het lichte thema, plus `darkreader-lock`).
- `overgang.js`: overgang van de startpagina naar een dashboard (knoppen en menu) en terug naar de startpagina (menu); van dashboard naar dashboard niet met dit gordijn (zie hierna): een groen gordijn met een dak en "hetkoershuis." schuift omhoog en op het dashboard verder weg. Niet bij "beweging beperken". De kleur van het gordijn volgt het op de dashboards gekozen thema (groen bij licht, donkerblauw bij donker), ook van en naar de startpagina. Op de startpagina staat de hamburger vast bovenaan op alle drie de schermen.

- Van dashboard naar dashboard, **alleen op desktop** (mobiel niet vegen, dat wil de gebruiker niet): alleen het dashboard onder de kop veegt (later in de rij van rechts, eerder van links); de kop met naam, menu, themaswitch en Vernieuwen blijft op dezelfde plek (paginaovergang van de browser, in `overgang.js`). Prijs en score tellen pas als het dashboard stilstaat.
- `test-desktop.html`: de computerversie op een telefoon bekijken (zet in dat tabblad `desktoptest` in `sessionStorage`).

**Een wijziging aan opmaak of werking van het ene dashboard geldt ook voor de andere twee**, tenzij de gebruiker er één noemt.

## Regels die altijd gelden

1. **Verander alleen wat gevraagd wordt.** Geen "verbeteringen" die niemand vroeg. Er zijn eerder dingen kapotgegaan door meeveranderen.
2. **Donkere modus mag niet veranderen** tenzij daar expliciet om gevraagd wordt. Alle lichte-modus-werk is een aparte laag (`:root[data-theme="light"]`).
3. **Data, berekeningen en teksten niet aanpassen** bij een stijlwijziging.
4. **Test voordat je klaar meldt**, in een echte browser (Playwright, Chromium) met nepdata:
   - beide thema's (donker en licht; de startpagina is alleen licht),
   - smal (390px) en breed (1400px),
   - geen scriptfouten (`pageerror`),
   - de JS-syntax van elk `<script>`-blok met `node --check`.
5. **Geen vaste getallen of datums in tekst of grafieken.** Alles komt uit de data (zie "Dynamische onderdelen").
6. Bij twijfel over iets dat de gebruiker niet vroeg: vraag eerst.
7. **Wijzigingen direct doorvoeren in de pagina zelf** (en de andere betrokken bestanden), committen en pushen naar `main`, zodat ze meteen live staan. Geen aparte branch of pull request, tenzij de gebruiker daar om vraagt. Vraagt de gebruiker om een test, voorbeeld of testomgeving, maak dan een apart bestand (bijvoorbeeld `test.html`) en blijf van de echte pagina's af tot de gebruiker zegt dat het erin moet.
8. Omdat wijzigingen direct live gaan, is stap 4 (testen) verplicht voordat je pusht. Schrijf in de commitbericht kort wat er veranderd is, zodat de gebruiker het in de geschiedenis kan terugdraaien.

## Startpagina (`index.html`)

Drie volle schermen op mobiel, twee op desktop (900px en breder: scherm 1 en 2 zijn samengevoegd; de rechterkolom van scherm 1 heeft de titel "Alle koersen onder één dak.", de welkomsttekst, de regel over de dashboards, de drie knoppen, het lijntje en "Ik wil klant worden"). Het is een pager: het scrollen gebeurt binnen `main` met `scroll-snap`, geen bolletjes (op telefoons beweegt er niets met de vinger mee: een veeg gaat precies één scherm verder; vrij scrollen of halverwege blijven hangen mag nooit (een iPhone stopt een lopende beweging bij elke aanraking; `schuif` hervat hem daarom), en de browserbalk klapt zo niet in), wel een rustig wippend pijltje: scherm 1 onderaan, scherm 2 boven en onder, scherm 3 alleen boven. Geen lijnen of vlakken. De startpagina is er **alleen in het lichte thema**, zonder themaschakelaar (de gebruiker wilde dat); de keuze op de dashboards (`thema` in `localStorage`) blijft daarbij bewaard. Hamburgermenu bovenaan het eerste scherm, **geen merknaam in de kop**.

Op mobiel (onder 900px): "hetkoershuis." bovenaan in het midden van scherm 1 (schuift mee; alleen de menuknop staat vast), het pand zonder naam eronder (`beeldmerk-kaal.svg`), "Alle koersen onder één dak." boven de welkomsttekst, en op scherm 2 de titel "Verder kijken dan de koers." met dezelfde tekst als op desktop (hieronder). Op desktop blijft het zoals hieronder.

1. Het beeldmerk (pand) met het tekstlogo eronder op 40% van de pandbreedte (zoals de stijlgids), plus de welkomsttekst (desktop ernaast, mobiel eronder). Geen titel "Welkom bij".
2. Gecentreerd: "Alle koersen onder één dak." (Source Serif Pro), "Bekijk de stand van vandaag in een van onze dashboards." en drie secundaire knoppen (alleen een rand, geen achtergrond) "Olie (Brent/WTI)", "Goud" en "Bitcoin", onder elkaar. Daaronder een lijntje van 1px en de groene volkleurknop "Ik wil klant worden", die naar het contactformulier (scherm 3) schuift.
3. Titel "Neem contact met ons op.", formulier (labels "Volledige naam:", "E-mailadres:" en "Bericht:" boven het veld, knop "Verstuur bericht"), daaronder de animatie: de kleine auto blijft in het midden op de stoep, de straat schuift van rechts naar links en de auto stopt 3 seconden voor het koershuis. Bij binnenkomst op scherm 3 rijdt hij al (en staat na 5 seconden voor het koershuis). De dashboardknoppen op scherm 2 zijn even breed als de titel. Op desktop zijn de invoervelden op scherm 3 even breed als die knoppen. Precies 6 gebouwen (van links naar rechts: bakkerij, koershuis, boekhandel, kruidenier (tuitgevel, nummer 19), café, bloemenwinkel (nummer 24, gevelnaam "BLOEMIST"); nummers uit test-huizen.html; de onderste verdieping is bij elk pand net iets hoger of lager, bij de bloemenwinkel het hoogst; alleen in de animatie is de gevelnaam van het koershuis even groot als de andere) in koershuisstijl, direct op de stoep; geen weg, bomen of vliegtuig. De onderkant van de stoep is de onderkant van de pagina.
   Het formulier verstuurt direct via FormSubmit (`formsubmit.co/ajax/`) naar `ADRES` (in `index.html`); lukt dat niet, dan opent het mailprogramma van de bezoeker.

## Indeling

- **Kop**: geen ondertitel. "Marktmonitor · Olie/Goud/Bitcoin" staat op één lijn met Vernieuwen, met daaronder een rustig pulserend groen bolletje (ronde puls) en "LIVE". Gewone tekst: geen rand, achtergrond of knopuitstraling. Bij olie en goud zijn bolletje en tekst in het weekend en op beursfeestdagen (nieuwjaarsdag, Goede Vrijdag, eerste kerstdag; `beursDicht`, per jaar berekend) grijs en stil; de live koers wordt dan niet gebruikt en de laatste handelsdag blijft staan, met "GESLOTEN" in plaats van "LIVE"; Bitcoin is altijd live.
- **Mobiel** (onder 900px), van boven naar beneden: Brent en WTI, sentiment, technische analyse (grafiek), sentiment vs prijs, agenda marktmomenten.
- **Desktop** (900px en breder), twee kolommen:
  - links: Brent en WTI naast elkaar, één grafiek met de knop om te wisselen, sentiment vs prijs, agenda;
  - rechts: het sentimentblok. Dat wordt nooit langer dan de linkerkolom. Bij meer berichten scrolt de lijst binnen het blok.
- Bij één grafiek op desktop geen kader eromheen. Kaders om grafieken zijn er alleen bij twee grafieken naast elkaar.

## Kleuren

**Donker**: zoals het altijd was. Niet aanraken.

**Licht** (alles via CSS-variabelen en regels onder `:root[data-theme="light"]`):

- achtergrond `#FBE4D4`, blokken `#FFEADB`
- accent, titels, knoppen `#1C4F3C` (tekst op accentkleur `#FFEADB`)
- bullish groen `#1F8A5B`, bearish rood `#A8243A`, candles bearish `#8E1B2E`
- oranje `#E07B1F`
- highlight nieuwe sentimentitems `#FBE4D4`, niet vetgedrukt
- inactieve grafiekknop volledig transparant (in beide thema's)

## Dynamische onderdelen

- **Korte grafiek**: de laatste handelsmaand, gerekend vanaf vandaag (Europe/Amsterdam) een maand terug. Knop: "Laatste handelsmaand".
- **Lange grafiek**: de laatste 3 maanden, op dezelfde manier. Knop: "Laatste 3 handelsmaanden". `update.py` haalt daarom 4 maanden op.
- De grafiek schaalt mee met de breedte van het blok. De candles schalen mee (korte grafiek 65% van de ruimte per candle, lange 70%). De lettergrootte in de grafiek blijft gelijk.
- Er zijn geen stipjes bij toppen en dalen. Het rode rondje bij een doorbroken trendlijn blijft wel.
- Steun- en weerstandslijnen en de toelichting (Trend, Uitbraak, Recent, Steun, Weerstand, Scenario) worden volledig berekend uit de candles. Er komt geen Gemini-tekst meer in de toelichting (dat gaf tegenstrijdigheden).

## Trendlijnen (afgesproken theorie)

- Candles sluiten op elkaar aan (`sluitAan` in de dashboards, op verzoek van de gebruiker): open = slot van de vorige dag, high en low zo nodig mee opgerekt. Grafiek, trendlijnen, steun, weerstand en toelichting rekenen met deze candles; de data zelf blijft ongewijzigd.
- Het beginpunt van een trendlijn is altijd een bevestigde top of bodem, ook niet de hoogste candle zonder bevestiging.
- Een top bestaat alleen na een stijging: de topcandle zelf of de candle ervoor sluit omhoog. Een bodem alleen na een daling: de bodemcandle of die ervoor sluit omlaag.
- Een top is pas bevestigd als de volgende candle omlaag sluit (slot onder open). Een bodem is pas bevestigd als de volgende candle omhoog sluit.
- Voor trendlijnen ligt een top of dal altijd op de body (open of slot), nooit op een lont; een trendlijn mag door lonten. Ook steun en weerstand liggen op de bodies. De lijn loopt naar de laatste bevestigde top (of bodem) in de grafiek waarvoor dat kan. Het beginpunt is de eerdere top (bodem) die de meeste raakpunten geeft: bevestigde toppen binnen een halve gemiddelde candlegrootte van de lijn; bij gelijke stand de hoogste top (laagste bodem). Tussen begin en eind mag hij nooit door de body van een candle; erna telt alleen het slot: een slot voorbij de lijn is een doorbraak.
- Dalende lijn: van een hogere naar een latere, lagere bevestigde top, doorgetrokken met dezelfde helling tot de laatste candle. Stijgende lijn is het spiegelbeeld met bodems.
- Na een doorbraak krijgt de lijn een rood rondje; een nieuwe bevestigde top of bodem levert volgens dezelfde regel een nieuwe lijn op.
- Staat er geen geldige lijn in de data, dan tekent de pagina er geen. Dat is bedoeld.

## Sentiment

- Elke kop wordt door Gemini vertaald en geclassificeerd (bullish, bearish of neutraal). Neutrale koppen worden niet getoond.
- Gemini is soms overbelast: `gemini()` in `update.py` en `update_btc.py` probeert een rij reservemodellen, tot drie rondes, met een tijdbudget van 8 minuten per script. Koppen gaan in porties van 40.
- Score 0-100, berekend over een archief van 7 dagen. Gewicht per kop: halfwaardetijd 2 dagen, en bronweging (grote bronnen 1,0, andere 0,6).
- De lijst toont alleen 3 kalenderdagen (vandaag en de 2 dagen ervoor), zonder maximum aantal berichten, en alleen breaking headlines (Gemini markeert ze; achtergrond, jaaroverzichten, vooruitblikken en analyses vallen weg). Alleen koppen over olie, van wire-bronnen en Google News. Geen blogs en geen koppen die eindigen op een vraagteken. Geen bijna-dubbele koppen (bij olie: zie de tweede selectie).
- Tweede selectie (`selecteer`): geen vast aantal. Bij olie **niet samenvoegen tot verhalen**: elk nieuw incident, cijfer of besluit blijft staan op zijn eigen dag en tijd. Alleen een herhaling van precies hetzelfde feit valt weg (zelfde dag: de nieuwste melding blijft; latere dag: oud nieuws, telt niet). Vooraf ontdubbelen alleen bij (vrijwel) dezelfde kop of binnen 6 uur. Niet te streng (5 à 6 berichten vond de gebruiker te weinig). Bij Bitcoin alleen berichten die de markt duidelijk kunnen bewegen. De score telt alleen deze berichten; `archief` blijft volledig. Bij olie vallen koersberichten ("Brent daalt 3,5%") altijd weg (`KOERSBERICHT`), net als analyses en oud nieuws.
- Op mobiel (onder 900px) toont de lijst eerst 10 berichten; de knop "Nog N berichten ↓" (links, klein en rustig) laadt er telkens 10 bij. De nieuwe berichten komen na elkaar rustig van onderen omhoog. Ze komen eronder bij: het beeld blijft op de leesplek staan en schuift niet mee met de knop. Op desktop geen knop: daar scrolt de lijst in het blok.
- Geen emoticons in nieuwsberichten.
- Tags: "BULLISH" en "BEARISH" in hoofdletters, kleine afgeronde badges.
- In de technische toelichting zijn "opwaarts", "neerwaarts" en "zijwaarts" gekleurde gewone tekst in kleine letters (geen tags).

## Vernieuwen-knop

- Semi-live prijzen: alleen de twee prijsblokken verversen vanzelf (olie elke 30 s via de Worker, goud en Bitcoin elke 10 s via Coinbase), zonder tijdstip erbij; bij een wijziging telt het bedrag in 1,6 s rustig door naar de nieuwe stand (`zetPrijs`), zonder schuiven of oplichten (de gebruiker wilde het rustiger); niet in een verborgen tabblad, olie niet in het weekend. Bij laden, Vernieuwen en themawissel telt het op dezelfde manier op vanaf net onder de stand (`rolOpbouw`). Bij het laden verschijnt de prijs pas als de live koers er is (`toonPrijs`, uiterlijk na 4 s de laatste meting), zodat er nooit eerst een oude waarde staat.
- Haalt `data.json` en de live koersen (Worker) op, tekent alles opnieuw met de opbouw-animatie. Maakt geen stempel meer aan.
- De Worker geeft `BZ=F` en `CL=F`. `update.py` bewaart in `correctie` het verschil met het gekozen contract; de pagina telt dat bij de live prijs op. In het weekend zonder candle van vandaag wordt de live prijs niet gebruikt, zodat er niets verspringt.
- "Sentiment vs prijs" toont dagstempels uit `data.json` (`dagen`): per Nederlandse kalenderdag de laatste meting van die dag (score, Brent, WTI), 14 dagen bewaard. De tabel toont alle handelsdagen van de laatste 7 kalenderdagen (vandaag meegeteld). Handelsdag = er is een Brent-candle, dus weekenden en feestdagen vallen vanzelf weg. Percentages vergelijken met de vorige handelsdag; zonder meting een streepje. Dezelfde data voor iedereen, geen `localStorage`. De stempels komen uit de automatische updates van GitHub.
- De scoreteller en balk blijven op de oude waarde tot de verversing klaar is. De score begint bij laden, Vernieuwen en themawissel **altijd op 0** en telt in 1,6 s rustig uitlopend op (`telScore`); de balk schuift in dezelfde tijd mee vanaf 0.
- Het wisselen van thema speelt dezelfde opbouw-animatie af.

## Agenda marktmomenten

- Elk moment is een link (↗, nieuw tabblad) naar de bijbehorende pagina op het Nederlandse nl.investing.com (`AGENDA_PAGINA` per dashboard). Heeft een moment daar geen eigen pagina, dan de algemene koerspagina (goud of bitcoin).

## Overig

- Tabbladtitels beginnen met "Het Koershuis - " en daarna de zoekwoorden (start: "Het Koershuis - alle koersen onder één dak", zonder zoekwoorden, op verzoek van de gebruiker; dashboards: "olieprijs vandaag...", "goudprijs vandaag...", "bitcoin koers vandaag..."), met vaste spaties (`&nbsp;-&nbsp;`) rond het streepje: met gewone spaties laat Safari "Het Koershuis" weg in het tabblad.
- **SEO**: elke pagina heeft een eigen beschrijving, canonical, Open Graph/Twitter-gegevens (afbeelding `deel.png`, 1200×630), JSON-LD en een onzichtbare `h1` (`.alleen-lezer`). Daarnaast `robots.txt` en `sitemap.xml`. Nieuwe openbare pagina: in de sitemap; test- en kladpagina's: `noindex`.
- Lettertype: Wix Madefor Text, broodtekst gewicht 450, vet maximaal 700.
- Tijden altijd in Nederlandse tijd (Europe/Amsterdam, met zomer- en wintertijd).
- Bij `data.js` een cache-buster in de URL (`?t=`), en de pagina's hebben meta-tags tegen cachen.
- Op mobiel staat de regel "Laatste meting: …" niet in beeld (desktop wel).

## Huisstijl (bevroren op 29 december 2026)

De stijlgids staat in `stijlgids.pdf` (openbaar op de site, zonder link in het menu). De losse bestanden (PNG, SVG, PDF) staan in `huisstijl/`, met een downloadpagina. Niet aanpassen tenzij de gebruiker daar om vraagt.

- Op het balkon van het pand staat "k." (met punt), overal waar het pand voorkomt.
- Het pand is het logo en blijft altijd heel: geen uitsnedes. Enige uitzondering is de omslagfoto (X): alleen het dak met de bovenste ramen eronder, zonder naam en ondertekst.
- De naam hetkoershuis. is 40% van de pandbreedte, ook in posters en reclame.
- Crème is de standaard, groen de variant. Geen kaders, zegels of versieringen.
- App- en tabblad-icoon: groene "k." op crème (`icoon-32.png`, `icoon-180.png`, `icoon-512.png`).
- Geen webbanners en geen pagina briefpapier/e-mail.
