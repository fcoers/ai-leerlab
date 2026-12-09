<?php
/**
 * Geplande taak in Plesk, elk uur: php <pad>/apps/warehouse-simulatie/api/opruimen.php
 * Wist klassen voorbij hun wisdatum, verlopen sessies en oude verzoek-ids, los van verkeer. Alleen vanaf de
 * opdrachtregel; via het web 404. Klus 1522: ook de cache van de kaart (wo_opruimen). Zet ws_cron_laatst, zodat het docentoverzicht laat zien of de taak draait.
 */
if (PHP_SAPI !== 'cli') {
    http_response_code(404);
    exit;
}
define('WS', true);
require __DIR__ . '/lib/kern.php';
require __DIR__ . '/lib/omgeving.php';

$uit = ws_opruimen(true);
if (wo_aan()) {
    $uit['omgeving'] = wo_opruimen();   // klus 1522: cache van de kaart, verlopen weg en snoeien tot 200 MB
}
pv_zet_instelling('ws_cron_laatst', (string)time());
ap_json(['ok' => true, 'gewist' => $uit, 'tijd' => date('Y-m-d H:i')]);
