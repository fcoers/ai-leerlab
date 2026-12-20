# ai-leerlab.nl

De site van AI-leerlab: tutorials, tools en korte uitleg over leren en werken met AI, van Frits Coers.

Het is een statische site. Je schrijft een artikel in Markdown, een klein script maakt er gewone HTML van, en Plesk serveert alleen die HTML. Er draait niets op de server en er is geen database.

## Hoe het werkt

- Je bouwt op je eigen Mac. Het script `bouw.py` zet alles uit `inhoud/` om naar HTML in `public/`.
- `public/` gaat mee in de repository. Plesk haalt de repository op en laat alleen `public/` zien.
- Plesk hoeft dus niets te bouwen. Dat is de eenvoudigste variant: geen extra software op de server, en wat je lokaal ziet, is wat er online komt.

Nodig op je Mac: Python 3 (staat er al) en git. Voor de deelafbeeldingen ook Google Chrome.

## Lokaal bekijken

```
cd "…/Claude/Projecten/AI-leerlab/site"
python3 bouw.py --bekijk
```

De browser opent http://localhost:8000. Stoppen doe je met Ctrl+C in het Terminal-venster. Na een wijziging bouw je opnieuw en ververs je de pagina.

### Stijl Fris licht (klus 1473)

De site is alleen licht; er is geen donkere stand meer (Frits, 07-12-2026). De opmaak van de pagina's die `bouw.py` maakt staat in `statisch/assets/fris.css`, naar `Styleguides/AI-leerlab/DESIGN.md`. `statisch/assets/site.css` blijft staan voor de apps (taaloefenen, lesquiz, wiskunde-oefenen, power-bi-lessen), die hem zelf laden. De letters zijn Inter en Inter Tight, in `statisch/assets/fonts/`.

De auteurs staan in `site.json` onder `auteurs`; de eerste is de standaard. Een artikel van een andere auteur krijgt `auteur: <slug>` in het kopje. Elke auteur krijgt een pagina `/auteurs/<slug>/`. Zet een auteur er pas in als naam, functie, korte tekst en foto compleet zijn.

### Nieuws (klus 1633)

De pagina Nieuws komt uit `inhoud/nieuws/nieuws.json`. Dat bestand schrijft de Productiviteit-app elke werkdag (planner, of Nu bijwerken); met de hand pas je het niet aan. Is het bestand er niet, dan bouwt `bouw.py` geen pagina, geen menu-item en geen sitemapregel. Is het kapot of onvolledig, dan stopt de bouw met een foutmelding voordat `public/` wordt leeggemaakt.

- `site.json` onder `nieuws`: titel, beschrijving, kop, inleiding, de volgorde van de vakgebieden, hoeveel dagen open staan (de rest staat achter Eerder nieuws) en de zin onder de trends. Met `"status": "concept"` staat de pagina op `/test/nieuws/` met noindex, buiten de sitemap, en staat Nieuws alleen op die pagina zelf in het menu. Haal die regel weg om live te gaan: dan `/nieuws/`, in de sitemap, en Nieuws direct na Leren in menu en voet.
- Ouder dan vier werkdagen: de bouw van 06.15 uur zet er een rustige melding bij dat het nieuws even niet is bijgewerkt.
- Het filter (`statisch/assets/nieuws.js`) verbergt alleen; zonder JavaScript staat alles er, zonder knoppen. `?vak=ai` kiest een vakgebied bij het openen.
- Trendpagina's: staat er `trendpaginas` in het bestand, dan krijgt elke trend `/nieuws/trends/<slug>/` (ook als hij deze week stil is, met een rustige melding) en is er een index `/nieuws/trends/`; op /nieuws/ wordt de titel van de trend de link en staat op de kaart het begin van de uitleg, één of twee hele zinnen (`trend_kort` in `bouw.py`). Zonder uitleg toont de kaart alleen vakgebied en titel. Velden: zie `proef/README.md`.
- Proef met verzonnen berichten: zie `proef/README.md`. Deelafbeelding: `python3 maak-deelafbeeldingen.py --nieuws`.

## Een nieuw artikel toevoegen

1. Maak een bestand in `inhoud/leren/`. De bestandsnaam wordt het adres: `inhoud/leren/prompts-schrijven.md` komt op `https://ai-leerlab.nl/leren/prompts-schrijven/`. Gebruik kleine letters en streepjes.
2. Zet bovenaan het kopje. Kopieer het van een bestaand artikel en pas het aan:

   ```
   ---
   seotitel: Prompts schrijven die werken
   beschrijving: Eén of twee zinnen voor Google, hooguit 155 tekens.
   kaarttekst: De uitleg op de kaart op de beginpagina, twee regels.
   soort: uitleg
   categorie: didactiek
   tags: lesontwerp, toetsing
   voor: studenten, docenten
   avatar: onno-rust
   datum: 2026-10-14
   ---
   ```

   - `seotitel` is de titel in Google en in het tabblad, hooguit ongeveer 50 tekens (" · AI-leerlab" komt er vanzelf achter).
   - `soort` is `uitleg`, `tutorial`, `tool` of `verhaal`.
   - `categorie` en `tags`: zie hieronder, "Categorieën, onderwerpen en series".
   - `avatar` is de naam van een bestand in `statisch/assets/img/avatars/` zonder `.webp`. Kies het teamlid dat bij het onderwerp past, in rustpose; een tutorial krijgt de rolpose. Bij een artikel of seriedeel mag een handeling (lezen, nadenken, controleren, uitleggen, overdragen, bouwen) als die de kern van het stuk is; oeps en vragend alleen als de titel erover gaat, blij nooit in een kop (regel in `Styleguides/AI-leerlab/DESIGN.md`). Nooit dezelfde figuur als het artikel waar je naar verwijst: `bouw.py` vergelijkt het deel vóór het eerste streepje, dus `james-overdragen` in de kop en `james-rust` in een verwijsblok telt als twee keer James, en het blok krijgt dan het icoon.
     De vorm is `<teamlid>-<versie>`, in kleine letters: `james-rust`, `james-rol`, en straks ook expressies als `james-blij` of `james-vragend`. In de contentkalender van de Productiviteit-app kiest Frits het figuur per artikel (teamlid, dan versie). De app leest de versies uit de bestandsnamen van Anouks stills (`Styleguides/Windesheim/Leveringen/Avatars 3D - set 2/Stills/` en `Avatars 3D - expressies/Stills/`, `<Naam> - <versie>.png`); `James - blij.png` wordt `avatar: james-blij`. Staat er nog geen `james-blij.webp` in `statisch/assets/img/avatars/`, dan waarschuwt `bouw.py` en blijft het figuur weg; de app zegt dat bij de keuze ("nog niet op de site").
     Alle negen expressies van de negentien teamleden staan er sinds 03-10-2026 als webp (Cor niet: hij hoort niet bij het team op de site). Ze staan op de schaal van de rustpose van dezelfde figuur: uit de still bijgesneden op de figuur en verkleind met dezelfde factor als rust (bij Job wordt 1635 px 560 px), niet passend gemaakt op 560 px. Daardoor verschillen de bestanden in hoogte; `bouw.py` zet de verhouding tot de rustpose als `--schaal` op het beeld en de css vermenigvuldigt de vaste hoogte (220 px in de kop) daarmee, zodat het lijf even groot blijft. Nieuwe versie erbij: zelfde werkwijze, webp kwaliteit 80.
   - `cover`, `cover_soort`, `cover_focus` en `cover_alt` (optioneel): het beeld van het artikel. Zie "Covers" hieronder.
   - `datum` in de toekomst plant het artikel: het gaat op die dag online (zie Gepland publiceren).
   - `bijgewerkt: 2026-11-02` zet je erbij als je een artikel later aanpast.
   - `status: concept` zet het artikel op `/test/<naam>/`, met noindex, zonder dat het op de beginpagina of in de sitemap staat. Haal de regel weg als het live mag.
   - `uitgelicht: ja` zet een item groot bovenaan de beginpagina. Zet dat bij één item tegelijk; staat het bij meer items, dan neemt de beginpagina het nieuwste en waarschuwt het script.
   - `uitgelicht: categorie` maakt het artikel de grote kaart in het blok van zijn categorie op de beginpagina. Eén per categorie; staat het bij meer, dan neemt de beginpagina het nieuwste en waarschuwt het script. Zonder keuze wordt het nieuwste artikel van de categorie de grote kaart.
