// L'accueil au défilement : le titre se vaporise en un trait, puis le trait descend dans la page comme dans le film,
// devient une vraie courbe d'erreur, et finit sur le bouton de téléchargement.
// Tout dépend de la position de la page : remonter rejoue l'animation à l'envers.
//
// Trois scènes restent à l'écran pendant qu'on défile (sources, couleurs, carte des mots). Le trait les ignore : son chemin est
// tracé dans une page « repliée », où chacune ne mesure qu'un écran. Chaque plume le redessine ensuite à sa place réelle.
(() => {
  const calme = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const racine = document.documentElement;
  const $ = (s, o = document) => o.querySelector(s), $$ = (s, o = document) => [...o.querySelectorAll(s)];
  const entete = $('header'), recit = $('.recit'), scene = $('.scene'), colle = $('.colle'), titre = $('.colle h1');
  const suite = $('.suite'), indice = $('.indice'), graphe = $('.graphe'), blocs = $$('.bloc'), fin = $('.fin');
  const SVG = 'http://www.w3.org/2000/svg';

  const borne = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const mel = (a, b, k) => a + (b - a) * k;
  const doux = (x) => x * x * x * (x * (x * 6 - 15) + 10);
  const seg = (p, a, b) => doux(borne((p - a) / (b - a)));

  // ── La plume : le trait, plus clair et plus épais près de la pointe, et son halo ──
  // épaisseur, longueur, opacité, couleur : des couches qui s'ajoutent, pour un dégradé sans marche visible
  const TRAINEE = [
    ...[320, 260, 205, 155, 110, 70].map((l) => [22, l, .022, '#4c8dff']), ...[300, 235, 180, 130, 85, 45].map((l) => [11, l, .05, '#4c8dff']),
    ...[900, 720, 560, 430].map((l) => [2.2, l, .16, '#8db4ff']), ...[330, 270, 215, 170].map((l) => [2.8, l, .2, '#b4ceff']),
    ...[130, 100, 74, 50, 30].map((l, i) => [3.2 + i * .35, l, .34, '#ffffff'])];
  function plume(svg) {
    const cree = (nom, attributs, parent = svg) => {
      const e = document.createElementNS(SVG, nom);
      for (const k in attributs) e.setAttribute(k, attributs[k]);
      return parent.appendChild(e);
    };
    svg.replaceChildren();
    svg = cree('g', {}, svg);
    const groupe = svg, fond = cree('path', { class: 'fond' });
    const traces = TRAINEE.map(([l, , o, c]) => cree('path', { 'stroke-width': l, 'stroke-opacity': o, stroke: c }));
    const pointe = cree('g', { class: 'pointe' });
    cree('circle', { r: 92, fill: 'url(#halo)' }, pointe);
    cree('circle', { r: 5, fill: '#fff' }, pointe);
    let points, total, teinte = 219;
    return {
      groupe,
      placer(x, y) { groupe.setAttribute('transform', `translate(${x} ${y})`); },
      // Toute la traînée prend la teinte, pas seulement la pointe
      teinter(h) {
        h = Math.round(h);
        if (h === teinte) return;
        teinte = h; pointe.style.filter = h === 219 ? '' : `hue-rotate(${h - 219}deg)`;
        traces.forEach((t, i) => { const c = TRAINEE[i][3]; t.setAttribute('stroke', h === 219 || c === '#ffffff' ? c : `hsl(${h} 100% ${{ '#4c8dff': 62, '#8db4ff': 72, '#b4ceff': 82 }[c]}%)`); });
      },
      charger(pts, d) { points = pts; total = pts[pts.length - 1][2]; fond.setAttribute('d', d); },
      // Dessine de « debut » à s (en pixels le long du trait) ; « tete » : l'éclat de la pointe seule
      jusqua(s, eclat = 1, debut = 0, tete = 1) {
        s = borne(s, 0, total); debut = Math.min(debut, s);
        let a = 0, b = points.length - 1;
        while (b - a > 1) { const m = (a + b) >> 1; if (points[m][2] <= s) a = m; else b = m; }
        const p = points[a], q = points[b], k = borne((s - p[2]) / (q[2] - p[2] || 1)), x = mel(p[0], q[0], k), y = mel(p[1], q[1], k);
        fond.style.strokeDasharray = `0 ${debut} ${s - debut} ${total + 50}`;
        traces.forEach((t, i) => {
          const de = Math.max(debut, s - TRAINEE[i][1]);
          let d = `${x.toFixed(1)} ${y.toFixed(1)}`;
          for (let j = a; j >= 0 && points[j][2] >= de; j--) d += `L${points[j][0].toFixed(1)} ${points[j][1].toFixed(1)}`;
          t.setAttribute('d', 'M' + d); t.style.opacity = eclat;
        });
        pointe.setAttribute('transform', `translate(${x} ${y})`); pointe.style.opacity = eclat * tete;
        return [x, y];
      },
    };
  }

  // ── Géométrie ──
  // Position naturelle dans le récit, sans les transformations d'apparition ni le décalage des scènes collées à l'écran
  function reelle(e) {
    let x = 0, y = 0; const l = e.offsetWidth, h = e.offsetHeight;
    for (let n = e; n && n !== recit; n = n.offsetParent) { x += n.offsetLeft; y += n.classList.contains('collant') ? 0 : n.offsetTop; }
    return { x, y, l, h, d: x + l, b: y + h };
  }
  // La même, dans la page repliée
  function place(e) {
    const p = reelle(e), y = p.y;
    for (const c of scenes) if (y >= c.y + c.h + c.reste - 1) { p.y -= c.reste; p.b -= c.reste; }
    return p;
  }
  let W, Hc, haut, ligne, points, plumes, largeur, finScene, depart, zone, etapes = [], hauteurs = new Map();
  const carres = $$('.couleur');
  const scenes = $$('.scene-fixe').map((bloc) => ({ bloc, nom: bloc.dataset.scene, colle: $('.collant', bloc), svg: $('.trait-local', bloc), y: 0, h: 0, reste: 0, centre: 0 }));
  const sceneDe = (nom) => scenes.find((c) => c.nom === nom);
  function mesurerScenes() {
    let avant = 0;
    for (const c of scenes) {
      c.bloc.classList.remove('libre');
      if (c.colle.scrollHeight > c.colle.clientHeight + 6) c.bloc.classList.add('libre');     // trop haute pour cet écran : elle défile
      const p = reelle(c.bloc);
      Object.assign(c, { y: p.y, x: reelle(c.colle).x, h: c.colle.offsetHeight, reste: c.bloc.offsetHeight - c.colle.offsetHeight, avant, z: p.y - avant });
      if (c.reste < 60) c.reste = 0;
      avant += c.reste;
    }
  }
  const vise = () => innerHeight * .62;                        // hauteur de l'écran où se tient la pointe
  // Où doit viser la pointe pour être à la fraction q de la scène, et l'inverse
  const cibleA = (c, q) => c.reste ? c.y + vise() + q * c.reste : c.y + q * c.h;
  const avancee = (c) => c.reste ? borne((courant - c.y) / c.reste) : borne((courant + vise() - c.y) / c.h);

  function tracer() {
    mesurerScenes();
    rayonRoue = parseFloat(getComputedStyle(roue.parentNode).getPropertyValue('--r'));
    const etroit = W <= 800, arrivee = place(fin);
    let replie = 0;                                            // ce que les scènes déjà passées ont replié
    const y0 = finScene + ligne.y, dep = [ligne.x1, y0];
    let ici = dep, plat = true;
    const bouts = [[ligne.x0, y0, ligne.x0, y0, ...dep, ...dep]];   // chaque morceau : une courbe de Bézier
    const passages = [{ y: y0, n: 1 }], chemins = [];         // un repère de vitesse par étape, et le chemin jusqu'à chaque couleur
    const courbe = (...n) => { bouts.push([...ici, ...n]); ici = n.slice(-2); };
    // Depuis le titre : une chute, une petite remontée, puis une chute. Ensuite, un seul virage souple d'un point à l'autre.
    const vague = (x, y) => {
      const [xa, ya] = ici, dx = x - xa, dy = y - ya, px = xa + dx * .42, cx = xa + dx * .64, py = ya + dy * .66, r = Math.min(46, dy * .14, Math.abs(dx) * .12);
      if (plat && etroit) { courbe(xa + dx * .7, ya, x, ya + 8, x, ya + 34); courbe(x, mel(ya, y, .4), x, mel(ya, y, .7), x, y); }
      else if (plat && Math.abs(dx) < 320) courbe(xa + dx * .9, ya, x, ya + dy * .12, x, y);   // trop près pour une vague : un simple virage
      else if (!plat) courbe(xa, ya + dy * .6, x, y - dy * .6, x, y);
      else {
        courbe(xa + (px - xa) * .95, ya, xa + (px - xa) * .5, py, px, py);
        courbe(mel(px, cx, .5), py, mel(px, cx, .5), py - r, cx, py - r);
        courbe(mel(cx, x, .72), py - r, x, mel(py, y, .3), x, y);
      }
      plat = false;
    };
    const droit = (x, y) => { const [xa, ya] = ici, e = (y - ya) * .5; courbe(xa, ya + e, x, y - e, x, y); };

    for (const b of blocs) {
      const c0 = scenes.find((x) => x.bloc === b);
      if (c0) { traverser(c0, etroit, { vague, courbe, droit, bouts, passages, chemins }); replie += c0.reste; continue; }
      const carte = $('[data-carte]', b), s = place(b), c = place(carte), g = b.contains(graphe);
      // Une pile de cartes laisse voir le trait entre ses lignes : il passe alors à côté, et ne change de côté que dans l'espace vide
      const pile = b.matches('.tailles, .faq'), dehors = c.d + 60 < W ? c.d + 30 : 0, rangee = b.classList.contains('large-bloc');
      const entree = etroit && !g ? (rangee ? W - 5 : c.d - 12) : pile && dehors ? dehors : c.x + c.l * (+carte.dataset.entree);
      const sortie = etroit ? (rangee ? W - 5 : c.x + c.l * .03) : pile && dehors ? dehors : c.x + c.l * (+carte.dataset.sortie);
      if (g) {
        // Le trait entre dans le graphique et devient la courbe d'erreur mesurée
        const z = place($('.zone', graphe)), pts = JSON.parse(graphe.dataset.appris).map((v, i, t) => [z.x + z.l * i / (t.length - 1), z.y + z.h * v]);
        vague(pts[0][0], s.y);
        passages.push({ y: s.y + replie, n: bouts.length });
        const pentes = pts.map((p, i) => i === 0 ? (pts[1][1] - p[1]) / (pts[1][0] - p[0]) * 1.5 : i === pts.length - 1 ? 0 : (pts[i + 1][1] - pts[i - 1][1]) / (pts[i + 1][0] - pts[i - 1][0]));
        const chute = pts[0][1] - s.y;
        courbe(pts[0][0], s.y + chute * .5, pts[0][0] - 14, pts[0][1] - 14 * pentes[0] - 10, ...pts[0]);
        passages.push({ y: c.y + replie + c.h * .1, n: bouts.length });
        for (let i = 1; i < pts.length; i++) {
          const [p, q] = [pts[i - 1], pts[i]], t = (q[0] - p[0]) / 3;
          courbe(p[0] + t, p[1] + t * pentes[i - 1], q[0] - t, q[1] - t * pentes[i], ...q);
        }
        passages.push({ y: c.b + replie - 20, n: bouts.length });
        const bord = c.d + 60 < W ? c.d + 30 : c.d - (etroit ? 9 : 20);   // à côté des cartes quand il y a la place
        courbe(bord, ici[1], bord, ici[1] + 20, bord, ici[1] + 60);
        droit(bord, s.b);
      } else {
        vague(entree, s.y);
        passages.push({ y: s.y + replie, n: bouts.length });
        droit(entree, c.y); droit(sortie, c.b); if (s.b > c.b + 1) droit(sortie, s.b);
      }
      passages.push({ y: s.b + replie, n: bouts.length });
    }
    vague(W / 2, arrivee.y);
    passages.push({ y: arrivee.y + replie, n: bouts.length });

    // Le chemin en points, puis la vitesse : la pointe descend avec la page, et prend son temps dans les virages
    // Calculé ici et non par le navigateur : getPointAtLength reprend tout le chemin à chaque point et gelait la page.
    points = [[ligne.x0, y0, 0, 0]];
    const cumul = [0];
    for (const [ax, ay, bx, by, cx, cy, dx, dy] of bouts) {
      const pas = Math.max(2, Math.ceil((Math.hypot(bx - ax, by - ay) + Math.hypot(cx - bx, cy - by) + Math.hypot(dx - cx, dy - cy)) / 7));
      for (let j = 1; j <= pas; j++) {
        const u = j / pas, v = 1 - u, e = v * v * v, f = 3 * v * v * u, g = 3 * v * u * u, h = u * u * u, [px, py, ps] = points[points.length - 1];
        const x = e * ax + f * bx + g * cx + h * dx, y = e * ay + f * by + g * cy + h * dy;
        points.push([x, y, ps + Math.hypot(x - px, y - py), 0]);
      }
      cumul.push(points[points.length - 1][2]);
    }
    let n = points.length - 1; const longueurs = passages.map((p) => cumul[p.n]);
    const d = 'M' + points.map((p) => `${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join('L');
    etapes = chemins.map((k) => cumul[k]);
    for (const c of scenes) { c.sHaut = cumul[c.nHaut]; c.sCentre = cumul[c.nCentre]; c.sSortie = cumul[c.nSortie || c.nCentre]; }
    depart = finScene + Hc * .36;
    zone = place($('.zone', graphe));
    let i = 0;
    for (let k = 0; k < passages.length - 1; k++) {
      const [sa, sb] = [longueurs[k], longueurs[k + 1]], ya = k ? passages[k].y : depart, yb = Math.max(passages[k + 1].y, ya + 1), poids = [];
      while (i <= n && points[i][2] < sa) points[i++][3] = ya;
      const debut = i; let somme = 0;
      while (i <= n && points[i][2] <= sb + .01) { const p = points[i], a = points[Math.max(0, i - 1)]; somme += Math.max(0, p[1] - a[1]) + .4 * Math.abs(p[0] - a[0]) + .05; poids.push(somme); i++; }
      poids.forEach((v, j) => { points[debut + j][3] = mel(ya, yb, v / somme); });
      if (!poids.length) { points.splice(i++, 0, [...points[i - 2].slice(0, 3), yb]); n++; }   // une pause : la pointe reste au même endroit
    }
    while (i <= n) points[i++][3] = arrivee.y + replie;

    const r = place(graphe);
    $('.trait').setAttribute('viewBox', `0 0 ${recit.offsetWidth} ${recit.offsetHeight}`);
    $('.trait').style.height = `${recit.offsetHeight}px`;
    $('.courbe').setAttribute('viewBox', `${r.x + 1} ${r.y + 1} ${r.l - 2} ${r.h - 2}`);
    plumes = [plume($('.trait')), plume($('.courbe'))];
    for (const c of scenes) { c.plume = plume(c.svg); c.plume.placer(-c.x, -c.z); }
    [...plumes, ...scenes.map((c) => c.plume)].forEach((p) => p.charger(points, d));
    colorer();
    hauteurs = new Map($$('.rangee.tailles-r, .phases, .dialogue').map((e) => { const p = reelle(e); return [e, p]; }));
    carteMots.mesurer();
  }

  // Le chemin du trait dans une scène fixe, et le moment où il est à chaque endroit
  function traverser(c, etroit, { vague, courbe, droit, bouts, passages, chemins }) {
    const repere = (q) => passages.push({ y: cibleA(c, q), n: bouts.length });
    if (c.nom === 'couleurs') {
      // Il passe par le milieu de chaque carré, sans angle, et s'arrête un moment sur chacun
      const pts = carres.map((e) => { const q = place($('i', e)); return [q.x + q.l / 2, q.y + q.h / 2]; }), n = pts.length, pas = .92 / n;
      const bord = etroit ? 14 : Math.max(10, pts[0][0] - 74);
      vague(bord, c.z); c.nHaut = bouts.length;
      passages.push({ y: c.y, n: bouts.length });
      droit(bord, pts[0][1] - 90);
      courbe(bord, pts[0][1] - 20, pts[0][0] - 60, pts[0][1] + 20, ...pts[0]);
      chemins.push(bouts.length); repere(.02); repere(.02 + pas * .6);
      for (let i = 1; i < n; i++) {
        const [o, p, q, r] = [pts[Math.max(0, i - 2)], pts[i - 1], pts[i], pts[Math.min(n - 1, i + 1)]];
        courbe(p[0] + (q[0] - o[0]) / 6, p[1] + (q[1] - o[1]) / 6, q[0] - (r[0] - p[0]) / 6, q[1] - (r[1] - p[1]) / 6, ...q);
        chemins.push(bouts.length); repere(.02 + pas * i); repere(.02 + pas * (i + .6));
      }
      const [x, y] = pts[n - 1], cote = etroit ? -70 : 72;
      courbe(x + cote * .6, y, x + cote, y + 10, x + cote, y + 74);
      droit(x + cote, c.z + c.h);
    } else {
      // Il descend jusqu'au centre : la tranche de la première carte, ou le premier mot
      const p = c.nom === 'sources' ? place($('.anneau')) : null, m = carteMots.centre(sceneDe('mots'));
      const x = p ? p.x + p.l / 2 : m[0], y = p ? p.y + p.h / 2 : c.z + m[1];
      const texte = place($('.propos', c.bloc)), bord = W - 16;
      vague(etroit ? bord : x, c.z); c.nHaut = bouts.length;
      passages.push({ y: c.y, n: bouts.length });
      if (etroit) {                                            // le long du bord tant qu'il y a du texte, puis il rejoint le centre
        const bas = Math.min(texte.b, y - 90);
        droit(bord, bas); courbe(bord, mel(bas, y, .5), x, mel(bas, y, .3), x, y);
      } else droit(x, y); c.nCentre = bouts.length; repere(.05); repere(.95);
      // Il repart du bas de la carte des mots, sans la traverser
      if (m && c.nom === 'mots') { droit(x, c.z + m[2]); c.nSortie = bouts.length; }
      droit(x, c.z + c.h);
    }
    passages.push({ y: c.y + c.h + c.reste, n: bouts.length });
  }

  // Dans la scène des couleurs, le trait garde derrière lui la teinte de chaque carré
  let bandes = [];
  function colorer() {
    const g = sceneDe('couleurs').plume.groupe, avantPointes = $('.pointe', g);
    bandes = etapes.slice(0, -1).map((de, i) => {
      const a = etapes[i + 1], morceau = points.filter((p) => p[2] >= de - 4 && p[2] <= a + 4), [p, q] = [morceau[0], morceau[morceau.length - 1]];
      const degrade = document.createElementNS(SVG, 'linearGradient');
      for (const [k, v] of Object.entries({ id: `teinte${i}`, gradientUnits: 'userSpaceOnUse', x1: p[0], y1: p[1], x2: q[0], y2: q[1] })) degrade.setAttribute(k, v);
      [i, i + 1].forEach((j, k) => { const x = document.createElementNS(SVG, 'stop'); x.setAttribute('offset', k); x.setAttribute('stop-color', `hsl(${carres[j].dataset.teinte} 95% 66%)`); degrade.append(x); });
      g.insertBefore(degrade, avantPointes);
      const traits = [[12, .22], [3.4, 1]].map(([l, o]) => {
        const x = document.createElementNS(SVG, 'path');
        for (const [k, v] of Object.entries({ d: 'M' + morceau.map((m) => `${m[0].toFixed(1)} ${m[1].toFixed(1)}`).join('L'), stroke: `url(#teinte${i})`, 'stroke-width': l, 'stroke-opacity': o })) x.setAttribute(k, v);
        g.insertBefore(x, avantPointes);
        return x;
      });
      return { de, long: a - de + 8, traits };
    });
  }
  // Longueur dessinée quand la pointe vise la hauteur y
  function longueurA(y) {
    let a = 0, b = points.length - 1;
    if (y <= points[0][3]) return ligne.x1 - ligne.x0;
    while (b - a > 1) { const m = (a + b) >> 1; if (points[m][3] <= y) a = m; else b = m; }
    return Math.max(ligne.x1 - ligne.x0, mel(points[a][2], points[b][2], borne((y - points[a][3]) / (points[b][3] - points[a][3] || 1))));
  }

  // ── Lumière ──
  let vapeur = null, filPlume;
  const hasard = Array.from({ length: 170 }, () => [Math.random(), Math.random(), Math.random(), Math.random()]);
  const eclats = [], gradins = $$('.gradin');
  let avantPointe = null;
  function lumiere(pointe, force, defile, t, dt, seme) {
    const p = [], pousse = (x, y, s, c, a) => { if (a > .01) p.push(x, y, s, c[0] * a, c[1] * a, c[2] * a); };
    const modulo = (v, n) => ((v % n) + n) % n;
    for (const [a, b, c, e] of hasard) {                    // poussière sur plusieurs plans : elle donne la profondeur
      const f = .12 + .7 * c * c;
      pousse(modulo(a * (W + 80) + Math.sin(t * .15 + b * 20) * 14, W + 80) - 40, modulo(b * (innerHeight + 80) - defile * f - t * 3 * c, innerHeight + 80) - 40,
        1.4 + 3.4 * c * c, [.45 + .4 * e, .65 + .24 * e, 1], force * (.12 + .4 * e) * (.55 + .45 * Math.sin(t * 1.7 + a * 20)));
    }
    if (pointe && seme) {
      const v = avantPointe ? Math.hypot(pointe[0] - avantPointe[0], pointe[1] - avantPointe[1]) : 0;
      let n = Math.min(5, v * .22) + dt * 7;
      while (n > 0 && eclats.length < 220) { if (Math.random() < n) eclats.push({ x: pointe[0], y: pointe[1], a: Math.random() * 6.28, k: Math.random(), s: 1.4 + 2.6 * Math.random(), n: t }); n--; }
    }
    avantPointe = pointe;
    for (let i = eclats.length - 1; i >= 0; i--) {
      const e = eclats[i], s = t - e.n;
      if (s > .95) { eclats.splice(i, 1); continue; }
      pousse(e.x + Math.cos(e.a) * 60 * s * e.k, e.y - scrollY + Math.sin(e.a) * 60 * s * e.k + 70 * s * s, e.s, [.62, .77, 1], (1 - s / .95) ** 2);
    }
    return new Float32Array(p);
  }

  // ── Les titres : ils se recomposent en arrivant et se défont en sortant, comme une discussion supprimée dans l'application ──
  // Le passage déclenche l'effet, qui va ensuite au bout tout seul : un arrêt au mauvais moment ne laisse jamais un titre en morceaux.
  const titres = $$('.bloc h2, .fin h2').map((e) => ({ e, m: null, etat: 1 })), textesVus = [];
  function defaire(dt) {
    for (const x of titres) {
      const r = x.e.getBoundingClientRect(), loin = r.bottom < -300 || r.top > innerHeight + 200;
      const but = r.top > innerHeight * .86 || r.top < haut - 40 ? 1 : 0;
      if (loin || x.v === undefined) x.v = but;
      else if (x.v !== but) { x.v = borne(x.v + (but ? dt / .7 : -dt / 1.1)); reveil = performance.now(); }
      const v = vapeur && !vapeur.perdu() ? x.v : 0, opacite = v > 0 ? 0 : 1;
      if (opacite !== x.etat) { x.etat = opacite; x.e.style.opacity = opacite; }
      if (loin || !v || v >= 1) continue;
      x.m ||= vapeur.matiere(x.e, W <= 800 ? 4500 : 10000);
      textesVus.push({ m: x.m, th: window.Vapeur.seuil(v), fondu: seg(v, .62, 1), origine: [r.left, r.top] });
    }
  }

  // ── Les barres LED de l'application (ui/common/led-bar.js) : même calcul, le bord bouge en vague et par crans ──
  const barres = $$('.led').map((svg) => ({ svg, rects: $$('rect', svg), pct: +svg.dataset.pct, col: $$('rect', svg).length / 3, vu: '' }));
  function dessinerLed(b, k, t) {
    const cran = Math.floor(t / .17), cle = `${k.toFixed(3)} ${k > 0 ? cran : 0}`;
    if (cle === b.vu) return;
    b.vu = cle;
    const s = cran * .17, plein = Math.round(k * b.pct / 100 * b.col);
    b.rects.forEach((r, i) => {
      const x = i % b.col, y = Math.floor(i / b.col), u = Math.min(1, x / Math.max(1, plein - 1));
      const o = plein && x < plein + 3 ? borne(plein - .5 + 2 * Math.sin(s * 1.8 - y * 1.1) - x + .5) * (.1 + .9 * u * u) * (1 - .3 * Math.max(0, 1 - (plein - x) / 16) * (.5 + .5 * Math.sin(x * .7 - s * 2.6 + y * .9))) : 0;
      r.setAttribute('opacity', o.toFixed(2));
      r.style.fill = u > .7 && o > 0 ? `color-mix(in srgb, var(--lvl) ${Math.round(100 - (u - .7) / .3 * 70)}%, #fff)` : '';
    });
  }

  // ── Ce qui s'anime au passage du trait, sans bloquer la page ──
  const comptes = new Map($$('.compte').map((e) => [e, +e.textContent]));
  const compter = (e, k) => { const v = String(Math.round(comptes.get(e) * k)); if (e.textContent !== v) e.textContent = v; };
  $$('.dialogue p').forEach((p) => { if (p.className === 'ia') p.replaceChildren(...p.textContent.split(' ').flatMap((m) => { const x = document.createElement('span'); x.className = 'lettre'; x.textContent = m; return [x, ' ']; })); });
  const paroles = $$('.dialogue .moi, .dialogue .lettre');
  function animer(t) {
    for (const [e, p] of hauteurs) {
      const y = p.y + haut - courant;                          // position à l'écran, amortie
      if (y > innerHeight + 100 || y + p.h < -100) continue;
      const k = borne((innerHeight * .82 - y) / (Math.min(p.h, innerHeight * .8) * .75 + innerHeight * .12));
      if (e.classList.contains('phases')) barres.forEach((b, i) => { const f = seg(k, i * .3, i * .3 + .38); dessinerLed(b, f, t); compter($('.compte', b.svg.parentNode), f); });
      else if (e.classList.contains('dialogue')) paroles.forEach((m, i) => m.classList.toggle('la', k > .06 + i / paroles.length * .9));
      else $$('.taille', e).forEach((x, i) => { const f = borne(k * 1.5 - i * .14); x.style.setProperty('--k', f.toFixed(3)); compter($('.compte', x), f); });
    }
  }

  // ── Les scènes fixes ──
  const roue = $('.roue'), cartes = $$('.source'), fente = $('.fente'), apercu = $('.apercu'), nomTeinte = $('.nom-teinte');
  let rayonRoue = 0;
  const jouer = {
    // Le trait est la tranche d'une carte. Elle s'ouvre côté dos, se retourne, puis les autres sortent de derrière et la roue tourne.
    // La roue a sa taille dès le début et les cartes la rejoignent une à une par l'arrière, à un pas d'écart : elles ne se coupent jamais.
    sources({ q }) {
      const ouvre = seg(q, .1, .22), tourne = seg(q, .29, .42), pas = 360 / cartes.length, demi = (cartes.length - 1) / 2;
      const sortie = doux(borne((q - .43) / .21)) * pas * (demi - .5), tour = seg(q, .64, .95) * 360;
      const rayon = rayonRoue;
      // De profil, la carte redevient un trait de lumière
      const premiere = mel(270, 180, ouvre) - 180 * tourne, tranche = Math.abs(Math.cos(premiere * Math.PI / 180));
      fente.style.opacity = q > .045 && q < .43 ? borne(1 - tranche * 5) : 0;
      fente.style.transform = `scaleY(${seg(q, .045, .1)})`;
      roue.style.transform = `translateZ(${-rayon}px) rotateX(${-5 * seg(q, .43, .6)}deg) rotateY(${-tour}deg)`;
      cartes.forEach((c, i) => {
        const cote = i <= demi ? 1 : -1, rang = i <= demi ? i : cartes.length - i, avance = i ? sortie - pas * (rang - 1) : 0;
        const angle = i ? cote * (180 - Math.max(0, avance)) : 0, pose = i ? 0 : premiere;
        const face = Math.cos((angle + pose - tour) * Math.PI / 180), loin = Math.cos((angle - tour) * Math.PI / 180);
        c.style.transform = `rotateY(${angle}deg) translateZ(${rayon}px) rotateY(${pose}deg)`;
        c.style.visibility = i ? (avance > 0 ? 'visible' : 'hidden') : q > .1 ? 'visible' : 'hidden';
        // Le contenu s'éteint de profil ; à l'arrière de la roue, il ne reste qu'une carte sombre
        const lisible = Math.round(borne((Math.abs(face) - .12) / .3) * borne((loin + .15) / .4) * 20) / 20, jour = Math.round(mel(.4, 1, borne((loin + .6) / 1.3)) * 25) / 25;
        if (lisible !== c.lisible) { c.lisible = lisible; c.style.setProperty('--lisible', lisible); }      // repeindre seulement quand ça se voit
        if (jour !== c.jour) { c.jour = jour; c.style.setProperty('--jour', jour); }
      });
    },
    couleurs(c, s) {
      let ici = -1;
      carres.forEach((e, i) => { const la = s > etapes[i] - 30; if (la) ici = i; e.classList.toggle('la', la); });
      carres.forEach((e, i) => e.classList.toggle('ici', i === ici));
      for (const b of bandes) { const l = borne(s - b.de, 0, b.long); if (l === b.vu) continue; b.vu = l; for (const x of b.traits) { x.style.display = l > 0 ? '' : 'none'; x.style.strokeDasharray = `${l} 9999`; } }
      const h = ici < 0 ? 158 : Math.round(borne(teinteA(Math.min(s, etapes[etapes.length - 1])), 158, 336));
      if (h !== c.teinte) { c.teinte = h; apercu.style.setProperty('--h', h); }
      const nom = $('b', carres[Math.max(0, ici)]).textContent;
      if (nomTeinte.textContent !== nom) nomTeinte.textContent = nom;
    },
    mots: (c, s, t) => carteMots.dessiner(c, t),
  };

  // ── La carte des mots : la pointe devient un mot, puis on recule jusqu'à voir toute la carte ──
  const carteMots = (() => {
    const d = window.CarteMots, n = d.x.length, noms = $('.noms'), premier = d.noms[0][0], mx = d.x[premier], my = d.y[premier];
    const couleurs = d.h.map((h) => [0, 8, 4].map((k) => { const v = (k + h / 30) % 12; return .62 - .36 * Math.max(-1, Math.min(v - 3, 9 - v, 1)); }));
    const poids = d.x.map((_, i) => Math.pow(1 - i / n, 3)), phases = d.x.map((_, i) => (i * 2.399) % 6.283);
    const cree = (texte, classe) => { const b = document.createElement('b'); b.textContent = texte; b.className = classe; return noms.appendChild(b); };
    const mots = d.noms.map(([i, m], k) => ({ e: cree(m, k ? 'mot-carte' : 'mot-carte premier'), x: d.x[i], y: d.y[i], k, garde: true }));
    const groupes = d.groupes.map(([m, x, y]) => ({ e: cree(m, 'groupe'), x, y, garde: true }));
    let C = [0, 0], EX = 1, EY = 1, cache = [0, 0, 0];        // cache : la zone du texte, où les lumières s'effacent
    const centre = (c) => {
      const l = c.colle.offsetWidth, h = c.h, etroit = W <= 800, texte = $('.propos', c.bloc);
      const bas = etroit ? texte.offsetTop + texte.offsetHeight + 8 : 0;
      C = etroit ? [l / 2, bas + (h - bas) * .5] : [l / 2 + Math.min(l, 1500) * .17, h * .5];
      EX = etroit ? l * .43 : Math.min(l, 1500) * .275;
      cache = etroit ? [-99, W + 99, bas] : [-99, (l - Math.min(l, 1168)) / 2 + 24 + texte.offsetWidth, texte.offsetHeight + 10]; EY = etroit ? (h - bas) * .43 : h * .43;
      if (EX > EY * 1.6) EX = EY * 1.6; else if (EY > EX * 1.5) EY = EX * 1.5;
      return [C[0] + mx * EX, C[1] + my * EY, Math.min(h - 12, C[1] + EY * 1.02)];    // la place du premier mot, et le bas de la carte
    };
    // Le plus petit zoom où chaque mot reste à l'écart de ceux qui passent avant lui : il s'efface juste avant de les toucher
    function ecarter() {
      mots.forEach((m, i) => {
        m.l = m.e.offsetWidth; m.h = m.e.offsetHeight; m.z = 0;
        for (const a of mots.slice(0, i)) m.z = Math.max(m.z, Math.min((m.l + a.l + 22) / 2 / (Math.abs(m.x - a.x) * EX || 1e-3), (m.h + a.h + 8) / 2 / (Math.abs(m.y - a.y) * EY || 1e-3)));
      });
    }
    // Garde les noms qui ne se marchent pas dessus, les plus gros groupes d'abord
    function trier(liste, z) {
      const pris = [];
      for (const o of liste) {
        const l = o.e.offsetWidth + 14, h = o.e.offsetHeight + 6, x = o.x * EX * z - l / 2, y = o.y * EY * z - h / 2;
        o.l = o.e.offsetWidth; o.h = o.e.offsetHeight;
        o.garde = !pris.some((p) => x < p[2] && x + l > p[0] && y < p[3] && y + h > p[1]) && (z > 1 || (C[0] + x > 4 && C[0] + x + l < W - 4));
        if (o.garde) pris.push([x, y, x + l, y + h]);
      }
    }
    return {
      centre,
      mesurer() { ecarter(); trier(groupes, 1); },
      dessiner(c, t) {
        const q = c.q, recul = seg(q, .13, .7), z = Math.exp(mel(Math.log(26), 0, recul)), ouvert = seg(q, .08, .2), fin = 1 - seg(q, .985, 1) * .15;
        const haut0 = c.colle.getBoundingClientRect().top;    // le premier mot ne bouge pas : on recule autour de lui
        const X = (x) => C[0] + (x - mx) * EX * z + mx * EX, Y = (y) => haut0 + C[1] + (y - my) * EY * z + my * EY;
        const p = [], traits = [], xs = new Float32Array(n), ys = new Float32Array(n), Hv = innerHeight;
        const taille = mel(2.6, 1, recul), dehors = (i) => xs[i] < -60 || xs[i] > W + 60 || ys[i] < -60 || ys[i] > Hv + 60;
        for (let i = 0; i < n; i++) { const f = phases[i]; const v = i === premier ? 0 : 1.6; xs[i] = X(d.x[i]) + Math.sin(t * .5 + f) * v; ys[i] = Y(d.y[i]) + Math.cos(t * .43 + f * 2) * v; }
        // Les lumières s'effacent sous le texte, et tout près du premier mot tant qu'il tient toute la place
        const libre = (x, y) => Math.max(borne((x - cache[1]) / 90), borne((y - haut0 - cache[2]) / 70)), pres = 170 * (1 - recul);
        const voile = (i) => (.05 + .95 * libre(xs[i], ys[i])) * (pres < 1 || i === premier ? 1 : borne((Math.hypot(xs[i] - xs[premier], ys[i] - ys[premier]) - pres * .6) / (pres * .4)));
        for (let i = 0; i < n; i++) {
          if (dehors(i) || i === premier) continue;
          const [r, v, b] = couleurs[i], a = voile(i) * ouvert * fin * (.82 + .18 * Math.sin(t * 1.3 + phases[i] * 3)), s = (3.4 + 5 * poids[i]) * taille;
          p.push(xs[i], ys[i], s * 6.5, r * a * .2, v * a * .2, b * a * .2, xs[i], ys[i], s * 1.7, (r * .6 + .4) * a, (v * .6 + .4) * a, (b * .6 + .4) * a);
        }
        // Le premier mot reste la lumière principale : il a la taille de la pointe, puis celle d'une étoile
        const [r, v, b] = couleurs[premier], e = seg(q, .05, .1) * fin, k = 1 - recul, s = mel(16, 120, k), o = mel(0, 1, recul);
        const lueur = [mel(.3, r, o), mel(.55, v, o), mel(1, b, o)];
        for (const [l, a] of [[2.6, .08], [1.8, .1], [1.2, .14], [.8, .2], [.5, .3], [.3, .4]]) p.push(xs[premier], ys[premier], s * l, ...lueur.map((x) => x * a * e));
        p.push(xs[premier], ys[premier], mel(7, 20, k), e, e, e);
        const f = ouvert * fin * mel(.3, .13, recul);
        for (let i = 0; i < d.liens.length; i += 2) {
          const a = d.liens[i], b2 = d.liens[i + 1];
          if (dehors(a) && dehors(b2)) continue;
          const court = 1 - borne((Math.hypot(xs[a] - xs[b2], ys[a] - ys[b2]) - 120) / 200);
          if (!court) continue;
          for (const j of [a, b2]) { const g2 = f * court * voile(j); traits.push(xs[j], ys[j], 1, couleurs[j][0] * g2, couleurs[j][1] * g2, couleurs[j][2] * g2); }
        }
        const place = (m, op) => {
          op = m.garde ? op : 0;
          if (op !== m.op) { m.op = op; m.e.style.opacity = op.toFixed(2); }
          if (op > 0) m.e.style.transform = `translate(${(X(m.x) - m.l / 2).toFixed(1)}px, ${(Y(m.y) - haut0 + (m.k === undefined ? -m.h / 2 : mel(16, 30, k))).toFixed(1)}px)`;
        };
        for (const m of mots) {
          const x = X(m.x), y = Y(m.y) - haut0, bord = borne(Math.min(x - m.l / 2 - 8, W - 8 - x - m.l / 2) / 40) * borne((y - 30) / 40) * borne((c.h - 50 - y) / 40) * libre(x - m.l / 2 - 20, y + haut0);
          place(m, m.k ? seg(q, .16, .26) * borne((z / m.z - 1.02) / .25) * bord * (1 - seg(q, .56, .62)) : seg(q, .07, .13) * (1 - seg(q, .56, .62)));
        }
        groupes.forEach((m, i) => place(m, seg(q, .62 + i * .003, .7 + i * .003)));
        return { points: p, traits: new Float32Array(traits) };
      },
    };
  })();
  const joindre = (a, b) => { if (!b || !b.length) return a; const r = new Float32Array(a.length + b.length); r.set(b); r.set(a, b.length); return r; };

  // ── Une image ──
  // La lumière de la page prend la couleur du carré atteint, puis redevient bleue
  const BLEU = [.09, .30, 1], teinteLum = [...BLEU];
  let visee = BLEU;
  const rvb = (h) => [0, 8, 4].map((n) => { const k = (n + h / 30) % 12; return .5 - .45 * Math.max(-1, Math.min(k - 3, 9 - k, 1)); });
  // Une teinte par endroit du trait : elle glisse d'un carré au suivant, puis revient au bleu
  function teinteA(s) {
    const n = etapes.length - 1, h = (i) => +carres[i].dataset.teinte;
    if (s <= etapes[0] - 90) return 219;
    if (s < etapes[0]) return mel(219, h(0), doux((s - etapes[0] + 90) / 90));
    if (s >= etapes[n]) return mel(h(n), 219, doux(borne((s - etapes[n] - 60) / 260)));
    let i = 0; while (s >= etapes[i + 1]) i++;
    return mel(h(i), h(i + 1), doux(borne((s - etapes[i]) / (etapes[i + 1] - etapes[i]))));
  }
  let courant = 0, derniere = 0, tourne = false, reveil = 0, etat = '';
  function image(maintenant) {
    const dt = Math.min(.05, (maintenant - derniere) / 1000 || .016), t = maintenant / 1000, cible = scrollY;
    derniere = maintenant;
    // Le défilement est amorti : un cran de molette devient un geste continu
    courant = Math.abs(cible - courant) < .3 ? cible : mel(courant, cible, 1 - Math.exp(-dt * 8));
    const p = borne(courant / finScene), dansScene = Math.min(courant, scrollY) < finScene;
    const vap = borne((p - .04) / .56);

    const montre = p <= .04 || (p < .5 && vapeur.perdu()) ? 'titre' : 'vapeur';
    if (montre !== etat) { etat = montre; titre.style.visibility = montre === 'titre' ? '' : 'hidden'; }
    indice.style.opacity = 1 - seg(p, .01, .06);
    suite.style.setProperty('--v', seg(p, .8, .96));
    suite.classList.toggle('actif', p > .8);

    const trace = seg(p, .68, .84), h = colle.getBoundingClientRect().top;
    const filVu = dansScene && trace > 0;
    $('.fil').style.display = filVu ? 'block' : 'none';
    let pointe = null, seme = true;
    visee = BLEU;
    if (filVu) { const q = filPlume.jusqua((ligne.x1 - ligne.x0) * trace, borne(trace * 6)); pointe = [q[0], q[1] + h + scrollY]; }
    textesVus.length = 0;
    let carte = null;
    if (dansScene) { $('.trait').style.display = 'none'; for (const c of scenes) c.svg.style.display = 'none'; }
    else {
      // La pointe vise d'abord le trait du haut, puis un peu plus bas que le milieu de l'écran
      const s = longueurA(courant + mel(Hc * .36, vise(), borne((courant - finScene) / 500)));
      // Une seule plume à la fois : celle de la scène fixe à l'écran, sinon celle de la page
      const scene = scenes.find((c) => scrollY > c.y - innerHeight && scrollY < c.y + c.reste + innerHeight);
      let decale = 0, debut = 0, tete = 1, eclat = 1;
      for (const c of scenes) {
        if (scrollY >= c.y) decale += Math.min(c.reste, scrollY - c.y);
        c.q = avancee(c);
        if (!c.nCentre || c.q <= .04) continue;
        // Le trait est aspiré par la carte ou le mot qu'il vient d'ouvrir, puis en repart
        debut = c.q < .5 ? mel(Math.max(debut, c.sHaut - 160), c.sCentre, seg(c.q, .045, .1)) : c.sSortie;
        if (c.q < .5) { tete = 1 - seg(c.q, .06, .11); eclat = c.q < .1 ? 1 : 0; } else { tete = borne((s - c.sSortie) / 40); eclat = s > c.sSortie ? 1 : 0; }
      }
      const h = teinteA(s), active = scene ? scene.plume : plumes[0];
      active.teinter(h);
      const bout = active.jusqua(s, eclat, debut, tete);
      $('.trait').style.display = scene ? 'none' : 'block';
      if (!scene) active.placer(0, decale);
      for (const c of scenes) c.svg.style.display = c === scene ? 'block' : 'none';
      seme = tete * eclat > .05;
      pointe = seme || scene ? [bout[0], bout[1] + haut + decale] : null;
      if (h !== 219) visee = rvb(h);

      const z = bout[1], k = z > zone.b ? 1 : z > zone.y ? borne((bout[0] - zone.x) / zone.l) : 0;
      if (Math.abs(z - zone.y) < innerHeight * 2) plumes[1].jusqua(s);
      graphe.style.setProperty('--k', k);
      gradins.forEach((g, i) => g.classList.toggle('atteint', i === (k === 0 ? 0 : k < .25 ? 1 : 2)));
      if (scene) carte = jouer[scene.nom](scene, s, t);
      animer(t);
    }
    defaire(dt);
    for (let i = 0; i < 3; i++) teinteLum[i] = mel(teinteLum[i], visee[i], 1 - Math.exp(-dt * 5));
    if (vapeur && !vapeur.perdu()) {
      const force = seg(p, .6, .86), r = titre.getBoundingClientRect(), y = pointe ? pointe[1] - scrollY : innerHeight * .45, x = pointe ? pointe[0] : W / 2;
      vapeur.dessiner({
        th: p <= .04 ? -1 : window.Vapeur.seuil(vap), pose: borne((p - .4) / .42), fondu: seg(p, .8, .93), origine: [r.left, r.top],
        ligne: [ligne.x0 - r.left, ligne.x1 - r.left, ligne.y + h - r.top],
        lueur: { x: mel(W / 2, x, force), y: mel(innerHeight * .5, y, force), force: mel(.1, .27, force), rvb: teinteLum },
        points: joindre(lumiere(force > .5 ? pointe : null, mel(.25, 1, force), courant, t, dt, seme), carte && carte.points), traits: carte ? carte.traits : [], textes: textesVus,
      }, t);
    }
    // À l'arrêt, une image sur trois suffit pour la poussière
    if (cible !== courant) reveil = maintenant;
    // Après 20 s sans rien faire, plus aucune image : pile et ventilateur au repos
    if (maintenant - reveil > 20000) { tourne = false; return; }
    const suivant = () => { if (tourne) requestAnimationFrame(image); };
    if (maintenant - reveil < 900) suivant(); else setTimeout(suivant, 34);
  }
  const demarrer = () => { reveil = performance.now(); if (!tourne && !document.hidden) { tourne = true; requestAnimationFrame(image); } };

  function preparer() {
    W = largeur = racine.clientWidth;
    racine.style.setProperty('--haut', `${entete.offsetHeight}px`);
    haut = recit.getBoundingClientRect().top + scrollY;
    if (calme) return;
    titre.style.visibility = ''; etat = '';
    Hc = colle.offsetHeight;
    finScene = scene.offsetHeight - Hc;
    for (const x of titres) { if (x.m) vapeur.oublier(x.m); x.m = null; }
    const img = vapeur.mesurer(), t = titre.getBoundingClientRect(), c = colle.getBoundingClientRect();
    ligne = { x0: t.left - c.left + img.x0 - 40, x1: t.left - c.left + img.x1 + 40, y: Math.round(Hc * .3) };
    if (W <= 800) { ligne.x0 = 28; ligne.x1 = W - 58; }
    const fil = $('.fil'), long = ligne.x1 - ligne.x0;
    fil.setAttribute('viewBox', `0 0 ${W} ${Hc}`);
    filPlume = plume(fil);
    filPlume.charger(Array.from({ length: 101 }, (_, i) => [ligne.x0 + long * i / 100, ligne.y, long * i / 100]), `M${ligne.x0} ${ligne.y}L${ligne.x1} ${ligne.y}`);
    retracer();
  }
  function retracer() { tracer(); demarrer(); }

  // ── Apparitions, extraits et trailer ──
  const guetteur = new IntersectionObserver((vus) => vus.forEach(({ target, isIntersecting }) => {
    if (isIntersecting) { target.classList.add('vu'); guetteur.unobserve(target); }
  }), { rootMargin: '0px 0px -7% 0px' });
  // Les textes arrivent mot à mot, comme l'IA les écrit
  function parMots(e) {
    const textes = document.createTreeWalker(e, NodeFilter.SHOW_TEXT), liste = [];
    while (textes.nextNode()) if (!textes.currentNode.parentElement.closest('.plus')) liste.push(textes.currentNode);
    let n = 0;
    for (const texte of liste) texte.replaceWith(...texte.nodeValue.split(/(\s+)/).filter(Boolean).map((m) => {
      if (/^\s+$/.test(m)) return m;
      const x = document.createElement('span'); x.className = 'mot'; x.textContent = m; x.style.setProperty('--n', n++);
      return x;
    }));
  }
  const recits = $$('.bloc .propos > p, .bloc .propos > ul li');
  $$('.bloc .propos > p, .bloc .propos > ul, .bloc .carte-vue, .bloc .tuile, .fin > *:not(h2)').forEach((e) => guetteur.observe(e));
  const cadre = $('.trailer'), film = $('video', cadre);
  $$('.voir').forEach((b) => b.addEventListener('click', (e) => { e.preventDefault(); cadre.showModal(); film.play().catch(() => {}); }));
  cadre.addEventListener('close', () => film.pause());
  cadre.addEventListener('click', (e) => { if (e.target === cadre) cadre.close(); });

  document.fonts.ready.then(() => {
    if (!calme) { try { vapeur = window.Vapeur.creer($('.lumiere'), titre); } catch (e) { /* pas de WebGL : la page reste fixe */ } }
    if (!vapeur) { racine.classList.remove('anime'); racine.classList.add('fixe'); return; }
    racine.classList.remove('fixe');
    recits.forEach(parMots);
    racine.classList.add('anime', 'pret');
    // La carte graphique peut reprendre la main (mise en veille, trop d'onglets) : on garde le titre, puis on repart.
    const toile = $('.lumiere');
    toile.addEventListener('webglcontextlost', (e) => e.preventDefault());
    toile.addEventListener('webglcontextrestored', () => { vapeur = window.Vapeur.creer(toile, titre); titres.forEach((x) => { x.m = null; }); preparer(); });
    preparer();
    courant = scrollY;
    for (const geste of ['scroll', 'pointermove', 'pointerdown', 'keydown']) addEventListener(geste, demarrer, { passive: true });
    document.addEventListener('visibilitychange', () => { if (document.hidden) tourne = false; else demarrer(); });
    // La barre d'adresse des téléphones change la hauteur : on ne refait tout que si la largeur change.
    addEventListener('resize', () => { if (racine.clientWidth !== largeur || (W > 800 && Math.abs(colle.offsetHeight - Hc) > 2)) preparer(); });
    // Une question qui s'ouvre change la hauteur à chaque image : on attend qu'elle soit posée pour refaire le trait, une seule fois.
    let premier = true, attente = 0;
    new ResizeObserver(() => { if (premier) { premier = false; return; } clearTimeout(attente); attente = setTimeout(retracer, 140); }).observe(recit);
  });
})();
