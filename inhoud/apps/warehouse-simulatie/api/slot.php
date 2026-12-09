<?php
/**
 * Sloten vragen of vrijgeven. POST {v, sessie, tab, actie: vraag|vrij, ids: [..]}
 * vraag -> {ok, sloten: {id: {eigen, naam, over} | {bestaat: false}}}. Een slot is vrij als er geen houder is, als het
 *          verlopen is, of als dit tabblad het al heeft (servertijd). De database beslist bij twee tegelijk.
 * vrij  -> {ok}. Ook via sendBeacon bij pagehide (dan zonder antwoord dat iemand leest).
 * Eerst de groepsrij (slotteller), dan de objecten: dezelfde volgorde als opslaan.php, dus geen deadlock.
 */
define('WS', true);
require __DIR__ . '/lib/kern.php';

$in = ws_begin(16384);
$s = ws_sessie($in, ['groep']);
$tab = ws_tab($in['tab'] ?? null);
$actie = $in['actie'] ?? null;
$ids = [];
foreach ((is_array($in['ids'] ?? null) ? $in['ids'] : []) as $id) {
    $id = ws_schone_id($id);
    if ($id === '' || count($ids) >= 200) {
        ap_fout(400, 'Verzoek niet te lezen.', 'verzoek');
    }
    $ids[] = $id;
}
if (!in_array($actie, ['vraag', 'vrij'], true) || !$ids) {
    ap_fout(400, 'Verzoek niet te lezen.', 'verzoek');
}
$g = $s['groep_id'];
$pdo = ws_db();
$nu = time();
if ($actie === 'vrij') {
    $plek = implode(',', array_fill(0, count($ids), '?'));
    ws_tx('begin');
    $pdo->prepare('UPDATE ws_groep SET slot_teller = slot_teller + 1 WHERE id = ?')->execute([$g]);
    $st = $pdo->prepare("UPDATE ws_object SET slot_tab = NULL, slot_naam = NULL, slot_tot = NULL, slot_nr = slot_nr + 1
        WHERE groep_id = ? AND slot_tab = ? AND id IN ($plek)");
    $st->execute(array_merge([$g, $tab], $ids));
    if ($st->rowCount() === 0) {
        ws_tx('rollback');     // niets veranderd: slotteller niet ophogen, andere tabbladen hoeven niets op te halen
    } else {
        ws_tx('commit');
    }
    ap_json(['ok' => true]);
}
ws_eis_open($s);
$naam = $s['voornaam'] ?? 'Groepsgenoot';
ws_tx('begin');
$pdo->prepare('UPDATE ws_groep SET slot_teller = slot_teller + 1 WHERE id = ?')->execute([$g]);
$pak = $pdo->prepare('UPDATE ws_object SET slot_tab = ?, slot_naam = ?, slot_tot = ?, slot_nr = slot_nr + 1
    WHERE groep_id = ? AND id = ? AND weg = 0 AND (slot_tab IS NULL OR slot_tot < ? OR slot_tab = ?)');
$lees = $pdo->prepare('SELECT slot_tab, slot_naam, slot_tot, weg FROM ws_object WHERE groep_id = ? AND id = ?');
$uit = [];
foreach ($ids as $id) {
    // slot_nr hoogt altijd op, dus de rij verandert altijd en rowCount() is ook op MySQL zonder FOUND_ROWS betrouwbaar.
    $pak->execute([$tab, $naam, $nu + WS_SLOT_SEC, $g, $id, $nu, $tab]);
    if ($pak->rowCount() === 1) {
        $uit[$id] = ['eigen' => true, 'naam' => $naam, 'over' => WS_SLOT_SEC];
        continue;
    }
    $lees->execute([$g, $id]);
    $r = $lees->fetch();
    $uit[$id] = !$r || (int)$r['weg'] === 1 ? ['bestaat' => false]
        : ['eigen' => false, 'naam' => $r['slot_naam'], 'over' => max(0, (int)$r['slot_tot'] - $nu)];
}
ws_tx('commit');
ap_json(['ok' => true, 'sloten' => $uit]);