3. Daaronder de tekst, gewoon in Markdown. De eerste regel `# Titel` wordt de titel van de pagina. Een losse regel "Frits Coers, docent bij Windesheim" direct onder de titel laat `bouw.py` weg: Frits is de enige auteur (afspraak Frits, 01-10-2026). Hij blijft author in schema.org. Staat zijn naam ergens anders, of begint een gewone alinea ermee, dan blijft die staan.
4. Onderaan, na een regel met `---`, de GenAI-vermelding die begint met `**Transparantie GenAI.**`. Die is verplicht bij artikelen; zonder vermelding waarschuwt het script. Alleen artikelen krijgen hem. De beginpagina, `/leren/`, `/over/`, de 404 en tutorials niet: daar stoort hij (afspraak Frits, 30-09-2026). Zet er `Human-AI Agency Label: <label>.` in: op de site wordt dat één zin met het label, en de rest komt in een uitklap. De bron van de labels (Boetje & Baake) komt er vanzelf onder als je een label noemt.
5. Verwijzen naar een tutorial, tool of ander artikel gaat met een blok:

   ```
   > [!tutorial]
   > **Bouw je eigen AI-team**
   > Eén regel uitleg.
   > [Naar de tutorial](/leren/bouw-je-eigen-ai-team/)
   ```

   Gebruik `[!tutorial]` of `[!tool]` voor het groene verwijsblok en `[!lees-ook]` voor een ander artikel. Hooguit twee per artikel en niet twee direct onder elkaar.
6. Stappen die verschillen per besturingssysteem zet je in een uitklap per systeem. De lezer klapt zelf het deel voor Mac of Windows open; dicht staan ze de tekst niet in de weg.

   ```
   > [!mac] Python installeren
   > Open Terminal.
   >
   > 1. Typ:
   >
   > ```
   > python3 --version
   > ```
   >
   > 2. Zie je 3.10 of hoger, dan ben je klaar.

   > [!windows] Python installeren
   > ...
   ```

   - De titel staat op dezelfde regel als `[!mac]` of `[!windows]`. Daaronder alles wat Markdown kan: alinea's, lijsten, codeblokken. Elke regel begint met `>`, ook de lege.
   - Zet een lege regel (`>`) vóór en na een codeblok. Een genummerde lijst die na een codeblok verdergaat, telt door: `2.` blijft 2.
   - Twee blokken met alleen een lege regel ertussen worden één paar met één rand. Zet Mac eerst, dan Windows.
   - Is een stap voor beide systemen gelijk, schrijf hem dan gewoon in de tekst en niet twee keer.
7. Bouw en kijk: `python3 bouw.py --bekijk`. Het script noemt onder "Let op" wat er ontbreekt of mis is, bijvoorbeeld een link naar een pagina die niet bestaat.
8. Wil je een eigen deelafbeelding voor LinkedIn en Teams: `python3 maak-deelafbeeldingen.py` maakt er een voor elk artikel dat er nog geen heeft. Bouw daarna opnieuw.

Een foto of schermafbeelding zet je in `statisch/assets/img/` en gebruik je in de tekst met `![Wat erop staat](/assets/img/naam.webp)`.

## Categorieën, onderwerpen en series

Vier velden in het kopje. De namen zijn vast; de contentkalender in de Productiviteit-app schrijft dezelfde regels. De lijsten staan op één plek, in `site.json` (`categorieen`, `onderwerpen`, en onder `kopje` een korte uitleg per veld).

| Veld | Waarde | Voorbeeld |
|---|---|---|
| `categorie` | precies één slug: `praktijk`, `didactiek`, `techniek` of `onderzoek`. Verplicht | `categorie: didactiek` |
| `tags` | 0 tot 3 onderwerpen uit de lijst in `site.json`, met komma's | `tags: lesontwerp, toetsing` |
| `serie` | naam van een bestand in `inhoud/series/`, zonder `.md` | `serie: masterproject` |
| `deel` | het nummer binnen de serie, alleen samen met `serie` | `deel: 3` |

- Een artikel blijft altijd op `/leren/<naam>/`. De categorie zit niet in het adres, dus een artikel van categorie wisselen breekt geen link. Daarom mag een artikel niet `praktijk`, `didactiek`, `techniek` of `onderzoek` heten.
- Elke categorie met artikelen krijgt een eigen pagina, `/leren/<categorie>/`, en een tab bovenaan Leren. Een categorie zonder artikelen verschijnt nergens: geen tab, geen pagina, niet in de sitemap.
- Een onderwerp staat als tekst onder het artikel. Pas vanaf drie artikelen krijgt het een pagina `/onderwerp/<tag>/` en wordt het een link. Een nieuw onderwerp zet je in `site.json` als twee artikelen het nodig hebben. Nooit de naam van een categorie, soort of product.
- "Verder in het lab" staat onder elke uitleg (klus 559, Bram): drie kaarten met cover, eerst uit dezelfde categorie (wat de meeste onderwerpen deelt eerst), aangevuld met items die onderwerpen delen. Wat de tekst zelf al noemt (verwijsblok, "Lees ook" of een gewone link) staat er niet in, en seriedelen ook niet. Onder een tutorial, tool of seriedeel staat het nooit (Frits, 01-10-2026: de onderkant was te druk).

