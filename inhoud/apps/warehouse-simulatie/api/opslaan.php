<?php
/**
 * Opslaan. POST {v, sessie, tab, verzoek (UUID), wijzigingen: [{id, soort, basis, inhoud | weg: true, tab?}]}
 * basis: de revisie waarop de wijziging rust, 0 voor een nieuw object. weg: verwijderen (grafsteen). tab per wijziging:
 * alleen voor een overgenomen wachtrij van een gesloten tabblad.
 * -> {ok, teller, resultaten: [{id, ok: true, revisie} | {id, ok: false, reden: conflict|slot|bestaat|vol, server?}]}
 *
 * Eén transactie: eerst de groepsteller ophogen (vergrendelt de groep, dus geen dubbele tellerwaarde), dan per wijziging
 * UPDATE … WHERE revisie klopt en het slot vrij is voor dit tabblad. Het antwoord gaat in dezelfde transactie in
 * ws_verzoek: een herhaald verzoek-id krijgt het bewaarde antwoord en doet niets dubbel.
 */
define('WS', true);
require __DIR__ . '/lib/kern.php';

$in = ws_begin(WS_MAX_VERZOEK);
$s = ws_sessie($in, ['groep']);
$tab = ws_tab($in['tab'] ?? null);
if (!ws_is_uuid($in['verzoek'] ?? null) || !is_array($in['wijzigingen'] ?? null) || !array_is_list($in['wijzigingen'])
    || count($in['wijzigingen']) === 0 || count($in['wijzigingen']) > WS_MAX_WIJZIGINGEN) {
    ap_fout(400, 'Verzoek niet te lezen.', 'verzoek');
}
$verzoek = strtolower($in['verzoek']);
$g = $s['groep_id'];
$k = $s['klas_id'];
$pdo = ws_db();

function ws_eerder(PDO $pdo, int $g, string $verzoek): void
{
    $st = $pdo->prepare('SELECT antwoord FROM ws_verzoek WHERE groep_id = ? AND verzoek = ?');
    $st->execute([$g, $verzoek]);
    $a = $st->fetchColumn();
    if ($a !== false) {
        ap_json(json_decode($a, true) + ['herhaald' => true]);
    }
}

ws_eerder($pdo, $g, $verzoek);
ws_eis_open($s);

