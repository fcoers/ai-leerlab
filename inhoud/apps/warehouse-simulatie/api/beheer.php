<?php
/**
 * Klassen beheren vanaf de Mac. Header X-Postvak-Sleutel, dezelfde sleutel als het postvak. Werkt ook als de
 * serverschakelaar uit staat, zodat Frits vóór het uitzetten kan downloaden en daarna kan wissen.
 * GET                                       -> klassen met overzicht, schakelaar, schema, laatste wisronde
 * GET ?export=<klas-id>                     -> de modellen van alle groepen van die klas (download vóór uitzetten)
 * POST {actie: nieuw, naam, einde}          -> nieuwe klas; einde = einde semester (JJJJ-MM-DD), wis_na = einde + 42 dagen.
 *                                              Klascode en docentcode staan alleen in dit antwoord.
 * POST {actie: einde, id, einde}            -> ander einde semester (en dus andere wisdatum)
 * POST {actie: klascode, id}                -> nieuwe klascode; de oude werkt meteen niet meer
 * POST {actie: docentcode, id}              -> nieuwe docentcode; docentsessies vervallen
 * POST {actie: meekijk_intrekken, id}       -> meekijkcode weg, meekijksessies vervallen
 * POST {actie: rem_vrij, id?}               -> alle remtellers terug op nul: groepscodes van die klas (met id), en de
 *                                              tellers voor iedereen samen (klascodes, docentcodes, inschrijven)
 * POST {actie: verwijder, id}               -> klas en alles wat eraan hangt nu weg
 * POST {actie: opruimen}                    -> nu opruimen, los van verkeer
 */
define('WS', true);
require __DIR__ . '/lib/kern.php';

$methode = $_SERVER['REQUEST_METHOD'] ?? '';
if ($methode !== 'GET' && $methode !== 'POST') {
    ap_fout(405, 'Alleen GET of POST.', 'methode');
}
pv_controleer_sleutel();
$pdo = ws_db();

function ws_klas_op_id($id): array
{
    if (!is_int($id)) {
        ap_fout(400, 'Het veld id ontbreekt.', 'verzoek');
    }
    $st = ws_db()->prepare('SELECT * FROM ws_klas WHERE id = ?');
    $st->execute([$id]);
    return $st->fetch() ?: ap_fout(404, 'Deze klas bestaat niet.', 'onbekend');
}

function ws_einde($in): string
{
    if (!is_string($in) || !preg_match('/^\d{4}-\d{2}-\d{2}$/', $in) || $in < ws_vandaag() || !strtotime($in)) {
        ap_fout(422, 'einde moet een datum zijn (JJJJ-MM-DD), vandaag of later.', 'ongeldig');
    }
    return $in;
}

if ($methode === 'GET') {
    ws_opruimen();
    if (isset($_GET['export'])) {
        $klas = ws_klas_op_id((int)$_GET['export']);
        $st = $pdo->prepare('SELECT id FROM ws_groep WHERE klas_id = ? ORDER BY naam, id');
        $st->execute([$klas['id']]);
        ap_json(['ok' => true, 'klas' => ['naam' => $klas['naam'], 'einde' => $klas['einde'], 'wis_na' => $klas['wis_na']],
                 'gedownload' => date('Y-m-d H:i'),
                 'groepen' => array_map(fn($id) => ws_groep_export((int)$klas['id'], (int)$id), $st->fetchAll(PDO::FETCH_COLUMN))]);
    }
    $klassen = array_map(fn($id) => ws_klas_overzicht((int)$id), $pdo->query('SELECT id FROM ws_klas ORDER BY id')->fetchAll(PDO::FETCH_COLUMN));
    $cron = (int)(pv_instelling('ws_cron_laatst') ?? 0);
    ap_json(['ok' => true, 'aan' => ws_cfg()['aan'] === true, 'schema' => WS_SCHEMA, 'protocol' => WS_PROTOCOL,
             'laatste_wisronde' => $cron ? date('Y-m-d H:i', $cron) : null, 'klassen' => $klassen]);
}

