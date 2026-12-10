<?php
/**
 * Warehouse-simulatie, omgeving op de kaart (klus 1522). Haalt rond één RD-punt de BGT (PDOK) en de pandhoogtes (3DBAG)
 * op, maakt er een kleine kaart van en bewaart die als bestand buiten de webroot. Ontwerp en de acht aanvullingen van
 * Wouter: notities/Bouwnotitie klus 1522 omgeving op de kaart.md.
 *
 * Geen open proxy: alleen een punt op land in Nederland (landmasker van 1 km), op een vast raster van 200 m, vaste
 * straal, uitgaande adressen uit de constanten hieronder, een volgende pagina alleen op dezelfde host en hetzelfde pad.
 * Rem zonder IP-adres (herstel na Kurts keuring, ronde 1): de vorm doet het meeste werk. Een punt buiten het masker gaat
 * niet naar PDOK en telt niet; het raster maakt van verschuiven een paar vaste tegels die iedereen deelt; casuslocaties
 * en de cache vragen nooit iets van de rem. Wat overblijft: hooguit 30 nieuwe tegels per minuut en twee ophaalacties
 * tegelijk, voor iedereen samen. Wie dat volspamt, houdt anderen hooguit een minuut op, alleen voor een nieuwe tegel.
 * Er staat geen persoonsgegeven in de cache.
 */
if (!defined('WS')) {
    http_response_code(404);
    exit;
}

const WO_VERSIE = 1;
const WO_RASTER = 200;                 // middelpunten op een raster van 200 m; de hal ligt dus hooguit 100 m uit het midden
const WO_STRAAL = 500;                 // halve maat van het vierkant: 400 m (vervagen 200-400 m) + 100 m speling
const WO_PAND_MAX = 490;               // panden heel of niet: middelpunt binnen deze afstand van het punt
const WO_RD = ['x0' => 10000, 'x1' => 280000, 'y0' => 300000, 'y1' => 625000];   // ruim om Nederland, in RD-meter
const WO_NIEUW_MAX = 30;               // nieuwe tegels per minuut, iedereen samen (sleutel ws-omg-nieuw)
const WO_NIEUW_VENSTER = 60;           // seconden; vol is dus hooguit een minuut vol
const WO_SLOTS = 2;                    // ophaalacties tegelijk
const WO_SLEUTELSLOTEN = 64;           // vaste slotbestanden voor gelijktijdige vragers op één tegel (geen bestand per punt)
const WO_LAND = __DIR__ . '/nl-land.bin';   // landmasker, 1 km, gemaakt met server/tools/maak_landmasker.py
// Tijd (herstel 10-12): PDOK's BGT-API doet over een verse laag vaak 5 tot 20 s en soms langer. Eén klok voor alles
// samen; elke pagina mag de tijd gebruiken die nog over is. De app wacht 25 s, dus 20 s ophalen laat ruimte voor de rest.
const WO_TIJD_TOTAAL = 17.0;           // ophalen klaar uiterlijk zoveel s na binnenkomst van het verzoek (wachten telt mee); de app wacht 25 s
const WO_WACHT_PLEK = 3.0;             // hooguit zo lang wachten op een vrije ophaalplek
const WO_PANDEN_DICHT = 1000;          // meer panden in de tegel (BAG-telling, 0,3 s): woonwijk of binnenstad, meteen te_groot
const WO_GROOT_TTL = 30 * 86400;       // te_groot onthouden per tegel (alleen bij de telling of een echte groottegrens)
const WO_OPNIEUW_MIN = 4.0;            // een laag met een snelle fout (5xx, verbinding weg) één keer opnieuw, als er nog zoveel s over is
const WO_DEEL_TTL = 3600;              // lagen die wel binnen waren bij een mislukte tegel: een uur bewaard, Opnieuw haalt alleen de rest
const WO_DEEL_MAX = 300;               // hooguit zoveel deelbestanden tegelijk (het uurlijkse opruimen haalt ze weg)
const WO_MAX_LIJN = 40000000;          // bytes over de lijn, alle bronnen samen (gecomprimeerd); Moerdijk: wegdeel alleen al 19 MB
const WO_MAX_ANTWOORD = 64000000;      // bytes per antwoord, ontpakt; Moerdijk: wegdeel 53 MB (wegvlakken van 2 MB per stuk)
const WO_MAX_PAGINAS = 3;              // per BGT-laag
const WO_CACHE_MAX = 200000000;        // bytes; de opruimtaak snoeit de minst gebruikte eerst
const WO_LEEFTIJD = 180 * 86400;       // daarna opnieuw ophalen (de BGT verandert)
const WO_TTL_LEEG = 86400;             // leeg of buiten de kaart
const WO_TTL_TERUGVAL = 3600;          // zonder 3DBAG-hoogtes
const WO_CC_GEWOON = 604800;           // Cache-Control in de browser
const WO_CC_LEEG = 3600;
const WO_CC_TERUGVAL = 300;
const WO_STANDAARDHOOGTE = 6.0;

const WO_BGT = 'https://api.pdok.nl/kadaster/bgt/ogc/v1/collections/';   // zo staat hij ook in de volgende-pagina-links
const WO_3DBAG = 'https://data.3dbag.nl/api/BAG3D/wfs';
const WO_BAG = 'https://service.pdok.nl/lv/bag/wfs/v2_0';                  // alleen een telling (resultType=hits), geen gegevens
const WO_LAGEN = ['begroeidterreindeel', 'onbegroeidterreindeel', 'ondersteunendwegdeel', 'wegdeel', 'waterdeel',
    'ondersteunendwaterdeel', 'pand', 'vegetatieobject_punt', 'openbareruimtelabel'];

