(async () => {
  'use strict';
  const READ_DELAY_MS = 10_000;
  const panel = document.querySelector('.engagement');
  if (!panel) return;
  const { api, post } = panel.dataset;
  const button = panel.querySelector('button');
  const status = panel.querySelector('[role="status"]');
  const numbers = new Intl.NumberFormat(document.documentElement.lang);

  async function visitorForPost() {
    const key = 'blog-visitor:' + post;
    function getOrCreate() {
      const saved = localStorage.getItem(key);
      if (saved) return saved;
      const id = crypto.randomUUID();
      localStorage.setItem(key, id);
      return id;
    }
    try {
      // Two tabs can open the same article for the first time together.
      return navigator.locks ? await navigator.locks.request(key, getOrCreate) : getOrCreate();
    } catch {
      return null;
    }
  }

  const visitor = await visitorForPost();
  button.disabled = !visitor;
  let recorded = false;
  let timer;
  let pending = Promise.resolve();

  function render(stats) {
    panel.querySelector('[data-views]').textContent = numbers.format(stats.views);
    panel.querySelector('[data-likes]').textContent = numbers.format(stats.likes);
    button.querySelector('[data-label]').textContent = stats.liked ? button.dataset.liked : button.dataset.like;
    button.setAttribute('aria-pressed', String(stats.liked));
    panel.hidden = false;
  }

  // Apply responses in order so a view update cannot overwrite a later like.
  function sync(action, liked) {
    pending = pending.then(async () => {
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 5000);
      try {
        const response = await fetch(api, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ post, visitor, action, liked }),
          signal: controller.signal
        });
        if (!response.ok) throw new Error('Stats unavailable');
        render(await response.json());
        if (action === 'read') recorded = true;
        status.textContent = '';
      } catch {
        if (action === 'like') status.textContent = status.dataset.error;
      } finally {
        clearTimeout(timeout);
      }
    });
    return pending;
  }

  button.addEventListener('click', async () => {
    if (!visitor || button.hasAttribute('aria-busy')) return;
    button.setAttribute('aria-busy', 'true');
    await sync('like', button.getAttribute('aria-pressed') !== 'true');
    button.removeAttribute('aria-busy');
  });

  function onVisibility() {
    clearTimeout(timer);
    if (document.visibilityState !== 'visible') return;
    sync('stats');
    if (visitor && !recorded) {
      timer = setTimeout(() => {
        if (document.visibilityState === 'visible') sync('read');
      }, READ_DELAY_MS);
    }
  }
  document.addEventListener('visibilitychange', onVisibility);
  onVisibility();
})();
