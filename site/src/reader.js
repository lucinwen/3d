'use strict';

const queryBox = document.getElementById('lesson-search');
if (queryBox) {
  const feedback = document.getElementById('search-feedback');
  const courses = [...document.querySelectorAll('.course')].map((section) => ({
    section, rows: [...section.querySelectorAll('.lesson-row')].map((node) => {
      const number = Number(node.querySelector('.lesson-number').textContent);
      return { node, text: (node.textContent + ' 第 ' + number + ' 讲').replace(/\s+/g, '').toLocaleLowerCase() };
    })
  }));
  queryBox.addEventListener('input', () => {
    const query = queryBox.value.replace(/\s+/g, '').toLocaleLowerCase();
    let matches = 0;
    for (const { section, rows } of courses) {
      let groupMatches = 0;
      for (const row of rows) {
        row.node.hidden = !row.text.includes(query);
        if (!row.node.hidden) groupMatches++;
      }
      section.hidden = groupMatches === 0;
      matches += groupMatches;
    }
    feedback.textContent = matches ? '找到 ' + matches + ' 讲' : '没有匹配的讲次';
    feedback.hidden = !query;
  });
  try {
    const last = JSON.parse(localStorage.getItem('academy-last-lesson'));
    if (last && /^lesson-\d{2}\.html$/.test(last.route) && Number.isInteger(last.number) &&
      [...document.querySelectorAll('.lesson-row a')].some((link) => link.getAttribute('href') === last.route)) {
      const resume = document.getElementById('resume');
      resume.href = last.route;
      resume.textContent = '继续阅读第 ' + last.number + ' 讲';
    }
  } catch { /* Page remains usable when browser storage is unavailable. */ }
}

const reader = document.querySelector('main[data-lesson]');
if (reader) {
  const number = Number(reader.dataset.lesson);
  const route = 'lesson-' + String(number).padStart(2, '0') + '.html';
  try { localStorage.setItem('academy-last-lesson', JSON.stringify({ route, number })); } catch {}
  for (const link of document.querySelectorAll('.mobile-toc a')) {
    link.addEventListener('click', () => { document.querySelector('.mobile-toc').open = false; });
  }
  const sections = [...document.querySelectorAll('.lesson-outline a')].map((link) =>
    ({ link, heading: document.getElementById(link.hash.slice(1)) })).filter(({ heading }) => heading);
  let selected;
  let outlineQueued = false;
  function updateOutline() {
    outlineQueued = false;
    const readingLine = 32;
    const atEnd = window.scrollY > 0 &&
      window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 1;
    let current;
    for (const { link, heading } of sections) {
      const { top, height } = heading.getBoundingClientRect();
      if (!height) continue;
      if (!atEnd && top > readingLine) break;
      current = link;
    }
    if (current === selected) return;
    selected?.removeAttribute('aria-current');
    current?.setAttribute('aria-current', 'location');
    selected = current;
  }
  function queueOutline() {
    if (outlineQueued) return;
    outlineQueued = true;
    window.requestAnimationFrame(updateOutline);
  }
  window.addEventListener('scroll', queueOutline, { passive: true });
  window.addEventListener('resize', queueOutline);
  if (window.ResizeObserver) new ResizeObserver(queueOutline).observe(reader);
  queueOutline();
  for (const button of reader.querySelectorAll('.copy-code')) {
    button.addEventListener('click', async () => {
      const code = button.parentElement.querySelector('pre code');
      try {
        await navigator.clipboard.writeText(code.textContent);
        button.textContent = '已复制';
      } catch {
        const range = document.createRange();
        range.selectNodeContents(code);
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        button.textContent = '代码已选中';
      }
    });
  }
}

const originalViewer = document.getElementById('original-image-viewer');
if (originalViewer && typeof originalViewer.showModal === 'function') {
  const image = originalViewer.querySelector('img');
  document.querySelector('.web-original')?.addEventListener('click', (event) => {
    const link = event.target.closest('a[data-lightbox]');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const thumbnail = link.querySelector('img');
    if (!thumbnail) return;
    event.preventDefault();
    image.src = link.href;
    image.alt = thumbnail.alt;
    originalViewer.showModal();
  });
  originalViewer.querySelector('button').addEventListener('click', () => originalViewer.close());
  originalViewer.addEventListener('click', (event) => {
    if (event.target === originalViewer) originalViewer.close();
  });
  originalViewer.addEventListener('close', () => image.removeAttribute('src'));
}