/** Schakelaar op de server, los van samenwerken: 'warehouse' => ['omgeving' => true]. */
function wo_aan(): bool
{
    return (ap_config()['warehouse']['omgeving'] ?? false) === true;
}

/**
 * Bronadressen. Alleen de constanten; de testserver (php -S, nooit op de hosting) mag ze vervangen door een nepbron op
 * localhost via WS_OMG_TEST_BRON, zodat de foutroutes te testen zijn zonder PDOK te belasten.
 */
function wo_bronnen(): array
{
    $test = PHP_SAPI === 'cli-server' ? (string)getenv('WS_OMG_TEST_BRON') : '';
    if ($test !== '' && preg_match('#^http://127\.0\.0\.1:\d+$#', $test)) {
        return ['bgt' => $test . '/bgt/', '3dbag' => $test . '/3dbag', 'bag' => $test . '/bag', 'test' => true];
    }
    return ['bgt' => WO_BGT, '3dbag' => WO_3DBAG, 'bag' => WO_BAG, 'test' => false];
}

/** Map voor de cache: 'omgeving_cache' uit de config, anders naast apps-config.php (buiten de webroot). */
function wo_cachemap(): string
{
    $map = (string)(ap_config()['warehouse']['omgeving_cache'] ?? '');
    if ($map === '') {
        foreach (ap_config_plekken() as $pad) {
            if (ap_binnen_basedir($pad) && @is_file($pad)) {
                $map = dirname($pad) . '/ws-omgeving-cache';
                break;
            }
        }
    }
    if ($map === '' || (!is_dir($map) && !@mkdir($map, 0700, true) && !is_dir($map))) {
        error_log('warehouse-simulatie: cachemap voor de omgeving niet te maken: ' . $map);
        ap_fout(503, 'De kaart is nog niet ingesteld. Meld het je docent.', 'niet_ingesteld');
    }
    return $map;
}

// ---------------------------------------------------------------- invoer

/** Alleen GET met precies x en y in RD-meter. Geeft het punt op het raster van 200 m, of stopt. */
function wo_punt(): array
{
    if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'GET') {
        ap_fout(405, 'Alleen GET.', 'methode');
    }
    $q = $_GET;
    ksort($q);
    if (array_keys($q) !== ['x', 'y'] || strlen((string)($_SERVER['QUERY_STRING'] ?? '')) > 40) {
        ap_fout(400, 'Alleen x en y.', 'parameter');
    }
    foreach (['x', 'y'] as $k) {
        if (!is_string($q[$k]) || !preg_match('/^\d{4,6}(\.\d{1,3})?$/', $q[$k])) {
            ap_fout(400, 'Geen geldig punt.', 'punt');
        }
    }
    $x = (int)(round((float)$q['x'] / WO_RASTER) * WO_RASTER);
    $y = (int)(round((float)$q['y'] / WO_RASTER) * WO_RASTER);
    if (!wo_op_land($x, $y)) {
        ap_fout(422, 'De kaart werkt alleen in Nederland.', 'buiten');
    }
    return [$x, $y];
}

/**
 * Ligt het punt op land in Nederland (met een rand van 1 km)? Zee, België en Duitsland binnen het RD-kader niet. Zo gaat
 * een lege plek nooit naar PDOK, telt hij niet mee in de rem en komt er geen bestand voor op de server.
 */
function wo_op_land(int $x, int $y): bool
{
    static $bits = null;
    if ($x < WO_RD['x0'] || $x >= WO_RD['x1'] || $y < WO_RD['y0'] || $y >= WO_RD['y1']) {
        return false;
    }
    $nx = intdiv(WO_RD['x1'] - WO_RD['x0'], 1000);
    $bits ??= (string)@file_get_contents(WO_LAND);
    if (strlen($bits) !== intdiv($nx * intdiv(WO_RD['y1'] - WO_RD['y0'], 1000) + 7, 8)) {
        error_log('warehouse-simulatie: landmasker ontbreekt of is kapot: ' . WO_LAND);
        return true;   // liever een lege kaart dan niemand die iets kan; het kader hierboven geldt nog wel
    }
    $k = intdiv($y - WO_RD['y0'], 1000) * $nx + intdiv($x - WO_RD['x0'], 1000);
    return (ord($bits[$k >> 3]) & (0x80 >> ($k & 7))) !== 0;
}

/** Herkomst: een browser op een andere site krijgt niets (Origin of Sec-Fetch-Site). */
function wo_eis_eigen_site(): void
{
    ws_eis_eigen_herkomst();
    $sfs = (string)($_SERVER['HTTP_SEC_FETCH_SITE'] ?? '');
    if ($sfs !== '' && $sfs !== 'same-origin' && $sfs !== 'none') {
        ap_fout(403, 'Verzoek van een andere site.', 'herkomst');
    }
}

// ---------------------------------------------------------------- cache

const WO_KOP = 96;   // vaste kop voor de gzip-inhoud: "WSO1 <gemaakt> <ttl> <cc> <hoogte>"

function wo_cachepad(string $map, int $x, int $y): string
{
    return $map . '/' . WO_VERSIE . '-' . $x . '-' . $y . '.wso';
}

/** Kop van een cachebestand, of null als het er niet is, kapot is of verlopen. */
function wo_lees_kop(string $pad): ?array
{
    $fh = @fopen($pad, 'rb');
    if (!$fh) {
        return null;
    }
    $kop = fread($fh, WO_KOP);
    fclose($fh);
    if (!is_string($kop) || strlen($kop) !== WO_KOP || !preg_match('/^WSO1 (\d+) (\d+) (\d+) (\w+)/', $kop, $m)) {
        return null;
    }
    $k = ['gemaakt' => (int)$m[1], 'ttl' => (int)$m[2], 'cc' => (int)$m[3], 'hoogte' => $m[4]];
    $nu = time();
    if ($k['gemaakt'] + min($k['ttl'], WO_LEEFTIJD) < $nu) {
        return null;
    }
    return $k;
}

