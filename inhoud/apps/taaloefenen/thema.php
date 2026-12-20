<?php
/**
 * Eén thema: stand, soorten, overhoren, kaartjes, toetsronde en de lastige items.
 * Openbaar: /apps/taaloefenen/<taal>/<slug>/   Privé: /apps/taaloefenen/t/<code>/ (altijd noindex, geen canonical).
 * De .htaccess zet de mooie adressen om naar thema.php?taal=&slug= of thema.php?code=.
 */
define('TAALOEFENEN', true);
require __DIR__ . '/lib/kern.php';
require __DIR__ . '/lib/pagina.php';

$code = is_string($_GET['code'] ?? null) ? $_GET['code'] : null;
$taal = is_string($_GET['taal'] ?? null) ? $_GET['taal'] : '';
$slug = is_string($_GET['slug'] ?? null) ? $_GET['slug'] : '';

$t = null;
try {
    if ($code !== null) {
        $t = to_thema_op_code($code);
    } elseif (to_is_vak($taal) && preg_match('/^[a-z0-9-]{1,90}$/', $slug)) {
        if ($taal === 'scheikunde') {
            to_sk_zaai();   // klus 1430: het vaste thema staat er bij het eerste bezoek
        }
        $t = to_thema_op_slug($taal, $slug);
    }
} catch (Throwable $e) {
    error_log('taaloefenen: ' . $e->getMessage());
}

// Een rij van een vak dat uit staat (of dat deze code niet kent) bestaat voor de bezoeker niet.
if ($t && !to_is_vak($t['taal'])) {
    $t = null;
}
if (!$t) {
    http_response_code(404);
    to_kop(['titel' => 'Thema niet gevonden · AI-leerlab', 'omschrijving' => TO_OMSCHRIJVING, 'pad' => '/apps/taaloefenen/',
            'indexeren' => false, 'prive' => true, 'klasse' => 'to-niet', 'data' => ['scherm' => 'niet']]);
    ?>
    <a class="to-terug" href="/apps/taaloefenen/">Taaloefenen</a>
    <h1>Dit thema bestaat niet (meer)</h1>
    <p class="lede"><?= $code !== null
        ? 'Deze link werkt niet. Misschien is er een nieuwe link; vraag je docent erom.'
        : 'Misschien heeft het thema een andere naam gekregen. Op de start staan alle thema\'s.' ?></p>
    <p><a class="knop knop-primair" href="/apps/taaloefenen/">Naar de start</a></p>
<?php
    to_voet();
    exit;
}

$T = to_vakken()[$t['taal']];
$vak = !isset(TO_TALEN[$t['taal']]);   // scheikunde (klus 1430): geen stem, geen lang, eigen titel en description
$prive = $t['zichtbaarheid'] === 'prive';
$a = to_aantallen($t);
$soorten = [['woord', 'Woorden', $a['woord'] ?? 0], ['zin', 'Zinnen', $a['zin'] ?? 0],
            ['vervoeging', 'Vervoegen', ($a['vervoeging-zin'] ?? 0) + ($a['vervoeging-kort'] ?? 0)]];
$soorten = array_values(array_filter($soorten, fn($s) => $s[2] > 0));
$omschrijving = $vak
    ? 'Oefen de ' . mb_strtolower($t['naam']) . ' voor scheikunde: van naam naar symbool en terug, met de Latijnse namen erbij. Je typt het antwoord, de app kijkt na en laat terugkomen wat je nog lastig vindt.'
    : 'Oefen de woorden, zinnen en werkwoorden van ' . $t['naam'] . ' in het ' . $T['naam'] .
      '. Je typt het antwoord, de app kijkt na en laat terugkomen wat je nog lastig vindt.';
