<?php
/**
 * Eerdere versies van het groepsmodel: elk uur waarin gewerkt is een momentopname (hooguit 48), met wie er toen aan zat.
 * POST {v, sessie, tab, actie: lijst}          -> {ok, momenten: [{id, tijd (JJJJ-MM-DD UU:MM), wie: [..], voor_terug, objecten}]}
 * POST {v, sessie, tab, actie: bekijk, id}     -> {ok, tijd, objecten: [{id, soort, inhoud}]} om de stand van toen te tonen
 * POST {v, sessie, tab, actie: terug, id}      -> eerst de stand van nu als momentopname (zo is terugzetten ongedaan te
 *                                                 maken), dan wordt het model weer zoals op dat moment: objecten die er
 *                                                 toen niet waren worden grafsteen, de rest krijgt de inhoud van toen
 *                                                 (nieuwe revisie). Alle sloten vervallen; groepsgenoten krijgen bij hun
 *                                                 volgende verversing een melding met wie en welk moment. {ok, teller}
 */
define('WS', true);
require __DIR__ . '/lib/kern.php';

$in = ws_begin(1024);
$s = ws_sessie($in, ['groep']);
$tab = ws_tab($in['tab'] ?? null);
$g = $s['groep_id'];
$pdo = ws_db();
$actie = $in['actie'] ?? null;
if ($actie === 'lijst') {
    $st = $pdo->prepare('SELECT id, tijd, wie, voor_terug, inhoud FROM ws_moment WHERE groep_id = ? ORDER BY tijd DESC, id DESC');
    $st->execute([$g]);
    $uit = [];
    foreach ($st->fetchAll() as $m) {
        $uit[] = ['id' => (int)$m['id'], 'tijd' => date('Y-m-d H:i', (int)$m['tijd']), 'wie' => json_decode((string)$m['wie'], true) ?: [],
                  'voor_terug' => (int)$m['voor_terug'] === 1, 'objecten' => count(json_decode($m['inhoud'], true) ?: [])];
    }
    ap_json(['ok' => true, 'momenten' => $uit]);
}
if (!in_array($actie, ['bekijk', 'terug'], true) || !is_int($in['id'] ?? null)) {
    ap_fout(400, 'Verzoek niet te lezen.', 'verzoek');
}
$st = $pdo->prepare('SELECT tijd, inhoud FROM ws_moment WHERE id = ? AND groep_id = ?');
$st->execute([$in['id'], $g]);
$m = $st->fetch();
if ($m === false) {
    ap_fout(404, 'Deze versie bestaat niet meer.', 'onbekend');
}
if ($actie === 'bekijk') {
    $objecten = array_map(fn($o) => ['id' => $o['id'], 'soort' => $o['soort'], 'inhoud' => $o['inhoud']], json_decode($m['inhoud'], true) ?: []);
    ap_json(['ok' => true, 'tijd' => date('Y-m-d H:i', (int)$m['tijd']), 'objecten' => $objecten]);
}
ws_eis_open($s);
$toen = [];
foreach (json_decode($m['inhoud'], true) ?: [] as $o) {
    $toen[$o['id']] = $o;
}
$naam = $s['voornaam'] ?? 'Groepsgenoot';
// De stand van nu eerst bewaren, zodat terugzetten zelf weer terug te zetten is.
ws_maak_moment($s['klas_id'], $g, json_encode([$naam], JSON_UNESCAPED_UNICODE), true);
ws_tx('begin');
$pdo->prepare('UPDATE ws_groep SET teller = teller + 1, slot_teller = slot_teller + 1, laatst = ? WHERE id = ?')->execute([ws_vandaag(), $g]);
$t = $pdo->prepare('SELECT teller FROM ws_groep WHERE id = ?');
$t->execute([$g]);
$teller = (int)$t->fetchColumn();
$info = json_encode(['naam' => $naam, 'naar' => date('Y-m-d H:i', (int)$m['tijd'])], JSON_UNESCAPED_UNICODE);
$pdo->prepare('UPDATE ws_groep SET terug_teller = ?, terug_info = ? WHERE id = ?')->execute([$teller, $info, $g]);
$nu_er = $pdo->prepare('SELECT id, weg FROM ws_object WHERE groep_id = ?');
$nu_er->execute([$g]);
$bestaat = [];
foreach ($nu_er->fetchAll() as $r) {
    $bestaat[$r['id']] = (int)$r['weg'];
}
$pdo->prepare('UPDATE ws_object SET slot_tab = NULL, slot_naam = NULL, slot_tot = NULL, slot_nr = slot_nr + 1 WHERE groep_id = ?')->execute([$g]);
$graf = $pdo->prepare('UPDATE ws_object SET inhoud = NULL, weg = 1, revisie = revisie + 1, teller = ? WHERE groep_id = ? AND id = ?');
$zet = $pdo->prepare('UPDATE ws_object SET inhoud = ?, soort = ?, weg = 0, revisie = revisie + 1, teller = ? WHERE groep_id = ? AND id = ?');
$nieuw = $pdo->prepare('INSERT INTO ws_object (klas_id, groep_id, id, soort, revisie, teller, weg, inhoud, slot_nr) VALUES (?, ?, ?, ?, 1, ?, 0, ?, 0)');
foreach ($bestaat as $id => $weg) {
    if (!isset($toen[$id]) && $weg === 0) {
        $graf->execute([$teller, $g, $id]);
    }
}
foreach ($toen as $id => $o) {
    $o['inhoud'] = json_encode($o['inhoud'], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    if (array_key_exists($id, $bestaat)) {
        $zet->execute([$o['inhoud'], $o['soort'], $teller, $g, $id]);
    } else {
        $nieuw->execute([$s['klas_id'], $g, $id, $o['soort'], $teller, $o['inhoud']]);
    }
}
ws_tx('commit');
ap_json(['ok' => true, 'teller' => $teller]);
