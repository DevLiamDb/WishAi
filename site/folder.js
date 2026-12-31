// Les pages d'information, avec la lumière de l'accueil : le titre se forme en vapeur, puis un trait descend le long du texte
// et allume chaque titre au passage. Le texte, lui, ne dépend jamais de ce fichier.
(() => {
  const racine = document.documentElement, $ = (s, o = document) => o.querySelector(s), $$ = (s, o = document) => [...o.querySelectorAll(s)];
  const suivi = $('.suivi'), titre = $('.ouverture h1'), svg = $('.trait-page'), toile = $('.lumiere');
  if (!suivi || !titre || !svg) return;
  const calme = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const borne = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), VIDE = new Float32Array(0);
  const cree = (nom, attributs, parent) => {
    const e = document.createElementNS('http://www.w3.org/2000/svg', nom);
    for (const k in attributs) e.setAttribute(k, attributs[k]);
    return parent.appendChild(e);
  };

  // ── Le terminal : les commandes s'écrivent une fois, quand il arrive à l'écran ──
  const terminal = $('[data-terminal]');
  if (terminal && !calme && racine.classList.contains('anime')) {
    const lignes = $$('p', terminal);
    terminal.classList.add('attend');
    new IntersectionObserver(async (vus, guet) => {
      if (!vus.some((v) => v.isIntersecting)) return;
      guet.disconnect();
      const attendre = (ms) => new Promise((r) => setTimeout(r, ms));
      for (const p of lignes) {
        const b = $('b', p);
        if (b) {
          b.style.setProperty('--n', b.textContent.length);
          p.classList.add('ecrit');
          await attendre(260 + b.textContent.length * 26);
        } else { p.classList.add('la'); await attendre(120); }
        p.classList.add('la');
      }
    }, { threshold: .4 }).observe(terminal);
  }

  // ── Le trait ──
  const halo = cree('radialGradient', { id: 'halo-page' }, cree('defs', {}, svg));
  for (const [o, c, a] of [[0, '#fff', 1], [.1, '#cfe0ff', .8], [.35, '#6fa8ff', .32], [1, '#4c8dff', 0]]) cree('stop', { offset: o, 'stop-color': c, 'stop-opacity': a }, halo);
  const fond = cree('path', { class: 'fond' }, svg);
  // Des couches qui s'ajoutent, de plus en plus courtes : le dégradé n'a pas de marche visible
  const trainee = [...[240, 180, 125, 75].map((l) => [9, l, .035, '#4c8dff']), ...[560, 470, 390, 320, 260].map((l) => [2.3, l, .14, '#8db4ff']),
    ...[210, 170, 135, 105].map((l) => [2.6, l, .2, '#b4ceff']), ...[80, 62, 46, 32, 20].map((l) => [3, l, .3, '#ffffff'])]
    .map(([l, long, o, c]) => ({ long, e: cree('path', { 'stroke-width': l, 'stroke-opacity': o, stroke: c }, svg) }));
  const pointe = cree('g', {}, svg);
  cree('circle', { r: 46, fill: 'url(#halo-page)' }, pointe); cree('circle', { r: 4, fill: '#fff' }, pointe);
  let total = 0, tournant = 0, hautSuivi = 0, etapes = [], largeur = 0;

  function mesurer() {
    const boite = suivi.getBoundingClientRect(), t = titre.getBoundingClientRect();
    largeur = racine.clientWidth;
    hautSuivi = boite.top + scrollY;
    const x = parseFloat(getComputedStyle(suivi).getPropertyValue('--rail')), h = boite.height;
    // Il part du milieu, sous le titre, et rejoint la marge par un seul virage
    const milieu = Math.min(t.left + t.width / 2, innerWidth / 2) - boite.left, r = 34;
    const d = `M${milieu} 0H${x + r}Q${x} 0 ${x} ${r}V${h}`;
    svg.setAttribute('viewBox', `0 0 ${boite.width} ${h}`);
    for (const p of [fond, ...trainee.map((c) => c.e)]) p.setAttribute('d', d);
    total = fond.getTotalLength(); tournant = total - (h - r);
    etapes = $$('.partie > h2, .etapes > li').map((e) => ({ e, y: e.getBoundingClientRect().top + scrollY - hautSuivi + 24 }));
    etapes.forEach((p) => p.e.classList.remove('passe'));
    demander();
  }

  // ── La lumière de l'accueil ──
  let vapeur = null, matiere = null, forme = 0;                // forme : 1 = vapeur, 0 = titre posé
  if (!calme && racine.classList.contains('anime')) {
    try { vapeur = window.Vapeur.creer(toile, titre); } catch { /* pas de WebGL : le titre est simplement là */ }
  }

  let courant = -1, avant = 0, demande = 0;
  function dessiner(t) {
    demande = 0;
    const dt = Math.min(.05, avant ? (t - avant) / 1000 : .016);
    avant = t;
    const vue = scrollY + innerHeight * .62 - hautSuivi, bas = racine.scrollHeight - innerHeight;
    // Le premier écran trace la barre ; ensuite la pointe suit la lecture, et touche la fin avec la page
    let but = scrollY < 2 ? tournant * .18 : tournant * borne(.18 + scrollY / 260) + Math.max(0, vue) * borne(scrollY / 260);
    if (bas - scrollY < 4) but = total;
    but = borne(but, 0, total);
    courant = courant < 0 || calme ? but : Math.abs(but - courant) < .4 ? but : courant + (but - courant) * (1 - Math.exp(-dt * 9));
    fond.style.strokeDasharray = `${courant} ${total + 50}`;
    for (const c of trainee) c.e.style.strokeDasharray = `0 ${Math.max(0, courant - c.long)} ${Math.min(c.long, courant)} ${total + 50}`;
    const p = fond.getPointAtLength(courant);
    pointe.setAttribute('transform', `translate(${p.x} ${p.y})`);
    const y = courant > tournant ? p.y : 0;
    for (const e of etapes) e.e.classList.toggle('passe', y >= e.y);

    let vivant = courant !== but;
    if (vapeur && !vapeur.perdu()) {
      if (forme > 0) {
        forme = Math.max(0, forme - dt / 1.3);
        vivant = true;
        if (!forme) titre.style.opacity = '';
      }
      const r = titre.getBoundingClientRect(), s = suivi.getBoundingClientRect(), vu = forme > 0 && r.bottom > -200;
      vapeur.dessiner({ th: vu ? window.Vapeur.seuil(forme) : 2, pose: 0, fondu: vu ? borne((forme - .62) / .38) : 1, origine: [r.left, r.top], ligne: [0, 1, 0],
        lueur: { x: s.left + p.x, y: s.top + p.y, force: .34, rvb: [.1, .24, .72] }, points: VIDE, textes: [], traits: VIDE }, t / 1000);
    }
    if (vivant) demander(); else avant = 0;
  }
  function demander() { if (!demande) demande = requestAnimationFrame(dessiner); }

  document.fonts.ready.then(() => {
    if (vapeur) {
      vapeur.mesurer();
      if (scrollY < 80 && !location.hash) { forme = 1; titre.style.opacity = 0; }
      toile.addEventListener('webglcontextlost', (e) => { e.preventDefault(); forme = 0; titre.style.opacity = ''; });
      toile.addEventListener('webglcontextrestored', () => { vapeur = window.Vapeur.creer(toile, titre); vapeur.mesurer(); demander(); });
    } else racine.classList.replace('anime', 'fixe');
    racine.classList.add('pret');
    mesurer();
    addEventListener('scroll', demander, { passive: true });
    addEventListener('resize', () => { if (racine.clientWidth !== largeur || innerWidth > 800) { if (vapeur) { forme = 0; titre.style.opacity = ''; vapeur.mesurer(); } mesurer(); } });
    new ResizeObserver(mesurer).observe(suivi);
  });
})();
