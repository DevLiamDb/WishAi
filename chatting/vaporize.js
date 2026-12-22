// ════════════════════════════════════════════════════════════════
//  WishAI — effet « vaporisation » (WebGL, sans dépendance)
//  1. Découpe organique : bruit fractal à 4 octaves → frontière irrégulière
//     qui grignote l'élément comme de la brume.
//  2. Lisière incandescente : les pixels proches du front virent au bleu lumineux.
//  3. Particules : chacune hérite de la couleur réelle de son pixel, la garde au
//     décollage, puis glisse vers un duo bleu / bleu pâle.
//  4. Mouvement : champ de « curl noise » (calculé dans le vertex shader), donc des
//     voisines qui suivent des courants cohérents, plus un léger tourbillon.
//  Aucun état côté CPU : tout est une fonction du temps (pas de feedback).
//  Mouvement réduit ou WebGL absent : fondu simple.
// ════════════════════════════════════════════════════════════════
(function () {
  'use strict';

  const PAD = 110;          // marge autour de l'élément (px CSS) pour la dérive
  const DURATION = 900;     // ms à 100 % (1,5 s à la vitesse par défaut)
  const LIFE = 0.38;        // durée de vie d'une particule, en unités de seuil
  const RIM = 0.16;         // largeur de la lisière incandescente
  const MAX_PARTICLES = 1600;

  const NOISE = `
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
    float front(vec2 uv, vec2 size){          // 0 = brûle en premier
      float n = fbm(uv * size * 0.045);
      vec2 box = max(size - ${(PAD * 2).toFixed(1)}, vec2(1.0));
      return mix(n, 1.0 - uv.x, 0.3);           // de la droite vers la gauche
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
      vec3 hot = mix(vec3(0.30, 0.55, 1.0), vec3(0.85, 0.92, 1.0), g * g) * 1.0;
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

  // Dessine la partie visible de l'élément (fonds, images, texte mot par mot) dans un canvas 2D :
  // sert de texture et de source de couleurs pour les particules.
  function raster(el, dpr, clip) {
    const r = el.getBoundingClientRect();
    const c = clip || { left: 0, top: 0, right: window.innerWidth, bottom: window.innerHeight };
    const left = Math.max(r.left, c.left), top = Math.max(r.top, c.top);
    const width = Math.min(r.right, c.right) - left, height = Math.min(r.bottom, c.bottom) - top;
    if (width < 1 || height < 1) throw new Error('élément hors écran');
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
      if (cs.display === 'none' || cs.visibility === 'hidden') continue;
      const b = n.getBoundingClientRect();
      const bg = cs.backgroundColor;
      if (bg && bg !== 'transparent' && !/rgba\(.*,\s*0\)$/.test(bg) && !n.classList.contains('ico')) {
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
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const range = document.createRange();
    let node;
    while ((node = walker.nextNode())) {
      const cs = getComputedStyle(node.parentElement);
      if (cs.display === 'none' || cs.visibility === 'hidden') continue;
      const fill = cs.webkitTextFillColor || cs.color;
      ctx.font = cs.fontStyle + ' ' + cs.fontWeight + ' ' + cs.fontSize + ' ' + cs.fontFamily;
      ctx.fillStyle = /transparent|rgba\(0, 0, 0, 0\)/.test(fill) ? '#8db4ff' : fill;   // texte en dégradé
      ctx.textBaseline = 'middle';
      for (const m of node.nodeValue.matchAll(/\S+/g)) {
        range.setStart(node, m.index); range.setEnd(node, m.index + m[0].length);
        const t = range.getClientRects()[0];
        if (t && t.bottom > top && t.top < top + height) ctx.fillText(m[0], X(t.left), Y(t.top + t.height / 2));
      }
    }
    return { cv, ctx, W, H, left: left - PAD, top: top - PAD };
  }

  // Une particule par pixel visible (texte toujours, fond en échantillonnage clairsemé).
  function sampleParticles(ctx, w, h) {
    const px = ctx.getImageData(0, 0, w, h).data;
    const keep = [];
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const i = (y * w + x) * 4, a = px[i + 3];
        if (a < 30) continue;
        const lum = (px[i] * 0.3 + px[i + 1] * 0.59 + px[i + 2] * 0.11) / 255;
        if (lum > 0.3 ? Math.random() < 0.5 : Math.random() < 0.05) keep.push(i, x, y);
      }
    }
    let n = keep.length / 3;
    const step = n > MAX_PARTICLES ? n / MAX_PARTICLES : 1;
    const count = Math.floor(n / step);
    const data = new Float32Array(count * 8);
    for (let k = 0; k < count; k++) {
      const j = Math.floor(k * step) * 3, i = keep[j];
      data.set([keep[j + 1] / w, keep[j + 2] / h, px[i] / 255, px[i + 1] / 255, px[i + 2] / 255, px[i + 3] / 255,
        Math.random(), Math.random()], k * 8);
    }
    return { data, count };
  }

  function fade(el) {
    return new Promise(res => {
      el.style.transition = 'opacity 600ms ease'; el.style.opacity = '0';
      setTimeout(res, 610);
    });
  }

  // Vaporise `el`. L'élément est masqué dès que son image est capturée. Résout à la fin.
  // opts.reverse : l'élément se recompose (apparition) au lieu de se dissoudre.
  function run(el, opts) {
    const rev = !!(opts && opts.reverse);
    if (reducedMotion()) return rev ? Promise.resolve() : fade(el);
    let overlay = null, gl = null;
    try {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const src = raster(el, dpr, opts && opts.clip);
      const ms = (opts && opts.ms) || window.__vapDuration || DURATION / (window.__vapSpeed || 1);
      overlay = document.createElement('canvas');
      overlay.width = src.cv.width; overlay.height = src.cv.height;
      overlay.setAttribute('aria-hidden', 'true');
      overlay.style.cssText = 'position:fixed;pointer-events:none;z-index:200;left:' + src.left + 'px;top:' + src.top +
        'px;width:' + src.W + 'px;height:' + src.H + 'px';
      gl = overlay.getContext('webgl', { alpha: true, premultipliedAlpha: true, antialias: false });
      if (!gl) throw new Error('webgl indisponible');

      const cardProg = program(gl, CARD_VS, CARD_FS);
      const partProg = program(gl, PART_VS, PART_FS);

      const tex = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src.cv);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);

      const quad = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, quad);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);

      const { data, count } = sampleParticles(src.ctx, src.cv.width, src.cv.height);
      const pbuf = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, pbuf);
      gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);

      document.body.appendChild(overlay);
      el.style.visibility = 'hidden';
      gl.viewport(0, 0, overlay.width, overlay.height);
      gl.enable(gl.BLEND);

      return new Promise(resolve => {
        const t0 = performance.now();
        const finish = () => {
          const ext = gl.getExtension('WEBGL_lose_context');
          if (ext) ext.loseContext();
          overlay.remove();
          if (rev) el.style.visibility = '';
          resolve();
        };
        function frame(now) {
          const lin = Math.min(1, (now - t0) / ms);
          const t = rev ? 1 - lin : lin;
          const th = -RIM + t * (1 + LIFE + RIM);
          gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);

          // 1. carte grignotée + lisière
          gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
          gl.useProgram(cardProg);
          gl.bindBuffer(gl.ARRAY_BUFFER, quad);
          const ap = gl.getAttribLocation(cardProg, 'a_pos');
          gl.enableVertexAttribArray(ap); gl.vertexAttribPointer(ap, 2, gl.FLOAT, false, 0, 0);
          gl.uniform1i(gl.getUniformLocation(cardProg, 'u_tex'), 0);
          gl.uniform1f(gl.getUniformLocation(cardProg, 'u_th'), th);
          gl.uniform2f(gl.getUniformLocation(cardProg, 'u_size'), src.W, src.H);
          gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
          gl.disableVertexAttribArray(ap);

          // 2. particules (additives)
          gl.blendFunc(gl.ONE, gl.ONE);
          gl.useProgram(partProg);
          gl.bindBuffer(gl.ARRAY_BUFFER, pbuf);
          const L = n => gl.getAttribLocation(partProg, n);
          const aUv = L('a_uv'), aCol = L('a_col'), aRnd = L('a_rnd');
          gl.enableVertexAttribArray(aUv);  gl.vertexAttribPointer(aUv, 2, gl.FLOAT, false, 32, 0);
          gl.enableVertexAttribArray(aCol); gl.vertexAttribPointer(aCol, 4, gl.FLOAT, false, 32, 8);
          gl.enableVertexAttribArray(aRnd); gl.vertexAttribPointer(aRnd, 2, gl.FLOAT, false, 32, 24);
          gl.uniform1f(gl.getUniformLocation(partProg, 'u_th'), th);
          gl.uniform2f(gl.getUniformLocation(partProg, 'u_size'), src.W, src.H);
          gl.uniform1f(gl.getUniformLocation(partProg, 'u_dpr'), dpr);
          gl.drawArrays(gl.POINTS, 0, count);
          gl.disableVertexAttribArray(aUv); gl.disableVertexAttribArray(aCol); gl.disableVertexAttribArray(aRnd);

          if (lin < 1) requestAnimationFrame(frame); else finish();
        }
        requestAnimationFrame(frame);
      });
    } catch (err) {
      if (overlay) overlay.remove();
      if (rev) { el.style.visibility = ''; return Promise.resolve(); }
      return fade(el);
    }
  }

  window.Vaporize = { run, fade, appear: (el, opts) => run(el, { ...opts, reverse: true }) };
})();
