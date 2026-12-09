<?php
/**
 * Warehouse-simulatie, samenwerken met klascode en groepscode (klus 1518). Kern voor de API, op de gedeelde kern van de
 * apps (config buiten de webroot, ap_db, ap_rem, pv_instelling). Ontwerp: notities/Bouwnotitie klus 1518.
 *
 * Wat de server bewaart, per klas: naam, einde semester, wisdatum, en de Argon2id-hashes van klascode, docentcode en
 * meekijkcode. Per groep: groepsnaam, voornamen (een schuilnaam mag), de hash van de groepscode, en het model als losse
 * objecten (JSON die de server niet leest) met revisie, grafstenen en hooguit 48 momentopnamen. Geen e-mail,
 * studentnummer, IP-adres of code in leesbare vorm. Na de wisdatum gaat alles van de klas weg.
 */
if (!defined('WS')) {
    http_response_code(404);
    exit;
}
if (!defined('AI_APPS')) {
    define('AI_APPS', true);
}
require dirname(__DIR__, 3) . '/postvak/lib/kern.php';

const WS_SCHEMA = '2';            // 2: wie per momentopname, terugzetten zichtbaar, meekijken sinds (klus 1518, schermen)
const WS_PROTOCOL = 1;              // de app stuurt v mee; past het niet, dan 409 verouderd (oude build in een open tabblad)
const WS_SESSIE_DAGEN = 7;
const WS_SLOT_SEC = 30;             // huur van een slot
const WS_VERLENG_ONDER = 20;        // verversen verlengt een slot pas als er minder dan zoveel seconden over zijn
const WS_WIS_NA_EINDE = 42;         // dagen na einde semester
const WS_MOMENT_SEC = 3600;
const WS_MOMENT_MAX = 48;
const WS_MAX_GROEPEN = 40;
const WS_MAX_OBJECTEN = 3000;       // per groep, grafstenen meegeteld
const WS_MAX_INHOUD = 600000;       // bytes per object (een logo als data-url kan groot zijn)
const WS_MAX_VERZOEK = 2000000;     // bytes per opslaanverzoek
const WS_MAX_WIJZIGINGEN = 400;     // per opslaanverzoek
const WS_SOORTEN = ['algemeen', 'variant', 'plek', 'uitkomst'];

// Rem op raden. Onderbouwing met raadkans in de bouwnotitie (herstelronde na Kurts keuring).
// Klas- en docentcode: een teller voor iedereen samen mag nooit een juiste code tegenhouden (anders kan één persoon alle
// klassen buitensluiten). Die tellers staan dus alleen in het docentoverzicht; de bescherming tegen raden komt daar uit de
// lengte van de code (klascode drie woorden en drie cijfers, docentcode vier). Groepscode: eigen rem per klas, die wel
// blokkeert; daarvoor moet je de klascode al hebben.
const WS_KLAS_WOORDEN = 3;          // TULP-ROOS-BEUK-381
const WS_GROEP_WOORDEN = 2;         // TULP-ROOS-381
const WS_DOCENT_WOORDEN = 4;        // docent- en meekijkcode
const WS_GROEP_FOUT_MAX = 100;      // per kwartier, per klas
const WS_GROEP_DAG_MAX = 400;       // per dag, per klas
const WS_INSCHRIJF_MAX = 60;        // geslaagde inschrijvingen per minuut, iedereen samen

/**
 * Alle tabellen met een kolom klas_id. Wissen loopt over deze lijst; tests/server_test.py faalt als er een ws_-tabel met
 * klas_id bij komt die hier niet staat. ws_klas zelf wist op id.
 */
const WS_TABELLEN = ['ws_object', 'ws_verzoek', 'ws_moment', 'ws_sessie', 'ws_groep'];

// ---------------------------------------------------------------- instellingen

/** Instellingen onder 'warehouse' in apps-config.php: aan (schakelaar), zoeksleutel (minstens 32 tekens). */
function ws_cfg(): array
{
    static $c = null;
    if ($c === null) {
        $c = (array)(ap_config()['warehouse'] ?? []) + ['aan' => false, 'zoeksleutel' => ''];
    }
    return $c;
}

/** Serverschakelaar: uit (of niet ingesteld) geeft 503 uit, ook voor oude builds; de app valt terug op lokaal werken. */
function ws_eis_aan(): void
{
    if (ws_cfg()['aan'] !== true) {
        ap_fout(503, 'Samenwerken staat uit. Je kunt gewoon verder in deze browser.', 'uit');
    }
}

function ws_zoeksleutel(): string
{
    $s = trim((string)ws_cfg()['zoeksleutel']);
    if (strlen($s) < 32) {
        error_log("warehouse-simulatie: zoeksleutel ontbreekt of is korter dan 32 tekens in apps-config.php ('warehouse' => ['zoeksleutel' => ...])");
        ap_fout(503, 'Samenwerken is nog niet ingesteld. Meld het je docent.', 'niet_ingesteld');
    }
    return $s;
}

function ws_vandaag(int $plus_dagen = 0): string
{
    return date('Y-m-d', time() + $plus_dagen * 86400);
}

