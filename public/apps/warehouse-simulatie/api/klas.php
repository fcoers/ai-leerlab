<?php
/**
 * Inloggen, stap 1: alleen de klascode. POST {v, klascode} -> {ok, klas: {naam, inschrijven, afgesloten}}. Zo kan het
 * tweede scherm de klas bevestigen ("Klas Logistiek 2B") en kiezen tussen inloggen en inschrijven. Een foute klascode
 * telt mee in dezelfde rem als bij inloggen (300 per kwartier, iedereen samen). Geeft geen sessie: daarvoor is ook de
 * groepscode nodig (inloggen.php) of een open inschrijving (inschrijven.php).
 */
define('WS', true);
require __DIR__ . '/lib/kern.php';

$in = ws_begin(1024);
ws_opruimen();
$klas = ws_klas_uit_code($in['klascode'] ?? null);
ap_json(['ok' => true, 'klas' => ['naam' => $klas['naam'], 'inschrijven' => (int)$klas['inschrijven'] === 1,
                                  'afgesloten' => $klas['einde'] < ws_vandaag()]]);
