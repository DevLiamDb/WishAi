// ─── AUTO-REDIRECT file:// → localhost ─────────────────────────────
(function() {
  if (window.location.protocol === 'http:') {
    try { localStorage.setItem('wishai_port', window.location.port); } catch(e) {}
    return;
  }
  if (window.location.protocol !== 'file:') return;
  const _p = localStorage.getItem('wishai_port') || '8763';   // 8763 : port de l'application
  fetch('http://localhost:' + _p + '/api/ping', {mode:'no-cors', signal:AbortSignal.timeout(1000)})
    .then(function() { window.location.replace('http://localhost:' + _p + '/ui/index.html'); })
    .catch(function() {});
})();

// ── Effets : vaporisation et états animés du chat ─────────────────
const VAPOR_MS = 1800;                      // vaporisation : 1,8 s partout
let rendered = false;                       // rien ne se vaporise au premier affichage
const barreLed = BarreLed(document.getElementById('prog-barre'));
const fxOn = () => rendered && !document.hidden && !matchMedia('(prefers-reduced-motion: reduce)').matches;
const restore = el => { el.style.visibility = el.style.opacity = el.style.transition = ''; };
const visible = el => el && el.getClientRects().length > 0;

// L'élément part en vapeur (copie par-dessus), puis redevient normal
function vaporOut(el) {
  if (!fxOn() || !window.Vaporize || !visible(el)) return Promise.resolve();
  return window.Vaporize.run(el, { ms: VAPOR_MS }).then(() => restore(el));
}
function vaporIn(el) {
  if (!fxOn() || !window.Vaporize || !visible(el)) return Promise.resolve();
  return window.Vaporize.appear(el, { ms: VAPOR_MS }).then(() => restore(el));
}

// État de l'entraînement : mêmes animations que dans le chat
let stateKey = '';
function setState(kind, label) {
  const key = kind + '|' + label;
  if (key === stateKey) return;
  stateKey = key;
  const box = document.getElementById('state');
  if (window.WishState && WishState.kinds.includes(kind)) { box.replaceChildren(WishState.create(kind, { label })); return; }
  const el = document.createElement('span');
  el.className = 'state-plain' + (kind === 'bad' || kind === 'off' ? ' ' + kind : '');
  if (kind === 'bad' || kind === 'off') el.append(document.createElement('i'));   // un point seulement si ça ne tourne pas
  el.append(label);
  box.replaceChildren(el);
}

// Une phrase simple qui résume les chiffres
function setVerdict(level, text) {
  const el = document.getElementById('verdict'), changed = el.textContent !== text;
  set('verdict', text);
  el.className = 'verdict ' + level;
  if (changed && fxOn() && el.animate) el.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 600, easing: 'ease-out' });
}

// ── Bilan : traduit les chiffres en réponses simples ──────────────
const num = v => v.toFixed(2).replace('.', VIRGULE);

// Sens de l'erreur sur les textes nouveaux. Elle « remonte » aussi quand le record date d'au moins 3 tests.
function direction(steps) {
  const vals = steps.map(s => s.val_loss), last = vals[vals.length - 1];
  const best = Math.min(...vals), since = vals.length - 1 - vals.lastIndexOf(best);
  if (trendDelta(steps) > TREND || (since >= 3 && last - best > TREND)) return 'up';
  return trendDelta(steps) < -TREND ? 'down' : 'flat';
}

// Un écart seul ne prouve rien : il faut aussi que les textes nouveaux ne progressent plus
function heart(steps) {
  const last = steps[steps.length - 1], gap = last.val_loss - last.train_loss, dir = direction(steps);
  const from = steps[Math.max(0, steps.length - 11)], learning = last.train_loss - from.train_loss < -TREND;
  if (gap >= 0.3 && (dir === 'up' || (dir === 'flat' && learning)))
    return ['co', tr('Oui'), tr('Il réussit bien mieux sur les textes qu’il étudie que sur des textes nouveaux : il récite.')];
  if (gap >= 0.3 && dir === 'down') return ['cy', tr('Un peu'), tr('L’écart est grand, mais il progresse encore sur des textes nouveaux.')];
  if (gap >= 0.1 && dir === 'up') return ['cy', tr('Un peu'), tr('L’écart se creuse et il ne progresse plus sur des textes nouveaux.')];
  if (gap >= 0.3) return ['cy', tr('Un peu'), tr('L’écart est grand, mais il ne se creuse plus.')];
  return ['cg', tr('Non'), tr('Il se débrouille presque aussi bien sur des textes qu’il n’a jamais vus.')];
}

function progress(steps) {
  const last = steps[steps.length - 1].val_loss, from = steps[Math.max(0, steps.length - 11)].val_loss;
  const best = steps.reduce((a, b) => b.val_loss < a.val_loss ? b : a), n = Math.min(10, steps.length - 1);
  const over = n > 1 ? tr`Sur les ${n} derniers tests` : tr('Depuis le test précédent');
  const dir = direction(steps);
  if (dir === 'down') return ['cg', tr('Oui'), tr`${over}, son erreur est passée de ${num(from)} à ${num(last)}. Plus bas, c’est mieux.`];
  if (dir === 'up') return ['cy', tr('Non, il recule'), tr`Son erreur est remontée à ${num(last)}. Son record est ${num(best.val_loss)}, à l’étape ${best.step.toLocaleString(LOCALE)}.`];
  return ['cb', tr('Presque plus'), tr`${over}, son erreur ne bouge presque pas (${num(last)}).`];
}

function writing(steps) {
  const v = steps[steps.length - 1].val_loss, n = Math.round(Math.exp(v)).toLocaleString(LOCALE);
  const why = tr`Pour chaque morceau de mot, il hésite entre environ ${n} choix.`;
  return v < 2 ? ['cg', tr('Oui'), why] : v < 3 ? ['cb', tr('Moyennement'), why] : ['cb', tr('Pas encore'), tr`${why} C’est normal au début.`];
}

function machine() {
  const on = [...document.querySelectorAll('.alertbox.on')], text = on.map(e => e.textContent).join('. ') + '.';
  if (on.some(e => e.classList.contains('ab-danger'))) return ['cr', tr('Non'), text];
  if (on.length) return ['co', tr('Il force un peu'), text];
  return ['cg', tr('Oui'), tr('Mémoire et température sont normales.')];
}

// ── Bilan d'un entraînement fini : le parcours, ses moments forts, ses textes ──
const choix = v => Math.max(1, Math.round(Math.exp(v))).toLocaleString(LOCALE);
const etapeDe = s => tr`Étape ${s.step.toLocaleString(LOCALE)}`;

function moments(steps) {
  const best = steps.reduce((a, b) => b.val_loss < a.val_loss ? b : a);
  const pas = steps.slice(1).map((s, i) => ({ s, de: steps[i], d: s.val_loss - steps[i].val_loss }));
  const bond = pas.reduce((a, b) => b.d < a.d ? b : a);
  const res = [{ nom: tr('Meilleur moment'), c: 'var(--green)', s: best, titre: etapeDe(best),
    texte: tr`Son erreur n’a jamais été aussi basse : ${num(best.val_loss)}.` }];
  const autres = pas.filter(p => p.s !== best && p !== bond);
  if (autres.length) {
    const pire = autres.reduce((a, b) => b.d > a.d ? b : a), de = num(pire.de.val_loss), a = num(pire.s.val_loss);
    res.push({ nom: tr('Pire moment'), c: 'var(--orange)', s: pire.s, titre: etapeDe(pire.s),
      texte: de === a ? tr`Il a fait du surplace : son erreur est restée à ${a}.`
        : pire.d > 0 ? tr`Il a reculé : son erreur est remontée de ${de} à ${a}.`
        : tr`Son passage le plus lent : son erreur est seulement passée de ${de} à ${a}.` });
  }
  if (bond.d < 0) res.push({ nom: tr('Plus grand bond'), c: 'var(--ia-doux)', s: bond.s, titre: tr`${bond.de.step.toLocaleString(LOCALE)} à ${bond.s.step.toLocaleString(LOCALE)}`,
    texte: tr`En un seul test, son erreur est passée de ${num(bond.de.val_loss)} à ${num(bond.s.val_loss)}.` });
  return res;
}

function courbe(steps, points) {
  const x0 = steps[0].step, dx = steps.at(-1).step - x0 || 1, vals = steps.map(s => s.val_loss);
  const haut = Math.max(...vals), dy = haut - Math.min(...vals) || 1;
  const X = s => (s.step - x0) / dx * 100, Y = s => (haut - s.val_loss) / dy * 100;
  const box = Wish.el('div', { className: 'b-courbe' });
  const trait = steps.map((s, i) => (i ? 'L' : 'M') + X(s).toFixed(2) + ' ' + Y(s).toFixed(2)).join('');
  box.innerHTML = `<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="${trait}" fill="none" stroke="var(--ia-vif)" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/></svg>`;
  for (const p of points) {
    const i = Wish.el('i', { title: tr`${p.nom} : ${p.titre}` });
    i.style.cssText = `--c:${p.c};left:${X(p.s)}%;top:${Y(p.s)}%`;
    box.append(i);
  }
  return box;
}

// Les essais commencent souvent par un bout de ponctuation et s'arrêtent au milieu d'un mot
function extrait(t) {
  const net = (t || '').replace(/\uFFFD/g, '').replace(/^[^\p{L}\p{N}]+/u, '').trim();
  return net.length > 90 ? net.replace(/\s+\S*$/, '') + '…' : net;
}