function ws_dag_plus(string $datum, int $dagen): string
{
    return date('Y-m-d', strtotime($datum . ' 12:00') + $dagen * 86400);
}

// ---------------------------------------------------------------- database

function ws_db(): PDO
{
    static $klaar = false;
    ws_zoeksleutel();
    $pdo = ap_db();
    if (!$klaar) {
        ws_tabellen($pdo);
        $klaar = true;
    }
    return $pdo;
}

function ws_tabellen(PDO $pdo): void
{
    if (pv_instelling('ws_schema') === WS_SCHEMA) {
        return;
    }
    $sqlite = ap_is_sqlite($pdo);
    $eind = $sqlite ? '' : ' ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci';
    $id = $sqlite ? 'INTEGER PRIMARY KEY AUTOINCREMENT' : 'BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY';
    $groot = $sqlite ? 'TEXT' : 'MEDIUMTEXT';
    $pdo->exec("CREATE TABLE IF NOT EXISTS ws_klas (
        id $id,
        naam VARCHAR(80) NOT NULL,
        code_hash VARCHAR(255) NOT NULL,
        code_zoek CHAR(4) NOT NULL,
        docent_hash VARCHAR(255) NOT NULL,
        docent_zoek CHAR(4) NOT NULL,
        kijk_hash VARCHAR(255) NULL,
        kijk_zoek CHAR(4) NULL,
        kijk_sinds DATE NULL,
        inschrijven TINYINT NOT NULL DEFAULT 1,
        einde DATE NOT NULL,
        wis_na DATE NOT NULL,
        gemaakt DATE NOT NULL)$eind");
    $pdo->exec("CREATE TABLE IF NOT EXISTS ws_groep (
        id $id,
        klas_id BIGINT NOT NULL,
        naam VARCHAR(60) NOT NULL,
        voornamen VARCHAR(400) NOT NULL,
        code_hash VARCHAR(255) NOT NULL,
        code_zoek CHAR(4) NOT NULL,
        teller BIGINT NOT NULL DEFAULT 0,
        slot_teller BIGINT NOT NULL DEFAULT 0,
        laatst DATE NULL,
        wie_uur VARCHAR(400) NULL,
        terug_teller BIGINT NOT NULL DEFAULT 0,
        terug_info VARCHAR(200) NULL,
        gemaakt DATE NOT NULL)$eind");
    $pdo->exec("CREATE TABLE IF NOT EXISTS ws_object (
        klas_id BIGINT NOT NULL,
        groep_id BIGINT NOT NULL,
        id VARCHAR(80) NOT NULL,
        soort VARCHAR(12) NOT NULL,
        revisie INT NOT NULL,
        teller BIGINT NOT NULL,
        weg TINYINT NOT NULL DEFAULT 0,
        inhoud $groot NULL,
        slot_tab VARCHAR(40) NULL,
        slot_naam VARCHAR(40) NULL,
        slot_tot BIGINT NULL,
        slot_nr INT NOT NULL DEFAULT 0,
        PRIMARY KEY (groep_id, id))$eind");
    $pdo->exec("CREATE TABLE IF NOT EXISTS ws_verzoek (
        klas_id BIGINT NOT NULL,
        groep_id BIGINT NOT NULL,
        verzoek CHAR(36) NOT NULL,
        antwoord $groot NOT NULL,
        tijd BIGINT NOT NULL,
        PRIMARY KEY (groep_id, verzoek))$eind");
    $pdo->exec("CREATE TABLE IF NOT EXISTS ws_moment (
        id $id,
        klas_id BIGINT NOT NULL,
        groep_id BIGINT NOT NULL,
        teller BIGINT NOT NULL,
        tijd BIGINT NOT NULL,
        wie VARCHAR(400) NULL,
        voor_terug TINYINT NOT NULL DEFAULT 0,
        inhoud $groot NOT NULL)$eind");
    $pdo->exec("CREATE TABLE IF NOT EXISTS ws_sessie (
        token_sha256 CHAR(64) NOT NULL PRIMARY KEY,
        klas_id BIGINT NOT NULL,
        groep_id BIGINT NULL,
        rol VARCHAR(6) NOT NULL,
        voornaam VARCHAR(40) NULL,
        geldig_tot DATE NOT NULL)$eind");
    foreach ([
        'CREATE INDEX ws_klas_zoek ON ws_klas (code_zoek)',
        'CREATE INDEX ws_groep_klas ON ws_groep (klas_id, code_zoek)',
        'CREATE INDEX ws_object_teller ON ws_object (groep_id, teller)',
        'CREATE INDEX ws_object_klas ON ws_object (klas_id)',
        'CREATE INDEX ws_verzoek_tijd ON ws_verzoek (tijd)',
        'CREATE INDEX ws_moment_groep ON ws_moment (groep_id, tijd)',
        'CREATE INDEX ws_sessie_klas ON ws_sessie (klas_id)',
        // Schema 1 -> 2 op een bestaande database (alleen ooit op een testsite): kolommen erbij.
        'ALTER TABLE ws_klas ADD COLUMN kijk_sinds DATE NULL',
        'ALTER TABLE ws_groep ADD COLUMN wie_uur VARCHAR(400) NULL',
        'ALTER TABLE ws_groep ADD COLUMN terug_teller BIGINT NOT NULL DEFAULT 0',
        'ALTER TABLE ws_groep ADD COLUMN terug_info VARCHAR(200) NULL',
        'ALTER TABLE ws_moment ADD COLUMN wie VARCHAR(400) NULL',
        'ALTER TABLE ws_moment ADD COLUMN voor_terug TINYINT NOT NULL DEFAULT 0',
    ] as $sql) {
        try {
            $pdo->exec($sql);
        } catch (Throwable $e) {
            // bestaat al
        }
    }
    pv_zet_instelling('ws_schema', WS_SCHEMA);
}

