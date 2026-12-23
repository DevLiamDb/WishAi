/* Page d'affinage (SFT) : choix de l'IA et des exemples, lancement, suivi. */
(() => {
  const { el, api, fr, pluriel, couleurs, teinteLibre, palette, verdict, nomLibre } = Wish;
  const $ = id => document.getElementById(id);
  const form = $('form'), scene = $('scene'), nom = $('nom');
  const MES = 'my_dataset.json', CLE = 'wishai-sft-draft', PAR_PAGE = 12;
  const MODELE = [
    { prompt: 'What is the capital of France?', response: 'The capital of France is Paris.' },
    { prompt: 'Explain what a neural network is in one sentence.', response: 'A neural network is a program that learns patterns from examples by adjusting many small numbers.' },
    { prompt: 'Give me three titles for an article about gardening.', response: '1. Start Your First Garden. 2. Small Spaces, Big Harvests. 3. What to Plant This Spring.' },
    { prompt: 'Rewrite this sentence to be more polite: Send me the file.', response: 'Could you please send me the file when you have a moment?' },
    { prompt: 'Summarize: The meeting was moved from Monday to Friday because two people were away.', response: 'The meeting is now on Friday because two people were away.' },
    { prompt: 'Hello!', response: 'Hello! How can I help you today?' },
  ];
  const SVG = {
    fichier: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8Z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',
    crayon: '<path d="M16.5 4.5a2.1 2.1 0 0 1 3 3L8 19l-4 1 1-4Z"/>',
    plus: '<path d="M12 16V4M7 9l5-5 5 5M4 16v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"/>',
    croix: '<path d="M6 6l12 12M18 6 6 18"/>',
  };
  const svg = n => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${SVG[n]}</svg>`;
  const bouton = (texte, onclick, cls = 'pill') => el('button', { type: 'button', className: cls, textContent: texte, onclick });
  const lien = (texte, href, cls = 'pill') => el('a', { className: cls, textContent: texte, href });

  let modeles = [], teintes = new Map(), fichiers = [], infos = {};
  let base = null, source = null, miens = [], vus = PAR_PAGE, nomChoisi = false, occupe = false, teinte = null;

  const dire = (texte, erreur) => { $('info').textContent = texte || ''; $('info').classList.toggle('bad', !!erreur); };
  const lettreDe = n => [...n][0].toUpperCase();

  function identite(n, teinte) {
    document.body.style.setProperty('--h', teinte ?? 218);
    $('lettre').firstElementChild.textContent = n ? lettreDe(n) : '+';
  }

  /* ── Choix (flèches du clavier comprises) ── */
  function option({ visuel, titre, aide, coche, onclick }) {
    const b = el('button', { type: 'button', className: 'option', onclick }, visuel, el('span', {},
      el('strong', { textContent: titre, title: titre }), el('small', { textContent: aide })));
    if (coche !== undefined) {
      b.setAttribute('role', 'radio');
      b.setAttribute('aria-checked', String(coche));
      b.tabIndex = coche ? 0 : -1;
    }
    return b;
  }
  for (const groupe of [$('bases'), $('sources')]) {
    groupe.addEventListener('keydown', e => {
      const d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      const radios = [...groupe.querySelectorAll('[role=radio]')], i = radios.indexOf(document.activeElement);
      if (!d || i < 0) return;
      e.preventDefault();
      radios[(i + d + radios.length) % radios.length].click();
      groupe.querySelector('[aria-checked=true]').focus();
    });
  }
  // Redessiner le groupe ferait perdre le focus au clavier
  function remplir(groupe, options) {
    const focus = groupe.contains(document.activeElement);
    groupe.replaceChildren(...options);
    if (!groupe.querySelector('[aria-checked=true]')) groupe.querySelector('[role=radio]')?.setAttribute('tabindex', '0');
    if (focus) groupe.querySelector('[aria-checked=true]')?.focus();
  }

  function dessinerBases() {
    $('bloc-base').hidden = !modeles.length;
    remplir($('bases'), modeles.map(m => {
      const mini = el('span', { className: 'lettre mini' }, el('b', { textContent: lettreDe(m.nom) }));
      mini.style.setProperty('--h', teintes.get(m.nom));
      return option({ visuel: mini, titre: m.nom, coche: m === base,
        aide: (m.type === 'assistant' ? 'Assistant' : 'Remplisseur') + (m.params ? ' · ' + fr(Math.round(m.params / 1e5) / 10) + ' M' : ''),
        onclick: () => choisirBase(m) });
    }));
  }
  function choisirBase(m) {
    base = m;
    history.replaceState(null, '', '?base=' + encodeURIComponent(m.nom));
    identite(m.nom, teintes.get(m.nom));
    $('titre').textContent = 'Affiner ' + m.nom;
    document.title = `Affiner ${m.nom} — WishAI`;
    if (!nomChoisi) nom.value = nomLibre(m.nom.slice(0, 57) + '-sft', modeles.map(x => x.nom));
    dessinerBases();
    resumer();
  }

  const compte = i => !i ? 'Fichier' : pluriel(i.nombre, i.genre === 'qa' ? 'question' : 'texte');
  function dessinerSources() {
    const rond = n => { const r = el('span', { className: 'rond' }); r.innerHTML = svg(n); return r; };
    remplir($('sources'), [
      ...fichiers.map(f => option({ visuel: rond('fichier'), titre: f, aide: compte(infos[f]), coche: source === f, onclick: () => choisirSource(f) })),
      option({ visuel: rond('crayon'), titre: 'Mes exemples', aide: pluriel(prets().length, 'question') + ' à toi', coche: source === MES, onclick: () => choisirSource(MES) }),
      option({ visuel: rond('plus'), titre: 'Importer', aide: 'Fichier .json ou .txt', onclick: () => $('fichier').click() }),
    ]);
  }
  function choisirSource(f) {
    source = f;
    dessinerSources();
    f === MES ? dessinerEditeur() : dessinerApercu();
    resumer();
  }

  function dessinerApercu() {
    const i = infos[source];
    if (!i?.apercu?.length) return $('sous').replaceChildren();
    $('sous').replaceChildren(
      el('div', { className: 'sous-titre' }, el('h3', { textContent: 'Aperçu' })),
      el('div', { className: 'exemples' }, ...i.apercu.map(x => typeof x === 'string'
        ? el('div', { className: 'apercu' }, el('p', { className: 'r', textContent: x }))
        : el('div', { className: 'apercu' }, el('p', { className: 'q', textContent: x.prompt }), el('p', { className: 'r', textContent: x.response })))));
    if (i.genre === 'texte') $('sous').append(el('p', { className: 'aide', textContent: 'Du texte seul : l’IA apprend ce style d’écriture, pas à répondre à des questions.' }));
  }

  /* ── Éditeur : le brouillon reste dans le navigateur, le fichier est écrit au lancement ── */
  function brouillon() {
    try {
      const d = JSON.parse(localStorage.getItem(CLE));
      // Un ancien brouillon identique au modèle n'a jamais été modifié : le fichier enregistré passe avant
      if (Array.isArray(d) && d.length && JSON.stringify(d) !== JSON.stringify(MODELE))
        return d.map(x => ({ prompt: String(x?.prompt ?? ''), response: String(x?.response ?? '') }));
    } catch {}
    return (infos[MES]?.exemples?.length ? infos[MES].exemples : MODELE).map(x => ({ ...x }));
  }
  const prets = () => miens.map(x => ({ prompt: x.prompt.trim(), response: x.response.trim() })).filter(x => x.prompt && x.response);
  function garder() {
    try { localStorage.setItem(CLE, JSON.stringify(miens)); } catch {}
    const aide = $('sources').querySelector('[aria-checked=true] small');
    if (source === MES && aide) aide.textContent = pluriel(prets().length, 'question') + ' à toi';
    resumer();
  }
  function dessinerEditeur() {
    const liste = el('div', { className: 'exemples' });
    miens.slice(0, vus).forEach((x, i) => {
      const zone = (cle, texte) => {
        const t = el('textarea', { value: x[cle], placeholder: texte, oninput: () => { x[cle] = t.value; garder(); } });
        t.setAttribute('aria-label', `${texte}, exemple ${i + 1}`);
        return t;
      };
      const retirer = el('button', { type: 'button', className: 'retirer', title: 'Retirer', onclick: () => { miens.splice(i, 1); garder(); dessinerEditeur(); } });
      retirer.innerHTML = svg('croix');
      retirer.setAttribute('aria-label', 'Retirer l’exemple ' + (i + 1));
      liste.append(el('div', { className: 'exemple' }, zone('prompt', 'Question'), zone('response', 'Réponse attendue'), retirer));
    });
    const ajouter = bouton('Ajouter un exemple', () => {
      miens.push({ prompt: '', response: '' });
      vus = Math.max(vus, miens.length);
      garder(); dessinerEditeur();
      $('sous').querySelector('.exemple:last-child textarea').focus();
    });
    let sur;
    const vider = bouton('Tout effacer', () => {
      if (!sur) {                                       // un premier clic prévient, le second efface
        vider.textContent = 'Effacer pour de bon ?';
        sur = setTimeout(() => { sur = null; vider.textContent = 'Tout effacer'; }, 3000);
        return;
      }
      clearTimeout(sur);
      miens = [{ prompt: '', response: '' }];
      garder(); dessinerEditeur();
    }, 'pill nu');
    const reste = miens.length - vus;
    $('sous').replaceChildren(el('div', { className: 'sous-titre' }, el('h3', { textContent: 'Tes exemples' }), vider, ajouter), liste,
      ...(reste > 0 ? [bouton(`Afficher la suite (${reste})`, () => { vus += 50; dessinerEditeur(); }, 'pill nu')] : []));
  }

  $('fichier').onchange = async () => {
    const f = $('fichier').files[0];
    $('fichier').value = '';
    if (!f) return;
    try {
      dire('Import du fichier…');
      // Jamais par-dessus un fichier déjà là
      const [, debut, ext] = f.name.match(/^(.*?)(\.[^.]*)?$/), pris = [...fichiers, MES].map(n => n.replace(/\.[^.]*$/, ''));
      const propre = debut.normalize('NFD').replace(/[^\w.\- ]/g, '').replace(/^[^\w-]+/, '').slice(0, 50) || 'exemples';
      const r = await api('/api/app/dataset', { fichier: nomLibre(propre, pris) + (ext || '').toLowerCase(), contenu: await f.text() });
      await lireFichiers();
      choisirSource(r.fichier);
      dire('Fichier ajouté.');
    } catch (e) { dire(e.message, true); }
  };

  /* ── Résumé et lancement ── */
  function choisirTeinte(t) { teinte = t; $('r-teinte').style.setProperty('--h', t); }
  nom.oninput = () => { nomChoisi = nom.value.trim() !== ''; resumer(); };
  function resumer() {
    $('r-base').textContent = base ? base.nom : '—';
    $('r-ex').textContent = source === MES ? pluriel(prets().length, 'question') + ' à toi' : source ? `${source}${infos[source] ? ' · ' + compte(infos[source]) : ''}` : '—';
    $('r-nom').textContent = nom.value.trim() || '—';
    $('r-verdict').replaceChildren(...(base?.verdict ? [verdict(base.verdict, 'etat')] : []));
    const pris = modeles.some(m => m.nom.toLowerCase() === nom.value.trim().toLowerCase());
    if (!occupe) dire(!modeles.length ? 'Il te faut d’abord une IA de départ. Tu peux déjà préparer tes exemples.'
      : pris ? 'Ce nom est déjà pris.' : '', pris);
    $('lancer').disabled = occupe || !base || !source || !nom.value.trim() || pris || base.verdict?.niveau === 'rouge' || (source === MES && !prets().length);
    if (!modeles.length && !$('creer')) $('info').after(Object.assign(lien('Créer ma nouvelle IA', '../index.html#accueil'), { id: 'creer' }));
  }

  form.onsubmit = async ev => {
    ev.preventDefault();
    if ($('lancer').disabled) return;
    occupe = true; $('lancer').disabled = true;
    dire('Démarrage…');
    try {
      if (source === MES) await api('/api/app/dataset', { fichier: MES, contenu: JSON.stringify(prets(), null, 2) });
      await api('/api/app/sft', { base: base.nom, donnees: source, nom: nom.value.trim(), etapes: $('etapes').value, teinte });
      occupe = false;
      suivre();
    } catch (e) {
      occupe = false; resumer(); dire(e.message, true);
    }
  };

  /* ── Suivi ── */
  let genreScene = null, timer = null, vuEnCours = false;
  function montrer(genre, ...contenu) {
    form.hidden = !!genre;
    scene.hidden = !genre;
    if (genre !== genreScene) scene.replaceChildren(...contenu);
    genreScene = genre;
    if (genre) scrollTo({ top: 0 });
  }

  async function suivre() {
    clearTimeout(timer);
    let s;
    try { s = await api('/api/app/status'); }
    catch (e) { return horsLigne(e); }
    if (s.en_cours) {
      vuEnCours = true;
      s.genre === 'sft' ? await progression(s) : attente(s);
      timer = setTimeout(suivre, 2000);
    } else if (vuEnCours) {
      vuEnCours = false;
      fini(s);
    }
  }

  // Le journal du modèle n'existe qu'une fois l'IA de départ chargée
  async function journal(n) {
    try {
      const r = await fetch(`/model/${encodeURIComponent(n)}/log_active.json?t=${Date.now()}`);
      return r.ok ? await r.json() : null;
    } catch { return null; }
  }

  let enPause = false;
  async function progression(s) {
    if (genreScene !== 'cours') {
      identite(s.nom, s.teinte ?? teintes.get(base?.nom));
      $('titre').textContent = s.nom || 'Affinage en cours';
      const arret = bouton('Arrêter', async () => {
        arret.disabled = true; arret.textContent = 'Arrêt…';
        try { await api('/api/app/stop', {}); } catch (e) { arret.disabled = false; arret.textContent = 'Arrêter'; $('p-texte').textContent = e.message; }
      }, 'pill danger');
      montrer('cours', el('div', { id: 'p-etat' }),
        el('div', { className: 'gros', id: 'p-pct', textContent: '0 %' }),
        el('div', { className: 'piste' }, el('i', { id: 'p-barre' })),
        el('p', { className: 'aide', id: 'p-texte', textContent: 'Chargement de l’IA de départ…' }),
        el('dl', { className: 'chiffres', id: 'p-chiffres' }),
        el('div', { className: 'actions' }, lien('Voir les courbes', '../index.html#dashboard'),
          bouton('', () => api(enPause ? '/api/app/resume' : '/api/app/pause', {}).then(suivre, e => { $('p-texte').textContent = e.message; }), 'pill tonal pause'), arret));
    }
    enPause = s.pause_voulue;
    const bp = document.querySelector('.actions .pause');
    bp.hidden = !enPause && !s.peut_pauser;
    bp.textContent = enPause ? 'Reprendre' : 'Mettre en pause';
    const j = await journal(s.nom);
    if (!$('p-pct')) return;
    const pause = j?.status.startsWith('pause');
    etat(pause ? 'cool' : 'think', pause ? 'En pause' : 'Affinage en cours…');
    if (!j || !(pause || j.status === 'en cours')) return;
    const total = j.hyperparams?.max_iters || 0, fait = j.iteration_courante || 0;
    const pct = total ? Math.min(100, Math.round(fait / total * 100)) : 0;
    $('p-pct').textContent = pct + ' %';
    $('p-barre').style.width = pct + '%';
    $('p-texte').textContent = j.status === 'pause_voulue' ? 'Rien ne calcule pour l’instant. Clique sur « Reprendre » quand tu veux continuer.'
      : j.status === 'pause' ? 'La mémoire du PC est presque pleine. Ferme quelques applications : l’affinage reprendra tout seul.'
      : pause ? 'Le PC refroidit. L’affinage reprendra tout seul.'
      : `Étape ${fr(fait)} sur ${fr(total)}. Tu peux quitter cette page, l’affinage continue.`;
    chiffres(j);
  }
  let etatVu = '';
  function etat(genre, label) {
    if (etatVu === genre && $('p-etat').firstChild) return;
    etatVu = genre;
    $('p-etat').replaceChildren(window.WishState ? WishState.create(genre, { label }) : el('strong', { textContent: label }));
  }
  function chiffres(j) {
    const der = j?.steps?.at(-1), une = (t, v) => el('div', {}, el('dt', { textContent: t }), el('dd', { textContent: v }));
    if (der) $('p-chiffres').replaceChildren(une('Erreur, exemples appris', fr(der.train_loss)), une('Erreur, exemples nouveaux', fr(der.val_loss)));
  }

  function attente(s) {
    montrer('attente', el('h2', { textContent: 'Un entraînement est déjà en cours' }),
      el('p', { className: 'aide', textContent: `${s.nom ? `« ${s.nom} »` : 'Une IA'} utilise la carte graphique. Tu pourras affiner dès que ce sera fini.` }),
      el('div', { className: 'actions' }, lien('Voir l’entraînement', '../index.html#dashboard', 'pill primary')));
  }

  async function fini(s) {
    if (s.genre !== 'sft') { genreScene = null; return demarrer(); }
    const retour = texte => bouton(texte, () => { nomChoisi = true; montrer(null); demarrer(s.nom); });
    if (s.code === 0) {
      const info = el('p', { className: 'aide', textContent: 'Elle a appris tes exemples. Pose-lui une question pour voir la différence.' });
      const parler = bouton('Discuter', async () => {
        parler.disabled = true; info.textContent = 'Ouverture du chat…';
        try { location.href = (await api('/api/app/chat', { nom: s.nom })).url; }
        catch (e) { info.textContent = e.message; parler.disabled = false; }
      }, 'pill primary');
      montrer('fini', el('h2', { textContent: `« ${s.nom} » est prête` }), info, el('dl', { className: 'chiffres', id: 'p-chiffres' }),
        el('div', { className: 'actions' }, parler, lien('Voir le bilan', '../index.html#bilan=' + encodeURIComponent(s.nom)), lien('Accueil', '../index.html#accueil')));
      chiffres(await journal(s.nom));
    } else if (s.code === 4 || s.code === 3) {
      montrer('arret', el('h2', { textContent: s.code === 4 ? 'Affinage arrêté' : 'Affinage mis en pause' }),
        el('p', { className: 'aide', textContent: (s.code === 3 ? 'Le PC manquait de mémoire ou chauffait trop. ' : '') +
          `La progression est gardée. Relance avec le nom « ${s.nom} » pour reprendre où tu en étais, avec les mêmes exemples. Pour repartir de zéro, choisis un autre nom.` }),
        el('div', { className: 'actions' }, retour('Reprendre les réglages'), lien('Accueil', '../index.html#accueil')));
    } else {
      montrer('echec', el('h2', { textContent: 'L’affinage n’a pas abouti' }),
        el('p', { className: 'aide', textContent: s.derniere_ligne || 'Détails dans system/logs/app_train.log.' }),
        el('div', { className: 'actions' }, retour('Revoir les réglages'), lien('Accueil', '../index.html#accueil')));
    }
  }

  function horsLigne(e) {
    montrer('hors-ligne', el('h2', { textContent: 'WishAI ne répond pas' }),
      el('p', { className: 'aide', textContent: 'Le programme est peut-être fermé ou en train de redémarrer. Tes exemples sont gardés ici.' }),
      el('div', { className: 'actions' }, bouton('Réessayer', () => demarrer(), 'pill primary')));
    clearTimeout(timer);
    timer = setTimeout(() => demarrer(), 4000);
    if (!e.horsLigne) console.error(e);
  }

  /* ── Démarrage ── */
  async function lireFichiers() {
    const d = await api('/api/app/datasets');
    infos = d.infos || {};
    fichiers = d.fichiers.filter(f => f !== MES);
  }
  async function demarrer(nomVoulu) {
    clearTimeout(timer);
    try {
      const [m] = await Promise.all([api('/api/app/models'), lireFichiers()]);
      modeles = m.modeles;
    } catch (e) { return horsLigne(e); }
    teintes = couleurs(modeles);
    if (!teinte || !nomVoulu) choisirTeinte(teinteLibre(modeles));
    $('couleur').replaceChildren(palette(teinte, choisirTeinte));
    if (!miens.length) miens = brouillon();
    montrer(null);
    if (nomVoulu) nom.value = nomVoulu;
    const voulu = base?.nom ?? new URLSearchParams(location.search).get('base');
    const depart = modeles.find(x => x.nom === voulu) || modeles.find(x => x.type !== 'assistant') || modeles[0];
    choisirSource(source === MES || fichiers.includes(source) ? source : fichiers[0] ?? MES);
    if (depart) choisirBase(depart); else { base = null; identite(''); dessinerBases(); resumer(); }
    suivre();
  }
  demarrer();
})();
