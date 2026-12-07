/* Menu op een telefoon (Fris licht, klus 1473). Zonder JavaScript staat het menu gewoon open onder het logo.
   Met JavaScript en onder 640px: één knop Menu die het menu open- en dichtklapt. Escape sluit het weer. */
(function () {
  var knop = document.querySelector('.menu-knop');
  var nav = document.getElementById('hoofdmenu');
  if (!knop || !nav) return;
  knop.hidden = false;
  function zet(open) {
    knop.setAttribute('aria-expanded', open ? 'true' : 'false');
    document.documentElement.classList.toggle('menu-open', open);
  }
  knop.addEventListener('click', function () { zet(knop.getAttribute('aria-expanded') !== 'true'); });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && knop.getAttribute('aria-expanded') === 'true') { zet(false); knop.focus(); }
  });
})();