function recit(data, steps) {
  const { el } = Wish, premier = steps[0], dernier = steps.at(-1), hp = data.hyperparams || {};
  const best = steps.reduce((a, b) => b.val_loss < a.val_loss ? b : a), forts = moments(steps);
  const [avant, apres] = [choix(premier.val_loss), choix(best.val_loss)];
  const res = [];
  if (avant !== apres) res.push(el('div', { className: 'b-choix' }, el('b', { textContent: avant }), el('span', { textContent: '→' }), el('b', { textContent: apres }),
    el('p', { textContent: tr`Pour deviner le morceau de mot suivant, il hésitait entre environ ${avant} choix au premier test. À son meilleur moment, il n’hésite plus qu’entre ${apres}.` })));
  res.push(courbe(steps, forts), el('div', { className: 'b-axe' }, el('span', { textContent: etapeDe(premier) }),
    el('span', { textContent: tr('Son erreur sur des textes nouveaux. Plus bas, c’est mieux.') }), el('span', { textContent: etapeDe(dernier) })));
  res.push(el('div', { className: 'b-moments' }, ...forts.map(m => {
    const c = el('div', { className: 'b-moment' }, el('h3', { textContent: m.nom }), el('strong', { textContent: m.titre }), el('p', { textContent: m.texte.replaceAll(' :', '\u00a0:') }));
    c.style.setProperty('--c', m.c);
    return c;
  })));
  const ecrits = steps.filter(s => extrait(s.exemple));
  if (ecrits.length > 1) res.push(el('div', { className: 'b-textes' }, ...[[tr('Ce qu’il écrivait au début'), ecrits[0]], [tr('Ce qu’il écrit à la fin'), ecrits.at(-1)]]
    .map(([t, s]) => el('div', {}, el('small', { textContent: tr`${t} (étape ${s.step.toLocaleString(LOCALE)})` }), el('p', { textContent: extrait(s.exemple) })))));
  const garde = data.etat_garde;
  if (garde) res.push(el('p', { className: 'b-garde', textContent: tr`État gardé : étape ${garde.etape.toLocaleString(LOCALE)}, erreur ${num(garde.erreur)}.${data.arret_auto ? tr(' L’affinage s’est arrêté tout seul : l’erreur ne baissait plus.') : ''}` }));
  if (ecrits.length > 2) res.push(el('details', { className: 'b-phrases' }, el('summary', { textContent: tr`Toutes ses phrases (${ecrits.length})` }),
    el('ol', {}, ...ecrits.map(s => el('li', {}, el('small', { textContent: tr`étape ${s.step.toLocaleString(LOCALE)}` }), el('p', { textContent: s.exemple }))))));
  const n = data.iteration_courante || dernier.step, sft = data.mode === 'sft';
  const stats = [[tr('Durée'), fmtSec(dernier.temps || 0)], [tr('Étapes'), n.toLocaleString(LOCALE)],
    sft ? [tr('IA de départ'), data.modele_base || '—']
      : [tr('Texte lu'), tr`${Wish.fr(Math.round(n * (hp.batch_size || 0) * (hp.block_size || 0) * (hp.grad_accum_steps || 1) / 1e5) / 10)} M de morceaux`],
    [tr('Erreur finale'), num(dernier.val_loss)]];
  if (sft && data.n_exemples) stats.push([tr('Exemples'), data.n_exemples.toLocaleString(LOCALE)]);
  res.push(el('dl', { className: 'b-stats' }, ...stats.map(([t, v]) => el('div', {}, el('dt', { textContent: t }), el('dd', { textContent: v })))));
  return res;
}

// Discuter ou affiner : seulement si l'IA est bien enregistrée
let finVue = '';
async function finActions(nom, fini, essais = 0) {
  const acts = document.getElementById('fin-acts'), etats = document.getElementById('etats'), cle = fini && !suivie ? nom : '';
  if (cle === finVue && !essais) return;
  finVue = cle; acts.hidden = etats.hidden = true;
  if (!cle) return;
  let m;
  try { m = (await Wish.api('/api/app/models')).modeles.find(x => x.nom === nom); } catch {}
  if (finVue !== cle) return;
  if (!m) {                          // le modèle s'écrit encore juste après « terminé »
    if (essais < 5) setTimeout(() => finVue === cle && finActions(nom, true, essais + 1), 3000);
    return;
  }
  document.getElementById('fin-sft').hidden = !!m.affine;     // une IA affinée ne se réaffine pas
  etats.hidden = !m.fin;
  document.getElementById('fin-sft').href = 'finetune/index.html?base=' + encodeURIComponent(nom);
  acts.hidden = false;
}
document.getElementById('etats').addEventListener('click', async ev => {
  const choix = ev.target.dataset.choix, nom = finVue;
  if (!choix) return;
  const boutons = [...ev.currentTarget.querySelectorAll('button')];
  boutons.forEach(b => b.disabled = true);
  try {
    await Wish.api('/api/app/keep', { nom, choix });
    finVue = '';
    finActions(nom, true);
    if (choix !== 'meilleur') update();
  } catch (e) { const a = document.getElementById('hero-alert'); a.textContent = e.message; a.hidden = false; }
  boutons.forEach(b => b.disabled = false);
});
document.getElementById('fin-chat').addEventListener('click', async ev => {
  const b = ev.currentTarget;
  b.disabled = true; b.setAttribute('aria-busy', 'true'); b.textContent = tr('Ouverture du chat…');
  const libre = () => { b.disabled = false; b.removeAttribute('aria-busy'); b.textContent = tr('Discuter avec lui'); };
  addEventListener('pageshow', libre, { once: true });   // retour arrière
  try { location.href = (await Wish.api('/api/app/chat', { nom: finVue })).url; }
  catch (e) { libre(); const a = document.getElementById('hero-alert'); a.textContent = e.message; a.hidden = false; }
});

let run = null;                               // dernier état reçu : { data, stopped, old, done, measured }
function renderReport() {
  if (!run) return;
  const { data, stopped, old, done, measured } = run, steps = data.steps || [];
  const wait = ['cb', tr('Trop tôt'), tr('Il faut au moins deux tests pour le dire.')], ready = steps.length > 1;
  const adv = ready ? progress(steps) : wait, mem = ready ? heart(steps) : wait;
  const sft = data.mode === 'sft';
  const wr = steps.length ? writing(steps) : ['cb', tr('Trop tôt'), tr('Il n’a pas encore passé de test.')];
  const pc = measured ? machine() : ['cb', tr('Pas de mesure'), tr('La mémoire et la température ne sont pas encore connues.')];
  const live = !stopped && !done, past = done || old;
  const rows = [
    [past ? tr('Progressait-il encore à la fin ?') : tr('Est-ce qu’il avance bien ?'), adv],
    [past ? tr('A-t-il appris par cœur ?') : tr('Est-ce qu’il apprend par cœur ?'), mem],
    [sft ? tr('Est-ce qu’il répond bien ?') : tr('Est-ce qu’il écrit bien ?'), wr],
  ];
  if (live) rows.push([pourMachine(tr('Est-ce que le PC tient le coup ?')), pc]);

  // La phrase du haut et le conseil suivent le problème le plus grave
  const [level, text, todo] =
    old ? ['cb', tr('Voici les chiffres du dernier entraînement.'), tr('Pour continuer, reviens à l’accueil.')]
    : estArrete(data) ? ['cb', tr('L’entraînement est arrêté.'), tr('Pour continuer, reviens à l’accueil.')]
    : stopped ? ['cr', tr('L’entraînement ne répond plus.'), tr('Regarde le journal, il est peut-être arrêté ou bloqué.')]
    : done ? ['cg', tr('C’est fini. Il est prêt à discuter.'), mem[0] === 'co'
      ? tr('Essaie-le dans le chat. Pour l’améliorer, ajoute des textes plus variés.') : tr('Essaie-le dans le chat.')]
    : data.status === 'pause_voulue' ? ['cb', tr('En pause, comme tu l’as demandé.'), tr('Clique sur « Reprendre » quand tu veux continuer.')]
    : data.status === 'pause_thermique' ? ['cr', tr('Ton PC refroidit, l’entraînement est en pause.'), tr('Rien : il reprendra tout seul.')]
    : data.status === 'pause' ? ['cy', tr('En pause : la mémoire du PC est presque pleine.'), tr('Ferme quelques applications, il reprendra tout seul.')]
    : data.status === 'arret_critique' ? (pauseMemoire(data)
      ? ['cr', tr('En pause : la mémoire du PC est pleine.'), tr('Ferme des applications, il reprendra tout seul quand il y aura assez de place.')]
      : ['cr', tr('En pause : la carte graphique est trop chaude ou pleine.'), tr('Laisse le PC refroidir et ferme les jeux ou vidéos. Il reprendra tout seul.')])
    : pc[0] === 'cr' ? ['cr', tr('Problème : ton PC est en difficulté.'), tr('Ferme les autres applications et laisse le PC refroidir.')]
    : mem[0] === 'co' ? ['co', tr('Problème : il apprend par cœur.'), tr('Continuer ne l’aidera sans doute plus. Ajoute des textes plus variés, puis relance.')]
    : pc[0] === 'co' ? ['co', tr('Il apprend, mais ton PC chauffe.'), tr('Laisse de l’air autour du PC. L’entraînement ralentit tout seul.')]
    : !ready ? ['cb', tr('Il vient de commencer.'), tr('Rien, attends les premiers tests.')]
    : adv[0] === 'cy' ? ['cy', tr('À surveiller : son erreur remonte.'), tr('Attends encore quelques tests. Si ça continue, tu peux arrêter : sa meilleure version est gardée.')]
    : adv[0] === 'cb' ? ['cb', tr('Aucun problème, mais il ne progresse presque plus.'), tr('Tu peux le laisser finir. Pour aller plus loin, ajoute des textes ou prends un modèle plus grand.')]
    : mem[0] === 'cy' ? ['cy', tr('Il progresse, mais commence à apprendre par cœur.'), tr('Laisse-le tourner et surveille les prochains tests.')]
    : ['cg', tr('Aucun problème : il progresse bien.'), tr('Rien, laisse-le tourner.')];
  const mots = t => !sft ? t : t.replaceAll(tr('L’entraînement'), tr('L’affinage')).replaceAll(tr('l’entraînement'), tr('l’affinage'))
    .replaceAll(tr('des textes plus variés'), tr('des exemples plus variés')).replaceAll(tr('des textes ou'), tr('des exemples ou'));
  setVerdict(level, mots(pourMachine(text)));

  const few = live && ready && steps.length < 5 ? tr(' Il y a encore peu de tests, ce bilan peut changer.') : '';
  const conseil = pourMachine(todo);
  set('todo', tr`À faire : ${mots(conseil[0].toLowerCase() + conseil.slice(1))}${few}`);
  const box = document.getElementById('qa'), key = JSON.stringify(rows);
  if (box.dataset.key !== key) {              // on ne redessine que si une réponse change
    box.dataset.key = key;
    box.replaceChildren(...rows.map(([q, [c, a, why]]) => {
      const row = document.createElement('div'), dt = document.createElement('dt'), dd = document.createElement('dd');
      const an = document.createElement('div'), wy = document.createElement('div');
      dt.textContent = q; an.textContent = a; wy.textContent = why;
      an.className = 'answer ' + c; wy.className = 'why';
      if (sft) wy.textContent = why.replaceAll(tr('textes'), tr('exemples'));
      dd.append(an, wy); row.append(dt, dd);
      return row;
    }));
  }
  const raconte = (done || old || estArrete(data)) && ready, hist = document.getElementById('recit'), titre = document.getElementById('report-title');
  titre.textContent = raconte ? tr`Le bilan de ${data.nom_modele || tr('ton IA')}` : tr('Bilan');
  titre.classList.toggle('grand', raconte);
  const cleHist = raconte ? `${data.nom_modele}|${data.last_update}|${steps.length}` : '';
  if (hist.dataset.cle !== cleHist) {
    hist.dataset.cle = cleHist;
    hist.replaceChildren(...(raconte ? recit(data, steps) : []));
    hist.hidden = !raconte;
  }
  if (raconte) document.getElementById('sample-tile').hidden = true;   // le bilan montre déjà ses textes
  finActions(data.nom_modele, done || estArrete(data));
  document.getElementById('report').hidden = false;
}

