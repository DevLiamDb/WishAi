// Barre d'avancement en LED : presque éteinte au début, vive au bout.
// Seul le bord droit bouge, en vague et par crans, tant que l'entraînement tourne.
// BarreLed(el).set(pourcentage, { vague, sansFin })
window.BarreLed = function (el) {
  const PAS = 8, RANGS = 3, CRAN = 170;
  let col = 0, leds = [], pct = 0, vague = false, sansFin = false, minuterie = 0;

  el.classList.add('leds');
  el.setAttribute('role', 'progressbar');
  el.setAttribute('aria-label', tr('Avancement de l’entraînement'));

  function construire() {
    const n = Math.floor(el.clientWidth / PAS);
    if (n === col) return;
    col = n;
    el.style.setProperty('--col', col);
    el.replaceChildren();
    leds = [];
    for (let y = 0; y < RANGS; y++) for (let x = 0; x < col; x++) {
      leds.push({ i: el.appendChild(document.createElement('i')), x, y });
    }
  }

  function dessiner() {
    const s = vague ? performance.now() / 1000 : 0;
    const part = sansFin ? .3 : pct / 100;
    const plein = Math.round(part * col);
    // En mode sans fin, un segment de 30 % traverse la barre
    const debut = sansFin && vague ? Math.round((s / 2.4 % 1) * (col + plein)) - plein : 0;
    el.style.setProperty('--plein', Math.max(1, plein) * PAS + 'px');
    for (const { i, x, y } of leds) {
      const k = x - debut;
      let o = 0;
      if (plein && k >= 0) {
        const t = Math.min(1, k / Math.max(1, plein - 1));
        let bord = plein - .5;
        if (vague && pct < 100) bord += 2 * Math.sin(s * 1.8 - y * 1.1);
        o = Math.max(0, Math.min(1, bord - k + .5)) * (.1 + .9 * t * t);
        if (vague && pct < 100) {
          const pres = Math.max(0, 1 - (plein - k) / 16);
          o *= 1 - .3 * pres * (.5 + .5 * Math.sin(k * .7 - s * 2.6 + y * .9));
        }
      }
      i.style.setProperty('--x', -Math.max(0, Math.min(k, plein - 1)) * PAS + 'px');
      i.style.setProperty('--o', o.toFixed(2));
    }
  }

  function rythme() {
    if (vague && !minuterie) minuterie = setInterval(() => { if (!document.hidden) dessiner(); }, CRAN);
    if (!vague && minuterie) { clearInterval(minuterie); minuterie = 0; }
  }

  // L'écran peut être caché au premier appel (largeur nulle) : on redessine dès qu'il a une taille
  new ResizeObserver(() => { construire(); dessiner(); }).observe(el);

  return {
    set(valeur, options = {}) {
      pct = Math.max(0, Math.min(100, Number(valeur) || 0));
      vague = !!options.vague;
      sansFin = !!options.sansFin;
      if (sansFin) el.removeAttribute('aria-valuenow'); else el.setAttribute('aria-valuenow', Math.round(pct));
      construire();
      dessiner();
      rythme();
    },
  };
};
