// ════════════════════════════════════════════════════════════════
//  WishAI Chat — chat.js
//  IndexedDB + streaming SSE (arrêt possible) + interface Material 3
// ════════════════════════════════════════════════════════════════

const $ = id => document.getElementById(id);

let db               = null;
let isGenerating     = false;
let modelLoaded      = false;
let _cachedModelName = null;
let _loadingName     = null;
let _abortCtrl       = null;
let _userScrolledUp  = false;
let _models          = [];
let _attachment      = null;
let currentConv      = null;

const mqNarrow = window.matchMedia('(max-width: 839.98px)');
const mqWide   = window.matchMedia('(min-width: 1200px)');

// ── RÉGLAGES (persistés localement, appliqués tout de suite) ───
const FX_DEFAULTS = { stream: true, v: 3, master: true, wordmark: true, spot: true, caret: true, think: true, appear: true, send: true, listin: true, newc: true, srfx: true, del: 'fade', intensity: 100, speed: 60 };
const DEFAULTS = { temp: 0.8, len: 200, tech: true, light: false, fx: { ...FX_DEFAULTS } };
let settings = { ...DEFAULTS, fx: { ...FX_DEFAULTS } };

function fxOn(name) {
  return settings.fx.master && settings.fx[name] && !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function loadSettings() {
  try {
    const raw = localStorage.getItem('wishai.chat.settings');
    if (raw) { const s = JSON.parse(raw); settings = { ...DEFAULTS, ...s, fx: { ...FX_DEFAULTS, ...(s.fx || {}) } };
      const pv = (s.fx && s.fx.v) || 0;
      if (pv < 2) settings.fx.speed = FX_DEFAULTS.speed;   // vitesse par défaut : 60 %
      if (pv < 3) settings.fx.del = FX_DEFAULTS.del;       // suppression : fondu simple dans la barre latérale
      settings.fx.v = 3;
    }
  } catch { /* stockage indisponible : valeurs par défaut */ }
}
function saveSettings() {
  try { localStorage.setItem('wishai.chat.settings', JSON.stringify(settings)); } catch { /* ignoré */ }
}
function fmt1(n) { return Number(n).toLocaleString(LOCALE, { minimumFractionDigits: 1, maximumFractionDigits: 1 }); }

function paintSlider(el) {
  const min = +el.min, max = +el.max;
  el.style.setProperty('--p', ((el.value - min) / (max - min)) * 100 + '%');
}
function applySettingsToUI() {
  $('temp-s').value = settings.temp; $('tv').textContent = fmt1(settings.temp);
  $('len-s').value  = settings.len;  $('lv').textContent = settings.len;
  $('tech-sw').checked  = settings.tech;
  paintSlider($('temp-s')); paintSlider($('len-s'));
  document.documentElement.dataset.theme = 'dark';   // le thème clair est retiré : un ancien réglage ne doit plus assombrir les animations
  $('app').classList.toggle('hide-tech', !settings.tech);
  applyFx();
}

// ── EFFETS (tableau de bord) ───────────────────────────────────
function applyFx() {
  const app = $('app'), f = settings.fx;
  for (const k of ['wordmark', 'spot', 'caret', 'think', 'appear', 'send', 'listin', 'newc', 'srfx', 'stream']) app.dataset['fx' + k[0].toUpperCase() + k.slice(1)] = fxOn(k) ? '1' : '0';
  const root = document.documentElement.style;
  root.setProperty('--fx-i', (f.intensity / 100).toString());
  root.setProperty('--fx-speed', (f.speed / 100).toString());
  window.__vapSpeed = f.speed / 100;
  document.querySelectorAll('[data-fx]').forEach(el => { el.checked = Boolean(f[el.dataset.fx]); });
  document.querySelectorAll('[data-del]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.del === f.del)));
  $('fx-int').value = f.intensity; $('fx-int-v').textContent = f.intensity + (LANGUE === 'en' ? '%' : ' %'); paintSlider($('fx-int'));
  $('fx-spd').value = f.speed;     $('fx-spd-v').textContent = f.speed + (LANGUE === 'en' ? '%' : ' %');     paintSlider($('fx-spd'));
}

// Effet de sortie d'un élément selon le réglage choisi
// onCleared : appelé dès que l'élément a disparu (la vapeur peut encore flotter)
function exitEffect(el, onCleared) {
  const done = () => { if (onCleared) onCleared(); return Promise.resolve(); };
  if (!settings.fx.master || settings.fx.del === 'none' || !window.Vaporize) return done();
  return settings.fx.del === 'fade' ? window.Vaporize.fade(el, { onCleared }) : window.Vaporize.run(el, { onCleared });
}

// Action de l'utilisateur : l'élément part en vapeur sur place (ce n'est pas un état de l'IA).
// La capture est synchrone : on peut retirer l'élément juste après l'appel.
const ACTION_MS = 1500;              // vaporisation : 1,5 s partout
function vaporOut(el, clip) {
  if (!settings.fx.master || !window.Vaporize) return Promise.resolve();
  return window.Vaporize.run(el, { ms: ACTION_MS, clip });
}
function restore(el) { el.style.visibility = el.style.opacity = el.style.transition = ''; }
function nameIn() {                  // le nom du modèle se condense à sa place
  const el = $('model-name'); el.classList.remove('name-in'); void el.offsetWidth; el.classList.add('name-in');
}
let _swap = null;                    // vortex de l'ancien modèle en cours, après un choix de l'utilisateur
function nameArrive() {              // le nouveau nom sort du vortex une fois l'ancien aspiré
  const el = $('model-name'), swap = _swap;
  if (!swap) return nameIn();
  _swap = null;
  swap.then(() => {
    restore(el);
    if (settings.fx.master && window.Vaporize) window.Vaporize.appear(el, { ms: ACTION_MS }).then(() => restore(el));
  });
}

// Apparition d'un élément (vapeur qui se recompose) ; résout quand c'est fini
function appearEffect(el) {
  if (!fxOn('listin') || !window.Vaporize) return Promise.resolve();
  return window.Vaporize.appear(el);
}
let _seenConvIds = null;           // ids déjà affichés : seuls les nouveaux apparaissent en vapeur
const _appearing = new Map();      // id → promesse de l'apparition en cours

// ── INDEXEDDB (compatible avec l'historique existant) ──────────
function initDB() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open('WishAIChat', 1);
    req.onupgradeneeded = e => {
      const d = e.target.result;
      if (!d.objectStoreNames.contains('convs')) {
        const s = d.createObjectStore('convs', { keyPath: 'id' });
        s.createIndex('updatedAt', 'updatedAt', { unique: false });
      }
    };
    req.onsuccess = e => { db = e.target.result; resolve(); };
    req.onerror   = e => reject(e.target.error);
  });
}
function dbPut(conv) {
  return new Promise((res, rej) => {
    const tx = db.transaction('convs', 'readwrite');
    tx.objectStore('convs').put(conv);
    tx.oncomplete = res; tx.onerror = rej;
  });
}
function dbGetAll() {
  return new Promise((res, rej) => {
    const tx  = db.transaction('convs', 'readonly');
    const req = tx.objectStore('convs').index('updatedAt').getAll();
    req.onsuccess = e => res(e.target.result.reverse());
    req.onerror = rej;
  });
}
function dbDelete(id) {
  return new Promise((res, rej) => {
    const tx = db.transaction('convs', 'readwrite');
    tx.objectStore('convs').delete(id);
    tx.oncomplete = res; tx.onerror = rej;
  });
}

async function saveConv() {
  if (!currentConv || currentConv.messages.length === 0) return;
  if (currentConv.title === 'Nouvelle conversation') {
    const first = currentConv.messages.find(m => m.role === 'user');
    if (first) currentConv.title = first.text.slice(0, 48);
  }
  currentConv.updatedAt = new Date().toISOString();
  await dbPut(currentConv);
  renderConvList();
}

