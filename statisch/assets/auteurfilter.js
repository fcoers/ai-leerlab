/* Categoriefilter op een auteurspagina (Fris licht, klus 1473). Alle tegels staan in de HTML; dit script toont
   de rij knoppen en verbergt tegels van andere categorieën. Zonder JavaScript zie je alles en geen knoppen. */
(function () {
  var lijst = document.querySelector('[data-auteurfilter]');
  if (!lijst) return;
  var rij = lijst.querySelector('[data-filter]');
  if (!rij) return;
  var knoppen = rij.querySelectorAll('button[data-cat]');
  var tegels = lijst.querySelectorAll('.rooster > [data-cat]');
  var telling = lijst.querySelector('[data-telling]');
  rij.hidden = false;
  rij.addEventListener('click', function (e) {
    var knop = e.target.closest('button[data-cat]');
    if (!knop) return;
    var cat = knop.getAttribute('data-cat');
    knoppen.forEach(function (k) { k.setAttribute('aria-pressed', k === knop ? 'true' : 'false'); });
    var n = 0;
    tegels.forEach(function (t) {
      var aan = !cat || t.getAttribute('data-cat') === cat;
      t.hidden = !aan;
      if (aan) n++;
    });
    if (telling) telling.textContent = n;
  });
})();
