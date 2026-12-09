<?php
/**
 * Inloggen in twee stappen in één verzoek: eerst de klascode (rem voor iedereen samen), dan de groepscode binnen die klas
 * (eigen rem per klas). POST {v, klascode, groepscode, voornaam?} -> {ok, sessie, klas, groep, voornaam}.
 * Een fout noemt welk veld niet klopt (veld: klascode of groepscode).
 */
define('WS', true);
require __DIR__ . '/lib/kern.php';

$in = ws_begin(1024);
ws_opruimen();
$klas = ws_klas_uit_code($in['klascode'] ?? null);
$groep = ws_groep_uit_code($klas, $in['groepscode'] ?? null);
$namen = json_decode($groep['voornamen'], true) ?: [];
$ik = ws_schone_naam($in['voornaam'] ?? null, 40);
$sessie = ws_nieuwe_sessie((int)$klas['id'], (int)$groep['id'], 'groep', $ik === '' ? null : $ik);
ap_json(['ok' => true, 'sessie' => $sessie,
         'klas' => ['naam' => $klas['naam'], 'einde' => $klas['einde'], 'wis_na' => $klas['wis_na'], 'afgesloten' => $klas['einde'] < ws_vandaag()],
         'groep' => ['naam' => $groep['naam'], 'voornamen' => $namen], 'voornaam' => $ik === '' ? null : $ik]);