/** Atomisch schrijven: tijdelijk bestand in dezelfde map, dan hernoemen. */
function wo_schrijf(string $pad, string $json, int $ttl, int $cc, string $hoogte): void
{
    $kop = str_pad(sprintf('WSO1 %d %d %d %s', time(), $ttl, $cc, $hoogte), WO_KOP - 1) . "\n";
    $tmp = $pad . '.' . getmypid() . '.' . bin2hex(random_bytes(4)) . '.tmp';
    if (@file_put_contents($tmp, $kop . gzencode($json, 6)) === false || !@rename($tmp, $pad)) {
        @unlink($tmp);
        error_log('warehouse-simulatie: cache niet te schrijven: ' . $pad);
    }
}

/** Stuurt een cachebestand. Raakt de wijzigingstijd aan (minst gebruikt gaat eerst weg). */
function wo_stuur(string $pad, array $kop, string $bron): void
{
    @touch($pad);
    $inhoud = (string)file_get_contents($pad, false, null, WO_KOP);
    if (PHP_SAPI === 'cli') {
        echo gzdecode($inhoud), "\n";
        exit;
    }
    http_response_code(200);
    header('Content-Type: application/json; charset=utf-8');
    header('X-Content-Type-Options: nosniff');
    header('X-Robots-Tag: noindex, nofollow');
    header('Cache-Control: public, max-age=' . $kop['cc']);
    header('Vary: Accept-Encoding');
    header('X-Omgeving: ' . $bron . '; hoogte=' . $kop['hoogte']);
    if (stripos((string)($_SERVER['HTTP_ACCEPT_ENCODING'] ?? ''), 'gzip') !== false) {
        header('Content-Encoding: gzip');
        header('Content-Length: ' . strlen($inhoud));
        echo $inhoud;
    } else {
        echo gzdecode($inhoud);
    }
    exit;
}

/**
 * Slot per tegel: de tweede vrager wacht tot de eerste klaar is en leest dan de cache. Een vaste set van 64 bestanden
 * (tegel naar bestand via crc32), zodat er per nieuw punt geen bestand bijkomt, ook niet bij een geweigerd verzoek.
 */
function wo_slot_sleutel(string $map, string $pad)
{
    $fh = fopen($map . '/tegel-' . (crc32(basename($pad)) % WO_SLEUTELSLOTEN) . '.lock', 'c');
    if (!$fh) {
        wo_druk();
    }
    $tot = wo_begin() + WO_TIJD_TOTAAL;   // langer wachten heeft geen zin: dan haalt dit verzoek de 25 s van de app niet
    while (!flock($fh, LOCK_EX | LOCK_NB)) {
        if (microtime(true) > $tot) {
            fclose($fh);
            wo_druk();
        }
        usleep(100000);
    }
    return $fh;
}

/** Een van de twee ophaalplekken; zijn ze bezet, dan even wachten (hooguit 3 s) en anders 503 druk. */
function wo_ophaalplek(string $map, float $wacht = WO_WACHT_PLEK)
{
    $tot = min(microtime(true) + $wacht, wo_begin() + WO_TIJD_TOTAAL - 6);   // daarna is er te weinig tijd om op te halen
    do {
        for ($i = 0; $i < WO_SLOTS; $i++) {
            $fh = fopen($map . '/slot-' . $i . '.lock', 'c');
            if ($fh && flock($fh, LOCK_EX | LOCK_NB)) {
                return $fh;
            }
            if ($fh) {
                fclose($fh);
            }
        }
        usleep(150000);
    } while (microtime(true) < $tot);
    wo_druk();
}

function wo_druk(): void
{
    if (PHP_SAPI !== 'cli' && !headers_sent()) {
        header('Retry-After: 10');
    }
    ap_json(['ok' => false, 'code' => 'druk', 'fout' => 'Het is even druk. Probeer het over een paar seconden opnieuw.'], 503);
}

/** Binnenkomst van het verzoek: de klok voor wachten en ophalen samen. */
function wo_begin(): float
{
    static $t = null;
    return $t ??= (float)($_SERVER['REQUEST_TIME_FLOAT'] ?? microtime(true));
}

/** Negatieve cache: deze tegel bleek te dicht bebouwd. Inhoud: tot wanneer dat geldt. */
function wo_groot_pad(string $pad): string
{
    return substr($pad, 0, -4) . '.groot';
}

function wo_is_groot(string $pad): bool
{
    return (int)@file_get_contents(wo_groot_pad($pad)) > time();
}

function wo_onthoud_groot(string $pad, int $ttl = WO_GROOT_TTL): void
{
    @file_put_contents(wo_groot_pad($pad), (string)(time() + $ttl), LOCK_EX);
}

function wo_te_groot(string $reden): void
{
    if (PHP_SAPI !== 'cli' && !headers_sent()) {
        header('X-Omgeving-Reden: ' . ($reden !== '' ? $reden : 'te groot'));
        header('Cache-Control: public, max-age=3600');   // ook de browser hoeft het niet steeds opnieuw te vragen
    }
    ap_fout(502, 'Hier staat te veel op de kaart om op te halen, zoals in een woonwijk of binnenstad. Kies een plek op een bedrijventerrein.', 'te_groot');
}

/**
 * Panden in de tegel tellen bij de BAG (WFS, resultType=hits: alleen een getal, rond 0,3 s). BGT-lagen in een woonwijk
 * doen bij PDOK vaak meer dan 20 s over de eerste pagina; deze telling zegt het in een fractie daarvan. Null als de
 * telling niet lukt: dan gewoon ophalen.
 */