/**
 * Transacties. Op SQLite (alleen tests) BEGIN IMMEDIATE: een gewone BEGIN leest eerst en krijgt in WAL-stand bij een
 * gelijktijdige schrijver meteen 'database is locked' in plaats van te wachten. Op MySQL de gewone transactie; daar
 * vergrendelt de eerste UPDATE op de groepsrij.
 */
function ws_tx(string $wat): void
{
    $pdo = ws_db();
    if (!ap_is_sqlite($pdo)) {
        match ($wat) {
            'begin' => $pdo->beginTransaction(),
            'commit' => $pdo->commit(),
            'rollback' => $pdo->inTransaction() ? $pdo->rollBack() : null,
        };
        return;
    }
    static $open = false;
    if ($wat === 'begin') {
        $pdo->exec('BEGIN IMMEDIATE');
        $open = true;
    } elseif ($open) {
        $pdo->exec($wat === 'commit' ? 'COMMIT' : 'ROLLBACK');
        $open = false;
    }
}

// ---------------------------------------------------------------- codes en hashes

/** Argon2id via password_hash; zonder libargon2 via libsodium (zelfde soort hash). Zelfde instelling als power-bi-lessen. */
function ws_hash(string $code): string
{
    if (defined('PASSWORD_ARGON2ID')) {
        return password_hash($code, PASSWORD_ARGON2ID, ['memory_cost' => 19456, 'time_cost' => 2, 'threads' => 1]);
    }
    return sodium_crypto_pwhash_str($code, 2, 19456 * 1024);
}

function ws_controleer_hash(string $code, string $hash): bool
{
    if (str_starts_with($hash, '$argon2id$') && !defined('PASSWORD_ARGON2ID') && function_exists('sodium_crypto_pwhash_str_verify')) {
        return sodium_crypto_pwhash_str_verify($hash, $code);
    }
    return password_verify($code, $hash);
}

/** Zoekwaarde naast de hash: HMAC met de sleutel uit de config, 16 bits. Zonder die sleutel zegt hij niets over de code. */
function ws_zoek(string $code): string
{
    return substr(hash_hmac('sha256', $code, ws_zoeksleutel()), 0, 4);
}

/** Dezelfde woordenlijst als de duocode van power-bi-lessen: hardop te zeggen, geen twee woorden die één letter verschillen. */
const WS_WOORDEN = ['TULP', 'ROOS', 'BEUK', 'LINDE', 'WILG', 'KLAVER', 'MAAN', 'STER', 'WOLK', 'BERG', 'DUIN', 'MEER', 'HAVEN',
    'MOLEN', 'SLOOT', 'KADE', 'BAAI', 'VOS', 'DAS', 'OTTER', 'VINK', 'UIL', 'ZWAAN', 'HAAS', 'EGEL', 'BEVER',
    'ZALM', 'HARING', 'PAARD', 'KOE', 'PANDA', 'LEEUW', 'ZEBRA', 'KAMEEL', 'MEREL', 'APPEL', 'KERS', 'PRUIM',
    'DADEL', 'MANGO', 'KIWI', 'NOOT', 'PEPER', 'MUNT', 'SALIE', 'DILLE', 'RIET', 'VAREN', 'BOOG', 'ANKER', 'ROER',
    'MAST', 'KOMPAS', 'KAART', 'VUUR', 'GLOED', 'SNEEUW', 'HAGEL', 'STORM', 'BRIES', 'WIND', 'REGEN', 'ZAND',
    'GRIND', 'ZILVER', 'KOPER', 'STAAL', 'PAREL', 'KORAAL', 'FLUIT', 'HOORN', 'HARP', 'GONG', 'WALS', 'POLKA',
    'SAMBA', 'RUMBA', 'BLOK', 'KUBUS', 'PRISMA', 'HOEK', 'ZAAG', 'HAMER', 'TANG', 'WIEL', 'RADAR', 'SONAR',
    'LASER', 'KNOP', 'BLAD', 'WORTEL', 'STAM', 'TAK', 'TOREN', 'BRUG', 'FAKKEL', 'BANAAN', 'MELOEN', 'DRUIF',
    'TOMAAT', 'KANO', 'SLOEP', 'VLOT', 'GITAAR', 'PIANO', 'ORGEL', 'VIOOL', 'BANJO', 'TUBA', 'BAZUIN', 'KOMEET',
    'RAKET', 'MARS', 'VENUS', 'PLUTO', 'ORKAAN', 'DONDER', 'HEUVEL', 'KLIF', 'GROT', 'OASE', 'DELTA', 'FJORD',
    'MAGMA', 'MUIS', 'RAT', 'BIZON', 'ELAND', 'HERT', 'WEZEL', 'WALRUS', 'ORKA', 'KRAAI', 'EKSTER', 'FAZANT',
    'ZWALUW', 'AREND', 'VALK', 'HAVIK', 'KOKOS', 'PERZIK', 'LIMOEN', 'PAPAJA', 'HONING', 'SIROOP', 'SUIKER',
    'GEMBER', 'TAFEL', 'STOEL', 'BANK', 'DEKEN', 'KUSSEN', 'WEKKER', 'RADIO', 'PASSER', 'PAPIER', 'ATLAS', 'GLOBE',
    'HELM', 'LAARS', 'BROEK', 'HEMD', 'TRUI'];

