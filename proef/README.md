# Proefbestanden voor /nieuws/ (klus 1633)

`nieuws-voorbeeld.json` heeft verzonnen berichten en drie trends, in het formaat dat de Productiviteit-app
schrijft naar `inhoud/nieuws/nieuws.json`. Deze map gaat niet naar `public/`.

    NIEUWS_JSON=proef/nieuws-voorbeeld.json python3 bouw.py

De pagina staat dan op `/test/nieuws/` (zolang `"status": "concept"` in `site.json` staat). Zet `gemaakt_op`
op vandaag of een week terug om de melding "niet bijgewerkt" te zien of te laten verdwijnen; die verschijnt als
het bestand ouder is dan vier werkdagen. Een kapot bestand (bijvoorbeeld een bericht zonder `url`) laat de bouw
stoppen met een foutmelding, voordat `public/` wordt leeggemaakt.

Echte gegevens zonder iets te publiceren: `python3 Productiviteit/scripts/nieuws_site.py --schrijf <pad>` en dan
`NIEUWS_JSON=<pad>`.

## Trendpagina's (klus 1633)

`trends-voorbeeld.json` is de echte export van 11-12 plus een verzonnen lijst `trendpaginas` (proefteksten,
proefberichten op example.org en één stille trend). Daarmee bouwt `bouw.py` `/nieuws/trends/<slug>/` en de index
`/nieuws/trends/`:

    NIEUWS_JSON=proef/trends-voorbeeld.json python3 bouw.py

Per trendpagina: `id`, `slug` (vast), `titel`, `vakgebied`, `actief` (true als de trend deze week op /nieuws/
staat), `richting`, `uitleg` (lijst van hooguit vier alinea's, leeg mag), `uitleg_datum` (JJJJ-MM-DD, verplicht als
er uitleg is), `berichten` en `bronnen` (aantallen over de laatste twaalf weken, zelfde telling als de kaart),
`per_week` (twaalf weken, oudste eerst, elk `van` als JJJJ-MM-DD en `berichten`; de laatste week eindigt op het
weekmoment, vrijdag 00.00), `bronnenlijst` (bronnen in die twaalf weken) en `gekoppeld` (alle berichten van de
trend: id, datum, kop, samenvatting, bron, url). Zonder `trendpaginas` blijft /nieuws/ zoals het was. Zet daarna
`public/` terug met `git checkout -- public`.

## Vacatures (klus 1634)

`vacatures-voorbeeld.json` heeft verzonnen werkgevers met echte plaatsen, in het formaat uit de bouwnotitie
(§ Export) dat de app naar `inhoud/vacatures/vacatures.json` schrijft. Er zit één vacature zonder soort, één zonder
plaats, één zonder datum en één met een sector die niet in `site.json` staat (die komt onder Overig) in.

    VACATURES_JSON=proef/vacatures-voorbeeld.json python3 bouw.py

De pagina staat dan op `/test/vacatures/` met noindex, zolang `vacatures.status` in `site.json` niet `live` is;
pas bij `live` komt Vacatures in het menu en in de sitemap. Zet `gemaakt_op` vier werkdagen terug voor de melding
"niet bijgewerkt", elf werkdagen terug om de lijst te laten verdwijnen (dat rekent `vacatures.js` in de browser).
Een kapot bestand (link zonder http, dubbel id, versie niet 1) laat de bouw stoppen voordat `public/` wordt
leeggemaakt. Zet daarna `public/` terug met `git checkout -- public`.
