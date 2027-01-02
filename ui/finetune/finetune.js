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

  const departs = () => modeles.filter(m => !m.affine);      // une IA affinée ne se réaffine pas
  function dessinerBases() {
    $('bloc-base').hidden = !departs().length;
    remplir($('bases'), departs().map(m => {
      const mini = el('span', { className: 'lettre mini' }, el('b', { textContent: lettreDe(m.nom) }));
      mini.style.setProperty('--h', teintes.get(m.nom));
      return option({ visuel: mini, titre: m.nom, coche: m === base,
        aide: (m.type === 'assistant' ? tr('Assistant') : tr('Remplisseur')) + (m.params ? ' · ' + fr(Math.round(m.params / 1e5) / 10) + ' M' : ''),
        onclick: () => choisirBase(m) });
    }));
  }
  function choisirBase(m) {
    if (base && base.nom !== m.nom) $('modele-texte').hidden = true;      // le prompt cite l'IA choisie
    base = m;
    history.replaceState(null, '', '?base=' + encodeURIComponent(m.nom));
    identite(m.nom, teintes.get(m.nom));
    $('titre').textContent = tr`Affiner ${m.nom}`;
    document.title = tr`Affiner ${m.nom} — WishAI`;
    if (!nomChoisi) nom.value = nomLibre(m.nom.slice(0, 57) + '-sft', modeles.map(x => x.nom));
    dessinerBases();
    resumer();
  }

  const compte = i => !i ? tr('Fichier') : pluriel(i.nombre, i.genre === 'qa' ? 'question' : 'texte');
  function dessinerSources() {
    const rond = n => { const r = el('span', { className: 'rond' }); r.innerHTML = svg(n); return r; };
    remplir($('sources'), [
      ...fichiers.map(f => option({ visuel: rond('fichier'), titre: f, aide: compte(infos[f]), coche: source === f, onclick: () => choisirSource(f) })),
      option({ visuel: rond('crayon'), titre: tr('Mes exemples'), aide: tr`${pluriel(prets().length, 'question')} à toi`, coche: source === MES, onclick: () => choisirSource(MES) }),
      option({ visuel: rond('plus'), titre: tr('Importer'), aide: tr('Fichier .json ou .txt'), onclick: () => $('fichier').click() }),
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
      el('div', { className: 'sous-titre' }, el('h3', { textContent: tr('Aperçu') })),
      el('div', { className: 'exemples' }, ...i.apercu.map(x => typeof x === 'string'
        ? el('div', { className: 'apercu' }, el('p', { className: 'r', textContent: x }))
        : el('div', { className: 'apercu' }, el('p', { className: 'q', textContent: x.prompt }), el('p', { className: 'r', textContent: x.response })))));
    if (i.genre === 'texte') $('sous').append(el('p', { className: 'aide', textContent: tr('Du texte seul : l’IA apprend ce style d’écriture, pas à répondre à des questions.') }));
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
    if (source === MES && aide) aide.textContent = tr`${pluriel(prets().length, 'question')} à toi`;
    resumer();
  }
  function dessinerEditeur() {
    const liste = el('div', { className: 'exemples' });
    miens.slice(0, vus).forEach((x, i) => {
      const zone = (cle, texte) => {
        const t = el('textarea', { value: x[cle], placeholder: texte, oninput: () => { x[cle] = t.value; garder(); } });
        t.setAttribute('aria-label', tr`${texte}, exemple ${i + 1}`);
        return t;
      };
      const retirer = el('button', { type: 'button', className: 'retirer', title: tr('Retirer'), onclick: () => { miens.splice(i, 1); garder(); dessinerEditeur(); } });
      retirer.innerHTML = svg('croix');
      retirer.setAttribute('aria-label', tr`Retirer l’exemple ${i + 1}`);
      liste.append(el('div', { className: 'exemple' }, zone('prompt', tr('Question')), zone('response', tr('Réponse attendue')), retirer));
    });
    const ajouter = bouton(tr('Ajouter un exemple'), () => {
      miens.push({ prompt: '', response: '' });
      vus = Math.max(vus, miens.length);
      garder(); dessinerEditeur();
      $('sous').querySelector('.exemple:last-child textarea').focus();
    });
    let sur;
    const vider = bouton(tr('Tout effacer'), () => {
      if (!sur) {                                       // un premier clic prévient, le second efface
        vider.textContent = tr('Effacer pour de bon ?');
        sur = setTimeout(() => { sur = null; vider.textContent = tr('Tout effacer'); }, 3000);
        return;
      }
      clearTimeout(sur);
      miens = [{ prompt: '', response: '' }];
      garder(); dessinerEditeur();
    }, 'pill nu');
    const reste = miens.length - vus;
    $('sous').replaceChildren(el('div', { className: 'sous-titre' }, el('h3', { textContent: tr('Tes exemples') }), vider, ajouter), liste,
      ...(reste > 0 ? [bouton(tr`Afficher la suite (${reste})`, () => { vus += 50; dessinerEditeur(); }, 'pill nu')] : []));
  }

  $('fichier').onchange = async () => {
    const f = $('fichier').files[0];
    $('fichier').value = '';
    if (!f) return;
    try {
      dire(tr('Import du fichier…'));
      // Jamais par-dessus un fichier déjà là
      const [, debut, ext] = f.name.match(/^(.*?)(\.[^.]*)?$/), pris = [...fichiers, MES].map(n => n.replace(/\.[^.]*$/, ''));
      const propre = debut.normalize('NFD').replace(/[^\w.\- ]/g, '').replace(/^[^\w-]+/, '').slice(0, 50) || 'exemples';
      const r = await api('/api/app/dataset', { fichier: nomLibre(propre, pris) + (ext || '').toLowerCase(), contenu: await f.text() });
      await lireFichiers();
      choisirSource(r.fichier);
      dire(tr('Fichier ajouté.'));
    } catch (e) { dire(e.message, true); }
  };

  /* ── Faire écrire les exemples ── */
  const FORMAT = `[
  { "prompt": "Tell me a story about a dog.", "response": "Once upon a time, there was a dog named Max…" },
  { "prompt": "What is a flower?", "response": "A flower is the colorful part of a plant." }
]`;
  /* Catégories toutes prêtes : ce que l'IA doit faire, et comment répartir les exemples */
  const CATEGORIES = [
    { nom: tr('Assistant'), role: tr('un assistant qui répond clairement à des questions simples'),
      parts: [tr('35 % questions de culture générale très connues'), tr('20 % conseils pratiques du quotidien'), tr('15 % définitions'), tr('15 % salutations et questions sur lui-même'), tr('15 % demandes hors de ses capacités, avec une réponse honnête du type « je ne sais pas »')] },
    { nom: tr('Conteur'), role: tr('un conteur qui écrit de courtes histoires à la demande'),
      parts: [tr('50 % « raconte-moi une histoire sur… » (animaux, enfants, objets)'), tr('20 % histoires avec une émotion ou une leçon'), tr('15 % suite d’une histoire commencée'), tr('15 % histoires avec un lieu ou un objet imposé')] },
    { nom: tr('Questions fréquentes'), role: tr('un service d’aide qui répond aux questions fréquentes sur un sujet précis'),
      parts: [tr('60 % questions courantes, chacune posée de plusieurs façons différentes'), tr('15 % problèmes et leur solution pas à pas'), tr('15 % salutations, remerciements, au revoir'), tr('10 % questions hors sujet, refusées poliment')] },
    { nom: tr('Professeur'), role: tr('un professeur patient qui explique des notions simplement'),
      parts: [tr('45 % « explique-moi… » avec une explication courte et un exemple'), tr('25 % définitions'), tr('15 % questions « pourquoi »'), tr('15 % petits exercices corrigés')] },
    { nom: tr('Compagnon'), role: tr('un compagnon de discussion chaleureux, avec une personnalité constante'),
      parts: [tr('35 % petites conversations (humeur, journée, loisirs)'), tr('25 % encouragements et soutien'), tr('20 % questions sur sa personnalité, toujours les mêmes réponses'), tr('20 % relances avec une question en retour')] },
    { nom: tr('Reformulation'), role: tr('un outil qui reformule, corrige et résume de courts textes'),
      parts: [tr('35 % reformuler plus poliment ou plus simplement'), tr('30 % corriger les fautes'), tr('25 % résumer en une phrase'), tr('10 % proposer des titres')] },
  ];
  let categorie = CATEGORIES[0];
  const choisirCategorie = c => {
    categorie = c;
    for (const b of $('categories').children) b.setAttribute('aria-checked', String(b.textContent === c.nom));
    $('copier-prompt').textContent = tr('Copier le prompt');
    if (!$('modele-texte').hidden && $('modele-texte').value !== FORMAT) montrerModele(consigne());
  };
  $('categories').replaceChildren(...CATEGORIES.map(c => {
    const b = el('button', { type: 'button', className: 'pill', textContent: c.nom, onclick: () => choisirCategorie(c) });
    b.setAttribute('role', 'radio');
    b.setAttribute('aria-checked', String(c === categorie));
    return b;
  }));

  const consigne = () => {
    const p = base?.params, contexte = base?.contexte, langue = tr($('langue').value), precisions = $('but').value.trim();
    const longueur = !p || p < 8e6 ? tr('1 phrase de 15 mots au plus') : p < 30e6 ? tr('1 à 3 phrases courtes (50 mots au plus)')
      : p < 80e6 ? tr('2 à 5 phrases (90 mots au plus)') : tr('jusqu’à 150 mots');
    return tr`# Mission
Tu es un spécialiste de la préparation de données d'affinage (SFT) pour de très petits modèles de langage.
Tu vas écrire le jeu d'exemples d'un modèle créé de zéro, qui doit devenir ${categorie.role}.

# Le modèle
- Nombre exact de paramètres : ${p ? fr(p) : tr('inconnu (quelques dizaines de millions)')}.
- Fenêtre de contexte : ${contexte ? tr`${fr(contexte)} tokens` : tr('petite')}. Question et réponse ensemble doivent tenir largement dedans.
- Il a appris à compléter du texte, pas à raisonner. Il retient des formes et des tournures, très peu de faits.
- Langue : ${langue} uniquement, vocabulaire courant.
${precisions ? tr`\n# Précisions du créateur\n${precisions}\n` : ''}
# Répartition des exemples
${categorie.parts.map(x => '- ' + x).join('\n')}

# Règles de rédaction
- Longueur de chaque réponse : ${longueur}.
- Réponses directes : la réponse d'abord, sans répéter la question ni « bien sûr ».
- Un même style et une même personnalité du début à la fin.
- Varie les tournures : questions courtes, longues, ordres, formulations familières.
- Reformule les demandes importantes au moins 3 fois différemment.
- Aucun fait douteux, aucun calcul compliqué, aucune liste longue, ni emoji ni mise en forme.
- Pas deux exemples identiques ou presque.

# Quantité
Écris au moins 500 exemples. Si tu dois t'arrêter avant, termine le JSON proprement ; je demanderai la suite.

# Vérification avant de répondre
Relis : chaque réponse est exacte, respecte la longueur, la langue et la répartition ci-dessus.

# Format
Réponds avec du JSON strict et rien d'autre, sans commentaire ni bloc de code :
${FORMAT}`;
  };
  const montrerModele = texte => { $('modele-texte').hidden = false; $('modele-texte').value = texte; };
  $('voir-format').onclick = () => montrerModele(FORMAT);
  $('copier-prompt').onclick = async () => {
    montrerModele(consigne());
    try { await navigator.clipboard.writeText(consigne()); $('copier-prompt').textContent = tr('Prompt copié'); }
    catch { $('modele-texte').select(); $('copier-prompt').textContent = tr('Sélectionné : Ctrl+C'); }
  };

  /* ── Où affiner : ce PC ou une autre machine ── */
  const ou = el('select', {}), ligneOu = el('label', { className: 'ou-affiner', hidden: true }, tr('Où l’entraîner'), ou);
  const avisOu = el('p', { className: 'aide', hidden: true });
  $('lancer').before(ligneOu, avisOu);
  let vueMachine = '';
  const ailleurs = ChoixMachine({ ligne: ligneOu, liste: ou, actif: () => true, change: m => {
    const vue = JSON.stringify([m?.cible, m?.absente, m?.carte]);
    if (vue === vueMachine) return;          // rien de neuf : le message affiché reste
    vueMachine = vue;
    avisOu.hidden = !m;
    avisOu.textContent = !m ? '' : m.absente ? tr('Cet appareil est éteint ou hors ligne.')
      : m.carte === 'cpu' ? tr('Pas de carte graphique : l’entraînement utilise le processeur et la RAM, c’est beaucoup plus long.') : '';
    avisOu.hidden = !avisOu.textContent;
    resumer();
  } });

  /* ── Résumé et lancement ── */
  function choisirTeinte(t) { teinte = t; $('r-teinte').style.setProperty('--h', t); }
  nom.oninput = () => { nomChoisi = nom.value.trim() !== ''; resumer(); };
  function resumer() {
    $('r-base').textContent = base ? base.nom : '—';
    $('r-ex').textContent = source === MES ? tr`${pluriel(prets().length, 'question')} à toi` : source ? `${source}${infos[source] ? ' · ' + compte(infos[source]) : ''}` : '—';
    $('r-nom').textContent = nom.value.trim() || '—';
    $('r-verdict').replaceChildren(...(base?.verdict ? [verdict(base.verdict, 'etat')] : []));
    const pris = modeles.some(m => m.nom.toLowerCase() === nom.value.trim().toLowerCase());
    if (!occupe) dire(!departs().length ? tr('Il te faut d’abord une IA de départ. Tu peux déjà préparer tes exemples.')
      : pris ? tr('Ce nom est déjà pris.') : '', pris);
    $('lancer').disabled = occupe || !base || !source || !nom.value.trim() || pris || (!ailleurs?.() && base.verdict?.niveau === 'rouge') || !!ailleurs?.()?.absente || (source === MES && !prets().length);
    if (!departs().length && !$('creer')) $('info').after(Object.assign(lien(tr('Créer ma nouvelle IA'), '../index.html#accueil'), { id: 'creer' }));
  }

  form.onsubmit = async ev => {
    ev.preventDefault();
    if ($('lancer').disabled) return;
    occupe = true; $('lancer').disabled = true;
    dire(tr('Démarrage…'));
    try {
      if (source === MES) await api('/api/app/dataset', { fichier: MES, contenu: JSON.stringify(prets(), null, 2) });
      const m = ailleurs(), demande = { base: base.nom, donnees: source, nom: nom.value.trim(), etapes: $('etapes').value, teinte };
      if (m?.absente) throw new Error(tr('Cet appareil est éteint ou hors ligne.'));
      if (m) {
        await api('/api/app/remote', { ...demande, cible: m.cible, action: 'sft' });
        // Le même suivi que sur ce PC, avec le journal lu sur l'autre appareil
        location.href = `../index.html#machine=${encodeURIComponent(m.cible)}`;
        return;
      }
      await api('/api/app/sft', demande);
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

  // Dès que le journal tourne, le tableau de bord complet prend le relais
  async function progression(s) {
    const j = await journal(s.nom);
    if (j && (j.status === 'en cours' || j.status.startsWith('pause'))) return location.replace('../index.html#dashboard');
    identite(s.nom, s.teinte ?? teintes.get(base?.nom));
    $('titre').textContent = s.nom || tr('Affinage en cours');
    montrer('cours', el('h2', { textContent: tr('Préparation de l’affinage…') }),
      el('p', { className: 'aide', textContent: tr('Chargement de l’IA de départ et des exemples.') }),
      el('div', { className: 'actions' }, lien(tr('Accueil'), '../index.html#accueil')));
  }
  function chiffres(j) {
    const der = j?.steps?.at(-1), une = (t, v) => el('div', {}, el('dt', { textContent: t }), el('dd', { textContent: v }));
    if (!der) return;
    const meilleur = j.steps.reduce((a, b) => (b.val_loss < a.val_loss ? b : a));
    const garde = j.etat_garde || { etape: meilleur.step, erreur: meilleur.val_loss };
    $('p-chiffres').replaceChildren(une(tr('Erreur, exemples appris'), fr(der.train_loss)), une(tr('Erreur, exemples nouveaux'), fr(der.val_loss)),
      une(j.etat_garde ? tr('État gardé') : tr('Meilleur moment'), tr`étape ${fr(garde.etape)} · ${fr(Math.round(garde.erreur * 100) / 100)}`));
  }

  function attente(s) {
    montrer('attente', el('h2', { textContent: tr('Un entraînement est déjà en cours') }),
      el('p', { className: 'aide', textContent: tr`${s.nom ? tr`« ${s.nom} »` : tr('Une IA')} utilise la carte graphique. Tu pourras affiner dès que ce sera fini.` }),
      el('div', { className: 'actions' }, lien(tr('Voir l’entraînement'), '../index.html#dashboard', 'pill primary')));
  }

  async function fini(s) {
    if (s.genre !== 'sft') { genreScene = null; return demarrer(); }
    const retour = texte => bouton(texte, () => { nomChoisi = true; montrer(null); demarrer(s.nom); });
    if (s.code === 0) {
      const info = el('p', { className: 'aide', textContent: tr('Elle a appris tes exemples. Pose-lui une question pour voir la différence.') });
      const parler = bouton(tr('Discuter'), async () => {
        parler.disabled = true; parler.setAttribute('aria-busy', 'true'); info.textContent = tr('Ouverture du chat…');
        try { location.href = (await api('/api/app/chat', { nom: s.nom })).url; }
        catch (e) { info.textContent = e.message; parler.disabled = false; parler.removeAttribute('aria-busy'); }
      }, 'pill primary');
      montrer('fini', el('h2', { textContent: tr`« ${s.nom} » est prête` }), info, el('dl', { className: 'chiffres', id: 'p-chiffres' }),
        el('div', { className: 'actions' }, parler, lien(tr('Voir le bilan'), '../index.html#bilan=' + encodeURIComponent(s.nom)), lien(tr('Accueil'), '../index.html#accueil')));
      chiffres(await journal(s.nom));
    } else if (s.code === 4 || s.code === 3) {
      montrer('arret', el('h2', { textContent: s.code === 4 ? tr('Affinage arrêté') : tr('Affinage mis en pause') }),
        el('p', { className: 'aide', textContent: tr`${s.code === 3 ? tr('Le PC manquait de mémoire ou chauffait trop. ') : ''}La progression est gardée. Relance avec le nom « ${s.nom} » pour reprendre où tu en étais, avec les mêmes exemples. Pour repartir de zéro, choisis un autre nom.` }),
        el('div', { className: 'actions' }, retour(tr('Reprendre les réglages')), lien(tr('Accueil'), '../index.html#accueil')));
    } else {
      montrer('echec', el('h2', { textContent: tr('L’affinage n’a pas abouti') }),
        el('p', { className: 'aide', textContent: s.derniere_ligne || tr('Détails dans system/logs/app_train.log.') }),
        el('div', { className: 'actions' }, retour(tr('Revoir les réglages')), lien(tr('Accueil'), '../index.html#accueil')));
    }
  }

  function horsLigne(e) {
    montrer('hors-ligne', el('h2', { textContent: tr('WishAI ne répond pas') }),
      el('p', { className: 'aide', textContent: tr('Le programme est peut-être fermé ou en train de redémarrer. Tes exemples sont gardés ici.') }),
      el('div', { className: 'actions' }, bouton(tr('Réessayer'), () => demarrer(), 'pill primary')));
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
    const depart = departs().find(x => x.nom === voulu) || departs()[0];
    choisirSource(source === MES || fichiers.includes(source) ? source : fichiers[0] ?? MES);
    if (depart) choisirBase(depart); else { base = null; identite(''); dessinerBases(); resumer(); }
    suivre();
  }
  demarrer();
})();