/** $woorden verschillende woorden en drie cijfers: TULP-ROOS-BEUK-381 (klas), TULP-ROOS-381 (groep) of vier woorden (docent, meekijker). */
function ws_nieuwe_code(int $woorden = 2): string
{
    $gekozen = [];
    while (count($gekozen) < $woorden) {
        $w = WS_WOORDEN[random_int(0, count(WS_WOORDEN) - 1)];
        if (!in_array($w, $gekozen, true)) {
            $gekozen[] = $w;
        }
    }
    return implode('-', $gekozen) . '-' . random_int(100, 999);
}

/**
 * "tulp roos 381", "Tulp-Roos381" en "TULPROOS381" worden "TULP-ROOS-381". Zonder scheidingstekens splitst de server op de
 * woordenlijst. Leeg als het er niet op lijkt. $woorden: 3 (klas), 2 (groep) of 4 (docent, meekijker).
 */
function ws_schone_code($invoer, int $woorden = 2): string
{
    if (!is_string($invoer) || strlen($invoer) > 60) {
        return '';
    }
    $s = strtoupper(trim($invoer));
    $delen = preg_split('/[\s\-.]+/', $s, -1, PREG_SPLIT_NO_EMPTY);
    if (count($delen) >= 2) {
        $laatste = array_pop($delen);
        // cijfers kunnen aan het laatste woord vastzitten: ROOS381
        if (preg_match('/^([A-Z]+)(\d{3})$/', $laatste, $m)) {
            $delen[] = $m[1];
            $laatste = $m[2];
        }
        if (preg_match('/^\d{3}$/', $laatste) && count($delen) === $woorden) {
            foreach ($delen as $d) {
                if (!in_array($d, WS_WOORDEN, true)) {
                    return '';
                }
            }
            return implode('-', $delen) . '-' . $laatste;
        }
    }
    $s = preg_replace('/[\s\-.]+/', '', $s);
    if (!preg_match('/^([A-Z]{6,36})(\d{3})$/', $s, $m)) {
        return '';
    }
    $gevonden = ws_splits_woorden($m[1], $woorden);
    return $gevonden === null ? '' : implode('-', $gevonden) . '-' . $m[2];
}

function ws_splits_woorden(string $s, int $aantal): ?array
{
    if ($aantal === 0) {
        return $s === '' ? [] : null;
    }
    foreach (WS_WOORDEN as $w) {
        if (str_starts_with($s, $w)) {
            $rest = ws_splits_woorden(substr($s, strlen($w)), $aantal - 1);
            if ($rest !== null) {
                return array_merge([$w], $rest);
            }
        }
    }
    return null;
}

/** Een naam uit een veld: spaties samengenomen, geen stuurtekens of < >, hooguit $max tekens. Leeg als ongeldig. */
function ws_schone_naam($invoer, int $max): string
{
    if (!is_string($invoer)) {
        return '';
    }
    $s = trim(preg_replace('/\s+/u', ' ', $invoer));
    if ($s === '' || mb_strlen($s, 'UTF-8') > $max || preg_match('/[\p{C}<>]/u', $s)) {
        return '';
    }
    return $s;
}

/** Id van een object of tabblad uit de browser: UUID of <variant-id>/<object-id>, alleen veilige tekens. */
function ws_schone_id($invoer, int $max = 80): string
{
    return is_string($invoer) && preg_match('/^[A-Za-z0-9_\-:\/.]{1,' . $max . '}$/', $invoer) ? $invoer : '';
}

function ws_is_uuid($invoer): bool
{
    return is_string($invoer) && preg_match('/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i', $invoer) === 1;
}

// ---------------------------------------------------------------- verzoeken

function ws_eis_eigen_herkomst(): void
{
    $herkomst = (string)($_SERVER['HTTP_ORIGIN'] ?? '');
    if ($herkomst !== '' && parse_url($herkomst, PHP_URL_HOST) !== parse_url('http://' . ($_SERVER['HTTP_HOST'] ?? ''), PHP_URL_HOST)) {
        ap_fout(403, 'Verzoek van een andere site.', 'herkomst');
    }
}

