// États animés de WishAI (réflexion, recherche, mémoire…), dessinés en canvas.
// WishState.create(genre, { label }) renvoie une pastille prête à insérer.
(function () {
  'use strict';

  const TAU = Math.PI * 2;
  const COLD = [76, 141, 255], WHITE = [238, 244, 255];
  let BLUE = COLD, PALE = [141, 180, 255];              // suivent la teinte de l'IA (--h)
  const hsl = (h, l) => [0, 8, 4].map(n => { const k = (n + h / 30) % 12; return Math.round(255 * (l - Math.min(l, 1 - l) * Math.max(-1, Math.min(k - 3, 9 - k, 1)))); });

  const mix = (a, b, t) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
  const rgba = (c, a) => 'rgba(' + c[0] + ',' + c[1] + ',' + c[2] + ',' + Math.max(0, Math.min(1, a)) + ')';
  const tone = t => t < 0.5 ? mix(BLUE, PALE, t * 2) : mix(PALE, WHITE, t * 2 - 1);
  const bell = (x, c, w) => Math.exp(-((x - c) * (x - c)) / (w * w));

  function dot(g, x, y, r, color, alpha) {
    g.fillStyle = rgba(color, alpha);
    g.beginPath(); g.arc(x, y, Math.max(0, r), 0, TAU); g.fill();
  }
  function line(g, x1, y1, x2, y2, color, alpha, width) {
    g.strokeStyle = rgba(color, alpha); g.lineWidth = width; g.lineCap = 'round';
    g.beginPath(); g.moveTo(x1, y1); g.lineTo(x2, y2); g.stroke();
  }
  // Réflexion : un atome, trois orbites discrètes qui pivotent, trois électrons
  // avec une traînée, un noyau plein qui bat.
  const TRAIL = 12;
  function think(g, t, w) {
    const c = w / 2, u = c / 13.2, a = 11 * u, b = 4.3 * u;       // orbite + électron = 12,75 : rien ne touche le bord
    const at = (k, th) => {
      const phi = t * 0.35 + k * Math.PI / 3, x = a * Math.cos(th), y = b * Math.sin(th);
      return [c + x * Math.cos(phi) - y * Math.sin(phi), c + x * Math.sin(phi) + y * Math.cos(phi)];
    };
    g.strokeStyle = rgba(PALE, 0.42); g.lineWidth = 1.2 * u;
    for (let k = 0; k < 3; k++) { g.beginPath(); g.ellipse(c, c, a, b, t * 0.35 + k * Math.PI / 3, 0, TAU); g.stroke(); }
    for (let k = 0; k < 3; k++) {
      const th = t * (2.6 + k * 0.45) + k * 2.1;
      for (let q = TRAIL; q >= 0; q--) {                          // de la queue vers la tête
        const f = q / TRAIL, [x, y] = at(k, th - f * 0.62);
        dot(g, x, y, (1.75 - 1.15 * f) * u, mix(WHITE, BLUE, Math.min(1, f * 1.5)), q ? 0.55 * (1 - f) + 0.08 : 1);
      }
    }
    const beat = 0.5 + 0.5 * Math.sin(t * 3.4);
    dot(g, c, c, (2.2 + 0.5 * beat) * u, WHITE, 1);
    dot(g, c, c, (2.2 + 0.5 * beat) * u, BLUE, 0.3 * (1 - beat));   // au creux du battement, il se teinte
  }
  // Refroidissement : un thermomètre. Le liquide descend et passe de l'orange au bleu, puis remonte en douceur.
  const HOT = [255, 122, 0], PERIOD = 5;
  function cool(g, t) {
    const heat = 0.5 - 0.5 * Math.cos((t - 0.6) * TAU / PERIOD);
    const color = mix(COLD, HOT, heat), top = 19 - 12.5 * heat;    // niveau du liquide, dans un dessin de 32 x 32
    const x = 14, bulb = 24.2;
    dot(g, x, bulb, 7.2 + 0.5 * Math.sin(t * 3.4), color, 0.2);     // lueur du réservoir

    g.strokeStyle = rgba(PALE, 0.75); g.lineWidth = 1.4;            // verre : tube arrondi et réservoir d'un seul trait
    g.beginPath();
    g.arc(x, 5, 3.2, Math.PI, 0);
    g.arc(x, bulb, 5.4, -0.935, Math.PI + 0.935);
    g.closePath(); g.stroke();

    line(g, x, bulb, x, top, color, 1, 2.8);
    dot(g, x, bulb, 3.5, color, 1);
    dot(g, x - 1.2, bulb - 1.2, 0.8, WHITE, 0.85);                  // reflet

    for (let i = 0; i < 4; i++) {                                   // graduations : allumées sous le niveau
      const y = 6.5 + i * 3.8, on = Math.max(0, Math.min(1, (y - top) / 2.5 + 0.5));
      line(g, 20.5, y, i % 2 ? 23 : 25, y, mix(PALE, color, on), 0.35 + 0.6 * on, 1.3);
    }
  }

  // Points répartis également sur une sphère ; elle tourne pendant qu'une lumière la balaie
  const GLOBE = Array.from({ length: 44 }, (_, i) => {
    const y = 1 - (i + 0.5) / 22, r = Math.sqrt(1 - y * y), a = i * 2.39996;
    return [Math.cos(a) * r, y, Math.sin(a) * r];
  });
  function web(g, t, w) {
    const c = w / 2, R = w * 0.43, cos = Math.cos(t * 0.8), sin = Math.sin(t * 0.8), scan = Math.sin(t * 1.5) * 1.15;
    const halo = g.createRadialGradient(c, c, 0, c, c, w / 2);
    halo.addColorStop(0, rgba(BLUE, 0.28)); halo.addColorStop(1, rgba(BLUE, 0));
    g.fillStyle = halo; g.fillRect(0, 0, w, w);
    for (const [x, y, z] of GLOBE) {
      const X = x * cos + z * sin, near = (z * cos - x * sin + 1) / 2;       // near : 0 derrière, 1 devant
      const Y = y * 0.95 - (near - 0.5) * 0.3;                              // axe un peu penché
      const lit = bell(y, scan, 0.3);
      dot(g, c + X * R, c + Y * R, 0.45 + near * 0.65 + lit * near * 0.7, tone(near * 0.4 + lit * 0.6), 0.12 + near * 0.55 + lit * near * 0.4);
    }
  }

  // Mémoire : des souvenirs reliés en 3D s'allument tour à tour
  const NET = Array.from({ length: 14 }, (_, i) => {
    const y = 1 - (i + 0.5) / 7, r = Math.sqrt(1 - y * y), a = i * 2.39996;
    return [Math.cos(a) * r, y, Math.sin(a) * r];
  });
  const LINKS = NET.flatMap((a, i) => NET.map((b, j) => [i, j, Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2])]))
    .filter(([i, j, d]) => i < j && d < 1.08);
  function memory(g, t, w) {
    const c = w / 2, R = w * 0.4, cos = Math.cos(t * 0.55), sin = Math.sin(t * 0.55);
    const pts = NET.map(([x, y, z], i) => [c + (x * cos + z * sin) * R, c + y * R, (z * cos - x * sin + 1) / 2,
      Math.pow(Math.max(0, Math.sin(t * 2 - i * 1.9)), 5)]);
    for (const [i, j] of LINKS) {
      const a = pts[i], b = pts[j];
      line(g, a[0], a[1], b[0], b[1], PALE, 0.1 + (a[2] + b[2]) * 0.16 + Math.max(a[3], b[3]) * 0.25, 0.8);
    }
    for (const [x, y, near, lit] of pts) {
      dot(g, x, y, 3.6, BLUE, lit * 0.35);
      dot(g, x, y, 0.9 + near * 0.7 + lit * 0.5, mix(BLUE, WHITE, Math.min(1, near * 0.6 + lit)), 0.35 + near * 0.5 + lit * 0.3);
    }
  }

  const KINDS = {
    think:  { draw: think,  w: 30, h: 30, label: tr('Réflexion…') },
    web:    { draw: web,    w: 32, h: 32, label: tr('Recherche sur le web…') },
    memory: { draw: memory, w: 32, h: 32, label: tr('Recherche dans la mémoire…') },
    cool:   { draw: cool,   w: 32, h: 32, label: tr('Pause : le PC refroidit…') },
  };

  const live = new Set();
  let raf = 0;
  const still = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches ||
    document.getElementById('app')?.dataset.fxThink === '0';

  function paint(item, t) {
    const { g, kind } = item;
    const h = parseFloat(getComputedStyle(item.el).getPropertyValue('--h'));
    BLUE = h >= 0 ? hsl(h, 0.65) : COLD; PALE = h >= 0 ? hsl(h, 0.78) : [141, 180, 255];
    g.clearRect(0, 0, kind.w, kind.h);
    kind.draw(g, t, kind.w);
  }
  function frame(now) {
    raf = 0;
    const frozen = still();
    for (const item of live) {
      if (!item.el.isConnected) { if (item.seen) live.delete(item); continue; }
      item.seen = true;
      // Panneau fermé ou onglet caché : rien à dessiner
      if (item.el.closest('[inert], [hidden]') || (frozen && item.frozen)) continue;
      item.frozen = frozen;
      // La vitesse des effets du chat agit ici ; 60 % = rythme nominal
      paint(item, frozen ? 0.6 : now / 1000 * ((window.__vapSpeed || 0.6) / 0.6));
    }
    if (live.size) raf = requestAnimationFrame(frame);
  }

  function create(name, opts = {}) {
    const kind = KINDS[name];
    const el = document.createElement('div');
    el.className = 'ws ws-' + name;
    el.setAttribute('role', 'status');

    const cv = document.createElement('canvas');
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    cv.width = kind.w * dpr; cv.height = kind.h * dpr;
    cv.style.width = kind.w + 'px'; cv.style.height = kind.h + 'px';
    cv.setAttribute('aria-hidden', 'true');
    el.appendChild(cv);

    const text = opts.label ?? kind.label;
    if (text) {
      const span = document.createElement('span');
      span.className = 'ws-label';
      span.textContent = text;
      el.appendChild(span);
    }

    const g = cv.getContext('2d');
    g.scale(dpr, dpr);
    const item = { el, g, kind, seen: false };
    paint(item, 0.6);
    live.add(item);
    if (!raf) raf = requestAnimationFrame(frame);
    return el;
  }

  // Streaming : seuls les caractères qui viennent d'arriver se condensent. La réponse est
  // redessinée à chaque token, donc chaque morceau reprend son animation là où elle en était.
  // `duration` renvoie la durée en ms, ou 0 quand l'effet est coupé.
  function condenser(body, duration) {
    let marks = [], seen = 0;
    return function () {
      const ms = duration(), now = performance.now();
      if (!ms) return;
      const total = body.textContent.length;
      if (total > seen) marks.push({ from: seen, t: now });
      seen = total;
      marks = marks.filter(m => now - m.t < ms);
      if (!marks.length) return;

      const walker = document.createTreeWalker(body, NodeFilter.SHOW_TEXT), nodes = [];
      let node, at = 0;
      while ((node = walker.nextNode())) { nodes.push([node, at]); at += node.length; }
      for (const [text, start] of nodes) {
        for (let i = marks.length - 1; i >= 0; i--) {         // de la fin vers le début : les positions restent justes
          const from = Math.max(0, marks[i].from - start);
          const to = Math.min(text.length, (i + 1 < marks.length ? marks[i + 1].from : total) - start);
          if (from >= to) continue;
          const range = document.createRange(); range.setStart(text, from); range.setEnd(text, to);
          const span = document.createElement('span');
          span.className = 'tok';
          span.style.animationDuration = ms + 'ms';
          span.style.animationDelay = (marks[i].t - now) + 'ms';
          range.surroundContents(span);
        }
      }
    };
  }

  // Dessine un état à l'instant t dans un canvas de 32 × 32
  const draw = (name, g, t) => { const k = 32 / KINDS[name].w; g.scale(k, k); KINDS[name].draw(g, t, KINDS[name].w); };

  window.WishState = { create, condenser, draw, kinds: Object.keys(KINDS) };
})();