// Transition douce : le bloc de saisie glisse vers sa nouvelle place au lieu de sauter
function flipDock(change) {
  const dock = document.querySelector('.composer-dock');
  const y0 = dock.getBoundingClientRect().top;
  change();
  const dy = y0 - dock.getBoundingClientRect().top;
  if (Math.abs(dy) > 2 && !window.matchMedia('(prefers-reduced-motion: reduce)').matches && dock.animate) {
    dock.animate([{ transform: 'translateY(' + dy + 'px)' }, { transform: 'none' }], { duration: 420, easing: 'cubic-bezier(0.23, 1, 0.32, 1)' });
  }
}
function fadeMessages() {
  const m = $('messages'); m.classList.remove('col-in'); void m.offsetWidth; m.classList.add('col-in');
}

// ── CONVERSATIONS ──────────────────────────────────────────────
function newConv() {
  if (isGenerating && _abortCtrl) _abortCtrl.abort();
  currentConv = {
    id: Date.now(), title: 'Nouvelle conversation', messages: [],
    createdAt: new Date().toISOString(), updatedAt: new Date().toISOString(),
  };
  clearMessages();
  closeNavModal();
  renderConvList();
  $('input').focus();
  if (fxOn('newc')) {                        // le dégradé remonte doucement
    const app = $('app'); app.classList.remove('newc-run'); void app.offsetWidth; app.classList.add('newc-run');
    clearTimeout(newConv._t); newConv._t = setTimeout(() => app.classList.remove('newc-run'), 1200);
  }
}

async function switchConv(id) {
  if (isGenerating && _abortCtrl) _abortCtrl.abort();
  const conv = (await dbGetAll()).find(c => c.id === id);
  if (!conv) return;
  currentConv = conv;
  closeNavModal();
  replayMessages(conv.messages);
  renderConvList();
}

async function deleteConv(id, wrap) {
  const conv = (await dbGetAll()).find(c => c.id === id);
  if (!conv) return;
  await dbDelete(id);
  // Vaporisation de la ligne, puis la liste se referme (la suppression en base est déjà faite)
  if (wrap) {
    wrap.classList.add('deleting');         // la capsule entière (titre + corbeille) part avec le texte
    // La ligne ne se referme qu'une fois le texte grignoté, sinon les lignes du dessous glissent sous l'effet
    // capture l'image, masque la ligne, attend sa disparition (au plus 2 s si la fenêtre est cachée)
    await Promise.race([new Promise(r => exitEffect(wrap, r)), new Promise(r => setTimeout(r, 2000))]);
    wrap.style.height = wrap.offsetHeight + 'px';
    wrap.classList.add('collapsing');
    void wrap.offsetHeight;
    wrap.style.height = '0px'; wrap.style.opacity = '0';
    await new Promise(r => setTimeout(r, 210));
  }
  if (currentConv && currentConv.id === id) newConv();
  renderConvList();
  showSnackbar(tr('Discussion supprimée'), tr('Annuler'), async () => {
    await dbPut(conv);
    renderConvList();
  });
}

// « Nouvelle conversation » est enregistré tel quel : il se traduit seulement à l'affichage
const titreDe = c => !c.title ? tr('Sans titre') : c.title === 'Nouvelle conversation' ? tr('Nouvelle conversation') : c.title;

function _dateBucket(iso) {
  const diffDays = (Date.now() - new Date(iso).getTime()) / 86400000;
  if (diffDays < 1) return tr("Aujourd'hui");
  if (diffDays < 7) return tr('7 derniers jours');
  return tr('Plus ancien');
}

async function renderConvList() {
  const list = $('conv-list');
  if (!list || !db) return;
  const query = '';
  const all   = await dbGetAll();
  const items = query ? all.filter(c => (c.title || '').toLowerCase().includes(query)) : all;
  const prevSeen = _seenConvIds;
  _seenConvIds = new Set(all.map(c => c.id));
  const newRows = [];

  list.textContent = '';
  if (!items.length) {
    const p = document.createElement('p');
    p.className = 'conv-empty t-body-medium';
    p.textContent = query ? tr('Aucun résultat. Essaie un autre mot.') : tr('Aucune discussion enregistrée pour le moment.');
    list.appendChild(p);
    return;
  }

  const groups = new Map();
  for (const c of items) {
    const b = _dateBucket(c.updatedAt);
    if (!groups.has(b)) groups.set(b, []);
    groups.get(b).push(c);
  }

  for (const [label, convs] of groups) {
    const h = document.createElement('h2');
    h.className = 'subheader t-label-medium';
    h.textContent = label;
    list.appendChild(h);

    for (const c of convs) {
      const selected = currentConv && currentConv.id === c.id;
      const wrap = document.createElement('div');
      wrap.className = 'list-item-wrap' + (selected ? ' selected' : '');

      const open = document.createElement('button');
      open.type = 'button';
      open.className = 'list-item t-label-large';
      if (selected) open.setAttribute('aria-current', 'true');
      const span = document.createElement('span');
      span.textContent = titreDe(c);
      open.appendChild(span);
      open.addEventListener('click', () => switchConv(c.id));

      const del = document.createElement('button');
      del.type = 'button';
      del.className = 'icon-btn list-del';
      del.setAttribute('aria-label', tr`Supprimer la discussion « ${titreDe(c)} »`);
      del.innerHTML = '<span class="icon ico ico-delete" aria-hidden="true"></span>';
      del.addEventListener('click', () => deleteConv(c.id, wrap));

      wrap.append(open, del);
      list.appendChild(wrap);
      if (_appearing.has(c.id)) {            // nouvelle liste pendant une apparition : on garde la ligne cachée
        wrap.style.visibility = 'hidden';
        _appearing.get(c.id).then(() => { wrap.style.visibility = ''; });
      } else if (prevSeen && !query && !prevSeen.has(c.id)) newRows.push([c.id, wrap]);
    }
  }
  for (const [id, wrap] of newRows) {
    const p = appearEffect(wrap).then(() => { _appearing.delete(id); });
    _appearing.set(id, p);
  }
}

function replayMessages(messages) {
  clearMessages(false);
  flipDock(() => $('app').classList.toggle('has-chat', messages.length > 0));
  fadeMessages();
  messages.forEach(m => addMessage(m.role, m.text, m.meta, false, m.att));
  scrollBottom(true);
}

// ── MODÈLES & STATUT SERVEUR ───────────────────────────────────
async function refreshModels() {
  try {
    const models = await apiFetch('/api/models');
    models.sort((a, b) => b.size_mb - a.size_mb);
    _models = models;
  } catch {
    _models = [];
  }
  buildModelMenu();
}

let _topModel = null;
function syncTopBtn() { $('model-btn').classList.toggle('is-top', !!_topModel && _cachedModelName === _topModel); }