function wo_tel_panden(int $x, int $y): ?int
{
    $b = wo_bronnen();
    $R = WO_STRAAL;
    $url = $b['bag'] . '?' . http_build_query(['service' => 'WFS', 'version' => '2.0.0', 'request' => 'GetFeature',
        'typeNames' => 'bag:pand', 'resultType' => 'hits',
        'bbox' => ($x - $R) . ',' . ($y - $R) . ',' . ($x + $R) . ',' . ($y + $R) . ',urn:ogc:def:crs:EPSG::28992']);
    $ch = curl_init($url);
    curl_setopt_array($ch, [
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_FOLLOWLOCATION => false,
        CURLOPT_PROTOCOLS => $b['test'] ? CURLPROTO_HTTP : CURLPROTO_HTTPS,
        CURLOPT_TIMEOUT_MS => 3000,
        CURLOPT_CONNECTTIMEOUT_MS => 2000,
        CURLOPT_USERAGENT => 'warehouse-simulatie/1 (ai-leerlab.nl)',
    ]);
    $t = curl_exec($ch);
    $code = (int)curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
    unset($ch);
    if (!is_string($t) || ($code !== 200 && $code !== 206) || !preg_match('/numberMatched="(\d+)"/', substr($t, 0, 4096), $m)) {
        return null;
    }
    return (int)$m[1];
}

/** Opruimen (geplande taak): verlopen en oude weg, losse tijdelijke en deelbestanden weg, daarna snoeien tot 200 MB. */
function wo_opruimen(?string $map = null): array
{
    $map = $map ?? wo_cachemap();
    $nu = time();
    $uit = ['weg' => 0, 'over' => 0, 'bytes' => 0];
    $houd = [];
    foreach ((array)glob($map . '/*') as $pad) {
        $naam = basename($pad);
        $oud = $nu - (int)@filemtime($pad);
        if (str_ends_with($naam, '.tmp') && $oud > 3600 || str_ends_with($naam, '.wso.lock') && $oud > 86400
            || str_starts_with($naam, 'deel-') && $oud > WO_DEEL_TTL
            || str_ends_with($naam, '.groot') && (int)@file_get_contents($pad) <= $nu) {
            @unlink($pad) && $uit['weg']++;
        } elseif (str_ends_with($naam, '.wso')) {
            if (wo_lees_kop($pad) === null) {
                @unlink($pad) && $uit['weg']++;
            } else {
                $houd[] = [$pad, (int)@filemtime($pad), (int)@filesize($pad)];
            }
        }
    }
    usort($houd, fn($a, $b) => $a[1] <=> $b[1]);
    $som = array_sum(array_column($houd, 2));
    foreach ($houd as [$pad, , $grootte]) {
        if ($som <= WO_CACHE_MAX) {
            break;
        }
        if (@unlink($pad)) {
            $som -= $grootte;
            $uit['weg']++;
        }
    }
    $uit['bytes'] = $som;
    $uit['over'] = count((array)glob($map . '/*.wso'));
    return $uit;
}

// ---------------------------------------------------------------- ophalen

/**
 * Haalt alle bronnen parallel op. Geeft per sleutel de ontpakte tekst (of null bij een fout). BGT-lagen met een volgende
 * pagina krijgen die erbij (zelfde host en pad, hooguit WO_MAX_PAGINAS). Stopt alles na WO_TIJD_TOTAAL of boven
 * WO_MAX_LIJN over de lijn. $lagen: welke sleutels (BGT-lagen en '3dbag') nog nodig zijn; de rest ligt al in een deelbestand.
 * Elke pagina krijgt de tijd die van de totale klok over is; een laag met een snelle fout gaat één keer opnieuw.
 */
