// Follow the system's light or dark setting.
(function () {
  const dark = matchMedia('(prefers-color-scheme: dark)');
  const set = () => { document.documentElement.dataset.theme = dark.matches ? 'dark' : 'light'; };
  set(); dark.addEventListener('change', set);
})();