function buildModelMenu() {
  const ul = $('model-list');
  _topModel = _models.length > 1 && _models[0].size_mb > _models[1].size_mb ? _models[0].name : null;   // liste triée : le plus gros d'abord
  ul.textContent = '';
  if (!_models.length) {
    const li = document.createElement('li');
    li.className = 'menu-empty t-body-medium';
    li.textContent = tr('Aucun modèle trouvé. Entraîne un modèle avec WishAI, puis actualise.');
    ul.appendChild(li);
  }
  for (const m of _models) {
    const li = document.createElement('li');
    li.setAttribute('role', 'option');
    li.tabIndex = -1;
    li.dataset.name = m.name;
    li.setAttribute('aria-selected', String(m.name === _cachedModelName));
    li.innerHTML = '<span class="opt-main"><span class="t-label-large"></span><span class="opt-sub t-body-small"></span></span>';
    li.querySelector('.t-label-large').textContent = m.name;
    li.querySelector('.opt-sub').textContent = tr`${m.size_mb.toLocaleString(LOCALE)} Mo`;
    if (m.name === _topModel) {
      li.classList.add('opt-top');
      li.insertAdjacentHTML('beforeend', `<span class="opt-badge">${tr('Le plus puissant')}</span>`);
    }
    if (m.name === _cachedModelName) {
      li.insertAdjacentHTML('beforeend', '<svg class="icon" aria-hidden="true"><use href="#i-check"/></svg>');
    }
    li.addEventListener('click', () => { chooseModel(m.name); });
    ul.appendChild(li);
  }
  const refresh = document.createElement('li');
  refresh.setAttribute('role', 'option');
  refresh.tabIndex = -1;
  refresh.dataset.action = 'refresh';
  refresh.setAttribute('aria-selected', 'false');
  refresh.innerHTML = `<span class="opt-main"><span class="t-label-large">${tr('Actualiser la liste')}</span></span>`;
  refresh.addEventListener('click', async () => { await refreshModels(); toggleModelMenu(true); });
  ul.appendChild(refresh);
  syncTopBtn();
}

function setMenuOpen(ul, open) {                // ouverture / fermeture animées
  clearTimeout(ul._t);
  if (open) { ul.classList.remove('closing'); ul.hidden = false; return; }
  if (ul.hidden) return;
  ul.classList.add('closing');
  ul._t = setTimeout(() => { ul.hidden = true; ul.classList.remove('closing'); }, 150);
}
function toggleModelMenu(forceOpen) {
  const ul = $('model-list'), btn = $('model-btn');
  const open = forceOpen !== undefined ? forceOpen : (ul.hidden || ul.classList.contains('closing'));
  setMenuOpen(ul, open);
  btn.setAttribute('aria-expanded', String(open));
  if (open) {
    closeAttachMenu();
    const target = ul.querySelector('[aria-selected="true"]') || ul.querySelector('[role="option"]');
    if (target) target.focus();
  }
}

function chooseModel(name) {
  toggleModelMenu(false);
  $('model-btn').focus();
  if (name === _cachedModelName) return;
  const label = $('model-name');
  const swap = _swap = vaporOut(label);
  swap.then(() => { if (_swap === swap) { restore(label); nameIn(); } });   // encore en chargement : « Préparation… »
  loadModel(name);
}

async function loadModel(name) {
  if (!name) return;
  _loadingName = name;
  setStatus('load', tr`Chargement de ${name}…`, false);
  try {
    const r = await apiFetch('/api/load', { method: 'POST', body: JSON.stringify({ name }) });
    if (r && r.error) throw new Error(r.error);
  } catch (e) {
    _loadingName = null;
    setStatus('err', explain(e.message)[0], false);
    showSnackbar(tr('Le modèle n’a pas pu être chargé'));
  }
}

// La couleur de l'IA chargée et les liens vers l'application (mêmes règles que l'accueil)
function suivreAppli(s) {
  const h = s.couleurs && s.name ? Wish.couleurs(s.couleurs).get(s.name) : null;
  document.documentElement.style.setProperty('--h', h || 219);
  if (s.appli) {
    for (const a of $('appli').querySelectorAll('a')) a.href = s.appli + a.dataset.page;
    $('appli').hidden = false;
    $('nav-home').href = s.appli + 'ui/index.html#accueil';
  }
}

async function checkStatus() {
  try {
    const s = await apiFetch('/api/status');
    suivreAppli(s);
    if (s.device) $('device-label').textContent = tr`100 % local · ${String(s.device).toUpperCase()}`;

    _gpuTemp = s.temp || 0;
    if (s.loading) {
      setStatus('load', _loadingName ? tr`Chargement de ${_loadingName}…` : tr('Chargement…'), false);
      modelLoaded = false;
    } else if (s.error) {
      setStatus('err', explain(s.error)[0], false);
      _cachedModelName = null; _loadingName = null; modelLoaded = false;
    } else if (s.loaded) {
      const p = s.params >= 1e6 ? (s.params / 1e6).toFixed(1).replace('.', VIRGULE) + ' M' : Math.round(s.params / 1e3) + ' k';
      setStatus('ok', tr`Prêt · ${p} paramètres`, Boolean(s.sft));
      if (_cachedModelName !== s.name) {
        _cachedModelName = s.name; _loadingName = null;
        $('model-name').textContent = s.name; syncTopBtn(); nameArrive();
        buildModelMenu();
      }
      modelLoaded = true;
    } else {
      setStatus('', tr('Aucun modèle chargé'), false);
      $('model-name').textContent = _loadingName || tr('Aucun modèle');
      _cachedModelName = null; modelLoaded = false; syncTopBtn();
    }
  } catch {
    _gpuTemp = 0;
    setStatus('err', tr('Serveur injoignable'), false);
    modelLoaded = false;
  }
  updateSendBtn();
  updateEmptyState();
}

const HOT_GPU = 80;                    // même seuil que l'alerte du dashboard
let _gpuTemp = 0, _liveKey = '';
function showLive(kind, label) {
  if (_liveKey === kind + label) return;    // le statut est relu toutes les 2 s : on garde l'animation en cours
  _liveKey = kind + label;
  const box = $('status-live');
  box.hidden = !kind;
  box.replaceChildren(...(kind ? [window.WishState.create(kind, { label })] : []));
  $('status').hidden = Boolean(kind);
}

// Traduit une erreur technique en [ce qui se passe, quoi faire]
function explain(message) {
  const m = String(message);
  if (/failed to fetch|networkerror|load failed/i.test(m)) return [tr('Le serveur ne répond plus.'), tr('Relance le chat depuis le terminal, puis réessaie.')];
  if (/aucun mod[eè]le/i.test(m)) return [tr('Aucun modèle n’est chargé.'), tr('Choisis un modèle à côté du bouton d’envoi, puis réessaie.')];
  if (/out of memory|alloc/i.test(m)) return [tr('Le modèle ne tient pas dans la mémoire.'), tr('Ferme d’autres applications ou choisis un modèle plus petit.')];
  if (/introuvable|not found/i.test(m)) return [tr('Le fichier du modèle est introuvable.'), tr('Vérifie qu’il est bien dans le dossier « model », ou choisis-en un autre.')];
  return [tr('Quelque chose n’a pas marché.'), tr('Réessaie. Si ça recommence, recharge le modèle.')];
}

function setStatus(cls, text, isSft) {
  const el = $('status');
  el.className = 'status t-label-large' + (cls === 'ok' ? ' ok' : cls === 'err' ? ' err' : '');
  $('status-text').textContent = text;
  const icon = cls === 'err' ? '#i-error' : '#i-check-circle';
  $('status-icon').firstElementChild.setAttribute('href', icon);
  $('status-icon').style.display = (cls === 'ok' || cls === 'err') ? '' : 'none';
  $('load-progress').hidden = cls !== 'load';
  $('model-btn').classList.toggle('loading', cls === 'load');
  if (cls === 'load') $('model-name').textContent = tr('Préparation…');
  else if ($('model-name').textContent === tr('Préparation…')) $('model-name').textContent = cls === 'ok' && _cachedModelName || tr('Aucun modèle');
  // Animation à la place du texte : le réseau pendant un chargement, le thermomètre si le PC chauffe
  if (cls === 'load') showLive('memory', text);
  else if (_gpuTemp >= HOT_GPU) showLive('cool', tr`Ton PC chauffe (${_gpuTemp} °C)`);
  else showLive('', '');
  $('sft-tag').hidden = !isSft;
}

function updateEmptyState() { /* accueil : wordmark seul, rien à mettre à jour */ }

