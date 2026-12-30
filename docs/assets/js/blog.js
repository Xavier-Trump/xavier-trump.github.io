const root = document.documentElement;
const prefersDark = window.matchMedia('(prefers-color-scheme: dark)');
let chosenTheme;
try {
  chosenTheme = localStorage.getItem('blog-theme');
} catch {
  // Private browsing may restrict local storage.
}

function applyTheme() {
  root.dataset.theme = chosenTheme || (prefersDark.matches ? 'dark' : 'light');
  document.querySelector('#theme')?.setAttribute('aria-pressed', root.dataset.theme === 'dark');
}

applyTheme();
prefersDark.addEventListener('change', applyTheme);

document.addEventListener('DOMContentLoaded', () => {
  const toggle = document.querySelector('#theme');
  toggle.hidden = false;
  applyTheme();
  toggle.addEventListener('click', () => {
    chosenTheme = root.dataset.theme === 'dark' ? 'light' : 'dark';
    applyTheme();
    try {
      localStorage.setItem('blog-theme', chosenTheme);
    } catch {
      // The current page still uses the chosen theme.
    }
  });

  const filters = document.querySelector('.filters');
  if (!filters) return;

  const posts = [...document.querySelectorAll('.post')];
  const emptyPosts = document.querySelector('#empty-posts');
  let topics = new Map();
  try {
    const entries = JSON.parse(filters.dataset?.topics || '[]');
    if (Array.isArray(entries)) {
      for (const entry of entries) {
        if (Array.isArray(entry) && typeof entry[0] === 'string' && typeof entry[1] === 'string') {
          topics.set(entry[0], entry[1]);
        }
      }
    }
  } catch {
    topics = new Map();
  }
  if (!topics.size) topics = new Map([['notes', '笔记'], ['life', '生活趣事']]);
  const columnsLink = filters.querySelector('.filter-link');
  const language = document.getElementById?.('language');
  const buttons = [];
  let active = '';

  function showPosts(key) {
    const topic = topics.get(key);
    let visibleCount = 0;
    for (const post of posts) {
      const matches = !key || post.dataset.category === topic;
      post.hidden = !matches;
      if (matches) visibleCount += 1;
    }
    if (emptyPosts) emptyPosts.hidden = visibleCount > 0;
    if (language) language.search = key ? '?category=' + encodeURIComponent(key) : '';
  }

  function setSelected(key) {
    active = key;
    for (const button of buttons) {
      button.setAttribute('aria-pressed', String(button.dataset.category === key));
    }
    showPosts(key);
  }

  function readCategory() {
    const requested = new URLSearchParams(window.location.search).get('category') || '';
    return topics.has(requested) ? requested : '';
  }

  function writeUrl(mode) {
    const url = new URL(window.location.href);
    if (active) url.searchParams.set('category', active);
    else url.searchParams.delete('category');
    if (url.href === window.location.href) return;
    try {
      history[mode + 'State'](history.state, '', url);
    } catch {
      // Local file previews may restrict updates to the current URL.
    }
  }

  for (const [key, topic] of topics) {
    const filter = document.createElement('button');
    filter.type = 'button';
    filter.textContent = topic;
    filter.dataset.category = key;
    filter.setAttribute('aria-pressed', 'false');
    filter.addEventListener('click', () => {
      setSelected(active === key ? '' : key);
      writeUrl('push');
    });
    buttons.push(filter);
    filters.insertBefore(filter, columnsLink);
  }

  const requested = new URLSearchParams(window.location.search).get('category') || '';
  const selected = topics.has(requested) ? requested : '';
  setSelected(selected);
  if (requested && !selected) writeUrl('replace');
  window.addEventListener('popstate', () => setSelected(readCategory()));
});