// Le texte d'essai se récrit mot par mot, avec la condensation du chat
let shownSample = null, sampleRun = 0;
async function showSample(text) {
  if (text === shownSample) return;
  shownSample = text;
  const box = document.getElementById('gen-text'), run = ++sampleRun;
  if (!fxOn() || !window.WishState || !visible(box)) { box.textContent = text; return; }
  const condense = WishState.condenser(box, () => 450);
  const words = text.match(/\S+\s*/g) || [text];
  const per = Math.min(60, 1500 / words.length);
  let out = '';
  box.textContent = '';
  for (const word of words) {
    out += word;
    box.textContent = out;
    condense();
    await new Promise(r => setTimeout(r, per));
    if (run !== sampleRun) return;
  }
}

// Accès direct : le dashboard reste affiché même sans entraînement (#dashboard dans l'adresse)
let manual = location.hash === '#dashboard';
// « Accueil » demandé : on y reste, même si un entraînement tourne
let pinned = location.hash === '#accueil';
// Bilan d'une IA précise (#bilan=nom), même si une autre s'est entraînée depuis
const bilanVoulu = () => {
  if (!location.hash.startsWith('#bilan=')) return null;
  try { return decodeURIComponent(location.hash.slice(7)); } catch { return null; }
};
// Suivi d'une autre machine (#machine=utilisateur@adresse) : la même page, avec le journal lu là-bas
const machineVoulue = () => {
  if (!location.hash.startsWith('#machine=')) return null;
  try { return decodeURIComponent(location.hash.slice(9)); } catch { return null; }
};
let bilan = bilanVoulu();
let suivie = machineVoulue(), lue, lueA = 0, lecture = false, panne = '', enPreparation = '', arretDemande = false;
if (suivie) manual = true;

// Les phrases qui parlent de « ton PC » désignent la machine suivie
function pourMachine(phrase) {
  if (!suivie) return phrase;
  const autre = new Map([
    [tr('Est-ce que le PC tient le coup ?'), () => tr('Est-ce que la machine tient le coup ?')],
    [tr('Ton PC refroidit, l’entraînement est en pause.'), () => tr('La machine refroidit, l’entraînement est en pause.')],
    [tr('En pause : la mémoire du PC est presque pleine.'), () => tr('En pause : la mémoire de la machine est presque pleine.')],
    [tr('En pause : la mémoire du PC est pleine.'), () => tr('En pause : la mémoire de la machine est pleine.')],
    [tr('Problème : ton PC est en difficulté.'), () => tr('Problème : la machine est en difficulté.')],
    [tr('Ferme les autres applications et laisse le PC refroidir.'), () => tr('Laisse la machine refroidir, à un endroit aéré.')],
    [tr('Il apprend, mais ton PC chauffe.'), () => tr('Il apprend, mais la machine chauffe.')],
    [tr('Laisse de l’air autour du PC. L’entraînement ralentit tout seul.'), () => tr('Laisse de l’air autour de la machine. Elle ralentit toute seule.')],
    [tr('Pause : le PC refroidit…'), () => tr('Pause : la machine refroidit…')],
  ]).get(phrase);
  return autre ? autre() : phrase;
}

function afficherMachine() {
  document.body.classList.toggle('distante', !!suivie);
  if (!suivie) document.body.classList.remove('sans-carte');
  const titre = document.querySelector('#pane-machine .sec-title'), sansCarte = document.body.classList.contains('sans-carte');
  titre.dataset.base ??= titre.textContent;
  titre.textContent = suivie ? tr('Est-ce que la machine tient le coup ?') : titre.dataset.base;
  const chaud = document.getElementById('temp-val').closest('.card').querySelector('h3');
  chaud.dataset.base ??= chaud.textContent;
  chaud.textContent = sansCarte ? tr('Température du processeur') : chaud.dataset.base;
  for (const [el, texte] of [[document.querySelector('#v-temp').closest('div').querySelector('dt'), tr('Processeur')],
    [document.getElementById('temp-warn'), tr('Processeur chaud')],
    [document.getElementById('cpu-val').closest('.card').querySelector('.helper'), tr('Il fait tous les calculs.')]]) {
    el.dataset.base ??= el.textContent;
    el.textContent = sansCarte ? texte : el.dataset.base;
  }
}

function changerDeMachine() {
  suivie = machineVoulue(); lue = undefined; lueA = 0; panne = enPreparation = ''; arretDemande = false;
  resetDash(); lastModel = null;
  document.getElementById('no-run-title').textContent = tr('Aucun entraînement pour l’instant');
  for (const id of ['machine-pause', 'machine-stop']) document.getElementById(id).hidden = true;
  afficherMachine();
}

// La machine n'a plus de journal : l'IA terminée a été copiée ici puis retirée là-bas, et la copie dit comment
// ça s'est fini. Sans copie (arrêt avant la première sauvegarde), on garde les derniers chiffres vus.
async function apresLaMachine(vu) {
  try {
    const r = await fetch(`/model/${encodeURIComponent(vu.nom_modele)}/log_active.json?t=` + Date.now());
    const ici = r.ok ? await r.json() : null;
    if (ici?.debut === vu.debut) return ici;
  } catch {}
  return /^(termine|converge)$/.test(vu.status) ? vu : { ...vu, status: 'arrete' };
}

// undefined : la première réponse n'est pas encore là
async function lireMachine() {
  const cible = suivie;
  if (lecture || Date.now() - lueA < 8000) return lue;
  lecture = true;
  try {
    const r = await Wish.api('/api/app/remote', { cible, action: 'journal' });
    if (cible !== suivie) return undefined;
    const j = r.journal;
    const suite = j ? { ...j, last_update: Date.now() / 1000 - j.age, temp_gpu: j.temp || 0 }
      : lue && !(r.preparation && r.en_cours) ? await apresLaMachine(lue) : null;
    if (cible !== suivie) return undefined;
    lue = suite;
    panne = ''; enPreparation = !j && r.preparation && r.en_cours ? r.modele : '';
    document.body.classList.toggle('sans-carte', j?.hyperparams?.device === 'cpu');
    const pause = document.getElementById('machine-pause');
    const attend = /^pause/.test(j?.status || '');
    pause.hidden = !r.en_cours || !j || j.mode === 'sft';
    pause.dataset.action = attend ? 'unpause' : 'pause';
    pause.textContent = attend ? tr('Reprendre') : tr('Mettre en pause');
    // L'arrêt propre attend la fin de l'étape en cours : sur une petite machine, près d'une minute
    arretDemande &&= r.en_cours;
    const arret = document.getElementById('machine-stop');
    arret.hidden = !r.en_cours;
    arret.disabled = arretDemande;
    arret.textContent = arretDemande ? tr('Arrêt en cours') : tr('Arrêter l’entraînement');
    afficherMachine();
  } catch (e) {
    if (cible !== suivie) return undefined;
    panne = e.message; lue ??= null;
  } finally { lecture = false; lueA = Date.now(); }
  return lue;
}

