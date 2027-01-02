/* Réglages généraux : protection du PC et compte HuggingFace. */
(() => {
  const zone = document.getElementById('reglages');
  if (!zone) return;
  const { el, api } = Wish;
  const NIVEAUX = {
    minim: tr('Légère (plus de 32 Go de RAM)'), standard: tr('Standard (16 à 32 Go de RAM)'),
    protection: tr('Renforcée (8 à 16 Go de RAM)'), max: tr('Maximale (moins de 8 Go de RAM)'),
  };

  function dessiner(r) {
    const etat = el('p', { className: 'helper new-info' });
    etat.setAttribute('role', 'status');
    const envoyer = async (valeurs, message) => {
      try {
        dessiner(await api('/api/app/settings', valeurs));
        zone.querySelector('.new-info').textContent = message;
      } catch (e) { etat.textContent = e.message; etat.classList.add('bad'); }
    };

    const niveau = el('select', {},
      el('option', { value: 'auto', textContent: tr`Automatique : ${NIVEAUX[r.conseille]}` }),
      ...Object.entries(NIVEAUX).map(([value, textContent]) => el('option', { value, textContent })));
    niveau.value = r.protection;
    niveau.onchange = async () => {
      await envoyer({ protection: niveau.value }, tr('Enregistré. Le prochain entraînement en tiendra compte.'));
      zone.querySelector('select')?.focus();      // le panneau vient d'être redessiné : on garde le clavier
    };

    const jeton = el('input', { type: 'password', placeholder: 'hf_…', autocomplete: 'off', spellcheck: false });
    jeton.setAttribute('aria-label', tr('Jeton HuggingFace'));
    const compte = el('form', { className: 'new-form' }, el('label', {}, tr('Jeton HuggingFace'), jeton),
      el('button', { className: 'pill primary', textContent: tr('Enregistrer') }),
      ...(r.hf ? [el('button', { type: 'button', className: 'pill danger', textContent: tr('Retirer'), onclick: () => envoyer({ hf_token: '' }, tr('Jeton retiré.')) })] : []));
    compte.onsubmit = ev => {
      ev.preventDefault();
      if (jeton.value.trim()) envoyer({ hf_token: jeton.value }, tr('Jeton enregistré.'));
    };
    const lien = (textContent, href) => el('a', { textContent, href, target: '_blank', rel: 'noopener noreferrer' });

    zone.replaceChildren(el('section', { className: 'new-ai' },
      el('h2', { textContent: tr('Protection du PC') }),
      el('div', { className: 'new-form' }, el('label', {}, tr('Protection du PC pendant l’entraînement'), niveau)),
      el('p', { className: 'helper', textContent: tr('Plus la protection est forte, plus vite WishAI ralentit ou met en pause pour épargner la mémoire et la carte graphique.') }),
    ), el('section', { className: 'new-ai' },
      el('h2', { textContent: tr('Compte HuggingFace') }),
      el('p', { className: 'helper', textContent: r.hf_source === 'wishai' ? tr('Un jeton est enregistré sur ce PC.')
        : r.hf_source === 'connexion' ? tr('Jeton trouvé : la connexion Hugging Face de ce PC est utilisée. Rien d’autre à faire.')
          : r.hf_source ? tr`Jeton trouvé : la variable ${r.hf_source} est utilisée. Rien d’autre à faire.`
            : tr('Seulement pour les textes marqués « compte HuggingFace requis ».') }),
      el('ol', {},
        el('li', {}, lien(tr('Crée un compte gratuit'), 'https://huggingface.co/join')),
        el('li', {}, lien(tr('Crée un jeton de type « Read »'), 'https://huggingface.co/settings/tokens')),
        el('li', { textContent: tr('Sur la page du jeu de textes, accepte ses conditions.') }),
        el('li', { textContent: tr('Colle le jeton ici. Il reste sur ton PC.') })),
      compte, etat));
  }

  api('/api/app/settings').then(dessiner,
    e => zone.replaceChildren(el('p', { className: 'helper', textContent: e.message })));
})();
