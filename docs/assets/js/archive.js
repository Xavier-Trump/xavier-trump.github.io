(() => {
  'use strict';

  function init() {
    const form = document.querySelector('#archive-search');
    const query = document.querySelector('#query');
    if (!form || !query) return;

    const tags = document.querySelector('#archive-tags');
    const status = document.querySelector('#archive-status');
    const language = document.querySelector('#language');
    const notice = document.querySelector('#missing-translation');
    const tagButtons = tags ? [...tags.querySelectorAll('button[data-tag]')] : [];
    const knownTags = new Set(tagButtons.map(button => button.getAttribute('data-tag')));
    let activeTag = '';
    let composing = false;

    form.hidden = false;
    if (tags) tags.hidden = !tagButtons.some(button => button.getAttribute('data-tag'));

    let index = {};
    try {
      const parsed = JSON.parse(document.querySelector('#search-index')?.textContent || '{}');
      if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) index = parsed;
    } catch {
      // The visible entry text remains searchable when the index is unavailable.
    }

    const yearGroups = [...document.querySelectorAll('section.archive-year')].map(section => ({
      section,
      entries: [...section.querySelectorAll('a.archive-entry')].map(link => {
        const href = link.getAttribute('href') || '';
        const item = Object.prototype.hasOwnProperty.call(index, href) ? index[href] : null;
        const text = item && typeof item.text === 'string' ? item.text : link.textContent || '';
        const entryTags = item && Array.isArray(item.tags)
          ? item.tags.filter(tag => typeof tag === 'string')
          : [];
        return { link, text: text.toLowerCase(), tags: entryTags };
      })
    }));

    function paintTags() {
      for (const button of tagButtons) {
        const pressed = (button.getAttribute('data-tag') || '') === activeTag;
        button.setAttribute('aria-pressed', String(pressed));
      }
    }

    function readLocation() {
      const params = new URLSearchParams(location.search);
      if (notice) {
        const sources = JSON.parse(notice.dataset.sources);
        const slug = params.get('from');
        notice.hidden = !slug || !Object.hasOwn(sources, slug);
        if (!notice.hidden) notice.querySelector('a').href = sources[slug];
      }
      query.value = (params.get('q') || '').trim();
      const tag = params.get('tag') || '';
      activeTag = knownTags.has(tag) ? tag : '';
      paintTags();
    }

    function isFilterParam(part) {
      const rawName = part.split('=', 1)[0].replace(/\+/g, ' ');
      try {
        const name = decodeURIComponent(rawName);
        return name === 'q' || name === 'tag';
      } catch {
        return false;
      }
    }

    function updateUrl() {
      const q = query.value.trim();
      const parts = location.search.slice(1).split('&').filter(part => part && !isFilterParam(part));
      if (activeTag) parts.push('tag=' + encodeURIComponent(activeTag));
      if (q) parts.push('q=' + encodeURIComponent(q));
      const nextUrl = location.pathname + (parts.length ? '?' + parts.join('&') : '') + location.hash;
      try {
        history.replaceState(history.state, '', nextUrl);
      } catch {
        // Filtering still works when the History API is unavailable.
      }
    }

    function apply(writeUrl) {
      const tokens = query.value.toLowerCase().split(/\s+/).filter(Boolean);
      const filtered = tokens.length > 0 || activeTag !== '';
      let visible = 0;

      for (const group of yearGroups) {
        let yearVisible = 0;
        for (const entry of group.entries) {
          const matches = (!activeTag || entry.tags.includes(activeTag))
            && tokens.every(token => entry.text.includes(token));
          entry.link.hidden = !matches;
          if (matches) yearVisible += 1;
        }
        group.section.hidden = yearVisible === 0;
        visible += yearVisible;
      }

      if (status) {
        const label = visible === 1 ? status.dataset?.one : status.dataset?.many;
        const count = (label || '找到 {count} 篇文章。').replace('{count}', visible);
        const noResults = status.dataset?.none || '没有找到符合条件的文章。';
        status.textContent = filtered ? (visible ? count : noResults) : '';
      }
      if (language) {
        const params = new URLSearchParams();
        const tag = tagButtons.find(button => button.dataset.tag === activeTag);
        if (tag?.dataset.other) params.set('tag', tag.dataset.other);
        if (query.value.trim()) params.set('q', query.value.trim());
        language.search = params.toString();
      }
      if (writeUrl) updateUrl();
    }

    query.addEventListener('compositionstart', () => {
      composing = true;
    });
    query.addEventListener('compositionend', () => {
      composing = false;
      apply(true);
    });
    query.addEventListener('input', () => {
      if (!composing) apply(true);
    });
    form.addEventListener('submit', event => {
      event.preventDefault();
      apply(true);
    });
    form.addEventListener('reset', event => {
      event.preventDefault();
      query.value = '';
      activeTag = '';
      paintTags();
      apply(true);
    });
    for (const button of tagButtons) {
      button.addEventListener('click', () => {
        activeTag = button.getAttribute('data-tag') || '';
        paintTags();
        apply(true);
      });
    }
    window.addEventListener('popstate', () => {
      readLocation();
      apply(false);
    });

    readLocation();
    apply(false);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init, { once: true });
  } else {
    init();
  }
})();
