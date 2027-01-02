/* Écran d'accueil : liste des modèles et actions, sans aucune commande à taper. */
(() => {
  const zone = document.getElementById('models');
  if (!zone) return;
  const msg = document.getElementById('models-msg');
  const stopBtn = document.getElementById('stop-run');
  const pauseBtn = document.getElementById('pause-run');

  const { el, api, fr, pluriel, couleurs, teinteLibre, palette, verdict, nomLibre } = Wish;
  const creation = document.getElementById('creation');
  const creerBtn = document.getElementById('new-ai');
  const say = (text, error) => { msg.textContent = text || ''; msg.classList.toggle('bad', !!error); };
  const button = (text, onclick, cls = 'pill tonal') => el('button', { type: 'button', className: cls, textContent: text, onclick });

  async function agir(action, texte) {
    try { say(texte); await action(); say(''); await charger(); }
    catch (e) { say(e.message, true); }
  }

  function renommer(card, m) {
    const input = el('input', { value: m.nom, maxLength: 64 });
    input.setAttribute('aria-label', tr('Nouveau nom'));
    const form = el('form', { className: 'model-form' }, input,
      el('button', { className: 'pill primary', textContent: tr('Enregistrer') }), button(tr('Annuler'), charger));
    form.onsubmit = ev => {
      ev.preventDefault();
      agir(() => api('/api/app/rename', { nom: m.nom, nouveau: input.value.trim() }), tr('Changement du nom…'));
    };
    card.querySelector('.model-panel').replaceChildren(form);
    input.select();
  }

  function supprimer(card, m) {
    card.querySelector('.model-panel').replaceChildren(el('div', { className: 'model-form' },
      el('span', { textContent: tr`Mettre « ${m.nom} » à la Corbeille ?` }),
      button(tr('Oui, supprimer'), () => agir(() => api('/api/app/delete', { nom: m.nom }), tr('Suppression…')), 'pill danger'),
      button(tr('Annuler'), charger)));
  }

  function dupliquer(card, m) {
    const input = el('input', { value: nomLibre(tr`${m.nom}-copie`, connus.map(x => x.nom)), maxLength: 64 });
    input.setAttribute('aria-label', tr('Nom de la copie'));
    const form = el('form', { className: 'model-form' }, input,
      el('button', { className: 'pill primary', textContent: tr('Dupliquer') }), button(tr('Annuler'), charger));
    form.onsubmit = ev => {
      ev.preventDefault();
      if (ev.submitter) ev.submitter.disabled = true;
      agir(() => api('/api/app/duplicate', { nom: m.nom, nouveau: input.value.trim() }), tr('Copie en cours…'));
    };
    card.querySelector('.model-panel').replaceChildren(form);
    input.select();
  }

  const exports = new Map();      // nom -> dernier export, pour le retrouver en rouvrant le panneau

  async function exporter(card, m) {
    const panneau = card.querySelector('.model-panel');
    let formats;
    try { ({ formats } = await api('/api/app/settings')); } catch (e) { return say(e.message, true); }
    const choix = el('select', {}, ...['gguf', 'onnx'].map(genre => el('optgroup', { label: genre.toUpperCase() },
      ...formats.filter(f => f.id.startsWith(genre)).map(f => el('option', { value: f.id,
        textContent: tr`${f.nom} · environ ${fr(Math.max(1, Math.round((m.params || 0) * f.octets / 1e6)))} Mo` })))));
    choix.setAttribute('aria-label', tr('Format'));
    const aide = el('p', { className: 'helper' }), etat = el('p', { className: 'helper' });
    etat.setAttribute('role', 'status');
    const decrire = () => {
      const f = formats.find(x => x.id === choix.value);
      aide.textContent = f.id.startsWith('gguf')
        ? f.aide + ' ' + tr('Avec llama.cpp et Ollama, ta question est découpée un peu autrement que dans WishAI : les réponses peuvent être moins bonnes.')
        : f.aide + ' ' + tr('Le fichier tokenizer.json est mis à côté.');
    };
    const go = el('button', { className: 'pill primary', textContent: tr('Exporter') });
    const form = el('form', { className: 'model-form' }, choix, go, button(tr('Fermer'), charger), aide, etat);
    choix.onchange = () => { etat.replaceChildren(); decrire(); };
    const suivre = async e => {
      go.disabled = choix.disabled = true;
      etat.textContent = tr('Export en cours…');
      try {
        const r = await e.promesse;
        etat.replaceChildren(tr`Créé : ${r.fichier} (${fr(r.mo)} Mo). `, button(tr('Ouvrir le dossier'), () => api('/api/app/export-open', { nom: m.nom }).catch(x => say(x.message, true))));
      } catch (x) { etat.textContent = x.message; }
      go.disabled = choix.disabled = false;
    };
    form.onsubmit = ev => {
      ev.preventDefault();
      const e = { format: choix.value, promesse: api('/api/app/export', { nom: m.nom, format: choix.value }) };
      exports.set(m.nom, e);
      // Panneau fermé entre-temps : on le dit quand même
      e.promesse.then(() => tr`Export de « ${m.nom} » terminé. Rouvre « Exporter » pour le voir.`, x => x.message)
        .then(texte => { if (!form.isConnected) say(texte); });
      suivre(e);
    };
    const dernier = exports.get(m.nom);
    if (dernier) choix.value = dernier.format;
    decrire();
    panneau.replaceChildren(form);
    if (dernier) suivre(dernier);
  }

  async function discuter(m, b) {
    say(tr('Démarrage du chat…'));
    const occuper = oui => {                  // le démarrage prend quelques secondes : le bouton tourne
      if (!b) return;
      b.disabled = oui; b.setAttribute('aria-busy', oui);
      b.querySelector('.ai-tip').textContent = oui ? tr('Ouverture du chat…') : tr('Discuter');
    };
    occuper(true);
    addEventListener('pageshow', () => { occuper(false); say(''); }, { once: true });   // retour arrière
    try { location.href = (await api('/api/app/chat', { nom: m.nom })).url; }
    catch (e) { occuper(false); say(e.message, true); }
  }

  /* ── Créer une IA : seule sur l'accueil vide, ou ouverte par le bouton du haut ── */
  function panneauCreation(modeles, avis) {
    const vide = !modeles.length;
    const nom = el('input', { value: nomLibre(vide ? tr('mon-ia') : tr('nouvelle-ia'), modeles.map(m => m.nom)), maxLength: 64, spellcheck: false, autocomplete: 'off' });
    let teinte = teinteLibre(modeles);
    const go = el('button', { className: 'pill primary', textContent: tr('Créer ma nouvelle IA'), disabled: avis?.niveau === 'rouge' });
    const info = el('p', { className: 'helper new-info' });
    info.setAttribute('role', 'status');
    const fait = (t, a) => el('div', { className: 'home-stat' }, el('b', { textContent: t }), el('span', { textContent: a }));
    // Taille et textes au choix : la durée se calcule toute seule
    const taille = el('select', {}), textes = el('select', {});
    const duree = fait('…', tr('de préparation et d’entraînement')), params = fait('…', tr('de paramètres')), lu = fait('…', tr('de textes'));
    const chiffres = el('div', { className: 'home-stats' }, duree, params, lu);
    const choix = el('div', { className: 'new-form new-choix' }, el('label', {}, tr('Sa taille'), taille), el('label', {}, tr('Ses textes'), textes));
    let etat = avis ? verdict(avis) : el('span');
    const ecrire = (bloc, t) => { bloc.querySelector('b').textContent = t; };
    const temps = m => m < 60 ? tr`${m} min` : `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')}`;
    // Mode avancé : chaque réglage du modèle, avec une phrase pour dire à quoi il sert
    let avance = false, demande = 0;
    const REGLAGES = [
      ['n_layer', tr('Couches'), tr('Plus il y en a, plus elle raisonne en profondeur.')],
      ['n_embd', tr('Largeur'), tr('La place donnée à chaque mot.')],
      ['n_head', tr('Têtes d’attention'), tr('Les façons différentes de relire la phrase.')],
      ['block_size', tr('Mémoire de lecture'), tr('Nombre de morceaux de mots lus d’un coup.')],
      ['batch_size', tr('Exemples à la fois'), tr('Plus grand : plus stable, plus de mémoire.')],
      ['grad_accum_steps', tr('Paquets par correction'), tr('Imite un lot plus grand sans mémoire en plus.')],
      ['dropout', tr('Anti par cœur'), tr('Part des neurones éteints au hasard.')],
      ['learning_rate', tr('Vitesse d’apprentissage'), tr('Trop haute, elle apprend mal.')],
      ['lectures', tr('Lectures des textes'), tr('Plus de lectures, plus long.')],
    ];
    // Valeurs libres : c'est le verdict mémoire qui dit si ce PC suit
    const champs = Object.fromEntries(REGLAGES.map(([c]) => [c, c === 'lectures' ? el('select', {}) : el('input', { type: 'number', required: true })]));
    const ajout = el('input', { type: 'checkbox' }), ligneAjout = el('label', { className: 'new-ajout', hidden: true }, ajout, el('span'));
    const detail = el('div', { className: 'new-reglages', hidden: true }, ...REGLAGES.map(([c, titre, aide]) =>
      el('label', {}, titre, champs[c], el('small', { textContent: aide }))));
    const onglets = [tr('Simple'), tr('Avancé')].map((t, i) => el('button', { type: 'button', textContent: t, onclick: () => basculer(i === 1) }));
    const mode = el('div', { className: 'new-mode' }, ...onglets);
    let basculer = () => {};
    const reglages = () => Object.fromEntries(REGLAGES.slice(0, -1).map(([c]) => [c, Number(champs[c].value)]));
    const demandeAvancee = () => ({ ...(avance ? { reglages: reglages(), lectures: Number(champs.lectures.value) } : {}), ...(ajout.checked ? { mes_textes: true } : {}) });
    // Où l'entraîner : ce PC, ou une machine enregistrée qui répond
    const ou = el('select', {}), ligneOu = el('div', { className: 'new-form new-choix new-ou', hidden: true }, el('label', {}, tr('Où l’entraîner'), ou));
    const alerte = el('p', { className: 'helper new-alerte', hidden: true });
    const garder = el('input', { type: 'checkbox' }), ligneGarder = el('label', { className: 'new-ajout', hidden: true }, garder, el('span', { textContent: tr('Laisser aussi le modèle sur la machine') }));
    let carteIci = '', ailleurs = () => null, textesLa = '', demandeTextes = 0, envoi = false;
    const prevenir = () => {
      const m = ailleurs(), sansCarte = (m ? m.carte : carteIci) === 'cpu';
      alerte.hidden = !sansCarte && !m;
      alerte.textContent = m?.absente ? tr('Cet appareil est éteint ou hors ligne.')
        : [sansCarte ? tr('Pas de carte graphique : l’entraînement utilise le processeur et la RAM, c’est beaucoup plus long.') : '',
          m ? tr('La durée n’est pas estimée pour une autre machine. Commence par la plus petite taille.') : '',
          m?.fiche ? [m.fiche.modele, m.fiche.ram_go && tr`${fr(m.fiche.ram_go)} Go de RAM`, tr`${fr(m.fiche.disque_libre_go)} Go libres`].filter(Boolean).join(' · ') : ''].filter(Boolean).join(' ');
      ligneGarder.hidden = !m;
      if (m) go.disabled = envoi || !!m.absente;
    };
    // Les textes déjà présents sur la machine choisie, ajoutés à la liste
    const textesDeLaMachine = async m => {
      if (textesLa === (m?.cible || '')) return;
      textesLa = m?.cible || '';
      const n = ++demandeTextes;
      textes.querySelectorAll('optgroup').forEach(g => g.remove());
      if (!m || m.absente) { textesLa = ''; return; }
      try {
        const { textes: la } = await api('/api/app/remote', { cible: m.cible, action: 'textes' });
        if (n === demandeTextes && la.length) textes.append(el('optgroup', { label: tr('Déjà sur la machine') },
          ...la.map(d => el('option', { value: `la:${d.fichier}`, textContent: tr`${d.fichier.replace('data/', '')} · ${fr(d.mo)} Mo` }))));
      } catch { if (n === demandeTextes) textesLa = ''; }
    };
    api('/api/app/options').then(o => {
      carteIci = o.carte;
      prevenir();
      ailleurs = ChoixMachine({ ligne: ligneOu, liste: ou, actif: () => ou.isConnected, change: (m, rafraichi) => {
        if (!rafraichi) {
          textesDeLaMachine(m);            // d'abord : un texte de la machine ne doit pas rester choisi sur ce PC
          if (m?.carte === 'cpu') taille.value = 'NANO';
          if (m && avance) basculer(false);
          mode.hidden = chiffres.hidden = !!m;
          etat.hidden = !!m;
          go.textContent = m ? tr('Lancer sur cette machine') : tr('Créer ma nouvelle IA');
          if (!m) taille.onchange();
        }
        prevenir();
        textesDeLaMachine(m);
      } });
      taille.replaceChildren(...o.tailles.map(t => el('option', { value: t.id, textContent: `${t.nom} · ${fr(Math.round(t.params / 1e6))} M`, selected: t.id === 'MINI' })));
      textes.replaceChildren(...o.donnees.map(d => el('option', { value: d.fichier, textContent: d.fichier ? tr`${d.fichier.replace('data/', '')} · ${fr(d.mo)} Mo` : tr`TinyStories, à télécharger · ${fr(d.mo)} Mo` })));
      const choisie = () => o.tailles.find(x => x.id === taille.value);
      for (const [c, [mini, maxi]] of Object.entries(o.bornes)) Object.assign(champs[c], { min: mini, max: maxi, step: Number.isInteger(maxi) && maxi >= 1 ? 1 : 'any' });
      champs.lectures.replaceChildren(...o.lectures.map(v => el('option', { value: v, textContent: fr(v) })));
      champs.lectures.value = 3;
      ligneAjout.hidden = !o.mes_textes;
      ligneAjout.lastChild.textContent = tr`Ajouter aussi mes textes (${o.mes_textes})`;
      const remplir = () => { for (const [c, v] of Object.entries(choisie().reglages)) champs[c].value = v; };
      const afficher = (minutes, nbParams, v, mo) => {
        ecrire(duree, tr`Environ ${temps(minutes)}`);
        duree.querySelector('span').textContent = tr('préparation comprise');
        ecrire(params, fr(Math.round(nbParams / 1e6)) + ' M');
        ecrire(lu, tr`${fr(mo)} Mo`);
        const neuf = verdict(v);
        neuf.hidden = !!ailleurs();
        etat.replaceWith(neuf); etat = neuf;
        go.disabled = v.niveau === 'rouge' && !ailleurs();
      };
      const calculer = async () => {
        if (ailleurs()) return;
        const n = ++demande, t = choisie(), d = o.donnees[textes.selectedIndex];
        ligneAjout.hidden = !o.mes_textes || !textes.value;      // TinyStories n'est pas encore sur le PC
        if (ligneAjout.hidden) ajout.checked = false;
        info.textContent = ''; info.classList.remove('bad');
        if (!avance && !ajout.checked) return afficher(d.minutes[t.id], t.params, t.verdict, d.mo);
        try {
          const e = await api('/api/app/estimate', { ...demandeAvancee(), taille: t.id, donnees: textes.value });
          if (n === demande) afficher(e.minutes, e.params, e.verdict, e.mo);
        } catch (err) { if (n === demande) { info.textContent = err.message; info.classList.add('bad'); go.disabled = true; } }
      };
      basculer = oui => {
        avance = oui;
        onglets.forEach((b, i) => b.setAttribute('aria-pressed', String((i === 1) === oui)));
        detail.hidden = !oui;
        taille.parentElement.firstChild.textContent = oui ? tr('Partir de la taille') : tr('Sa taille');
        calculer();
      };
      taille.onchange = () => { remplir(); calculer(); };
      textes.onchange = ajout.onchange = () => { ligneAjout.hidden = textes.value.startsWith('la:') || !o.mes_textes || !textes.value; if (ligneAjout.hidden) ajout.checked = false; calculer(); };
      for (const s of Object.values(champs)) s.onchange = calculer;
      remplir();
      basculer(false);
    }).catch(e => { info.textContent = e.message; info.classList.add('bad'); });
    const form = el('form', { className: 'new-form' }, el('label', {}, tr('Son nom'), nom), go);
    form.onsubmit = async ev => {
      ev.preventDefault();
      if (avance && !REGLAGES.every(([c]) => champs[c].reportValidity?.() ?? true)) return;
      go.disabled = true;
      info.classList.remove('bad'); info.textContent = tr('Démarrage…');
      try {
        const m = ailleurs();
        if (m?.absente) throw new Error(tr('Cet appareil est éteint ou hors ligne.'));
        if (m) {
          envoi = true;
          await api('/api/app/remote', { cible: m.cible, action: 'train', nom: nom.value.trim(), taille: taille.value, donnees: textes.value, mes_textes: ajout.checked, teinte, garder: garder.checked });
          envoi = false;
          info.textContent = tr`Entraînement lancé sur ${m.cible}. Son état s’affiche en haut de l’accueil.`;
          return;
        }
        await api('/api/app/first', { nom: nom.value.trim(), teinte, taille: taille.value, donnees: textes.value, ...demandeAvancee() });
        ouvertCreation = false;
        suivre();
      } catch (e) { envoi = false; info.textContent = e.message; info.classList.add('bad'); go.disabled = false; }
    };
    const plus = el('div', { className: 'new-mark' }, el('span', { textContent: '+' }));
    plus.setAttribute('aria-hidden', 'true');
    // Le « + » devient l'initiale dès qu'on tape un nom
    nom.addEventListener('input', () => { plus.firstChild.textContent = [...nom.value.trim()][0]?.toUpperCase() || '+'; });
    const couleur = palette(teinte, t => { teinte = t; colorer(panneau, t); });
    const panneau = el('section', { className: 'new-ai teinte' + (vide ? ' vide' : '') },
      el('div', { className: 'new-head' }, plus, el('div', {},
        el('h2', { textContent: vide ? tr('Crée ta première IA') : tr('Créer une nouvelle IA') }),
        el('p', { className: 'helper', textContent: tr('Elle part de zéro et apprend à écrire en lisant des textes, directement sur ton PC.') }))),
      ligneOu, alerte, ligneGarder, mode, choix, ligneAjout, detail, chiffres, couleur, form, info, etat);
    creation.replaceChildren(panneau);
    colorer(panneau, teinte);
    creation.dataset.etat = 'form';
    if (!vide) nom.select();
  }

  const PAUSE = tr('En pause : ton PC manque de mémoire ou chauffe trop. Ferme des applications, ça reprendra tout seul.');
  const VOULUE = tr('En pause, comme tu l’as demandé. Rien ne calcule pour l’instant.');
  const ARRET = tr('Arrêt en cours : ton IA enregistre ce qu’elle a appris.');
  const ETAPES = [tr('Textes'), tr('Vocabulaire'), tr('Entraînement')];
  const duree = s => s >= 3600 ? `${Math.floor(s / 3600)} h ${String(Math.round(s % 3600 / 60)).padStart(2, '0')}`
    : s >= 60 ? tr`${Math.round(s / 60)} min` : tr('moins d’une minute');
  // Ce que fait l'IA, en un mot et une couleur
  const bandeau = s => s.arret ? ['pause', tr('Arrêt en cours')] : s.pause_voulue ? ['pause', tr('En pause')]
    : s.pause && s.etape === 2 ? ['pause', tr('En pause')] : s.etape !== 2 ? ['preparation', tr('Préparation')]
    : s.reprise ? ['reprise', tr('Reprise de l’entraînement')] : ['apprentissage', tr('Apprentissage')];
  const RAISON = tr('Une IA à la fois : tu pourras en créer une autre quand celle-ci sera finie.');
  // La même carte pour un entraînement sur ce PC ou sur un autre appareil : seuls changent l'appareil et les boutons
  function carteEnCours({ titre, appareil, teinte, boutons, raison }) {
    const panneau = el('section', { className: 'new-ai teinte en-cours' },
      el('div', { className: 'new-tete' }, el('p', { className: 'new-bandeau' }), el('span', { className: 'new-appareil', textContent: appareil })),
      el('h2', { textContent: titre }),
      el('ol', { className: 'new-steps' }, ...ETAPES.map(t => el('li', { textContent: t }))),
      el('p', { className: 'helper new-phase' }),
      el('div', { className: 'new-leds' }),
      el('p', { className: 'helper new-chiffres' }),
      el('p', { className: 'new-phrase' }),
      raison ? el('p', { className: 'helper', textContent: raison }) : '',
      el('div', { className: 'new-acts' }, ...boutons));
    panneau.style.setProperty('--h', teinte ?? 219);
    const barre = window.BarreLed?.(panneau.querySelector('.new-leds'));
    const peindre = s => {
      const i = s.etape || 0, $$ = c => panneau.querySelector(c);
      panneau.querySelectorAll('.new-steps li').forEach((li, k) => {
        li.className = k < i ? 'fait' : k === i ? 'ici' : '';
        k === i ? li.setAttribute('aria-current', 'step') : li.removeAttribute('aria-current');
      });
      const [etat, mot] = bandeau(s);
      panneau.dataset.etat = etat;
      $$('.new-bandeau').textContent = mot;
      const apprend = i === 2 && s.etapes > 0 && s.etape_n != null;
      $$('.new-leds').hidden = !apprend;
      if (apprend) barre?.set(s.etape_n / s.etapes * 100, { vague: etat !== 'pause' && !calme.matches });
      $$('.new-chiffres').textContent = !apprend ? '' : [tr`Étape ${fr(s.etape_n)} sur ${fr(s.etapes)}`,
        s.eta > 0 && tr`encore ${duree(s.eta)}`, s.temperature > 0 && (s.sansCarte ? tr`processeur ${Math.round(s.temperature)} °C` : tr`carte graphique ${Math.round(s.temperature)} °C`)].filter(Boolean).join(' · ');
      $$('.new-phrase').textContent = apprend && s.phrase ? tr`Ce qu’elle écrit : « ${s.phrase} »` : '';
    };
    return { panneau, peindre };
  }
  window.WishCarte = carteEnCours;
  let carte = null;
  function panneauEnCours(s) {
    if (creation.dataset.etat !== 'cours') {
      creation.dataset.etat = 'cours';
      carte = carteEnCours({ titre: s.nom ? tr`« ${s.nom} » prend forme` : tr('Ton IA prend forme'), appareil: tr('Sur ce PC'), teinte: s.teinte, raison: RAISON,
        boutons: [el('button', { type: 'button', className: 'pill tonal new-voir', textContent: tr('Voir l’entraînement'), onclick: () => document.getElementById('open-dash').click() }),
          button('', () => pauseBtn.onclick(), 'pill tonal new-pause'), button(tr('Arrêter'), () => stopBtn.onclick(), 'pill danger')] });
      creation.replaceChildren(carte.panneau);
      colorer(carte.panneau, s.teinte ?? 219);
    }
    const i = s.etape || 0;
    carte.peindre(s);
    creation.querySelector('.new-voir').hidden = i < 2;            // rien à suivre avant l'entraînement
    boutonPause(creation.querySelector('.new-pause'), s);
    creation.querySelector('.new-phase').textContent = s.arret ? ARRET : s.pause_voulue ? VOULUE : s.pause && i === 2 ? PAUSE : [tr('Le premier téléchargement peut prendre quelques minutes.'),
      tr('Elle découpe les textes en morceaux de mots.'), tr('Elle apprend. Tu peux suivre ses progrès en direct.')][i];
  }
  function fermerCreation() { creation.replaceChildren(); delete creation.dataset.etat; eclairer(); }
  // Le formulaire et toute la page prennent la couleur choisie
  function colorer(panneau, t) { panneau.style.setProperty('--h', t); eclairer(); }

  function horsLigne() {
    zone.replaceChildren(); document.getElementById('restes').replaceChildren(); say('');
    sousTitre(tr('Connexion perdue'));
    creerBtn.hidden = true;
    creation.dataset.etat = 'hors-ligne';
    creation.replaceChildren(el('section', { className: 'new-ai vide' },
      el('h2', { textContent: tr('WishAI ne répond pas') }),
      el('p', { className: 'helper', textContent: tr('Le programme est peut-être fermé ou en train de redémarrer. Tes IA sont toujours sur ton PC.') }),
      el('div', { className: 'new-acts' }, button(tr('Réessayer'), reprendre, 'pill primary'))));
    clearTimeout(timer);
    timer = setTimeout(reprendre, 4000);
  }
  async function reprendre() { if (await charger()) suivre(); }
  const sousTitre = t => { document.getElementById('models-sum').textContent = t; };

  let ouvertCreation = false;
  creerBtn.onclick = () => {
    ouvertCreation = creation.dataset.etat !== 'form';
    ouvertCreation ? panneauCreation(connus, avisCreation) : fermerCreation();
    creerBtn.setAttribute('aria-expanded', String(ouvertCreation));
  };

  // Les IA coupées avant la fin : on les reprend ou on les jette
  // En haut de l'accueil, avant tout le reste : c'est la première chose à savoir en revenant
  function interrompues(liste) {
    if (!liste.length) return [];
    return [el('section', { className: 'ai-restes' }, el('h3', { textContent: tr('Ton entraînement a été coupé') }),
      el('p', { className: 'helper', textContent: tr('Tu peux le reprendre là où la dernière sauvegarde l’a laissé.') }), ...liste.map(m => {
      let sur = false;
      const jeter = button(tr('Supprimer'), async () => {
        if (!sur) { sur = true; jeter.textContent = tr('Confirmer la suppression'); return; }
        try { await api('/api/app/delete', { nom: m.nom }); charger(); } catch (e) { say(e.message, true); }
      }, 'pill tonal');
      return el('div', { className: 'ai-reste' },
        el('div', {}, el('strong', { textContent: m.nom }),
          el('p', { className: 'helper', textContent: tr`${m.genre === 'sft' ? tr('Affinage') : tr('Entraînement')} interrompu à l’étape ${fr(m.etape)}${m.etapes ? tr` sur ${fr(m.etapes)}` : ''}.` })),
        el('div', { className: 'new-acts' }, button(tr('Reprendre'), async () => {
          try { await api('/api/app/continue', { nom: m.nom }); suivre(); } catch (e) { say(e.message, true); }
        }, 'pill primary'), jeter));
    }))];
  }

  let connus = [], avisCreation = null, restes = [];
  async function charger() {
    let modeles;
    try { ({ modeles, premier: avisCreation, inacheves: restes = [] } = await api('/api/app/models')); }
    catch (e) { e.horsLigne ? horsLigne() : say(e.message, true); return false; }
    connus = modeles;
    document.getElementById('restes').replaceChildren(...interrompues(restes));
    creerBtn.hidden = !modeles.length;
    document.getElementById('home-title').textContent = modeles.length ? tr('Mes IA') : tr('Bienvenue');
    if (!enCreation) {
      if (!modeles.length || ouvertCreation) { if (creation.dataset.etat !== 'form') panneauCreation(modeles, avisCreation); }
      else fermerCreation();
    }
    if (!modeles.length) {
      sousTitre(tr('Tu n’as pas encore d’IA. On commence ?'));
      zone.replaceChildren();
      return true;
    }
    const detail = el('div', { className: 'model-detail' }, el('div', { className: 'model-panel' }));
    const teintes = couleurs(modeles);
    const liste = el('div', { className: 'ai-list' });
    const tuiles = [];
    // Une section par taille de modèle, du plus léger au plus lourd
    for (const c of CATEGORIES) {
      const dedans = modeles.filter(m => c.max > (m.params || 0) / 1e6 && (m.params || 0) / 1e6 >= c.min)
        .sort((a, b) => (a.params || 0) - (b.params || 0));
      if (!dedans.length) continue;
      const grille = el('div', { className: 'ai-grid' });
      for (const m of dedans) {
        const t = tuile(m, tuiles.length, teintes.get(m.nom), liste, detail);
        tuiles.push(t);
        grille.append(t);
      }
      liste.append(el('section', { className: 'ai-section' },
        el('header', { className: 'ai-section-head' },
          el('h3', { textContent: c.nom }), el('span', { className: 'ai-count', textContent: dedans.length }),
          el('span', { className: 'ai-range', textContent: c.aide })),
        grille));
    }
    // Résumé chiffré en haut de la liste
    const total = modeles.reduce((n, m) => n + (m.mo || 0), 0);
    const notes = modeles.filter(m => m.erreur != null);
    const meilleur = notes.length ? notes.reduce((a, b) => (b.erreur < a.erreur ? b : a)) : null;
    const carte = (titre, valeur, aide) => el('div', { className: 'home-stat' }, el('small', { textContent: titre }), el('b', { textContent: valeur }), el('span', { textContent: aide }));
    const assistants = modeles.filter(m => m.type === 'assistant').length;
    const resume = el('div', { className: 'home-stats' },
      carte(tr('Modèles'), String(modeles.length), assistants ? tr`dont ${pluriel(assistants, 'assistant')}` : tr('aucun assistant')),
      carte(tr('Espace utilisé'), total >= 1000 ? tr`${fr(total / 1000)} Go` : tr`${fr(Math.round(total))} Mo`, tr('sur le disque')),
      carte(tr('Meilleure erreur'), meilleur ? fr(meilleur.erreur) : '—', meilleur ? meilleur.nom : tr('aucun entraînement')));
    sousTitre(modeles.length === 1 ? tr('1 modèle, prêt à discuter.') : tr`${modeles.length} modèles, rangés par taille.`);
    zone.replaceChildren(resume, liste, detail);
    const i = tuiles.findIndex(t => t.modele.nom === choisi);
    if (i >= 0 || tuiles.length === 1) ouvrir(tuiles[Math.max(i, 0)], liste, detail, true);
    eclairer();
    WishTeinte();
    return true;
  }

  const CATEGORIES = [
    { nom: tr('Mini'), aide: tr('moins de 15 M paramètres'), min: 0, max: 15 },
    { nom: tr('Petits'), aide: tr('15 à 50 M paramètres'), min: 15, max: 50 },
    { nom: tr('Moyens'), aide: tr('50 à 150 M paramètres'), min: 50, max: 150 },
    { nom: tr('Grands'), aide: tr('150 M paramètres et plus'), min: 150, max: Infinity },
  ];

  const COTE = 300;
  const calme = matchMedia('(prefers-reduced-motion: reduce)');
  const toile = () => Object.assign(document.createElement('canvas'), { width: COTE, height: COTE });

  // L'initiale : nette en haut, elle s'efface en fondu vers le bas, avec une lente respiration.
  function initiale(lettre) {
    const cv = el('canvas', { className: 'ai-initial' });
    cv.width = cv.height = COTE;
    cv.setAttribute('aria-hidden', 'true');
    const g = cv.getContext('2d');
    const entiere = toile(), e = entiere.getContext('2d');

    function peindre(s) {
      const b = Math.sin(s * .8) * COTE * .015;
      g.globalCompositeOperation = 'copy';
      g.drawImage(entiere, 0, 0);
      const d = g.createLinearGradient(0, COTE * .36 + b, 0, COTE * .74 + b);
      d.addColorStop(0, '#000'); d.addColorStop(.53, 'rgba(0,0,0,.35)'); d.addColorStop(1, 'rgba(0,0,0,0)');
      g.globalCompositeOperation = 'destination-in';
      g.fillStyle = d;
      g.fillRect(0, 0, COTE, COTE);
      g.globalCompositeOperation = 'source-over';
    }

    document.fonts.load('800 236px Geist').catch(() => {}).then(() => {
      e.font = '800 236px Geist, "Segoe UI", sans-serif';
      e.textAlign = 'center'; e.textBaseline = 'middle'; e.fillStyle = '#fff';
      e.fillText(lettre, COTE / 2, COTE * .48);
      peindre(0);
      requestAnimationFrame(function image(ms) {
        if (!cv.isConnected) return;                       // la liste a été redessinée
        const cache = document.getElementById('idle-screen').classList.contains('hidden');
        if (!cache && !calme.matches && !document.hidden) peindre(ms / 1000);
        requestAnimationFrame(image);
      });
    });
    return cv;
  }

  let choisi = null;
  const SVG = {
    chat: '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12Z"/>',
    sft: '<path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M5.6 18.4l2.1-2.1M16.3 7.7l2.1-2.1"/><circle cx="12" cy="12" r="3"/>',
    mots: '<circle cx="12" cy="12" r="3.4"/><circle cx="5" cy="6" r="1.6"/><circle cx="19" cy="7" r="1.6"/><circle cx="6" cy="18.5" r="1.6"/><circle cx="18" cy="18" r="1.6"/>',
    bilan: '<path d="M4 4v14a2 2 0 0 0 2 2h14"/><path d="m8 14 3.5-4 3 2.5L20 7"/>',
    ren: '<path d="M16.5 4.5a2.1 2.1 0 0 1 3 3L8 19l-4 1 1-4Z"/>',
    dup: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4V4h11v1"/>',
    exp: '<path d="M12 15V3M7 8l5-5 5 5M5 14v5a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-5"/>',
    dossier: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>',
    del: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12M9 7V4h6v3"/>',
  };
  function action(texte, icone, onclick, cls = '') {
    const b = el('button', { type: 'button', className: 'ai-act ' + cls, onclick });
    b.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${SVG[icone]}</svg>`;
    b.append(el('span', { className: 'ai-tip', textContent: texte }));
    if (!cls.includes('main')) b.setAttribute('aria-label', texte);
    return b;
  }
  function tuile(m, i, teinte, liste, detail) {
    const type = m.type === 'assistant' ? tr('Assistant') : tr('Remplisseur');
    const taille = m.params ? fr(m.params / 1e6) + ' M' : tr`${m.mo} Mo`;
    const t = el('div', { className: 'ai-tile teinte' });
    t.style.setProperty('--h', teinte);
    t.style.setProperty('--i', i);
    const hit = el('button', { type: 'button', className: 'ai-hit', onclick: () => t.classList.contains('open') ? fermer(liste, detail) : ouvrir(t, liste, detail) });
    hit.setAttribute('aria-label', tr`Ouvrir ${m.nom}`);
    hit.setAttribute('aria-expanded', 'false');

    const stat = (nom, valeur, extra) => el('div', {}, el('dt', { textContent: nom }), el('dd', { textContent: valeur }), ...(extra ? [extra] : []));
    const jauge = el('span', { className: 'ai-meter' });
    if (m.erreur != null) {
      const plein = Math.max(1, Math.min(5, Math.round(5 - m.erreur * 1.6)));   // erreur basse = jauge pleine
      for (let k = 1; k <= 5; k++) jauge.append(el('i', { className: k <= plein ? 'on' : '' }));
    }
    const v = m.verdict;
    // Le verdict : court quand tout va bien, sinon la vraie raison (texte complet au survol)
    const ok = verdict(v);
    if (v?.niveau === 'vert') ok.textContent = tr`Compatible avec ce PC${v.besoin_mo ? tr` · environ ${fr(Math.round(v.besoin_mo / 100) / 10)} Go` : ''}`;
    const panneau = el('div', { className: 'ai-panel' },
      el('div', { className: 'ai-head' }, el('strong', { textContent: m.nom }), ok),
      el('dl', { className: 'ai-stats' },
        stat(tr('Type'), type), stat(tr('Paramètres'), taille), stat(tr('Taille'), tr`${fr(m.mo)} Mo`),
        stat(tr('Erreur'), m.erreur != null ? fr(m.erreur) : '—', jauge)),
      el('div', { className: 'ai-acts' },
        action(tr('Discuter'), 'chat', ev => discuter(m, ev.currentTarget), 'main'),
        ...(m.affine ? [] : [action(tr('Affiner (SFT)'), 'sft', () => { location.href = 'finetune/index.html?base=' + encodeURIComponent(m.nom); })]),
        ...(m.erreur != null ? [action(tr('Bilan'), 'bilan', () => { location.hash = '#bilan=' + encodeURIComponent(m.nom); })] : []),
        action(tr('Carte des mots'), 'mots', () => { location.href = 'words/index.html?ia=' + encodeURIComponent(m.nom); }),
        action(tr('Exporter'), 'exp', () => exporter(detail, m)),
        action(tr('Dupliquer'), 'dup', () => dupliquer(detail, m)),
        action(tr('Renommer'), 'ren', () => renommer(detail, m)),
        action(tr('Ouvrir le dossier'), 'dossier', () => api('/api/app/open-folder', { nom: m.nom }).catch(e => alert(e.message))),
        // une IA venue d'ailleurs : WishAI ne la supprime pas
        ...(m.wishai === false ? [] : [action(tr('Supprimer'), 'del', () => supprimer(detail, m), 'danger')])));
    t.append(initiale([...m.nom][0].toUpperCase()), el('div', { className: 'ai-fog' }),
      el('span', { className: 'ai-name', textContent: m.nom }), el('span', { className: 'ai-meta', textContent: type + ' · ' + taille }),
      panneau, hit);
    t.modele = m;
    return t;
  }

  // Le fond, le logo et les boutons suivent l'IA survolée, sinon celle qu'on crée, sinon celle qui est ouverte, sinon le bleu de WishAI
  const ecran = document.getElementById('idle-screen');
  function eclairer(t) {
    const h = [t, creation.querySelector('.new-ai'), zone.querySelector('.ai-tile.open')].map(e => e?.style.getPropertyValue('--h')).find(Boolean);
    h ? ecran.style.setProperty('--lueur', h) : ecran.style.removeProperty('--lueur');
  }

  // L'écran d'entraînement prend la couleur de l'IA affichée ; pendant sa création, elle n'est pas encore dans la liste
  let affichee = null, encours = {};
  window.WishTeinte = (nom = affichee) => {
    affichee = nom;
    const h = (encours.nom === nom && encours.teinte) || couleurs(connus).get(nom) || 219;
    document.getElementById('dashboard').style.setProperty('--h', h);
  };
  for (const e of ['pointerover', 'focusin']) zone.addEventListener(e, ev => eclairer(ev.target.closest('.ai-tile')));
  for (const e of ['pointerleave', 'focusout']) zone.addEventListener(e, () => eclairer());

  // Les tuiles glissent vers leur nouvelle place au lieu de sauter
  const toutes = liste => [...liste.querySelectorAll('.ai-tile')];
  function deplacer(liste, changer) {
    const avant = new Map(toutes(liste).map(x => [x, x.getBoundingClientRect()]));
    changer();
    if (calme.matches) return;
    for (const [x, a] of avant) {
      const b = x.getBoundingClientRect(), dx = a.left - b.left, dy = a.top - b.top;
      if (Math.abs(dx) > 1 || Math.abs(dy) > 1) x.animate([{ translate: `${dx}px ${dy}px` }, { translate: '0 0' }], { duration: 460, easing: 'cubic-bezier(.2,0,0,1)' });
    }
  }
  function marquer(liste, ouverte) {
    for (const x of toutes(liste)) {
      x.classList.toggle('open', x === ouverte);
      const hit = x.querySelector('.ai-hit');
      hit.setAttribute('aria-expanded', String(x === ouverte));
      hit.setAttribute('aria-label', (x === ouverte ? tr('Refermer ') : tr('Ouvrir ')) + x.modele.nom);
    }
    eclairer(ouverte);
  }
  function ouvrir(t, liste, detail, direct) {
    choisi = t.modele.nom;
    detail.querySelector('.model-panel').replaceChildren();
    t.closest('.ai-section').after(detail);                 // les formulaires s'ouvrent sous la bonne section
    if (direct) {                                          // réaffichage : pas d'animation
      t.classList.add('sans-anim');
      marquer(liste, t);
      requestAnimationFrame(() => requestAnimationFrame(() => t.classList.remove('sans-anim')));
      return;
    }
    deplacer(liste, () => marquer(liste, t));
  }
  function fermer(liste, detail) {
    choisi = null;
    detail.querySelector('.model-panel').replaceChildren();
    deplacer(liste, () => marquer(liste, null));
  }

  // Suit la tâche lancée : création ou affinage, puis message de fin
  let timer = null, actif = false, enCreation = false;
  async function suivre() {
    clearTimeout(timer);
    let s;
    try { s = await api('/api/app/status'); }
    catch (e) { return e.horsLigne ? horsLigne() : undefined; }
    encours = s;
    WishTeinte();
    stopBtn.hidden = !s.en_cours;
    stopBtn.textContent = s.genre === 'sft' ? tr('Arrêter l’affinage') : tr('Arrêter l’entraînement');
    boutonPause(pauseBtn, s);
    enCreation = s.en_cours && s.genre === 'premier';
    creerBtn.disabled = s.en_cours;
    creerBtn.title = s.en_cours ? tr('Une IA s’entraîne déjà : attends la fin ou arrête-la.') : '';
    if (s.en_cours) {
      if (!actif) { actif = true; charger(); }
      if (enCreation) { say(''); panneauEnCours(s); if (!connus.length) sousTitre(tr('Encore un peu de patience.')); }
      else {
        fermerCreation();
        say((s.nom ? tr`« ${s.nom} » : ` : '') + (s.arret ? ARRET : s.pause_voulue ? VOULUE : s.pause ? PAUSE : s.phase));
        if (s.pause_voulue) msg.append(' ', button(tr('Reprendre'), () => pauseBtn.onclick()));
        if (s.genre === 'sft') msg.append(' ', button(tr('Voir l’affinage'), () => { location.hash = '#dashboard'; }));
        msg.append(tr(' Tu pourras créer une nouvelle IA quand ce sera fini.'));
      }
      timer = setTimeout(suivre, 2000);
    } else if (actif) {
      actif = false;
      delete creation.dataset.etat;
      const n = s.nom ? tr`« ${s.nom} »` : tr('Ton IA');
      say(s.code === 0 ? tr`${n} est prête.` : s.code === 4 ? tr('Entraînement arrêté.') : tr`L’entraînement n’a pas abouti : ${s.derniere_ligne}`, s.code !== 0 && s.code !== 4);
      if (s.code === 0 && s.nom) msg.append(' ', button(tr('Voir le bilan'), () => { location.hash = '#bilan=' + encodeURIComponent(s.nom); }));
      charger();
    } else {
      timer = setTimeout(surveiller, 5000);       // un entraînement lancé d'une autre fenêtre
    }
  }
  const surveiller = () => {
    if (document.hidden || ecran.classList.contains('hidden')) timer = setTimeout(surveiller, 5000);
    else suivre();
  };
  stopBtn.onclick = () => api('/api/app/stop', {}).catch(e => say(e.message, true));

  function boutonPause(b, s) {
    b.hidden = !s.peut_pauser && !s.pause_voulue;
    b.textContent = s.pause_voulue ? tr('Reprendre') : tr('Mettre en pause');
  }
  pauseBtn.onclick = async () => {
    try { await api(encours.pause_voulue ? '/api/app/resume' : '/api/app/pause', {}); suivre(); }
    catch (e) { say(e.message, true); }
  };

  // « Discuter » depuis l'icône près de l'horloge : #discuter=nom
  reprendre().then(() => {
    if (!location.hash.startsWith('#discuter=')) return;
    const m = connus.find(x => x.nom === decodeURIComponent(location.hash.slice(10)));
    history.replaceState(null, '', '#accueil');
    if (!m) return;
    const carte = [...document.querySelectorAll('.ai-tile')].find(x => x.modele === m);
    carte?.querySelector('.ai-hit').click();          // carte ouverte : on voit le bouton tourner
    discuter(m, carte?.querySelector('.ai-act.main'));
  });
})();
