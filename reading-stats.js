(() => {
  'use strict';

  const DAY = 24 * 60 * 60 * 1000;
  const CHINA_OFFSET = 8 * 60 * 60 * 1000;
  const article = document.querySelector('article');
  if (!article) return;

  const prose = article.querySelector('.prose');
  const stats = document.querySelector('#reading-stats');
  if (prose && stats) {
    const text = prose.innerText;
    const han = text.match(/\p{Script=Han}/gu)?.length ?? 0;
    const words = text.replace(/\p{Script=Han}/gu, ' ').match(/[\p{L}\p{N}]+/gu)?.length ?? 0;
    const units = han + words;
    if (document.documentElement?.lang === 'en') {
      const minutes = Math.max(1, Math.ceil(words / 200));
      const label = words === 1 ? stats.dataset.singular : stats.dataset.plural;
      const template = label || '{minutes} min read';
      stats.textContent = template.replace('{count}', words).replace('{minutes}', minutes);
    } else {
      stats.textContent = `${units} 字 · 约 ${Math.max(1, Math.ceil(units / 300))} 分钟`;
    }
  }

  const note = document.querySelector('#stale-note');
  if (!note) return;
  note.hidden = true;
  const noteValue = article.dataset?.note;
  const isNote = noteValue == null
    ? article.querySelector('.topic')?.textContent.trim() === '笔记'
    : noteValue === 'true';
  if (!isNote) return;

  const dayOf = (value) => {
    const timestamp = Date.parse(value);
    return Number.isNaN(timestamp) ? null : Math.floor((timestamp + CHINA_OFFSET) / DAY);
  };
  const updated = article.querySelector('time.updated[datetime]');
  const published = article.querySelector('.meta time[datetime]');
  const contentDay =
    dayOf(updated?.getAttribute('datetime')) ?? dayOf(published?.getAttribute('datetime'));
  const today = Math.floor((Date.now() + CHINA_OFFSET) / DAY);
  if (contentDay !== null && today - contentDay > 180) note.hidden = false;
})();