// ── ENVOI / STOP / RÉGÉNÉRATION ────────────────────────────────
function onSendOrStop() {
  if (isGenerating) { if (_abortCtrl) _abortCtrl.abort(); return; }
  send();
}

function useStarter(btn) {
  const input = $('input');
  input.value = btn.textContent.trim();
  autoResize(input); updateSendBtn(); input.focus();
  if (modelLoaded && !isGenerating) send();
}

async function send() {
  if (isGenerating) return;
  if (!modelLoaded) {
    if ($('input').value.trim()) showSnackbar(tr('Choisis d’abord un modèle, à gauche du bouton d’envoi.'));
    return;
  }
  const inputEl = $('input');
  const prompt  = inputEl.value.trim();
  if (!prompt) return;

  const att = _attachment ? { ..._attachment } : null;
  inputEl.value = '';
  autoResize(inputEl);
  clearAttachment();
  if (fxOn('send')) rippleSend($('send-btn'));
  flipDock(() => $('app').classList.add('has-chat'));
  currentConv.messages.push({ role: 'user', text: prompt, ts: Date.now(), ...(att ? { att } : {}) });
  addMessage('user', prompt, undefined, true, att);
  await _doGenerate(prompt);
}

async function regenerate() {
  if (isGenerating) return;
  const rows = $('messages').querySelectorAll('.msg-ai');
  if (!rows.length) return;
  const old = rows[rows.length - 1];
  // Court fondu puis seulement la nouvelle réponse : la vapeur passait par-dessus elle
  if (settings.fx.master && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    isGenerating = true;                              // pas de double clic pendant le fondu
    old.style.transition = 'opacity 180ms ease';
    old.style.opacity = '0';
    await new Promise(r => setTimeout(r, 180));
    isGenerating = false;
  }
  old.remove();
  if (currentConv.messages.at(-1)?.role === 'ai') currentConv.messages.pop();
  const lastUser = [...currentConv.messages].reverse().find(m => m.role === 'user');
  if (!lastUser) return;
  await _doGenerate(lastUser.text);
}

async function _doGenerate(prompt) {
  const temperature = parseFloat($('temp-s').value);
  const max_tokens  = parseInt($('len-s').value, 10);

  isGenerating = true;
  _userScrolledUp = false;
  _abortCtrl = new AbortController();
  $('messages').setAttribute('aria-busy', 'true');
  updateSendBtn();

  const row = addThinking();
  const body = row.querySelector('.msg-body');
  let aiText = '', tokenCount = 0, stopped = false, failed = null, started = false;
  const t0 = Date.now();
  const condense = window.WishState.condenser(body, () => fxOn('stream') && 320 / (settings.fx.speed / 60));

  try {
    const resp = await fetch('/api/chat', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ prompt, temperature, max_tokens }), signal: _abortCtrl.signal,
    });
    if (!resp.ok) throw new Error((await resp.json().catch(() => ({}))).error || tr`Erreur HTTP ${resp.status}`);

    const reader = resp.body.getReader();
    const tdec = new TextDecoder();
    let buf = '';
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += tdec.decode(value, { stream: true });
      const lines = buf.split('\n');
      buf = lines.pop();
      for (const line of lines) {
        if (!line.startsWith('data: ')) continue;
        let d;
        try { d = JSON.parse(line.slice(6)); } catch { continue; }
        if (d.error) throw new Error(d.error);
        if (d.token) {
          if (!started) { body.textContent = ''; started = true; }
          aiText += d.token; tokenCount++;
          body.innerHTML = withCaret(renderMarkdown(aiText)); row.dataset.raw = aiText;
          condense();
          if (!_userScrolledUp) scrollBottom(false);
        }
        if (d.done) break;
      }
    }
    if (!started) body.textContent = tr('(réponse vide)');
  } catch (e) {
    if (e.name === 'AbortError') {
      stopped = true;
      if (!aiText) body.textContent = tr('(génération interrompue)');
    } else {
      failed = e.message;
    }
  }

  if (aiText) { body.innerHTML = renderMarkdown(aiText); condense(); }   // retire le halo d'écriture
  const elapsed = Date.now() - t0;
  $('messages').removeAttribute('aria-busy');
  isGenerating = false; _abortCtrl = null;

  if (failed) {
    renderError(row, failed);
  } else {
    const meta = {
      ms: elapsed, tokens: tokenCount, model: _cachedModelName || '',
      tps: elapsed > 0 ? tokenCount / (elapsed / 1000) : 0, stopped,
    };
    attachActions(row, meta);
    currentConv.messages.push({ role: 'ai', text: aiText || '(interrompu)', ts: Date.now(), meta });
    await saveConv();
  }
  updateSendBtn();
}


