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

  const homeLink = document.querySelector('nav a[href="index.html"]');
  const postsLink = document.querySelector('nav a[href="index.html#posts"]');
  function updateNavigation() {
    const atPosts = window.location.hash === '#posts';
    homeLink.setAttribute('aria-current', atPosts ? 'false' : 'page');
    postsLink.setAttribute('aria-current', atPosts ? 'location' : 'false');
  }
  updateNavigation();
  window.addEventListener('hashchange', updateNavigation);

  const posts = document.querySelectorAll('.post');
  const emptyPosts = document.querySelector('#empty-posts');
  const topics = new Set(['全部', '笔记', '生活趣事']);
  for (const post of posts) {
    topics.add(post.querySelector('.topic').textContent);
  }

  function showPosts(topic) {
    let visibleCount = 0;
    for (const post of posts) {
      const matches = topic === '全部' || post.querySelector('.topic').textContent === topic;
      post.hidden = !matches;
      if (matches) visibleCount += 1;
    }
    if (emptyPosts) emptyPosts.hidden = visibleCount > 0;
  }

  for (const topic of topics) {
    const filter = document.createElement('button');
    filter.textContent = topic;
    filter.setAttribute('aria-pressed', topic === '全部');
    filter.addEventListener('click', () => {
      for (const button of filters.children) {
        button.setAttribute('aria-pressed', button === filter);
      }
      showPosts(topic);
    });
    filters.append(filter);
  }
  showPosts('全部');
});
