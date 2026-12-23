/* Carte des mots : chaque point est un mot, les mots proches pour l'IA sont voisins sur la carte. */
(() => {
  const { el, api, fr, pluriel, couleurs } = Wish;
  const $ = id => document.getElementById(id);
  const ciel = $('ciel'), g = ciel.getContext('2d'), aurore = $('aurore'), a = aurore.getContext('2d');
  const calme = matchMedia('(prefers-reduced-motion: reduce)');
  const borne = (v, min, max) => Math.max(min, Math.min(max, v));
  const NIVEAUX = ['', 'Un peu proche', 'Proche', 'Très proche'];
  const ZOOM_MAX = 14, FIN = 6;                   // FIN : résolution de l'aurore, un pixel pour six

  let D = null, pts = [], groupes = [];
  let L = 0, H = 0, dpr = 1, ex = 1, ey = 1;      // taille de l'écran, puis demi-taille de la carte à 100 %
  const cam = { x: 0, y: 0, z: 1 }, but = { x: 0, y: 0, z: 1 };
  let choisi = -1, groupe = -1, survol = -1, naissance = 0, liens = true, noms = true;
  let familles = [], frequence = 0;                // filtres : familles choisies (vide = toutes), puis tiers de fréquence
  const actives = new Set();
  const passes = [];

  /* ── Position : la carte occupe la place libre entre les panneaux ── */
  const large = () => L > 760;
  function libre() {
    const h = large() ? 84 : 124, r = { g: 24, d: 24, h, b: 84 };
    if (large() && !$('groupes').hidden) r.g = 328;
    if (!$('fiche').hidden) large() ? r.d = 372 : r.b = H * .4 + 84;
    if (L - r.g - r.d < 300) r.g = 24;
    return r;
  }
  function mesurer() {
    L = innerWidth; H = innerHeight; dpr = Math.min(devicePixelRatio || 1, 2);
    ciel.width = L * dpr; ciel.height = H * dpr;
    aurore.width = Math.ceil(L / FIN); aurore.height = Math.ceil(H / FIN);
    ex = Math.max(150, (L - (large() ? 356 : 40)) / 2 - 30);
    ey = Math.max(150, (H - (large() ? 190 : 230)) / 2);
    const plus = borne(ex / ey, .7, 1.75);        // la carte s'étire un peu pour remplir l'écran, sans se déformer
    if (ex / ey > plus) ex = ey * plus; else ey = ex / plus;
  }
  let ox = 0, oy = 0;                              // centre de la place libre, suivi en douceur
  function centre() { const r = libre(); return [(r.g + L - r.d) / 2, (r.h + H - r.b) / 2]; }
  const X = x => ox + (x - cam.x) * ex * cam.z, Y = y => oy + (y - cam.y) * ey * cam.z;

  function viser(x, y, z) { but.x = borne(x, -1.15, 1.15); but.y = borne(y, -1.15, 1.15); but.z = borne(z, .7, ZOOM_MAX); reveiller(); }
  function cadrer(liste, zMax = 6) {
    const xs = liste.map(i => pts[i].x), ys = liste.map(i => pts[i].y), r = libre();
    const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    const z = Math.min((L - r.g - r.d - 130) / ((x1 - x0) * ex || 1), (H - r.h - r.b - 90) / ((y1 - y0) * ey || 1), zMax);
    viser((x0 + x1) / 2, (y0 + y1) / 2, Math.max(1, z));
  }
  function zoomer(f, px = ox, py = oy) {           // le point visé ne bouge pas à l'écran
    const z = borne(but.z * f, .7, ZOOM_MAX), k = 1 / but.z - 1 / z;
    viser(but.x + (px - ox) / ex * k, but.y + (py - oy) / ey * k, z);
  }

  /* ── Aurore : une nappe de lumière par groupe, dans sa couleur ── */
  function peindreAurore(t) {
    const k = 1 / FIN, l = aurore.width, h = aurore.height;
    a.globalCompositeOperation = 'source-over';
    a.clearRect(0, 0, l, h);
    a.globalCompositeOperation = 'lighter';
    const teinte = getComputedStyle(document.body).getPropertyValue('--h') || 218;
    let d = a.createRadialGradient(l / 2, h * 1.14, 0, l / 2, h * 1.14, h * .62);
    d.addColorStop(0, `hsl(${teinte} 95% 60% / .5)`); d.addColorStop(1, `hsl(${teinte} 95% 60% / 0)`);
    a.save(); a.translate(l / 2, 0); a.scale(Math.max(1, l / h), 1); a.translate(-l / 2, 0); a.fillStyle = d; a.fillRect(0, 0, l, h); a.restore();
    if (!D) return;
    const age = calme.matches ? 1 : borne((performance.now() - naissance) / 1600, 0, 1);
    for (const [i, q] of groupes.entries()) {
      const souffle = calme.matches ? 1 : 1 + .1 * Math.sin(t / 2600 + i * 1.7);
      const r = q.r * (ex + ey) / 2 * cam.z * 2 * k * souffle, rx = Math.min(r, l * .9);
      const x = X(q.x + (calme.matches ? 0 : .02 * Math.sin(t / 4100 + i))) * k, y = Y(q.y + (calme.matches ? 0 : .02 * Math.cos(t / 3700 + i * 2))) * k;
      if (x < -rx || y < -rx || x > l + rx || y > h + rx) continue;
      const force = (!q.reste ? 0 : groupe >= 0 ? (groupe === i ? .66 : .1) : choisi >= 0 ? (pts[choisi].g === i ? .58 : .14)  : .5) * age / (1 + Math.max(0, cam.z - 3) * .12);
      d = a.createRadialGradient(x, y, 0, x, y, rx);
      d.addColorStop(0, `hsl(${q.h} 95% 58% / ${force})`); d.addColorStop(.45, `hsl(${q.h} 94% 50% / ${force * .42})`); d.addColorStop(1, `hsl(${q.h} 94% 48% / 0)`);
      a.fillStyle = d;
      a.fillRect(x - rx, y - rx, rx * 2, rx * 2);
    }
  }

  /* ── Points, liens et noms ── */
  const lutins = new Map();
  function lutin(h) {                              // un point lumineux par couleur, dessiné une seule fois
    if (!lutins.has(h)) {
      const c = document.createElement('canvas'), q = c.getContext('2d');
      c.width = c.height = 64;
      const d = q.createRadialGradient(32, 32, 0, 32, 32, 32);
      d.addColorStop(0, `hsl(${h} 100% 92%)`); d.addColorStop(.17, `hsl(${h} 100% 72%)`); d.addColorStop(.25, `hsl(${h} 100% 60% / .62)`); d.addColorStop(.55, `hsl(${h} 100% 56% / .15)`); d.addColorStop(1, `hsl(${h} 95% 60% / 0)`);
      q.fillStyle = d; q.fillRect(0, 0, 64, 64);
      lutins.set(h, c);
    }
    return lutins.get(h);
  }
  const eclat = i => {                             // ce qui n'est pas concerné par le choix s'efface
    if (choisi >= 0) return i === choisi || pts[choisi].v.includes(i) ? 1 : pts[i].f ? .26 : .05;
    if (!pts[i].f) return .05;                     // écarté par les filtres
    if (groupe >= 0) return pts[i].g === groupe ? 1 : .22;
    return 1;
  };
  const taillePoint = p => (6.2 + 5.4 * p.poids) * Math.pow(cam.z, .42) * borne(Math.sqrt(ex * ey) / 380, .55, 1.15);

  function peindre(t) {
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, L, H);
    const age = calme.matches ? 1 : borne((performance.now() - naissance) / 1300, 0, 1), sortie = 1 - Math.pow(1 - age, 4);
    for (const p of pts) { p.px = ox + (X(p.x) - ox) * sortie; p.py = oy + (Y(p.y) - oy) * sortie; p.vu = p.px > -60 && p.px < L + 60 && p.py > -30 && p.py < H + 30; }

    if (liens) {
      g.lineWidth = 1;
      for (const [i, q] of groupes.entries()) {    // un seul tracé par couleur
        g.beginPath();
        for (const m of q.mots) if (pts[m].f) for (const v of pts[m].lies) if (pts[v].f && (pts[m].vu || pts[v].vu)) { g.moveTo(pts[m].px, pts[m].py); g.lineTo(pts[v].px, pts[v].py); }
        g.strokeStyle = `hsl(${q.h} 90% 72% / ${(choisi >= 0 ? .07 : groupe >= 0 ? (groupe === i ? .42 : .05) : .3) * age})`;
        g.stroke();
      }
    }
    const foyer = choisi >= 0 ? choisi : survol;
    if (foyer >= 0) {                              // les 10 voisins, reliés d'un trait courbe
      const p = pts[foyer];
      p.v.forEach((v, k) => {
        const q = pts[v], n = D.niveaux[foyer][k], mx = (p.px + q.px) / 2 + (q.py - p.py) * .12, my = (p.py + q.py) / 2 - (q.px - p.px) * .12;
        const d = g.createLinearGradient(p.px, p.py, q.px, q.py || q.py + .1);
        d.addColorStop(0, `hsl(${p.h} 95% 80% / ${.3 + n * .2})`); d.addColorStop(1, `hsl(${q.h} 95% 70% / ${.12 + n * .16})`);
        g.strokeStyle = d; g.lineWidth = .8 + n * .7;
        g.beginPath(); g.moveTo(p.px, p.py); g.quadraticCurveTo(mx, my, q.px, q.py); g.stroke();
      });
    }

    g.globalCompositeOperation = 'lighter';
    for (const [i, p] of pts.entries()) {
      p.e += (eclat(i) - p.e) * (calme.matches ? 1 : .16);
      if (Math.abs(eclat(i) - p.e) > .01) bouge = true;
      if (!p.vu) continue;
      const s = taillePoint(p) * (i === choisi ? 2.6 : i === survol ? 2 : choisi >= 0 && p.e > .6 ? 1.5 : 1) * 2;
      g.globalAlpha = p.e * age;
      g.drawImage(lutin(p.h), p.px - s, p.py - s, s * 2, s * 2);
    }
    g.globalAlpha = 1;
    g.globalCompositeOperation = 'source-over';
    if (noms || foyer >= 0) ecrire(age, foyer);
  }

  // Du plus important au moins important ; un nom qui en toucherait un autre attend que l'on zoome
  const boites = [];
  const HAUT = 70;                                 // rien d'écrit sous la barre du haut
  function tenirPlace(x, y, l, h) {
    if (y < HAUT) return false;
    for (const b of boites) if (x < b[2] && x + l > b[0] && y < b[3] && y + h > b[1]) return false;
    boites.push([x, y, x + l, y + h]);
    return true;
  }
  const largeurs = new Map();
  function largeur(texte, taille, gras) {
    const cle = gras + texte;
    if (!largeurs.has(cle)) { g.font = `${gras} 100px Geist, sans-serif`; largeurs.set(cle, g.measureText(texte).width / 100); }
    return largeurs.get(cle) * taille;
  }
  function etiquette(texte, x, y, taille, gras, couleur, alpha) {
    g.globalAlpha = alpha;
    g.font = `${gras} ${taille}px Geist, sans-serif`;
    g.lineWidth = taille * .3; g.strokeStyle = 'rgba(0, 0, 0, .72)';
    g.strokeText(texte, x, y);
    g.fillStyle = couleur;
    g.fillText(texte, x, y);
  }
  function ecrire(age, foyer) {
    boites.length = 0;
    g.textBaseline = 'middle'; g.lineJoin = 'round';
    const proches = foyer >= 0 ? [foyer, ...pts[foyer].v] : [];
    const aDessiner = [];
    const nom = (i, taille, gras, force) => {
      const p = pts[i], l = largeur(p.m, taille, gras), dx = taillePoint(p) * (i === choisi ? 1.6 : 1) + 5;
      const y = p.py - taille * .62, h = taille * 1.24;
      // À droite du point, sinon à gauche
      const ok = tenirPlace(p.px + dx - 3, y, l + 6, h) ? 1 : tenirPlace(p.px - dx - l - 3, y, l + 6, h) ? -1 : force ? 1 : 0;
      return ok ? [i, ok > 0 ? p.px + dx : p.px - dx - l, taille, gras] : null;
    };
    for (const i of proches) {
      const x = nom(i, i === foyer ? (choisi >= 0 ? 30 : 21) : 17, i === foyer ? 800 : 700, i === foyer);
      if (x) aDessiner.push(x);
    }
    // De loin, chaque groupe porte ses mots ; de près, les mots prennent le relais
    const loin = noms && choisi < 0 ? borne((2.5 - cam.z) / .7, 0, 1) : 0;
    if (loin > 0) {
      const taille = borne(Math.min(L, H * 1.4) / 56, 13, 23);
      for (const [i, q] of [...groupes.entries()].sort((p, r) => r[1].mots.length - p[1].mots.length)) {
        if (!q.reste || (groupe >= 0 && groupe !== i)) continue;
        const l = largeur(q.titre, taille, 700), y = Y(q.y);
        let x = X(q.x) - l / 2;
        if (x + l < 0 || x > L) continue;
        x = borne(x, 10, Math.max(10, L - l - 10));  // jamais coupé par le bord
        if (!tenirPlace(x - 8, y - taille * .8, l + 16, taille * 1.6)) continue;
        etiquette(q.titre, x, y, taille, 700, `hsl(${q.h} 100% 86%)`, loin * age);
      }
    }
    if (noms && (loin < .5 || groupe >= 0 || filtre())) {         // vus de trop loin, les mots seuls ne feraient que du bruit
      const taille = borne(11.5 + cam.z * .9, 12, 18), max = choisi >= 0 ? 0 : 60 + cam.z * 90;
      let n = 0;
      for (let i = 0; i < pts.length && n < max; i++) {
        const p = pts[i];
        if (!p.vu || !p.f || proches.includes(i) || (groupe >= 0 && p.g !== groupe)) { p.a = 0; continue; }
        const x = nom(i, taille, 500);
        p.a += ((x ? 1 : 0) - p.a) * (calme.matches ? 1 : .18);
        if (x) { n++; if (p.a < .97) bouge = true; etiquette(p.m, x[1], p.py, taille, 500, '#eef2ff', p.a * age * (groupe < 0 && !filtre() ? 1 - loin * 1.6 : 1)); }
      }
    }
    for (const [i, x, taille, gras] of aDessiner.reverse()) etiquette(pts[i].m, x, pts[i].py, taille, gras, i === foyer ? '#fff' : `hsl(${pts[i].h} 100% 88%)`, 1);
    g.globalAlpha = 1;
  }

  /* ── Boucle : à pleine vitesse quand ça bouge, sinon seule l'aurore respire, au ralenti ── */
  let bouge = true, raf = 0, derniere = 0;
  function reveiller() { bouge = true; if (!raf) raf = requestAnimationFrame(image); }
  function image(t) {
    raf = 0;
    if (document.hidden) return;
    const [cx, cy] = centre(), v = calme.matches ? 1 : .14;
    const ecart = Math.abs(but.x - cam.x) + Math.abs(but.y - cam.y) + Math.abs(Math.log(but.z / cam.z)) + (Math.abs(cx - ox) + Math.abs(cy - oy)) / 400;
    const actif = bouge || ecart > .0006 || performance.now() - naissance < 1700;
    if (actif) {
      bouge = false;
      cam.x += (but.x - cam.x) * v; cam.y += (but.y - cam.y) * v; cam.z *= Math.pow(but.z / cam.z, v);
      ox += (cx - ox) * v; oy += (cy - oy) * v;
      if (D) peindre(t);
      $('recentrer').textContent = Math.round(cam.z * 100) + ' %';
      $('moins').disabled = but.z <= .71; $('plus').disabled = but.z >= ZOOM_MAX - .01;
    }
    if (actif || t - derniere > 66) { derniere = t; peindreAurore(t); }
    if (actif || !calme.matches) raf = requestAnimationFrame(image);
  }
  document.addEventListener('visibilitychange', reveiller);

  /* ── Souris, doigts, clavier ── */
  function trouver(x, y, rayon) {
    let mieux = -1, d = rayon * rayon;
    pts.forEach((p, i) => {
      if (!p.vu || p.e < .5) return;
      const q = (p.px - x) ** 2 + (p.py - y) ** 2;
      if (q < d) { d = q; mieux = i; }
    });
    return mieux;
  }
  const doigts = new Map();
  let depart = null, pince = 0;
  ciel.addEventListener('pointerdown', e => {
    if (e.button) return;
    ciel.setPointerCapture(e.pointerId);
    doigts.set(e.pointerId, [e.clientX, e.clientY]);
    depart = doigts.size === 1 ? { x: e.clientX, y: e.clientY, bx: but.x, by: but.y, loin: false } : null;
    pince = 0;
  });
  ciel.addEventListener('pointermove', e => {
    if (!D) return;
    if (!doigts.has(e.pointerId)) {
      const i = trouver(e.clientX, e.clientY, 20);
      if (i !== survol) montrer(i);
      return;
    }
    doigts.set(e.pointerId, [e.clientX, e.clientY]);
    if (doigts.size === 2) {
      const [p, q] = [...doigts.values()], d = Math.hypot(p[0] - q[0], p[1] - q[1]);
      if (pince) zoomer(d / pince, (p[0] + q[0]) / 2, (p[1] + q[1]) / 2);
      pince = d;
    } else if (depart) {
      const mx = e.clientX - depart.x, my = e.clientY - depart.y;
      if (!depart.loin && Math.hypot(mx, my) < 5) return;
      depart.loin = true;
      ciel.classList.add('tire');
      viser(depart.bx - mx / ex / but.z, depart.by - my / ey / but.z, but.z);
    }
  });
  const lacher = e => {
    if (!doigts.delete(e.pointerId)) return;
    ciel.classList.remove('tire');
    if (e.type === 'pointerup' && depart && !depart.loin && D) {
      const i = trouver(e.clientX, e.clientY, e.pointerType === 'touch' ? 30 : 20);
      if (i >= 0) choisir(i); else if (choisi >= 0 || groupe >= 0) fermer(true);
    }
    depart = null;
  };
  ciel.addEventListener('pointerup', lacher);
  ciel.addEventListener('pointercancel', lacher);
  ciel.addEventListener('pointerleave', () => montrer(-1));
  ciel.addEventListener('wheel', e => { e.preventDefault(); if (D) zoomer(Math.exp(-e.deltaY * (e.ctrlKey ? .01 : .0016)), e.clientX, e.clientY); }, { passive: false });
  ciel.addEventListener('dblclick', e => { if (D && trouver(e.clientX, e.clientY, 20) < 0) zoomer(1.9, e.clientX, e.clientY); });
  ciel.addEventListener('keydown', e => {
    const p = .18 / but.z, d = { ArrowLeft: [-p, 0], ArrowRight: [p, 0], ArrowUp: [0, -p], ArrowDown: [0, p] }[e.key];
    if (d) viser(but.x + d[0], but.y + d[1], but.z);
    else if (e.key === '+' || e.key === '=') zoomer(1.4);
    else if (e.key === '-') zoomer(1 / 1.4);
    else return;
    e.preventDefault();
  });
  addEventListener('keydown', e => {
    if (e.key === 'Escape' && D && e.target !== $('q')) $('fiche').hidden ? toutAfficher() : fermer(true);
    if (e.key === '/' && D && !/INPUT|SELECT/.test(e.target.tagName)) { e.preventDefault(); $('q').focus(); }
  });

  function montrer(i) {
    survol = i;
    ciel.classList.toggle('sur', i >= 0);
    for (const b of $('fiche').querySelectorAll('[data-mot]')) b.classList.toggle('vu', +b.dataset.mot === i);
    reveiller();
  }

  /* ── Fiche d'un mot ou d'un groupe ── */
  const icone = (chemin, nom, onclick) => {
    const b = el('button', { type: 'button', onclick });
    b.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${chemin}"/></svg>`;
    b.setAttribute('aria-label', nom);
    return b;
  };
  const boutonMot = (i, ...dedans) => {
    const b = el('button', { type: 'button', onclick: () => choisir(i), onpointerenter: () => montrer(i), onpointerleave: () => montrer(-1) }, ...dedans);
    b.dataset.mot = i;
    return b;
  };
  function ouvrirFiche(teinte, ...contenu) {
    const f = $('fiche');
    f.style.setProperty('--g', teinte);
    f.replaceChildren(...contenu);
    f.hidden = false;
    f.scrollTop = 0;
    if (!large()) basculerGroupes(false);
    survol = -1;
  }
  function entete(titre, long) {
    const retour = icone('M15 5l-7 7 7 7', 'Mot précédent', () => { if (passes.length) choisir(passes.pop(), true); });
    retour.disabled = !passes.length;
    return el('div', { className: 'f-haut' }, el('h2', { textContent: titre, className: long ? 'long' : '' }), retour, icone('M6 6l12 12M18 6L6 18', 'Fermer', () => fermer(true)));
  }
  function choisir(i, enArriere) {
    if (i === choisi) return;
    if (!enArriere && choisi >= 0) passes.push(choisi);
    choisi = i; groupe = -1;
    const p = pts[i], q = groupes[p.g], gras = k => el('b', { textContent: pts[k].m });
    const lien = el('button', { type: 'button', className: 'f-groupe', onclick: () => ouvrirGroupe(p.g) }, el('span', { className: 'puce' }), q.titre);
    ouvrirFiche(p.h, entete(p.m), lien,
      el('p', { className: 'f-texte' }, 'Pour ton IA, ', gras(i), ' ressemble surtout à ', gras(p.v[0]), ', ', gras(p.v[1]), ' et ', gras(p.v[2]), '.'),
      el('ol', { className: 'f-liste' }, ...p.v.map((v, k) => {
        const n = D.niveaux[i][k], jauge = el('span', {}, ...[1, 2, 3].map(x => el('b', { className: x <= n ? 'oui' : '' })));
        jauge.setAttribute('aria-hidden', 'true');
        return el('li', {}, boutonMot(v, el('i', { textContent: k + 1 }), el('strong', { textContent: pts[v].m }), el('span', { className: 'niveau' }, jauge, NIVEAUX[n])));
      })));
    marquerGroupe();
    // Un voisin rangé à l'autre bout de la carte ne doit pas faire reculer la vue
    const loin = v => Math.hypot(pts[v].x - p.x, pts[v].y - p.y);
    cadrer([i, ...[...p.v].sort((v, w) => loin(v) - loin(w)).slice(0, 7)]);
  }
  function ouvrirGroupe(k) {
    if (k === groupe) return fermer(true);
    groupe = k; choisi = -1; passes.length = 0;
    const q = groupes[k], mots = q.mots.filter(i => pts[i].f);
    ouvrirFiche(q.h, entete(q.titre, true), el('p', { className: 'f-texte', textContent: `${pluriel(mots.length, 'mot')} que ton IA range ensemble.` }),
      el('div', { className: 'f-mots' }, ...mots.map(i => boutonMot(i, pts[i].m))));
    marquerGroupe();
    cadrer(mots, 5);
  }
  function fermer(recadrer) {
    choisi = groupe = -1; passes.length = 0;
    $('fiche').hidden = true;
    marquerGroupe();
    if (recadrer) viser(but.x, but.y, but.z);
  }
  function marquerGroupe() { for (const [k, b] of [...$('liste-groupes').querySelectorAll('button')].entries()) b.setAttribute('aria-pressed', String(k === groupe)); }

  /* ── Outils ── */
  function basculerGroupes(oui) { $('groupes').hidden = !oui; $('b-groupes').setAttribute('aria-pressed', String(oui)); reveiller(); }
  $('b-groupes').onclick = () => { if (!large() && $('groupes').hidden) fermer(); basculerGroupes($('groupes').hidden); };
  $('b-liens').onclick = e => { liens = !liens; e.currentTarget.setAttribute('aria-pressed', String(liens)); reveiller(); };
  $('b-noms').onclick = e => { noms = !noms; e.currentTarget.setAttribute('aria-pressed', String(noms)); reveiller(); };
  $('b-hasard').onclick = () => { 
    const parmi = pts.flatMap((p, k) => p.f && k !== choisi ? [k] : []);
    if (parmi.length) choisir(parmi[Math.floor(Math.random() * parmi.length)]);
  };
  $('plus').onclick = () => zoomer(1.5);
  $('moins').onclick = () => zoomer(1 / 1.5);

  /* ── Filtres : par famille (couleur) et par fréquence ── */
  const filtre = () => actives.size > 0 || frequence > 0;
  function filtrer() {
    fermer();
    const n = pts.length;
    pts.forEach((p, i) => { p.f = (!actives.size || actives.has(groupes[p.g].famille)) && (!frequence || Math.floor(i * 3 / n) === frequence - 1); });
    for (const q of groupes) q.reste = q.mots.filter(i => pts[i].f).length;
    [...$('liste-groupes').children].forEach((li, k) => { li.hidden = !groupes[k].reste; li.querySelector('small').textContent = groupes[k].reste; });
    [...$('familles').children].forEach((b, k) => b.setAttribute('aria-pressed', String(actives.has(k))));
    for (const b of $('frequence').children) b.setAttribute('aria-pressed', String(+b.dataset.f === frequence));
    const restent = pts.flatMap((p, i) => p.f ? [i] : []);
    $('nb-groupes').textContent = groupes.filter(q => q.reste).length;
    $('bilan').textContent = filtre() ? `${fr(restent.length)} mots sur ${fr(n)}` : `${pluriel(n, 'mot')}`;
    $('tout').hidden = !filtre();
    if (actives.size && restent.length) cadrer(restent, 3); else viser(0, 0, 1);
  }
  function toutAfficher() { if (filtre()) { actives.clear(); frequence = 0; filtrer(); } }
  $('tout').onclick = toutAfficher;
  $('frequence').onclick = e => { const b = e.target.closest('button'); if (b) { frequence = +b.dataset.f; filtrer(); } };

  // Les groupes voisins se réunissent deux par deux (méthode de Ward) jusqu'à une famille par couleur
  const NOMS_COULEURS = { blue: 'Bleu', green: 'Vert', yellow: 'Jaune', orange: 'Orange', red: 'Rouge', violet: 'Violet' };
  function teinteDe(nom) {                         // teinte d'une couleur de chatting/commun/couleurs.css
    const [r, v, b] = getComputedStyle(document.documentElement).getPropertyValue('--' + nom).trim().match(/[\da-f]{2}/gi).map(x => parseInt(x, 16) / 255);
    const max = Math.max(r, v, b), e = max - Math.min(r, v, b) || 1;
    return Math.round(60 * (max === r ? ((v - b) / e + 6) % 6 : max === v ? (b - r) / e + 2 : (r - v) / e + 4));
  }
  function reunir(groupes) {
    const couleurs = Object.keys(NOMS_COULEURS);
    let f = groupes.map((q, k) => ({ x: q.x, y: q.y, n: q.mots.length, membres: [k] }));
    while (f.length > couleurs.length) {
      let mieux = [Infinity];
      f.forEach((p, i) => f.slice(i + 1).forEach((q, j) => {
        const c = p.n * q.n / (p.n + q.n) * ((p.x - q.x) ** 2 + (p.y - q.y) ** 2);
        if (c < mieux[0]) mieux = [c, p, q];
      }));
      const [, p, q] = mieux, n = p.n + q.n;
      f = f.filter(x => x !== p && x !== q).concat({ x: (p.x * p.n + q.x * q.n) / n, y: (p.y * p.n + q.y * q.n) / n, n, membres: [...p.membres, ...q.membres] });
    }
    // Bleu pour la plus grande, violet pour la plus petite ; entre les deux, des couleurs contrastées côte à côte
    f.sort((p, q) => q.n - p.n);
    const t = Object.fromEntries(couleurs.map(c => [c, teinteDe(c)]));
    const essais = (reste, pris) => reste.length ? reste.flatMap(c => essais(reste.filter(x => x !== c), [...pris, c])) : [pris];
    const note = liste => {
      let s = 0;
      f.forEach((p, i) => f.slice(0, i).forEach((q, j) => {
        const e = Math.abs(t[liste[i]] - t[liste[j]]);
        s += Math.min(e, 360 - e, 90) / Math.max(.05, (p.x - q.x) ** 2 + (p.y - q.y) ** 2);
      }));
      return s;
    };
    const choix = essais(['green', 'yellow', 'orange', 'red'], []).map(x => ['blue', ...x, 'violet']).reduce((p, q) => note(q) > note(p) ? q : p);
    return f.map((p, i) => ({ ...p, couleur: NOMS_COULEURS[choix[i]], h: t[choix[i]] }));
  }
  $('recentrer').onclick = () => { fermer(); viser(0, 0, 1); };

  /* ── Recherche ── */
  const q = $('q'), liste = $('propositions');
  let trouves = [], actif = 0;
  function proposer() {
    const m = q.value.trim().toLowerCase();
    trouves = !m ? [] : pts.map((p, i) => [p.m.toLowerCase(), i]).filter(([x]) => x.includes(m))
      .sort((x, y) => (y[0] === m) - (x[0] === m) || y[0].startsWith(m) - x[0].startsWith(m) || x[1] - y[1]).slice(0, 7).map(x => x[1]);
    actif = 0;
    liste.replaceChildren(...trouves.map((i, k) => {
      const li = el('li', { id: 'p' + k, onpointerdown: e => { e.preventDefault(); prendre(i); } }, pts[i].m, el('small', { textContent: groupes[pts[i].g].titre }));
      li.setAttribute('role', 'option');
      return li;
    }), ...(m && !trouves.length ? [el('li', { className: 'rien', textContent: `Ton IA ne connaît pas « ${q.value.trim().slice(0, 40)} » comme mot entier.` })] : []));
    liste.hidden = !m;
    q.setAttribute('aria-expanded', String(!!m));
    pointer();
  }
  function pointer() {
    [...liste.children].forEach((li, k) => li.setAttribute('aria-selected', String(k === actif && trouves.length > 0)));
    trouves.length ? q.setAttribute('aria-activedescendant', 'p' + actif) : q.removeAttribute('aria-activedescendant');
  }
  function prendre(i) { q.value = ''; proposer(); q.blur(); choisir(i); }
  q.oninput = proposer;
  q.onblur = () => { liste.hidden = true; q.setAttribute('aria-expanded', 'false'); };
  q.onfocus = () => { if (q.value) proposer(); };
  q.onkeydown = e => {
    const d = { ArrowDown: 1, ArrowUp: -1 }[e.key];
    if (d && trouves.length) { e.preventDefault(); actif = (actif + d + trouves.length) % trouves.length; pointer(); }
    if (e.key === 'Escape') { q.value = ''; proposer(); q.blur(); }
  };
  $('chercher').onsubmit = e => { e.preventDefault(); if (trouves.length) prendre(trouves[actif]); };

  /* ── Chargement ── */
  function preparer(d) {
    const n = d.mots.length;
    // Cadre sur l'essentiel des mots : un seul mot perdu au loin ne doit pas décentrer la carte
    const cadre = liste => {
      const t = [...liste].sort((p, q) => p - q), bas = t[Math.floor(n * .004)], haut = t[Math.ceil(n * .996) - 1];
      return v => borne(((v - bas) / (haut - bas || 1)) * 2 - 1, -1.06, 1.06);
    };
    const fx = cadre(d.x), fy = cadre(d.y);
    pts = d.mots.map((m, i) => ({ m, x: fx(d.x[i]), y: fy(d.y[i]), g: d.groupe[i], v: d.voisins[i], poids: Math.pow(1 - i / n, 3), f: true, e: 1, a: 0, h: 0, lies: [], px: 0, py: 0, vu: false }));
    groupes = d.groupes.map((noms, k) => {
      const mots = pts.flatMap((p, i) => p.g === k ? [i] : []), moy = c => mots.reduce((s, i) => s + pts[i][c], 0) / mots.length;
      const x = moy('x'), y = moy('y');
      return { mots, x, y, h: 0, reste: mots.length, r: Math.max(.1, Math.sqrt(mots.reduce((s, i) => s + (pts[i].x - x) ** 2 + (pts[i].y - y) ** 2, 0) / mots.length)), titre: noms.map(i => d.mots[i]).join(' · ') };
    });
    familles = reunir(groupes);
    familles.forEach((f, k) => f.membres.forEach(i => { groupes[i].famille = k; groupes[i].h = f.h; }));
    // La liste suit les familles, les plus grands groupes d'abord
    const ordre = groupes.map((q, k) => k).sort((p, r) => groupes[p].famille - groupes[r].famille || groupes[r].mots.length - groupes[p].mots.length), place = [];
    ordre.forEach((k, i) => { place[k] = i; });
    groupes = ordre.map(k => groupes[k]);
    for (const p of pts) {
      p.g = place[p.g];
      p.h = groupes[p.g].h;
      p.lies = p.v.slice(0, 3).filter(v => Math.hypot(pts[v].x - p.x, pts[v].y - p.y) < .22);
    }
    $('familles').replaceChildren(...familles.map((f, k) => {
      // Une famille porte le premier mot de son plus grand groupe
      const siens = groupes.filter(q => q.famille === k), titre = siens[0].titre.split(' · ')[0];
      const b = el('button', { type: 'button', title: siens.map(q => q.titre).join('\n'), onclick: () => { actives.has(k) ? actives.delete(k) : actives.add(k); filtrer(); } }, el('i'), el('span', { textContent: titre }), el('small', { textContent: f.n }));
      b.setAttribute('aria-label', `${f.couleur} : ${titre}, ${pluriel(f.n, 'mot')}`);
      b.style.setProperty('--g', f.h);
      return b;
    }));
    $('liste-groupes').replaceChildren(...groupes.map((q, k) => {
      const b = el('button', { type: 'button', title: q.titre, onclick: () => ouvrirGroupe(k) }, el('i'), el('strong', { textContent: q.titre }), el('small', { textContent: q.mots.length }));
      b.style.setProperty('--g', q.h);
      b.setAttribute('aria-pressed', 'false');
      return el('li', {}, b);
    }));
  }
  function avis(...contenu) { $('avis').replaceChildren(...contenu); }
  function panne(titre, texte, action) {
    avis(el('h2', { textContent: titre }), el('p', { textContent: texte }), action);
  }

  let tour = 0;
  async function demarrer(nom) {
    const moi = ++tour;                            // une IA choisie pendant un calcul remplace la précédente
    D = null; pts = []; groupes = []; fermer();
    g.clearRect(0, 0, ciel.width, ciel.height);
    $('groupes').hidden = $('bas').hidden = $('chercher').hidden = $('infos').hidden = true;
    reveiller();
    avis(window.WishState ? WishState.create('think', { label: 'Lecture de ses mots…' }) : 'Lecture de ses mots…',
      el('p', { textContent: 'La première fois, il faut placer chaque mot. Compte une dizaine de secondes.' }));
    const accueil = texte => el('a', { className: 'bouton', href: '../index.html#accueil', textContent: texte });
    try {
      const { modeles } = await api('/api/app/models');
      if (moi !== tour) return;
      if (!modeles.length) return panne('Pas encore d’IA', 'Crée ta première IA pour voir comment elle range ses mots.', accueil('Créer ma nouvelle IA'));
      const m = nom ? modeles.find(x => x.nom === nom) : modeles[0];
      $('ia').replaceChildren(...(m ? [] : [new Option('Choisir une IA', '')]), ...modeles.map(x => new Option(x.nom, x.nom, false, x === m)));
      if (!m) return panne('IA introuvable', `« ${nom.slice(0, 64)} » n’est plus sur ce PC.`, accueil('Voir mes IA'));
      document.body.style.setProperty('--h', couleurs(modeles).get(m.nom));
      $('lettre').textContent = [...m.nom][0].toUpperCase();
      document.title = `Les mots de ${m.nom} — WishAI`;
      history.replaceState(null, '', '?ia=' + encodeURIComponent(m.nom));
      const d = await api('/api/app/words', { nom: m.nom });
      await document.fonts.load('700 20px Geist');
      if (moi !== tour) return;
      preparer(d);
      actives.clear(); frequence = 0; filtrer();
      const info = (t, v) => el('div', {}, el('dt', { textContent: t }), el('dd', { textContent: v }));
      $('infos').replaceChildren(info('Mots', fr(pts.length)), info('Groupes', groupes.length), ...(m.erreur != null ? [info('Erreur', fr(m.erreur))] : []));
      D = d;
    } catch (e) {
      if (moi !== tour) return;
      return panne(e.horsLigne ? 'WishAI ne répond pas' : 'Carte indisponible', e.horsLigne ? 'Le programme est peut-être fermé ou en train de redémarrer.' : e.message,
        el('button', { type: 'button', className: 'bouton', textContent: 'Réessayer', onclick: () => demarrer(nom) }));
    }
    avis();
    $('bas').hidden = $('chercher').hidden = $('infos').hidden = false;
    basculerGroupes(large());
    [ox, oy] = centre();
    Object.assign(cam, { x: 0, y: 0, z: .8 });
    naissance = performance.now();
    viser(0, 0, 1);
  }
  $('ia').onchange = e => { if (e.target.value) demarrer(e.target.value); };
  addEventListener('resize', () => { mesurer(); reveiller(); });
  mesurer();
  [ox, oy] = centre();
  demarrer(new URLSearchParams(location.search).get('ia'));
})();