function wo_haal_alles(int $x, int $y, callable $verwerk, ?array $lagen = null): array
{
    $lagen ??= [...WO_LAGEN, '3dbag'];
    $start = microtime(true);
    $eind = PHP_SAPI === 'cli' ? $start + WO_TIJD_TOTAAL : wo_begin() + WO_TIJD_TOTAAL;   // cli: casusbestanden, per punt
    $b = wo_bronnen();
    $R = WO_STRAAL;
    $rd = 'http://www.opengis.net/def/crs/EPSG/0/28992';
    $bbox = ($x - $R) . ',' . ($y - $R) . ',' . ($x + $R) . ',' . ($y + $R);
    $taken = [];
    foreach (array_intersect(WO_LAGEN, $lagen) as $laag) {
        $taken[$laag] = $b['bgt'] . $laag . '/items?' . http_build_query(['bbox' => $bbox, 'bbox-crs' => $rd, 'crs' => $rd, 'limit' => 1000, 'f' => 'json']);
    }
    // 3DBAG: alleen id en hoogtes, geen geometrie (de omtrek komt uit de BGT en sluit zo aan op de wegen).
    $bag = $b['3dbag'] . '?' . http_build_query(['service' => 'WFS', 'version' => '2.0.0', 'request' => 'GetFeature',
        'typeNames' => 'BAG3D:lod12', 'outputFormat' => 'application/json', 'srsName' => 'EPSG:28992', 'count' => 5000,
        'propertyName' => 'identificatie,b3_h_70p,b3_h_maaiveld', 'bbox' => $bbox . ',EPSG:28992']);
    if (in_array('3dbag', $lagen, true)) {
        $taken['3dbag'] = $bag;
    }

    $mh = curl_multi_init();
    $lijn = [];          // bytes over de lijn per handle
    $te_veel = false;
    $handles = [];
    $bodies = [];
    $paginas = [];
    $fout = [];
    $opnieuw = [];
    $nieuw = function (string $sleutel, string $url) use (&$handles, &$bodies, &$lijn, &$te_veel, $mh, $b, $eind) {
        $ch = curl_init($url);
        $id = (int)spl_object_id($ch);
        $bodies[$id] = '';
        $lijn[$id] = 0;
        curl_setopt_array($ch, [
            CURLOPT_RETURNTRANSFER => false,
            CURLOPT_FOLLOWLOCATION => false,
            CURLOPT_PROTOCOLS => $b['test'] ? CURLPROTO_HTTP : CURLPROTO_HTTPS,
            CURLOPT_TIMEOUT_MS => max(500, (int)(($eind - microtime(true)) * 1000)),
            CURLOPT_CONNECTTIMEOUT_MS => 3000,
            CURLOPT_ENCODING => '',
            CURLOPT_USERAGENT => 'warehouse-simulatie/1 (ai-leerlab.nl)',
            CURLOPT_HTTPHEADER => ['Accept: application/json'],
            CURLOPT_NOPROGRESS => false,
            CURLOPT_XFERINFOFUNCTION => function ($c, $dlt, $dln) use ($id, &$lijn, &$te_veel) {
                $lijn[$id] = $dln;
                if (array_sum($lijn) > WO_MAX_LIJN) {
                    $te_veel = true;
                    return 1;
                }
                return 0;
            },
            CURLOPT_WRITEFUNCTION => function ($c, $stuk) use ($id, &$bodies) {
                if (strlen($bodies[$id]) + strlen($stuk) > WO_MAX_ANTWOORD) {
                    return 0;
                }
                $bodies[$id] .= $stuk;
                return strlen($stuk);
            },
        ]);
        curl_multi_add_handle($mh, $ch);
        $handles[$id] = [$ch, $sleutel, $url];
    };
    foreach ($taken as $k => $url) {
        $nieuw($k, $url);
        $paginas[$k] = 1;
    }

    $klaar = [];
    do {
        $st = curl_multi_exec($mh, $loopt);
        if ($loopt) {
            curl_multi_select($mh, 0.2);
        }
        while ($info = curl_multi_info_read($mh)) {
            $ch = $info['handle'];
            $id = (int)spl_object_id($ch);
            [, $sleutel, $url] = $handles[$id];
            $code = (int)curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
            $tekst = $bodies[$id];
            unset($bodies[$id], $handles[$id]);
            curl_multi_remove_handle($mh, $ch);
            if ($info['result'] !== CURLE_OK || $code !== 200) {
                // Snelle fout (PDOK even weg, 5xx, 429): één keer opnieuw als er tijd over is. Niet bij te traag of te groot.
                $snel = $info['result'] === CURLE_OK ? $code >= 500 || $code === 429
                    : !in_array($info['result'], [CURLE_OPERATION_TIMEDOUT, CURLE_WRITE_ERROR, CURLE_ABORTED_BY_CALLBACK], true);
                if ($snel && !$te_veel && empty($opnieuw[$sleutel]) && $eind - microtime(true) > WO_OPNIEUW_MIN) {
                    $opnieuw[$sleutel] = true;
                    $nieuw($sleutel, $url);
                    $loopt = true;
                    continue;
                }
                $fout[$sleutel] = $info['result'] === CURLE_OPERATION_TIMEDOUT ? 'tijd'
                    : ($info['result'] === CURLE_WRITE_ERROR ? 'te groot'
                    : ($info['result'] !== CURLE_OK ? curl_strerror($info['result']) : 'http ' . $code));
                continue;
            }
            $volgende = wo_per_feature($tekst, fn(array $f) => $verwerk($sleutel, $f));
            unset($tekst);
            if ($volgende === false) {
                $fout[$sleutel] = 'geen json';
                continue;
            }
            if ($volgende !== null && $sleutel !== '3dbag') {
                if (!wo_zelfde_bron($volgende, $url)) {
                    $fout[$sleutel] = 'andere host';
                    continue;
                }
                if ($paginas[$sleutel] >= WO_MAX_PAGINAS) {
                    $fout[$sleutel] = 'te veel pagina\'s';   // te dicht bebouwd (woonwijk, binnenstad): geen PDOK-fout
                    continue;
                }
                $paginas[$sleutel]++;
                $nieuw($sleutel, $volgende);
                $loopt = true;
                continue;
            }
            $klaar[$sleutel] = true;
        }
        if (array_intersect(array_diff_key($fout, ['3dbag' => 1]), ['te veel pagina\'s', 'te groot'])) {
            break;   // te dicht bebouwd: de rest hoeft niet meer, de ophaalplek komt meteen vrij
        }
        if (microtime(true) > $eind) {
            $fout['totaal'] = 'te traag';
            break;
        }
        if ($te_veel) {
            $fout['totaal'] = 'te groot';
            break;
        }
    } while ($loopt || $handles);
    foreach ($handles as [$ch, $sleutel]) {
        curl_multi_remove_handle($mh, $ch);
        $fout[$sleutel] = $fout[$sleutel] ?? (($fout['totaal'] ?? '') === 'te traag' ? 'tijd' : 'afgebroken');
    }
    curl_multi_close($mh);
    return ['klaar' => $klaar, 'fout' => $fout, 'tijd' => round(microtime(true) - $start, 2)];
}

/**
 * Loopt de features van een GeoJSON-antwoord één voor één af, zonder het hele antwoord in één keer te ontleden (een
 * BGT-laag kan ontpakt 10 MB zijn; als PHP-array is dat het tienvoudige). Geeft de volgende-pagina-link, null zonder,
 * of false als het geen GeoJSON is.
 */
