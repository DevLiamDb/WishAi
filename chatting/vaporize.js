// ════════════════════════════════════════════════════════════════
//  WishAI — effet « vaporisation » (WebGL, sans dépendance)
//  1. Découpe organique : bruit fractal à 4 octaves → frontière irrégulière
//     qui grignote l'élément comme de la brume, de la droite vers la gauche.
//  2. Lisière incandescente : les pixels proches du front virent au bleu lumineux.
//  3. Particules : chacune hérite de la couleur réelle de son pixel, la garde au
//     décollage, puis glisse vers un duo bleu / bleu pâle.
//  4. Mouvement : champ de « curl noise » (calculé dans le vertex shader), donc des
//     voisines qui suivent des courants cohérents, plus un léger tourbillon.
//  Fluidité :
//  - contextes WebGL et shaders gardés dans une petite réserve, préparée au repos :
//    plus de compilation (≈ 200 ms) au premier clic ;
//  - la première image est dessinée avant de masquer l'élément : aucun clignement ;
//  - le front couvre tout l'élément (et seulement lui) : l'effet démarre au clic
//    et finit à temps, sans temps mort ;
//  - progression adoucie (départ vif, fin lente) ;
//  - opts.onCleared(ms) : appelé quand l'élément a entièrement disparu
//    (il ne reste que des particules), pour enchaîner la suite au bon moment.
//  Mouvement réduit ou WebGL absent : fondu simple.
// ════════════════════════════════════════════════════════════════
(function () {
  'use strict';

  const PAD = 110;          // marge autour de l'élément (px CSS) pour la dérive
  const DURATION = 900;     // ms à 100 % (1,5 s à la vitesse par défaut)
  const LIFE = 0.38;        // durée de vie d'une particule, en unités de seuil
  const RIM = 0.16;         // largeur de la lisière incandescente
  const MAX_PARTICLES = 1600;
  const EASE = 1.6;         // départ vif, fin lente
  const POOL_MAX = 3;
  const T_CLEARED = (1 + RIM) / (1 + LIFE + RIM);                // seuil où l'élément n'existe plus
  const LIN_CLEARED = 1 - Math.pow(1 - T_CLEARED, 1 / EASE);     // même moment, en temps réel

  const NOISE = `
    uniform vec4 u_box;                       // l'élément dans le canvas (uv) : x, y, largeur, hauteur
    float hash(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
    float vnoise(vec2 p){
      vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
      float a = hash(i), b = hash(i + vec2(1.0, 0.0)), c = hash(i + vec2(0.0, 1.0)), d = hash(i + vec2(1.0, 1.0));
      return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
    }
    float fbm(vec2 p){                       // bruit fractal, 4 octaves
      float v = 0.0, a = 0.5;
      for (int i = 0; i < 4; i++) { v += a * vnoise(p); p = p * 2.03 + vec2(17.1, 9.2); a *= 0.5; }
      return v / 0.9375;
    }
    float front(vec2 uv, vec2 size){          // 0 = brûle en premier, 1 = en dernier
      vec2 e = clamp((uv - u_box.xy) / u_box.zw, 0.0, 1.0);
      float n = clamp((fbm(uv * size * 0.045) - 0.28) / 0.44, 0.0, 1.0);
      return clamp(mix(n, 1.0 - e.x, 0.4), 0.0, 1.0);   // de la droite vers la gauche
    }
    float cn(vec2 p){ return vnoise(p) + 0.5 * vnoise(p * 2.1 + 3.7); }
    vec2 curl(vec2 p){                        // champ sans divergence : courants cohérents
      float e = 0.01;
      float dy = cn(p + vec2(0.0, e)) - cn(p - vec2(0.0, e));
      float dx = cn(p + vec2(e, 0.0)) - cn(p - vec2(e, 0.0));
      return vec2(dy, -dx) / (2.0 * e);
    }
  `;

  const CARD_VS = `
    attribute vec2 a_pos; varying vec2 v_uv;
    void main(){ v_uv = vec2(a_pos.x * 0.5 + 0.5, 0.5 - a_pos.y * 0.5); gl_Position = vec4(a_pos, 0.0, 1.0); }`;

  const CARD_FS = `
    precision mediump float;
    uniform sampler2D u_tex; uniform float u_th; uniform vec2 u_size; varying vec2 v_uv;
    ${NOISE}
    void main(){
      vec4 t = texture2D(u_tex, v_uv);
      float d = front(v_uv, u_size) - u_th;
      if (d < 0.0) { gl_FragColor = vec4(0.0); return; }          // déjà vaporisé
      float g = 1.0 - smoothstep(0.0, ${RIM.toFixed(3)}, d);        // lisière
      vec3 hot = mix(vec3(0.30, 0.55, 1.0), vec3(0.85, 0.92, 1.0), g * g);
      gl_FragColor = vec4(t.rgb + hot * g * t.a, t.a);
    }`;

  const PART_VS = `
    attribute vec2 a_uv; attribute vec4 a_col; attribute vec2 a_rnd;
    uniform float u_th; uniform vec2 u_size; uniform float u_dpr; varying vec4 v_col;
    ${NOISE}
    void main(){
      float age = (u_th - front(a_uv, u_size)) / ${LIFE.toFixed(3)};
      if (age <= 0.0 || age >= 1.0) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); gl_PointSize = 0.0; v_col = vec4(0.0); return; }
      vec2 p = a_uv * u_size;
      vec2 center = u_size * 0.5;
      float reach = (26.0 + 52.0 * a_rnd.x) * age;                // distance totale parcourue
      for (int i = 0; i < 4; i++) {                                 // vapeur : 4 pas d'advection dans le champ
        vec2 c = curl(p * 0.02 + vec2(float(i) * 0.7, 0.0));
        vec2 flow = normalize(c + vec2(1e-4)) * 0.9;
        vec2 r = p - center;
        vec2 swirl = normalize(vec2(-r.y, r.x) + vec2(1e-4)) * 0.45; // tourbillon
        vec2 lift = vec2(0.25, -0.75);                               // montée
        p += (flow + swirl + lift) * (reach * 0.25);
      }
      vec3 duo = mix(vec3(0.30, 0.55, 1.0), vec3(0.85, 0.92, 1.0), a_rnd.y);
      float t = smoothstep(0.04, 0.40, age);                         // couleur d'origine, puis duo du projet
      vec3 col = mix(a_col.rgb, duo * 1.25, t);
      float alpha = a_col.a * (1.0 - smoothstep(0.50, 1.0, age));
      v_col = vec4(col * alpha, alpha);
      gl_PointSize = max(1.5, (1.6 + a_rnd.x * 1.6) * u_dpr * (1.0 - 0.45 * age));
      gl_Position = vec4(p.x / u_size.x * 2.0 - 1.0, 1.0 - p.y / u_size.y * 2.0, 0.0, 1.0);
    }`;

  const PART_FS = `
    precision mediump float; varying vec4 v_col;
    void main(){ float d = length(gl_PointCoord - 0.5); gl_FragColor = v_col * smoothstep(0.5, 0.1, d); }`;

  function reducedMotion() {
    return window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  }

  function compile(gl, type, src) {
    const s = gl.createShader(type);
    gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  }
  function program(gl, vs, fs) {
    const p = gl.createProgram();
    gl.attachShader(p, compile(gl, gl.VERTEX_SHADER, vs));
    gl.attachShader(p, compile(gl, gl.FRAGMENT_SHADER, fs));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    return p;
  }

  // ── Réserve de contextes : shaders compilés une fois, emplacements en cache ──
  const pool = [];
  function createRig() {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 1;
    canvas.setAttribute('aria-hidden', 'true');
    const gl = canvas.getContext('webgl', { alpha: true, premultipliedAlpha: true, antialias: false });
    if (!gl) throw new Error('webgl indisponible');
    const card = program(gl, CARD_VS, CARD_FS), part = program(gl, PART_VS, PART_FS);
    const U = (p, n) => gl.getUniformLocation(p, n), A = (p, n) => gl.getAttribLocation(p, n);
    const rig = {
      canvas, gl, card, part,
      cu: { tex: U(card, 'u_tex'), th: U(card, 'u_th'), size: U(card, 'u_size'), box: U(card, 'u_box') },
      pu: { th: U(part, 'u_th'), size: U(part, 'u_size'), dpr: U(part, 'u_dpr'), box: U(part, 'u_box') },
      ca: { pos: A(card, 'a_pos') },
      pa: { uv: A(part, 'a_uv'), col: A(part, 'a_col'), rnd: A(part, 'a_rnd') },
      tex: gl.createTexture(), quad: gl.createBuffer(), pbuf: gl.createBuffer(),
    };
    gl.bindTexture(gl.TEXTURE_2D, rig.tex);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.enable(gl.BLEND);
    // Forcer la compilation réelle (certains pilotes la reportent au premier dessin)
    gl.useProgram(card); gl.useProgram(part);
    return rig;
  }
  function takeRig() {
    while (pool.length) {
      const rig = pool.pop();
      if (!rig.gl.isContextLost()) return rig;
    }
    return createRig();
  }
  function releaseRig(rig) {
    rig.canvas.remove();
    if (pool.length < POOL_MAX && !rig.gl.isContextLost()) {
      const gl = rig.gl;
      gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
      pool.push(rig);
    } else {
      const ext = rig.gl.getExtension('WEBGL_lose_context');
      if (ext) ext.loseContext();
    }
  }

  // ── Icônes en masque CSS (.ico) : on garde l'image SVG pour la redessiner ──
  const icons = new Map();          // url → Image chargée (ou en cours)
  function iconUrl(cs) {
    const m = /url\("?(.*?)"?\)$/.exec((cs.getPropertyValue('--src') || '').trim());
    return m ? m[1] : null;
  }
  function iconImage(url) {
    let img = icons.get(url);
    if (!img) { img = new Image(); img.decoding = 'async'; img.src = url; icons.set(url, img); }
    return img.complete && img.naturalWidth ? img : null;
  }
  function preloadIcons() {
    document.querySelectorAll('.ico').forEach(n => { const u = iconUrl(getComputedStyle(n)); if (u) iconImage(u); });
  }

  // Dessine la partie visible de l'élément (fonds, images, icônes, texte mot par mot) dans un canvas 2D :
  // sert de texture et de source de couleurs pour les particules.
  function raster(el, clip) {
    const r = el.getBoundingClientRect();
    const c = clip || { left: 0, top: 0, right: window.innerWidth, bottom: window.innerHeight };
    const left = Math.max(r.left, c.left), top = Math.max(r.top, c.top);
    const width = Math.min(r.right, c.right) - left, height = Math.min(r.bottom, c.bottom) - top;
    if (width < 1 || height < 1) throw new Error('élément hors écran');
    // Grandes zones (longues réponses) : densité 1, sinon le coût explose sans gain visible
    const dpr = width * height > 250000 ? 1 : Math.min(window.devicePixelRatio || 1, 2);
    const W = Math.ceil(width + PAD * 2), H = Math.ceil(height + PAD * 2);
    const cv = document.createElement('canvas');
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    const ctx = cv.getContext('2d', { willReadFrequently: true });
    ctx.scale(dpr, dpr);
    ctx.beginPath(); ctx.rect(PAD, PAD, width, height); ctx.clip();
    const X = x => x - left + PAD, Y = y => y - top + PAD;
    const radius = (cs, b) => Math.min(parseFloat(cs.borderTopLeftRadius) || 0, b.height / 2, b.width / 2);

    for (const n of [el, ...el.querySelectorAll('*')]) {
      const cs = getComputedStyle(n);
      if (cs.display === 'none' || cs.visibility === 'hidden' || cs.opacity === '0') continue;
      const b = n.getBoundingClientRect();
      if (!b.width || !b.height) continue;
      const bg = cs.backgroundColor;
      const isIco = n.classList.contains('ico');
      if (isIco) {                                                  // icône : le SVG teinté de sa couleur
        const url = iconUrl(cs), img = url && iconImage(url);
        if (img) {
          const t = document.createElement('canvas');
          t.width = Math.max(1, Math.round(b.width * dpr)); t.height = Math.max(1, Math.round(b.height * dpr));
          const tc = t.getContext('2d');
          tc.drawImage(img, 0, 0, t.width, t.height);
          tc.globalCompositeOperation = 'source-in';
          tc.fillStyle = bg; tc.fillRect(0, 0, t.width, t.height);
          ctx.globalAlpha = parseFloat(cs.opacity) || 1;
          ctx.drawImage(t, X(b.left), Y(b.top), b.width, b.height);
          ctx.globalAlpha = 1;
        }
        continue;
      }
      if (bg && bg !== 'transparent' && !/rgba\(.*,\s*0\)$/.test(bg)) {
        ctx.fillStyle = bg;
        ctx.beginPath(); ctx.roundRect(X(b.left), Y(b.top), b.width, b.height, radius(cs, b)); ctx.fill();
      }
      const iw = n.naturalWidth || n.width, ih = n.naturalHeight || n.height;
      if ((n.tagName === 'IMG' && n.complete && iw) || n.tagName === 'CANVAS') {
        const k = Math.max(b.width / iw, b.height / ih);            // comme object-fit: cover
        ctx.save();
        ctx.beginPath(); ctx.roundRect(X(b.left), Y(b.top), b.width, b.height, radius(getComputedStyle(n.parentElement), b)); ctx.clip();
        ctx.drawImage(n, X(b.left) + (b.width - iw * k) / 2, Y(b.top) + (b.height - ih * k) / 2, iw * k, ih * k);
        ctx.restore();
      }
    }

    // Zone visible d'un texte : coupée par les parents en overflow caché (titres longs)
    const clips = new Map();
    const clipOf = p => {
      if (clips.has(p)) return clips.get(p);
      let box = null;
      for (let a = p; a && a !== el.parentElement; a = a.parentElement) {
        const s = getComputedStyle(a);
        if (s.overflowX !== 'visible' || s.overflowY !== 'visible') {
          const q = a.getBoundingClientRect();
          box = box ? { l: Math.max(box.l, q.left), t: Math.max(box.t, q.top), r: Math.min(box.r, q.right), b: Math.min(box.b, q.bottom) }
                    : { l: q.left, t: q.top, r: q.right, b: q.bottom };
        }
        if (a === el) break;
      }
      clips.set(p, box);
      return box;
    };

    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const range = document.createRange();
    ctx.textBaseline = 'alphabetic';
    let node;
    while ((node = walker.nextNode())) {
      const parent = node.parentElement;
      const cs = getComputedStyle(parent);
      if (cs.display === 'none' || cs.visibility === 'hidden') continue;
      const fill = cs.webkitTextFillColor || cs.color;
      ctx.font = cs.fontStyle + ' ' + cs.fontWeight + ' ' + cs.fontSize + ' ' + cs.fontFamily;
      if ('letterSpacing' in ctx) ctx.letterSpacing = cs.letterSpacing === 'normal' ? '0px' : cs.letterSpacing;
      ctx.fillStyle = /transparent|rgba\(0, 0, 0, 0\)/.test(fill) ? '#8db4ff' : fill;   // texte en dégradé
      const fm = ctx.measureText('Hg');
      const asc = fm.fontBoundingBoxAscent, desc = fm.fontBoundingBoxDescent;
      const box = clipOf(parent);
      if (box) { ctx.save(); ctx.beginPath(); ctx.rect(X(box.l), Y(box.t), box.r - box.l, box.b - box.t); ctx.clip(); }
      for (const m of node.nodeValue.matchAll(/\S+/g)) {
        range.setStart(node, m.index); range.setEnd(node, m.index + m[0].length);
        const t = range.getClientRects()[0];
        if (!t || t.bottom <= top || t.top >= top + height) continue;
        const y = asc ? t.top + (t.height - asc - desc) / 2 + asc : t.top + t.height * 0.78;
        ctx.fillText(m[0], X(t.left), Y(y));
      }
      if (box) ctx.restore();
    }
    return { cv, ctx, W, H, dpr, left: left - PAD, top: top - PAD, width, height };
  }

  // Particules : on ne lit que la zone de l'élément, avec un pas si elle est grande.
  function sampleParticles(src) {
    const { ctx, dpr } = src;
    const x0 = Math.round(PAD * dpr), y0 = Math.round(PAD * dpr);
    const w = Math.max(1, Math.round(src.width * dpr)), h = Math.max(1, Math.round(src.height * dpr));
    const px = ctx.getImageData(x0, y0, w, h).data;
    const step = Math.max(1, Math.ceil(Math.sqrt((w * h) / 300000)));
    const boost = step * step;
    const keep = [];
    for (let y = 0; y < h; y += step) {
      for (let x = 0; x < w; x += step) {
        const i = (y * w + x) * 4, a = px[i + 3];
        if (a < 30) continue;
        const lum = (px[i] * 0.3 + px[i + 1] * 0.59 + px[i + 2] * 0.11) / 255;
        if (Math.random() < Math.min(1, (lum > 0.3 ? 0.5 : 0.05) * boost)) keep.push(i, x, y);
      }
    }
    const n = keep.length / 3;
    const stride = n > MAX_PARTICLES ? n / MAX_PARTICLES : 1;
    const count = Math.floor(n / stride);
    const data = new Float32Array(count * 8);
    const CW = src.cv.width, CH = src.cv.height;
    for (let k = 0; k < count; k++) {
      const j = Math.floor(k * stride) * 3, i = keep[j];
      data.set([(x0 + keep[j + 1]) / CW, (y0 + keep[j + 2]) / CH, px[i] / 255, px[i + 1] / 255, px[i + 2] / 255, px[i + 3] / 255,
        Math.random(), Math.random()], k * 8);
    }
    return { data, count };
  }

  function fade(el, opts) {
    return new Promise(res => {
      el.style.transition = 'opacity 600ms ease'; el.style.opacity = '0';
      setTimeout(() => { if (opts && opts.onCleared) opts.onCleared(); res(); }, 610);
    });
  }

  // Vaporise `el`. L'élément est masqué dès que son image est capturée. Résout à la fin.
  // opts.reverse : l'élément se recompose (apparition) au lieu de se dissoudre.
  // opts.onCleared : appelé quand l'élément a fini de disparaître (seules restent des particules).
  function run(el, opts) {
    opts = opts || {};
    const rev = !!opts.reverse;
    const cleared = () => { if (opts.onCleared) { const f = opts.onCleared; opts.onCleared = null; f(); } };
    if (reducedMotion()) { if (rev) { cleared(); return Promise.resolve(); } return fade(el, opts); }
    let rig = null, started = false;
    try {
      const src = raster(el, opts.clip);
      const ms = opts.ms || window.__vapDuration || DURATION / (window.__vapSpeed || 1);
      rig = takeRig();
      const { gl, canvas } = rig;
      canvas.width = src.cv.width; canvas.height = src.cv.height;
      canvas.style.cssText = 'position:fixed;pointer-events:none;z-index:200;left:' + src.left + 'px;top:' + src.top +
        'px;width:' + src.W + 'px;height:' + src.H + 'px';

      gl.bindTexture(gl.TEXTURE_2D, rig.tex);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src.cv);

      // Le quad de la carte ne couvre que l'élément (le bruit coûte cher sur la marge vide)
      const bx = PAD / src.W, by = PAD / src.H, bw = src.width / src.W, bh = src.height / src.H;
      const x1 = bx * 2 - 1, x2 = (bx + bw) * 2 - 1, y1 = 1 - by * 2, y2 = 1 - (by + bh) * 2;
      gl.bindBuffer(gl.ARRAY_BUFFER, rig.quad);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([x1, y2, x2, y2, x1, y1, x2, y1]), gl.DYNAMIC_DRAW);

      const { data, count } = sampleParticles(src);
      gl.bindBuffer(gl.ARRAY_BUFFER, rig.pbuf);
      gl.bufferData(gl.ARRAY_BUFFER, data, gl.DYNAMIC_DRAW);
      gl.viewport(0, 0, canvas.width, canvas.height);

      const { cu, pu, ca, pa } = rig;
      gl.useProgram(rig.card);
      gl.uniform1i(cu.tex, 0); gl.uniform2f(cu.size, src.W, src.H); gl.uniform4f(cu.box, bx, by, bw, bh);
      gl.useProgram(rig.part);
      gl.uniform2f(pu.size, src.W, src.H); gl.uniform1f(pu.dpr, src.dpr); gl.uniform4f(pu.box, bx, by, bw, bh);

      function draw(th) {
        gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
        // 1. carte grignotée + lisière
        gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
        gl.useProgram(rig.card);
        gl.bindBuffer(gl.ARRAY_BUFFER, rig.quad);
        gl.enableVertexAttribArray(ca.pos); gl.vertexAttribPointer(ca.pos, 2, gl.FLOAT, false, 0, 0);
        gl.uniform1f(cu.th, th);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        gl.disableVertexAttribArray(ca.pos);
        // 2. particules (additives)
        if (!count) return;
        gl.blendFunc(gl.ONE, gl.ONE);
        gl.useProgram(rig.part);
        gl.bindBuffer(gl.ARRAY_BUFFER, rig.pbuf);
        gl.enableVertexAttribArray(pa.uv);  gl.vertexAttribPointer(pa.uv, 2, gl.FLOAT, false, 32, 0);
        gl.enableVertexAttribArray(pa.col); gl.vertexAttribPointer(pa.col, 4, gl.FLOAT, false, 32, 8);
        gl.enableVertexAttribArray(pa.rnd); gl.vertexAttribPointer(pa.rnd, 2, gl.FLOAT, false, 32, 24);
        gl.uniform1f(pu.th, th);
        gl.drawArrays(gl.POINTS, 0, count);
        gl.disableVertexAttribArray(pa.uv); gl.disableVertexAttribArray(pa.col); gl.disableVertexAttribArray(pa.rnd);
      }
      const thAt = lin => {
        const e = 1 - Math.pow(1 - lin, EASE);
        return -RIM + (rev ? 1 - e : e) * (1 + LIFE + RIM);
      };

      // Première image dessinée AVANT de masquer l'élément : le relais est invisible
      draw(thAt(0));
      document.body.appendChild(canvas);
      el.style.visibility = 'hidden';
      started = true;
      const r = rig;

      return new Promise(resolve => {
        let t0 = 0;
        const clearAt = rev ? 1 : LIN_CLEARED;
        function frame(now) {
          if (!t0) t0 = now;                                         // l'horloge part à la première image affichée
          let lin = Math.min(1, (now - t0) / ms);
          try { draw(thAt(lin)); } catch (e) { lin = 1; }           // contexte perdu : on termine proprement
          if (lin >= clearAt) cleared();
          if (lin < 1) requestAnimationFrame(frame);
          else {
            if (rev) el.style.visibility = '';
            releaseRig(r);
            cleared();
            resolve();
          }
        }
        requestAnimationFrame(frame);
      });
    } catch (err) {
      if (rig && !started) releaseRig(rig);
      if (rev) { el.style.visibility = ''; cleared(); return Promise.resolve(); }
      return fade(el, opts);
    }
  }

  // Durée réelle avant que l'élément ait disparu, pour une vaporisation de `ms`.
  const clearedAfter = ms => Math.round(ms * LIN_CLEARED);

  // Préparation au repos : un contexte prêt et les icônes chargées
  function prewarm() {
    if (reducedMotion()) return;
    try { if (!pool.length) pool.push(createRig()); } catch (e) { /* pas de WebGL : fondu */ }
    preloadIcons();
  }
  if (document.readyState === 'complete') setTimeout(prewarm, 300);
  else window.addEventListener('load', () => setTimeout(prewarm, 300), { once: true });
  if ('requestIdleCallback' in window) window.addEventListener('load', () => requestIdleCallback(preloadIcons, { timeout: 4000 }), { once: true });

  window.Vaporize = { run, fade, clearedAfter, appear: (el, opts) => run(el, { ...opts, reverse: true }) };
})();