for (const id of ['machine-pause', 'machine-stop']) document.getElementById(id).addEventListener('click', async e => {
  const bouton = e.currentTarget;
  bouton.disabled = true;
  try {
    await Wish.api('/api/app/remote', { cible: suivie, action: bouton.dataset.action }); lueA = 0;
    if (bouton.dataset.action === 'stop') { arretDemande = true; bouton.textContent = tr('Arrêt en cours'); return; }
  } catch (err) { setState('bad', err.message); }
  bouton.disabled = false;
});
window.addEventListener('hashchange', () => {
  pinned = location.hash === '#accueil'; manual = location.hash === '#dashboard'; bilan = bilanVoulu();
  if (machineVoulue() !== suivie) changerDeMachine();
  if (suivie) manual = true;
  appState = null; update();
  if (bilan || suivie) scrollTo({ top: 0 });
});
function setManual(on) {
  manual = on; pinned = !on; bilan = null;
  history.replaceState(null, '', on ? '#dashboard' : '#accueil');
  if (suivie) changerDeMachine();
  appState = null;                          // force le réaffichage
  update();
}
document.getElementById('go-home').hidden = false;
document.getElementById('open-dash').addEventListener('click', () => setManual(true));
document.getElementById('go-home').addEventListener('click', () => setManual(false));
document.getElementById('no-run-btn').addEventListener('click', () => {
  setManual(false);
  const creer = document.getElementById('new-ai');
  if (!creer.hidden && creer.getAttribute('aria-expanded') !== 'true') creer.click();
});

function showNoRun() {
  applyState('running');
  resetDash();                              // les chiffres d'un modèle supprimé ne restent pas
  document.getElementById('dashboard').classList.add('vide');
}

// Onglets (flèches gauche/droite comprises)
const tabs = [...document.querySelectorAll('.tab')];
function selectTab(tab) {
  for (const t of tabs) {
    const on = t === tab;
    t.setAttribute('aria-selected', on);
    t.tabIndex = on ? 0 : -1;
    document.getElementById(t.getAttribute('aria-controls')).hidden = !on;
  }
}
tabs.forEach((t, i) => {
  t.addEventListener('click', () => selectTab(t));
  t.addEventListener('keydown', e => {
    const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (!d) return;
    const next = tabs[(i + d + tabs.length) % tabs.length];
    selectTab(next); next.focus();
  });
});

// ── Courbes (canvas, sans dépendance : le dashboard marche hors ligne) ──
function makeChart(canvas, readout) {
  const ctx = canvas.getContext('2d');
  const PAD = { l: 40, r: 8, t: 8, b: 24 };
  let series = [], hover = null;
  const fr = n => Math.round(n).toLocaleString(LOCALE);

  function draw() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = w * dpr; canvas.height = h * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    ctx.font = '11px Geist, system-ui, sans-serif';
    const pts = series.flatMap(s => s.points);
    readout.textContent = '';
    if (!pts.length) return;
    const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
    const x0 = Math.min(...xs), x1 = Math.max(...xs, x0 + 1);
    let y0 = Math.min(...ys), y1 = Math.max(...ys);
    const margin = (y1 - y0) * 0.08 || 0.1; y0 -= margin; y1 += margin;
    const X = v => PAD.l + (v - x0) / (x1 - x0) * (w - PAD.l - PAD.r);
    const Y = v => PAD.t + (1 - (v - y0) / (y1 - y0)) * (h - PAD.t - PAD.b);

    ctx.fillStyle = '#8a8d99'; ctx.strokeStyle = '#1d1d21'; ctx.lineWidth = 1;
    ctx.textBaseline = 'middle'; ctx.textAlign = 'right';
    for (let i = 0; i <= 4; i++) {
      const v = y0 + (y1 - y0) * i / 4;
      ctx.beginPath(); ctx.moveTo(PAD.l, Y(v)); ctx.lineTo(w - PAD.r, Y(v)); ctx.stroke();
      ctx.fillText(v.toFixed(1), PAD.l - 8, Y(v));
    }
    ctx.textBaseline = 'bottom';
    const ticks = w < 500 ? 2 : 5;
    for (let i = 0; i <= ticks; i++) {
      const v = x0 + (x1 - x0) * i / ticks;
      ctx.textAlign = i === 0 ? 'left' : i === ticks ? 'right' : 'center';
      ctx.fillText(fr(v), X(v), h - 4);
    }

    ctx.lineWidth = 2; ctx.lineJoin = 'round';
    for (const s of series) {
      ctx.strokeStyle = s.color; ctx.setLineDash(s.dash ? [5, 4] : []);
      ctx.beginPath();
      s.points.forEach((p, i) => i ? ctx.lineTo(X(p[0]), Y(p[1])) : ctx.moveTo(X(p[0]), Y(p[1])));
      ctx.stroke();
    }
    ctx.setLineDash([]);

    if (hover === null) return;
    const target = x0 + (hover - PAD.l) / (w - PAD.l - PAD.r) * (x1 - x0);
    const step = xs.reduce((a, b) => Math.abs(b - target) < Math.abs(a - target) ? b : a);
    ctx.strokeStyle = '#4a4d57'; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(X(step), PAD.t); ctx.lineTo(X(step), h - PAD.b); ctx.stroke();
    const parts = [];
    for (const s of series) {
      const p = s.points.find(q => q[0] === step);
      if (!p) continue;
      ctx.fillStyle = s.color;
      ctx.beginPath(); ctx.arc(X(step), Y(p[1]), 3.5, 0, 7); ctx.fill();
      parts.push(s.name + ' ' + p[1].toFixed(4));
    }
    readout.textContent = tr`Étape ${fr(step)} · ${parts.join(' · ')}`;
  }

  canvas.addEventListener('pointermove', e => { hover = e.offsetX; draw(); });
  canvas.addEventListener('pointerleave', () => { hover = null; draw(); });
  // Au clavier : flèches gauche et droite d'une étape à l'autre
  canvas.tabIndex = 0;
  readout.setAttribute('aria-live', 'polite');
  let choisie = null;
  canvas.addEventListener('keydown', e => {
    const xs = [...new Set(series.flatMap(s => s.points.map(p => p[0])))].sort((a, b) => a - b);
    const pas = { ArrowLeft: -1, ArrowRight: 1, Home: -Infinity, End: Infinity }[e.key];
    if (!pas || !xs.length) return;
    e.preventDefault();
    choisie = Math.max(0, Math.min(xs.length - 1, (choisie ?? xs.length) + pas));
    const x1 = Math.max(xs[xs.length - 1], xs[0] + 1);
    hover = PAD.l + (xs[choisie] - xs[0]) / (x1 - xs[0]) * (canvas.clientWidth - PAD.l - PAD.r);
    draw();
  });
  new ResizeObserver(draw).observe(canvas);

  return {
    set(next) {
      series = next.map(s => ({ ...s, points: s.points.filter(p => Number.isFinite(p[0]) && Number.isFinite(p[1])) }));
      draw();
    }
  };
}
const chart = makeChart(document.getElementById('loss-chart'), document.getElementById('loss-readout'));

