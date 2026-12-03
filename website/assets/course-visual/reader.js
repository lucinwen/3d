'use strict';

(() => {
  const viewer = document.querySelector('#cv-viewer');
  if (!(viewer instanceof HTMLDialogElement) || typeof viewer.showModal !== 'function') return;
  const image = viewer.querySelector('img');
  const body = viewer.querySelector('.cv-viewer-body');
  const heading = viewer.querySelector('[data-cv-title]');
  const close = viewer.querySelector('[data-cv-close]');
  let opener;

  document.addEventListener('click', (event) => {
    if (event.defaultPrevented || event.metaKey || event.ctrlKey || event.shiftKey ||
        event.altKey || event.button !== 0 || !(event.target instanceof Element)) return;
    const link = event.target.closest('a[data-cv-zoom]');
    const figure = link?.closest('[data-course-visual]');
    if (!figure) return;
    const thumbnail = figure.querySelector('img');
    const title = figure.querySelector('.cv-figure-title');
    if (!thumbnail || !title) return;
    event.preventDefault();
    opener = link;
    image.src = link.href;
    image.alt = thumbnail.alt;
    heading.textContent = title.textContent;
    viewer.showModal();
    body.scrollTo(0, 0);
    close.focus();
  });

  close.addEventListener('click', () => viewer.close());
  viewer.addEventListener('click', ({ target }) => {
    if (target === viewer) viewer.close();
  });
  viewer.addEventListener('close', () => {
    image.removeAttribute('src');
    image.alt = '';
    opener?.focus();
    opener = undefined;
  });
})();
