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

  const posts = document.querySelectorAll('.post');
  const emptyPosts = document.querySelector('#empty-posts');
  const all = filters.dataset?.all || '全部';
  const categories = filters.dataset?.topics;
  const topics = new Map(categories ? JSON.parse(categories) : [['notes', '笔记'], ['life', '生活趣事']]);
  const defaults = new Set(topics.values());
  for (const post of posts) {
    const label = post.querySelector('.topic').textContent;
    if (!defaults.has(label)) topics.set('custom-' + label, label);
  }
  const language = document.getElementById?.('language');

  function showPosts(key) {
    const topic = topics.get(key);
    let visibleCount = 0;
    for (const post of posts) {
      const matches = !topic || post.querySelector('.topic').textContent === topic;
      post.hidden = !matches;
      if (matches) visibleCount += 1;
    }
    if (emptyPosts) emptyPosts.hidden = visibleCount > 0;
    if (language) language.search = topic ? '?category=' + encodeURIComponent(key) : '';
  }

  const requested = window.location?.search ? new URLSearchParams(window.location.search).get('category') : '';
  const selected = topics.has(requested) ? requested : '';
  for (const [key, topic] of [['', all], ...topics]) {
    const filter = document.createElement('button');
    filter.textContent = topic;
    filter.setAttribute('aria-pressed', key === selected);
    filter.addEventListener('click', () => {
      for (const button of filters.children) {
        button.setAttribute('aria-pressed', button === filter);
      }
      showPosts(key);
      if (window.location?.search) {
        const url = new URL(window.location.href);
        if (url.searchParams.has('category')) {
          if (key) url.searchParams.set('category', key);
          else url.searchParams.delete('category');
          try {
            history.replaceState(history.state, '', url);
          } catch {
            // Local file previews may restrict updates to the current URL.
          }
        }
      }
    });
    filters.append(filter);
  }
  showPosts(selected);
});
