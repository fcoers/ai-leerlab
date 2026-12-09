<?php
/**
 * Een groep inschrijven. POST {v, klascode, groepsnaam, voornamen?: [..], voornaam?}. Namen zijn niet nodig: ieder kiest of
 * typt zijn naam bij de eerste keer inloggen (ik.php), en die komt dan in de lijst van de groep.
 * -> {ok, groepscode, sessie, klas, groep}. De groepscode staat alleen in dit antwoord; de server bewaart er een hash van.
 */
define('WS', true);
require __DIR__ . '/lib/kern.php';

$in = ws_begin(4096);
// Alleen geslaagde inschrijvingen tellen (klus 1518, ronde 1): foute pogingen kunnen het inschrijven dus niet dichtzetten.
if (ws_rem_vol('ws-inschrijven', WS_INSCHRIJF_MAX, 60)) {
    ap_fout(429, 'Even te veel tegelijk. Probeer het over een minuut opnieuw.', 'rem');
}
$naam = ws_schone_naam($in['groepsnaam'] ?? null, 60);
$namen = [];
foreach ((is_array($in['voornamen'] ?? null) ? $in['voornamen'] : []) as $n) {
    $n = ws_schone_naam($n, 40);
    if ($n === '' || count($namen) >= 8) {
        ap_fout(422, 'Vul per persoon een voornaam in van hooguit 40 tekens, met hooguit 8 namen. Een schuilnaam mag ook.', 'ongeldig', ['veld' => 'voornamen']);
    }
    $namen[] = $n;
}
if ($naam === '') {
    ap_fout(422, 'Geef jullie groep een naam van hooguit 60 tekens.', 'ongeldig', ['veld' => 'groepsnaam']);
}
$ik = ws_schone_naam($in['voornaam'] ?? ($namen[0] ?? null), 40);
if ($ik !== '' && !in_array($ik, $namen, true) && count($namen) < 8) {
    $namen[] = $ik;
}
ws_opruimen();
$klas = ws_klas_uit_code($in['klascode'] ?? null);
if ($klas['einde'] < ws_vandaag()) {
    ap_fout(410, 'Deze klas is afgesloten.', 'afgesloten', ['veld' => 'klascode']);
}
if ((int)$klas['inschrijven'] !== 1) {
    ap_fout(409, 'Inschrijven is gesloten voor deze klas. Vraag je docent.', 'dicht', ['veld' => 'klascode']);
}
$pdo = ws_db();
$st = $pdo->prepare('SELECT COUNT(*) FROM ws_groep WHERE klas_id = ?');
$st->execute([$klas['id']]);
if ((int)$st->fetchColumn() >= WS_MAX_GROEPEN) {
    ap_fout(409, 'Deze klas heeft het maximum aantal groepen. Vraag je docent.', 'vol', ['veld' => 'klascode']);
}
$code = ws_vrije_groepscode((int)$klas['id']);
$pdo->prepare('INSERT INTO ws_groep (klas_id, naam, voornamen, code_hash, code_zoek, gemaakt) VALUES (?, ?, ?, ?, ?, ?)')
    ->execute([$klas['id'], $naam, json_encode($namen, JSON_UNESCAPED_UNICODE), ws_hash($code), ws_zoek($code), ws_vandaag()]);
$groep_id = (int)$pdo->lastInsertId();
ap_rem('ws-inschrijven', PHP_INT_MAX, 60);
$sessie = ws_nieuwe_sessie((int)$klas['id'], $groep_id, 'groep', $ik === '' ? null : $ik);
ap_json(['ok' => true, 'groepscode' => $code, 'sessie' => $sessie,
         'klas' => ['naam' => $klas['naam'], 'einde' => $klas['einde'], 'wis_na' => $klas['wis_na'], 'afgesloten' => false],
         'groep' => ['naam' => $naam, 'voornamen' => $namen], 'voornaam' => $ik === '' ? null : $ik]);
