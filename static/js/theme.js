// A5 Services dark mode toggle — reads/writes localStorage('theme')
// Falls back to the user's OS preference when no explicit choice has been stored.
(function () {
  const prefersDark = window.matchMedia('(prefers-color-scheme: dark)');

  function resolveTheme() {
    return localStorage.getItem('theme') || (prefersDark.matches ? 'dark' : 'light');
  }

  const btn = document.getElementById('theme-toggle');

  function applyTheme(theme) {
    if (theme === 'dark') {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
    if (!btn) return;
    const sun = btn.querySelector('.icon-sun');
    const moon = btn.querySelector('.icon-moon');
    if (sun) sun.style.display = theme === 'dark' ? 'block' : 'none';
    if (moon) moon.style.display = theme === 'dark' ? 'none' : 'block';
  }

  if (btn) {
    btn.addEventListener('click', function () {
      const next = resolveTheme() === 'dark' ? 'light' : 'dark';
      localStorage.setItem('theme', next);
      applyTheme(next);
    });
  }

  // Respond to OS theme changes when the user has not pinned a preference.
  prefersDark.addEventListener('change', function (e) {
    if (!localStorage.getItem('theme')) {
      applyTheme(e.matches ? 'dark' : 'light');
    }
  });

  applyTheme(resolveTheme());
})();
