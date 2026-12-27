(() => {
  const prose = document.querySelector('.prose');
  const contents = document.querySelector('#chapters');
  const chapterBar = document.querySelector('.chapter-bar');
  const toggle = document.querySelector('#toc-toggle');
  const caption = toggle.querySelector('span');
  const progress = document.querySelector('#reading-progress');
  const topLinks = document.querySelectorAll('.to-top');
  const chapters = [...contents.querySelectorAll('a:not(.to-top)')].map(link => ({
    link,
    heading: document.getElementById(decodeURIComponent(link.hash.slice(1)))
  })).filter(item => item.heading);
  const narrow = window.matchMedia('(max-width: 920px)');
  let current;

  function updateReading() {
    const end = prose.getBoundingClientRect().bottom + window.scrollY;
    const distance = Math.max(1, end - window.innerHeight);
    const fraction = Math.min(1, Math.max(0, window.scrollY / distance));
    progress.style.transform = 'scaleX(' + fraction + ')';
    for (const link of topLinks) link.hidden = window.scrollY < 100;

    const offset = parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop);
    let active;
    for (const item of chapters) {
      if (item.heading.getBoundingClientRect().top > offset + 2) break;
      active = item;
    }
    // Multiple anchors can share the same final scroll position on a tall screen.
    if (window.scrollY + innerHeight >= document.documentElement.scrollHeight - 1) {
      const selected = chapters.find(item => item.link.hash === location.hash);
      if (selected && selected.heading.getBoundingClientRect().top >= offset - 2) {
        active = selected;
      } else if (window.scrollY > 0) {
        active = chapters.at(-1);
      }
    }
    if (active === current) return;
    current?.link.removeAttribute('aria-current');
    active?.link.setAttribute('aria-current', 'location');
    caption.textContent = active?.link.textContent || '本文目录';
    current = active;
  }

  function placeContents() {
    const compact = narrow.matches && 'showPopover' in contents && chapters.length > 0;
    chapterBar.hidden = !compact;
    if (compact) contents.setAttribute('popover', 'auto');
    else contents.removeAttribute('popover');
    updateReading();
  }

  contents.addEventListener('click', event => {
    if (event.target.closest('a') && contents.hasAttribute('popover')) contents.hidePopover();
  });
  narrow.addEventListener('change', placeContents);
  window.addEventListener('scroll', updateReading, { passive: true });
  window.addEventListener('resize', updateReading);
  window.addEventListener('hashchange', updateReading);
  window.addEventListener('load', updateReading);
  new ResizeObserver(updateReading).observe(prose);
  placeContents();
})();
