<?php
/**
 * Geplande taak in Plesk, elk uur: php <pad>/apps/warehouse-simulatie/api/opruimen.php
 * Wist klassen voorbij hun wisdatum, verlopen sessies en oude verzoek-ids, los van verkeer. Alleen vanaf de
 * opdrachtregel; via het web 404. Zet ws_cron_laatst, zodat het docentoverzicht laat zien of de taak draait.
 */
if (PHP_SAPI !== 'cli') {
    http_response_code(404);
    exit;
}
define('WS', true);
require __DIR__ . '/lib/kern.php';

$uit = ws_opruimen(true);
pv_zet_instelling('ws_cron_laatst', (string)time());
ap_json(['ok' => true, 'gewist' => $uit, 'tijd' => date('Y-m-d H:i')]);