// ── Métadonnées hyperparamètres ────────────────────────────────────
const PARAM_META = {
  nb_params:     { label:tr('Paramètres'),          desc:tr('La taille du cerveau du modèle.') },
  n_layer:       { label:tr('Couches'),             desc:tr('Blocs de réflexion empilés.') },
  n_head:        { label:tr('Têtes d’attention'),   desc:tr('Regards différents sur le texte.') },
  n_embd:        { label:tr('Largeur'),             desc:tr('Nombres qui décrivent un token.') },
  block_size:    { label:tr('Mémoire de lecture'),  desc:tr('Tokens lus d’un coup (contexte).') },
  batch_size:    { label:tr('Exemples par étape'),  desc:tr('Appelé « batch ».') },
  dropout:       { label:tr('Oubli volontaire'),    desc:tr('Dropout : évite le par cœur.') },
  learning_rate: { label:tr('Taille des pas'),      desc:tr('Learning rate de départ.') },
  taille_vocab:  { label:tr('Vocabulaire'),         desc:tr('Tokens différents connus.') },
  max_iters:     { label:tr('Étapes prévues'),      desc:tr('Durée de l’entraînement.') },
};
// Echappe tout texte issu des logs/checkpoints avant de l'insérer en HTML
function escHtml(v) {
  return String(v == null ? '' : v).replace(/[&<>"']/g, c => (
    {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

function fmtParam(k, v) {
  if (k === 'nb_params')     return (v / 1e6).toFixed(1) + 'M';
  if (k === 'learning_rate') return v.toExponential(0);
  if (k === 'max_iters' && v >= 999_999_000) return '∞';
  return typeof v === 'number' && v >= 10000 ? v.toLocaleString(LOCALE) : v;
}

// ── État global ────────────────────────────────────────────────────
let bestVal     = Infinity;
let bestStep    = 0;
let lastModel   = null;
let appState    = 'idle';
let lastCkpt    = Infinity;
let savingUntil = 0;

const STALE_MS = 90_000;   // une évaluation et sa sauvegarde dépassent parfois 20 s
const STARTING_GRACE_MS = 300_000;  // garde l ecran Demarrage sans flasher vers idle

// ── Helpers ────────────────────────────────────────────────────────
function fmtSec(s) {
  if (s <= 0) return '< 1s';
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sc = Math.floor(s % 60);
  if (h > 0) return `${h}h ${m}m`;
  if (m > 0) return `${m}m ${sc}s`;
  return `${sc}s`;
}
function fmtToks(n) {
  if (n >= 1e9) return (n/1e9).toFixed(2)+'B';
  if (n >= 1e6) return (n/1e6).toFixed(1)+'M';
  if (n >= 1e3) return (n/1e3).toFixed(0)+'K';
  return String(n);
}
const LOSS_SCALE = [          // [sous ce seuil, couleur, mot]
  [1.5, 'g', tr('Très bon')],
  [2.0, 'g', tr('Bon')],
  [3.0, 'b', tr('Moyen')],              // étape normale : ce n'est pas un problème
  [5.0, 'b', tr('En apprentissage')],   // normal au démarrage : une information, pas une alerte
  [Infinity, 'b', tr('Début')],
];
const lossLevel = v => LOSS_SCALE.find(l => v < l[0]) || LOSS_SCALE[LOSS_SCALE.length - 1];
function lossColor(v) { return 'c' + lossLevel(v)[1]; }
function lossTag(v) { const [, c, word] = lossLevel(v); return ['t' + c, word]; }

// Jauges : mêmes seuils pour la barre et pour l'alerte
const gaugeClass = (v, yellow, orange, red = Infinity) =>
  'gauge-fill' + (v > red ? ' gd' : v > orange ? ' go' : v > yellow ? ' gw' : '');

// Tendance : une seule fenêtre et un seul seuil, pour le résumé comme pour le détail
const TREND = 0.02;
const trendDelta = steps => steps[steps.length - 1].val_loss - steps[Math.max(0, steps.length - 11)].val_loss;
function setTag(id, cls, txt, show = true) {
  const el = document.getElementById(id);
  el.style.display = show ? 'inline-block' : 'none';
  if (show) { el.className = 'mtag ' + cls; el.textContent = txt; }
}
function set(id, txt) { document.getElementById(id).textContent = txt; }
function cls(id, c)   { document.getElementById(id).className = c; }

// Bump animation on metric value change
function bump(id) {
  const el = document.getElementById(id);
  if (!el) return;
  el.classList.remove('bump');
  void el.offsetWidth; // force reflow
  el.classList.add('bump');
}

// Set metric value with bump animation when value changes
const _prevVals = {};
function setMetric(id, txt) {
  if (_prevVals[id] !== txt) {
    _prevVals[id] = txt;
    set(id, txt);
    bump(id);
  }
}

// ── Gestion des états de l'UI ──────────────────────────────────────
function applyState(newState) {
  if (pinned) newState = 'idle';
  if (appState === newState) return;
  appState = newState;
  const idle   = document.getElementById('idle-screen');
  const dash   = document.getElementById('dashboard');
  const show = newState !== 'idle';
  idle.classList.toggle('hidden', show);
  dash.classList.toggle('show', show);
  if (newState === 'starting') setState('tokenizer', tr('Préparation des données…'));
}

// ── Reset dashboard ────────────────────────────────────────────────
// Arrêt voulu, ou affinage coupé par la protection : lui ne reprend pas tout seul
const estArrete = data => data.status === 'arrete' || (data.status === 'arret_critique' && data.mode === 'sft');
const pauseMemoire = data => (data.memoire?.ram_pct || 0) >= 80;   // seuil critique le plus bas (protection.py)

function resetDash() {
  Object.keys(_prevVals).forEach(k => delete _prevVals[k]);
  bestVal = Infinity; bestStep = 0;
  chart.set([]);
  ['val-loss','train-loss','speed-val','eta-val','perp-val','best-val','gap-val','tok-val']
    .forEach(id => set(id, '—'));
  ['val-tag','train-tag','record-tag','perp-tag'].forEach(id => document.getElementById(id).style.display = 'none');
  set('best-step', tr('à l’étape —'));
  set('elapsed', '—'); set('prog-eta', '—'); set('eta-sub', tr('Fin prévue : —'));
  shownSample = null; sampleRun++;
  set('gen-text', tr('Le modèle n’a pas encore généré de texte.'));
  document.getElementById('gen-q').hidden = document.getElementById('gen-r').hidden = true;
  setVerdict('cb', tr('En attente du premier test.'));
  run = null; document.getElementById('report').hidden = true; finActions('', false);
  set('gap-num', '—');
  lastCkpt = Infinity; stateKey = '';
  _lastBestForEvent = Infinity; _events.length = 0;
  document.getElementById('param-grid').innerHTML = `<div class="helper">${tr('En attente…')}</div>`;
  barreLed.set(0);
  set('prog-pct', '0%'); set('iter-cur', '0'); set('iter-max', '/ —');
  // Reset sections collapsibles
  _lastBestForEvent = Infinity;
  _events.length = 0;
  const _evLog = document.getElementById('event-log');
  if (_evLog) _evLog.innerHTML = `<div class="event-item"><span class="event-step">—</span><span class="event-text">${tr('Aucun événement pour l’instant')}</span></div>`;
  ['delta-val','trend-txt','descent-rate','plateau-est',
   'toks-s','data-mo','eff-batch','ckpt-count',
   'params-per-layer','vram-theory','head-size','learn-state'].forEach(function(id) {
    const el = document.getElementById(id);
    if (el) { el.textContent = '—'; el.className = 'info-val'; }
  });
  ['delta-sub','trend-sub','plateau-sub','ckpt-sub','learn-sub'].forEach(function(id) {
    const el = document.getElementById(id);
    if (el) el.textContent = '—';
  });
}

// ── Perplexité ─────────────────────────────────────────────────────
function updatePerp(p) {
  setMetric('perp-val', p >= 100 ? String(Math.round(p)) : p.toFixed(1));
  const [c, t] = lossTag(Math.log(p));
  setTag('perp-tag', c, t);
}

// ── Hyperparamètres grid ───────────────────────────────────────────
function renderParams(hp) {
  const grid = document.getElementById('param-grid');
  grid.innerHTML = '';
  let i = 0;
  for (const [k, meta] of Object.entries(PARAM_META)) {
    if (hp[k] === undefined) continue;
    const el = document.createElement('div');     el.innerHTML = `<div class="label">${meta.label}</div><div class="info-val">${escHtml(fmtParam(k,hp[k]))}</div><p class="helper">${meta.desc}</p>`;
    grid.appendChild(el);
    i++;
  }
}

// ── Mémoire (depuis log ou monitor.py) ────────────────────────────
function updateMem(mem, temp, vramLimitGo, ramLimitGo) {
  if (!mem) return;
  // VRAM
  const vu = mem.vram_go || 0, vt = mem.vram_total_go || 0, vp = mem.vram_pct || 0;
  set('vram-val',   tr`${vu.toFixed(2)} Go`);
  set('vram-total', tr`/ ${vt.toFixed(1)} Go`);
  set('vram-pct',   vp.toFixed(1) + '%');
  const vb = document.getElementById('vram-bar');
  vb.style.width = Math.min(vp, 100) + '%';
  vb.className   = gaugeClass(vp, 70, 80, 85);
  if (vramLimitGo && vt > 0) {
    document.getElementById('vram-lim').style.left = (vramLimitGo/vt*100) + '%';
    set('vram-hint', tr`arrêt auto à ${vramLimitGo} Go`);
  }
  document.getElementById('vram-alert').classList.toggle('on', vp > 85);
  // RAM
  const ru = mem.ram_go || 0, rt = mem.ram_total_go || 0, rp = mem.ram_pct || 0;
  set('ram-val',   tr`${ru.toFixed(1)} Go`);
  set('ram-total', tr`/ ${rt.toFixed(1)} Go`);
  set('ram-pct',   rp.toFixed(1) + '%');
  const rb = document.getElementById('ram-bar');
  rb.style.width = Math.min(rp, 100) + '%';
  rb.className   = gaugeClass(rp, 60, 70, 80);
  if (ramLimitGo && rt > 0) {
    document.getElementById('ram-lim').style.left = (ramLimitGo/rt*100) + '%';
    set('ram-hint', tr`arrêt auto à ${ramLimitGo} Go`);
  }
  document.getElementById('ram-alert').classList.toggle('on', rp > 80);
  // CPU
  const cp = mem.cpu_pct || 0;
  set('cpu-val', cp.toFixed(0)); set('cpu-pct', tr('Charge actuelle'));
  const cb = document.getElementById('cpu-bar');
  cb.style.width = Math.min(cp, 100) + '%';
  cb.className   = gaugeClass(cp, 70, 90);
  // Température GPU
  const t = (temp !== undefined && temp !== null) ? temp : 0;
  if (t > 0) {
    set('temp-val', String(t));
    const te = document.getElementById('temp-val');
    te.className = t >= 89 ? 'cr' : t >= 80 ? 'co' : t >= 65 ? 'cy' : '';
    set('temp-pct',    t + '°C / 100°C');
    set('temp-status', t >= 89 ? tr('Surchauffe') : t >= 80 ? tr('Chaud') : t >= 65 ? tr('Tiède') : tr('Normale'));
    const tb = document.getElementById('temp-bar');
    tb.style.width = Math.min(t, 100) + '%';
    tb.className   = gaugeClass(t, 64, 79, 88);
    document.getElementById('temp-warn').classList.toggle('on', t >= 80 && t < 89);
    document.getElementById('temp-crit').classList.toggle('on', t >= 89);
  }
  const alerts = [...document.querySelectorAll('.alertbox.on')].map(e => e.textContent);
  document.getElementById('tab-machine').classList.toggle('warn', alerts.length > 0);
  set('hero-alert', alerts.join('. '));
  const soft = alerts.length > 0 && !document.querySelector('.ab-danger.on');   // simple avertissement : orange
  document.getElementById('hero-alert').classList.toggle('warn', soft);
  document.getElementById('tab-machine').classList.toggle('soft', soft);
  document.getElementById('hero-alert').hidden = !alerts.length || !!(run?.stopped || run?.done);   // plus rien à protéger
}


// ── Sections repliables ───────────────────────────────────────────
let _sectState = {};
try { _sectState = JSON.parse(localStorage.getItem('dashSections') || '{}'); } catch {}
document.querySelectorAll('details').forEach(d => {
  const id = d.id.slice(4);
  d.open = _sectState[id] === false;        // false = « pas fermée », choisie par l'utilisateur
  d.addEventListener('toggle', () => {
    _sectState[id] = !d.open;
    try { localStorage.setItem('dashSections', JSON.stringify(_sectState)); } catch {}
  });
});

// ── Journal des événements ────────────────────────────────────────────────
const _events = [];
let   _lastBestForEvent = Infinity;
function addEvent(step, icon, text) {
  const key = icon + text;
  if (_events.length > 0 && _events[0].key === key) return;
  _events.unshift({ step, icon, text, key });
  if (_events.length > 25) _events.pop();
  const log = document.getElementById('event-log');
  if (!log) return;
  log.innerHTML = _events.map((e, i) =>
    `<div class="event-item${i === 0 && rendered ? ' new' : ''}"><span class="event-step">${escHtml(tr`Étape ${Number(e.step).toLocaleString(LOCALE)}`)}</span><span>${escHtml(e.text)}</span></div>`
  ).join('');
}

// Les chiffres les plus utiles, sous la barre, tant que l'entraînement tourne
function chiffresCles(data, hp, fini) {
  const its = parseFloat(data.vitesse_its) || 0;
  document.getElementById('vite').hidden = fini || !its;
  if (fini || !its) return;
  const parPas = (hp.batch_size || 0) * (hp.block_size || 0) * (hp.grad_accum_steps || 1);
  const debit = its * parPas, attendu = data.debit_attendu || 0, part = attendu ? debit / attendu : 0;
  set('v-its', Wish.fr(its) + ' it/s');
  set('v-tok', fmtToks(Math.round(debit)) + '/s');
  set('v-avis', !part ? '' : part >= 1.15 ? tr('Rapide pour ce PC') : part >= .8 ? tr('Normale pour ce PC')
    : part >= .6 ? tr('Un peu lente pour ce PC') : tr('Lente : ferme d’autres programmes'));
  set('v-attendu', attendu ? tr`habituel ici : environ ${fmtToks(attendu)}/s` : '');
  if (data.mode === 'sft') {
    set('v-its', Wish.fr(Math.round(its * (hp.batch_size || 0))));
    set('v-tok', passages(data, hp));
    set('v-avis', '');
    set('v-attendu', data.n_exemples ? tr`sur ${data.n_exemples.toLocaleString(LOCALE)} exemples` : '');
  }
  set('v-temp', data.temp_gpu ? data.temp_gpu + ' °C' : '—');
  set('v-err', data.meilleure_val ? num(data.meilleure_val) : '—');
}

// ── updateDetails — appelée à chaque refresh ──────────────────────────────
function updateDetails(data, hp) {
  const steps = data.steps || [];
  const iter  = data.iteration_courante || 0;
  const speed = parseFloat(data.vitesse_its) || 0;
  const batch = hp.batch_size  || 4;
  const block = hp.block_size  || 256;
  const ga    = hp.grad_accum_steps || 1;
  const ckptI = hp.checkpoint_interval || 500;

  // ── Tendances ─────────────────────────────────────────────────────────
  if (steps.length >= 2) {
    const last  = steps[steps.length - 1];
    const ref   = steps[Math.max(0, steps.length - 11)];
    const delta = trendDelta(steps);
    const dStep = Math.max(last.step - ref.step, 1);
    const rate  = delta / dStep * 100;  // delta pour 100 étapes

    const deltaEl = document.getElementById('delta-val');
    deltaEl.textContent = (delta >= 0 ? '+' : '') + delta.toFixed(4);
    deltaEl.className = 'info-val ' + (delta < -TREND ? 'cg' : delta > TREND ? 'cy' : 'cb');
    set('delta-sub', delta < -TREND ? tr('↓ En amélioration') : delta > TREND ? tr('↑ En hausse') : tr('→ Stable'));

    const rateEl = document.getElementById('descent-rate');
    rateEl.textContent = (rate >= 0 ? '+' : '') + rate.toFixed(4);
    rateEl.className   = 'info-val ' + (delta < -TREND ? 'cg' : delta > TREND ? 'cy' : 'cb');

    const trendEl  = document.getElementById('trend-txt');
    const dir = direction(steps);
    if (dir === 'down') {
      trendEl.textContent = tr('↓ Descend'); trendEl.className = 'info-val cg';
      set('trend-sub', tr("L'IA apprend bien"));
    } else if (dir === 'up') {
      trendEl.textContent = tr('↑ Remonte'); trendEl.className = 'info-val cy';
      set('trend-sub', tr('Val Loss remonte — attention'));
    } else {
      trendEl.textContent = tr('→ Plateau'); trendEl.className = 'info-val cb';
      set('trend-sub', tr('Convergence proche'));
    }

    // -- Intégration Julia Insights --
    if (data.insights && data.insights.convergence && data.insights.convergence.status === "succès") {
      const conv = data.insights.convergence;
      set('plateau-est', tr`Valeur ~${conv.plateau.toFixed(4)}`);
      if (conv.etapes_restantes > 0) {
        set('plateau-sub', tr`dans ~${conv.etapes_restantes.toLocaleString(LOCALE)} étapes (${tr(conv.confiance)})`);
      } else {
        set('plateau-sub', tr`plateau atteint (${tr(conv.confiance)})`);
      }
    } else if (data.insights && data.insights.convergence) {
      set('plateau-est', '?'); set('plateau-sub', tr('données insuffisantes'));
    } else {
      set('plateau-est', '—'); set('plateau-sub', tr('en attente de Julia...'));
    }
  }

  // Calculées par Julia (go.py) : dans l'application il n'y en a pas, les deux cases disparaissent
  for (const id of ['plateau-est', 'chinchilla-risque']) {
    const noeud = document.getElementById(id);
    if (noeud) noeud.parentElement.hidden = !data.insights;
  }

  // Chinchilla Overfitting Risk
  if (data.insights && data.insights.chinchilla) {
    const chin = data.insights.chinchilla;
    set('chinchilla-risque', tr(chin.risque).toUpperCase());
    set('chinchilla-sub', tr`Ratio: ${chin.ratio} (cible 20)`);
    const chEl = document.getElementById('chinchilla-risque');
    chEl.className = 'info-val ' + ({ critique: 'cr', 'élevé': 'co', 'modéré': 'cy' }[chin.risque] || 'cg');
  } else {
    set('chinchilla-risque', '—');
    set('chinchilla-sub', tr('calcul...'));
  }
  
  if (data.lr_actuel) {
    set('lr-val', data.lr_actuel.toExponential(2));
    set('lr-sub', data.lr_actuel < hp.learning_rate * 0.99 ? tr("Cosine decay") : tr("Warmup ou stable"));
  } else {
    set('lr-val', hp.learning_rate || '—');
    set('lr-sub', tr('Fixe'));
  }

  // ── Performance ───────────────────────────────────────────────────────
  if (speed > 0) set('toks-s', fmtToks(Math.round(speed * batch * block * ga)) + '/s');
  const toksTotal = iter * batch * block * ga;
  set('data-mo', tr`${(toksTotal * 4 / 1_000_000).toFixed(1)} Mo`);
  set('eff-batch', String(batch * ga));
  set('sft-ex', data.n_exemples ? data.n_exemples.toLocaleString(LOCALE) : '—');
  set('sft-val', data.n_val ? data.n_val.toLocaleString(LOCALE) : '—');
  set('sft-pass', passages(data, hp));
  set('ckpt-count', String(Math.floor(iter / Math.max(ckptI, 1))));
  set('ckpt-sub', tr`toutes les ${ckptI} étapes`);

  // ── Modèle ────────────────────────────────────────────────────────────
  const nE = hp.n_embd || 0, nH = hp.n_head || 1, nL = hp.n_layer || 0;
  if (nE && nL) {
    set('params-per-layer', ((12 * nE * nE) / 1e6).toFixed(2) + 'M');
    const tot = hp.nb_params || (12 * nL * nE * nE + 32000 * nE);
    set('vram-theory', tr`${(tot * 4 / 1024 / 1024 / 1024).toFixed(2)} Go`);
  }
  if (nE && nH) set('head-size', String(Math.floor(nE / nH)));
  if (steps.length > 0) {
    const vl = steps[steps.length-1].val_loss;
    const [, ltxt] = lossTag(vl);
    const learnEl = document.getElementById('learn-state');
    learnEl.textContent = ltxt;
    learnEl.className = 'info-val ' + lossColor(vl);
    const tip = vl > 5 ? tr('Patience — apprentissage des bases') : vl > 3 ? tr('Structures acquises') : vl > 2 ? tr('Texte cohérent, continue !') : tr('Excellent niveau !');
    set('learn-sub', tip);
  }

  // ── Journal ───────────────────────────────────────────────────────────
  if (steps.length > 0) {
    const last = steps[steps.length-1];
    if (last.val_loss < _lastBestForEvent - 0.001) {
      _lastBestForEvent = last.val_loss;
      addEvent(last.step, '', tr`Nouveau meilleur résultat : ${last.val_loss.toFixed(4)}`);
    }
  }
  const statusMap = {
    pause_thermique: ['', tr('Pause thermique déclenchée')],
    pause:           ['', tr('Pause : mémoire presque pleine')],
    arret_critique:  ['', tr('Pause de sécurité')],
    converge:        ['', tr('Convergence atteinte !')],
    termine:         ['', tr('Entraînement terminé !')],
  };
  if (statusMap[data.status]) {
    const [ico, txt] = statusMap[data.status];
    addEvent(iter, ico, txt);
  }
}

// ── Suivi de session (détection nouvelle session go.py) ───────────────────
let lastSessionId = null;
let sessionNom = '';
let sessionStartMs = 0;

async function checkSession() {
  if (bilan || suivie) return;
  try {
    const r = await fetch('/system/session.json?t=' + Date.now());
    _applySession(r.ok ? await r.json() : {});
  } catch {}
}

// ── Fetch log ──────────────────────────────────────────────────────
async function fetchLog() {
  if (suivie) return lireMachine();
  try {
    const ar = bilan ? null : await fetch('/model/active.json?t=' + Date.now());
    if (bilan || ar.ok) {
      const nom = bilan || (await ar.json()).model;
      if (nom) {
        const nomUrl = encodeURIComponent(nom);
        const r = await fetch(`/model/${nomUrl}/log_active.json?t=` + Date.now());
        if (r.ok) {
          let logData = await r.json();
          // Fetch Julia insights if available
          try {
            const ri = await fetch(`/model/${nomUrl}/insights.json?t=` + Date.now());
            if (ri.ok) {
              logData.insights = await ri.json();
            }
          } catch {}
          return logData;
        }
      }
    }
  } catch {}
  return null;
}

// L'affinage a ses propres chiffres et ses propres mots
function modeSft(sft) {
  const d = document.getElementById('dashboard');
  d.classList.toggle('sft', sft);
  for (const el of d.querySelectorAll('[data-sft]')) {
    el.dataset.base ??= el.textContent;
    el.textContent = sft ? el.dataset.sft : el.dataset.base;
  }
  document.querySelector('#sample-tile .sec-title').textContent = sft ? tr('Ce qu’il répond en ce moment') : tr('Ce qu’il écrit en ce moment');
}
const passages = (data, hp) => data.n_exemples ? Wish.fr(Math.round((data.iteration_courante || 0) * (hp.batch_size || 0) / data.n_exemples * 10) / 10) : '—';

// ── Update principal ───────────────────────────────────────────────
// injectedData : données SSE déjà chargées (évite un fetch inutile)
async function update(injectedData) {
  if (pinned) { applyState('idle'); return; }
  if (bilan && injectedData !== undefined) return;   // direct d'un autre entraînement
  let data = (injectedData !== undefined) ? injectedData : await fetchLog();
  // Pendant la préparation, le journal lu est encore celui de l'IA précédente : on montre la nouvelle
  if (suivie && data === undefined) return;
  if (!bilan && !suivie && sessionNom && Date.now() - sessionStartMs < STARTING_GRACE_MS
      && (!data || data.nom_modele !== sessionNom && (data.last_update || 0) * 1000 < sessionStartMs)) {
    resetDash();
    lastModel = null;
    document.getElementById('dashboard').classList.remove('vide');
    applyState('starting');
    set('b-model', sessionNom);
    setState('tokenizer', tr('Préparation des données…'));
    window.WishTeinte?.(sessionNom);
    return;
  }

  if (suivie && !data) {
    if (enPreparation) {
      applyState('starting');
      document.getElementById('dashboard').classList.remove('vide');
      set('b-model', enPreparation); setState('tokenizer', tr('Préparation des données…'));
    } else {
      document.getElementById('no-run-title').textContent = panne || tr('Aucun entraînement pour l’instant');
      showNoRun();
    }
    return;
  }

  if (!data) {
    // Pendant le demarrage (session lancee mais logs pas encore ecrits :
    // chargement donnees / tokenizer / cache BPE), on garde l ecran
    // Demarrage au lieu de flasher vers idle.
    const enDemarrage = appState === 'starting' &&
                        sessionStartMs > 0 &&
                        (Date.now() - sessionStartMs) < STARTING_GRACE_MS;
    if (!enDemarrage) { if (manual) showNoRun(); else applyState('idle'); }
    return;
  }

  document.getElementById('dashboard').classList.remove('vide');
  // Les journaux d'affinage n'ont pas de progression, et les plus anciens disent « iter » au lieu de « step »
  (data.steps || []).forEach((s, i) => { s.step ??= s.iter ?? i; });
  const maxIters = data.hyperparams?.max_iters || 0;
  if (data.progression == null && maxIters && maxIters < 999_999_000)
    data.progression = Math.min(100, Math.round((data.iteration_courante || 0) / maxIters * 100));

  const lastUpdateMs = (data.last_update || 0) * 1000;
  const enPause = /^(pause|arret_critique)/.test(data.status);   // en pause, le journal n'est plus mis à jour : ce n'est pas un blocage
  const stale = lastUpdateMs > 0 && (Date.now() - lastUpdateMs) > (enPause ? 1_800_000 : STALE_MS);
  const isDone = (data.status === 'termine' || data.status === 'converge');
  const stopped = estArrete(data) || (stale && !isDone);
  // Au-delà d'un jour, c'est un vieux log : écran d'attente
  const old = stopped && Date.now() - lastUpdateMs > 86_400_000;
  // Un entraînement fini ou arrêté ne masque pas l'accueil
  if ((old || isDone || stopped) && !manual && !bilan && appState !== 'running') { applyState('idle'); return; }

  const modelKey = data.nom_modele || 'default';
  const changedModel = lastModel !== null && lastModel !== modelKey;
  if (changedModel) resetDash();
  lastModel = modelKey;

  if      (data.status === 'termine')  applyState('done');
  else if (data.status === 'converge') applyState('converge');
  else                                  applyState('running');

  const hp = data.hyperparams || {};

  // ── Badges header ─────────────────────────────────────────────
  window.WishTeinte?.(data.nom_modele);
  const nameEl = document.getElementById('b-model');
  if (changedModel && fxOn()) {
    vaporOut(nameEl).then(() => vaporIn(nameEl));
    nameEl.textContent = data.nom_modele || '—';
  } else set('b-model', data.nom_modele || '—');

  set('b-preset', data.preset || '—');

  const modeEl  = document.getElementById('b-mode');
  const modeVal = data.mode || 'auto';
  modeEl.textContent = modeVal === 'sft' ? tr`Affinage de ${data.modele_base || '—'}` : modeVal === 'auto' ? tr('Mode auto') : modeVal === 'selon les textes' ? tr('Mode selon les textes') : tr`Mode ${modeVal}`;
  modeSft(modeVal === 'sft');

  set('b-gpu',   hp.gpu || hp.device || '—');
  set('b-clock', suivie ? tr`Sur ${suivie} · démarré ${data.debut || '—'}` : tr`Démarré ${data.debut || '—'}`);
  // Une info inconnue est masquée plutôt qu'affichée en « — »
  for (const el of document.querySelectorAll('.meta > span')) el.hidden = /—$/.test(el.textContent.trim());

  // ── Statut ────────────────────────────────────────────────────
  const inf = hp.max_iters >= 999_999_000;
  const ckpts = Math.floor((data.iteration_courante || 0) / (hp.checkpoint_interval || 500));
  if (estArrete(data)) setState('off', tr('Entraînement arrêté'));
  else if (stopped) setState('bad', tr`Sans nouvelles depuis ${fmtSec((Date.now() - lastUpdateMs) / 1000)}`);
  else if (isDone) setState('ok', data.status === 'converge' ? tr('Convergence atteinte') : tr('Terminé'));
  else if (data.status === 'pause_voulue') setState('cool', tr('En pause'));
  else if (data.status === 'pause_thermique') setState('cool', pourMachine(tr('Pause : le PC refroidit…')));
  else if (data.status === 'pause') setState('cool', tr('Pause : mémoire presque pleine'));
  else if (data.status === 'arret_critique') setState('cool', pauseMemoire(data) ? tr('Pause : mémoire pleine') : tr('Pause : carte graphique saturée'));
  else {
    if (rendered && ckpts > lastCkpt) savingUntil = Date.now() + 4000;
    if (Date.now() < savingUntil) setState('save', tr('Sauvegarde du modèle…'));
    else setState('train', '');   // la vague de la barre suffit à dire que ça tourne
  }
  lastCkpt = ckpts;
  if (old) setState('off', tr('Aucun entraînement en cours'));

  // ── Architecture ──────────────────────────────────────────────
  if (hp.n_layer) set('arch-loop', tr`${hp.n_layer} blocs Transformer`);

  // ── Hyperparams ───────────────────────────────────────────────
  if (Object.keys(hp).length > 2) renderParams(hp);
  updateDetails(data, hp);
  set('device-tag', tr('Itérations par seconde'));

  // ── Progression ───────────────────────────────────────────────
  const iter = data.iteration_courante || 0;
  const maxI = hp.max_iters || 0;
  const inf2 = maxI >= 999_999_000;
  set('iter-cur', iter.toLocaleString(LOCALE));
  set('iter-max', inf2 ? '/ ∞ (auto)' : `/ ${maxI.toLocaleString(LOCALE)}`);
  const pct = data.progression || 0;
  const sansFin = inf2 && !isDone;
  set('prog-pct', sansFin ? tr('Auto') : pct + '%');
  // La vague ne tourne que pendant un vrai entraînement, effets activés
  const enCours = !stopped && !isDone && !estArrete(data) && !/^(pause|arret)/.test(data.status || '');
  barreLed.set(pct, { sansFin, vague: enCours && !matchMedia('(prefers-reduced-motion: reduce)').matches });

  // ── Vitesse + ETA ─────────────────────────────────────────────
  if (data.vitesse_its) set('speed-val', data.vitesse_its + ' it/s');
  chiffresCles(data, hp, stopped || isDone);
  if (stopped) { set('eta-val', '—'); set('eta-sub', tr('Arrêté')); }
  else if (!inf2 && data.eta_secondes != null) {
    setMetric('eta-val', fmtSec(data.eta_secondes));
    if (data.eta_secondes > 0) {
      const fin = new Date(Date.now() + data.eta_secondes * 1000);
      set('eta-sub', tr`Fin prévue : ${fin.toLocaleTimeString(LOCALE,{hour:'2-digit',minute:'2-digit'})}`);
    }
  } else if (inf2) {
    set('eta-val', '∞'); set('eta-sub', tr('Jusqu\'à convergence'));
  }

  // ── Dernier step ─────────────────────────────────────────────
  if (data.steps && data.steps.length > 0) {
    const last = data.steps[data.steps.length - 1];
    const vl   = last.val_loss, tl = last.train_loss;
    const perp = Math.exp(vl), gap = vl - tl;
    const step = last.step;
    const toks = step * (hp.batch_size||16) * (hp.block_size||256) * (hp.grad_accum_steps||1);

    // Val Loss
    const [vtc, vtl] = lossTag(vl);
    const vlEl = document.getElementById('val-loss');
    const vlTxt = vl.toFixed(4);
    if (_prevVals['val-loss'] !== vlTxt) {
      _prevVals['val-loss'] = vlTxt;
      vlEl.textContent = vlTxt; vlEl.className = 'mval ' + lossColor(vl);
      bump('val-loss');
    }
    setTag('val-tag', vtc, vtl);

    // Train Loss
    const [ttc, ttl] = lossTag(tl);
    const tlEl = document.getElementById('train-loss');
    const tlTxt = tl.toFixed(4);
    if (_prevVals['train-loss'] !== tlTxt) {
      _prevVals['train-loss'] = tlTxt;
      tlEl.textContent = tlTxt; tlEl.className = 'mval ' + lossColor(tl);
      bump('train-loss');
    }
    setTag('train-tag', ttc, ttl);

    // Perplexité
    updatePerp(perp);

    // Temps écoulé
    set('elapsed',   tr`${fmtSec(last.temps)} écoulées`);
    set('prog-eta',  tr`Dernière éval : étape ${step.toLocaleString(LOCALE)}`);

    // Meilleure val loss
    if (vl < bestVal) {
      const wasRecord = bestVal < Infinity;
      bestVal = vl; bestStep = step;
      set('best-val',  vl.toFixed(4));
      set('best-step', tr`à l’étape ${step.toLocaleString(LOCALE)}`);
      if (wasRecord) {
        setTag('record-tag', 'tg', tr('Nouveau record'));
        vaporIn(document.getElementById('best-val'));
        const bc = document.getElementById('best-card');
        bc.classList.add('flashing');
        setTimeout(() => { bc.classList.remove('flashing'); document.getElementById('record-tag').style.display='none'; }, 3000);
      }
    }

    // Apprend-il par cœur ? La réponse d'abord, le chiffre ensuite
    set('gap-num', (gap >= 0 ? '+' : '') + num(gap));
    const [hc, ha] = data.steps.length > 1 ? heart(data.steps) : ['cb', tr('Trop tôt')];
    set('gap-val', ha);
    cls('gap-val', 'mval ' + hc);

    // Tokens
    setMetric('tok-val', fmtToks(toks));
    set('tok-sub', tr`batch ${hp.batch_size||'?'} × ${hp.grad_accum_steps||1} × bloc ${hp.block_size||'?'} × ${step.toLocaleString(LOCALE)} étapes`);

    // Texte généré
    if (last.exemple || last.question) {
      // Les anciens journaux mettaient « question → réponse » dans le même texte
      const [q, r] = last.question || data.mode !== 'sft' || !last.exemple.includes(' → ')
        ? [last.question, last.exemple] : last.exemple.split(/ → (.*)/s);
      const bulle = document.getElementById('gen-q');
      bulle.hidden = document.getElementById('gen-r').hidden = !q;
      bulle.lastElementChild.textContent = q || '';
      showSample(r || tr('(rien pour l’instant)'));
    }
    document.getElementById('sample-tile').hidden = !last.exemple && !last.question && data.mode === 'sft';

    // Graphique
    chart.set([
      { name: tr('Texte appris'), color: '#4c8dff', points: data.steps.map(s => [s.step, s.train_loss]) },
      { name: tr('Texte nouveau'), color: '#a970ff', dash: true, points: data.steps.map(s => [s.step, s.val_loss]) },
    ]);
  }

  // ── Mémoire ───────────────────────────────────────────────────
  const mem = data.memoire || (data.steps && data.steps.length > 0 ? data.steps[data.steps.length-1].memoire : null);
  if (mem) {
    const vl = hp.vram_total_go ? Math.round(hp.vram_total_go * 0.85 * 10) / 10 : null;
    const rl = hp.ram_total_go  ? Math.round(hp.ram_total_go  * 0.80 * 10) / 10 : null;
    updateMem(mem, data.temp_gpu || 0, vl, rl);
  }
  run = { data, stopped, old, done: isDone, measured: !!mem };
  if (stopped || isDone) document.getElementById('hero-alert').hidden = true;
  renderReport();
  if (suivie && panne) setState('bad', panne);

  if (isDone) { set('eta-val', tr('Fini')); set('eta-sub', ''); }
  else if (old) { set('eta-val', '—'); set('eta-sub', ''); }
  else if (document.getElementById('eta-val').textContent === tr('Fini')) set('eta-val', '—');   // relancé après une fin
  set('last-ref', new Date().toLocaleTimeString(LOCALE));
  rendered = true;
}

// ── monitor.py optionnel (conservé pour compatibilité file://) ─────
function tryMonitor() {}   // remplacé par SSE ci-dessous

// ── SSE — remplace tous les setInterval ────────────────────────────
(function() {
  // Fonctionne uniquement en http: (pas en file://)
  if (window.location.protocol !== 'http:') {
    // Fallback polling pour file://
    update();
    setInterval(update, 3000);
    checkSession();
    setInterval(checkSession, 2000);
    return;
  }

  const es = new EventSource('/api/events');

  es.onmessage = function(e) {
    try {
      const msg = JSON.parse(e.data);
      if (suivie) return;                              // le direct parle de ce PC
      if (msg.type === 'log') {
        // Simule la réponse de fetchLog()
        _applyLog(msg.data);
      } else if (msg.type === 'session') {
        _applySession(msg.data);
      } else if (msg.type === 'monitor') {
        const m = msg.data;
        const mem = {
          vram_go:       m.gpu?.utilise_go  || 0,
          vram_total_go: m.gpu?.total_go    || 0,
          vram_pct:      m.gpu?.pct         || 0,
          ram_go:        m.ram?.utilise_go  || 0,
          ram_total_go:  m.ram?.total_go    || 0,
          ram_pct:       m.ram?.pct         || 0,
          cpu_pct:       m.cpu?.pct         || 0,
        };
        updateMem(mem, m.gpu?.temp_c || 0, null, null);
        if (run) { run.measured = true; renderReport(); }
      }
    } catch {}
  };

  // Coupé, EventSource se reconnecte seul. Le direct ne dit rien quand l'entraînement
  // plante ou que le serveur tombe : on revérifie nous-mêmes.
  setInterval(async function() {
    try { await fetch('/api/app/status'); }
    catch { setState('bad', tr('WishAI ne répond pas')); return; }
    update();
    checkSession();
  }, 5000);

  // Premier rendu immédiat
  afficherMachine();
  update();
  checkSession();
})();

// Wrappers pour appliquer les données reçues par SSE
function _applyLog(data) {
  // Injecte les données SSE directement dans update() — pas de fetch superflu
  update(data || null);
}
function _applySession(s) {
  if (bilan || suivie) return;
  const sid = String(s.id || '');
  if (!sid) {                                       // lancement annulé ou échoué
    if (!sessionNom) return;
    sessionNom = ''; sessionStartMs = 0; lastSessionId = null; appState = null; update(); return;
  }
  if (sid === lastSessionId) return;
  lastSessionId = sid;
  lastModel = null;   // force le reset au prochain journal
  resetDash();
  // « Démarrage » seulement pour une session récente : une vieille session.json ne doit pas flasher
  sessionStartMs = (s.ts || 0) * 1000 || Date.now();
  sessionNom = s.nom || '';
  if ((Date.now() - sessionStartMs) < STARTING_GRACE_MS) { applyState('starting'); update(); }
}

// ── Comparaison multi-modèles ──────────────────────────────────────
let compareChart = null;
let compareOpen  = false;

document.getElementById('btn-compare').addEventListener('click', toggleCompare);
function toggleCompare() {
  compareOpen = !compareOpen;
  const panel = document.getElementById('compare-panel');
  restore(panel);
  // à la fermeture, la place reste réservée jusqu'à la fin de l'effet
  if (compareOpen) panel.style.display = 'block';
  else vaporOut(panel).then(() => { if (!compareOpen) panel.style.display = 'none'; });
  document.getElementById('btn-compare').setAttribute('aria-expanded', compareOpen);
  document.getElementById('btn-compare').textContent = compareOpen ? tr('Fermer la comparaison') : tr('Comparer les modèles');
  if (compareOpen) loadCompare();
}

async function loadCompare() {
  const status = document.getElementById('compare-status');
  status.textContent = tr('Chargement…');
  try {
    const r = await fetch('/api/models');
    if (!r.ok) { status.textContent = tr('Impossible de charger les modèles.'); return; }
    const modeles = await r.json();
    const noms = Object.keys(modeles);
    if (noms.length === 0) { status.textContent = tr('Aucun modèle trouvé dans model/.'); return; }
    status.textContent = tr`${noms.length > 1 ? tr`${noms.length} modèles` : tr('1 modèle')}. Texte appris en trait plein, texte nouveau en pointillés.`;

    const COLORS = ['#4c8dff','#a970ff','#62d6e8','#d7e3ff','#7c6cff','#e2c6ff','#2f86a8','#8db4ff'];
    const series = [];
    noms.forEach((nom, i) => {
      const m = modeles[nom], color = COLORS[i % COLORS.length];
      series.push({ name: nom + ' train', color, points: m.steps.map((s, j) => [s, m.train[j]]) });
      if (m.val.some(v => v != null)) {
        series.push({ name: nom + ' val', color, dash: true, points: m.steps.map((s, j) => [s, m.val[j]]) });
      }
    });
    document.getElementById('compare-legend').innerHTML = noms.map((n, i) =>
      '<span><i style="color:' + COLORS[i % COLORS.length] + '"></i>' + escHtml(n) + '</span>').join('');
    compareChart = compareChart || makeChart(document.getElementById('compare-chart'), document.getElementById('compare-readout'));
    compareChart.set(series);
  } catch (err) {
    status.textContent = tr('WishAI ne répond pas. Réessaie dans un instant.');
  }
}
