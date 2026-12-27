(() => {
  'use strict';
  const COPY_DELAY = 1800;
  const COPIED_MESSAGE = document.documentElement?.dataset?.copied || '已复制';
  const MANUAL_HINT = document.documentElement?.dataset?.manualCopy || '复制失败，请手动复制';
  const canonical = document.querySelector('link[rel="canonical"]')?.href ?? '';
  const posterLink = document.querySelector('#poster [data-full-size]');
  if (posterLink) {
    const ua = navigator.userAgent;
    const mobile = /Android|iPhone|iPad|iPod|Mobile|HarmonyOS/i.test(ua)
      || window.matchMedia('(pointer: coarse)').matches;
    document.querySelector('#poster .poster-hint').hidden = !mobile;
    // MQQBrowser alone also matches the standalone browser.
    if (mobile && /MicroMessenger|\bQQ\/|\bQQ_iOS/i.test(ua)) {
      posterLink.removeAttribute('download');
      posterLink.textContent = posterLink.dataset.fullSize;
    }
  }

  const resetters = new Map();
  for (const action of document.querySelectorAll('.copy-action')) {
    const button = action.querySelector('button[data-copy]');
    const input = action.querySelector('[readonly]');
    const status = action.querySelector('[role="status"]');
    if (!button || !input || !status) continue;
    const isArticle = button.dataset.copy === 'article';
    let timer;
    let run = 0;
    const reset = () => {
      run += 1;
      clearTimeout(timer);
      status.textContent = '';
      if (isArticle) input.hidden = true;
    };
    resetters.set(action, reset);
    if (isArticle) {
      button.hidden = false;
      input.value = canonical;
    }
    button.addEventListener('click', async () => {
      const current = ++run;
      clearTimeout(timer);
      status.textContent = '';
      const clipboard = globalThis.navigator?.clipboard;
      const manual = () => {
        status.textContent = MANUAL_HINT;
        if (isArticle) input.hidden = false;
        input.focus();
        input.select();
      };
      if (typeof clipboard?.writeText !== 'function') {
        manual();
        return;
      }
      try {
        await clipboard.writeText(input.value);
        if (current !== run) return;
        if (isArticle) input.hidden = true;
        status.textContent = COPIED_MESSAGE;
        timer = setTimeout(() => {
          if (current === run) status.textContent = '';
        }, COPY_DELAY);
      } catch {
        if (current === run) manual();
      }
    });
  }
  const resetDialog = (dialog) => {
    for (const action of dialog.querySelectorAll('.copy-action')) resetters.get(action)?.();
  };
  const returnFocus = new WeakMap();
  const wiredDialogs = new Set();
  for (const link of document.querySelectorAll('[data-dialog]')) {
    const dialog = document.getElementById(link.dataset.dialog);
    if (!dialog || typeof dialog.showModal !== 'function') continue;
    if (!wiredDialogs.has(dialog)) {
      wiredDialogs.add(dialog);
      dialog.addEventListener('click', (event) => {
        if (event.target !== dialog) return;
        const rect = dialog.getBoundingClientRect();
        const outside =
          event.clientX < rect.left ||
          event.clientX > rect.right ||
          event.clientY < rect.top ||
          event.clientY > rect.bottom;
        if (outside) dialog.close();
      });
      dialog.addEventListener('close', () => {
        resetDialog(dialog);
        returnFocus.get(dialog)?.focus();
        returnFocus.delete(dialog);
      });
    }
    link.addEventListener('click', (event) => {
      const newTab = link.target && link.target !== '_self';
      const modified = event.ctrlKey || event.metaKey || event.shiftKey || event.altKey;
      if (event.defaultPrevented || event.button !== 0 || modified || newTab) return;
      event.preventDefault();
      if (dialog.open) return;
      returnFocus.set(dialog, link);
      resetDialog(dialog);
      dialog.showModal();
    });
  }
})();