// Alles eerst controleren, dan pas de transactie in.
$wijzigingen = [];
foreach ($in['wijzigingen'] as $w) {
    $id = ws_schone_id($w['id'] ?? null);
    $basis = $w['basis'] ?? null;
    $weg = ($w['weg'] ?? false) === true;
    $wtab = array_key_exists('tab', $w) ? ws_tab($w['tab']) : $tab;
    $soort = $w['soort'] ?? null;
    if ($id === '' || !is_int($basis) || $basis < 0 || !in_array($soort, WS_SOORTEN, true) || (!$weg && !array_key_exists('inhoud', $w))) {
        ap_fout(400, 'Verzoek niet te lezen.', 'verzoek');
    }
    $inhoud = $weg ? null : json_encode($w['inhoud'], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    if (!$weg && ($inhoud === false || strlen($inhoud) > WS_MAX_INHOUD)) {
        ap_fout(413, 'Een onderdeel van het model is te groot om op te slaan. Maak het logo kleiner.', 'te_veel');
    }
    $wijzigingen[] = ['id' => $id, 'basis' => $basis, 'weg' => $weg, 'tab' => $wtab, 'soort' => $soort, 'inhoud' => $inhoud];
}

$naam = $s['voornaam'] ?? 'Groepsgenoot';
$nu = time();
try {
    ws_tx('begin');
    $pdo->prepare('UPDATE ws_groep SET teller = teller + 1, slot_teller = slot_teller + 1, laatst = ? WHERE id = ?')->execute([ws_vandaag(), $g]);
    $st = $pdo->prepare('SELECT teller FROM ws_groep WHERE id = ?');
    $st->execute([$g]);
    $teller = (int)$st->fetchColumn();
    $aantal = $pdo->prepare('SELECT COUNT(*) FROM ws_object WHERE groep_id = ?');
    $aantal->execute([$g]);
    $aantal = (int)$aantal->fetchColumn();

    $wijzig = $pdo->prepare('UPDATE ws_object SET inhoud = ?, soort = ?, revisie = revisie + 1, teller = ?,
            slot_tab = ?, slot_naam = ?, slot_tot = ?, slot_nr = slot_nr + 1
        WHERE groep_id = ? AND id = ? AND weg = 0 AND revisie = ? AND (slot_tab IS NULL OR slot_tot < ? OR slot_tab = ?)');
    $graf = $pdo->prepare('UPDATE ws_object SET inhoud = NULL, weg = 1, revisie = revisie + 1, teller = ?,
            slot_tab = NULL, slot_naam = NULL, slot_tot = NULL, slot_nr = slot_nr + 1
        WHERE groep_id = ? AND id = ? AND weg = 0 AND revisie = ? AND (slot_tab IS NULL OR slot_tot < ? OR slot_tab = ?)');
    $nieuw = $pdo->prepare('INSERT INTO ws_object (klas_id, groep_id, id, soort, revisie, teller, weg, inhoud, slot_tab, slot_naam, slot_tot, slot_nr)
        VALUES (?, ?, ?, ?, 1, ?, 0, ?, ?, ?, ?, 0)');
    $lees = $pdo->prepare('SELECT * FROM ws_object WHERE groep_id = ? AND id = ?');
    $resultaten = [];
    $iets = false;
    foreach ($wijzigingen as $w) {
        $lees->execute([$g, $w['id']]);
        $nu_er = $lees->fetch();
        if ($w['basis'] === 0) {
            if ($nu_er) {
                $resultaten[] = ['id' => $w['id'], 'ok' => false, 'reden' => 'bestaat', 'server' => ws_object_uit($nu_er)];
                continue;
            }
            if ($w['weg']) {
                $resultaten[] = ['id' => $w['id'], 'ok' => true, 'revisie' => 0];   // nooit opgeslagen, dus al weg
                continue;
            }
            if ($aantal >= WS_MAX_OBJECTEN) {
                $resultaten[] = ['id' => $w['id'], 'ok' => false, 'reden' => 'vol'];
                continue;
            }
            $nieuw->execute([$k, $g, $w['id'], $w['soort'], $teller, $w['inhoud'], $w['tab'], $naam, $nu + WS_SLOT_SEC]);
            $aantal++;
            $iets = true;
            $resultaten[] = ['id' => $w['id'], 'ok' => true, 'revisie' => 1];
            continue;
        }
        if ($w['weg']) {
            $graf->execute([$teller, $g, $w['id'], $w['basis'], $nu, $w['tab']]);
            $gelukt = $graf->rowCount() === 1;
        } else {
            $wijzig->execute([$w['inhoud'], $w['soort'], $teller, $w['tab'], $naam, $nu + WS_SLOT_SEC, $g, $w['id'], $w['basis'], $nu, $w['tab']]);
            $gelukt = $wijzig->rowCount() === 1;
        }
        if ($gelukt) {
            $iets = true;
            $resultaten[] = ['id' => $w['id'], 'ok' => true, 'revisie' => $w['basis'] + 1];
            continue;
        }
        if ($w['weg'] && $nu_er && (int)$nu_er['weg'] === 1) {
            $resultaten[] = ['id' => $w['id'], 'ok' => true, 'revisie' => (int)$nu_er['revisie']];   // al verwijderd
            continue;
        }
        $reden = !$nu_er || (int)$nu_er['weg'] === 1 || (int)$nu_er['revisie'] !== $w['basis'] ? 'conflict' : 'slot';
        $uit = ['id' => $w['id'], 'ok' => false, 'reden' => $reden];
        if ($nu_er) {
            $uit['server'] = ws_object_uit($nu_er);
            if ($reden === 'slot') {
                $uit['naam'] = $nu_er['slot_naam'];
            }
        }
        $resultaten[] = $uit;
    }
    $antwoord = ['ok' => true, 'teller' => $teller, 'resultaten' => $resultaten];
    if (!$iets) {
        // Niets veranderd: teller niet verbruiken, maar het antwoord wel bewaren voor een herhaling.
        ws_tx('rollback');
        ws_tx('begin');
        $st = $pdo->prepare('SELECT teller FROM ws_groep WHERE id = ?');
        $st->execute([$g]);
        $antwoord['teller'] = (int)$st->fetchColumn();
    }
    $pdo->prepare('INSERT INTO ws_verzoek (klas_id, groep_id, verzoek, antwoord, tijd) VALUES (?, ?, ?, ?, ?)')
        ->execute([$k, $g, $verzoek, json_encode($antwoord, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES), $nu]);
    ws_tx('commit');
} catch (PDOException $e) {
    ws_tx('rollback');
    // Hetzelfde verzoek-id tegelijk binnen (dubbele sleutel): het andere verzoek won, geef zijn antwoord.
    ws_eerder($pdo, $g, $verzoek);
    throw $e;
}
if ($iets) {
    ws_misschien_moment($k, $g, $s['voornaam'] ?? null);
}
ap_json($antwoord);