### Series

Een serie is een bestand in `inhoud/series/`, bijvoorbeeld `masterproject.md`, met `titel`, `kaartnaam` (een korte naam voor smalle kaarten en het kruimelpad op mobiel, hooguit ongeveer 18 tekens; zonder neemt het script de titel), `seotitel`, `beschrijving`, `lede`, `categorie`, `avatar`, `ritme` (bijvoorbeeld `elke week`), eventueel `dag` (`donderdag`), `status` (`lopend` of `afgerond`) en optioneel `delen` (het geplande aantal, bijvoorbeeld `delen: 7`; alleen dan staat er "deel 3 van 7", anders "3 delen verschenen"). De tekst onder het kopje wordt "Over deze serie". Een deel is een gewoon artikel met `serie:` en `deel:` in het kopje.

Een serie verschijnt pas als er minstens één deel gepubliceerd is: een deel zonder `status: concept` en met een datum van vandaag of eerder. Tot dan staat Series niet in het menu en niet in de voet, is er geen pagina `/series/` of `/series/<naam>/`, staat er niets over op de beginpagina en niets in de sitemap. Dat regelt `bouw.py` vanzelf; zodra het eerste deel online gaat (ook via gepland publiceren), komt alles tegelijk.

`inhoud/series/masterproject.md` staat er al, met een werktitel. De echte naam zet je daar neer voordat deel 1 verschijnt. `inhoud/series/bouw-je-eigen-productiviteitsapp.md` is sinds 08-11-2026 een cursus (zie hieronder, Cursus).

Wat er dan komt:

- `/series/` met alle series en `/series/<naam>/` met de delen in leesvolgorde, "Begin bij deel 1" en "Lees het nieuwste deel". Staat het volgende deel gepland, dan zegt de pagina "Deel 6 verschijnt op donderdag 12 november".
- Op een deel: kruimelpad Series / <serie>, het label "Deel 3", in de kop onder de feiten een korte balk met de delen en (niet bij deel 1) "Deel 3 van de serie. Begin je hier? Lees eerst deel 1" (08-10-2026), onderaan vorige en volgende plus "Alle delen van deze serie". Een deel dat nog niet uit is, heeft in de balk geen link en geen titel; alleen het eerstvolgende noemt zijn datum ("Volgt op 12 oktober"). Geen "Verder in het lab", en de onderwerpen zonder links. In "Verder in het lab" bij andere artikelen komen geen seriedelen.
- Op de beginpagina staan lopende series als lijn met haltes (zie "De beginpagina"); de delen tellen in het blok van hun categorie mee als gewone artikelen.
- Een RSS-feed per serie: `/series/<naam>/feed.xml` (zie "RSS-feeds").

`bouw.py` waarschuwt onder "Let op" bij: geen of een onbekende categorie, een onbekend onderwerp, meer dan drie onderwerpen, een serie zonder deelnummer of een deelnummer zonder serie, een serie die niet bestaat, een deelnummer dat twee keer voorkomt, en een artikel dat heet als een categorie.

### Cursus (klus 402)

Een serie waarin je iets bouwt, is een korte cursus (Leerpad, Frits 08-11-2026; regels in `Styleguides/AI-leerlab/DESIGN.md`, Cursuspagina, Route, Cursusrij en Kop van een stap). Zet in het seriebestand `soort: cursus`. Een serie die je leest als verhaal houdt de gewone seriepagina.

Velden in het seriebestand, naast de gewone: `lede` is de belofte, `voor_wie`, `voorkennis_geen` (wat je niet hoeft te kunnen), `voorkennis` (regels gescheiden door `|`, elk met een icoon ervoor: `[laptop]`, `[assistent]`, `[terminal]`), `doelgroep` (educationalRole voor schema.org, bijvoorbeeld `teacher`), `route_intro`, `zijpad` en `zijpad_na` (hooguit één zijpad), `eind_titel` en `eind_tekst`, `beeld` met `beeld_alt` en `beeld_onderschrift` (het eindresultaat in de kop; vervangt de avatar), en `staptitel_als_kop`.

Velden per stap, ook in het seriebestand en niet in het artikel (de artikelen in `inhoud/leren/` komen uit de contentkalender en de commit-controle houdt een directe wijziging tegen): `<adres>.staptitel` (begint met een werkwoord), `<adres>.resultaat` (de zin onder de stap en in "Klaar als"), `<adres>.doetijd` in minuten (een schatting) en optioneel `<adres>.klaar_als` als "Klaar als" iets anders moet zeggen dan het resultaat. `<adres>` is het adres van het artikel, de bestandsnaam zonder `.md`. De teksten zijn van Kamiel.

- `staptitel_als_kop: ja` maakt de staptitel ook de kop van het artikel: h1, kaarten, feed, vorige en volgende, schema.org headline. Adres, canonical en seotitel blijven. Met `nee` komt de kop uit de tekst terug. Sinds 08-11-2026 staat hij op `ja` (Frits).
- De cursuspagina staat op het adres van de serie: kop met belofte, lezen (uitgerekend) en doen (opgeteld, in halve uren), de knop, "Voor wie" en "Wat je nodig hebt", en de route. Op de beginpagina en op `/series/` staat de cursusrij met de mini-route; op de beginpagina in de laag "Cursussen en series".
- Bovenaan elke stap: "Stap 3 van 6" met de stapbalk (vervangt "Plek in de serie"), het blok "Klaar als" met "Dit werkt bij mij", en vorige en volgende (stap 1 linkt naar de cursus). De serienavigatie onderaan blijft.
- Voortgang staat alleen in de browser van de lezer: `localStorage`, sleutel `ail-cursus:<naam>`, met de stappen die zelf zijn afgevinkt. Een functionele voorkeur, net als de spreker: geen account, niets wordt gemeten. Een klein script in de head en `statisch/assets/cursus.js` (onderaan, zonder defer) zetten de stand vóór de eerste weergave. Zonder JavaScript staat er "Begin bij stap 1" als gewone link en is er geen afvinkknop.
- Schema.org: de cursuspagina is `Course` en `CreativeWorkSeries` met de stappen als `hasPart` (`LearningResource` met position, timeRequired en teaches); een stap is `Article` en `LearningResource` met isPartOf, position, timeRequired, teaches en competencyRequired.
- `bouw.py` waarschuwt bij een stap zonder staptitel, resultaat of doetijd, een zijpad dat geen stap is of geen `zijpad_na` heeft, een cursus zonder beeld, `voor_wie` of `eind_titel`, en een seotitel van een serie boven 65 tekens met de merknaam.

