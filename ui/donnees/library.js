/* Page « Données » : trouver des textes, les télécharger, voir et supprimer les siens. */
(() => {
  const { el, api, fr, pluriel } = Wish;
  const $ = id => document.getElementById(id);
  const PAR_PAGE = 24;
  // Une couleur par domaine, du cyan au rose (vert, jaune et rouge sont pour les états)
  const TEINTES = [190, 212, 234, 256, 278, 300];
  const teinte = mot => TEINTES[[...mot].reduce((n, c) => (n * 31 + c.codePointAt(0)) >>> 0, 0) % TEINTES.length];

  let selection = [], resultats = [], source = 'sel', vus = PAR_PAGE, demande = 0, attente;
  const etats = new Map();                 // identifiant → { etat: 'cours' | 'ok' | 'echec', texte }

  function segment(boite, choix, actif, choisir) {
    const boutons = choix.map(([cle, nom]) => el('button', { type: 'button', textContent: nom }));
    const marquer = cle => boutons.forEach((b, i) => b.setAttribute('aria-pressed', String(choix[i][0] === cle)));
    boutons.forEach((b, i) => { b.onclick = () => { marquer(choix[i][0]); choisir(choix[i][0]); }; });
    boite.replaceChildren(...boutons);
    marquer(actif);
  }

  // ── Les éditeurs ──
  // Identifiant d'éditeur de chaque jeu de « Notre sélection » qui n'en porte pas dans son nom
  const SOURCE = { fr_wiki: 'wikimedia', en_wiki: 'wikimedia', fr_mc4: 'allenai', en_c4: 'allenai', multi_madlad: 'allenai', fr_gutenberg: 'manu',
    fr_cc: 'commoncrawl', en_cc: 'commoncrawl', multi_cc: 'commoncrawl', news_cc: 'commoncrawl', fr_news: 'commoncrawl', news_realtime: 'commoncrawl',
    inst_squad_fr: 'OpenAssistant', en_fineweb: 'HuggingFaceFW', en_finewebedu: 'HuggingFaceFW', en_wikitext: 'Salesforce', en_openweb: 'Skylion007',
    en_pile_hn: 'abisee', code_search: 'code-search-net', code_stackoverflow: 'flax-sentence-embeddings', sci_openwebmath: 'open-web-math',
    sci_proofpile: 'meta-math', sci_arxiv: 'CShorten', sci_pubmed: 'ccdv', sci_phil: 'ccdv', inst_hermes: 'teknium', inst_alpaca: 'yahma',
    inst_dolly: 'databricks', inst_tinystories: 'roneneldan', dial_daily: 'frankdarkluo', dial_movies: 'frankdarkluo', dial_ubuntu: 'Anthropic',
    dial_reddit: 'EdinburghNLP', dial_persona: 'knkarthick' };
  const NOMS = { wikimedia: 'Wikimedia', allenai: 'Allen Institute for AI', commoncrawl: 'Common Crawl', HuggingFaceFW: 'Hugging Face',
    HuggingFaceTB: 'Hugging Face', HuggingFaceH4: 'Hugging Face', 'google-research-datasets': 'Google', tiiuae: 'Technology Innovation Institute',
    openai: 'OpenAI', deepmind: 'Google DeepMind', facebook: 'Meta', togethercomputer: 'Together AI' };
  // éditeur → image officielle enregistrée dans web/logos/
  const LOGOS = Object.fromEntries(Object.entries({
    wikimedia: 'wikimedia', allenai: 'allenai', commoncrawl: 'commoncrawl', HuggingFaceFW: 'huggingface', HuggingFaceTB: 'huggingface',
    HuggingFaceH4: 'huggingface', google: 'google', 'google-research-datasets': 'google', 'google-research': 'google', deepmind: 'deepmind',
    openai: 'openai', Anthropic: 'anthropic', togethercomputer: 'together', Salesforce: 'salesforce', databricks: 'databricks', tiiuae: 'tii',
    openbmb: 'openbmb', 'Helsinki-NLP': 'helsinki', OpenAssistant: 'openassistant', EdinburghNLP: 'edinburgh', codeparrot: 'codeparrot',
  }).map(([editeur, nom]) => [editeur, nom + '.webp']).concat([['code-search-net', 'code-search-net.svg']]));

  // Ce que l'IA apprend concrètement avec ce genre de textes
  const APPRENTISSAGE = Object.fromEntries(Object.entries({
    'Encyclopédie': tr('des phrases bien construites et des faits présentés calmement.'), 'Web': tr('la langue de tous les jours, sur tous les sujets, avec ses défauts.'),
    'Littérature': tr('un style soigné, des récits et un vocabulaire riche.'), 'Programmation': tr('à écrire du code et à reconnaître sa structure.'),
    'Forum': tr('le ton des discussions entre internautes.'), 'Science': tr('le vocabulaire et la façon d’expliquer des textes scientifiques.'),
    'Médecine': tr('le vocabulaire médical. Elle ne devient pas fiable pour soigner.'), 'Instructions': tr('à répondre à une demande. Utile surtout après un premier entraînement.'),
    'Dialogues': tr('à tenir une conversation, réplique après réplique.'), 'Traduction': tr('des phrases dans plusieurs langues.'),
    'Éducation': tr('des explications claires, comme dans un cours.'), 'Philosophie': tr('des raisonnements longs et abstraits.'),
    'Actualités': tr('le style des articles de presse.'), 'Mathématiques': tr('des énoncés et des raisonnements chiffrés.'),
  }).map(([domaine, texte]) => [tr(domaine), texte]));

  // ── Les cartes : le logo devant, les explications au dos ──
  const retournees = new Set();

  // ── La couleur dominante de chaque logo teinte les lueurs de sa carte ──
  const couleursLogo = new Map();

  function dominante(img) {
    const c = document.createElement('canvas');
    c.width = c.height = 32;
    const x = c.getContext('2d', { willReadFrequently: true });
    x.drawImage(img, 0, 0, 32, 32);
    const px = x.getImageData(0, 0, 32, 32).data, cases = Array.from({ length: 24 }, () => ({ poids: 0, h: 0, s: 0 }));
    let colores = 0;
    for (let i = 0; i < px.length; i += 4) {
      if (px[i + 3] < 128) continue;
      const [r, v, b] = [px[i] / 255, px[i + 1] / 255, px[i + 2] / 255];
      const max = Math.max(r, v, b), min = Math.min(r, v, b), ecart = max - min, clarte = (max + min) / 2;
      const sat = ecart ? ecart / (1 - Math.abs(2 * clarte - 1)) : 0;
      if (sat < .3 || clarte < .15 || clarte > .85) continue;      // le blanc, le noir et le gris ne comptent pas
      const h = 60 * (max === r ? ((v - b) / ecart + 6) % 6 : max === v ? (b - r) / ecart + 2 : (r - v) / ecart + 4);
      const k = cases[Math.floor(h / 15) % 24];
      k.poids += sat; k.h += h * sat; k.s += sat * sat; colores++;
    }
    const k = cases.reduce((a, b) => b.poids > a.poids ? b : a);
    if (colores < 20) return { h: 220, s: 14 };                      // logo en noir et blanc : lueur argentée
    return { h: Math.round(k.h / k.poids), s: Math.round(Math.min(95, Math.max(55, k.s / k.poids * 100))) };
  }

  function teinter(boite, { h, s }) {
    boite.style.setProperty('--h', h);
    boite.style.setProperty('--s', s + '%');
  }

  // ── Le maximum téléchargeable ──
  const TOUT_MAX = 200_000;                 // plafond du serveur, en Mo
  let infos = { sources: {}, licences: {}, libre_mo: 0 };
  let usage = localStorage.getItem('wishai_usage') === 'commercial' ? 'commercial' : 'perso';
  const tailles = new Map();               // chemin HuggingFace → réponse de l'API

  // Les très gros jeux ne sont mesurés qu'en partie : on étend à l'ensemble
  const octetsDe = l => (l.num_bytes_memory || 0) * (l.estimated_num_rows > l.num_rows ? l.estimated_num_rows / l.num_rows : 1);

  async function maximum(d) {
    const s = infos.sources[d.cle] || {}, chemin = s.chemin || (d.brut ? d.id : null);
    if (chemin) {
      try {
        if (!tailles.has(chemin)) tailles.set(chemin, fetch('https://datasets-server.huggingface.co/size?dataset=' + encodeURIComponent(chemin)).then(r => r.ok ? r.json() : null));
        const t = (await tailles.get(chemin))?.size;
        if (t) {
          const configs = [...new Set(t.splits.map(l => l.config))];
          const config = s.config || configs.find(c => c === d.code || c.endsWith('.' + d.code)) || (configs.length === 1 ? configs[0] : null);
          let lignes = t.splits.filter(l => !config || l.config === config);
          const split = s.split || 'train';
          if (lignes.some(l => l.split === split)) lignes = lignes.filter(l => l.split === split);
          const octets = lignes.reduce((n, l) => n + octetsDe(l), 0);
          if (octets) return Math.max(1, Math.round(octets / 1e6));
        }
      } catch { tailles.delete(chemin); }  // hors ligne : on réessaiera
    }
    return d.maxMo || s.max_mo || null;
  }

  const enGo = mo => mo >= 1e6 ? tr`${fr(Math.round(mo / 1e5) / 10)} To` : mo >= 1000 ? tr`${fr(Math.round(mo / 100) / 10)} Go` : tr`${fr(mo)} Mo`;
  // Environ 6 caractères par mot, espace comprise
  const enMots = mo => mo >= 6000 ? (mo >= 12000 ? tr`${fr(Math.round(mo / 600) / 10)} milliards de mots` : tr`${fr(Math.round(mo / 600) / 10)} milliard de mots`) : mo >= 6 ? tr`${fr(Math.round(mo / 6))} millions de mots` : tr`${fr(Math.round(mo / 6 * 1000) * 1000)} mots`;

  // Affiche le maximum au dos de la carte et prépare « Tout télécharger »
  async function completer(d, ligne, tout, champ) {
    ligne.textContent = tr('Maximum : recherche…');
    const mo = await maximum(d);
    if (!mo) { ligne.textContent = tr('Maximum inconnu pour ce jeu.'); return; }
    const pris = Math.min(mo, TOUT_MAX);
    champ.max = pris;
    ligne.textContent = tr`Maximum : environ ${enGo(mo)} · ${enMots(mo)}`;
    if (pris * 2 > infos.libre_mo) {       // la source, puis sa copie combinée
      ligne.textContent += tr`. Trop gros pour ton disque (${enGo(infos.libre_mo)} libres).`;
      return;
    }
    if (mo > TOUT_MAX) ligne.textContent += tr` (${enGo(TOUT_MAX)} par téléchargement au plus)`;
    let sur = false;
    tout.disabled = etats.get(d.id)?.etat === 'cours';
    tout.onclick = () => {
      if (!sur) {
        sur = true; tout.textContent = tr`Confirmer ${enGo(pris)} ?`;
        setTimeout(() => { sur = false; tout.textContent = tr('Tout télécharger'); }, 4000);
        return;
      }
      // La taille n'est qu'une estimation : on vise bien au-delà (dans la limite du disque),
      // le téléchargement s'arrête de lui-même à la fin du jeu
      telecharger(d, Math.min(TOUT_MAX, Math.floor(infos.libre_mo / 2)));
    };
  }

  function logo(d) {
    const boite = el('span', { className: 'logo' });
    boite.style.setProperty('--h', teinte(d.editeur || d.nom));
    boite.setAttribute('aria-hidden', 'true');
    const fichier = LOGOS[d.editeur];
    if (fichier) {
      const img = el('img', { alt: '' });
      img.onload = () => {
        if (!couleursLogo.has(fichier)) couleursLogo.set(fichier, dominante(img));
        const carte = img.closest('.carte');
        if (carte) teinter(carte, couleursLogo.get(fichier));
      };
      img.src = 'logos/' + fichier;
      boite.append(img);
    } else boite.textContent = ((NOMS[d.editeur] || d.nom).match(/[\p{L}\p{N}]/u) || ['?'])[0].toUpperCase();
    return boite;
  }

  function carte(d) {
    const e = etats.get(d.id), occupe = e?.etat === 'cours', editeur = NOMS[d.editeur] || d.editeur;
    const suivi = () => [occupe && el('div', { className: 'barre-prog' }, el('i')), e?.texte && el('p', { className: `etat ${e.etat}`, textContent: e.texte })].filter(Boolean);
    const devant = el('button', { type: 'button', className: 'face devant' }, logo(d),
      el('b', { textContent: d.nom }),
      el('span', { className: 'meta', textContent: [d.langue, d.domaine].join(' · ') }),
      el('span', { className: 'meta', textContent: editeur ? tr`par ${editeur}` : d.stat || '' }),
      ...suivi());
    devant.setAttribute('aria-label', tr`${d.nom} : voir la description`);

    const retour = el('button', { type: 'button', className: 'fermer', textContent: '×' });
    retour.setAttribute('aria-label', tr('Retourner la carte'));
    let champ;
    const chiffre = (nom, valeur) => el('div', {}, el('dt', { textContent: nom }), el('dd', {}, valeur));
    const chiffres = el('dl', { className: 'chiffres' }, chiffre(tr('Langue'), d.langue), chiffre(tr('Domaine'), d.domaine));
    if (editeur) chiffres.append(chiffre(tr('Éditeur'), editeur));
    if (d.telechargeable) {
      const mo = el('input', { type: 'number', min: d.minMo || 1, value: d.mo });
      mo.setAttribute('aria-label', tr`Taille à télécharger pour ${d.nom}, en Mo`);
      mo.oninput = () => { d.mo = mo.value; };
      champ = mo;
      chiffres.append(chiffre(tr('À télécharger'), el('label', { className: 'taille' }, mo, tr('Mo'))));
    }
    const dos = el('div', { className: 'face dos' },
      el('div', { className: 'haut' }, el('h2', { textContent: d.nom }), retour),
      chiffres,
      el('p', { className: 'desc', textContent: d.desc }));
    if (APPRENTISSAGE[d.domaine]) dos.append(el('p', { className: 'desc' }, el('b', { textContent: tr('Ton IA y apprend : ') }), APPRENTISSAGE[d.domaine]));
    const licence = d.telechargeable && licenceDe(d);
    const note = !licence ? ['jaune', d.bloquee || tr('Projet à consulter, pas de téléchargement')] : [licence[1] === 'libre' ? 'vert' : 'jaune', CONDITIONS[licence[1]] + (d.protege ? tr(' · compte HuggingFace requis') : '')];
    if (licence) chiffres.append(chiffre(tr('Licence'), licence[0].toUpperCase()));
    dos.append(el('p', { className: `point ${note[0]}`, textContent: [note[1], d.stat].filter(Boolean).join(' · ') }), ...suivi());
    const pied = el('div', { className: 'pied' });
    const limite = el('p', { className: 'meta' }), tout = el('button', { type: 'button', className: 'pill', disabled: true, textContent: tr('Tout télécharger') });
    if (d.telechargeable) dos.append(limite);
    if (d.telechargeable) pied.append(el('button', { type: 'button', className: 'pill vive', disabled: occupe, textContent: occupe ? tr('En cours…') : tr('Télécharger'), ariaBusy: String(occupe), onclick: () => telecharger(d) }), tout);
    if (d.lien) pied.append(el('a', { className: 'pill', href: d.lien, target: '_blank', rel: 'noopener noreferrer', textContent: tr('Voir') }));
    dos.append(pied);

    const boite = el('article', { className: 'carte' }, devant, dos);
    boite.dataset.id = d.id;
    teinter(boite, couleursLogo.get(LOGOS[d.editeur]) || { h: teinte(d.editeur || d.nom), s: 80 });
    let demandee = false;                  // la taille n'est demandée qu'à l'ouverture de la carte
    const voirTaille = () => { if (d.telechargeable && !demandee) { demandee = true; completer(d, limite, tout, champ); } };
    const tourner = oui => {
      oui ? retournees.add(d.id) : retournees.delete(d.id);
      boite.classList.toggle('retournee', oui);
      devant.inert = oui;
      dos.inert = !oui;                    // la face cachée ne doit pas recevoir le clavier
    };
    tourner(retournees.has(d.id));
    if (retournees.has(d.id)) voirTaille();
    devant.onclick = () => { tourner(true); voirTaille(); retour.focus({ preventScroll: true }); };
    retour.onclick = () => { tourner(false); devant.focus({ preventScroll: true }); };
    return boite;
  }

  function redessiner(id) {
    const d = [...selection, ...resultats].find(x => x.id === id);
    for (const c of $('grille').children) if (d && c.dataset.id === id) c.replaceWith(carte(d));
  }

  // Une source sans licence connue n'est pas proposée
  const licenceDe = d => d.lic || infos.licences[d.cle];
  const CONDITIONS = { libre: tr('Libre, en citant la source'), partage: tr('En citant la source, partage à l’identique'), nc: tr('Usage personnel seulement') };

  let tout = false;
  const nomEditeur = d => NOMS[d.editeur] || d.editeur || tr('Autre');

  function filtrer() {
    if (source !== 'sel') return resultats;
    const q = $('recherche').value.trim().toLowerCase(), langue = $('langue').value, domaine = $('domaine').value, editeur = $('editeur').value;
    const permise = d => licenceDe(d) && (usage === 'perso' || licenceDe(d)[1] !== 'nc');
    // « Tout » : sans aucun filtre ; les sources non permises restent consultables, sans téléchargement
    if (tout) return selection.map(d => permise(d) ? d : d.bloquee ? { ...d, telechargeable: false } : { ...d, telechargeable: false, bloquee: licenceDe(d) ? tr('Usage personnel seulement : pas de téléchargement') : tr('Licence non vérifiée : consultation seulement') });
    return selection.filter(d => permise(d) && (!editeur || nomEditeur(d) === editeur) && (!q || `${d.nom} ${d.desc}`.toLowerCase().includes(q)) && (!langue || d.langue === langue) && (!domaine || d.domaine === domaine));
  }

  function dessiner(vide) {
    const liste = filtrer();
    $('compte').textContent = liste.length ? pluriel(liste.length, 'résultat') : '';
    $('grille').replaceChildren(...(liste.length ? liste.slice(0, vus).map(carte)
      : [el('p', { className: 'vide', textContent: vide || tr('Aucun texte ne correspond.') })]));
    $('encore').hidden = liste.length <= vus;
  }

  // ── Recherche en ligne ──
  const lienSur = u => { try { const x = new URL(u); return /^https?:$/.test(x.protocol) ? x.href : null; } catch { return null; } };
  const nombre = n => { const v = Number(n) || 0; return v >= 1000 ? `${Math.floor(v / 1000)} k` : String(v); };

  async function enLigne(q) {
    if (source === 'hf') {
      const r = await fetch('https://huggingface.co/api/datasets?search=' + encodeURIComponent(q) + '&sort=downloads&limit=30&full=true');
      if (!r.ok) throw new Error();
      return (await r.json()).map(d => {
        const etiquette = debut => (d.tags || []).find(t => t.startsWith(debut))?.slice(debut.length);
        const code = etiquette('language:');
        return { id: d.id, nom: d.id.split('/').pop(), editeur: d.id.includes('/') ? d.id.split('/')[0] : '', desc: d.description?.trim().slice(0, 240) || tr('Jeu de textes sur HuggingFace.'),
          langue: code ? code.toUpperCase() : tr('Plusieurs langues'), domaine: etiquette('task_categories:')?.replace(/-/g, ' ') || tr('Général'),
          stat: tr`${nombre(d.downloads)} téléchargements`, telechargeable: false, lien: 'https://huggingface.co/datasets/' + d.id };
      });
    }
    const r = await fetch('https://api.github.com/search/repositories?q=' + encodeURIComponent(q + ' dataset') + '&sort=stars&per_page=30');
    if (!r.ok) throw new Error();
    return ((await r.json()).items || []).map(x => ({ id: x.full_name, nom: x.name, editeur: x.full_name.split('/')[0], desc: x.description || x.full_name,
      langue: 'GitHub', domaine: x.language || tr('Données'), stat: tr`${nombre(x.stargazers_count)} étoiles`, telechargeable: false, lien: lienSur(x.html_url) }));
  }

  async function chercher() {
    const n = ++demande, q = $('recherche').value.trim();
    vus = PAR_PAGE;
    if (source === 'sel') return dessiner();
    resultats = [];
    if (!q) return dessiner(tr('Tape un mot pour chercher, par exemple « médecine » ou « dialogue ».'));
    dessiner(tr('Recherche en cours…'));
    try {
      const trouves = await enLigne(q);
      if (n !== demande) return;
      resultats = trouves;
      dessiner();
    } catch {
      if (n === demande) dessiner(tr('La recherche en ligne ne répond pas. Vérifie ta connexion et réessaie.'));
    }
  }

  // ── Téléchargement ──
  async function telecharger(d, voulu) {
    const noter = (etat, texte) => { etats.set(d.id, { etat, texte }); redessiner(d.id); };
    noter('cours', tr('Téléchargement et préparation des textes…'));
    try {
      await api('/api/download', { usage, dataset_id: d.cle, mo: voulu || Math.max(1, parseInt(d.mo, 10) || 200), is_raw_hf: d.brut, lang: ['fr', 'en'].includes(d.code) ? d.code : 'multi' });
      await attendreFin(d.cle);
      noter('ok', tr('Téléchargé. Tu le retrouves dans « Mes textes ».'));
      mesTextes();
    } catch (e) { noter('echec', e.message); }
  }

  // Le serveur répond tout de suite : on lui redemande jusqu'à la fin
  async function attendreFin(id) {
    let ratees = 0;
    for (;;) {
      await new Promise(ok => setTimeout(ok, 2000));
      let etat;
      try { etat = (await api('/api/downloads'))[id]; ratees = 0; }
      catch (e) { if (++ratees < 5) continue; throw e; }
      if (etat === 'running') continue;
      if (etat === 'done') return;
      throw new Error(tr`Échec : ${String(etat || tr('téléchargement perdu')).replace(/^error:/, '')}`);
    }
  }

  // ── Mes textes ──
  // Un gros texte part en morceaux : le serveur refuse les envois de plus d'un Mo
  const MORCEAU = 150_000;
  async function envoyer(nom, contenu, genre) {
    for (let i = 0; i < contenu.length || i === 0;) {
      let j = Math.min(contenu.length, i + MORCEAU);
      if (j < contenu.length && contenu.codePointAt(j - 1) > 0xffff) j++;    // ne pas couper un caractère en deux
      await api('/api/app/my-text', { nom, genre, contenu: contenu.slice(i, j), debut: i === 0, fin: j >= contenu.length });
      $('message').textContent = tr`Envoi de « ${nom} » : ${contenu.length ? Math.round(j / contenu.length * 100) : 100} %`;
      if (j >= contenu.length) return;
      i = j;
    }
  }
  const net = nom => nom.replace(/\.txt$/i, '').replace(/[^\p{L}\p{N} _-]+/gu, ' ').trim().slice(0, 64) || 'texte';

  $('ajouter-fichier').onclick = () => $('fichiers').click();
  $('fichiers').onchange = async () => {
    const choisis = [...$('fichiers').files];
    $('fichiers').value = '';
    const rates = [];
    for (const f of choisis) {
      try {
        if (f.size > 500e6) throw new Error(tr('Plus de 500 Mo : copie-le plutôt dans le dossier data.'));
        await envoyer(net(f.name), new TextDecoder('utf-8', { fatal: true }).decode(await f.arrayBuffer()), 'fichier');
      } catch (e) { rates.push(`${f.name} : ${e instanceof TypeError ? tr('il faut un fichier de texte en UTF-8.') : e.message}`); }
    }
    $('message').textContent = rates.length ? rates.join(' ') : tr('Ajouté.');
    mesTextes();
  };
  $('ecrire').onclick = () => {
    $('ecrit').hidden = !$('ecrit').hidden;
    $('ecrire').setAttribute('aria-expanded', String(!$('ecrit').hidden));
  };
  $('ecrit').onsubmit = async ev => {
    ev.preventDefault();
    const envoi = ev.submitter;
    if (envoi) envoi.disabled = true;      // un double clic dirait « existe déjà »
    try {
      await envoyer(net($('titre').value), $('contenu').value, 'écrit');
      $('ecrit').reset();
      $('message').textContent = tr('Ajouté.');
      mesTextes();
    } catch (e) { $('message').textContent = e.message; }
    if (envoi) envoi.disabled = false;
  };

  const genre = f => f.includes('/mes_textes/') ? tr('Ajouté par toi') : f.includes('/sources/') ? tr('Source téléchargée') : f.endsWith('/data.txt') ? tr('Textes combinés') : tr('Ton fichier');

  async function mesTextes() {
    try {
      const { fichiers } = await api('/api/app/texts');
      $('total').textContent = tr`${pluriel(fichiers.length, 'fichier')} · ${fr(fichiers.reduce((s, f) => s + f.mo, 0))} Mo sur le disque`;
      $('liste').replaceChildren(...(fichiers.length ? fichiers.map(ligne)
        : [el('p', { className: 'vide', textContent: tr('Tu n’as pas encore de textes. Télécharges-en depuis la bibliothèque.') })]));
    } catch (e) { $('total').textContent = e.message; }
  }

  function ligne(f) {
    let sur = false, retour;
    const bouton = el('button', { type: 'button', className: 'pill', textContent: tr('Supprimer') });
    bouton.onclick = async () => {
      if (!sur) {                          // deux clics : un fichier supprimé ne revient pas
        sur = true; bouton.textContent = tr('Supprimer pour de bon ?'); bouton.classList.add('danger');
        retour = setTimeout(() => { sur = false; bouton.textContent = tr('Supprimer'); bouton.classList.remove('danger'); }, 4000);
        return;
      }
      clearTimeout(retour);
      bouton.disabled = true;
      try { await api('/api/app/text-delete', { fichier: f.fichier }); $('message').textContent = ''; }
      catch (e) { $('message').textContent = e.message; }
      mesTextes();
    };
    return el('div', { className: 'ligne' },
      el('div', {}, el('b', { textContent: f.fichier.replace(/^data\//, '') }), el('span', { className: 'meta', textContent: genre(f.fichier) })),
      el('span', { className: 'poids', textContent: tr`${fr(f.mo)} Mo` }), bouton);
  }

  // ── Démarrage ──
  function options(select, titre, valeurs) {
    select.replaceChildren(el('option', { value: '', textContent: titre }), ...[...new Set(valeurs)].sort((a, b) => a.localeCompare(b, LOCALE)).map(v => el('option', { value: v, textContent: v })));
  }

  segment($('usage'), [['perso', tr('Usage personnel')], ['commercial', tr('Commercial')]], usage, u => {
    usage = u;
    localStorage.setItem('wishai_usage', u);
    vus = PAR_PAGE;
    dessiner();
  });
  segment($('onglets'), [['biblio', tr('Bibliothèque')], ['textes', tr('Mes textes')]], 'biblio', vue => {
    $('vue-biblio').hidden = vue !== 'biblio';
    $('vue-textes').hidden = vue !== 'textes';
    $('message').textContent = '';
    if (vue === 'textes') mesTextes();
  });
  segment($('sources'), [['sel', tr('Catalogue')], ['hf', 'HuggingFace'], ['gh', 'GitHub']], 'sel', s => {
    source = s;
    $('langue').hidden = $('domaine').hidden = $('editeur').hidden = $('tout').hidden = $('usage').hidden = s !== 'sel';
    chercher();
  });
  $('recherche').oninput = () => { marquerTout(false); clearTimeout(attente); attente = setTimeout(chercher, source === 'sel' ? 0 : 500); };
  const marquerTout = actif => { tout = actif; $('tout').setAttribute('aria-pressed', String(actif)); };
  $('langue').onchange = $('domaine').onchange = $('editeur').onchange = () => { marquerTout(false); vus = PAR_PAGE; dessiner(); };
  $('tout').onclick = () => {
    marquerTout(!tout);
    if (tout) $('recherche').value = $('domaine').value = $('langue').value = $('editeur').value = '';
    vus = PAR_PAGE;
    dessiner();
  };
  $('encore').onclick = () => { vus += PAR_PAGE; dessiner(); };

  (async () => {
    try {
      const tout = await (await fetch('/src/datasets.json', { cache: 'no-store' })).json();
      selection = tout.filter(d => d.curated !== false).map(d => ({ id: d.raw ? d.raw_id : d.id, cle: d.id, editeur: d.raw ? d.raw_id.split('/')[0] : SOURCE[d.id] || '', nom: tr(d.nom), desc: tr(d.desc || ''), langue: tr(d.lang),
        domaine: tr(d.domain), lien: d.raw ? 'https://huggingface.co/datasets/' + d.raw_id : null, mo: d.sval || 200, minMo: d.min_mo, maxMo: d.max_mo, brut: !!d.raw, code: d.hf_lang, protege: !!d.gated, telechargeable: true }));
    } catch {
      return dessiner(tr('Ouvre WishAI pour voir la bibliothèque.'));
    }
    try { infos = await api('/api/app/sources'); } catch (e) { return dessiner(e.message); }
    try {
      const LANGUES = { fr: tr('Français'), en: tr('Anglais'), multi: tr('Multilingue') };
      const trouvees = await (await fetch('/src/catalogue.json', { cache: 'no-store' })).json();
      selection = selection.concat(trouvees.map(e => {
        const hf = !e.zenodo, classe = e.licence.split('-').includes('nc') ? 'nc' : /(-sa-|gfdl|odbl|sharing)/.test(e.licence) ? 'partage' : 'libre';
        const bloquee = e.zenodo ? tr('Sur Zenodo : à récupérer à la main') : e.douteux ? tr('Droits douteux : consultation seulement') : '';
        return { id: e.id, cle: e.id, editeur: hf ? e.id.split('/')[0] : 'Zenodo', nom: e.nom, desc: '', langue: LANGUES[e.lang], domaine: tr('Non classé'),
          lien: hf ? 'https://huggingface.co/datasets/' + e.id : 'https://zenodo.org/records/' + e.id.split(':')[1],
          mo: 200, brut: hf, code: e.lang, protege: !!e.compte, telechargeable: !bloquee, bloquee, lic: [e.licence, classe] };
      }));
    } catch { /* pas de catalogue : la sélection seule */ }
    options($('langue'), tr('Toutes les langues'), selection.map(d => d.langue));
    options($('domaine'), tr('Tous les domaines'), selection.map(d => d.domaine));
    // des milliers d'auteurs : on ne propose que la sélection et les plus présents
    const combien = new Map();
    for (const d of selection) combien.set(nomEditeur(d), (combien.get(nomEditeur(d)) || 0) + 1);
    options($('editeur'), tr('Toutes les sources'), selection.filter(d => !d.lic || combien.get(nomEditeur(d)) >= 25).map(nomEditeur));
    dessiner();
    // Des téléchargements lancés avant d'arriver ici continuent : on les suit
    try {
      for (const [id, etat] of Object.entries(await api('/api/downloads'))) {
        const d = selection.find(x => x.cle === id);
        if (d && etat === 'running') {
          etats.set(d.id, { etat: 'cours', texte: tr('Téléchargement en cours…') });
          redessiner(d.id);
          attendreFin(id).then(() => etats.set(d.id, { etat: 'ok', texte: tr('Téléchargé.') }), e => etats.set(d.id, { etat: 'echec', texte: e.message })).then(() => redessiner(d.id));
        } else if (d && etat.startsWith('error:')) {   // échoué pendant qu'on était ailleurs
          etats.set(d.id, { etat: 'echec', texte: tr`Échec : ${etat.slice(6)}` });
          redessiner(d.id);
        }
      }
    } catch { /* la page reste utilisable */ }
  })();
})();