$titel = $vak ? $t['naam'] . ' oefenen en overhoren' : $t['naam'] . ', ' . $T['naam'] . ' oefenen';
$pad = to_pad($t);
// Legenda bij de kleur van het lidwoord (klus 771): alleen Duits, alleen als er een woord met een genus in zit.
// Zelfde toets als genusKlasse() in taaloefenen.js: genus uit de data, en het antwoord begint met het lidwoord dat
// daarbij hoort (m der, v die, o das, meervoud die). Alleen dan krijgt een woord kleur.
$genus = $t['taal'] === 'duits' && (bool)array_filter(to_inhoud($t)['items'], function ($it) {
    if (!is_array($it) || ($it['soort'] ?? '') !== 'woord' || !is_string($it['geslacht'] ?? null)
        || !is_string($it['antwoord'] ?? null)) {
        return false;
    }
    $delen = explode(' ', $it['geslacht']);
    $g = in_array('mv', $delen, true) ? 'mv' : $delen[0];
    $lw = ['m' => 'der', 'v' => 'die', 'o' => 'das', 'mv' => 'die'][$g] ?? null;
    $a = mb_strtolower(trim($it['antwoord']));
    return $lw !== null && str_starts_with($a, $lw . ' ') && mb_strlen($a) > strlen($lw) + 1;
});

// Opmerking van de docent onder de titel (klus 952). "Grammatica · <onderdeel>" erin wordt een link naar die uitleg.
$opmerking = '';
$o_tekst = to_inhoud($t)['opmerking'] ?? '';
if (is_string($o_tekst) && $o_tekst !== '') {
    $opmerking = to_esc($o_tekst);
    if (preg_match('/Grammatica · ([^.]+)/u', $o_tekst, $m)) {
        try {
            foreach ((to_grammatica($t['taal']) ?? ['onderdelen' => []])['onderdelen'] as $gd) {
                if (mb_stripos($gd['titel'], trim($m[1])) === 0) {
                    $opmerking = str_replace(to_esc($m[0]), '<a href="' . to_esc(to_grammatica_pad($t['taal'], $gd['slug'])) . '">' .
                        to_esc($m[0]) . '</a>', $opmerking);
                    break;
                }
            }
        } catch (Throwable $e) {
            error_log('taaloefenen: ' . $e->getMessage());
        }
    }
}

// Groepjes van 10 woorden (klus 2028): alleen Frans, en alleen als het thema losse woorden heeft.
$groepjes = $t['taal'] === 'frans' ? to_groepjes($t) : [];

to_kop(['titel' => $titel . ' · AI-leerlab', 'omschrijving' => $omschrijving,
        'pad' => $pad, 'indexeren' => !$prive, 'prive' => $prive,
        'schema' => $prive ? null : to_schema($titel, $omschrijving, $pad),
        'klasse' => 'to-themapagina',
        'data' => ['scherm' => 'thema', 'taal' => $t['taal'], 'thema' => $t['uid'], 'code' => $prive ? $t['code'] : '',
                   'naam' => $t['naam']]]);
?>
    <a class="to-terug" href="/apps/taaloefenen/?taal=<?= to_esc($t['taal']) ?>">Taaloefenen</a>
    <p class="label"><span><?= to_esc($T['naam']) ?><?= (!empty($t['hoofdstuk']) && to_naam_in_hoofdstuk($t) === $t['naam']) ? ' · <span lang="' . $T['lang'] . '">' . to_esc($t['hoofdstuk']) . '</span>' : '' ?><?= $prive ? ' · via een link' : '' ?></span></p>
    <h1><?= to_esc($t['naam']) ?></h1>
<?php if ($opmerking !== ''): ?>
    <p class="lede to-opmerking"><?= $opmerking ?></p>
<?php endif; ?>

    <div class="to-stand" data-stand>
      <p class="to-getal"><span data-ken>&nbsp;</span> <span class="to-van" data-van><?= to_esc(to_aantal_tekst($t)) ?></span></p>
<?php if (!$groepjes): ?>
      <p data-stand-tekst>Je kent een item als het vier keer op rij goed ging, met dagen ertussen.</p>
<?php endif; ?>
    </div>

