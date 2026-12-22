/* Écran d'accueil : liste des modèles et actions, sans aucune commande à taper. */
(() => {
  const zone = document.getElementById('models');
  if (!zone) return;
  const msg = document.getElementById('models-msg');
  const stopBtn = document.getElementById('stop-run');

  async function api(path, body) {
    const r = await fetch(path, body
      ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
      : undefined);
    const d = await r.json();
    if (!r.ok) throw new Error(d.error || 'Erreur');
    return d;
  }
  const say = (text, error) => { msg.textContent = text || ''; msg.classList.toggle('bad', !!error); };

  function el(tag, props, ...children) {
    const e = Object.assign(document.createElement(tag), props);
    e.append(...children);
    return e;
  }
  const button = (text, onclick, cls = 'pill tonal') => el('button', { type: 'button', className: cls, textContent: text, onclick });

  async function agir(action, texte) {
    try { say(texte); await action(); say(''); await charger(); }
    catch (e) { say(e.message, true); }
  }

  function renommer(card, m) {
    const input = el('input', { value: m.nom, maxLength: 64 });
    input.setAttribute('aria-label', 'Nouveau nom');
    const form = el('form', { className: 'model-form' }, input,
      el('button', { className: 'pill primary', textContent: 'Enregistrer' }), button('Annuler', charger));
    form.onsubmit = ev => {
      ev.preventDefault();
      agir(() => api('/api/app/rename', { nom: m.nom, nouveau: input.value.trim() }), 'Changement du nom…');
    };
    card.querySelector('.model-panel').replaceChildren(form);
    input.select();
  }

  function supprimer(card, m) {
    card.querySelector('.model-panel').replaceChildren(el('div', { className: 'model-form' },
      el('span', { textContent: `Mettre « ${m.nom} » à la Corbeille ?` }),
      button('Oui, supprimer', () => agir(() => api('/api/app/delete', { nom: m.nom }), 'Suppression…'), 'pill danger'),
      button('Annuler', charger)));
  }

  async function sft(card, m) {
    let fichiers;
    try { fichiers = (await api('/api/app/datasets')).fichiers; }
    catch (e) { return say(e.message, true); }
    const data = el('select', {}, ...fichiers.map(f => el('option', { value: f, textContent: f })));
    const nom = el('input', { value: m.nom + '-sft', maxLength: 64 });
    const etapes = el('input', { type: 'number', min: 1, value: 300 });
    const import_ = el('input', { type: 'file', accept: '.json,.txt' });
    import_.onchange = async () => {
      const f = import_.files[0];
      if (!f) return;
      try {
        const r = await api('/api/app/dataset', { fichier: f.name, contenu: await f.text() });
        await sft(card, m);
        card.querySelector('select').value = r.fichier;
        say('Fichier ajouté.');
      } catch (e) { say(e.message, true); }
    };
    const go = el('button', { className: 'pill primary', textContent: 'Lancer le SFT', disabled: !fichiers.length || m.verdict?.niveau === 'rouge' });
    const form = el('form', { className: 'model-form column' },
      el('label', {}, 'Exemples', data),
      el('label', {}, 'Ajouter un fichier', import_),
      el('a', { href: 'chatting/sft.html', textContent: 'Écrire mes exemples' }),
      el('label', {}, 'Nom du nouveau modèle', nom),
      el('label', {}, 'Nombre d’étapes', etapes),
      el('p', { className: 'helper', textContent: 'Avec des questions et réponses, le modèle apprend à répondre. Avec du texte seul, il apprend seulement ce style d’écriture.' }),
      el('p', { className: 'helper', textContent: m.verdict?.texte ?? '' }),
      el('div', { className: 'model-form' }, go, button('Annuler', charger)));
    form.onsubmit = ev => {
      ev.preventDefault();
      agir(async () => {
        await api('/api/app/sft', { base: m.nom, donnees: data.value, nom: nom.value.trim(), etapes: etapes.value });
        if (location.hash) location.hash = '';
        suivre();
      }, 'Démarrage du SFT…');
    };
    card.querySelector('.model-panel').replaceChildren(form);
  }

  async function discuter(m) {
    say('Démarrage du chat…');
    try { location.href = (await api('/api/app/chat', { nom: m.nom })).url; }
    catch (e) { say(e.message, true); }
  }

  async function charger() {
    let modeles, avis;
    try { ({ modeles, premier: avis } = await api('/api/app/models')); }
    catch (e) { return say(e.message, true); }
    if (!modeles.length) {
      if (premier) return;
      zone.replaceChildren(
        el('p', { textContent: 'Tu n’as pas encore de modèle.' }),
        el('p', { className: 'helper', textContent: avis?.texte ?? '' }),
        button('Créer mon premier modèle', async ev => {
          ev.target.disabled = true;
          try {
            await api('/api/app/first', {});
            if (location.hash) location.hash = '';
            suivre();
          } catch (e) { say(e.message, true); ev.target.disabled = false; }
        }, 'pill primary'));
      return;
    }
    zone.replaceChildren(...modeles.map(m => {
      const infos = [
        m.type === 'assistant' ? 'Assistant' : 'Texte',
        m.params ? (m.params / 1e6).toFixed(1) + ' M paramètres' : null,
        m.mo + ' Mo',
        m.erreur != null ? 'erreur ' + m.erreur.toFixed(2) : null,
      ].filter(Boolean).join(' · ');
      const card = el('section', { className: 'model' },
        el('div', { className: 'model-head' }, el('strong', { textContent: m.nom }), el('span', { className: 'helper', textContent: infos })));
      card.append(
        el('div', { className: 'model-actions' },
          button('Discuter', () => discuter(m), 'pill primary'),
          button('SFT', () => sft(card, m)),
          button('Renommer', () => renommer(card, m)),
          button('Supprimer', () => supprimer(card, m))),
        el('div', { className: 'model-panel' }));
      return card;
    }));
  }

  // Suit la tâche lancée : bouton Arrêter, puis message de fin
  let timer = null, actif = false, premier = false;
  async function suivre() {
    clearTimeout(timer);
    let s;
    try { s = await api('/api/app/status'); } catch { return; }
    stopBtn.hidden = !s.en_cours;
    const etaitPremier = premier;
    premier = s.en_cours && s.genre === 'premier';
    if (s.en_cours) {
      actif = true;
      say(s.phase);
      if (premier) zone.replaceChildren(button('Arrêter', () => stopBtn.onclick(), 'pill danger'));
      else if (etaitPremier) charger();
      timer = setTimeout(suivre, 2000);
    } else if (actif) {
      actif = false;
      say(s.code === 0 ? 'Terminé.' : s.code === 4 ? 'Arrêté.' : 'L’entraînement s’est arrêté : ' + s.derniere_ligne, s.code !== 0 && s.code !== 4);
      charger();
    }
  }
  stopBtn.onclick = () => api('/api/app/stop', {}).catch(e => say(e.message, true));

  charger();
  suivre();
})();