function wo_per_feature(string $t, callable $elk)
{
    $p0 = strpos($t, '"features":[');
    $eind = strrpos($t, ']');
    if ($p0 === false || $eind === false || $eind < $p0) {
        // Niet compact geschreven (PDOK en 3DBAG doen dat wel): dan toch in één keer.
        $j = json_decode($t, true);
        if (!is_array($j) || !is_array($j['features'] ?? null)) {
            return false;
        }
        array_map($elk, array_filter($j['features'], 'is_array'));
        foreach ((array)($j['links'] ?? []) as $l) {
            if (($l['rel'] ?? '') === 'next' && is_string($l['href'] ?? null)) {
                return $l['href'];
            }
        }
        return null;
    }
    // Kop en staart zonder de features: daar staan de links.
    $rest = json_decode(substr($t, 0, $p0) . '"features":[]' . substr($t, $eind + 1), true);
    if (!is_array($rest)) {
        return false;
    }
    $volgende = null;
    foreach ((array)($rest['links'] ?? []) as $l) {
        if (($l['rel'] ?? '') === 'next' && is_string($l['href'] ?? null)) {
            $volgende = $l['href'];
        }
    }
    $teken = '{"type":"Feature"';
    $pos = strpos($t, $teken, $p0);
    while ($pos !== false && $pos < $eind) {
        $na = strpos($t, $teken, $pos + 1);
        $tot = $na === false || $na > $eind ? $eind : $na;
        $f = json_decode(rtrim(substr($t, $pos, $tot - $pos), " \n\r\t,"), true);
        if (!is_array($f)) {
            return false;
        }
        $elk($f);
        $pos = $na === false || $na > $eind ? false : $na;
    }
    return $volgende;
}

/** Een volgende pagina mag alleen naar dezelfde host, poort en hetzelfde pad als de eerste. */
function wo_zelfde_bron(string $volgende, string $eerste): bool
{
    $a = parse_url($volgende);
    $b = parse_url($eerste);
    return is_array($a) && is_array($b) && ($a['scheme'] ?? '') === ($b['scheme'] ?? '') && ($a['host'] ?? '') === ($b['host'] ?? '')
        && ($a['port'] ?? 0) === ($b['port'] ?? 0) && ($a['path'] ?? '') === ($b['path'] ?? '') && !isset($a['user']) && !isset($a['fragment']);
}

// ---------------------------------------------------------------- vereenvoudigen

/** Ring knippen op het vierkant [-R, R] (Sutherland-Hodgman), punten lokaal in meter, y naar het noorden. */
function wo_knip(array $p, float $R): array
{
    $randen = [[0, -1, -$R], [0, 1, $R], [1, -1, -$R], [1, 1, $R]];   // as, teken, grens: binnen als teken*v <= teken*grens
    foreach ($randen as [$as, $t, $g]) {
        $n = count($p);
        if ($n === 0) {
            return [];
        }
        $uit = [];
        for ($i = 0; $i < $n; $i++) {
            $a = $p[$i];
            $b = $p[($i + 1) % $n];
            $ain = $t * $a[$as] <= $t * $g;
            $bin = $t * $b[$as] <= $t * $g;
            if ($ain) {
                $uit[] = $a;
            }
            if ($ain !== $bin) {
                $f = ($g - $a[$as]) / ($b[$as] - $a[$as]);
                $uit[] = [$a[0] + ($b[0] - $a[0]) * $f, $a[1] + ($b[1] - $a[1]) * $f];
            }
        }
        $p = $uit;
    }
    return $p;
}

/** Douglas-Peucker op een open lijst punten. */
function wo_dp(array $p, float $tol): array
{
    $n = count($p);
    if ($n < 3) {
        return $p;
    }
    [$x1, $y1] = $p[0];
    [$x2, $y2] = $p[$n - 1];
    $dx = $x2 - $x1;
    $dy = $y2 - $y1;
    $L = sqrt($dx * $dx + $dy * $dy);
    $best = -1;
    $bi = 0;
    for ($i = 1; $i < $n - 1; $i++) {
        [$x, $y] = $p[$i];
        $d = $L > 0 ? abs($dy * $x - $dx * $y + $x2 * $y1 - $y2 * $x1) / $L : hypot($x - $x1, $y - $y1);
        if ($d > $best) {
            $best = $d;
            $bi = $i;
        }
    }
    if ($best <= $tol) {
        return [$p[0], $p[$n - 1]];
    }
    $l = wo_dp(array_slice($p, 0, $bi + 1), $tol);
    array_pop($l);
    return array_merge($l, wo_dp(array_slice($p, $bi), $tol));
}

/** Ring uit GeoJSON naar een platte lijst lokale coördinaten (0,1 m), geknipt en vereenvoudigd. Leeg als er niets overblijft. */
function wo_ring(array $ring, int $X, int $Y, bool $knip = true): array
{
    $p = [];
    foreach ($ring as $c) {
        if (is_array($c) && count($c) >= 2 && is_numeric($c[0]) && is_numeric($c[1])) {
            $p[] = [(float)$c[0] - $X, (float)$c[1] - $Y];
        }
    }
    if (count($p) > 1 && $p[0] === $p[count($p) - 1]) {
        array_pop($p);
    }
    if ($knip) {
        $p = wo_knip($p, WO_STRAAL);
    }
    if (count($p) < 3) {
        return [];
    }
    $p[] = $p[0];
    $q = wo_dp($p, 0.25);
    array_pop($q);
    if (count($q) < 3) {
        return [];
    }
    $uit = [];
    foreach ($q as [$x, $y]) {
        $uit[] = round($x, 1);
        $uit[] = round($y, 1);
    }
    return $uit;
}

/** Vlakken van een geometrie: lijst van polygonen, elk een lijst ringen. */
function wo_polys(?array $g, int $X, int $Y, bool $knip = true): array
{
    if (!$g) {
        return [];
    }
    $t = $g['type'] ?? '';
    $c = $g['coordinates'] ?? [];
    $lijst = $t === 'Polygon' ? [$c] : ($t === 'MultiPolygon' ? $c : []);
    $uit = [];
    foreach ($lijst as $pg) {
        $ringen = [];
        foreach ((array)$pg as $i => $r) {
            $rr = wo_ring((array)$r, $X, $Y, $knip);
            if ($rr) {
                $ringen[] = $rr;
            } elseif ($i === 0) {
                break;          // buitenring weg: gaten ook
            }
        }
        if ($ringen) {
            $uit[] = $ringen;
        }
    }
    return $uit;
}

