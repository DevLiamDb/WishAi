// La lumière de l'accueil, dessinée en WebGL derrière la page : vapeur du titre, lueur, poussière, étincelles.
// Les shaders reprennent ceux de l'application (ui/common/vaporize.js) et du film. Ici, c'est le défilement qui
// fait avancer l'effet, et les grains ne s'éteignent pas : ils retombent et se rangent sur le trait.
window.Vapeur = (() => {
  const VIE = .38, LISIERE = .16;
  const BRUIT = `
    precision highp float;
    uniform vec2 u_taille; uniform float u_ech;      // boîte du titre (px) et échelle du bruit
    float hash(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
    float vn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
      return mix(mix(hash(i), hash(i + vec2(1., 0.)), f.x), mix(hash(i + vec2(0., 1.)), hash(i + vec2(1., 1.)), f.x), f.y); }
    float fbm(vec2 p){ float v = 0., a = .5; for (int i = 0; i < 4; i++) { v += a * vn(p); p = p * 2.03 + vec2(17.1, 9.2); a *= .5; } return v / .9375; }
    float front(vec2 p){                             // 0 = part en premier, 1 = en dernier : de la droite vers la gauche
      float n = clamp((fbm((p + 110.) / u_ech * .045) - .28) / .44, 0., 1.);
      return clamp(mix(n, 1. - clamp(p.x / u_taille.x, 0., 1.), .4), 0., 1.); }
    float cn(vec2 p){ return vn(p) + .5 * vn(p * 2.1 + 3.7); }
    vec2 curl(vec2 p){ float e = .01;
      return vec2(cn(p + vec2(0., e)) - cn(p - vec2(0., e)), cn(p - vec2(e, 0.)) - cn(p + vec2(e, 0.))); }`;

  const TITRE_VS = `${BRUIT}
    attribute vec2 a; uniform vec2 u_ecran, u_origine; varying vec2 v;
    void main(){ v = a; vec2 q = (u_origine + a * u_taille) / u_ecran * 2. - 1.; gl_Position = vec4(q.x, -q.y, 0., 1.); }`;
  const TITRE_FS = `${BRUIT}
    uniform sampler2D u_tex; uniform float u_th; varying vec2 v;
    void main(){
      vec4 t = texture2D(u_tex, v); vec2 s = v * u_taille;
      float f = front(s) - u_th, g = vn(s * 1.7) * .5 + vn(s * .55) * .3 + vn(s * .16) * .2 - .5;
      f += g * .05 * smoothstep(-.02, .1, u_th + .16) * smoothstep(.3, .1, abs(f));    // un soupçon de grain : le bord reste celui de l'application
      if (f < 0.) discard;
      float h = 1. - smoothstep(0., ${LISIERE}, f);
      gl_FragColor = vec4(t.rgb + mix(vec3(.30, .55, 1.), vec3(.85, .92, 1.), h * h) * h * t.a, t.a) * smoothstep(0., .035, f);
    }`;

  const GRAIN_VS = `${BRUIT}
    attribute vec2 a_pos; attribute vec3 a_col; attribute vec4 a_h;
    uniform vec2 u_ecran, u_origine; uniform vec3 u_ligne;          // le trait : x de départ, x d'arrivée, y
    uniform float u_th, u_pose, u_fondu, u_t, u_dpr; varying vec3 v;
    float s5(float x){ x = clamp(x, 0., 1.); return x * x * x * (x * (x * 6. - 15.) + 10.); }
    void main(){
      float age = (u_th - front(a_pos)) / ${VIE};
      v = vec3(0.); gl_PointSize = 0.; gl_Position = vec4(2., 2., 2., 1.);
      if (age <= 0.) return;
      float at = min(age, 1.);
      vec2 p = a_pos, c = u_taille * .5;
      float pas = (26. + 52. * a_h.x) * (at + max(0., age - 1.) * .25) * .25 * u_ech * .4;
      for (int i = 0; i < 4; i++) {
        vec2 k = curl(p / u_ech * .03 + vec2(float(i) * .7, u_t * .012)), r = p - c;
        p += (normalize(k + 1e-5) * .9 + normalize(vec2(-r.y, r.x) + 1e-4) * .45 + vec2(.25, -.75)) * pas;
      }
      p += vec2(sin(a_h.y * 9. + u_t * 1.6), cos(a_h.x * 9. + u_t * 1.3)) * 4. * at;
      float k = clamp((u_pose - a_h.z * .34) / .66, 0., 1.); k = 1. - pow(1. - k, 3.2); k *= k * (3. - 2. * k) * .35 + .65;
      vec2 fin = vec2(mix(u_ligne.x, u_ligne.y, a_pos.x / u_taille.x), u_ligne.z + (a_h.y - .5) * 2.4);
      p = mix(p, fin, k);
      vec3 duo = mix(vec3(.375, .69, 1.25), vec3(1.06, 1.15, 1.25), a_h.y);
      vec3 col = mix(mix(a_col, duo, s5((age - .04) / .36)), vec3(.62, .77, 1.), k);
      float al = mix(1.2 - .4 * s5((age - .45) / .55), .34, k) * (1. - u_fondu) * smoothstep(0., .03, age);
      v = col * al;
      gl_PointSize = max(1.15, (.9 + a_h.x * .9) * mix(1.55 * (1. - .3 * at), 1.1, k)) * u_dpr;
      vec2 q = (u_origine + p) / u_ecran * 2. - 1.; gl_Position = vec4(q.x, -q.y, 0., 1.);
    }`;
  const POINT_FS = `precision mediump float; varying vec3 v;
    void main(){ gl_FragColor = vec4(v * smoothstep(.5, .08, length(gl_PointCoord - .5)), 0.); }`;
  const POINT_VS = `precision highp float; attribute vec3 a; attribute vec3 a_col; uniform vec2 u_ecran; uniform float u_dpr; varying vec3 v;
    void main(){ v = a_col; vec2 q = a.xy / u_ecran * 2. - 1.; gl_Position = vec4(q.x, -q.y, 0., 1.); gl_PointSize = a.z * u_dpr; }`;

  const LUEUR_VS = `attribute vec2 a; void main(){ gl_Position = vec4(a * 2. - 1., 0., 1.); }`;
  const LUEUR_FS = `precision highp float; uniform vec2 u_ecran, u_centre, u_rayon; uniform float u_force, u_dpr; uniform vec3 u_teinte;
    float h(vec2 q){ return fract(sin(dot(q, vec2(12.9898, 78.233))) * 43758.5453); }
    void main(){ vec2 p = vec2(gl_FragCoord.x, u_ecran.y * u_dpr - gl_FragCoord.y) / u_dpr;
      float d = length((p - u_centre) / u_rayon), f = pow(max(0., 1. - d), 1.7) * u_force;
      gl_FragColor = vec4(u_teinte * f + (h(gl_FragCoord.xy) - .5) / 200. * step(.001, f), 0.); }`;   // le grain évite les paliers

  function programme(gl, vs, fs) {
    const p = gl.createProgram();
    for (const [type, code] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(type);
      gl.shaderSource(s, code); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      gl.attachShader(p, s);
    }
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    const u = {}, a = {};
    for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) { const n = gl.getActiveUniform(p, i).name; u[n] = gl.getUniformLocation(p, n); }
    for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_ATTRIBUTES); i++) { const n = gl.getActiveAttrib(p, i).name; a[n] = gl.getAttribLocation(p, n); }
    return { p, u, a };
  }

  const LIGNE_FS = `precision mediump float; varying vec3 v; void main(){ gl_FragColor = vec4(v, 0.); }`;

  // Redessine un titre pixel pour pixel, mot par mot, avec les mêmes dégradés que la feuille de style.
  function dessinerTitre(titre, d) {
    const boite = titre.getBoundingClientRect(), style = getComputedStyle(titre);
    const c = document.createElement('canvas'), cale = (v) => Math.round(v * d) / d, x = boite.left - cale(boite.left);
    c.width = Math.ceil(boite.width * d) + 1; c.height = Math.ceil(boite.height * d) + 1;
    const g = c.getContext('2d', { willReadFrequently: true });
    g.scale(d, d);
    g.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
    if ('letterSpacing' in g) g.letterSpacing = style.letterSpacing;
    const m = g.measureText('Hg'), haut = m.fontBoundingBoxAscent, bas = m.fontBoundingBoxDescent;
    let x0 = boite.width, x1 = 0;
    const lignes = [...titre.querySelectorAll('span[data-teintes]')], etendue = document.createRange();
    for (const ligne of lignes.length ? lignes : [titre]) {
      const l = ligne.getBoundingClientRect(), [de, a] = (ligne.dataset.teintes || '#ffffff #b7ccff').split(' ');
      const t = g.createLinearGradient(0, l.top - boite.top, 0, l.bottom - boite.top);
      t.addColorStop(lignes.length ? 0 : .2, de); t.addColorStop(1, a); g.fillStyle = t;
      const textes = document.createTreeWalker(ligne, NodeFilter.SHOW_TEXT);
      for (let n; (n = textes.nextNode());) for (const m of n.nodeValue.matchAll(/\S+/g)) {
        etendue.setStart(n, m.index); etendue.setEnd(n, m.index + m[0].length);
        const r = etendue.getBoundingClientRect();
        g.fillText(m[0], r.left - boite.left + x, Math.round((r.top - boite.top + (r.height - haut - bas) / 2 + haut) * d) / d);
        x0 = Math.min(x0, r.left - boite.left); x1 = Math.max(x1, r.right - boite.left);
      }
    }
    return { c, g, l: c.width / d, h: c.height / d, x0, x1, corps: parseFloat(style.fontSize) };
  }

  function creer(toile, titre) {
    const gl = toile.getContext('webgl', { alpha: true, premultipliedAlpha: true, antialias: false });
    if (!gl) throw new Error('WebGL indisponible');
    const T = programme(gl, TITRE_VS, TITRE_FS), G = programme(gl, GRAIN_VS, POINT_FS), P = programme(gl, POINT_VS, POINT_FS), L = programme(gl, LUEUR_VS, LUEUR_FS), R = programme(gl, POINT_VS, LIGNE_FS);
    const carre = gl.createBuffer(), points = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, carre);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, 0, 1, 0, 0, 1, 1, 1]), gl.STATIC_DRAW);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
    gl.enable(gl.BLEND);

    let W, H, d, img;
    const lier = (pr, tampon, champs) => {
      gl.useProgram(pr.p); gl.bindBuffer(gl.ARRAY_BUFFER, tampon);
      const total = champs.reduce((s, c) => s + c[1], 0) * 4;
      let o = 0;
      for (const [nom, n] of champs) { gl.enableVertexAttribArray(pr.a[nom]); gl.vertexAttribPointer(pr.a[nom], n, gl.FLOAT, false, total, o); o += n * 4; }
    };
    const delier = (pr) => Object.values(pr.a).forEach((i) => gl.disableVertexAttribArray(i));

    function mesurer() {
      // La taille de la toile, pas celle de la fenêtre : la barre de défilement décalait le titre au moment du relais
      W = toile.clientWidth; H = toile.clientHeight; d = Math.min(devicePixelRatio || 1, 2);
      toile.width = Math.round(W * d); toile.height = Math.round(H * d);
      gl.viewport(0, 0, toile.width, toile.height);
      img = matiere(titre, W <= 800 ? 26000 : 95000, img);
      return img;
    }
    // Un texte prêt à se défaire : son image et ses grains
    function matiere(element, maximum, ancienne) {
      const img = dessinerTitre(element, d), tex = ancienne ? ancienne.tex : gl.createTexture(), grains = ancienne ? ancienne.grains : gl.createBuffer();
      gl.bindTexture(gl.TEXTURE_2D, tex);
      for (const [k, v] of [['MIN_FILTER', 'LINEAR'], ['MAG_FILTER', 'LINEAR'], ['WRAP_S', 'CLAMP_TO_EDGE'], ['WRAP_T', 'CLAMP_TO_EDGE']]) gl.texParameteri(gl.TEXTURE_2D, gl['TEXTURE_' + k], gl[v]);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img.c);
      const px = img.g.getImageData(0, 0, img.c.width, img.c.height).data, pris = [];
      for (let i = 0; i < px.length / 4; i++) if (px[i * 4 + 3] > 110) pris.push(i);
      const nb = Math.min(maximum, pris.length);
      const data = new Float32Array(nb * 9);
      for (let k = 0; k < nb; k++) {
        const i = pris[Math.floor((k + Math.random()) / nb * pris.length)], q = i * 4;
        data.set([(i % img.c.width) / d, Math.floor(i / img.c.width) / d, px[q] / 255, px[q + 1] / 255, px[q + 2] / 255,
          Math.random(), Math.random(), Math.random(), Math.random()], k * 9);
      }
      gl.bindBuffer(gl.ARRAY_BUFFER, grains);
      gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
      return { ...img, c: null, g: null, tex, grains, nb };
    }
    function oublier(m) { gl.deleteTexture(m.tex); gl.deleteBuffer(m.grains); }

    // Un texte à moitié défait : ce qui reste des lettres, puis les grains
    function texte(m, e, t) {
      const ech = m.corps / 26, cale = (v) => Math.round(v * d) / d;
      if (e.th > -LISIERE && e.th < 1) {
        gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
        lier(T, carre, [['a', 2]]);
        gl.bindTexture(gl.TEXTURE_2D, m.tex);
        gl.uniform2f(T.u.u_ecran, W, H); gl.uniform2f(T.u.u_origine, cale(e.origine[0]), cale(e.origine[1])); gl.uniform2f(T.u.u_taille, m.l, m.h);
        gl.uniform1f(T.u.u_ech, ech); gl.uniform1f(T.u.u_th, e.th); gl.uniform1i(T.u.u_tex, 0);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); delier(T);
        gl.blendFunc(gl.ONE, gl.ONE);
      }
      if (e.th > 0 && e.fondu < 1) {
        lier(G, m.grains, [['a_pos', 2], ['a_col', 3], ['a_h', 4]]);
        gl.uniform2f(G.u.u_ecran, W, H); gl.uniform2f(G.u.u_origine, ...e.origine); gl.uniform2f(G.u.u_taille, m.l, m.h);
        gl.uniform3f(G.u.u_ligne, ...e.ligne); gl.uniform1f(G.u.u_ech, ech); gl.uniform1f(G.u.u_th, e.th);
        gl.uniform1f(G.u.u_pose, e.pose); gl.uniform1f(G.u.u_fondu, e.fondu); gl.uniform1f(G.u.u_t, t); gl.uniform1f(G.u.u_dpr, d);
        gl.drawArrays(gl.POINTS, 0, m.nb); delier(G);
      }
    }

    // e : th, pose, fondu, origine [x, y], ligne [x0, x1, y] dans la boîte du titre, lueur {x, y, force}, points Float32Array,
    //     textes [{ m, th, fondu, origine }], traits et points de la carte des mots
    function dessiner(e, t) {
      gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
      gl.blendFunc(gl.ONE, gl.ONE);
      if (e.lueur.force > .004) {
        lier(L, carre, [['a', 2]]);
        gl.uniform2f(L.u.u_ecran, W, H); gl.uniform1f(L.u.u_dpr, d); gl.uniform1f(L.u.u_force, e.lueur.force); gl.uniform3f(L.u.u_teinte, ...e.lueur.rvb);
        gl.uniform2f(L.u.u_centre, e.lueur.x, e.lueur.y); gl.uniform2f(L.u.u_rayon, Math.max(420, W * .52), Math.max(380, H * .72));
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); delier(L);
      }
      texte(img, e, t);
      for (const x of e.textes) texte(x.m, { th: x.th, fondu: x.fondu, origine: x.origine, pose: 0, ligne: [0, 1, 0] }, t);
      if (e.traits.length) {
        lier(R, points, [['a', 3], ['a_col', 3]]);
        gl.bufferData(gl.ARRAY_BUFFER, e.traits, gl.DYNAMIC_DRAW);
        gl.uniform2f(R.u.u_ecran, W, H); gl.uniform1f(R.u.u_dpr, d);
        gl.drawArrays(gl.LINES, 0, e.traits.length / 6); delier(R);
      }
      if (e.points.length) {
        lier(P, points, [['a', 3], ['a_col', 3]]);
        gl.bufferData(gl.ARRAY_BUFFER, e.points, gl.DYNAMIC_DRAW);
        gl.uniform2f(P.u.u_ecran, W, H); gl.uniform1f(P.u.u_dpr, d);
        gl.drawArrays(gl.POINTS, 0, e.points.length / 6); delier(P);
      }
    }
    return { mesurer, matiere, oublier, dessiner, perdu: () => gl.isContextLost() };
  }
  // Même course que l'application : la lisière d'abord, puis tout l'élément, puis la vie des derniers grains.
  const seuil = (k) => -LISIERE + k * (1 + VIE + LISIERE);
  return { creer, seuil };
})();
