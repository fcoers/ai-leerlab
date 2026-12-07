<?php
/**
 * Thema's beheren vanaf de Mac (koppelvlak taaloefenen, hoofdstuk 4 tot 6). Header X-Postvak-Sleutel, dezelfde
 * sleutel als het postvak en de lesquiz.
 * GET                                  ->  alle thema's met hun stand
 * POST {actie: opslaan, thema: {...}}  ->  nieuw of vervangen op uid
 * POST {actie: verwijder, uid}
 * POST {actie: nieuwe_code, uid}       ->  nieuwe code, thema wordt privé
 * Scheikunde (klus 1430): taal scheikunde, alleen woorden, per item optioneel latijn en groep. Het eerste opslaan
 * daarvan zet sk_bron = app; vanaf dan zaait de site sk-elementen niet meer. Een bestaande uid wisselt niet tussen
 * scheikunde en een taal (409 ander_vak).
 */
define('TAALOEFENEN', true);
require dirname(__DIR__) . '/lib/kern.php';

$methode = $_SERVER['REQUEST_METHOD'] ?? '';
if ($methode !== 'GET' && $methode !== 'POST') {
    ap_fout(405, 'Alleen GET of POST.', 'methode');
}
pv_controleer_sleutel();
$pdo = to_db();

if ($methode === 'GET') {
    $themas = $pdo->query('SELECT * FROM to_thema ORDER BY taal, volgorde, naam')->fetchAll();
    // De vakken die aan staan; met TO_SCHEIKUNDE aan ook scheikunde, ook het gezaaide thema (klus 1430).
    $themas = array_values(array_filter($themas, fn($t) => to_is_vak($t['taal'])));
    ap_json(['ok' => true, 'themas' => array_map('to_stand', $themas)]);
}

$in = ap_lees_json(1024 * 1024);
$actie = $in['actie'] ?? null;
if (!is_string($actie)) {
    ap_fout(400, 'Het veld actie ontbreekt.', 'verzoek');
}

function to_geldige_uid($uid): string
{
    if (!is_string($uid) || !preg_match('/^[A-Za-z0-9_-]{1,64}$/', $uid)) {
        ap_fout(400, 'Het veld uid ontbreekt of klopt niet (letters, cijfers, _ en -, hooguit 64 tekens).', 'verzoek');
    }
    return $uid;
}

/** Een nieuwe, nog niet gebruikte code. */
function to_nieuwe_code(PDO $pdo): string
{
    $st = $pdo->prepare('SELECT 1 FROM to_thema WHERE code = ?');
    do {
        $code = to_code();
        $st->execute([$code]);
    } while ($st->fetchColumn());
    return $code;
}

switch ($actie) {
    case 'opslaan':
        [$t, $fouten] = to_thema_uit_verzoek($in['thema'] ?? null);
        // Een uid blijft bij zijn vak (klus 1430): eerst dit, zodat de app de echte reden krijgt en niet een lijst
        // veldfouten van het andere vak. Binnen de transactie hieronder nog een keer.
        $gevraagd = $in['thema']['taal'] ?? null;
        $bestaand = to_thema_op_uid($t['uid']);
        if ($bestaand && is_string($gevraagd) && ($bestaand['taal'] === 'scheikunde') !== ($gevraagd === 'scheikunde')) {
            ap_fout(409, 'Dit thema staat op de site bij een ander vak (' . $bestaand['taal'] . '). Een thema wisselt niet van vak; maak een nieuw thema.', 'ander_vak');
        }
        if ($fouten) {
            ap_fout(422, 'Het thema is niet opgeslagen: ' . implode(' ', array_slice($fouten, 0, 5)) .
                    (count($fouten) > 5 ? ' (en nog ' . (count($fouten) - 5) . ')' : ''), 'ongeldig', ['velden' => $fouten]);
        }
        $pdo->beginTransaction();
        $oud = to_thema_op_uid($t['uid']);
        // Een uid blijft bij zijn vak: geen Frans of Duits over een scheikundethema heen, en andersom (klus 1430).
        if ($oud && ($oud['taal'] === 'scheikunde') !== ($t['taal'] === 'scheikunde')) {
            $pdo->rollBack();
            ap_fout(409, 'Dit thema staat op de site bij een ander vak (' . $oud['taal'] . '). Een thema wisselt niet van vak; maak een nieuw thema.', 'ander_vak');
        }
        if ($t['taal'] === 'scheikunde') {
            to_sk_zet_app($pdo);
        }
        $code = $oud['code'] ?? null;
        if ($t['zichtbaarheid'] === 'prive' && !$code) {
            $code = to_nieuwe_code($pdo);
        }
        $slug = to_vrije_slug($t['taal'], $t['naam'], $t['uid']);
        $inhoud = json_encode($t['inhoud'], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
        $aantallen = json_encode($t['aantallen']);
        $waarden = [$t['taal'], $t['naam'], $slug, $t['zichtbaarheid'], $code, $t['volgorde'], $t['hoofdstuk'], $inhoud, $aantallen, time()];
        if ($oud) {
            $pdo->prepare('UPDATE to_thema SET taal = ?, naam = ?, slug = ?, zichtbaarheid = ?, code = ?, volgorde = ?, hoofdstuk = ?,
                           inhoud = ?, aantallen = ?, bijgewerkt = ? WHERE uid = ?')
                ->execute([...$waarden, $t['uid']]);
        } else {
            $pdo->prepare('INSERT INTO to_thema (taal, naam, slug, zichtbaarheid, code, volgorde, hoofdstuk, inhoud, aantallen, bijgewerkt, uid)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)')
                ->execute([...$waarden, $t['uid']]);
        }
        $pdo->commit();
        ap_json(['ok' => true, 'thema' => to_stand(to_thema_op_uid($t['uid']))]);

    case 'verwijder':
        $uid = to_geldige_uid($in['uid'] ?? null);
        $st = $pdo->prepare('DELETE FROM to_thema WHERE uid = ?');
        $st->execute([$uid]);
        ap_json(['ok' => true, 'verwijderd' => $st->rowCount() > 0]);

    case 'nieuwe_code':
        $uid = to_geldige_uid($in['uid'] ?? null);
        if (!to_thema_op_uid($uid)) {
            ap_fout(404, 'Dit thema staat niet op de site. Sla het eerst op.', 'onbekend_thema');
        }
        $pdo->prepare("UPDATE to_thema SET code = ?, zichtbaarheid = 'prive', bijgewerkt = ? WHERE uid = ?")
            ->execute([to_nieuwe_code($pdo), time(), $uid]);
        ap_json(['ok' => true, 'thema' => to_stand(to_thema_op_uid($uid))]);
}
ap_fout(400, 'Onbekende actie. Kies opslaan, verwijder of nieuwe_code.', 'verzoek');
