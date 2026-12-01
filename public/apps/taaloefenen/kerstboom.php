<?php
/**
 * De december-challenge (klus 1343, ontwerp Bram, keuzeregel Dide): de boom met de kalender, en met ?dag=JJJJ-MM-DD
 * één dag (woorden of grammatica) met kaartjes, overhoren en het moment in de boom.
 * Alles staat alleen in de browser (localStorage); deze pagina is het kader, challenge.js en taaloefenen.js vullen hem.
 * De grammatica gaat als gegevensblok mee, voor de werkwoorden van de grammaticadag en de link naar de uitleg.
 * Persoonlijk en zonder eigen inhoud, dus altijd noindex en geen canonical. Met TO_CHALLENGE op false: 404.
 */
define('TAALOEFENEN', true);
require __DIR__ . '/lib/kern.php';
require __DIR__ . '/lib/pagina.php';

if (!TO_CHALLENGE) {
    http_response_code(404);
    header('Content-Type: text/plain; charset=utf-8');
    header('X-Robots-Tag: noindex, nofollow');
    echo "Deze pagina bestaat niet.\n";
    exit;
}

$gram = [];
try {
    foreach (array_keys(TO_TALEN) as $taal) {
        $g = to_grammatica($taal);
        if (!$g) {
            continue;
        }
        foreach ($g['onderdelen'] as $o) {
            $rijtjes = [];
            foreach (($o['rijtjes'] ?? []) as $r) {
                if (isset($r['werkwoord'], $r['tijd'], $r['vormen']) && is_array($r['vormen'])) {
                    $rijtjes[] = ['werkwoord' => (string)$r['werkwoord'], 'tijd' => (string)$r['tijd'], 'vormen' => $r['vormen']];
                }
            }
            $gram[$taal][] = ['titel' => (string)($o['titel'] ?? ''), 'pad' => to_grammatica_pad($taal, (string)$o['slug']),
                              'hoort_bij' => array_values(array_filter((array)($o['hoort_bij'] ?? []), 'is_string')),
                              'rijtjes' => $rijtjes];
        }
    }
} catch (Throwable $e) {
    error_log('taaloefenen: ' . $e->getMessage());   // zonder database: de boom werkt, alleen zonder grammatica
}

to_kop(['titel' => 'Je kerstboom · Taaloefenen · AI-leerlab', 'omschrijving' => TO_OMSCHRIJVING, 'pad' => '/apps/taaloefenen/kerstboom/',
        'indexeren' => false, 'prive' => true, 'klasse' => 'to-kerst', 'data' => ['scherm' => 'kerstboom']]);
?>
    <a class="to-terug" href="/apps/taaloefenen/" data-kerst-terug>Taaloefenen</a>
    <div data-kerst>
      <p class="label">December</p>
      <h1>Je kerstboom</h1>
    </div>
    <p class="to-voetnoot" data-kerst-voet>Je kerstboom staat alleen op dit apparaat, in deze browser.</p>
    <script type="application/json" data-gram><?= json_encode($gram, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_HEX_TAG | JSON_HEX_AMP) ?></script>
<?php
to_voet();