### RSS-feeds

- De hele site: `https://ai-leerlab.nl/feed.xml` (03-10-2026). Alle gepubliceerde items, nieuwste bovenaan, met titel, link, beschrijving, publicatiedatum en categorie. Een seriedeel heet daarin "Deel 2: <titel>". Concepten (`/test/`) en geplande artikelen staan er niet in; een gepland artikel komt erin op de dag dat de ochtendbouw het publiceert.
- Elke pagina heeft in de kop `<link rel="alternate" type="application/rss+xml" href="/feed.xml">`, zodat een feedlezer de feed vindt als je alleen ai-leerlab.nl invoert. Op een seriepagina staat de seriefeed er als tweede onder.
- In de voet van elke pagina staat de link "RSS-feed".
- Rechts daarnaast staan de profielen van Frits als icoon (03-10-2026): LinkedIn en Instagram (@ai_leerlab). Ze komen uit `sameAs` in `site.json`; zet je daar een adres met instagram.com bij, dan verschijnt het icoon bij de volgende bouw vanzelf. Iconen in lijnstijl, klikvlak 44 px, openen in hetzelfde tabblad zoals de andere links.
- Per serie blijft er een eigen feed: `/series/<naam>/feed.xml`.
- Beide feeds maakt `bouw.py` (`bouw_site_feed` en `bouw_feed`). Controleren kan met https://validator.w3.org/feed/.

## Covers (klus 559)

Elk item heeft één beeld in één vaste vorm: 16:9, haarlijn, 8 px afronding (4 px binnen een kaart, 14 px in de kop van een artikel). Ontwerp van Bram, regels in `Styleguides/AI-leerlab/DESIGN.md` (Cover). Het staat op de kaarten, in de lijst op Leren, op het uitgelichte item en op de grote kaart van een categorieblok (daar vervangt het de bel met het figuur). De serierij op de beginpagina krijgt geen beelden.

In het kopje:

```
cover: /assets/img/eindproduct-voor-en-na.webp
cover_soort: vol
cover_focus: 50% 55%
cover_alt: Wat erop staat, als het beeld informatie draagt
```

- `cover_soort` is `vol` (een 3D-scène of foto die zelf licht en rustig is; vult het kader), `plaat` (al het andere, zoals een schermbeeld: op munt, linksboven uitgesneden en aflopend over de onderrand) of `figuur` (een teamlid op de plaat; dan is `cover` de naam van een avatar, of laat je `cover` weg en neemt het script de `avatar`). Twijfel je: kies de plaat.
- `cover_focus` is alleen voor vol: welk punt van het beeld in beeld blijft, als twee percentages (links-rechts, boven-onder).
- Zonder `cover` neemt het script het eerste beeld uit de tekst op de plaat, en anders de avatar als figuur. Zo hebben alle bestaande artikelen nu een beeld.
- Alleen een cover die in het kopje staat (vol of plaat) komt groot onder de kop van het artikel; de avatar in de kop vervalt dan. Een beeld dat het script zelf uit de tekst haalt, komt niet in de kop, anders staat het twee keer op de pagina.
- `bouw.py` maakt van elke cover verkleinde versies (800 en 1600 px, voor `srcset`) en drie beelden zonder tekst voor Google (1200 × 675, 1200 × 900 en 1200 × 1200, in `image` van het schema), in `public/assets/img/cover/`. Daar is Pillow voor nodig (staat op de Mac). Een bestand dat er al was, gaat ongewijzigd mee: de naam bevat een vingerafdruk van bron en instelling. Zonder Pillow (de ochtendbouw) gebruikt de site wat er al was; ontbreekt iets, dan waarschuwt het script en valt het terug op het bronbeeld en de deelafbeelding.
- Elke pagina die niet op noindex staat, heeft `<meta name="robots" content="max-image-preview:large">`.
- `maak-deelafbeeldingen.py` maakt de deelafbeelding voor LinkedIn van dezelfde cover, met de titel ernaast. Een bestaande deelafbeelding blijft staan.

## Leren

Variant A uit Brams schetsen (Frits, 24-10-2026): bovenaan de categorieën als echte links naar de categoriepagina's, daaronder een filter op soort en voor wie, dan het item met `uitgelicht: ja` (anders het nieuwste) groot, en daaronder een lijst per maand met een klein beeld. Rechts staan de series en de onderwerpen met een eigen pagina. Het filter werkt in de pagina met `statisch/assets/filter.js`; alle items staan in de HTML, zonder JavaScript is de filterrij verborgen. De categoriepagina's houden het raster van kaarten.

In de voetregel van kaart en rij staat na voor wie de leestijd ("8 min lezen", hele minuten naar boven), bij een tutorial de `duur` ("Vier stappen"), bij een tool niets. Op de telefoon staan voor wie en leestijd onder elkaar.

## Delen

Onder elk artikel, elke tutorial en elk seriedeel staat een rij "Delen" met drie iconen, direct onder de onderwerpen (03-10-2026, idee 3 uit Brams featureideeën):

- LinkedIn: een gewone link naar `linkedin.com/sharing/share-offsite/?url=…`, opent in een nieuw tabblad.
- Mail: een `mailto:`-link met de titel als onderwerp en titel plus adres in de tekst.
- Link kopiëren: zet het adres op het klembord en toont "Gekopieerd" naast de knop (ook voor schermlezers). Dit is het enige stukje JavaScript, `statisch/assets/delen.js`, van ons zelf. De knop staat in de HTML op `hidden` en verschijnt pas als het script draait; zonder JavaScript blijven LinkedIn en mail over.

Alle drie gebruiken het canonieke adres op https://ai-leerlab.nl. Geen knoppen of scripts van LinkedIn of andere diensten, dus geen trackers en geen extra cookies. Een concept onder `/test/` krijgt geen deelrij. Iconen in dezelfde lijnstijl als de profielen in de voet, klikvlak 44 px, icoon 24 px. Code: `delen_html` in `bouw.py`, opmaak onder `.deelrij` in `site.css`.

## Tools

Een tool is een `.html`-bestand in `inhoud/tools/` met een kopje, net als de tutorial (`soort: tool`), plus een eigen script in `statisch/assets/` via `script:` in het kopje. Live komt hij op `/tools/<naam>/`; met `status: concept` op `/test/<naam>/`.

- Zodra er een live tool is, maakt `bouw.py` de pagina `/tools/` (teksten onder `tools` in `site.json`) en staat Tools in het menu en de voet. Zonder live tool verschijnt er niets.
- Een tool hoort net als een artikel bij een categorie: hij staat op Leren, op de categoriepagina en in het categorieblok op de beginpagina. Het kruimelpad is Tools.
- `uitgelicht: categorie` werkt ook voor een tool: hij wordt de grote kaart in het blok van zijn categorie op de beginpagina en staat vooraan op de categoriepagina.

