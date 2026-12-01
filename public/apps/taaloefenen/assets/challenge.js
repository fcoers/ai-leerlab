/* Taaloefenen: de december-challenge (klus 1343). Ontwerp Bram, keuzeregel Dide, bouwnotitie nagelezen door Wouter.
   Dit bestand is het model en de tekeningen: welke dagen er zijn, de opslag op het apparaat, de keuze van de dagstof,
   de boom, het vuurwerk en de kalender. De schermen (dag, kaartjes, overhoren, het moment) staan in taaloefenen.js.
   Alles blijft op het apparaat, onder een eigen sleutel naast die van de bakjes en de reiziger. */
(function () {
  'use strict';
  var SLEUTEL = 'taaloefenen.dec.v1';
  var SVG = 'http://www.w3.org/2000/svg';
  var PER_TAAL = 5;          // woorden per taal per dag (Dide, regel 1)
  var BAKJE_GRENS = 3;       // vanaf dit bakje is een woord geen nieuwe stof meer (regel 2)
  var TALEN = ['duits', 'frans'];   // volgorde in de dag: eerst Duits, dan Frans (Bram)

  /* ---------------------------------------------------------------- dagen */
  function deel(datum) { var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(datum || ''); return m ? { j: +m[1], m: +m[2], d: +m[3] } : null; }
  function twee(x) { return (x < 10 ? '0' : '') + x; }
  function datumVan(jaar, dag) { return jaar + '-12-' + twee(dag); }
  /** Het jaar van de challenge die bij vandaag hoort: in december dit jaar, daarna die van vorig jaar (inhalen kan altijd). */
  function jaarVan(vandaag) { var v = deel(vandaag); return v.m === 12 ? v.j : v.j - 1; }
  function inDecember(vandaag) { return deel(vandaag).m === 12; }
  function isZaterdag(datum) { return new Date(datum + 'T12:00:00').getDay() === 6; }
  /** Een grammaticadag is een zaterdag in december, behalve de 31e (die geeft de piek). */
  function isGramDag(datum) { var p = deel(datum); return !!p && p.m === 12 && p.d < 31 && isZaterdag(datum); }
  /** Een dag die je kunt openen: in december van het challengejaar en niet na vandaag. */
  function isOpen(datum, vandaag) {
    var p = deel(datum);
    return !!p && p.m === 12 && p.d >= 1 && p.d <= 31 && p.j === jaarVan(vandaag) && datum <= vandaag;
  }
  function gramDagen(jaar) { var uit = []; for (var d = 1; d <= 30; d++) if (isGramDag(datumVan(jaar, d))) uit.push(d); return uit; }
  function woordDagen(jaar) { var g = gramDagen(jaar), uit = []; for (var d = 1; d <= 30; d++) if (g.indexOf(d) < 0) uit.push(d); return uit; }

  /* ---------------------------------------------------------------- opslag */
  /* Twee tabbladen: per dag wint de stof die het eerst op schijf stond, en een dag die af is blijft af (vroegste tijd).
     Vlak voor elke schrijfactie en bij het storage-event (ook e.key === null, bij wissen) wordt opnieuw gelezen. */
  var opslagWerkt = true, geheugen = null, luisteraars = [];
  function leeg() { return { v: 1, dagen: {} }; }
  function heel(d) {
    if (!d || typeof d !== 'object' || d.v !== 1) d = leeg();
    if (!d.dagen || typeof d.dagen !== 'object') d.dagen = {};
    Object.keys(d.dagen).forEach(function (k) {
      var x = d.dagen[k];
      if (!deel(k) || !x || typeof x !== 'object') { delete d.dagen[k]; return; }
      if (x.stof && (typeof x.stof !== 'object' || !Array.isArray(x.stof.delen))) delete x.stof;
      if (typeof x.af !== 'number') x.af = null;
    });
    return d;
  }
  function leesSchijf() {
    try { return JSON.parse(localStorage.getItem(SLEUTEL) || 'null'); } catch (e) { opslagWerkt = false; return null; }
  }
  function samenvoegen(ons, schijf) {
    ons = heel(ons); schijf = heel(schijf);
    var r = { v: 1, dagen: {} };
    Object.keys(schijf.dagen).concat(Object.keys(ons.dagen)).forEach(function (k) {
      if (r.dagen[k]) return;
      var a = ons.dagen[k] || {}, b = schijf.dagen[k] || {};
      var x = {};
      if (b.stof) { x.stof = b.stof; x.gekozen = b.gekozen; }      // wie het eerst schreef, wint
      else if (a.stof) { x.stof = a.stof; x.gekozen = a.gekozen; }
      var af = [a.af, b.af].filter(function (t) { return typeof t === 'number'; });
      x.af = af.length ? Math.min.apply(null, af) : null;
      r.dagen[k] = x;
    });
    return r;
  }
  /* Schrijfproef bij het laden: een browser die setItem weigert (vol geheugen) leest wel, maar bewaart niets.
     Zonder deze proef ziet de boompagina, die zelf niets schrijft, de waarschuwing nooit (k1343, Kurt). */
  (function schrijfProef() {
    var k = SLEUTEL + '-proef';
    try { localStorage.setItem(k, '1'); localStorage.removeItem(k); } catch (e) { opslagWerkt = false; }
  })();
  function lees() { if (!geheugen) geheugen = heel(leesSchijf()); return geheugen; }
  function ververs() {
    var nieuw = samenvoegen(lees(), leesSchijf());
    Object.keys(geheugen).forEach(function (k) { delete geheugen[k]; });
    Object.assign(geheugen, nieuw);
    return geheugen;
  }
  function bewaar() {
    ververs();
    try { localStorage.setItem(SLEUTEL, JSON.stringify(geheugen)); } catch (e) { opslagWerkt = false; }
  }
  window.addEventListener('storage', function (e) {
    if (e.key !== SLEUTEL && e.key !== null) return;
    if (e.key === null) geheugen = heel(leesSchijf());   // alles gewist: niets uit het geheugen terugzetten
    else ververs();
    luisteraars.forEach(function (f) { f(); });
  });
  function bijWijziging(f) { luisteraars.push(f); }
  function dag(datum) { return lees().dagen[datum] || null; }
  function isAf(datum) { var x = dag(datum); return !!(x && x.af); }
  function zetAf(datum) {
    ververs();
    var x = geheugen.dagen[datum] || (geheugen.dagen[datum] = { af: null });
    if (!x.af) x.af = Date.now();
    bewaar();
  }
  /** Legt de stof van een dag vast als die er nog niet is, en geeft de stof terug die er na het bewaren staat
      (die van een ander tabblad als dat net eerder was). */
  function legVast(datum, stof) {
    ververs();
    var x = geheugen.dagen[datum];
    if (x && x.stof) return x.stof;
    geheugen.dagen[datum] = { stof: stof, gekozen: Date.now(), af: x ? x.af : null };
    bewaar();
    return geheugen.dagen[datum].stof;
  }

  /* ---------------------------------------------------------------- keuze van de dagstof (Dide) */
  function richting(it) { return it.richtingen === 'terug' ? 'terug' : 'heen'; }
  function bakjes(stand, uid, id) {
    return ['heen', 'terug'].map(function (r) { var s = stand[uid + '|' + id + '|' + r]; return s && typeof s.b === 'number' ? s.b : null; })
      .filter(function (b) { return b !== null; });
  }
  function themaKort(t) { return { uid: t.uid, naam: t.naam, hoofdstuk: t.hoofdstuk || null }; }
  /** Alles wat al eerder in de challenge zat, met de dag waarop. */
  function gebruikt() {
    var d = lees(), woorden = {}, werkwoorden = {};
    Object.keys(d.dagen).sort().forEach(function (k) {
      var s = d.dagen[k].stof;
      if (!s) return;
      s.delen.forEach(function (dl) {
        if (dl.werkwoord) { var w = dl.taal + '|' + dl.werkwoord.toLowerCase(); if (!werkwoorden[w]) werkwoorden[w] = { datum: k, deel: dl }; }
        else dl.items.forEach(function (x) { var w = x.uid + '|' + x.id; if (!woorden[w]) woorden[w] = { datum: k, x: x, taal: dl.taal }; });
      });
    });
    return { woorden: woorden, werkwoorden: werkwoorden };
  }
  function vraagVan(t, it) {
    return { uid: t.uid, id: it.id, r: richting(it), k: t.uid + '|' + it.id + '|' + richting(it), item: it, thema: themaKort(t) };
  }
  function bronVan(items) {
    var h = items.map(function (x) { return x.thema.hoofdstuk || ''; });
    if (h[0] && h.every(function (x) { return x === h[0]; })) return h[0];
    var n = items.map(function (x) { return x.thema.naam; });
    if (n.every(function (x) { return x === n[0]; })) return n[0];
    return null;
  }
  /** Regel 2 en 3: vijf woorden voor één taal. */
  function kiesWoorden(taal, themas, stand, laatste, al) {
    var opStand = {};
    Object.keys(stand).forEach(function (k) { opStand[k.split('|')[0]] = 1; });
    function geopend(t) { return t.uid === laatste[taal] || !!t.code || !!opStand[t.uid]; }
    var volgorde = themas.filter(geopend).concat(themas.filter(function (t) { return !geopend(t); }));
    var gekozen = [], hier = {};
    volgorde.forEach(function (t) {
      (t.items || []).forEach(function (it) {
        if (gekozen.length >= PER_TAAL || it.soort !== 'woord') return;
        var w = t.uid + '|' + it.id;
        if (al.woorden[w] || hier[w]) return;
        var b = bakjes(stand, t.uid, it.id);
        if (b.length && Math.max.apply(null, b) >= BAKJE_GRENS) return;
        hier[w] = 1;
        gekozen.push(vraagVan(t, it));
      });
    });
    if (gekozen.length < PER_TAAL) {
      // regel 3: eerdere challenge-woorden van deze taal, laagste bakje eerst, bij gelijk bakje de oudste dag eerst
      var eerder = Object.keys(al.woorden).map(function (w, i) { return { w: w, i: i, x: al.woorden[w] }; })
        .filter(function (e) { return e.x.taal === taal && !hier[e.w]; })
        .map(function (e) { var b = bakjes(stand, e.x.x.uid, e.x.x.id); e.b = b.length ? Math.min.apply(null, b) : 1; return e; });
      eerder.sort(function (a, b) { return a.b - b.b || (a.x.datum < b.x.datum ? -1 : a.x.datum > b.x.datum ? 1 : a.i - b.i); });
      eerder.slice(0, PER_TAAL - gekozen.length).forEach(function (e) { hier[e.w] = 1; gekozen.push(e.x.x); });
    }
    return gekozen;
  }
  function volRijtje(r) {
    return r && r.werkwoord && r.vormen && typeof r.vormen === 'object' && Object.keys(r.vormen).length === 6 &&
      Object.keys(r.vormen).every(function (p) { return typeof r.vormen[p] === 'string' && r.vormen[p].trim(); });
  }
  /** Regel 6: één werkwoord voor één taal. Voorraad: rijtjes in de thema's (themavolgorde, dan rijtjesvolgorde),
      daarna de rijtjes van de grammatica. */
  function kiesWerkwoord(taal, themas, gram, stand, al) {
    var voorraad = [], hier = {};
    themas.forEach(function (t) {
      (t.rijtjes || []).forEach(function (r) {
        var w = (r.werkwoord || '').toLowerCase();
        if (volRijtje(r) && !hier[w]) { hier[w] = 1; voorraad.push({ w: w, rijtje: r, thema: t }); }
      });
    });
    (gram || []).forEach(function (o) {
      (o.rijtjes || []).forEach(function (r) {
        var w = (r.werkwoord || '').toLowerCase();
        if (volRijtje(r) && !hier[w]) { hier[w] = 1; voorraad.push({ w: w, rijtje: r, thema: null }); }
      });
    });
    if (!voorraad.length) return null;
    var keuze = voorraad.filter(function (v) { return !al.werkwoorden[taal + '|' + v.w]; })[0];
    if (!keuze) {
      // voorraad op: het laagste bakje van de vervoegingen van dat werkwoord; zonder bakjes de eerste in de vaste volgorde
      var metBakje = voorraad.map(function (v, i) {
        var b = [];
        themas.forEach(function (t) {
          (t.items || []).forEach(function (it) {
            if (it.soort.indexOf('vervoeging') === 0 && (it.werkwoord || '').toLowerCase() === v.w) b = b.concat(bakjes(stand, t.uid, it.id));
          });
        });
        return { v: v, i: i, b: b.length ? Math.min.apply(null, b) : null };
      }).filter(function (x) { return x.b !== null; });
      metBakje.sort(function (a, b) { return a.b - b.b || a.i - b.i; });
      keuze = metBakje.length ? metBakje[0].v : voorraad[0];
    }
    return maakWerkwoordDeel(taal, keuze, gram);
  }
  function maakWerkwoordDeel(taal, keuze, gram) {
    var r = keuze.rijtje, t = keuze.thema;
    var uid = t ? t.uid : 'dec-grammatica-' + taal;
    var items = Object.keys(r.vormen).map(function (p) {
      var echt = t && (t.items || []).filter(function (it) {
        return it.soort === 'vervoeging-kort' && (it.werkwoord || '').toLowerCase() === keuze.w && it.tijd === r.tijd && it.persoon === p;
      })[0];
      var it = echt || { id: 'dec|' + keuze.w + '|' + r.tijd + '|' + p, soort: 'vervoeging-kort', vraag: p + ' (' + r.werkwoord + ')',
                         antwoord: r.vormen[p], werkwoord: r.werkwoord, tijd: r.tijd, persoon: p, synth: true };
      return { uid: uid, id: it.id, r: 'heen', k: uid + '|' + it.id + '|heen', item: it,
               thema: t ? themaKort(t) : { uid: uid, naam: 'Grammatica', hoofdstuk: null } };
    });
    // uitleg: het onderdeel met dit werkwoord in een rijtje, anders het onderdeel dat bij het thema hoort
    var uitleg = null;
    (gram || []).some(function (o) {
      if ((o.rijtjes || []).some(function (x) { return (x.werkwoord || '').toLowerCase() === keuze.w; })) { uitleg = { titel: o.titel, pad: o.pad }; return true; }
      return false;
    });
    if (!uitleg && t) (gram || []).some(function (o) {
      if ((o.hoort_bij || []).indexOf(t.naam) >= 0) { uitleg = { titel: o.titel, pad: o.pad }; return true; }
      return false;
    });
    return { taal: taal, werkwoord: r.werkwoord, rijtje: { werkwoord: r.werkwoord, tijd: r.tijd, vormen: r.vormen }, uitleg: uitleg,
             bron: r.werkwoord, items: items };
  }
  /**
   * De stof van een dag (Dide, regels 1 tot 7). invoer: { themas: {duits: [...], frans: [...]}, gram: {duits: [...]},
   * stand: bakjes, laatste: laatst geopend thema per taal }. Geeft null als er voor beide talen niets is.
   */
  function kiesDagstof(datum, invoer) {
    var al = gebruikt(), gram = isGramDag(datum);
    var delen = [];
    TALEN.forEach(function (taal) {
      var themas = (invoer.themas[taal] || []);
      if (gram) {
        var w = kiesWerkwoord(taal, themas, (invoer.gram || {})[taal], invoer.stand, al);
        if (w) delen.push(w);
      } else {
        var items = kiesWoorden(taal, themas, invoer.stand, invoer.laatste || {}, al);
        if (items.length) delen.push({ taal: taal, bron: bronVan(items), items: items });
      }
    });
    return delen.length ? { soort: gram ? 'grammatica' : 'woord', delen: delen } : null;
  }

  /* ---------------------------------------------------------------- de boom (tekening van Bram) */
  /* Rijen [y, aantal]: elke rij ligt binnen één zichtbare laag, de buitenste plekken houden 11 vrij van de rand en de
     onderkant van de laag erboven (haakje r 7, bal r 8), plekken op een rij liggen minstens 23 uit elkaar (k1343). */
  var RIJEN = [[66, 2], [100, 3], [148, 4], [174, 5], [216, 5], [242, 7]];
  var RANDVRIJ = 11;
  var LAGEN = [[26, 120, 58], [70, 190, 78], [120, 254, 98]];
  var VOLGORDE = [6, 18, 1, 12, 23, 9, 15, 3, 20, 25, 7, 13, 0, 17, 10, 22, 4, 14, 19, 2, 11, 24, 8, 16, 5, 21];
  var KLEUREN = ['rood', 'blauw', 'goud', 'mos'];
  var KLEURNAAM = { rood: 'rode', blauw: 'blauwe', goud: 'gouden', mos: 'groene' };
  function halfOp(y) { var m = 0; LAGEN.forEach(function (l) { if (y >= l[0] && y <= l[1]) m = Math.max(m, (y - l[0]) / (l[1] - l[0]) * l[2]); }); return m; }
  /** Kortste afstand van (x, y) tot de zichtbare lijnen: zijkanten per laag onder de laag erboven, plus de onderkanten. */
  function randAfstand(x, y) {
    var best = Infinity;
    function lijn(ax, ay, bx, by) {
      var dx = bx - ax, dy = by - ay, t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)));
      best = Math.min(best, Math.hypot(x - ax - t * dx, y - ay - t * dy));
    }
    [[26, 120], [120, 190], [190, 254]].forEach(function (z, k) {
      var l = LAGEN[k], bx = function (yy) { return (yy - l[0]) / (l[1] - l[0]) * l[2]; };
      lijn(120 - bx(z[0]), z[0], 120 - bx(z[1]), z[1]);
      lijn(120 + bx(z[0]), z[0], 120 + bx(z[1]), z[1]);
      lijn(120 - l[2], l[1], 120 + l[2], l[1]);
    });
    return best;
  }
  var PLEKKEN = [];
  RIJEN.forEach(function (r) {
    var y = r[0], n = r[1], hb = 0;
    for (var h = 0; h <= halfOp(y); h += 0.1) if (randAfstand(120 + h, y) >= RANDVRIJ) hb = h;
    for (var i = 0; i < n; i++) PLEKKEN.push([120 - hb + (n === 1 ? hb : 2 * hb * i / (n - 1)), y]);
  });
  /** Wat dag d in de boom krijgt: piek, slinger, bal of lampje, met plek en kleur. */
  function stukVan(jaar, d) {
    if (d === 31) return { soort: 'piek' };
    var g = gramDagen(jaar);
    if (g.indexOf(d) >= 0) return { soort: 'slinger', i: g.indexOf(d) };
    var i = woordDagen(jaar).indexOf(d);
    return { soort: i % 3 === 2 ? 'lamp' : 'bal', plek: PLEKKEN[VOLGORDE[i % VOLGORDE.length]], kleur: KLEUREN[i % 4] };
  }
  function stukTekst(jaar, d) {
    var s = stukVan(jaar, d);
    return s.soort === 'piek' ? 'de piek' : s.soort === 'slinger' ? 'een slinger' : s.soort === 'lamp' ? 'een lampje' : 'een ' + KLEURNAAM[s.kleur] + ' bal';
  }
  function el(n, a) { var e = document.createElementNS(SVG, n); Object.keys(a || {}).forEach(function (k) { e.setAttribute(k, a[k]); }); return e; }
  function slingerPad(k) {
    var y = [100, 150, 190, 226, 244][k] || 226;
    var hb = (y - 30) / 230 * 98 + 2;
    return 'M' + (120 - hb).toFixed(1) + ' ' + (y - 10) + ' Q120 ' + (y + 22) + ' ' + (120 + hb).toFixed(1) + ' ' + (y - 4);
  }
  /** opt: { jaar, af: [dagen], leeg: [dagen], nieuw: dag of 0 }. Geeft een svg met role=img en een tekstalternatief. */
  function boom(opt) {
    var svg = el('svg', { viewBox: '0 -4 240 286', class: 'to-boom', role: 'img' });
    var af = opt.af || [], leegD = opt.leeg || [];
    svg.appendChild(el('rect', { x: 108, y: 250, width: 24, height: 28, rx: 3, class: 'stam' }));
    ['M120 120 L22 254 L218 254 Z', 'M120 70 L42 190 L198 190 Z', 'M120 26 L62 120 L178 120 Z'].forEach(function (d) {
      svg.appendChild(el('path', { d: d, class: 'laag' }));
    });
    leegD.forEach(function (d) {
      var s = stukVan(opt.jaar, d);
      if (s.plek) svg.appendChild(el('circle', { cx: s.plek[0].toFixed(1), cy: s.plek[1], r: 7, class: 'haakje' }));
    });
    af.filter(function (d) { return stukVan(opt.jaar, d).soort === 'slinger'; }).forEach(function (d) {
      var p = el('path', { d: slingerPad(stukVan(opt.jaar, d).i), class: 'slinger' + (d === opt.nieuw ? ' nieuw' : '') });
      svg.appendChild(p);
    });
    af.forEach(function (d) {
      var s = stukVan(opt.jaar, d);
      if (s.soort === 'slinger') return;
      var g = el('g', { class: 'orn' + (d === opt.nieuw ? ' nieuw' : '') });
      if (s.soort === 'piek') {
        var pts = [];
        for (var i = 0; i < 10; i++) { var r = i % 2 ? 7 : 16, a = -Math.PI / 2 + i * Math.PI / 5; pts.push((120 + r * Math.cos(a)).toFixed(1) + ',' + (16 + r * Math.sin(a)).toFixed(1)); }
        g.appendChild(el('polygon', { points: pts.join(' '), class: 'piek' }));
      } else if (s.soort === 'bal') {
        g.appendChild(el('line', { x1: s.plek[0].toFixed(1), y1: s.plek[1] - 12, x2: s.plek[0].toFixed(1), y2: s.plek[1] - 7, class: 'draad' }));
        g.appendChild(el('circle', { cx: s.plek[0].toFixed(1), cy: s.plek[1], r: 8, class: 'bal ' + s.kleur }));
      } else {
        g.appendChild(el('circle', { cx: s.plek[0].toFixed(1), cy: s.plek[1], r: 4.5, class: 'lamp' }));
      }
      svg.appendChild(g);
    });
    // De slinger tekent zich: de lengte als dasharray, het verloop in de css (stroke-dashoffset, zacht in en uit).
    var nieuweSlinger = svg.querySelector('.slinger.nieuw');
    if (nieuweSlinger) {
      svg._naInvoegen = function () {
        var L = nieuweSlinger.getTotalLength ? Math.ceil(nieuweSlinger.getTotalLength()) : 240;
        nieuweSlinger.style.strokeDasharray = L;
        nieuweSlinger.style.setProperty('--len', L);
      };
    }
    var tekst = af.length ? 'Kerstboom met ' + af.length + (af.length === 1 ? ' stuk' : ' stukken') : 'Kerstboom, nog leeg';
    if (leegD.length) tekst += ', ' + leegD.length + (leegD.length === 1 ? ' dag nog in te halen' : ' dagen nog in te halen');
    svg.setAttribute('aria-label', tekst);
    return svg;
  }
  /** Rustig vuurwerk achter de boom: vier pijlen, twee keer, dan stil (Bram). */
  function vuurwerk() {
    var v = el('svg', { viewBox: '0 0 320 260', class: 'to-vuur', 'aria-hidden': 'true', preserveAspectRatio: 'xMidYMid slice' });
    [[70, 70, 'mos', 'b1'], [250, 60, 'goud', 'b2'], [60, 180, 'wit', 'b3'], [262, 170, 'lucht', 'b4']].forEach(function (b) {
      var g = el('g', { class: 'burst ' + b[2] + ' ' + b[3] });
      for (var i = 0; i < 12; i++) {
        var a = i * Math.PI / 6;
        g.appendChild(el('line', { x1: (b[0] + 10 * Math.cos(a)).toFixed(1), y1: (b[1] + 10 * Math.sin(a)).toFixed(1),
                                   x2: (b[0] + 34 * Math.cos(a)).toFixed(1), y2: (b[1] + 34 * Math.sin(a)).toFixed(1) }));
      }
      g.appendChild(el('circle', { cx: b[0], cy: b[1], r: 3 }));
      v.appendChild(g);
    });
    return v;
  }

  /* ---------------------------------------------------------------- stand van de maand */
  /** Per dag van de maand: af, mis (open en niet af), nu (vandaag), later; plus de tellingen. */
  function maand(vandaag) {
    var jaar = jaarVan(vandaag), uit = [];
    for (var d = 1; d <= 31; d++) {
      var datum = datumVan(jaar, d);
      var stand = isAf(datum) ? 'af' : !isOpen(datum, vandaag) ? 'later' : datum === vandaag ? 'nu' : 'mis';
      uit.push({ d: d, datum: datum, stand: stand, nu: datum === vandaag, gram: isGramDag(datum) });
    }
    return {
      jaar: jaar, dagen: uit,
      af: uit.filter(function (x) { return x.stand === 'af'; }).map(function (x) { return x.d; }),
      mis: uit.filter(function (x) { return x.stand === 'mis'; }).map(function (x) { return x.d; }),
      gestart: Object.keys(lees().dagen).some(function (k) { return deel(k).j === jaar; })
    };
  }
  /** Wat er in de afgemaakte dagen zat: aantal woorden en werkwoorden (voor 31 december). */
  function telling(jaar) {
    var w = 0, ww = 0, d = lees().dagen;
    Object.keys(d).forEach(function (k) {
      if (deel(k).j !== jaar || !d[k].af || !d[k].stof) return;
      d[k].stof.delen.forEach(function (dl) { if (dl.werkwoord) ww++; else w += dl.items.length; });
    });
    return { woorden: w, werkwoorden: ww };
  }

  window.TOChallenge = {
    SLEUTEL: SLEUTEL, jaarVan: jaarVan, inDecember: inDecember, isGramDag: isGramDag, isOpen: isOpen, datumVan: datumVan,
    deel: deel, dag: dag, isAf: isAf, zetAf: zetAf, legVast: legVast, ververs: ververs, bijWijziging: bijWijziging,
    opslagWerkt: function () { return opslagWerkt; }, kiesDagstof: kiesDagstof, boom: boom, vuurwerk: vuurwerk,
    stukVan: stukVan, stukTekst: stukTekst, maand: maand, telling: telling,
    _samenvoegen: samenvoegen   // voor de tests
  };
})();
