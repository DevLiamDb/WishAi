// Bouton « Copier » sur les blocs de code. Le site n'enregistre rien et ne contacte personne.
for (const bloc of document.querySelectorAll('pre:not(.texte)')) {
  const bouton = document.createElement('button');
  bouton.type = 'button';
  bouton.className = 'copier';
  bouton.textContent = document.body.dataset.copy;
  bouton.addEventListener('click', async () => {
    await navigator.clipboard.writeText(bloc.querySelector('code').textContent.trimEnd());
    bouton.textContent = document.body.dataset.copied;
    bouton.classList.add('fait');
    setTimeout(() => { bouton.textContent = document.body.dataset.copy; bouton.classList.remove('fait'); }, 1500);
  });
  bloc.append(bouton);
}

// L'année du pied de page suit l'horloge du visiteur ; sans JavaScript, c'est celle de la construction.
for (const annee of document.querySelectorAll('.annee')) annee.textContent = new Date().getFullYear();

// Recherche dans une longue page : Datasets et Nouveautés.
(() => {
  const champ = document.querySelector('[data-filtre]');
  if (!champ) return;
  const vide = document.createElement('p');
  vide.className = 'vide-filtre';
  vide.textContent = champ.dataset.vide || '';
  vide.hidden = true;
  champ.closest('.outils').after(vide);

  champ.addEventListener('input', () => {
    const q = champ.value.trim().toLowerCase();
    const parties = [...document.querySelectorAll('.suivi > .partie')];
    let visibles = 0;
    if (parties.length) {
      for (const sec of parties) {
        const titre = sec.querySelector(':scope > h2');
        const titreOk = !!(titre && titre.textContent.toLowerCase().includes(q));
        const items = [...sec.querySelectorAll('li, tbody tr')];
        if (!q) {
          sec.hidden = false;
          for (const el of sec.querySelectorAll('[hidden]')) el.hidden = false;
          visibles++;
          continue;
        }
        if (items.length) {
          let matchItem = 0;
          // Découpe par h3 pour gérer aussi les sous-groupes <p><strong>...</strong></p> + <ul>
          const h3s = [...sec.querySelectorAll('h3')];
          if (h3s.length) {
            for (const h3 of h3s) {
              const h3Ok = titreOk || h3.textContent.toLowerCase().includes(q);
              const bloc = [];
              for (let n = h3.nextElementSibling; n && n.tagName !== 'H3'; n = n.nextElementSibling) bloc.push(n);
              let blocVis = 0;
              for (let i = 0; i < bloc.length; i++) {
                const el = bloc[i];
                const subItems = [...el.querySelectorAll('li, tbody tr')];
                if (subItems.length) {
                  let sVis = 0;
                  for (const it of subItems) {
                    const show = h3Ok || it.textContent.toLowerCase().includes(q);
                    it.hidden = !show;
                    if (show) sVis++;
                  }
                  el.hidden = sVis === 0;
                  blocVis += sVis;
                } else {
                  const next = bloc[i + 1];
                  if (next && (next.tagName === 'UL' || next.tagName === 'OL')) {
                    const nextItems = [...next.querySelectorAll('li')];
                    const subOk = h3Ok || el.textContent.toLowerCase().includes(q) || nextItems.some((it) => it.textContent.toLowerCase().includes(q));
                    el.hidden = !subOk;
                    if (el.textContent.toLowerCase().includes(q)) {
                      for (const it of nextItems) it.hidden = false;
                      next.hidden = false;
                      blocVis += nextItems.length;
                      i++;
                    }
                  } else {
                    const show = h3Ok || el.textContent.toLowerCase().includes(q);
                    el.hidden = !show;
                    if (show) blocVis++;
                  }
                }
              }
              h3.hidden = blocVis === 0;
              matchItem += blocVis;
            }
          } else {
            for (const it of items) {
              const show = titreOk || it.textContent.toLowerCase().includes(q);
              it.hidden = !show;
              if (show) matchItem++;
            }
          }
          sec.hidden = matchItem === 0;
          if (matchItem > 0) visibles++;
        } else {
          const ok = titreOk || sec.textContent.toLowerCase().includes(q);
          sec.hidden = !ok;
          if (ok) visibles++;
        }
      }
      for (const a of document.querySelectorAll('.sommaire a[href^="#"]')) {
        const cible = document.getElementById(a.getAttribute('href').slice(1));
        const sec = cible && cible.closest('.partie');
        a.hidden = !!(q && sec && sec.hidden);
      }
      vide.hidden = !q || visibles > 0;
      return;
    }
    for (const titre of document.querySelectorAll('.doc h2')) {
      const bloc = [titre];
      for (let n = titre.nextElementSibling; n && n.tagName !== 'H2'; n = n.nextElementSibling) bloc.push(n);
      const section = bloc.map((el) => el.textContent).join(' ').toLowerCase();
      const ok = !q || section.includes(q);
      for (const el of bloc) {
        el.hidden = !ok;
        if (!ok || !q) {
          for (const item of el.querySelectorAll('li, tr')) item.hidden = false;
          continue;
        }
        for (const item of el.querySelectorAll('li, tbody tr')) {
          item.hidden = !item.textContent.toLowerCase().includes(q) && !titre.textContent.toLowerCase().includes(q);
        }
      }
    }
  });
})();