- Zet `transparantie: **Transparantie GenAI.** … Human-AI Agency Label: <label>.` in het kopje, dan krijgt de tool dezelfde GenAI-vermelding als een artikel. Tutorials krijgen hem niet.
- Zet `<!--deelknoppen-->` in de tekst en de deelrij komt op die plek in plaats van onderaan, bijvoorbeeld bij een uitslag. Die rij staat er ook in de testversie en deelt dan al het live adres.

### Zelftest: welk Human-AI-label past bij jou?

`inhoud/tools/zelftest-human-ai-label.html` met `statisch/assets/zelftest.js` (03-10-2026). Live op `/tools/zelftest-human-ai-label/`, categorie Didactiek, met `uitgelicht: categorie` (Frits, 03-10-2026). Het oude testadres `/test/zelftest-human-ai-label/` verwijst met een 301 door (`statisch/.htaccess`). Tekst en scoring van Dide (`Leveringen/_bron/Zelftest Human-AI-label.md`; deel A staat er letterlijk in).

- Eén vraag per scherm. Op mobiel past een vraag met zijn antwoorden op één scherm, je raakt je plek niet kwijt en Volgende staat steeds op dezelfde plek. De vragen zijn gewone fieldsets met keuzerondjes; het script toont er één tegelijk en zet de focus op het antwoord, zodat een schermlezer de vraag voorleest.
- Alles gebeurt in de browser: niets wordt verstuurd of opgeslagen, ook de taak niet. Zonder JavaScript blijft het formulier weg en staat er een melding; de negen labels, de disclaimer en de bronnen blijven leesbaar.
- Uitslag: alleen het label, eventueel een tweede (som hooguit 2 lager) of bij een niet te beslissen gelijke stand twee labels. Geen punten of percentages. De puntentabel staat bovenin `zelftest.js` (`PUNTEN`), de uitslagregel in `uitslag()`.
- Na een wijziging in de scoring: draai Dides twaalf testgevallen. `uitslag()` laadt ook in Node (`require('./statisch/assets/zelftest.js').uitslag(['A', …])`).

## Apps

Een app is een map in `inhoud/apps/<naam>/` met een bestand `app.json` en de bestanden van de app (14-10-2026). `bouw.py` kopieert de map naar `/apps/<naam>/` en zet in elk `.html`-, `.php`-, `.css`-, `.js`- en `.xml`-bestand `{{versie}}` om in het versienummer van de bouw, zodat een nieuwe css of js meteen geladen wordt.

```
{
  "titel": "Naam van de app",
  "kaarttekst": "Eén of twee zinnen voor de kaart op /apps/.",
  "zichtbaar": false,
  "artikel": "/leren/<naam>/",
  "lesapp": true
}
```

- `zichtbaar: true` zet de app als kaart op `/apps/`, met een link naar het artikel als `artikel` is ingevuld. Zodra er één zichtbare app is, staat Apps in het menu en de voet, krijgt `/apps/` de hele vindbaarheidschecklist (CollectionPage met WebApplication) en komt de pagina in de sitemap. Zonder zichtbare app bestaat `/apps/` wel, maar op noindex en buiten menu en sitemap.
- `lesapp: true` is een app voor in de les: eigen pagina's met `noindex`, geen Analytics en niet in de sitemap. Niet blokkeren in `robots.txt`, anders leest Google de noindex niet.
- Teksten van `/apps/` (titel, beschrijving, lede, GenAI-vermelding) staan onder `apps` in `site.json`.
- Een nieuwe app: map maken, `app.json` invullen, `python3 bouw.py --bekijk`, pushen. Een grotere app mag in React gebouwd worden; zet dan het resultaat van die bouw in de map.

### Postvak (gedeeld door alle apps)

`inhoud/apps/postvak/`: de brievenbus voor persoonsgegevens (16-10-2026). Een app legt een inzending met naam in het postvak (`pv_leg()` in `lib/kern.php`); de Productiviteit-app op de Mac haalt op (`ophalen.php`) en bevestigt (`bevestigen.php`), en pas dan wist de server. Niet opgehaald na 3 dagen: toch weg, bij bezoek en via de geplande taak `lib/opruimen.php` in Plesk. Eén sleutel voor alle apps, header `X-Postvak-Sleutel`; de server kent alleen de SHA-256-hash (`postvak_sleutel_sha256` in het configbestand). `lib/kern.php` is ook de gedeelde kern voor config, database, JSON-fouten en rem. Koppelvlak: `Projecten/AI-leerlab/Leveringen/_bron/Lesquiz/Koppelvlak postvak.md`.

### Lesquiz (aanwezigheid en drie vragen)

`inhoud/apps/lesquiz/`: studentpagina (`?les=CODE`), dashboard (`scherm/?s=<geheime sleutel>`), API in PHP (`api/`) en een PowerPoint-invoegtoepassing (`powerpoint/`). Er is geen online beheer: de Productiviteit-app stuurt lessen, vragen en open/dicht via `api/lessen.php`, met de sleutel van het postvak. Een inzending wordt gesplitst: met naam naar het postvak, naamloos (les en antwoorden) in `lq_antwoord` voor het dashboard. Database: MySQL/MariaDB op de hosting; de tabellen (`lq_...`, `pv_...`, `ap_rem`) maakt de site zelf bij het eerste gebruik. Het configbestand `apps-config.php` (één voor alle apps) staat buiten de webroot (in Plesk in de map `private` naast `httpdocs`) en nooit in deze repository. Na het sluiten toont de uitslag per vraag ook het goede antwoord (klus 1088): `api/stand.php` geeft `goed_antwoord` alleen mee als de quiz dicht is; `les.php` en de studentpagina krijgen het nooit. Handleiding: `Projecten/AI-leerlab/Leveringen/Lesquiz/Handleiding lesquiz.html`.

Klasweergave (16-10-2026): het dashboard opent op een instructie voor studenten (QR, kort adres, code, drie stappen, aantal ingezonden). De knop, de toetsen U en I, of pijltjes en PageUp/PageDown van een presenter wisselen naar de uitslag en terug (`?weergave=uitslag` opent direct de uitslag; zo opent het PowerPoint-kader). Op de uitslag staat de knop onder de code, of zonder QR rechts in de kop, zodat hij geen vraag afdekt. Wissel: oude laag vervaagt 200 ms (ease-in), nieuwe komt op 400 ms (ease-out); bij minder beweging direct.

Lokaal testen kan alleen met PHP 8.1+ en een database: `APPS_CONFIG=/pad/naar/test-config.php php -S 127.0.0.1:8411 -t public`. `python3 bouw.py --bekijk` toont de pagina's, maar zonder PHP werkt de quiz daar niet.

