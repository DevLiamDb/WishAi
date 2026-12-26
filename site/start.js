// Chargé avant l'affichage : l'accueil démarre directement dans son état animé, sans montrer d'abord la version fixe.
(() => {
  const c = document.documentElement.classList;
  c.add('js');
  if (matchMedia('(prefers-reduced-motion: reduce)').matches || !window.WebGLRenderingContext) return;
  c.add('anime');
  // Si l'animation n'a pas pu démarrer, la page fixe prend le relais : rien ne reste caché.
  addEventListener('load', () => setTimeout(() => { if (!c.contains('pret')) c.replace('anime', 'fixe'); }, 4000));
})();
