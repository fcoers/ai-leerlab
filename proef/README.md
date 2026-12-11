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
