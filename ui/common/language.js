/* Langue de l'interface. Le code est écrit en français ; /language.js apporte la traduction de chaque texte.
   tr('Annuler') ou tr`Étape ${n}` (la clé est alors « Étape {0} »). Un texte inconnu reste en français. */
const LANGUE = window.WISH_LANGUE === 'en' ? 'en' : 'fr';
const LOCALE = LANGUE === 'en' ? 'en-US' : 'fr-FR', VIRGULE = LANGUE === 'en' ? '.' : ',';

function tr(texte, ...valeurs) {
  const cle = typeof texte === 'string' ? texte : texte.reduce((s, morceau, i) => `${s}{${i - 1}}${morceau}`);
  const traduit = window.WISH_TEXTES?.[cle] ?? cle;
  return valeurs.length ? traduit.replace(/\{(\d+)\}/g, (trou, i) => i in valeurs ? valeurs[i] : trou) : traduit;
}

// Les textes écrits dans le HTML. À appeler avant les scripts de la page, qui y rangent ensuite des noms d'IA.
function traduirePage() {
  if (LANGUE === 'fr') return;
  const net = s => s.trim().replace(/[ \t\r\n]+/g, ' '), mot = s => /\p{L}{2}/u.test(s);
  const traduire = s => s.replace(net(s), () => tr(net(s)));
  const direct = e => [...e.childNodes].some(n => n.nodeType === 3 && mot(n.data));
  const CONTROLES = 'input, select, textarea, button, label, div, p, svg, canvas';
  (function visiter(e) {
    if (/^(script|style|svg)$/i.test(e.tagName)) return;
    if (e.dataset.tr) { e.textContent = tr(e.dataset.tr); return; }                  // mot à deux sens : la clé est dans data-tr
    for (const a of ['title', 'aria-label', 'placeholder', 'alt', 'data-sft']) if (e.hasAttribute(a) && mot(e.getAttribute(a))) e.setAttribute(a, tr(net(e.getAttribute(a))));
    // Une phrase coupée par du gras ou une valeur se traduit d'un bloc, balises comprises
    if (direct(e) && [...e.children].some(c => c.textContent.trim()) && !e.querySelector(CONTROLES)) { e.innerHTML = tr(net(e.innerHTML)); return; }
    for (const n of [...e.childNodes]) {
      if (n.nodeType === 1) visiter(n);
      else if (n.nodeType === 3 && mot(n.data)) n.data = n.data.trim() === net(n.data) ? traduire(n.data) : ` ${tr(net(n.data))} `;
    }
  })(document.body);
  document.title = tr(document.title);
  document.documentElement.style.visibility = '';
}

document.documentElement.lang = LANGUE;
if (LANGUE !== 'fr') document.documentElement.style.visibility = 'hidden';   // pas d'éclair de français avant traduirePage()