/** Begin van elk verzoek uit de app: schakelaar, herkomst, JSON, protocolversie. */
function ws_begin(int $max_bytes, bool $eis_versie = true): array
{
    ws_eis_aan();
    ws_eis_eigen_herkomst();
    $in = ap_lees_json($max_bytes);
    if ($eis_versie && ($in['v'] ?? null) !== WS_PROTOCOL) {
        ap_fout(409, 'Er is een nieuwe versie van de app. Herlaad de pagina.', 'verouderd');
    }
    return $in;
}

/** Kijkt of de rem al vol is, zonder te tellen (alleen foute pogingen tellen mee, via ap_rem). */
function ws_rem_vol(string $sleutel, int $max, int $venster): bool
{
    $st = ap_db()->prepare('SELECT venster, aantal FROM ap_rem WHERE sleutel = ?');
    $st->execute([$sleutel]);
    $rij = $st->fetch();
    return $rij && (int)$rij['venster'] === intdiv(time(), $venster) * $venster && (int)$rij['aantal'] >= $max;
}

/** Hoeveel foute pogingen er in het huidige venster zijn (voor het docentoverzicht). */
function ws_rem_stand(string $sleutel, int $venster): int
{
    $st = ap_db()->prepare('SELECT venster, aantal FROM ap_rem WHERE sleutel = ?');
    $st->execute([$sleutel]);
    $rij = $st->fetch();
    return $rij && (int)$rij['venster'] === intdiv(time(), $venster) * $venster ? (int)$rij['aantal'] : 0;
}

/**
 * Stap 1: de klas bij een klascode. Een juiste code werkt altijd: er is geen rem voor iedereen samen die vóór de controle
 * staat (Kurt, klus 1518 ronde 1). Een foute code telt mee in 'ws-klas-fout' (zicht voor de docent) en geeft 404.
 */
function ws_klas_uit_code($invoer): array
{
    $code = ws_schone_code($invoer, WS_KLAS_WOORDEN);
    $klas = null;
    if ($code !== '') {
        $st = ws_db()->prepare('SELECT * FROM ws_klas WHERE code_zoek = ?');
        $st->execute([ws_zoek($code)]);
        foreach ($st->fetchAll() as $k) {
            if (ws_controleer_hash($code, $k['code_hash'])) {
                $klas = $k;
                break;
            }
        }
    }
    if (!$klas) {
        ap_rem('ws-klas-fout', PHP_INT_MAX, 900);
        ap_fout(404, 'Deze klascode kennen we niet. Een klascode ziet eruit als TULP-ROOS-BEUK-381; het streepje mag weg.', 'onbekend', ['veld' => 'klascode']);
    }
    if ($klas['wis_na'] < ws_vandaag()) {
        ws_wis_klas((int)$klas['id']);
        ap_fout(410, 'Deze klas bestaat niet meer.', 'gewist', ['veld' => 'klascode']);
    }
    return $klas;
}

/** Stap 2: de groep binnen een klas bij een groepscode, met een eigen rem per klas. */
function ws_groep_uit_code(array $klas, $invoer): array
{
    $k = (int)$klas['id'];
    if (ws_rem_vol("ws-groep-fout-$k", WS_GROEP_FOUT_MAX, 900) || ws_rem_vol("ws-groep-dag-$k", WS_GROEP_DAG_MAX, 86400)) {
        ap_fout(429, 'Er zijn in deze klas te veel verkeerde groepscodes geprobeerd. Vraag je docent.', 'rem', ['veld' => 'groepscode']);
    }
    $code = ws_schone_code($invoer, WS_GROEP_WOORDEN);
    $groep = null;
    if ($code !== '') {
        $st = ws_db()->prepare('SELECT * FROM ws_groep WHERE klas_id = ? AND code_zoek = ?');
        $st->execute([$k, ws_zoek($code)]);
        foreach ($st->fetchAll() as $g) {
            if (ws_controleer_hash($code, $g['code_hash'])) {
                $groep = $g;
                break;
            }
        }
    }
    if (!$groep) {
        ap_rem("ws-groep-fout-$k", WS_GROEP_FOUT_MAX, 900);
        ap_rem("ws-groep-dag-$k", WS_GROEP_DAG_MAX, 86400);
        ap_fout(404, 'Deze groepscode kennen we niet in deze klas. Let op: drie cijfers aan het eind.', 'onbekend', ['veld' => 'groepscode']);
    }
    return $groep;
}

/** Een groepscode die in de klas nog niet voorkomt (zoekwaarde mag botsen, de code zelf niet). */
function ws_vrije_groepscode(int $klas_id): string
{
    for ($i = 0; $i < 30; $i++) {
        $code = ws_nieuwe_code(WS_GROEP_WOORDEN);
        $st = ws_db()->prepare('SELECT code_hash FROM ws_groep WHERE klas_id = ? AND code_zoek = ?');
        $st->execute([$klas_id, ws_zoek($code)]);
        $bezet = false;
        foreach ($st->fetchAll(PDO::FETCH_COLUMN) as $h) {
            if (ws_controleer_hash($code, $h)) {
                $bezet = true;
                break;
            }
        }
        if (!$bezet) {
            return $code;
        }
    }
    throw new RuntimeException('geen vrije groepscode');
}

