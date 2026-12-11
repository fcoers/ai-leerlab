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
