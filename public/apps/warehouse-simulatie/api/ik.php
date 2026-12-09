<?php
/**
 * Wie ben je: de voornaam (of schuilnaam) van deze sessie, die groepsgenoten bij een slot zien. POST {v, sessie, voornaam}
 * -> {ok, voornaam, voornamen}. Een nieuwe naam komt in de lijst van de groep (hooguit 8), zodat een groepsgenoot hem de
 * volgende keer kan aanklikken.
 */
define('WS', true);
require __DIR__ . '/lib/kern.php';

$in = ws_begin(1024);
$s = ws_sessie($in, ['groep']);
$ik = ws_schone_naam($in['voornaam'] ?? null, 40);
if ($ik === '') {
    ap_fout(422, 'Vul een voornaam in van hooguit 40 tekens. Een schuilnaam mag ook.', 'ongeldig', ['veld' => 'voornaam']);
}
$pdo = ws_db();
$pdo->prepare('UPDATE ws_sessie SET voornaam = ? WHERE token_sha256 = ?')->execute([$ik, hash('sha256', $in['sessie'])]);
$st = $pdo->prepare('SELECT voornamen FROM ws_groep WHERE id = ?');
$st->execute([$s['groep_id']]);
$namen = ws_lijst_plus($st->fetchColumn() ?: null, $ik);
$pdo->prepare('UPDATE ws_groep SET voornamen = ? WHERE id = ?')->execute([$namen, $s['groep_id']]);
ap_json(['ok' => true, 'voornaam' => $ik, 'voornamen' => json_decode($namen, true)]);
