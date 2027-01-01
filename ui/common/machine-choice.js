/* Où entraîner : ce PC ou une machine enregistrée. Une machine choisie qui disparaît reste choisie :
   jamais de repli silencieux sur ce PC. */
window.ChoixMachine = ({ ligne, liste, actif, change }) => {
  const { el, api } = Wish;
  let distantes = [], affichees = '';
  const choisie = () => (liste.value ? distantes.find(m => m.cible === liste.value) || { cible: liste.value, absente: true } : null);
  liste.onchange = () => change(choisie());
  (async function chercher() {
    if (!actif()) return;
    try {
      distantes = (await api('/api/app/machines')).machines.filter(m => m.pilotable);
      const avant = liste.value, cibles = distantes.map(m => m.cible);
      if (avant && !cibles.includes(avant)) cibles.push(avant);
      if (affichees !== cibles.join()) {
        affichees = cibles.join();
        liste.replaceChildren(el('option', { value: '', textContent: tr('Ce PC') }), ...cibles.map(c => el('option', { value: c, textContent: c })));
        liste.value = avant;
      }
      ligne.hidden = !cibles.length;
      if (liste.value) change(choisie(), true);
    } catch { /* la liste reste comme elle est */ }
    setTimeout(chercher, 5000);
  })();
  return choisie;
};
