/* Accueil : suivre et piloter les autres machines (Raspberry Pi, Mac) qui ont WishAI. */
(() => {
  const zone = document.getElementById('machines');
  if (!zone) return;
  const { el, api, fr } = Wish;
  const TEXTES = {
    attente: () => tr('Vérification…'),
    en_cours: m => tr`Entraînement en cours : ${m.modele}, étape ${m.etape}/${m.etapes}`,
    pause: m => tr`Entraînement en pause : ${m.modele}`,
    preparation: () => tr('Entraînement en préparation'),
    aucun: () => tr('Aucun entraînement en cours'),
    interrompu: m => tr`Entraînement interrompu : ${m.modele}`,
    injoignable: () => tr('Machine injoignable : impossible de savoir'),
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

  function actions(m) {
    const bouton = (texte, action, nom, attente, cls = 'pill tonal') =>
      el('button', { type: 'button', className: cls, textContent: texte, onclick: () => ordonner(m, action, nom, attente) });
    if (!m.pilotable) return [];
    const boutons = [];
    if (m.modele) boutons.push(el('a', { className: 'pill primary', textContent: tr('Voir le suivi'), href: `#machine=${encodeURIComponent(m.cible)}` }));
    if (m.etat === 'en_cours' && m.genre !== 'sft') boutons.push(bouton(tr('Mettre en pause'), 'pause', null, tr('Mise en pause…')));
    if (m.etat === 'pause') boutons.push(bouton(tr('Reprendre'), 'unpause', null, tr('Démarrage…')));
    if (['en_cours', 'pause', 'preparation'].includes(m.etat)) boutons.push(bouton(tr('Arrêter'), 'stop', null, tr('Arrêt en cours'), 'pill danger'));
    if (m.etat === 'interrompu' && m.reprenable) boutons.push(bouton(tr('Reprendre'), 'resume', m.modele, tr('Démarrage…')));
    for (const nom of m.a_recuperer || []) boutons.push(bouton(tr`Récupérer « ${nom} »`, 'fetch', nom, tr('Copie en cours…')));
    boutons.push(el('button', { type: 'button', className: 'pill tonal', textContent: tr('Textes de la machine'), onclick: () => ouvrirTextes(m) }));
    return boutons;
  }

  let liste = [], affiche = '', panneau = null;      // panneau : { cible, noeud } des textes ouverts
  const details = f => !f ? '' : [f.modele, f.processeur, f.coeurs && tr`${f.coeurs} cœurs`, f.ram_go && tr`${fr(f.ram_go)} Go de RAM`,
    f.disque_libre_go != null && tr`${fr(f.disque_libre_go)} Go libres`, f.systeme, f.carte === 'cpu' ? tr('sans carte graphique') : f.carte,
    f.sous_tension && tr('alimentation trop faible'), f.chauffe && tr('ralentie par la chaleur')].filter(Boolean).join(' · ');

  function phrase(m) {
    let texte = TEXTES[m.etat]?.(m) ?? TEXTES.erreur();
    if (m.parametres) texte += ` · ${tr`${fr(Math.round(m.parametres / 1e5) / 10)} M de paramètres`}`;
    if (m.erreur != null) texte += ` · ${tr`erreur ${fr(Math.round(m.erreur * 100) / 100)}`}`;
    if (m.temp) texte += ` · ${m.temp} °C`;
    if (m.vu) texte += ` · ${tr`vérifié à ${new Date(m.vu * 1000).toLocaleTimeString(LOCALE, { hour: '2-digit', minute: '2-digit', second: '2-digit' })}`}`;
    return texte;
  }
  const suite = m => [details(m.fiche),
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
    const bloc = el('div', { className: `machine ${m.etat}` }, el('strong', { textContent: m.cible }), el('span', { className: 'machine-etat', textContent: phrase(m) }),
      ...suite(m).map(texte => el('span', { className: 'machine-suite', textContent: texte })));
    for (const e of m.echecs || []) bloc.append(el('span', { className: 'machine-mauvais', textContent: e }));
    const boutons = actions(m);
    boutons.push(el('button', { type: 'button', className: 'pill tonal', textContent: tr('Oublier'), onclick: () => ordonner(m, 'forget', null, tr('Suppression…')) }));
    bloc.append(el('div', { className: 'machine-actions' }, ...boutons));
    if (panneau?.cible === m.cible) bloc.append(panneau.noeud);
    if (message?.cible === m.cible) bloc.append(el('span', { className: message.mauvais ? 'machine-mauvais' : '', textContent: message.texte }));
    return bloc;
  }

  const blocs = el('div', { className: 'machines-liste' });
  function dessiner(tout) {
    // Les boutons ne sont refaits que s'ils changent : la température bouge sans cesse et un clic serait perdu
    const neuf = JSON.stringify([liste.map(m => [m.cible, m.etat, m.pilotable, m.reprenable, m.modele, m.genre, m.a_recuperer, m.echecs, m.attendus]), message]);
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
  zone.replaceChildren(blocs, ajout());
  zone.hidden = false;

  async function charger() {
    if (!document.hidden && zone.offsetParent !== null) {
      try {
        ({ machines: liste } = await api('/api/app/machines'));
        dessiner();
      } catch { affiche = ''; blocs.replaceChildren(el('div', { className: 'machine erreur', textContent: TEXTES.erreur() })); }
    }
    setTimeout(charger, 5000);
  }
  charger();
})();
