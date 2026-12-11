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

Per trendpagina: `id` (gelijk aan het id in `trends` als de trend deze week actief is), `slug` (vast),
`titel`, `vakgebied`, `richting`, `uitleg` (lijst van hooguit vier alinea's, leeg mag), `uitleg_datum`
(JJJJ-MM-DD, verplicht als er uitleg is), `weken` (twaalf getallen, oudste eerst) en `berichten` (id, datum, kop,
samenvatting, bron, url). Actief of stil volgt uit `trends`; telling en bronnen rekent de bouw uit de berichten.
Zonder `trendpaginas` blijft /nieuws/ zoals het was. Zet daarna `public/` terug met `git checkout -- public`.
