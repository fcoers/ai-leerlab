<?php
/**
 * Omgeving op de kaart (klus 1522). GET ?x=<RD>&y=<RD> -> de kaart rond dat punt (BGT, panden met hoogte, straatnamen),
 * als JSON, uit de cache of vers opgehaald bij PDOK en 3DBAG. Geen inloggen; geen IP-adres in rem of cache.
 *
 * Antwoorden: 200 kaart (leeg: true als er niets ligt), 400 punt/parameter, 403 herkomst, 405 methode, 422 buiten
 * (buiten het landmasker: zee, België, Duitsland; niets naar buiten, telt niet), 429 te_veel (30 nieuwe tegels per
 * minuut voor iedereen samen, Retry-After tot de volgende minuut), 502 bron (PDOK traag of plat, niet bewaard), 503 druk
 * (twee ophaalacties lopen al) of uit (schakelaar 'omgeving' in apps-config.php). Ontwerp: notities/Bouwnotitie klus 1522.
 * Volgorde: eerst alles wat niets kost (invoer, land, cache); pas daarna een slot, de rem en een ophaalplek, zodat een
 * geweigerd verzoek niets achterlaat op de server.
 */
define('WS', true);
require __DIR__ . '/lib/kern.php';
require __DIR__ . '/lib/omgeving.php';

if (!wo_aan()) {
    ap_fout(503, 'De kaart staat uit. De casuslocaties werken wel.', 'uit');
}
wo_eis_eigen_site();
[$x, $y] = wo_punt();
$map = wo_cachemap();
$pad = wo_cachepad($map, $x, $y);

if ($kop = wo_lees_kop($pad)) {
    wo_stuur($pad, $kop, 'cache');
}
if (wo_is_groot($pad)) {                 // eerder te dicht bebouwd gebleken: meteen, zonder slot, rem of PDOK
    wo_te_groot('onthouden');
}
$slot = wo_slot_sleutel($map, $pad);
if ($kop = wo_lees_kop($pad)) {          // een ander verzoek haalde hem net op
    wo_stuur($pad, $kop, 'cache');
}
if (wo_is_groot($pad)) {
    wo_te_groot('onthouden');
}
$plek = wo_ophaalplek($map, WO_WACHT_PLEK);            // eerst een plek (wacht even), dan pas tellen: wie op druk stuit, telt niet
if (!ap_rem('ws-omg-nieuw', WO_NIEUW_MAX, WO_NIEUW_VENSTER)) {
    header('Retry-After: ' . max(1, WO_NIEUW_VENSTER - time() % WO_NIEUW_VENSTER));
    ap_json(['ok' => false, 'code' => 'te_veel', 'fout' => 'Er worden nu veel nieuwe plekken opgevraagd. Over een minuut lukt het weer; de casuslocaties werken altijd.'], 429);
}
@set_time_limit(40);
@ini_set('memory_limit', '256M');
$uit = wo_bouw($x, $y, $map);
flock($plek, LOCK_UN);
if (isset($uit['fout'])) {
    if ($uit['fout'] === 'te_groot') {
        wo_onthoud_groot($pad, $uit['ttl_groot'] ?? WO_GROOT_TTL);
        wo_te_groot($uit['reden'] ?? '');
    }
    if (isset($uit['reden']) && !headers_sent()) {
        header('X-Omgeving-Reden: ' . $uit['reden']);   // welke laag en waarom (tijd, http 503, ...): voor controle, zonder gegevens
    }
    ap_fout(502, 'De kaartdienst (PDOK) reageert nu niet. Probeer het straks opnieuw.', 'bron');
}
wo_schrijf($pad, json_encode($uit['data'], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES), $uit['ttl'], $uit['cc'], $uit['hoogte']);
if ($kop = wo_lees_kop($pad)) {
    wo_stuur($pad, $kop, 'nieuw');
}
// Cache niet te schrijven: dan toch het antwoord, zonder te bewaren.
header('Cache-Control: no-store');
ap_json($uit['data']);
