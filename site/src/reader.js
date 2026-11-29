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
  const sections = [...document.querySelectorAll('.lesson-outline a')];
  if (window.IntersectionObserver) {
    let selected;
    const observer = new IntersectionObserver((entries) => {
      const hit = entries.find((entry) => entry.isIntersecting);
      if (!hit) return;
      selected?.removeAttribute('aria-current');
      selected = sections.find((link) => link.hash === '#' + hit.target.id);
      selected?.setAttribute('aria-current', 'location');
    }, { rootMargin: '0px 0px -75% 0px' });
    for (const link of sections) {
      const target = document.getElementById(link.hash.slice(1));
      if (target) observer.observe(target);
    }
  }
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