// ── La barre : une lueur glisse sous le lien visé, et la lumière fait le tour de la barre pendant la lecture ──
(() => {
  document.documentElement.classList.add('js');
  const barre = document.querySelector('.barre'), nav = barre.querySelector('nav'), bouton = barre.querySelector('.ouvre');
  const telecharger = barre.querySelector('.btn'), sous = nav.querySelector('.sous'), calme = matchMedia('(prefers-reduced-motion: reduce)').matches;

  // La lueur, comme sur l'onglet choisi dans l'application
  const lueur = nav.appendChild(document.createElement('span'));
  lueur.className = 'glisse';
  const actuel = nav.querySelector('.lien[aria-current]');
  const viser = (a) => {
    if (!a) { lueur.classList.remove('la'); return; }
    if (!lueur.classList.contains('la')) { lueur.style.transition = 'opacity 200ms'; requestAnimationFrame(() => requestAnimationFrame(() => { lueur.style.transition = ''; })); }
    const n = nav.getBoundingClientRect(), r = a.getBoundingClientRect();
    lueur.style.width = `${r.width}px`; lueur.style.translate = `${r.left - n.left}px 0`;
    lueur.classList.add('la');
  };
  for (const a of nav.querySelectorAll('.lien')) for (const e of ['pointerenter', 'focus']) a.addEventListener(e, () => viser(a));
  nav.addEventListener('pointerleave', () => viser(actuel));
  nav.addEventListener('focusout', (e) => { if (!nav.contains(e.relatedTarget)) viser(actuel); });

  // Le curseur de langue glisse avant d'ouvrir l'autre page. Un clic pour un nouvel onglet garde son effet normal.
  for (const a of barre.querySelectorAll('.langue')) a.addEventListener('click', (e) => {
    if (calme || e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    a.classList.add('part');
    setTimeout(() => { location.href = a.href; }, 260);
  });
  addEventListener('pageshow', () => barre.querySelectorAll('.part').forEach((a) => a.classList.remove('part')));   // retour en arrière

  // Le menu des téléphones, et le panneau des guides : Échap ou un clic à côté les ferme
  const menu = (o) => { barre.classList.toggle('ouverte', o); bouton.setAttribute('aria-expanded', o); };
  bouton.addEventListener('click', (e) => {
    menu(!barre.classList.contains('ouverte'));
    // Ouvert au clavier : le menu précède son bouton, on y porte le focus
    if (!e.detail && barre.classList.contains('ouverte')) setTimeout(() => nav.querySelector('a').focus(), 220);
  });
  document.addEventListener('pointerdown', (e) => { if (!barre.contains(e.target)) menu(false); });
  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape') return;
    if (barre.classList.contains('ouverte')) { menu(false); bouton.focus(); }
    sous.classList.add('ferme');
  });
  for (const e of ['pointerleave', 'focusout']) sous.addEventListener(e, () => sous.classList.remove('ferme'));

  // Deux traits partent du logo, l'un par le haut, l'autre par le bas, et se rejoignent sur « Télécharger » en fin de page
  const cree = (nom, a, parent) => {
    const e = document.createElementNS('http://www.w3.org/2000/svg', nom);
    for (const k in a) e.setAttribute(k, a[k]);
    return parent.appendChild(e);
  };
  const svg = cree('svg', { class: 'contour', 'aria-hidden': 'true' }, barre);
  const halo = cree('radialGradient', { id: 'eclat' }, cree('defs', {}, svg));
  for (const [o, c, a] of [[0, '#fff', 1], [.12, '#cfe0ff', .9], [.35, '#6fa8ff', .45], [1, '#4c8dff', 0]]) cree('stop', { offset: o, 'stop-color': c, 'stop-opacity': a }, halo);
  const traits = [0, 1].map(() => ({
    couches: [[7, .1], [4, .18], [1.5, 1]].map(([l, o]) => cree('path', { 'stroke-width': l, 'stroke-opacity': o }, svg)),
    pointe: cree('circle', { r: 15, fill: 'url(#eclat)', stroke: 'none' }, svg),
  }));
  let long = 0, course = 0, courant = -1, demande = 0;
  function mesurer() {
    const l = barre.offsetWidth, h = barre.offsetHeight, r = h / 2;
    svg.setAttribute('viewBox', `0 0 ${l} ${h}`);
    traits.forEach((t, i) => {
      const y = i ? h - .5 : .5, d = `M.5 ${r}A${r - .5} ${r - .5} 0 0 ${i ? 0 : 1} ${r} ${y}H${l - r}A${r - .5} ${r - .5} 0 0 ${i ? 0 : 1} ${l - .5} ${r}`;
      t.couches.forEach((c) => c.setAttribute('d', d));
      long = t.couches[0].getTotalLength();
    });
    course = document.documentElement.scrollHeight - innerHeight;
    if (courant < 0) courant = course > 0 ? scrollY / course : 0;
    viser(actuel); demander();
  }
  function dessiner() {
    demande = 0;
    if (!long) return;                                         // un défilement avant la première mesure
    const cible = course > 40 ? Math.min(1, Math.max(0, scrollY / course)) : 0;
    courant = calme || Math.abs(cible - courant) < .0005 ? cible : courant + (cible - courant) * .16;
    const s = courant * long;
    for (const t of traits) {
      for (const c of t.couches) c.style.strokeDasharray = `${s} ${long + 20}`;
      const p = t.couches[0].getPointAtLength(s);
      t.pointe.setAttribute('cx', p.x); t.pointe.setAttribute('cy', p.y);
    }
    svg.style.opacity = Math.min(1, courant * 60);
    telecharger.classList.toggle('arrive', courant > .985);
    if (courant !== cible) demander();
  }
  const demander = () => { if (!demande) demande = requestAnimationFrame(dessiner); };
  addEventListener('scroll', demander, { passive: true });
  new ResizeObserver(mesurer).observe(barre);
  new ResizeObserver(mesurer).observe(document.body);
  document.fonts.ready.then(mesurer);
})();
