<?php
/**
 * Docent of meekijker. Inloggen met de docentcode of de meekijkcode; daarna alles met de sessie.
 * POST {v, code}                                  -> {ok, sessie, rol: docent|kijk, overzicht}
 * POST {v, sessie, actie: overzicht}              -> overzicht van de klas (groepen, laatst actief, foute pogingen
 *                                                    vandaag, laatste wisronde). Geen codes, geen modelinhoud.
 * POST {v, sessie, actie: groep, groep_id}        -> het model van één groep (alleen lezen)
 * POST {v, sessie, actie: alles}                  -> de modellen van alle groepen (download)
 * Alleen de docent:
 * POST {v, sessie, actie: groepscode, groep_id}   -> nieuwe groepscode (alleen in dit antwoord); de oude werkt meteen niet
 *                                                    meer om in te loggen. Laptops die al ingelogd zijn, werken door
 *                                                    (besluit Bram, klus 1518); wie ze kwijt wil, wist de klas of logt uit.
 * POST {v, sessie, actie: inschrijven, open}      -> inschrijven open of dicht
 * POST {v, sessie, actie: meekijk_nieuw}          -> nieuwe meekijkcode (alleen in dit antwoord); een oude vervalt
 * POST {v, sessie, actie: meekijk_intrekken}      -> meekijkcode weg en alle sessies van de meekijker meteen ongeldig
 */
define('WS', true);
require __DIR__ . '/lib/kern.php';

$in = ws_begin(2048);
$pdo = ws_db();
if (!array_key_exists('sessie', $in)) {
    // Geen rem voor iedereen samen vóór de controle: een juiste code werkt altijd (klus 1518, ronde 1). Foute codes
    // tellen alleen mee voor het zicht; tegen raden beschermt de lengte van de code (vier woorden, zie de bouwnotitie).
    ws_opruimen();
    $code = ws_schone_code($in['code'] ?? null, WS_DOCENT_WOORDEN);
    $gevonden = null;
    if ($code !== '') {
        $z = ws_zoek($code);
        $st = $pdo->prepare('SELECT * FROM ws_klas WHERE docent_zoek = ? OR kijk_zoek = ?');
        $st->execute([$z, $z]);
        foreach ($st->fetchAll() as $k) {
            if ($k['docent_zoek'] === $z && ws_controleer_hash($code, $k['docent_hash'])) {
                $gevonden = [$k, 'docent'];
                break;
            }
            if ($k['kijk_hash'] !== null && $k['kijk_zoek'] === $z && ws_controleer_hash($code, $k['kijk_hash'])) {
                $gevonden = [$k, 'kijk'];
                break;
            }
        }
    }
    if (!$gevonden) {
        ap_rem('ws-docent-fout', PHP_INT_MAX, 900);
        ap_fout(404, 'Deze code kennen we niet.', 'onbekend', ['veld' => 'code']);
    }
    [$klas, $rol] = $gevonden;
    if ($klas['wis_na'] < ws_vandaag()) {
        ws_wis_klas((int)$klas['id']);
        ap_fout(410, 'Deze klas bestaat niet meer.', 'gewist');
    }
    $sessie = ws_nieuwe_sessie((int)$klas['id'], null, $rol, null);
    ap_json(['ok' => true, 'sessie' => $sessie, 'rol' => $rol, 'overzicht' => ws_klas_overzicht((int)$klas['id'])]);
}

$s = ws_sessie($in, ['docent', 'kijk']);
$k = $s['klas_id'];
$actie = $in['actie'] ?? null;
$docent = $s['rol'] === 'docent';
switch ($actie) {
    case 'overzicht':
        ap_json(['ok' => true, 'rol' => $s['rol'], 'overzicht' => ws_klas_overzicht($k)]);
    case 'groep':
        $m = is_int($in['groep_id'] ?? null) ? ws_groep_export($k, $in['groep_id']) : null;
        $m ?? ap_fout(404, 'Deze groep bestaat niet.', 'onbekend');
        ap_json(['ok' => true] + $m);
    case 'alles':
        $st = $pdo->prepare('SELECT id FROM ws_groep WHERE klas_id = ? ORDER BY naam, id');
        $st->execute([$k]);
        $groepen = array_map(fn($id) => ws_groep_export($k, (int)$id), $st->fetchAll(PDO::FETCH_COLUMN));
        ap_json(['ok' => true, 'klas' => ws_klas_stand($s), 'gedownload' => date('Y-m-d H:i'), 'groepen' => $groepen]);
}
if (!$docent) {
    ap_fout(403, 'Meekijken kan alleen lezen.', 'rol');
}
switch ($actie) {
    case 'groepscode':
        $gid = $in['groep_id'] ?? null;
        $st = $pdo->prepare('SELECT id FROM ws_groep WHERE id = ? AND klas_id = ?');
        $st->execute([is_int($gid) ? $gid : 0, $k]);
        $st->fetchColumn() ?: ap_fout(404, 'Deze groep bestaat niet.', 'onbekend');
        $code = ws_vrije_groepscode($k);
        $pdo->prepare('UPDATE ws_groep SET code_hash = ?, code_zoek = ? WHERE id = ?')->execute([ws_hash($code), ws_zoek($code), $gid]);
        ap_json(['ok' => true, 'groepscode' => $code]);
    case 'inschrijven':
        if (!is_bool($in['open'] ?? null)) {
            ap_fout(400, 'Verzoek niet te lezen.', 'verzoek');
        }
        $pdo->prepare('UPDATE ws_klas SET inschrijven = ? WHERE id = ?')->execute([$in['open'] ? 1 : 0, $k]);
        ap_json(['ok' => true, 'overzicht' => ws_klas_overzicht($k)]);
    case 'meekijk_nieuw':
        $code = ws_nieuwe_code(WS_DOCENT_WOORDEN);
        ws_tx('begin');
        $pdo->prepare('UPDATE ws_klas SET kijk_hash = ?, kijk_zoek = ?, kijk_sinds = ? WHERE id = ?')->execute([ws_hash($code), ws_zoek($code), ws_vandaag(), $k]);
        $pdo->prepare("DELETE FROM ws_sessie WHERE klas_id = ? AND rol = 'kijk'")->execute([$k]);
        ws_tx('commit');
        ap_json(['ok' => true, 'meekijkcode' => $code]);
    case 'meekijk_intrekken':
        ws_tx('begin');
        $pdo->prepare('UPDATE ws_klas SET kijk_hash = NULL, kijk_zoek = NULL, kijk_sinds = NULL WHERE id = ?')->execute([$k]);
        $pdo->prepare("DELETE FROM ws_sessie WHERE klas_id = ? AND rol = 'kijk'")->execute([$k]);
        ws_tx('commit');
        ap_json(['ok' => true, 'overzicht' => ws_klas_overzicht($k)]);
}
ap_fout(400, 'Verzoek niet te lezen.', 'verzoek');
