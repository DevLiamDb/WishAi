/* Suivre et piloter les autres machines (Raspberry Pi, Mac) qui ont WishAI :
   leurs cartes d'entraînement sur l'accueil, leur gestion sur la page « Mes appareils ». */
(() => {
  const zone = document.getElementById('machines'), zoneCours = document.getElementById('machines-cours');
  if (!zone && !zoneCours) return;
  const accueil = zone ? '../index.html' : '';
  const { el, api, fr } = Wish;
  const TEXTES = {
    attente: () => tr('Vérification…'),
    en_cours: () => tr('Entraînement en cours'),
    pause: () => tr('Entraînement en pause'),
    preparation: () => tr('Entraînement en préparation'),
    aucun: () => tr('Aucun entraînement en cours'),
    interrompu: m => tr`Entraînement interrompu : ${m.modele}`,
    injoignable: () => tr('Éteint ou hors ligne'),
    cle: m => tr`Clé SSH refusée : lance « wishai install ${m.cible} --follow »`,
    erreur: () => tr('Vérification impossible'),
  };
  let message = null;       // { cible, texte } : le résultat du dernier ordre, le temps de le lire

  async function ordonner(m, action, nom, attente) {
    message = { cible: m.cible, texte: attente };
    dessiner();
    try {
      await api('/api/app/remote', { cible: m.cible, action, nom });
      message = action === 'fetch' ? { cible: m.cible, texte: tr`« ${nom} » est maintenant sur ce PC.` } : null;
      if (action === 'fetch') setTimeout(() => location.reload(), 1500);
    } catch (e) { message = { cible: m.cible, texte: e.message, mauvais: true }; }
    dessiner();
  }

  async function regleWifi(m) {
    try {
      const r = await api('/api/app/machines-wifi', { cible: m.cible });
      message = { cible: m.cible, texte: r.ouvert ? tr('Une fenêtre s’est ouverte : tape le mot de passe de la machine.') : tr`Lance dans un terminal : ${r.commande}` };
    } catch (e) { message = { cible: m.cible, texte: e.message, mauvais: true }; }
    dessiner();
  }

  function actions(m) {
    const bouton = (texte, action, nom, attente, cls = 'pill tonal') =>
      el('button', { type: 'button', className: cls, textContent: texte, onclick: () => ordonner(m, action, nom, attente) });
    if (!m.pilotable) return [];
    const boutons = [];
    // Pendant un entraînement, les commandes sont sur sa carte, en haut de l'accueil
    if (m.modele) boutons.push(el('a', { className: enCours(m) ? 'pill primary' : 'pill tonal', textContent: enCours(m) ? tr('Voir l’entraînement') : tr('Voir le suivi'), href: `${accueil}#machine=${encodeURIComponent(m.cible)}` }));
    if (m.etat === 'interrompu' && m.reprenable) boutons.push(bouton(tr('Reprendre'), 'resume', m.modele, tr('Démarrage…')));
    // un entraînement plus ancien, laissé en route par un plus récent, se reprend aussi
    if (m.etat === 'aucun' || m.etat === 'interrompu') {
      for (const n of m.inacheves || []) {
        if (m.etat === 'interrompu' && n === m.modele && m.reprenable) continue;
        boutons.push(bouton(tr`Reprendre ${n}`, 'resume', n, tr('Démarrage…')));
      }
    }
    for (const nom of m.a_recuperer || []) boutons.push(bouton(tr`Récupérer « ${nom} »`, 'fetch', nom, tr('Copie en cours…')));
    boutons.push(el('button', { type: 'button', className: 'pill tonal', textContent: tr('Textes de la machine'), onclick: () => ouvrirTextes(m) }));
    if (appareil(m).startsWith('Raspberry')) boutons.push(el('button', { type: 'button', className: 'pill tonal', textContent: tr('Wi-Fi : reconnexion automatique'), onclick: () => regleWifi(m) }));
    return boutons;
  }

  let liste = [], affiche = '', panneau = null;      // panneau : { cible, noeud } des textes ouverts
  const enCours = m => m.pilotable && ['en_cours', 'pause', 'preparation'].includes(m.etat);
  // « Raspberry Pi 4 » ou « Mac » plutôt qu'une adresse
  const appareil = m => m.fiche?.modele?.match(/Raspberry Pi( \d+)?/)?.[0]
    || (/\bmac/i.test(`${m.fiche?.modele} ${m.fiche?.systeme}`) ? 'Mac' : m.hote || m.cible);
  const details = f => !f ? [] : [[tr('Processeur'), [f.processeur, f.coeurs && tr`${f.coeurs} cœurs`].filter(Boolean).join(', ')],
    [tr('Mémoire'), f.ram_go && tr`${fr(f.ram_go)} Go de RAM`], [tr('Disque'), f.disque_libre_go != null && tr`${fr(f.disque_libre_go)} Go libres`],
    [tr('Calcul'), f.carte === 'cpu' ? tr('sans carte graphique') : f.carte], [tr('Système'), f.systeme]].filter(([, v]) => v);
  const alerte = f => [f?.sous_tension && tr('alimentation trop faible'), f?.chauffe && tr('ralentie par la chaleur')].filter(Boolean).join(' · ');

  const millions = n => fr(Math.max(1, Math.round(n / 1e6)));
  // Sur ce PC le mode avancé permet n'importe quelle forme ; ailleurs seules les tailles proposées se lancent
  function maximum(maxi, lent, libre) {
    const n = libre ? maxi?.params : maxi?.params_taille;
    if (!n) return '';
    return el('div', { className: 'machine-maxi' },
      el('span', { textContent: tr('Plus gros modèle entraînable') }),
      el('strong', { textContent: tr`environ ${millions(n)} M de paramètres` }),
      el('span', { textContent: libre ? tr`En réglages avancés. Plus grande taille proposée : ${maxi.taille}` : tr`Taille « ${maxi.taille} »` }),
      lent ? el('span', { textContent: tr('Sans carte graphique, un gros modèle met des jours à apprendre.') }) : '');
  }
  function cePc({ fiche: f, maxi }) {
    const gpu = f.carte_go ? tr`carte graphique de ${fr(f.carte_go)} Go` : f.carte;
    return el('div', { className: 'machine aucun' },
      el('div', { className: 'machine-tete' }, el('strong', { textContent: tr('Ce PC') })),
      maximum(maxi, f.carte === 'cpu', true),
      el('dl', { className: 'machine-fiche' }, ...details({ ...f, carte: gpu }).map(([nom, valeur]) => el('div', {}, el('dt', { textContent: nom }), el('dd', { textContent: valeur })))));
  }

  function phrase(m) {
    let texte = TEXTES[m.etat]?.(m) ?? TEXTES.erreur();
    if (m.temp) texte += ` · ${m.temp} °C`;
    if (m.vu && m.etat !== 'injoignable') texte += ` · ${tr`vérifié à ${new Date(m.vu * 1000).toLocaleTimeString(LOCALE, { hour: '2-digit', minute: '2-digit' })}`}`;
    return texte;
  }
  const suite = m => [alerte(m.fiche),
    m.attendus?.length ? tr`Arrivera tout seul sur ce PC : ${m.attendus.join(', ')}` : '',
    m.telechargement?.en_cours ? tr`Téléchargement de ${m.telechargement.id} : ${m.telechargement.dernier}` : ''];

  async function ouvrirTextes(m) {
    if (panneau?.cible === m.cible) { panneau = null; return dessiner(true); }
    const noeud = el('div', { className: 'machine-textes' }, el('span', { textContent: tr('Vérification…') }));
    panneau = { cible: m.cible, noeud };
    dessiner(true);
    try {
      const [{ textes }, { sources }] = await Promise.all([api('/api/app/remote', { cible: m.cible, action: 'textes' }), api('/api/app/catalogue')]);
      const source = el('select', {}, ...sources.map(x => el('option', { value: x.id, textContent: x.nom })));
      const mo = el('input', { type: 'number', min: 1, max: 20000, value: 50 });
      const avis = el('span');
      noeud.replaceChildren(
        el('span', { textContent: textes.length ? textes.map(t => tr`${t.fichier.replace('data/', '')} · ${fr(t.mo)} Mo`).join(' — ') : tr('Aucun texte sur cette machine.') }),
        el('label', {}, tr('Source'), source), el('label', {}, tr('Taille (Mo)'), mo),
        el('button', { type: 'button', className: 'pill tonal', textContent: tr('Télécharger sur la machine'), onclick: async () => {
          try {
            await api('/api/app/remote', { cible: m.cible, action: 'download', source: source.value, mo: mo.value });
            avis.textContent = tr('Téléchargement lancé sur la machine.');
          } catch (e) { avis.textContent = e.message; }
        } }), avis);
    } catch (e) { noeud.replaceChildren(el('span', { className: 'machine-mauvais', textContent: e.message })); }
  }

  function ligne(m) {
    const bloc = el('div', { className: `machine ${m.etat}` },
      el('div', { className: 'machine-tete' }, el('strong', { textContent: appareil(m) }), appareil(m) === m.cible ? '' : el('span', { className: 'machine-cible', textContent: m.cible })),
      el('span', { className: 'machine-etat', textContent: phrase(m) }),
      maximum(m.maxi, m.fiche?.carte === 'cpu'),
      el('dl', { className: 'machine-fiche' }, ...details(m.fiche).map(([nom, valeur]) => el('div', {}, el('dt', { textContent: nom }), el('dd', { textContent: valeur })))),
      ...suite(m).map(texte => el('span', { className: 'machine-suite', textContent: texte })));
    for (const e of m.echecs || []) bloc.append(el('span', { className: 'machine-mauvais', textContent: e }));
    const boutons = actions(m);
    boutons.push(el('button', { type: 'button', className: 'pill tonal', textContent: tr('Oublier'), onclick: () => {
      if (confirm(tr`Retirer « ${appareil(m)} » de la liste ? Rien n’est effacé sur l’appareil.`)) ordonner(m, 'forget', null, tr('Suppression…'));
    } }));
    bloc.append(el('div', { className: 'machine-actions' }, ...boutons));
    if (panneau?.cible === m.cible) bloc.append(panneau.noeud);
    if (message?.cible === m.cible) bloc.append(el('span', { className: message.mauvais ? 'machine-mauvais' : '', textContent: message.texte }));
    return bloc;
  }

  /* ── La carte d'entraînement de chaque appareil : la même que sur ce PC ── */
  const cartes = new Map();
  function creerCarte(m) {
    const bouton = (texte, cls = 'pill tonal') => el('button', { type: 'button', className: cls, textContent: texte });
    const voir = bouton(tr('Voir l’entraînement')), pause = bouton(''), stop = bouton(tr('Arrêter'), 'pill danger');
    voir.onclick = () => { location.hash = `#machine=${encodeURIComponent(m.cible)}`; };
    const c = WishCarte({ titre: m.genre === 'sft' ? tr`« ${m.modele} » s’affine` : tr`« ${m.modele} » prend forme`,
      appareil: tr`Sur ${appareil(m)}`, boutons: [voir, pause, stop] });
    return { ...c, voir, pause, stop, cle: `${m.modele} ${m.genre}` };
  }
  function dessinerCartes() {
    for (const m of liste.filter(enCours)) {
      let c = cartes.get(m.cible);
      if (c?.cle !== `${m.modele} ${m.genre}`) {
        const neuve = creerCarte(m);
        c ? c.panneau.replaceWith(neuve.panneau) : zoneCours.append(neuve.panneau);
        cartes.set(m.cible, c = neuve);
      }
      const attend = m.etat === 'pause', dit = message?.cible === m.cible ? message.texte : '';
      c.peindre({ etape: m.etat === 'preparation' ? 1 : 2, etape_n: m.etape, etapes: m.etapes, temperature: m.temp, eta: m.eta, phrase: m.phrase,
        sansCarte: m.carte === 'cpu', pause: attend, pause_voulue: attend });
      c.panneau.querySelector('.new-phase').textContent = dit;
      c.voir.hidden = m.etat === 'preparation';
      c.pause.hidden = !attend && (m.etat !== 'en_cours' || m.genre === 'sft');
      c.pause.textContent = attend ? tr('Reprendre') : tr('Mettre en pause');
      c.pause.onclick = () => ordonner(m, attend ? 'unpause' : 'pause', null, attend ? tr('Démarrage…') : tr('Mise en pause…'));
      c.stop.onclick = () => ordonner(m, 'stop', null, tr('Arrêt en cours'));
    }
    for (const [cible, c] of cartes) if (!liste.some(m => m.cible === cible && enCours(m))) { c.panneau.remove(); cartes.delete(cible); }
  }

  const blocs = el('div', { className: 'machines-liste' });
  function dessiner(tout) {
    if (zoneCours) {
      dessinerCartes();
      const souci = liste.filter(m => m.etat === 'interrompu' || m.echecs?.length).map(appareil);
      const avis = document.getElementById('machines-avis');
      avis.hidden = !souci.length;
      avis.firstElementChild.textContent = souci.length ? tr`À vérifier : ${souci.join(', ')}.` : '';
    }
    if (!zone) return;
    // Les boutons ne sont refaits que s'ils changent : la température bouge sans cesse et un clic serait perdu
    const neuf = JSON.stringify([liste.map(m => [m.cible, m.etat, m.pilotable, m.reprenable, m.modele, m.genre, m.a_recuperer, m.echecs, m.attendus, m.inacheves]), message]);
    if (neuf === affiche && !tout) return blocs.querySelectorAll('.machine').forEach((bloc, i) => {
      bloc.querySelector('.machine-etat').textContent = phrase(liste[i]);
      bloc.querySelectorAll('.machine-suite').forEach((e, k) => { e.textContent = suite(liste[i])[k]; });
    });
    affiche = neuf;
    blocs.replaceChildren(...liste.map(ligne));
  }

  /* ── Ajouter une machine : recherche à la demande, mot de passe tapé dans sa propre fenêtre ── */
  function ajout() {
    const trouvees = el('div', { className: 'machine-actions' }), avis = el('span');
    const utilisateur = el('input', { placeholder: tr('Nom d’utilisateur'), autocomplete: 'off', spellcheck: false });
    const adresse = el('input', { placeholder: tr('Adresse'), autocomplete: 'off', spellcheck: false });
    const chercher = el('button', { type: 'button', className: 'pill tonal', textContent: tr('Chercher sur mon réseau'), onclick: async () => {
      chercher.disabled = true; avis.textContent = tr('Recherche…');
      try {
        const { trouvees: la } = await api('/api/app/machines-find');
        trouvees.replaceChildren(...la.map(x => el('button', { type: 'button', className: 'pill tonal', textContent: `${x.ip} · ${x.type}`, onclick: () => { adresse.value = x.ip; } })));
        avis.textContent = la.length ? '' : tr('Aucune machine avec SSH trouvée.');
      } catch (e) { avis.textContent = e.message; }
      chercher.disabled = false;
    } });
    const installer = el('button', { type: 'button', className: 'pill primary', textContent: tr('Installer WishAI dessus'), onclick: async () => {
      try {
        const r = await api('/api/app/machines-add', { cible: `${utilisateur.value.trim()}@${adresse.value.trim()}` });
        avis.textContent = r.ouvert ? tr('Une fenêtre s’est ouverte : tape le mot de passe de la machine.') : tr`Lance dans un terminal : ${r.commande}`;
      } catch (e) { avis.textContent = e.message; }
    } });
    return el('details', { className: 'machine-ajout' }, el('summary', { textContent: tr('Ajouter une machine') }),
      el('p', { className: 'helper', textContent: tr('Active SSH sur la machine (Raspberry Pi ou Mac), puis installe WishAI dessus.') }),
      chercher, trouvees, el('div', { className: 'machine-actions' }, utilisateur, adresse, installer), avis);
  }
  if (zone) {
    const ici = el('div', { className: 'machines-liste' });
    zone.replaceChildren(ici, blocs, ajout());
    api('/api/app/device').then(d => ici.replaceChildren(cePc(d)), e => ici.replaceChildren(el('p', { className: 'helper', textContent: e.message })));
  }

  async function charger() {
    if (!document.hidden && (zone || zoneCours.parentElement).offsetParent !== null) {
      try {
        ({ machines: liste } = await api('/api/app/machines'));
        dessiner();
      } catch { affiche = ''; blocs.replaceChildren(el('div', { className: 'machine erreur', textContent: TEXTES.erreur() })); }
    }
    setTimeout(charger, 5000);
  }
  charger();
})();
