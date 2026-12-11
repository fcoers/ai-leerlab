/* Vacatures /vacatures/ (klus 1634, mockup van Bram). Alle vacatures staan in de HTML; dit script doet twee dingen.
   1. Leeftijd van de lijst: uit data-gemaakt (de dag van de export) telt het de werkdagen tot vandaag. Meer dan
      data-oud werkdagen: de melding "niet bijgewerkt" boven de lijst. Meer dan data-weg: de lijst en het filter gaan
      weg en er staat dat de vacatures tijdelijk niet beschikbaar zijn. Zonder JavaScript blijft de lijst staan, met
      de datum erboven.
   2. Filter: soort, sector (één keuze per groep) en plaats (begint met wat je typt). Verbergen en tonen gaat met een
      rustige fade van 200 ms, bij minder beweging direct. Zonder JavaScript geen filter en zie je alles. */
(function () {
  var wortel = document.querySelector('[data-vacatures]');
  if (!wortel) return;

  // ---- 1. Leeftijd
  function werkdagen(van, tot) {
    var n = 0, x = new Date(van.getTime());
    while (x < tot) { x.setDate(x.getDate() + 1); if (x <= tot && x.getDay() !== 0 && x.getDay() !== 6) n++; }
    return n;
  }
  var p = (wortel.getAttribute('data-gemaakt') || '').split('-');
  if (p.length === 3) {
    var gemaakt = new Date(+p[0], +p[1] - 1, +p[2]);
    var nu = new Date(); nu = new Date(nu.getFullYear(), nu.getMonth(), nu.getDate());
    var oud = werkdagen(gemaakt, nu);
    var mOud = document.querySelector('.vc-oud'), mWeg = document.querySelector('.vc-weg');
    if (oud > +wortel.getAttribute('data-weg')) {
      if (mOud) mOud.hidden = true;
      if (mWeg) mWeg.hidden = false;
      wortel.hidden = true;
      return;
    }
    if (mOud) mOud.hidden = !(oud > +wortel.getAttribute('data-oud'));
  }

  // ---- 2. Filter
  var form = wortel.querySelector('.vc-filter');
  if (!form) return;   // lege lijst: niets te filteren
  var items = Array.prototype.slice.call(wortel.querySelectorAll('.vc-item'));
  var veld = document.getElementById('plaats');
  var wis = wortel.querySelector('.vc-wis');
  var telling = wortel.querySelector('.telling');
  var wisalles = wortel.querySelector('.vc-wisalles');
  var noot = wortel.querySelector('.vc-noot');
  var stand = wortel.querySelector('.vc-stand');
  var kolommen = wortel.querySelector('.vc-kolommen');
  var leeg = wortel.querySelector('.vc-leeg');
  var leegTekst = wortel.querySelector('.vc-leeg-tekst');
  var stil = window.matchMedia('(prefers-reduced-motion: reduce)');

  var NAAM = { stage: ['stage', 'stages'], afstuderen: ['afstudeeropdracht', 'afstudeeropdrachten'],
               werk: ['baan', 'banen'], '': ['vacature', 'vacatures'] };
  var keuze = { soort: '', sector: '', plaats: '' };
  var label = { soort: {}, sector: {} };
  form.querySelectorAll('[data-groep] .fp').forEach(function (b) {
    var g = b.parentNode.getAttribute('data-groep');
    label[g][b.getAttribute('data-waarde')] = b.firstChild.nodeValue.trim();
  });

  function past(li, k) {
    return (!k.soort || li.getAttribute('data-soort') === k.soort) &&
           (!k.sector || li.getAttribute('data-sector') === k.sector) &&
           (!k.plaats || li.getAttribute('data-plaats').indexOf(k.plaats.toLowerCase()) === 0);
  }

  function zetZichtbaar(li, moet, rustig) {
    if (!rustig || stil.matches) { li.hidden = !moet; li.classList.remove('weg'); return; }
    if (moet && li.hidden) {
      li.classList.add('weg'); li.hidden = false;
      requestAnimationFrame(function () { requestAnimationFrame(function () { li.classList.remove('weg'); }); });
    } else if (!moet && !li.hidden) {
      li.classList.add('weg');
      setTimeout(function () { if (!past(li, keuze)) li.hidden = true; li.classList.remove('weg'); }, 200);
    }
  }

  function lijstNl(delen) {
    return delen.length < 2 ? delen.join('') : delen.slice(0, -1).join(', ') + ' en ' + delen[delen.length - 1];
  }

  function toon(rustig) {
    var n = 0;
    items.forEach(function (li) { var m = past(li, keuze); if (m) n++; zetZichtbaar(li, m, rustig); });
    // Wijzen alle treffers naar één plaats, dan die naam voluit ("zwol" wordt Zwolle); anders wat je typte.
    var plaats = veld.value.trim();
    if (keuze.plaats) {
      var namen = {};
      items.forEach(function (li) { if (past(li, keuze)) namen[li.querySelector('.vc-plaats').textContent.trim()] = 1; });
      var lijst = Object.keys(namen);
      if (lijst.length === 1) plaats = lijst[0];
    }
    var zin = n + ' ' + NAAM[keuze.soort][n === 1 ? 0 : 1] +
      (keuze.sector ? ' in ' + label.sector[keuze.sector].toLowerCase() : '') +
      (keuze.plaats ? ' in ' + plaats : '') + (n > 1 ? ', het nieuwste eerst' : '');
    telling.textContent = zin;
    var filterAan = keuze.soort || keuze.sector || keuze.plaats;
    wisalles.hidden = !filterAan || n === 0;
    // Onbekende soort: alleen melden als er zulke vacatures zijn die verder wel zouden passen.
    var onb = keuze.soort ? items.filter(function (li) {
      return !li.getAttribute('data-soort') && past(li, { soort: '', sector: keuze.sector, plaats: keuze.plaats });
    }).length : 0;
    noot.hidden = !onb || n === 0;
    noot.textContent = onb === 1 ? 'Bij 1 vacature noemt de werkgever de soort niet. Die staat onder Alles.'
      : 'Bij ' + onb + ' vacatures noemt de werkgever de soort niet. Die staan onder Alles.';
    leeg.hidden = n > 0;
    kolommen.hidden = n === 0;
    stand.hidden = n === 0;
    if (n === 0) {
      var delen = [];
      if (keuze.soort) delen.push(label.soort[keuze.soort].toLowerCase());
      if (keuze.sector) delen.push(label.sector[keuze.sector].toLowerCase());
      if (keuze.plaats) delen.push(plaats);
      leegTekst.textContent = 'Je zocht op ' + lijstNl(delen) + '. Probeer een plaats in de buurt of kies Alles bij ' +
        'soort of sector. Er komen elke werkdag vacatures bij.';
    }
  }

  function kies(groep, waarde) {
    keuze[groep] = waarde;
    form.querySelectorAll('[data-groep="' + groep + '"] .fp').forEach(function (b) {
      b.setAttribute('aria-pressed', b.getAttribute('data-waarde') === waarde ? 'true' : 'false');
    });
  }

  // Op een telefoon is elke rij pillen één regel die horizontaal scrolt: haal de gekozen pil helemaal in beeld.
  function inBeeld(rij, k) {
    if (rij.scrollWidth <= rij.clientWidth) return;
    var pad = parseFloat(getComputedStyle(rij).paddingLeft) || 0;
    var links = k.offsetLeft - rij.offsetLeft, doel = null;
    if (links - pad < rij.scrollLeft) doel = links - pad;
    else if (links + k.offsetWidth + pad > rij.scrollLeft + rij.clientWidth) doel = links + k.offsetWidth + pad - rij.clientWidth;
    if (doel !== null) rij.scrollTo({ left: Math.max(0, doel), behavior: stil.matches ? 'auto' : 'smooth' });
  }

  form.querySelectorAll('[data-groep]').forEach(function (g) {
    g.addEventListener('click', function (e) {
      var b = e.target.closest('.fp');
      if (!b) return;
      kies(g.getAttribute('data-groep'), b.getAttribute('data-waarde'));
      toon(true);
      inBeeld(g, b);
    });
  });
  form.addEventListener('submit', function (e) { e.preventDefault(); });
  veld.addEventListener('input', function () { keuze.plaats = veld.value.trim(); wis.hidden = !veld.value; toon(true); });
  wis.addEventListener('click', function () { veld.value = ''; keuze.plaats = ''; wis.hidden = true; veld.focus(); toon(true); });
  function wisAlles(focus) {
    kies('soort', ''); kies('sector', ''); veld.value = ''; keuze.plaats = ''; wis.hidden = true; toon(true);
    // De knop verdwijnt; het toetsenbord gaat verder bij de eerste pil.
    var eerste = form.querySelector('.fp'); if (focus && eerste) eerste.focus();
  }
  wisalles.addEventListener('click', function () { wisAlles(true); });
  wortel.querySelector('.vc-wisalles-groot').addEventListener('click', function () { wisAlles(true); });

  form.hidden = false;
  toon(false);
})();
