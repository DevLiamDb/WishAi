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

function brancherLangues() {
  let box = document.getElementById('langues');
  if (!box) {
    box = document.createElement('div');
    box.id = 'langues';
    box.className = 'langues';
    box.setAttribute('role', 'group');
    box.setAttribute('aria-label', 'Langue / Language');
    box.innerHTML = '<button type="button" lang="fr" data-langue="fr" title="Français">FR</button><button type="button" lang="en" data-langue="en" title="English">EN</button>';
    const hote = document.querySelector('.liens, .barre, header.app-bar, header, nav:not(#conv-list)') || document.body;
    hote.appendChild(box);
  }
  for (const b of box.querySelectorAll('button')) {
    b.setAttribute('aria-pressed', String(b.dataset.langue === LANGUE));
    b.onclick = async () => {
      if (b.dataset.langue === LANGUE) return;
      try {
        const r = await fetch('/api/app/lang', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ langue: b.dataset.langue }) });
        if (r.ok) location.reload();
      } catch { /* serveur injoignable */ }
    };
  }
}
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', brancherLangues);
else brancherLangues();
