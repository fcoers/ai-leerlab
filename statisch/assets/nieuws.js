/* Filter op /nieuws/ (klus 1633). Alle berichten en trends staan in de HTML; dit script toont de knoppen en
   verbergt wat niet bij het gekozen vakgebied hoort. Zonder JavaScript zie je alles en geen knoppen.
   Eén vakgebied tegelijk, voor nieuws en trends. ?vak=<naam> in het adres kiest bij het openen; een onbekende
   naam toont alles. Verbergen gaat met een rustige fade van 200 ms, bij minder beweging direct. */
(function () {
  var wortel = document.querySelector('[data-nieuws]');
  if (!wortel) return;
  var groep = wortel.querySelector('.nw-knoppen');
  if (!groep) return;
  var knoppen = groep.querySelectorAll('button[data-vak]');
  var dingen = wortel.querySelectorAll('.nw-item, .tr');
  var dagen = wortel.querySelectorAll('[data-dag]');
  var leeg = wortel.querySelector('.nw-leeg');
  var eerder = wortel.querySelector('.nw-eerder');
  var trGeen = wortel.querySelector('.tr-geen');
  var stil = window.matchMedia('(prefers-reduced-motion: reduce)');
  var bekend = {};
  knoppen.forEach(function (k) { bekend[k.getAttribute('data-vak')] = true; });
  var timer = null;

  function zet(vak) {
    knoppen.forEach(function (k) { k.setAttribute('aria-pressed', k.getAttribute('data-vak') === vak ? 'true' : 'false'); });
    dingen.forEach(function (el) { el.hidden = !(vak === '' || el.getAttribute('data-vak') === vak); });
    dagen.forEach(function (d) { d.hidden = !d.querySelector('.nw-item:not([hidden])'); });
    var recent = false;
    dagen.forEach(function (d) { if (!d.hidden && !(eerder && eerder.contains(d))) recent = true; });
    if (leeg) leeg.hidden = recent;
    if (eerder) {
      var n = eerder.querySelectorAll('.nw-item:not([hidden])').length;
      eerder.hidden = n === 0;
      var tel = eerder.querySelector('summary small');
      if (tel) tel.textContent = n;
    }
    if (trGeen) trGeen.hidden = !!wortel.querySelector('.tr:not([hidden])');
  }

  function kies(vak, rustig) {
    if (!bekend[vak]) vak = '';
    if (timer) { clearTimeout(timer); timer = null; }
    if (!rustig || stil.matches) {
      zet(vak);
      dingen.forEach(function (el) { el.classList.remove('weg'); });
      return;
    }
    dingen.forEach(function (el) { el.classList.add('weg'); });
    timer = setTimeout(function () {
      timer = null;
      zet(vak);
      requestAnimationFrame(function () {
        requestAnimationFrame(function () { dingen.forEach(function (el) { el.classList.remove('weg'); }); });
      });
    }, 200);
  }

  function adres(vak) {
    if (!window.history || !history.replaceState) return;
    var u = new URL(window.location.href);
    if (vak) u.searchParams.set('vak', vak); else u.searchParams.delete('vak');
    history.replaceState(null, '', u.pathname + u.search + u.hash);
  }

  // Op mobiel is de rij knoppen één regel die horizontaal scrolt: haal de gekozen knop helemaal in beeld.
  // Rustig glijden (de browser remt aan begin en eind af), bij minder beweging direct.
  function inBeeld(k, rustig) {
    if (groep.scrollWidth <= groep.clientWidth) return;
    var pad = parseFloat(getComputedStyle(groep).paddingLeft) || 0;
    var links = k.offsetLeft - groep.offsetLeft;
    var doel = null;
    if (links - pad < groep.scrollLeft) doel = links - pad;
    else if (links + k.offsetWidth + pad > groep.scrollLeft + groep.clientWidth) doel = links + k.offsetWidth + pad - groep.clientWidth;
    if (doel === null) return;
    groep.scrollTo({ left: Math.max(0, doel), behavior: rustig && !stil.matches ? 'smooth' : 'auto' });
  }

  groep.hidden = false;
  var start = '';
  try { start = new URL(window.location.href).searchParams.get('vak') || ''; } catch (e) { start = ''; }
  if (start && bekend[start]) {
    kies(start, false);
    var gekozen = groep.querySelector('button[aria-pressed="true"]');
    if (gekozen) inBeeld(gekozen, false);
  }

  groep.addEventListener('click', function (e) {
    var k = e.target.closest('button[data-vak]');
    if (!k) return;
    var vak = k.getAttribute('data-vak');
    kies(vak, true);
    adres(vak);
    inBeeld(k, true);
  });

  // "Hoort bij de trend": staat die trend verborgen door het filter, dan eerst alles weer tonen.
  wortel.addEventListener('click', function (e) {
    var a = e.target.closest('a.nw-trend, a.naar-trends');
    if (!a) return;
    var doel = document.getElementById(a.getAttribute('href').slice(1));
    if (doel && doel.hidden) { kies('', false); adres(''); }
  });
})();