// ---------------------------------------------------------------- sessies

function ws_nieuwe_sessie(int $klas_id, ?int $groep_id, string $rol, ?string $voornaam): string
{
    $token = rtrim(strtr(base64_encode(random_bytes(32)), '+/', '-_'), '=');
    ws_db()->prepare('INSERT INTO ws_sessie (token_sha256, klas_id, groep_id, rol, voornaam, geldig_tot) VALUES (?, ?, ?, ?, ?, ?)')
        ->execute([hash('sha256', $token), $klas_id, $groep_id, $rol, $voornaam, ws_vandaag(WS_SESSIE_DAGEN)]);
    return $token;
}

/**
 * De sessie uit het verzoek, met klas (en groep: teller, slot_teller). Stopt met 401 als hij niet geldt, 410 als de klas
 * gewist is, 403 bij een andere rol. Eén opzoeking; nooit Argon2. afgesloten: voorbij einde semester (alleen lezen).
 */
function ws_sessie(array $in, array $rollen): array
{
    $token = $in['sessie'] ?? null;
    if (!is_string($token) || $token === '' || strlen($token) > 100) {
        ap_fout(401, 'Log opnieuw in met je codes.', 'sessie');
    }
    $st = ws_db()->prepare('SELECT s.klas_id, s.groep_id, s.rol, s.voornaam, k.naam AS klas_naam, k.einde, k.wis_na, k.inschrijven,
            g.naam AS groep_naam, g.voornamen AS groep_voornamen, g.teller, g.slot_teller, g.terug_teller, g.terug_info
        FROM ws_sessie s JOIN ws_klas k ON k.id = s.klas_id LEFT JOIN ws_groep g ON g.id = s.groep_id
        WHERE s.token_sha256 = ? AND s.geldig_tot >= ?');
    $st->execute([hash('sha256', $token), ws_vandaag()]);
    $s = $st->fetch();
    if (!$s || ($s['rol'] === 'groep' && $s['groep_naam'] === null)) {
        ap_fout(401, 'Log opnieuw in met je codes.', 'sessie');
    }
    if ($s['wis_na'] < ws_vandaag()) {
        ws_wis_klas((int)$s['klas_id']);
        ap_fout(410, 'Deze klas bestaat niet meer.', 'gewist');
    }
    if (!in_array($s['rol'], $rollen, true)) {
        ap_fout(403, 'Dit mag je met deze code niet.', 'rol');
    }
    $s['afgesloten'] = $s['einde'] < ws_vandaag();
    $s['klas_id'] = (int)$s['klas_id'];
    $s['groep_id'] = $s['groep_id'] === null ? null : (int)$s['groep_id'];
    return $s;
}

function ws_eis_open(array $s): void
{
    if ($s['afgesloten']) {
        ap_fout(410, 'Deze klas is afgesloten. Je kunt het model nog bekijken en downloaden.', 'afgesloten');
    }
}

/** Tabblad-id uit de browser: per paginalading nieuw, alleen in het geheugen van dat tabblad. */
function ws_tab($invoer): string
{
    if (!ws_is_uuid($invoer)) {
        ap_fout(400, 'Verzoek niet te lezen.', 'verzoek');
    }
    return strtolower($invoer);
}

function ws_klas_stand(array $s): array
{
    return ['naam' => $s['klas_naam'], 'einde' => $s['einde'], 'wis_na' => $s['wis_na'], 'afgesloten' => $s['afgesloten']];
}

// ---------------------------------------------------------------- objecten en sloten

function ws_object_uit(array $r): array
{
    return ['id' => $r['id'], 'soort' => $r['soort'], 'revisie' => (int)$r['revisie'], 'teller' => (int)$r['teller'],
            'weg' => (int)$r['weg'] === 1, 'inhoud' => $r['inhoud'] === null ? null : json_decode($r['inhoud'], true)];
}

/** Lopende sloten van een groep: wie, en hoeveel seconden nog. eigen: dit tabblad. */
function ws_sloten(int $groep_id, string $tab): array
{
    $st = ws_db()->prepare('SELECT id, slot_tab, slot_naam, slot_tot FROM ws_object WHERE groep_id = ? AND slot_tab IS NOT NULL AND slot_tot >= ?');
    $st->execute([$groep_id, time()]);
    $uit = [];
    foreach ($st->fetchAll() as $r) {
        $uit[] = ['id' => $r['id'], 'naam' => $r['slot_naam'], 'eigen' => $r['slot_tab'] === $tab, 'over' => (int)$r['slot_tot'] - time()];
    }
    return $uit;
}

/** Alle objecten van een groep die er nog zijn (geen grafstenen). */
function ws_model(int $groep_id): array
{
    $st = ws_db()->prepare('SELECT * FROM ws_object WHERE groep_id = ? AND weg = 0 ORDER BY teller, id');
    $st->execute([$groep_id]);
    return array_map('ws_object_uit', $st->fetchAll());
}

/** Voegt een naam toe aan een JSON-lijst van hooguit 8 namen (voornamen van een groep, wie in een uur werkte). */
function ws_lijst_plus(?string $json, ?string $naam): string
{
    $lijst = json_decode((string)$json, true);
    $lijst = is_array($lijst) ? $lijst : [];
    if ($naam !== null && $naam !== '' && !in_array($naam, $lijst, true) && count($lijst) < 8) {
        $lijst[] = $naam;
    }
    return json_encode($lijst, JSON_UNESCAPED_UNICODE);
}

/** Het hele groepsmodel als momentopname, met wie eraan werkte. */
function ws_maak_moment(int $klas_id, int $groep_id, string $wie, bool $voor_terug = false): void
{
    $pdo = ws_db();
    $t = $pdo->prepare('SELECT teller FROM ws_groep WHERE id = ?');
    $t->execute([$groep_id]);
    $objecten = array_map(fn($o) => ['id' => $o['id'], 'soort' => $o['soort'], 'inhoud' => $o['inhoud']], ws_model($groep_id));
    $pdo->prepare('INSERT INTO ws_moment (klas_id, groep_id, teller, tijd, wie, voor_terug, inhoud) VALUES (?, ?, ?, ?, ?, ?, ?)')
        ->execute([$klas_id, $groep_id, (int)$t->fetchColumn(), time(), $wie, $voor_terug ? 1 : 0,
                   json_encode($objecten, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES)]);
    $ids = $pdo->prepare('SELECT id FROM ws_moment WHERE groep_id = ? ORDER BY tijd DESC, id DESC');
    $ids->execute([$groep_id]);
    $oud = array_slice($ids->fetchAll(PDO::FETCH_COLUMN), WS_MOMENT_MAX);
    foreach ($oud as $id) {
        $pdo->prepare('DELETE FROM ws_moment WHERE id = ?')->execute([$id]);
    }
}

/**
 * Na een geslaagde opslag: de naam komt bij wie dit uur werkte, en hooguit eens per uur een momentopname (hooguit 48 per
 * groep) met die namen. Buiten de transactie: mislukt het, dan is er niets kwijt.
 */
function ws_misschien_moment(int $klas_id, int $groep_id, ?string $naam = null): void
{
    $pdo = ws_db();
    $g = $pdo->prepare('SELECT wie_uur FROM ws_groep WHERE id = ?');
    $g->execute([$groep_id]);
    $wie = ws_lijst_plus($g->fetchColumn() ?: null, $naam);
    $st = $pdo->prepare('SELECT MAX(tijd) FROM ws_moment WHERE groep_id = ?');
    $st->execute([$groep_id]);
    if (time() - (int)$st->fetchColumn() < WS_MOMENT_SEC) {
        $pdo->prepare('UPDATE ws_groep SET wie_uur = ? WHERE id = ?')->execute([$wie, $groep_id]);
        return;
    }
    ws_maak_moment($klas_id, $groep_id, $wie);
    $pdo->prepare('UPDATE ws_groep SET wie_uur = NULL WHERE id = ?')->execute([$groep_id]);
}

// ---------------------------------------------------------------- opruimen en wissen

/** Wist een klas en alles wat eraan hangt, ook de remtellers van die klas. Geeft het aantal groepen. */
function ws_wis_klas(int $klas_id): int
{
    $pdo = ws_db();
    $st = $pdo->prepare('SELECT COUNT(*) FROM ws_groep WHERE klas_id = ?');
    $st->execute([$klas_id]);
    $groepen = (int)$st->fetchColumn();
    ws_tx('begin');
    foreach (WS_TABELLEN as $t) {
        $pdo->prepare("DELETE FROM $t WHERE klas_id = ?")->execute([$klas_id]);
    }
    $pdo->prepare('DELETE FROM ws_klas WHERE id = ?')->execute([$klas_id]);
    $pdo->prepare('DELETE FROM ap_rem WHERE sleutel IN (?, ?)')->execute(["ws-groep-fout-$klas_id", "ws-groep-dag-$klas_id"]);
    ws_tx('commit');
    return $groepen;
}

/**
 * Wist klassen voorbij hun wisdatum, verlopen sessies en verzoek-ids ouder dan een dag. Bij verkeer hooguit eens per uur;
 * de geplande taak (opruimen.php) en beheer draaien hem altijd.
 */
function ws_opruimen(bool $altijd = false): array
{
    $uit = ['klassen' => 0, 'groepen' => 0, 'sessies' => 0, 'verzoeken' => 0];
    $laatst = (int)(pv_instelling('ws_opgeruimd') ?? 0);
    if (!$altijd && time() - $laatst < 3600) {
        return $uit;
    }
    pv_zet_instelling('ws_opgeruimd', (string)time());
    $pdo = ws_db();
    $st = $pdo->prepare('SELECT id FROM ws_klas WHERE wis_na < ?');
    $st->execute([ws_vandaag()]);
    foreach ($st->fetchAll(PDO::FETCH_COLUMN) as $id) {
        $uit['groepen'] += ws_wis_klas((int)$id);
        $uit['klassen']++;
    }
    $st = $pdo->prepare('DELETE FROM ws_sessie WHERE geldig_tot < ?');
    $st->execute([ws_vandaag()]);
    $uit['sessies'] = $st->rowCount();
    $st = $pdo->prepare('DELETE FROM ws_verzoek WHERE tijd < ?');
    $st->execute([time() - 86400]);
    $uit['verzoeken'] = $st->rowCount();
    return $uit;
}

/**
 * Overzicht van een klas voor docent, meekijker en beheer. Geen codes, geen modelinhoud. Per groep: wie, laatste dag
 * van activiteit, hoeveel mensen nu iets bewerken (lopende sloten), varianten en de laatste simulatie.
 */
function ws_klas_overzicht(int $klas_id): array
{
    $pdo = ws_db();
    $k = $pdo->prepare('SELECT * FROM ws_klas WHERE id = ?');
    $k->execute([$klas_id]);
    $klas = $k->fetch();
    $g = $pdo->prepare("SELECT g.id, g.naam, g.voornamen, g.laatst, g.gemaakt,
            (SELECT COUNT(*) FROM ws_object o WHERE o.groep_id = g.id AND o.weg = 0 AND o.soort = 'variant') AS varianten,
            (SELECT COUNT(DISTINCT o.slot_naam) FROM ws_object o WHERE o.groep_id = g.id AND o.slot_tab IS NOT NULL AND o.slot_tot >= ?) AS bezig
        FROM ws_groep g WHERE g.klas_id = ? ORDER BY g.naam, g.id");
    $g->execute([time(), $klas_id]);
    // SQLite geeft tekst terug, MariaDB een JSON-waarde met aanhalingstekens: daar JSON_UNQUOTE eromheen.
    $naam_sql = ap_is_sqlite($pdo) ? "JSON_EXTRACT(inhoud, '$.naam')" : "JSON_UNQUOTE(JSON_EXTRACT(inhoud, '$.naam'))";
    $sim = $pdo->prepare("SELECT $naam_sql AS naam, JSON_EXTRACT(inhoud, '$.tijd') AS tijd
        FROM ws_object WHERE groep_id = ? AND soort = 'uitkomst' AND weg = 0 ORDER BY teller DESC LIMIT 1");
    $groepen = [];
    foreach ($g->fetchAll() as $r) {
        $sim->execute([(int)$r['id']]);
        $s = $sim->fetch();
        $groepen[] = ['id' => (int)$r['id'], 'naam' => $r['naam'], 'voornamen' => json_decode($r['voornamen'], true) ?: [],
            'laatst_actief' => $r['laatst'] ?? $r['gemaakt'], 'bezig' => (int)$r['bezig'], 'varianten' => (int)$r['varianten'],
            'laatste_simulatie' => $s && $s['tijd'] !== null ? ['variant' => (string)$s['naam'], 'tijd' => date('Y-m-d H:i', intdiv((int)$s['tijd'], 1000))] : null];
    }
    $cron = (int)(pv_instelling('ws_cron_laatst') ?? 0);
    return [
        'klas' => ['id' => (int)$klas['id'], 'naam' => $klas['naam'], 'einde' => $klas['einde'], 'wis_na' => $klas['wis_na'],
                   'afgesloten' => $klas['einde'] < ws_vandaag(), 'inschrijven' => (int)$klas['inschrijven'] === 1,
                   'meekijkcode' => $klas['kijk_hash'] !== null, 'meekijk_sinds' => $klas['kijk_hash'] !== null ? $klas['kijk_sinds'] : null],
        'groepen' => $groepen,
        'foute_pogingen_vandaag' => ws_rem_stand("ws-groep-dag-$klas_id", 86400),
        'foute_klascodes_kwartier' => ws_rem_stand('ws-klas-fout', 900),
        'foute_docentcodes_kwartier' => ws_rem_stand('ws-docent-fout', 900),
        'inloggen_dicht' => ws_rem_vol("ws-groep-fout-$klas_id", WS_GROEP_FOUT_MAX, 900) || ws_rem_vol("ws-groep-dag-$klas_id", WS_GROEP_DAG_MAX, 86400),
        'laatste_wisronde' => $cron ? date('Y-m-d H:i', $cron) : null,
        'nu' => date('Y-m-d H:i'),
    ];
}

/** Het model van één groep voor docent, meekijker en download. */
function ws_groep_export(int $klas_id, int $groep_id): ?array
{
    $st = ws_db()->prepare('SELECT id, naam, voornamen FROM ws_groep WHERE id = ? AND klas_id = ?');
    $st->execute([$groep_id, $klas_id]);
    $g = $st->fetch();
    if (!$g) {
        return null;
    }
    return ['groep' => ['id' => (int)$g['id'], 'naam' => $g['naam'], 'voornamen' => json_decode($g['voornamen'], true)],
            'objecten' => ws_model($groep_id)];
}
