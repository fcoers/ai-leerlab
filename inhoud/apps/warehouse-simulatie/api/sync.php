<?php
/**
 * Verversen. POST {v, sessie, tab, sinds, slot_sinds, houd: [object-ids waarvan dit tabblad het slot heeft]}
 * -> 204 als er niets nieuw is; anders {teller, objecten (teller > sinds, ook grafstenen), slot_teller, sloten?, kwijt,
 * klas, teruggezet?}. sinds 0: het hele model zonder grafstenen. Verlengt de sloten van dit tabblad als ze bijna verlopen; ids in houd
 * waarvan dit tabblad het slot niet meer heeft, staan in kwijt. Eén opzoeking van de sessie (met de groep), geen Argon2.
 */
define('WS', true);
require __DIR__ . '/lib/kern.php';

$in = ws_begin(16384);
$s = ws_sessie($in, ['groep']);
$tab = ws_tab($in['tab'] ?? null);
$sinds = $in['sinds'] ?? 0;
$slot_sinds = $in['slot_sinds'] ?? -1;
if (!is_int($sinds) || $sinds < 0 || !is_int($slot_sinds)) {
    ap_fout(400, 'Verzoek niet te lezen.', 'verzoek');
}
$houd = [];
foreach ((is_array($in['houd'] ?? null) ? $in['houd'] : []) as $id) {
    $id = ws_schone_id($id);
    if ($id !== '' && count($houd) < 200) {
        $houd[] = $id;
    }
}
$g = $s['groep_id'];
$pdo = ws_db();
$kwijt = [];
if ($houd) {
    $nu = time();
    $plek = implode(',', array_fill(0, count($houd), '?'));
    if (!$s['afgesloten']) {
        // Verlengen alleen als er minder dan WS_VERLENG_ONDER seconden over zijn: zo schrijft een bewerkend tabblad
        // ongeveer eens per 10 s, niet bij elke verversing. Verlopen sloten worden niet verlengd (zie slot.php).
        $pdo->prepare("UPDATE ws_object SET slot_tot = ?, slot_nr = slot_nr + 1
            WHERE groep_id = ? AND slot_tab = ? AND slot_tot >= ? AND slot_tot < ? AND id IN ($plek)")
            ->execute(array_merge([$nu + WS_SLOT_SEC, $g, $tab, $nu, $nu + WS_VERLENG_ONDER], $houd));
    }
    $st = $pdo->prepare("SELECT id FROM ws_object WHERE groep_id = ? AND slot_tab = ? AND slot_tot >= ? AND id IN ($plek)");
    $st->execute(array_merge([$g, $tab, $nu], $houd));
    $heb = $st->fetchAll(PDO::FETCH_COLUMN);
    $kwijt = array_values(array_diff($houd, $heb));
}
$teller = (int)$s['teller'];
$slot_teller = (int)$s['slot_teller'];
if ($sinds === $teller && $slot_sinds === $slot_teller && !$kwijt) {
    http_response_code(204);
    ap_kopteksten();
    exit;
}
$objecten = [];
if ($sinds !== $teller) {
    if ($sinds === 0 || $sinds > $teller) {
        $objecten = ws_model($g);
    } else {
        $st = $pdo->prepare('SELECT * FROM ws_object WHERE groep_id = ? AND teller > ? ORDER BY teller, id');
        $st->execute([$g, $sinds]);
        $objecten = array_map('ws_object_uit', $st->fetchAll());
    }
}
$uit = ['ok' => true, 'teller' => $teller, 'volledig' => $sinds === 0 || $sinds > $teller, 'objecten' => $objecten,
        'slot_teller' => $slot_teller, 'kwijt' => $kwijt, 'klas' => ws_klas_stand($s),
        'voornamen' => $s['groep_voornamen'] !== null ? (json_decode($s['groep_voornamen'], true) ?: []) : []];
// Iemand zette het model terug sinds de vorige verversing van dit tabblad: wie en naar welk moment (voor de melding).
if ($sinds > 0 && (int)$s['terug_teller'] > $sinds && $s['terug_info'] !== null) {
    $uit['teruggezet'] = json_decode($s['terug_info'], true);
}
if ($slot_sinds !== $slot_teller || $kwijt) {
    $uit['sloten'] = ws_sloten($g, $tab);
}
ap_json($uit);