<?php if ($groepjes): ?>
    <section aria-labelledby="kop-groepjes">
      <h2 id="kop-groepjes"><?= count($groepjes) > 1 ? 'Per 10 woorden' : 'De woorden' ?></h2>
      <p data-groep-uitleg>Eerst de kaartjes, daarna overhoort de app je dezelfde woorden.</p>
      <ol class="to-groepjes">
<?php foreach ($groepjes as [$van, $tot, $ids]): $naam = count($groepjes) > 1 ? "Woord $van t/m $tot" : ($tot > 1 ? "Alle $tot woorden" : "1 woord"); ?>
        <li class="to-kaart to-groepje" data-groepje="<?= to_esc(json_encode($ids)) ?>" data-naam="<?= to_esc($naam) ?>">
          <h3><?= to_esc($naam) ?></h3>
          <p class="to-regel" data-groep-regel><?= count($ids) ?> woorden</p>
          <div class="to-groep-knoppen">
            <button type="button" class="knop knop-secundair" data-groep-start="kaartjes">Kaartjes<span class="to-sr">, <?= to_esc($naam) ?></span></button>
            <button type="button" class="knop knop-secundair" data-groep-start="overhoren">Overhoren<span class="to-sr">, <?= to_esc($naam) ?></span></button>
          </div>
        </li>
<?php endforeach; ?>
      </ol>
    </section>

    <h2>Alles tegelijk</h2>
    <p data-stand-tekst>Je kent een item als het vier keer op rij goed ging, met dagen ertussen.</p>
<?php endif; ?>
<?php if (count($soorten) > 1): ?>
<?php if (!$groepjes): ?>
    <h2>Wat oefen je</h2>
<?php endif; ?>
    <div class="to-soorten" role="group" aria-label="Soorten">
<?php foreach ($soorten as [$s, $label, $n]): ?>
      <button type="button" class="to-soort" data-soort="<?= $s ?>" aria-pressed="true"><span class="v" aria-hidden="true"></span><?= $label ?> <small><?= $n ?></small></button>
<?php endforeach; ?>
    </div>
<?php endif; ?>
<?php if ($genus): ?>
    <p class="to-genus">Kleur bij het lidwoord: <span lang="de"><b class="to-g-der">der</b> · <b class="to-g-die">die</b> · <b class="to-g-das">das</b> ·</span> <span class="to-heel"><b class="to-g-mv" lang="de">die</b> (meervoud)</span></p>
<?php endif; ?>

<?php if (!$vak): ?>
    <p class="to-geen-stem" data-geen-stem hidden><?= to_esc(sprintf(TO_GEEN_STEM, $t['taal'] === 'duits' ? 'Duitse' : 'Franse')) ?></p>
<?php endif; ?>

    <div class="to-stapel">
      <button type="button" class="knop <?= $groepjes ? 'knop-secundair' : 'knop-primair' ?>" data-start="overhoren">Overhoor wat klaarstaat <span data-klaar-aantal></span></button>
      <button type="button" class="knop knop-secundair" data-start="kaartjes">Oefen met kaartjes</button>
      <button type="button" class="knop knop-secundair to-twee" data-start="toets">Overhoor het hele thema<span class="sub">Voor een toets. Telt niet mee voor je bakjes.</span></button>
    </div>

    <section class="to-lastig-blok" aria-labelledby="kop-lastig" data-lastig-blok hidden>
      <h2 id="kop-lastig">Lastig in dit thema</h2>
      <ul class="to-lastig" data-lastig></ul>
    </section>

<?php if ($prive): ?>
    <p class="to-voetnoot">Dit thema open je alleen met deze link. Je browser onthoudt het, dus het staat daarna ook op je start. Je voortgang staat alleen op dit apparaat.</p>
<?php else: ?>
    <p class="to-voetnoot">Je voortgang staat alleen op dit apparaat, in deze browser. Er gaat niets over jou naar de site.</p>
<?php endif; ?>
<?php
to_voet();
