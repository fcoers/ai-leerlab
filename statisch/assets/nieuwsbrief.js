/* Aanmelden voor de nieuwsbrief (klus 1641, mockup Bram). Het formulier werkt ook zonder dit script: dan post de
   browser naar Brevo en leidt Brevo terug naar /nieuws/aangemeld/#mail. Met dit script blijft de lezer op de pagina:
   eerst een eigen controle van het adres, dan dezelfde post naar Brevo met fetch, en de standen bezig, fout en
   Check je mail in het blok zelf. Het adres gaat rechtstreeks naar Brevo; wij bewaren niets. */
(function () {
  // Uitklappen bovenaan /nieuws (variant A). Safari kent interpolate-size niet, dus de hoogte wordt gemeten en met
  // een overgang op een vaste pixelhoogte gezet, slow in/slow out op --rustig. Bij sluiten blijft details open tot
  // de beweging klaar is. Klikt de lezer halverwege opnieuw, dan draait de beweging om vanaf de huidige hoogte.
  // Bij minder beweging doet de browser het zelf, zonder beweging.
  var opv = document.querySelector('details.nbk');
  var inn = opv && opv.querySelector('.nbk-in');
  if (opv && inn) {
    var mm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)');
    var ronde = 0;
    var klaarMet = function (r, openen) {
      if (r !== ronde) return;
      inn.classList.remove('nbk-beweegt');
      inn.style.height = ''; inn.style.opacity = '';
      if (!openen) { opv.classList.remove('nbk-dicht'); opv.open = false; }
    };
    opv.querySelector('summary').addEventListener('click', function (e) {
      if (mm && mm.matches) return;
      e.preventDefault();
      var openen = !opv.open || opv.classList.contains('nbk-dicht');
      var r = ++ronde;
      var van = opv.open ? inn.getBoundingClientRect().height : 0;
      var dekking = opv.open ? getComputedStyle(inn).opacity : '0';
      inn.classList.remove('nbk-beweegt');
      inn.style.height = van + 'px'; inn.style.opacity = dekking;
      opv.classList.toggle('nbk-dicht', !openen);
      if (openen) opv.open = true;
      var naar = openen ? inn.scrollHeight : 0;
      void inn.offsetHeight;
      inn.classList.add('nbk-beweegt');
      inn.style.height = naar + 'px'; inn.style.opacity = openen ? '1' : '0';
      var klaar = function (ev) {
        if (ev && (ev.target !== inn || ev.propertyName !== 'height')) return;
        inn.removeEventListener('transitionend', klaar);
        klaarMet(r, openen);
      };
      inn.addEventListener('transitionend', klaar);
      setTimeout(klaar, 450);
    });
  }

  var blok = document.querySelector('.nb');
  var form = blok && blok.querySelector('form[data-nieuwsbrief]');
  if (!form || !window.fetch || !window.FormData) return;
  form.noValidate = true;
  var veld = form.querySelector('input[type="email"]');
  var knop = form.querySelector('button[type="submit"]');
  var foutTekst = blok.querySelector('.nb-fout span');
  var adres = blok.querySelector('[data-adres]');
  var klaar = blok.querySelector('.nb-klaar');
  var TEKST = {
    adres: 'Dit is nog geen volledig e-mailadres. Kijk of er een @ en een punt in staan.',
    later: 'Aanmelden lukte nu niet. Probeer het over een paar minuten nog eens.'
  };

  var rustig = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function zet(staat, fout) {
    // Bij Check je mail springt het blok niet naar zijn nieuwe hoogte: het houdt eerst de oude hoogte en
    // krimpt dan rustig (min-height-overgang in fris.css). Bij minder beweging direct.
    var hoogte = blok.offsetHeight;
    blok.setAttribute('data-staat', staat);
    if (staat === 'klaar' && !rustig) {
      blok.style.minHeight = hoogte + 'px';
      requestAnimationFrame(function () { requestAnimationFrame(function () { blok.style.minHeight = '0px'; }); });
    } else {
      blok.style.minHeight = '';
    }
    knop.textContent = staat === 'bezig' ? 'Even geduld' : 'Aanmelden';
    knop.setAttribute('aria-disabled', staat === 'bezig' ? 'true' : 'false');
    veld.readOnly = staat === 'bezig';
    veld.setAttribute('aria-invalid', staat === 'fout' && fout === 'adres' ? 'true' : 'false');
    if (staat === 'fout') foutTekst.textContent = TEKST[fout] || TEKST.later;
  }

  function adresGoed(w) { return /^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/.test(w); }

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (blok.getAttribute('data-staat') === 'bezig') return;
    var w = veld.value.trim();
    veld.value = w;
    if (!adresGoed(w)) { zet('fout', 'adres'); veld.focus(); return; }
    zet('bezig');
    var doel = form.action + (form.action.indexOf('?') < 0 ? '?' : '&') + 'isAjax=1';
    fetch(doel, { method: 'POST', body: new FormData(form), mode: 'cors', credentials: 'omit' })
      // Alleen success: true van Brevo telt als aangemeld. Geen JSON (foutpagina, captcha) is een fout.
      .then(function (r) { return r.json().catch(function () { return null; }); })
      .then(function (j) {
        if (j && j.success) {
          adres.textContent = w;
          zet('klaar');
          klaar.focus({ preventScroll: true });
          vrijVanMelding(klaar);
        } else {
          var adresFout = j && j.errors && (j.errors.EMAIL || j.errors.email);
          zet('fout', adresFout ? 'adres' : 'later');
          veld.focus();
        }
      })
      .catch(function () { zet('fout', 'later'); veld.focus(); });
  });

  // De melding over statistieken staat vast onderin beeld. Komt het formulier daaronder te liggen, dan schuift
  // de pagina net zo ver op dat veld, knop en uitleg boven de melding staan.
  function vrijVanMelding(el) {
    var melding = document.querySelector('.toestemming .toestemming-binnen');
    if (!melding) return;
    var onder = el.getBoundingClientRect().bottom, boven = melding.getBoundingClientRect().top;
    if (onder > boven - 12) window.scrollBy({ top: onder - boven + 24, behavior: rustig ? 'auto' : 'smooth' });
  }
  veld.addEventListener('focus', function () { vrijVanMelding(form); });

  veld.addEventListener('input', function () {
    if (blok.getAttribute('data-staat') === 'fout') zet('leeg');
  });

  blok.querySelector('[data-opnieuw]').addEventListener('click', function (e) {
    e.preventDefault();
    veld.value = '';
    zet('leeg');
    veld.focus();
  });
})();