/**
 * Bouwt de kaart rond (x, y). Geeft [data, ttl, cc, hoogte], of ['fout' => te_groot|bron, 'reden' => ...] als een
 * BGT-laag ontbreekt. Met $map: lagen die wel binnenkwamen bij een mislukte tegel blijven een uur liggen
 * (deel-bestanden), zodat Opnieuw alleen de lagen ophaalt die nog ontbreken. PDOK is wisselend traag; zo komt een
 * tegel er na een of twee keer toch.
 */
function wo_bouw(int $X, int $Y, ?string $map = null): array
{
    $HOOFD = ['rijbaan autosnelweg', 'rijbaan autoweg', 'rijbaan regionale weg'];
    $PAD = ['fietspad', 'voetpad', 'voetpad op trap', 'voetgangersgebied', 'ruiterpad'];
    $BOS = ['loofbos', 'naaldbos', 'gemengd bos', 'houtwal'];
    $vlak = ['groen' => [], 'bos' => [], 'kaal' => [], 'verharding' => [], 'water' => [], 'pad' => [], 'weg' => [], 'hoofdweg' => []];
    $deel = [];   // per laag: vlak, pand, boom, naam, hoogte
    $R = WO_STRAAL;

    $verwerk = function (string $laag, array $f) use (&$deel, $X, $Y, $R, $HOOFD, $PAD, $BOS) {
        $deel[$laag] ??= ['vlak' => [], 'pand' => [], 'boom' => [], 'naam' => [], 'hoogte' => []];
        $d = &$deel[$laag];
        do {
            $p = (array)($f['properties'] ?? []);
            if ($laag === '3dbag') {
                $id = substr((string)($p['identificatie'] ?? ''), -16);
                if ($id !== '' && is_numeric($p['b3_h_70p'] ?? null)) {
                    $d['hoogte'][$id] = max(2.5, (float)$p['b3_h_70p'] - (float)($p['b3_h_maaiveld'] ?? 0));
                }
                continue;
            }
            if (!empty($p['eind_registratie'])) {
                continue;
            }
            $g = $f['geometry'] ?? null;
            if (!is_array($g)) {
                continue;
            }
            if ((int)($p['relatieve_hoogteligging'] ?? 0) < 0) {
                continue;   // tunnels en wat eronder ligt
            }
            $fv = (string)($p['fysiek_voorkomen'] ?? '');
            if ($laag === 'vegetatieobject_punt' || $laag === 'openbareruimtelabel') {
                if (($g['type'] ?? '') !== 'Point') {
                    continue;
                }
                $x = (float)$g['coordinates'][0] - $X;
                $y = (float)$g['coordinates'][1] - $Y;
                if (abs($x) > $R || abs($y) > $R) {
                    continue;
                }
                if ($laag === 'vegetatieobject_punt') {
                    if (count($d['boom']) < 6000) {
                        array_push($d['boom'], round($x, 1), round($y, 1));
                    }
                } elseif (in_array($p['openbareruimtetype'] ?? '', ['Weg', 'Water', 'Kunstwerk'], true)) {
                    $naam = trim((string)($p['openbareruimtenaam'] ?? ''));
                    if ($naam !== '' && mb_strlen($naam) <= 60 && !isset($d['naam'][$naam])) {
                        $d['naam'][$naam] = [round($x, 1), round($y, 1), (int)round((float)($p['hoek'] ?? 0)), $naam];
                    }
                }
                continue;
            }
            if ($laag === 'pand') {
                if (($p['status'] ?? '') !== 'bestaand') {
                    continue;
                }
                foreach (wo_polys($g, $X, $Y, false) as $pg) {
                    $r0 = $pg[0];
                    $mx = $my = 0;
                    $n = count($r0) / 2;
                    for ($i = 0; $i < count($r0); $i += 2) {
                        $mx += $r0[$i] / $n;
                        $my += $r0[$i + 1] / $n;
                    }
                    if (hypot($mx, $my) <= WO_PAND_MAX) {
                        $d['pand'][] = ['id' => substr((string)($p['bag_pnd'] ?? ''), -16), 'r' => $pg];
                    }
                }
                continue;
            }
            if ($laag === 'begroeidterreindeel') {
                $soort = in_array($fv, $BOS, true) ? 'bos' : 'groen';
            } elseif ($laag === 'onbegroeidterreindeel') {
                $soort = str_contains($fv, 'verhard') && !str_contains($fv, 'onverhard') ? 'verharding' : 'kaal';
            } elseif ($laag === 'ondersteunendwegdeel') {
                $soort = str_contains($fv, 'groen') ? 'groen' : 'verharding';
            } elseif ($laag === 'wegdeel') {
                $fu = (string)($p['functie'] ?? '');
                $soort = in_array($fu, $HOOFD, true) ? 'hoofdweg' : (in_array($fu, $PAD, true) ? 'pad'
                    : (str_starts_with($fu, 'rijbaan') || $fu === 'inrit' || $fu === 'woonerf' ? 'weg' : 'verharding'));
            } elseif ($laag === 'waterdeel') {
                $soort = 'water';
            } else {
                $soort = 'groen';     // ondersteunend waterdeel: oever en slootkant
            }
            foreach (wo_polys($g, $X, $Y) as $pg) {
                $d['vlak'][$soort][] = $pg;
            }
        } while (false);   // continue = deze feature overslaan
    };

    $alle = [...WO_LAGEN, '3dbag'];
    $deelpad = fn(string $laag) => $map . '/deel-' . WO_VERSIE . '-' . $X . '-' . $Y . '-' . $laag . '.gz';
    $al = [];
    if ($map !== null) {
        foreach ($alle as $laag) {
            $pad = $deelpad($laag);
            if (@filemtime($pad) > time() - WO_DEEL_TTL && is_array($j = json_decode((string)@gzdecode((string)@file_get_contents($pad)), true))) {
                $deel[$laag] = $j;
                $al[$laag] = true;
            }
        }
    }
    // Eerst tellen (0,3 s): een woonwijk of binnenstad haalt de BGT nooit binnen de tijd en houdt anders 17 s een
    // ophaalplek bezet. Liggen er al deelbestanden, dan kwam de tegel eerder door de telling heen.
    $telling = $al ? null : wo_tel_panden($X, $Y);
    if ($telling !== null && $telling > WO_PANDEN_DICHT) {
        return ['fout' => 'te_groot', 'ttl_groot' => WO_GROOT_TTL, 'reden' => 'panden=' . $telling];
    }
    $r = wo_haal_alles($X, $Y, $verwerk, array_values(array_diff($alle, array_keys($al))));
    foreach ($r['fout'] as $laag => $_) {
        unset($deel[$laag]);   // half binnen (een pagina wel, de volgende niet): niet gebruiken
    }
    $bgt_fout = array_diff_key($r['fout'], ['3dbag' => 1]);
    if ($bgt_fout) {
        error_log('warehouse-simulatie omgeving ' . $X . ',' . $Y . ': ' . json_encode($r['fout']) . ' na ' . $r['tijd'] . ' s');
        // te_groot alleen bij een echte grens (te veel pagina's, te groot). Een afgelopen klok is altijd bron: ook een
        // bedrijventerrein met een fijn wegennet bladert, en daar haalt Opnieuw met de deelbestanden de rest wel op
        // (Kurt ronde 4, Amsterdam Sloterdijk).
        $dicht = in_array('te groot', $bgt_fout, true) || in_array('te veel pagina\'s', $bgt_fout, true);
        if (!$dicht && $map !== null && count((array)glob($map . '/deel-*')) < WO_DEEL_MAX) {
            foreach ($r['klaar'] as $laag => $_) {
                $tmp = $deelpad($laag) . '.' . getmypid() . '.tmp';
                if (@file_put_contents($tmp, gzencode(json_encode($deel[$laag] ?? ['vlak' => [], 'pand' => [], 'boom' => [], 'naam' => [], 'hoogte' => []]), 6)) === false || !@rename($tmp, $deelpad($laag))) {
                    @unlink($tmp);
                }
            }
        }
        $reden = [];
        foreach ($r['fout'] as $laag => $w) {
            $reden[] = $laag . '=' . preg_replace('/[^a-z0-9 ]/', '', strtolower((string)$w));
        }
        if ($telling !== null) {
            $reden[] = 'panden=' . $telling;
        }
        return ['fout' => $dicht ? 'te_groot' : 'bron', 'ttl_groot' => WO_GROOT_TTL,
            'reden' => substr(implode(', ', $reden), 0, 300)];
    }
    if ($map !== null) {
        foreach ($alle as $laag) {
            @unlink($deelpad($laag));
        }
    }
    // Samenvoegen in vaste volgorde (zelfde kaart, of de laag nu vers was of uit een deelbestand kwam).
    $panden = [];
    $bomen = [];
    $namen = [];
    $hoogtes = (array)($deel['3dbag']['hoogte'] ?? []);
    foreach (WO_LAGEN as $laag) {
        $d = $deel[$laag] ?? null;
        if (!$d) {
            continue;
        }
        foreach ((array)$d['vlak'] as $soort => $lijst) {
            array_push($vlak[$soort], ...$lijst);
        }
        array_push($panden, ...$d['pand']);
        array_push($bomen, ...$d['boom']);
        $namen += $d['naam'];
    }
    $met3d = !isset($r['fout']['3dbag']);
    $zonder = 0;
    $pand = [];
    foreach ($panden as $pd) {
        $h = $met3d ? ($hoogtes[$pd['id']] ?? null) : null;
        $item = ['h' => round($h ?? WO_STANDAARDHOOGTE, 1), 'r' => $pd['r']];
        if ($h === null) {
            $item['s'] = 1;
            $zonder++;
        }
        $pand[] = $item;
    }
    $leeg = !$pand && !array_filter($vlak);
    $hoogte = !$met3d ? 'standaard' : ($zonder ? 'deels' : '3dbag');
    $data = ['v' => WO_VERSIE, 'c' => [$X, $Y], 'r' => WO_STRAAL, 'op' => date('Y-m-d'), 'hoogte' => $hoogte,
        'leeg' => $leeg, 'vlak' => $vlak, 'pand' => $pand, 'boom' => $bomen, 'naam' => array_values($namen),
        'bron' => 'BGT en BAG: Kadaster via PDOK (CC0). Hoogtes: 3DBAG van TU Delft en 3DGI (CC BY 4.0), bewerkt.'];
    if ($leeg) {
        return ['data' => $data, 'ttl' => WO_TTL_LEEG, 'cc' => WO_CC_LEEG, 'hoogte' => $hoogte];
    }
    if (!$met3d) {
        error_log('warehouse-simulatie omgeving ' . $X . ',' . $Y . ': 3DBAG ' . $r['fout']['3dbag'] . ', panden op standaardhoogte');
        return ['data' => $data, 'ttl' => WO_TTL_TERUGVAL, 'cc' => WO_CC_TERUGVAL, 'hoogte' => $hoogte];
    }
    return ['data' => $data, 'ttl' => WO_LEEFTIJD, 'cc' => WO_CC_GEWOON, 'hoogte' => $hoogte];
}
