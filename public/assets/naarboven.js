/* Naar boven (klus 1633, wens Frits): een ronde knop rechtsonder op de lange nieuwspagina's.
   De knop staat in een plakkend anker aan het eind van <main>: tijdens het lezen zweeft hij rechtsonder, aan het
   eind blijft hij boven de voet staan en ligt hij nooit over de links daar. Hij verschijnt pas na ruim een scherm
   scrollen en gaat rustig in en uit (fris.css, .naar-boven). Zolang de melding over statistieken in beeld is,
   blijft hij weg, zodat hij niet over die knoppen ligt. Scrollen naar boven gaat vloeiend, bij minder beweging
   in één keer. Zonder JavaScript geen knop: de pagina werkt dan gewoon met scrollen. */
(function () {
  var main = document.getElementById('inhoud');
  if (!main || !document.querySelector) return;
  var stil = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };

  var anker = document.createElement('div');
  anker.className = 'nb-anker';
  anker.innerHTML = '<button class="naar-boven" type="button" aria-label="Naar boven" tabindex="-1" aria-hidden="true">' +
    '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 19V5M5 12l7-7 7 7"/></svg></button>';
  main.appendChild(anker);
  var knop = anker.firstChild;

  var aan = false;
  var wacht = false;
  function drempel() { return Math.max(480, window.innerHeight); }

  function zet(zichtbaar) {
    if (zichtbaar === aan) return;
    aan = zichtbaar;
    knop.classList.toggle('zichtbaar', zichtbaar);
    // Onzichtbaar is ook onbereikbaar: geen tabstop en niet voorgelezen.
    if (zichtbaar) { knop.removeAttribute('tabindex'); knop.removeAttribute('aria-hidden'); }
    else {
      if (document.activeElement === knop) main.focus({ preventScroll: true });
      knop.setAttribute('tabindex', '-1'); knop.setAttribute('aria-hidden', 'true');
    }
  }

  function kijk() {
    wacht = false;
    var y = window.pageYOffset || document.documentElement.scrollTop;
    zet(y > drempel() && !document.querySelector('.toestemming'));
  }
  function plan() { if (!wacht) { wacht = true; window.requestAnimationFrame(kijk); } }

  window.addEventListener('scroll', plan, { passive: true });
  window.addEventListener('resize', plan);
  // De melding over statistieken komt en gaat los van het scrollen.
  if (window.MutationObserver) new MutationObserver(plan).observe(document.body, { childList: true });

  knop.addEventListener('click', function () {
    var rustig = !stil.matches;
    try { window.scrollTo({ top: 0, behavior: rustig ? 'smooth' : 'auto' }); }
    catch (e) { window.scrollTo(0, 0); }
    // Het toetsenbord begint weer bovenaan de inhoud, niet bij een knop die zo verdwijnt.
    main.focus({ preventScroll: true });
  });

  kijk();
})();