$in = ap_lees_json(4096);
switch ($in['actie'] ?? null) {
    case 'opruimen':
        ap_json(['ok' => true, 'gewist' => ws_opruimen(true), 'datum' => ws_vandaag()]);
    case 'nieuw':
        $naam = ws_schone_naam($in['naam'] ?? null, 80);
        if ($naam === '') {
            ap_fout(422, 'Geef de klas een naam van hooguit 80 tekens.', 'ongeldig');
        }
        $einde = ws_einde($in['einde'] ?? null);
        // De klascode moet uniek zijn over alle klassen: inloggen zoekt eerst de klas.
        for ($i = 0; $i < 30; $i++) {
            $klascode = ws_nieuwe_code(WS_KLAS_WOORDEN);
            $st = $pdo->prepare('SELECT code_hash FROM ws_klas WHERE code_zoek = ?');
            $st->execute([ws_zoek($klascode)]);
            if (!array_filter($st->fetchAll(PDO::FETCH_COLUMN), fn($h) => ws_controleer_hash($klascode, $h))) {
                break;
            }
        }
        $docentcode = ws_nieuwe_code(WS_DOCENT_WOORDEN);
        $pdo->prepare('INSERT INTO ws_klas (naam, code_hash, code_zoek, docent_hash, docent_zoek, inschrijven, einde, wis_na, gemaakt) VALUES (?, ?, ?, ?, ?, 1, ?, ?, ?)')
            ->execute([$naam, ws_hash($klascode), ws_zoek($klascode), ws_hash($docentcode), ws_zoek($docentcode), $einde,
                       ws_dag_plus($einde, WS_WIS_NA_EINDE), ws_vandaag()]);
        $id = (int)$pdo->lastInsertId();
        ap_json(['ok' => true, 'id' => $id, 'klascode' => $klascode, 'docentcode' => $docentcode, 'overzicht' => ws_klas_overzicht($id)]);
    case 'einde':
        $klas = ws_klas_op_id($in['id'] ?? null);
        $einde = ws_einde($in['einde'] ?? null);
        $pdo->prepare('UPDATE ws_klas SET einde = ?, wis_na = ? WHERE id = ?')->execute([$einde, ws_dag_plus($einde, WS_WIS_NA_EINDE), $klas['id']]);
        ap_json(['ok' => true, 'overzicht' => ws_klas_overzicht((int)$klas['id'])]);
    case 'klascode':
        $klas = ws_klas_op_id($in['id'] ?? null);
        $code = ws_nieuwe_code(WS_KLAS_WOORDEN);
        $pdo->prepare('UPDATE ws_klas SET code_hash = ?, code_zoek = ? WHERE id = ?')->execute([ws_hash($code), ws_zoek($code), $klas['id']]);
        ap_json(['ok' => true, 'klascode' => $code]);
    case 'docentcode':
        $klas = ws_klas_op_id($in['id'] ?? null);
        $code = ws_nieuwe_code(WS_DOCENT_WOORDEN);
        ws_tx('begin');
        $pdo->prepare('UPDATE ws_klas SET docent_hash = ?, docent_zoek = ? WHERE id = ?')->execute([ws_hash($code), ws_zoek($code), $klas['id']]);
        $pdo->prepare("DELETE FROM ws_sessie WHERE klas_id = ? AND rol = 'docent'")->execute([$klas['id']]);
        ws_tx('commit');
        ap_json(['ok' => true, 'docentcode' => $code]);
    case 'meekijk_intrekken':
        $klas = ws_klas_op_id($in['id'] ?? null);
        ws_tx('begin');
        $pdo->prepare('UPDATE ws_klas SET kijk_hash = NULL, kijk_zoek = NULL WHERE id = ?')->execute([$klas['id']]);
        $pdo->prepare("DELETE FROM ws_sessie WHERE klas_id = ? AND rol = 'kijk'")->execute([$klas['id']]);
        ws_tx('commit');
        ap_json(['ok' => true]);
    case 'rem_vrij':
        $vrij = ['ws-klas-fout', 'ws-docent-fout', 'ws-inschrijven'];
        if (($in['id'] ?? null) !== null) {
            $klas = ws_klas_op_id($in['id']);
            $vrij[] = 'ws-groep-fout-' . $klas['id'];
            $vrij[] = 'ws-groep-dag-' . $klas['id'];
        }
        $pdo->prepare('DELETE FROM ap_rem WHERE sleutel IN (' . implode(',', array_fill(0, count($vrij), '?')) . ')')->execute($vrij);
        ap_json(['ok' => true, 'vrij' => $vrij]);
    case 'verwijder':
        $klas = ws_klas_op_id($in['id'] ?? null);
        ap_json(['ok' => true, 'groepen' => ws_wis_klas((int)$klas['id'])]);
}
ap_fout(400, 'Onbekende actie.', 'verzoek');