### Taaloefenen (Frans en Duits)

`inhoud/apps/taaloefenen/`: woordjes, zinnen en vervoegingen oefenen en overhoren (16-10-2026). De pagina's zijn PHP (`index.php`, `thema.php`), omdat de thema's uit de database komen; de lede en de themalijst staan zo als echte HTML in de pagina. De Productiviteit-app stuurt thema's via `api/themas.php` met de sleutel van het postvak; de browser haalt de inhoud op via `api/inhoud.php`. Tabellen `to_thema` en `to_instelling` in dezelfde database. Een thema is openbaar (`/apps/taaloefenen/<taal>/<slug>/`) of privé (`/apps/taaloefenen/t/<code>/`, altijd noindex, niet in de lijst). De voortgang van leerlingen staat alleen in hun browser (localStorage); er gaat niets naar het postvak en er staan geen meetscripts op. Nakijken en bakjes staan los in `assets/nakijken.js`. Zolang `TO_INDEXEREN` in `lib/kern.php` false is, staat alles op noindex; Frits beslist wanneer de app in menu, sitemap en Google komt (dan ook `zichtbaar` in `app.json`). De mooie adressen komen uit `.htaccess` (mod_rewrite); lokaal doet een router dat. Koppelvlak: `Projecten/AI-leerlab/Leveringen/_bron/Taaloefen-app/Koppelvlak taaloefenen.md`.

