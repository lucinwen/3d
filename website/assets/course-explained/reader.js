'use strict';

(() => {
  const main = document.querySelector('[data-course-explained]');
  if (!main) return;
  const sections = [...main.querySelectorAll('.ce-chapter > h2')];
  const chapterLinks = [...main.querySelectorAll('[data-ce-chapter]')];
  const side = main.querySelector('.lesson-outline > nav');
  let active;
  let frame = 0;

  function current() {
    frame = 0;
    let next = '';
    for (const heading of sections) {
      if (heading.getBoundingClientRect().top > 140) break;
      next = heading.id;
    }
    if (active === next) return;
    active = next;
    for (const link of chapterLinks) {
      const selected = link.dataset.ceChapter === active;
      if (selected) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
      if (!selected || link.closest('nav') !== side || !link.getClientRects().length) continue;
      const row = link.getBoundingClientRect();
      const viewport = side.getBoundingClientRect();
      if (row.top < viewport.top) side.scrollTop += row.top - viewport.top - 8;
      if (row.bottom > viewport.bottom) side.scrollTop += row.bottom - viewport.bottom + 8;
    }
  }

  function request() {
    if (!frame) frame = window.requestAnimationFrame(current);
  }

  window.addEventListener('scroll', request, { passive: true });
  window.addEventListener('resize', request);
  window.addEventListener('hashchange', request);
  request();
})();