// ── MARKDOWN (rendu sûr : tout est échappé avant mise en forme) ─
function mdEsc(s) {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}
function mdFormat(escaped) {
  return escaped
    .replace(/\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>')
    .replace(/\*\*([^*\n]+?)\*\*/g, '<strong>$1</strong>')
    .replace(/(^|[^*\w])\*([^*\n]+?)\*(?!\*)/g, '$1<em>$2</em>')
    .replace(/(^|[^_\w])_([^_\n]+?)_(?![_\w])/g, '$1<em>$2</em>')
    .replace(/~~([^~\n]+?)~~/g, '<del>$1</del>');
}
function mdInline(raw) {
  return raw.split(/(`[^`\n]+`)/g).map((p, i) =>
    i % 2 ? '<code>' + mdEsc(p.slice(1, -1)) + '</code>' : mdFormat(mdEsc(p))).join('');
}
function mdBlocks(src) {
  const lines = src.replace(/\r/g, '').split('\n');
  const out = [];
  let i = 0;
  const special = l => /^(```|#{1,3}\s|>|\s*[-*+]\s+|\s*\d+[.)]\s+|(-{3,}|\*{3,}|_{3,})\s*$)/.test(l);
  while (i < lines.length) {
    const l = lines[i];
    if (!l.trim()) { i++; continue; }
    let m;
    if ((m = l.match(/^```\s*([\w+#.-]*)/))) {
      const code = []; i++;
      while (i < lines.length && !/^```\s*$/.test(lines[i])) code.push(lines[i++]);
      i++;
      out.push(`<div class="md-code"><div class="md-code-head"><span class="md-lang">${mdEsc(m[1] || 'code')}</span><button class="md-copy" type="button" aria-label="${tr('Copier le code')}"><span class="icon ico ico-copy" aria-hidden="true"></span></button></div><pre><code>${mdEsc(code.join('\n'))}</code></pre></div>`);
    } else if ((m = l.match(/^(#{1,3})\s+(.*)$/))) {
      out.push('<h' + (m[1].length + 2) + ' class="md-h">' + mdInline(m[2]) + '</h' + (m[1].length + 2) + '>'); i++;
    } else if (/^(-{3,}|\*{3,}|_{3,})\s*$/.test(l)) {
      out.push('<div class="md-hr" role="separator"><i></i><i></i><i></i></div>'); i++;
    } else if (/^>/.test(l)) {
      const q = [];
      while (i < lines.length && /^>/.test(lines[i])) q.push(lines[i++].replace(/^>\s?/, ''));
      out.push('<blockquote>' + mdBlocks(q.join('\n')) + '</blockquote>');
    } else if (/^\s*[-*+]\s+/.test(l)) {
      const items = [];
      while (i < lines.length && /^\s*[-*+]\s+/.test(lines[i])) items.push('<li>' + mdInline(lines[i++].replace(/^\s*[-*+]\s+/, '')) + '</li>');
      out.push('<ul>' + items.join('') + '</ul>');
    } else if (/^\s*\d+[.)]\s+/.test(l)) {
      const items = [];
      while (i < lines.length && /^\s*\d+[.)]\s+/.test(lines[i])) items.push('<li>' + mdInline(lines[i++].replace(/^\s*\d+[.)]\s+/, '')) + '</li>');
      out.push('<ol>' + items.join('') + '</ol>');
    } else if (l.includes('|') && i + 1 < lines.length && /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)+\|?\s*$/.test(lines[i + 1])) {
      const cells = r => r.trim().replace(/^\||\|$/g, '').split('|').map(c => mdInline(c.trim()));
      const head = cells(l); i += 2;
      const rows = [];
      while (i < lines.length && lines[i].includes('|') && lines[i].trim()) rows.push(cells(lines[i++]));
      out.push('<div class="md-table"><table><thead><tr>' + head.map(c => '<th>' + c + '</th>').join('') + '</tr></thead><tbody>' +
        rows.map(r => '<tr>' + r.map(c => '<td>' + c + '</td>').join('') + '</tr>').join('') + '</tbody></table></div>');
    } else {
      const p = [];
      while (i < lines.length && lines[i].trim() && (p.length === 0 || !special(lines[i]))) p.push(lines[i++]);
      out.push('<p>' + p.map(mdInline).join('<br>') + '</p>');
    }
  }
  return out.join('');
}
function renderMarkdown(src) { return mdBlocks(src); }
// Halo lumineux à la fin du texte en cours d'écriture
function withCaret(html) {
  const c = '<span class="vap-caret" aria-hidden="true"></span>';
  return /<\/(p|li|h[345])>$/.test(html) ? html.replace(/<\/(p|li|h[345])>$/, c + '</$1>') : html + c;
}

// ── RENDU DES MESSAGES ─────────────────────────────────────────
function _btn(label, icon, onClick) {
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'icon-btn meta-btn';
  b.setAttribute('aria-label', label);
  b.title = label;
  b.innerHTML = '<span class="icon ico ico-' + icon.replace('i-', '') + '" aria-hidden="true"></span>';
  b.addEventListener('click', onClick);
  return b;
}

function techLabel(meta) {
  if (!meta) return '';
  const parts = [];
  if (meta.tps) parts.push(fmt1(meta.tps) + ' tokens/s');
  if (meta.tokens != null) parts.push(tr`${meta.tokens} tokens`);
  if (meta.model) parts.push(meta.model);
  if (meta.stopped) parts.push(tr('interrompu'));
  return parts.join(' · ');
}

function attachActions(row, meta, withRegen = true) {
  const actions = document.createElement('div');
  actions.className = 'msg-actions';
  actions.appendChild(_btn(tr('Copier la réponse'), 'i-copy', () => copyMessage(row)));
  if (withRegen) actions.appendChild(_btn(tr('Régénérer la réponse'), 'i-refresh', regenerate));
  const tech = document.createElement('span');
  tech.className = 'tech t-label-medium';
  tech.textContent = techLabel(meta);
  actions.appendChild(tech);
  row.appendChild(actions);
}


function rippleSend(btn) {
  btn.classList.remove('ripple'); void btn.offsetWidth; btn.classList.add('ripple');
}

function addMessage(role, text, meta, doScroll = true, att = null) {
  const row = document.createElement('div');
  row.className = 'msg ' + (role === 'ai' ? 'msg-ai' : 'msg-user') + (doScroll ? ' appear' : '');
  const body = document.createElement('div');
  body.className = 'msg-body t-body-large';
  if (role === 'ai') { body.innerHTML = renderMarkdown(text); row.dataset.raw = text; }
  else {
    if (att) body.appendChild(attCard(att, { big: true, still: !doScroll }));
    const t = document.createElement('div'); t.className = 'msg-text'; t.textContent = text;
    body.appendChild(t);
  }
  row.appendChild(body);
  if (role === 'ai') attachActions(row, meta);
  $('messages').appendChild(row);
  if (doScroll) scrollBottom(true);
  return row;
}

function addThinking() {
  const row = document.createElement('div');
  row.className = 'msg msg-ai appear';
  const body = document.createElement('div');
  body.className = 'msg-body t-body-large';
  body.appendChild(window.WishState.create('think'));
  row.appendChild(body);
  $('messages').appendChild(row);
  scrollBottom(true);
  return row;
}

function renderError(row, message) {
  row.textContent = '';
  const box = document.createElement('div');
  box.className = 'error-box lvl t-body-medium';
  box.setAttribute('role', 'alert');
  box.innerHTML = '<svg class="icon" aria-hidden="true"><use href="#i-error"/></svg><div><strong></strong><p></p><small></small></div>';
  const [what, todo] = explain(message);
  box.querySelector('strong').textContent = what;
  box.querySelector('p').textContent = tr`À faire : ${todo[0].toLowerCase()}${todo.slice(1)}`;
  box.querySelector('small').textContent = tr`Détail : ${tr(message)}`;
  const retry = document.createElement('button');
  retry.type = 'button';
  retry.className = 'btn-text';
  retry.innerHTML = `<span class="t-label-large">${tr('Réessayer')}</span>`;
  retry.addEventListener('click', () => regenerate());
  box.appendChild(retry);
  row.appendChild(box);
}

function copyMessage(row) {
  const text = (row.dataset.raw || row.querySelector('.msg-body')?.textContent || '').trim();
  if (!text) return;
  navigator.clipboard.writeText(text)
    .then(() => showSnackbar(tr('Réponse copiée')))
    .catch(() => showSnackbar(tr('Copie impossible : sélectionne le texte à la main')));
}

function clearMessages(showEmpty = true) {
  $('messages').textContent = '';
  if (showEmpty) {
    setGreeting();
    flipDock(() => $('app').classList.remove('has-chat'));
  }
}

// ── RECHERCHE PLEIN ÉCRAN : tout s'efface sauf le dégradé, la recherche flotte ──
let _srRaf = 0;
function openSearch() {
  const app = $('app');
  if (app.classList.contains('searching')) return;
  if (app.classList.contains('settings-open')) toggleSettings(false);
  closeNavModal();
  app.classList.add('searching');
  $('nav').inert = true; document.querySelector('.main').inert = true;
  $('search-ov').hidden = false;
  $('search-toggle').setAttribute('aria-expanded', 'true');
  $('sr-input').value = '';
  renderSearch();
  requestAnimationFrame(() => $('sr-input').focus());
  startSearchParticles();
}
function closeSearch() {
  const app = $('app');
  if (!app.classList.contains('searching')) return;
  app.classList.remove('searching');
  $('nav').inert = false; document.querySelector('.main').inert = false;
  $('search-ov').hidden = true;
  $('search-toggle').setAttribute('aria-expanded', 'false');
  cancelAnimationFrame(_srRaf);
  $('search-toggle').focus();
}

function srMark(text, q) {                    // texte avec la recherche mise en valeur (jamais de HTML brut)
  const frag = document.createDocumentFragment();
  const i = q ? text.toLowerCase().indexOf(q) : -1;
  if (i < 0) { frag.append(text); return frag; }
  const m = document.createElement('mark'); m.textContent = text.slice(i, i + q.length);
  frag.append(text.slice(0, i), m, text.slice(i + q.length));
  return frag;
}
function srExcerpt(text, q) {
  const flat = text.replace(/\s+/g, ' ').trim();
  const i = q ? flat.toLowerCase().indexOf(q) : -1;
  if (i < 0) return flat.length > 110 ? flat.slice(0, 110) + '…' : flat;
  const a = Math.max(0, i - 36);
  return (a ? '…' : '') + flat.slice(a, i + q.length + 70) + (flat.length > i + q.length + 70 ? '…' : '');
}

async function renderSearch() {
  const list = $('sr-list');
  const q = ($('sr-input').value || '').trim().toLowerCase();
  const all = (await dbGetAll()).sort((a, b) => new Date(b.updatedAt) - new Date(a.updatedAt));
  const found = [];
  for (const c of all) {
    const inTitle = (c.title || '').toLowerCase().includes(q);
    const hit = q ? (c.messages || []).find(m => (m.text || '').toLowerCase().includes(q)) : null;
    if (!q || inTitle || hit) found.push({ c, hit });
  }
  list.textContent = '';
  if (!found.length) {
    const p = document.createElement('p');
    p.className = 'sr-empty';
    p.textContent = q ? tr`Aucune discussion ne contient « ${$('sr-input').value.trim()} ».` : tr('Aucune discussion enregistrée pour le moment.');
    list.appendChild(p);
    return;
  }
  found.forEach(({ c, hit }, i) => {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'sr-item'; b.style.setProperty('--i', Math.min(i, 9));
    const t = document.createElement('span'); t.className = 'sr-title'; t.appendChild(srMark(titreDe(c), q));
    const firstText = hit ? hit.text : ((c.messages || [])[0] || {}).text || '';
    b.appendChild(t);
    if (firstText) {
      const s = document.createElement('span'); s.className = 'sr-snip'; s.appendChild(srMark(srExcerpt(firstText, q), q));
      b.appendChild(s);
    }
    const m = document.createElement('span'); m.className = 'sr-meta';
    const n = (c.messages || []).length;
    m.textContent = _dateBucket(c.updatedAt) + ' · ' + n + (n > 1 ? ' messages' : ' message');
    b.appendChild(m);
    b.addEventListener('click', () => { closeSearch(); switchConv(c.id); });
    list.appendChild(b);
  });
}

// Particules d'évaporation : montent doucement depuis la lueur du bas et s'effacent
function startSearchParticles() {
  cancelAnimationFrame(_srRaf);
  const cv = $('sr-fx'), ctx = cv.getContext('2d');
  if (!fxOn('srfx')) { ctx.clearRect(0, 0, cv.width, cv.height); return; }
  const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
  let W = 0, H = 0;
  const fit = () => {
    W = window.innerWidth; H = window.innerHeight;
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  fit();
  const make = seed => ({
    x: Math.random() * W, y: seed ? H * (0.15 + Math.random() * 0.85) : H * (0.7 + Math.random() * 0.35),
    vy: -(9 + Math.random() * 24), ph: Math.random() * 6.28, r: 0.8 + Math.random() * 2,
    life: seed ? Math.random() * 6 : 0, max: 5 + Math.random() * 5, c: Math.random() < 0.5 ? '216,228,255' : '90,150,255',
  });
  const parts = Array.from({ length: Math.round(70 * settings.fx.intensity / 100) }, () => make(true));
  let last = performance.now();
  const frame = now => {
    if ($('search-ov').hidden) return;
    _srRaf = requestAnimationFrame(frame);
    const dt = Math.min(0.05, (now - last) / 1000); last = now;
    if (document.hidden) return;
    if (W !== window.innerWidth || H !== window.innerHeight) fit();
    const sp = window.__vapSpeed || 1;
    ctx.clearRect(0, 0, W, H);
    ctx.globalCompositeOperation = 'lighter';
    for (let i = 0; i < parts.length; i++) {
      let p = parts[i];
      p.life += dt * sp;
      if (p.life >= p.max) { p = parts[i] = make(false); }
      const k = p.life / p.max;
      p.x += Math.sin(p.ph + p.life * 0.9) * 12 * dt * sp;
      p.y += p.vy * dt * sp;
      const a = Math.sin(Math.PI * k) * 0.8;
      ctx.fillStyle = 'rgba(' + p.c + ',' + a.toFixed(3) + ')';
      ctx.beginPath(); ctx.arc(p.x, p.y, p.r * (1 - 0.4 * k), 0, 6.283); ctx.fill();
    }
  };
  _srRaf = requestAnimationFrame(frame);
}

// ── MENU PIÈCE JOINTE ──────────────────────────────────────────
function toggleAttachMenu(forceOpen) {
  const ul = $('attach-menu'), btn = $('attach-btn');
  const open = forceOpen !== undefined ? forceOpen : (ul.hidden || ul.classList.contains('closing'));
  setMenuOpen(ul, open);
  btn.setAttribute('aria-expanded', String(open));
  if (open) { toggleModelMenu(false); ul.querySelector('.menu-item').focus(); }
}
function closeAttachMenu() { toggleAttachMenu(false); }

function pickFile(accept) {
  closeAttachMenu();
  $('attach-btn').focus();
  const input = $('file-input');
  input.accept = accept;
  input.value = '';
  input.click();
}

const KIND_LABEL = { image: tr('Image'), video: tr('Vidéo'), audio: tr('Audio'), file: tr('Fichier') };
function fileKind(f) {
  const t = f.type || '';
  return t.startsWith('image/') ? 'image' : t.startsWith('video/') ? 'video' : t.startsWith('audio/') ? 'audio' : 'file';
}
function fmtSize(b) {
  if (b < 1024) return tr`${b} o`;
  if (b < 1048576) return tr`${Math.round(b / 1024)} Ko`;
  return tr`${(b / 1048576).toLocaleString(LOCALE, { minimumFractionDigits: 1, maximumFractionDigits: 1 })} Mo`;
}
function fileExt(name) { const m = /\.([a-z0-9]{1,5})$/i.exec(name || ''); return m ? m[1].toUpperCase() : ''; }

// Miniature (image ou première image d'une vidéo), réduite pour rester légère en base
function makeThumb(file, kind) {
  return new Promise(resolve => {
    if (kind !== 'image' && kind !== 'video') return resolve(null);
    const url = URL.createObjectURL(file);
    const done = v => { URL.revokeObjectURL(url); resolve(v); };
    const timer = setTimeout(() => done(null), 3000);
    const draw = (src, w, h) => {
      clearTimeout(timer);
      if (!w || !h) return done(null);
      const s = Math.min(1, (kind === 'image' ? 520 : 240) / Math.max(w, h)), c = document.createElement('canvas');
      c.width = Math.max(1, Math.round(w * s)); c.height = Math.max(1, Math.round(h * s));
      c.getContext('2d').drawImage(src, 0, 0, c.width, c.height);
      try { done(c.toDataURL('image/jpeg', 0.78)); } catch { done(null); }
    };
    if (kind === 'image') {
      const im = new Image();
      im.onload = () => draw(im, im.naturalWidth, im.naturalHeight);
      im.onerror = () => { clearTimeout(timer); done(null); };
      im.src = url;
    } else {
      const v = document.createElement('video');
      v.muted = true; v.preload = 'auto'; v.playsInline = true;
      v.onloadeddata = () => { v.currentTime = Math.min(0.1, (v.duration || 1) / 2); };
      v.onseeked = () => draw(v, v.videoWidth, v.videoHeight);
      v.onerror = () => { clearTimeout(timer); done(null); };
      v.src = url;
    }
  });
}

// Carte de fichier : même présentation dans le composeur et dans la discussion
function attCard(att, opts = {}) {
  const kind = att.kind || 'file';
  if (kind === 'image' && att.thumb) {            // image : juste un aperçu, rien d'autre
    const ph = document.createElement('div');
    ph.className = 'att-photo' + (opts.big ? ' att-photo-msg' : '') + (opts.still ? ' att-still' : '');
    const im = document.createElement('img'); im.alt = att.name || tr('Image'); im.src = att.thumb; ph.appendChild(im);
    if (opts.removable) {
      const rm = document.createElement('button');
      rm.type = 'button'; rm.className = 'att-rm';
      rm.setAttribute('aria-label', tr`Retirer l’image ${att.name}`);
      rm.innerHTML = '<svg class="icon" aria-hidden="true"><use href="#i-close"/></svg>';
      ph.appendChild(rm);
    }
    return ph;
  }
  const cover = opts.big && att.thumb && (kind === 'image' || kind === 'video');
  const card = document.createElement('div');
  card.className = 'att-card att-' + kind + (cover ? ' att-cover' : ' att-row') + (opts.still ? ' att-still' : '');
  const thumb = document.createElement('div');
  thumb.className = 'att-thumb';
  if (att.thumb) { const im = document.createElement('img'); im.alt = ''; im.src = att.thumb; thumb.appendChild(im); }
  else if (kind === 'audio') {
    const bars = document.createElement('span'); bars.className = 'att-bars';
    bars.innerHTML = [6, 12, 8, 16, 10, 14, 7, 11].map(h => '<i style="--h:' + h + 'px"></i>').join('');
    thumb.appendChild(bars);
  } else { thumb.innerHTML = '<span class="icon ico ico-' + kind + '" aria-hidden="true"></span>'; }
  if (kind === 'video') thumb.insertAdjacentHTML('beforeend', '<span class="att-play" aria-hidden="true"></span>');
  const info = document.createElement('div');
  info.className = 'att-info';
  const name = document.createElement('span'); name.className = 'att-name'; name.textContent = att.name;
  const meta = document.createElement('span'); meta.className = 'att-meta';
  meta.textContent = [KIND_LABEL[kind], kind === 'file' ? fileExt(att.name) : '', att.size != null ? fmtSize(att.size) : ''].filter(Boolean).join(' · ');
  info.append(name, meta);
  card.append(thumb, info);
  if (opts.removable) {
    const rm = document.createElement('button');
    rm.type = 'button'; rm.className = 'att-rm';
    rm.setAttribute('aria-label', tr`Retirer le fichier ${att.name}`);
    rm.innerHTML = '<svg class="icon" aria-hidden="true"><use href="#i-close"/></svg>';
    card.appendChild(rm);
  }
  return card;
}

function renderAttachment(still = false) {
  const box = $('attachments');
  box.textContent = '';
  if (!_attachment) { $('attach-note').hidden = true; return; }
  const card = attCard(_attachment, { removable: true, still });
  card.querySelector('.att-rm').addEventListener('click', () => {
    if (settings.fx.master && window.Vaporize) { vaporOut(card); clearAttachment(); }
    else { card.classList.add('leaving'); setTimeout(clearAttachment, 170); }
    $('input').focus();
  });
  box.appendChild(card);
  $('attach-note').hidden = false;
}
function clearAttachment() { _attachment = null; renderAttachment(); }

// ── NAVIGATION (tiroir / rail / modal) & PANNEAU ───────────────
function updateScrim() {
  const app = $('app');
  const navModal = mqNarrow.matches && app.classList.contains('nav-modal-open');
  const setModal = !mqWide.matches && app.classList.contains('settings-open');
  $('scrim').classList.toggle('show', navModal || setModal);
}

function toggleNav() {
  const app = $('app');
  if (mqNarrow.matches) {
    app.classList.toggle('nav-modal-open');
    if (app.classList.contains('nav-modal-open')) $('new-btn').focus();
    else $('menu-btn').focus();
  } else {
    const collapsed = app.classList.toggle('nav-collapsed');
    $('nav-toggle').setAttribute('aria-expanded', String(!collapsed));
    $('nav-toggle').setAttribute('aria-label', collapsed ? tr('Développer le menu') : tr('Réduire le menu'));
  }
  updateScrim();
}
function closeNavModal() {
  $('app').classList.remove('nav-modal-open');
  updateScrim();
}

function toggleSettings(forceOpen) {
  const app = $('app');
  const open = forceOpen !== undefined ? forceOpen : !app.classList.contains('settings-open');
  app.classList.toggle('settings-open', open);
  $('settings').inert = !open;
  $('settings-btn').setAttribute('aria-expanded', String(open));
  if (open) { $('temp-s').focus(); } else $('settings-btn').focus();
  updateScrim();
}

function closeOverlays() {
  if ($('app').classList.contains('searching')) { closeSearch(); return; }
  let closed = false;
  if (!$('model-list').hidden) { toggleModelMenu(false); $('model-btn').focus(); closed = true; }
  if (!$('attach-menu').hidden) { closeAttachMenu(); $('attach-btn').focus(); closed = true; }
  if (!closed && $('app').classList.contains('settings-open')) { toggleSettings(false); closed = true; }
  if (!closed && $('app').classList.contains('nav-modal-open')) { closeNavModal(); $('menu-btn').focus(); closed = true; }
  if (!closed && isGenerating && _abortCtrl) _abortCtrl.abort();      // Échap arrête la génération
}

// ── SNACKBAR (retour bref, une action au plus) ─────────────────
let _snackTimer = null, _snackCb = null;
function showSnackbar(text, actionLabel, cb) {
  const bar = $('snackbar'), act = $('snack-action');
  $('snack-text').textContent = text;
  _snackCb = cb || null;
  if (actionLabel) { act.hidden = false; act.firstElementChild.textContent = actionLabel; }
  else act.hidden = true;
  bar.classList.toggle('err', /impossible|pas pu|erreur/i.test(text));
  bar.classList.add('show');
  clearTimeout(_snackTimer);
  _snackTimer = setTimeout(hideSnackbar, actionLabel ? 6000 : 4000);
}
function hideSnackbar() { $('snackbar').classList.remove('show'); _snackCb = null; }

// ── DÉFILEMENT & UTILITAIRES ───────────────────────────────────
function scrollBottom(force = false) {
  const wrap = $('chat-scroll');
  if (force) _userScrolledUp = false;
  wrap.scrollTop = wrap.scrollHeight;
  _updateScrollBtn();
}
function _updateScrollBtn() {
  const wrap = $('chat-scroll');
  const dist = wrap.scrollHeight - wrap.scrollTop - wrap.clientHeight;
  _userScrolledUp = dist > 60;
  $('scroll-down').hidden = !(_userScrolledUp && $('app').classList.contains('has-chat'));
}

function updateSendBtn() {
  const btn = $('send-btn');
  const hasText = Boolean($('input').value.trim());
  if (isGenerating) {
    btn.disabled = false;
    btn.classList.remove('lit');
    btn.classList.add('stopping');
    btn.setAttribute('aria-label', tr('Arrêter la génération'));
  } else {
    btn.disabled = !hasText;
    btn.classList.toggle('lit', hasText);
    btn.classList.remove('stopping');
    btn.setAttribute('aria-label', tr('Envoyer'));
  }
}

function onKey(e) {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(); }
}
function autoResize(el) {
  el.style.height = 'auto';
  el.style.height = Math.min(el.scrollHeight, 168) + 'px';
}
async function apiFetch(url, opts = {}) {
  const r = await fetch(url, { headers: { 'Content-Type': 'application/json' }, ...opts });
  return r.json();
}
function setGreeting() { /* plus de message de bienvenue */ }

// ── LIAISONS D'ÉVÉNEMENTS ──────────────────────────────────────
function bindEvents() {
  $('fx-demo-think').appendChild(window.WishState.create('think'));
  $('nav-toggle').addEventListener('click', toggleNav);
  $('menu-btn').addEventListener('click', toggleNav);
  $('new-btn').addEventListener('click', newConv);
  $('scrim').addEventListener('click', () => {
    if ($('app').classList.contains('settings-open') && !mqWide.matches) toggleSettings(false);
    closeNavModal();
  });

  $('model-btn').addEventListener('click', () => toggleModelMenu());
  $('model-list').addEventListener('keydown', e => {
    const opts = [...$('model-list').querySelectorAll('[role="option"]')];
    const i = opts.indexOf(document.activeElement);
    if (e.key === 'ArrowDown') { e.preventDefault(); opts[(i + 1) % opts.length]?.focus(); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); opts[(i - 1 + opts.length) % opts.length]?.focus(); }
    else if (e.key === 'Home') { e.preventDefault(); opts[0]?.focus(); }
    else if (e.key === 'End') { e.preventDefault(); opts.at(-1)?.focus(); }
    else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); document.activeElement?.click(); }
  });

  $('attach-btn').addEventListener('click', () => toggleAttachMenu());
  $('attach-menu').addEventListener('keydown', e => {
    const items = [...$('attach-menu').querySelectorAll('.menu-item')];
    const i = items.indexOf(document.activeElement);
    if (e.key === 'ArrowDown') { e.preventDefault(); items[(i + 1) % items.length].focus(); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); items[(i - 1 + items.length) % items.length].focus(); }
  });
  document.querySelectorAll('[data-attach]').forEach(b => b.addEventListener('click', () => pickFile(b.dataset.attach)));
  $('file-input').addEventListener('change', e => {
    const f = e.target.files && e.target.files[0];
    if (!f) return;
    const kind = fileKind(f);
    _attachment = { name: f.name, size: f.size, kind, thumb: null };
    renderAttachment();
    makeThumb(f, kind).then(th => {
      if (th && _attachment && _attachment.name === f.name) { _attachment.thumb = th; renderAttachment(true); }
    });
  });

  $('search-toggle').addEventListener('click', openSearch);
  $('sr-close').addEventListener('click', closeSearch);
  $('search-ov').addEventListener('click', e => { if (e.target === $('search-ov') || e.target === $('sr-fx')) closeSearch(); });
  $('sr-input').addEventListener('input', renderSearch);
  $('sr-input').addEventListener('keydown', e => {
    const items = [...$('sr-list').querySelectorAll('.sr-item')];
    if (e.key === 'ArrowDown') { e.preventDefault(); items[0]?.focus(); }
    else if (e.key === 'Enter') { e.preventDefault(); items[0]?.click(); }
  });
  $('sr-list').addEventListener('keydown', e => {
    const items = [...$('sr-list').querySelectorAll('.sr-item')], i = items.indexOf(document.activeElement);
    if (e.key === 'ArrowDown') { e.preventDefault(); items[Math.min(i + 1, items.length - 1)]?.focus(); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); if (i <= 0) $('sr-input').focus(); else items[i - 1].focus(); }
  });

  $('input').addEventListener('keydown', onKey);
  $('input').addEventListener('input', e => { autoResize(e.target); updateSendBtn(); });
  $('send-btn').addEventListener('click', onSendOrStop);
  $('messages').addEventListener('click', e => {
    const b = e.target.closest('.md-copy');
    if (!b) return;
    const code = b.closest('.md-code').querySelector('code').textContent;
    navigator.clipboard.writeText(code).then(() => showSnackbar(tr('Code copié')), () => showSnackbar(tr('Copie impossible')));
  });
  $('scroll-down').addEventListener('click', () => scrollBottom(true));
  $('chat-scroll').addEventListener('scroll', _updateScrollBtn, { passive: true });

  $('settings-btn').addEventListener('click', () => toggleSettings());
  $('settings-close').addEventListener('click', () => toggleSettings(false));

  $('temp-s').addEventListener('input', e => {
    settings.temp = parseFloat(e.target.value);
    $('tv').textContent = fmt1(settings.temp);
    paintSlider(e.target); saveSettings();
  });
  $('len-s').addEventListener('input', e => {
    settings.len = parseInt(e.target.value, 10);
    $('lv').textContent = settings.len;
    paintSlider(e.target); saveSettings();
  });
  $('tech-sw').addEventListener('change', e => { settings.tech = e.target.checked; applySettingsToUI(); saveSettings(); });
  $('reset-settings').addEventListener('click', () => {
    settings = { ...DEFAULTS, fx: settings.fx };
    applySettingsToUI(); saveSettings();
    showSnackbar(tr('Valeurs par défaut rétablies'));
  });


  // Onglets Réglages / Effets
  const tabs = [$('tab-set'), $('tab-fx')];
  const selectTab = t => {
    tabs.forEach(b => { const on = b === t; b.setAttribute('aria-selected', String(on)); b.tabIndex = on ? 0 : -1; });
    $('pane-set').hidden = t !== tabs[0]; $('pane-fx').hidden = t !== tabs[1];
  };
  tabs.forEach(b => {
    b.addEventListener('click', () => selectTab(b));
    b.addEventListener('keydown', e => {
      if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { const n = tabs[(tabs.indexOf(b) + 1) % 2]; selectTab(n); n.focus(); }
    });
  });
  document.querySelectorAll('[data-fx]').forEach(el => el.addEventListener('change', () => { settings.fx[el.dataset.fx] = el.checked; applyFx(); saveSettings(); }));
  document.querySelectorAll('[data-del]').forEach(b => b.addEventListener('click', () => { settings.fx.del = b.dataset.del; applyFx(); saveSettings(); }));
  $('fx-int').addEventListener('input', e => { settings.fx.intensity = +e.target.value; applyFx(); saveSettings(); });
  $('fx-spd').addEventListener('input', e => { settings.fx.speed = +e.target.value; applyFx(); saveSettings(); });
  $('fx-reset').addEventListener('click', () => { settings.fx = { ...FX_DEFAULTS }; applyFx(); saveSettings(); showSnackbar(tr('Effets rétablis')); });
  $('fx-demo-send').addEventListener('click', () => rippleSend($('fx-demo-send')));
  const demoCap = async (fn, btn) => {
    const cap = $('fx-demo-cap'), bs = [$('fx-demo-in'), $('fx-demo-out')];
    bs.forEach(b => { b.disabled = true; });
    await fn(cap);
    cap.style.visibility = ''; cap.style.opacity = ''; cap.style.transition = '';
    bs.forEach(b => { b.disabled = false; });
  };
  $('fx-demo-in').addEventListener('click', () => demoCap(el => { el.style.visibility = 'hidden'; el.style.visibility = ''; return window.Vaporize ? window.Vaporize.appear(el) : Promise.resolve(); }));
  $('fx-demo-out').addEventListener('click', () => demoCap(el => window.Vaporize ? window.Vaporize.run(el) : Promise.resolve()));

  $('snack-action').addEventListener('click', () => {
    const cb = _snackCb; hideSnackbar();
    if (cb) cb();
  });
  $('snackbar').addEventListener('mouseenter', () => clearTimeout(_snackTimer));
  $('snackbar').addEventListener('mouseleave', () => { _snackTimer = setTimeout(hideSnackbar, 3000); });

  document.addEventListener('click', e => {
    if (!e.target.closest('.menu-anchor')) {
      if (!$('model-list').hidden) toggleModelMenu(false);
      if (!$('attach-menu').hidden) closeAttachMenu();
    }
  });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') closeOverlays(); });

  const onResize = () => {
    if (!mqNarrow.matches) closeNavModal();
    if (mqWide.matches) $('scrim').classList.remove('show'); else updateScrim();
  };
  mqNarrow.addEventListener('change', onResize);
  mqWide.addEventListener('change', onResize);
}

// ── INIT ───────────────────────────────────────────────────────
async function init() {
  loadSettings();
  if (!mqNarrow.matches) { $('nav-toggle').setAttribute('aria-expanded', 'false'); $('nav-toggle').setAttribute('aria-label', tr('Développer le menu')); }
  applySettingsToUI();
  bindEvents();
  await initDB();
  newConv();
  await renderConvList();
  await refreshModels();
  updateEmptyState();
  checkStatus();
  setInterval(checkStatus, 2000);
  // Sur téléphone, le champ est étroit : une invite courte tient sur une ligne
  const narrow = matchMedia('(max-width: 480px)');
  const fitHint = () => { $('input').placeholder = narrow.matches ? tr('Message…') : tr('Pose-moi une question…'); };
  fitHint(); narrow.addEventListener('change', fitHint);
}

init();