Uitspraak en grammatica (klus 952, ontwerp Bram, inhoud Dide). Luisterknoppen komen uit `assets/spraak.js` (Web Speech API, stem `de-DE` of `fr-FR`); heeft het apparaat geen stem voor de taal, dan zijn er geen knoppen en staat er op de themapagina één regel. De grammatica staat in de tabel `to_grammatica`, één rij per taal met het hele bestand van Dide, en komt op de site met `python3 grammatica_versturen.py` (zelfde sleutel als de thema's; `--droog` om alleen te tellen). Pagina's: `/apps/taaloefenen/<taal>/grammatica/` en `/<taal>/grammatica/<onderdeel>/` (`grammatica.php`). Titels en description staan bovenaan `lib/pagina.php` (`TO_GRAM_TITEL_*`, `TO_GRAM_OMSCHRIJVING_*`). De groep per onderdeel komt uit het veld `groep` in het bestand (Werkwoorden, Naamwoorden of Zinsbouw, in die volgorde op het overzicht); de vette letters in een rijtje uit `nadruk_letters` ([begin, eind] per persoon, eind exclusief). Zonder `nadruk_letters` is niets vet. Een thema kan een `opmerking` hebben (één zin onder de titel); "Grammatica · <onderdeel>" erin wordt een link. Sitemap van de app: `/apps/taaloefenen/sitemap.xml`, leeg zolang `TO_INDEXEREN` false is; `robots.txt` verwijst ernaar.

Groepjes van 10 woorden (klus 2028), alleen Frans: de themapagina verdeelt de losse woorden in de volgorde van de lijst (`to_groepjes()` in `lib/kern.php`, grootte `TO_GROEPJE`; een rest van een of twee hoort bij het vorige groepje). Een groepje start de gewone kaartjes- en overhoorronde met `{ groep: g }`. Overhoord komt uit de bakjes; gedane kaartjes staan in `kaart` binnen `taaloefenen.v1`, per woord en richting. Een woord dat nog niet aan de beurt is, schuift bij een extra ronde niet door.

Scheikunde (klus 1430, ontwerp Bram): derde knop "Scheikunde" met één vast thema Elementsymbolen (44 elementen, van naam naar symbool en terug, Latijnse namen erbij). Het thema staat in `lib/scheikunde-elementen.json` en de site zet het zelf in `to_thema` (`to_sk_zaai()`, uid `sk-elementen`, taal `scheikunde`); de Mac ziet het niet in de GET-lijst en kan het niet wijzigen. Wijzig je het bestand, verhoog dan `versie`, dan komt het bij het volgende bezoek door. Symbolen worden streng nagekeken: alleen de goede hoofdletters zijn goed (nakijken 'sym'). Scheikunde heeft geen stem, geen lang, geen grammatica en telt niet mee voor stempels, reiziger of de december-challenge. Schakelaar `TO_SCHEIKUNDE` in `lib/kern.php`: op false geen knop, niet zaaien, de themapagina 404 en `inhoud.php?taal=scheikunde` 400. De database terugdraaien: `DELETE FROM to_thema WHERE uid = 'sk-elementen';` (oude code negeert die rij ook als hij blijft staan).

### Pico-simulator

`inhoud/apps/pico-simulator/`: een Raspberry Pi Pico (RP2040) in de browser, met breadboard en echte MicroPython-firmware (20-10-2026). Gebouwd door Sil in Vite/TypeScript; de map bevat alleen het bouwresultaat. De bron staat in `Archief/2026/pico-simulator/source/` (node_modules buiten OneDrive via een symlink). Opnieuw bouwen voor de site, met relatieve paden zodat hij onder `/apps/pico-simulator/` werkt:

```
cd "…/Claude/Archief/2026/pico-simulator/source"
node node_modules/typescript/bin/tsc --noEmit
node node_modules/vite/bin/vite.js build --base=./ --outDir <tijdelijke map> --emptyOutDir
```

Zet daarna `assets/`, `firmware/` en `index.html` in de app-map. In `index.html` staan met de hand de robots-meta, de description, de favicons en een noscript-melding; die neem je na een nieuwe bouw weer over. Geen COOP/COEP-headers nodig (geen SharedArrayBuffer, geen WebAssembly). Zichtbaar maken: de X-Robots-Tag in `.htaccess` en de robots-meta in `index.html` weghalen en `zichtbaar` in `app.json` op true. In `app.json` staan `seotitel`, `beschrijving` en `transparantie` alvast klaar.

### Wiskunde oefenen

`inhoud/apps/spellen-met-cijfer/`: drie korte spellen voor in de klas (pizza voor TBK, magazijn voor LENG, Soepfabriek als bonus); wie het minimum haalt krijgt een cijfer (24-11-2026, klus 1102). Eén zelfstandig HTML-bestand uit de React-app van de open dag-spellen; bron en bouw in `Projecten/Opleiding/Curriculum Totaaltool/Open dag spellen/` (`scripts/naar-site.mjs` zet de site-versie hier neer, met noindex, deelafbeelding en melding onder 700 px; geen AI-vermelding, want de spellen zijn voor vo-leerlingen). Altijd verborgen: X-Robots-Tag, robots-meta, `zichtbaar: false`, `lesapp: true`.

`inhoud/apps/wiskunde-oefenen/`: oefenapp haakjes wegwerken en ontbinden voor eerstejaars TBK, proef zonder inlog (03-11-2026, klus 402). Vite + React/TS; de map bevat alleen het bouwresultaat, de bron staat in `Projecten/AI-leerlab/app-bron/wiskunde-oefenen/` (daar ook de opgavenbank en de bouwinstructie). Voortgang in localStorage. Met een klascode stuurt de browser naamloze pogingen (onderdeel, goed of fout, foutcode, hulpstappen, datum) naar `api/pogingen.php`; tabellen `wo_klas` en `wo_poging` in dezelfde database als de andere apps, gemaakt bij het eerste gebruik. Klasoverzicht voor de docent op `docent/` met een geheime docentcode per klas, alleen totalen, getallen vanaf drie aanmeldingen. Klassen en docentcodes beheer je vanaf de Mac met `app-bron/wiskunde-oefenen/beheer/klassen.py` (sleutel van het postvak). Verborgen: X-Robots-Tag in `.htaccess`, robots-meta, `zichtbaar: false`.

### Power BI-lessen (nakijk- en hulpapp)

`inhoud/apps/power-bi-lessen/`: les-app voor de Power BI-lessen van Informatiemanagement, fase 1 les 2 (09-11-2026, klus 773). Duo's schrijven zich in met de code van de les, vinken de "Je ziet nu"-momenten op volgorde af, vragen per stap een tutor om een hint (Claude via de officiële PHP-bibliotheek van Anthropic, in `api/lib/vendor/`) en beantwoorden drie controlevragen. Vite + React/TS; de map bevat alleen het bouwresultaat, de bron en de lesinhoud staan in `Projecten/AI-leerlab/app-bron/power-bi-lessen/`. Tabellen `pb_…` in dezelfde database, codes als Argon2id-hash, alleen datums. Instellingen onder `nakijkapp` in het configbestand (API-sleutel, zoeksleutel, maandplafond); zonder sleutel een nep-tutor in testmodus. Beheer: `api/beheer.php` en `api/overzicht.php` (alleen lezen, voor de Productiviteit-app) met de sleutel van het postvak. Altijd verborgen: X-Robots-Tag, robots-meta, `zichtbaar: false`, `lesapp: true`.

## De beginpagina

Ontwerp van Bram (01-10-2026, categorieblokken 02-10-2026), met besluiten van Frits.

- Bovenaan één uitgelicht item: het item met `uitgelicht: ja`, anders het nieuwste.
- Daaronder drie lagen, elk geopend met dezelfde dikke lijn (Bram en Frits, 08-10-2026):
  1. **Nieuw in het lab**, een plank: een rij kaarten die op de tekstkolom begint en doorloopt tot de rand van het scherm, het nieuwste eerst, zonder wat al groot op de pagina staat (het uitgelichte item en de grote kaarten van de categorieën). Hooguit `home.nieuw_max` kaarten (`site.json`, nu 8), met aan het eind de slotkaart "Alles op Leren". Scrollen met trackpad, touch, Shift + muiswiel of Tab; elke kaart klikt vast (scroll-snap). Met een muis zijn er twee pijlknoppen van 44 px (`statisch/assets/plank.js`), uit aan begin en eind, weg als alles past, op een touchscherm, op de telefoon en zonder JavaScript. Bij drie items of minder geen plank maar een gewone rij. Er is geen plank per onderwerp (Frits, 08-10-2026). Op de telefoon staat de kaart midden in beeld met links en rechts een stukje van de buren; dat geldt voor elke plank, ook de serierij en de categorieplank (Frits, 08-10-2026).
  2. **Lopende series**, hooguit drie (`SERIES_HOME_MAX`), de serie met het nieuwste deel bovenaan: een lijn met genummerde haltes in leesvolgorde, "Begin bij deel 1", de delen als kaarten. Het laatst verschenen deel heeft een volle halte. Het eerstvolgende geplande deel staat er gestippeld bij met alleen een datum ("Volgt op 12 oktober"), zonder titel en zonder link. Een afgeronde serie staat op Series, niet op de beginpagina.
  3. **Per categorie een blok**, in de vaste volgorde van de lijst `categorieen` in `site.json`: AI in de praktijk, Didactiek, Onderzoek, Techniek (Frits, 02-10-2026). Een categorie zonder artikelen, of met alleen het uitgelichte item, krijgt geen blok. In elk blok de naam als kop, de korte uitleg uit `site.json`, één brede kaart en de link "Alles in <categorie>" met het aantal. De kaart is het artikel met `uitgelicht: categorie`, anders het nieuwste. De lijst "Laatst verschenen" is vervallen (Frits, 08-10-2026): dat doet de plank. Zet je `"plank": true` bij een categorie in `site.json`, dan staat onder de brede kaart een plank met de rest van die categorie, nieuwste eerst, met dezelfde bediening als de plank Nieuw en een slotkaart "Alles in <categorie>". De brede kaart en het uitgelichte item staan er niet nog eens op; bij drie kaarten of minder is het een gewone rij. Nu staat dit alleen bij Didactiek aan (Frits, 08-10-2026: "daar komen veel artikelen").
- De plank en de series komen bij het scrollen één keer op, net als de andere blokken (`beweging.js`); bij minder beweging staat alles stil en springt de plank zonder animatie.
- Op de grote kaart staan rechtsonder de belletjes uit de kop met het figuur van de categorie: het `avatar`-veld van de categorie in `site.json`. Is dat dezelfde avatar als in de kop van de beginpagina, dan neemt het script de rol-pose (nu: James).
- Het uitgelichte item komt niet terug in zijn eigen blok. Het raster "Laatst verschenen" en de regel met categorieën zijn vervallen (Frits, 02-10-2026).
- Een seriedeel telt in een blok als gewoon artikel. Een deel dat nog niet gepubliceerd is, staat er niet. Op de kaart staat als label "Serie", het deelnummer klein vóór de titel en de serienaam onderaan.
- "Nieuw" staat op een item op de publicatiedag en de zes dagen daarna (`NIEUW_DAGEN` in `bouw.py`; Frits; Bram stelde alleen de laatste publicatiedag voor). Het is een klein icoon (een kiemplantje) rechts in de voetregel, met "Nieuw" voor schermlezers. De GitHub Action bouwt elke ochtend, dus het teken verdwijnt vanzelf, ook als er niets nieuws verschijnt. Op de beginpagina en bij de delen op een seriepagina.
- Elke kaart toont de publicatiedatum als kleine pill rechts in de labelregel: "1 okt 2026". Ook op Leren en de categoriepagina's.
- De voetregel van een kaart staat altijd op één regel (Frits, 01-10-2026): voor wie, of bij een seriedeel de serienaam. Is de kaart te smal, dan staat er de korte vorm: "Studenten en docenten", of de `kaartnaam` van de serie. Past ook die niet, dan waarschuwt `bouw.py` onder "Let op".
- Het kruimelpad begint zonder "Beginpagina", want het logo gaat daarheen. In het schema voor Google staat de beginpagina er wel in.

## Publiceren

Na het bouwen:

```
git add -A
git commit -m "Nieuw artikel: prompts schrijven"
git push
```

Plesk haalt de nieuwe versie op en binnen een minuut staat hij online.

### Gepland publiceren

Een artikel met een `datum:` in de toekomst slaat `bouw.py` over: het staat wel in de repository, maar nog niet op de site. Elke ochtend rond zes uur bouwt GitHub de site opnieuw (`.github/workflows/dagelijks-bouwen.yml`). Is de dag van een artikel gekomen, dan legt die bouw `public/` vast en pusht hij, en zet Plesk het artikel online. De Mac hoeft daarvoor niet aan te staan. Je plant per dag, niet per uur.

- Dezelfde bouw haalt het label "Nieuw" weg als een item zeven dagen oud is, en legt dat vast.
- Is er die ochtend niets nieuws, dan legt de bouw niets vast. Alleen een nieuw versienummer achter de css-link telt niet als iets nieuws.
- Met de hand starten kan bij GitHub onder Actions, "Dagelijks bouwen", "Run workflow".
- GitHub zet geplande Actions uit in een repository waar zestig dagen niets is gebeurd. Komt er een mail daarover, zet hem dan onder Actions weer aan.
- `status: concept` gaat voor: een concept staat altijd op `/test/`, ook met een datum in de toekomst.

### Vanuit de Productiviteit-app

De contentkalender in de Productiviteit-app schrijft een artikel als `.md` in `inhoud/leren/`, draait `bouw.py`, legt het vast en pusht. Zonder datum gaat het meteen online, met een datum wordt het gepland zoals hierboven. De app overschrijft geen artikel dat je hier met de hand hebt aangepast, en pusht niet als er in deze map nog andere wijzigingen klaarstaan: leg die eerst zelf vast.

### Eenmalig: de repository koppelen aan GitHub

De map is al een git-repository met een eerste commit. Vul je GitHub-gebruikersnaam in op de plek van `GEBRUIKERSNAAM`:

```
git remote add origin https://github.com/GEBRUIKERSNAAM/ai-leerlab.git
git push -u origin main
```

### Eenmalig: Plesk instellen

1. In Plesk, bij het domein ai-leerlab.nl: Git, Repository toevoegen. Kies Externe repository en plak het adres van de GitHub-repository. Is de repository privé, dan toont Plesk een SSH-sleutel; zet die in GitHub bij Settings, Deploy keys.
2. Uitrolmodus: Automatisch. Uitrolpad: `httpdocs`.
3. Bij Hosting-instellingen: zet de document root op `httpdocs/public`. Zo is alleen de gebouwde site te zien, en niet de scripts en bronbestanden.
4. Zet in Plesk bij SSL/TLS een gratis Let's Encrypt-certificaat aan en kies "Doorverwijzen van http naar https". Kies ook één vorm van het adres, zonder www, want de site gebruikt overal `https://ai-leerlab.nl`.
5. Voor automatisch bijwerken na een push: kopieer in Plesk de webhook-URL van de repository en zet die in GitHub bij Settings, Webhooks. Zonder webhook klik je in Plesk op Ophalen na elke push.
6. Controleer daarna https://ai-leerlab.nl/robots.txt en meld de sitemap aan in Google Search Console: `https://ai-leerlab.nl/sitemap.xml`.

## Wat waar staat

| Map of bestand | Wat erin staat |
|---|---|
| `inhoud/leren/` | De artikelen (`.md`) en de tutorial (`.html`, eigen opmaak met een kopje bovenaan) |
| `inhoud/over.md` | De pagina Over, met privacy en colofon. In de colofon staat Frits als redactioneel verantwoordelijke (03-10-2026, AI-verordening art. 50 lid 4) |
| `inhoud/apps/` | De apps, een map per app met `app.json` (zie Apps) |
| `inhoud/series/` | De series (`.md`, kopje plus de tekst "Over deze serie") |
| `site.json` | Adres, teksten van de beginpagina, Leren en Series, de categorieën en de lijst onderwerpen |
| `sjablonen/basis.html` | Wat op elke pagina staat: de kop, de voet en alles voor Google |
| `statisch/` | Gaat ongewijzigd mee: opmaak (`assets/site.css`), letters, avatars, logo, favicons, downloads, `.htaccess` |
| `bouw.py` | Het bouwscript |
| `maak-deelafbeeldingen.py` | Maakt de afbeeldingen van 1200 × 630 voor delen op sociale media, uit de cover |
| `public/` | De gebouwde site. Nooit met de hand aanpassen: bij elke bouw wordt de map opnieuw gemaakt |

## Vindbaarheid

Per pagina: een eigen titel en beschrijving, canonical op https://ai-leerlab.nl, Open Graph- en Twitter-tags met deelafbeelding, schema.org (Article of LearningResource met HowTo, met articleSection en keywords; CollectionPage op categorie- en onderwerppagina's; CreativeWorkSeries op een seriepagina en als isPartOf met position op een deel; Person, WebSite en een kruimelpad). Voor de hele site: `sitemap.xml`, `robots.txt`, favicons en een webmanifest. Alle tekst staat als gewone HTML in de pagina; de site werkt ook zonder JavaScript. Alleen pagina's onder `/test/` en de 404-pagina staan op noindex. De 404 toont Onno in oeps, groter dan in een gewone kop (300 px, 220 px tot 820 px breed, 180 px onder 640 px) en ook op mobiel.

## Privacy

Statistieken via Google Analytics (meet-ID `analytics` in `site.json`), alleen na toestemming. `statisch/assets/toestemming.js` toont een melding met Accepteren en Weigeren, even zwaar. Google Consent Mode v2 staat standaard op denied; gtag.js laadt pas na Accepteren, dus zonder toestemming gaat er geen verzoek naar Google. De keuze staat in localStorage (`ai-leerlab:statistieken`), en via Cookie-instellingen in de voet kun je hem wijzigen. Bij Weigeren na eerder Accepteren ruimt het script de `_ga`-cookies op. Geen advertentiefuncties: Google signals en advertentiepersonalisatie staan uit, `ads_data_redaction` aan. Niet op `/test/` en de 404. Verder geen letters of scripts van andere diensten. Haal je `analytics` uit `site.json`, dan verdwijnen melding en meting overal.

## Later erbij

De opzet houdt hier rekening mee, zonder verbouwing:

- Zoeken en een nieuwsbrief.
