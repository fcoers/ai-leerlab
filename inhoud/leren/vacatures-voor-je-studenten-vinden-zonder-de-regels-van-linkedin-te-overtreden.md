---
cover_soort: vol
cover_focus: 50% 30%
seotitel: Vacatures voor stage, afstuderen en werk in techniek en logistiek
beschrijving: Stages, afstudeeropdrachten en werk op hbo-niveau bij werkgevers in techniek en logistiek op één pagina. Zo heb ik hem gemaakt en dit liep ik tegen aan.
kaarttekst: Stages, afstudeeropdrachten en werk op hbo-niveau in techniek en logistiek op één pagina, rechtstreeks bij de werkgever.
soort: uitleg
categorie: praktijk
avatar: onno-controleren
datum: 2026-12-15
---

# Vacatures voor je studenten vinden zonder de regels van vacaturesites te overtreden

Frits Coers, docent bij Windesheim

Ik hoorde van een collega dat die een dergelijke pagina had gemaakt en ik weet dat studenten soms moeite hebben een stageplek te vinden. Daarnaast kun je met GenAI makkelijk een dergelijke pagina maken, dus ik wilde dat eens proberen. De voor de hand liggende bron is LinkedIn, Indeed of de Nationale Vacaturebank, en daar liep ik al snel tegen de vraag aan wat daarvoor eigenlijk mag. De pagina staat er nu: [ai-leerlab.nl/vacatures](/vacatures/). Je vindt er stages, afstudeeropdrachten en werk op hbo-niveau bij werkgevers in techniek en logistiek, en je filtert op soort, sector en plaats. Hieronder lees je hoe ik daar kwam.

![Een laptop op een houten bureau bij het raam, twee handen op het toetsenbord. Op het scherm staat de vacaturepagina van AI-leerlab, met bovenaan de filters op soort en sector en daaronder de nieuwste vacatures.](/assets/img/vacatures-openingsbeeld.webp)

## Waarom niet gewoon ophalen bij LinkedIn en Indeed

Het is verleidelijk om een script elke dag de grote vacaturesites te laten doorlopen. Mijn onderzoeker in het AI-team heeft uitgezocht waarom dat geen goed idee is. De gebruiksvoorwaarden van LinkedIn verbieden het automatisch ophalen van gegevens. Voor Indeed en de Nationale Vacaturebank geldt hetzelfde, en daarnaast beschermt het databankrecht een vacaturebank tegen herhaald overnemen van de inhoud, ook als je alleen titels en links toont. Het Europese Hof heeft dat bevestigd voor meta-zoekmachines die op andermans vacaturebank meeliften. Werk.nl heeft geen openbare koppeling.

Dit is geen juridisch advies, maar het is wel het beeld dat overbleef. Wil je voor je opleiding zoiets bouwen, dan loont het om dit vooraf na te gaan, want de tijd die je in een scraper stopt kan voor niets zijn.

## Wat wel mag

Wat wel kan: de vacatures ophalen bij de werkgevers zelf. Veel bedrijven publiceren hun vacatures met een systeem als Recruitee, Greenhouse of Lever, of met gestructureerde gegevens op hun eigen site. Dat zijn gegevens die de werkgever zelf wil laten vinden. Daar kijk ik naar robots.txt en de voorwaarden van de site, en per bedrijf bleek dat verschil te maken. Bij sommige werkgevers staat dat hergebruik zonder toestemming niet mag, bij een systeem als SmartRecruiters sluit het robots.txt alles af, dus die laat ik links liggen.

Ik neem ook niet de hele vacature over. Er komen alleen een titel, een plaats en een link binnen. Wie klikt, komt bij de werkgever uit.

Een tweede route is een aggregator met een open interface, zoals Adzuna. Die staat het tonen van vacatures op je eigen site toe, met een vermelding van Adzuna bij elke vacature. Voor een organisatie geldt na een proefperiode wel een licentie, dus dat moet je eerst navragen.

## Eerst de werkgevers

Een vacaturepagina is maar zo goed als de werkgevers erachter. Daarom begon ik niet bij de vacatures maar bij een lijst van bedrijven in de regio die bij Technische Bedrijfskunde en Logistics Engineering passen. Daarvoor heeft Claude de erkende leerbedrijven van de SBB doorgenomen, die als open data beschikbaar zijn. Die stand is wel van 2019, dus het is een startpunt en geen waarheid. Per bedrijf is gekeken of er een website is en of de vacatures daar te lezen zijn.

Dat bleek lastiger dan gedacht. Een systeem als Greenhouse of Lever heeft per bedrijf een eigen adres, en bij twee werkgevers kwam ik uit bij een Amerikaans bedrijf met dezelfde naam. Bij een andere was het adres een nieuwsfeed. Elke bron kijk ik daarom eerst met de hand na voordat die meedoet.

## Alleen wat bij een hbo-opleiding past

De grootste uitdaging was het niveau. Bij de eerste werkgever die ik probeerde was ruim de helft van de vacatures mbo-werk, en ook functies als klantenservice horen er niet tussen. Hoe herken je dan de titels die wel bij de opleidingen horen?

Claude heeft er geen model per vacature op losgelaten. Samen met mijn teamlid voor onderwijsontwikkeling is een woordenlijst gemaakt met woorden die erop wijzen dat een vacature past, twijfelwoorden en woorden die een vacature uitsluiten. Bij een titel met meerdere treffers wint de langste, dus "support engineer" gaat voor "engineer". Voor mbo, bbl en leerling geldt een veto, anders zou "quality engineer mbo" door het woord engineer toch op de pagina komen.

Het lastigste waren de IT-titels met alleen het woord engineer. Een Software Engineer of een DevOps Engineer ging eerst gewoon door, terwijl dat niet de richting van onze opleidingen is. Die staan nu als twijfel buiten het profiel. Een Systems Engineer blijft door, een IT Systems Engineer niet. Ik zie dat als een lijst die blijft groeien.

Daarom is er ook een knop Niet op site. Past een vacature of een hele werkgever niet, dan haal ik hem eraf en kies ik de reden: mbo-niveau, buiten techniek en logistiek of bestaat niet meer.

## Kun je dit ook?

Voor je eigen opleiding kan het, met dezelfde volgorde. Begin bij de werkgevers in jouw regio en vak, haal de vacatures bij hen zelf op, neem alleen titel, plaats en link over en laat het oordeel over wat past bij een woordenlijst die je zelf bijhoudt. Je hoeft geen vacaturesite te kopiëren om studenten een goed overzicht te geven.

## Zelf kijken

Open [ai-leerlab.nl/vacatures](/vacatures/), kies je soort en sector en tik je plaats in. Mijn volgende stap is kijken of het voldoet aan de vraag van de student en dan eventueel met werkgevers kijken of er samenwerking mogelijk is.

---

**Transparantie GenAI.** Mijn AI-team (Claude, in Claude Code) heeft de pagina en de ophaallogica gebouwd, de werkgeverslijst en de regels onderzocht en de woordenlijst gemaakt. Ik heb bepaald wat op de pagina hoort en wat niet. Een AI-teamlid heeft de eerste versie van dit artikel in mijn schrijfstijl geschreven, op basis van het logboek van het team. Ik heb de tekst gecontroleerd voordat hij online ging. Human-AI Agency Label: Co-Creator.
Labels-bron: Boetje, J., & Baake, G. (2026). *Nine prototypical human-AI agency patterns* [Figuur]. figshare. https://doi.org/10.6084/m9.figshare.31706884 (CC BY 4.0).
