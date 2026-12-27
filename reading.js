(() => {
  const prose = document.querySelector('.prose');
  const contents = document.querySelector('#chapters');
  const chapterBar = document.querySelector('.chapter-bar');
  const toggle = document.querySelector('#toc-toggle');
  const caption = toggle.querySelector('span');
  const defaultCaption = caption.textContent;
  const progress = document.querySelector('#reading-progress');
  const topLinks = document.querySelectorAll('.to-top');
  const chapters = [...contents.querySelectorAll('a:not(.to-top)')].map(link => ({
    link,
    heading: document.getElementById(decodeURIComponent(link.hash.slice(1)))
  })).filter(item => item.heading);
  const languageLink = document.querySelector('a.language');
  const targetAnchors = new Set(JSON.parse(languageLink.dataset.anchors));
  const narrow = window.matchMedia('(max-width: 920px)');
  let current = null;
  let pinned = null;
  let pinFromClick = false;
  let pinScrollY = window.scrollY;

  function setActive(active) {
    if (active === current) return;
    current?.link.removeAttribute('aria-current');
    active?.link.setAttribute('aria-current', 'location');
    caption.textContent = active?.link.textContent || defaultCaption;
    current = active;
    languageLink.hash = active && targetAnchors.has(active.heading.id) ? active.heading.id : '';
  }

  function chapterFromLocation() {
    return chapters.find(item => item.link.hash === window.location.hash) || null;
  }

  function selectFromLocation() {
    pinned = chapterFromLocation();
    pinFromClick = pinned && pinned.heading.getBoundingClientRect().top > window.innerHeight;
    pinScrollY = window.scrollY;
    if (pinned) setActive(pinned);
    else updateReading({ scrolling: true });
  }

  function updateReading({ scrolling = false } = {}) {
    const end = prose.getBoundingClientRect().bottom + window.scrollY;
    const distance = Math.max(1, end - window.innerHeight);
    const fraction = Math.min(1, Math.max(0, window.scrollY / distance));
    progress.style.transform = 'scaleX(' + fraction + ')';
    for (const link of topLinks) link.hidden = window.scrollY < 100;

    const offset = parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop);
    const atBottom =
      window.scrollY > 0 &&
      window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 1;

    if (scrolling && pinned && Math.abs(window.scrollY - pinScrollY) > 1) {
      if (atBottom && pinFromClick) {
        pinFromClick = false;
        pinScrollY = window.scrollY;
      } else {
        pinned = null;
        pinFromClick = false;
      }
    }

    let active = pinned;
    if (!active) {
      for (const item of chapters) {
        if (item.heading.getBoundingClientRect().top > offset + 2) break;
        active = item;
      }
      // Multiple short sections can share the same final scroll position.
      if (atBottom) active = chapters.at(-1) || null;
    }
    setActive(active || null);
  }

  function placeContents() {
    const compact = narrow.matches && 'showPopover' in contents && chapters.length > 0;
    chapterBar.hidden = !compact;
    if (compact) contents.setAttribute('popover', 'auto');
    else contents.removeAttribute('popover');
    updateReading();
  }

  contents.addEventListener('click', event => {
    const link = event.target.closest('a');
    if (!link) return;
    if (contents.hasAttribute('popover')) contents.hidePopover();
    if (link.classList.contains('to-top')) {
      pinned = null;
      pinFromClick = false;
      setActive(null);
      return;
    }
    const selected = chapters.find(item => item.link === link);
    if (!selected) return;
    pinned = selected;
    pinFromClick = true;
    pinScrollY = window.scrollY;
    setActive(selected);
  });
  narrow.addEventListener('change', placeContents);
  window.addEventListener('scroll', () => updateReading({ scrolling: true }), { passive: true });
  window.addEventListener('resize', updateReading);
  window.addEventListener('hashchange', selectFromLocation);
  window.addEventListener('popstate', selectFromLocation);
  window.addEventListener('load', updateReading);
  new ResizeObserver(updateReading).observe(prose);

  selectFromLocation();
  placeContents();
})();
