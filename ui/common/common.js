/* Partagé par l'accueil (index.html), la page d'affinage (finetune/) et la carte des mots (words/). */
const Wish = (() => {
  function el(tag, props, ...children) {
    const e = Object.assign(document.createElement(tag), props);
    e.append(...children);
    return e;
  }

  // Les erreurs arrivent toujours en français ; `horsLigne` distingue un serveur éteint d'un refus.
  async function api(path, body) {
    let options;
    if (body) {
      options = { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
      if (new Blob([options.body]).size > 1e6) throw new Error(tr('Fichier trop gros : 1 Mo maximum. Copie-le plutôt dans le dossier examples.'));
    }
    let r, d;
    try {
      r = await fetch(path, options);
      d = await r.json();
    } catch {
      throw Object.assign(new Error(tr('WishAI ne répond pas. Vérifie que le programme est bien ouvert.')), { horsLigne: true });
    }
    if (!r.ok) throw new Error(d.error || tr('Une erreur est survenue.'));
    return d;
  }

  const fr = x => x.toLocaleString(LOCALE, { maximumFractionDigits: 2 });
  const pluriel = (n, mot) => `${n.toLocaleString(LOCALE)} ${tr(mot)}${(LANGUE === 'en' ? n !== 1 : n > 1) ? 's' : ''}`;

  // Une couleur différente par IA. De la menthe à la framboise : vert vif, jaune, orange
  // et rouge restent réservés aux états. Les couleurs automatiques restent les six premières,
  // pour ne pas recolorer les IA existantes. La place de départ vient du nom ; si elle est
  // prise, on passe à la suivante. Les plus anciens d'abord, pour qu'ajouter un modèle
  // ne recolore pas les autres.
  const TEINTES = [158, 174, 190, 212, 234, 256, 267, 278, 300, 318, 336], AUTO = [190, 212, 234, 256, 278, 300];
  const NOMS = [tr('Menthe'), tr('Turquoise'), tr('Cyan'), tr('Azur'), tr('Bleu'), tr('Indigo'), tr('Lavande'), tr('Violet'), tr('Rose'), tr('Magenta'), tr('Framboise')];
  function couleurs(modeles) {
    const choisies = modeles.filter(m => m.teinte), res = new Map(choisies.map(m => [m.nom, m.teinte]));
    const prises = new Set(choisies.map(m => AUTO.indexOf(m.teinte)).filter(i => i >= 0));
    for (const m of modeles.filter(m => !m.teinte).sort((a, b) => a.date - b.date)) {
      let i = 0;
      for (const c of m.nom) i = (i * 31 + c.codePointAt(0)) >>> 0;
      if (prises.size === AUTO.length) prises.clear();
      while (prises.has(i % AUTO.length)) i++;
      prises.add(i % AUTO.length);
      res.set(m.nom, AUTO[i % AUTO.length]);
    }
    return res;
  }

  // Première couleur que personne n'utilise encore
  function teinteLibre(modeles) {
    const prises = [...couleurs(modeles).values()];
    return [...AUTO, ...TEINTES].find(t => !prises.includes(t)) ?? AUTO[modeles.length % AUTO.length];
  }
  // Choix de la couleur d'une IA : de vrais boutons radio, donc utilisables au clavier
  function palette(choisie, onchange) {
    return el('fieldset', { className: 'palette' }, el('legend', { textContent: tr('Sa couleur') }), ...TEINTES.map((t, i) => {
      const r = el('input', { type: 'radio', name: 'teinte', value: t, checked: t === choisie, title: NOMS[i], onchange: () => onchange(t) });
      r.setAttribute('aria-label', NOMS[i]);
      r.style.setProperty('--h', t);
      return r;
    }));
  }

  const NIVEAUX = { vert: '#3ddc84', jaune: '#ffd166', orange: '#ff9f43', rouge: '#ff3b4a' };
  // Le verdict du serveur, sans son emoji : la pastille de couleur le remplace
  function verdict(v, cls = 'ai-ok') {
    const texte = v ? v.texte.replace(/^\S+\s/, '') : '';
    const e = el('span', { className: cls, title: texte, textContent: texte });
    if (v) e.style.setProperty('--etat', NIVEAUX[v.niveau] || NIVEAUX.vert);
    return e;
  }

  // Premier nom libre : « quick-sft », puis « quick-sft-2 »…
  function nomLibre(base, noms) {
    const pris = new Set(noms.map(n => n.toLowerCase()));
    let nom = base, i = 2;
    while (pris.has(nom.toLowerCase())) nom = `${base}-${i++}`;
    return nom;
  }

  return { el, api, fr, pluriel, couleurs, teinteLibre, palette, verdict, nomLibre };
})();
