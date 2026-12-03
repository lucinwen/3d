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
  const sections = [...document.querySelectorAll('main:not([data-course-explained]) .lesson-outline a')].map((link) =>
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

const lessonPicker = document.querySelector('.lesson-navigator select');
lessonPicker?.addEventListener('change', () => {
  if (/^lesson-\d{2}\.html$/.test(lessonPicker.value)) window.location.assign(lessonPicker.value);
});

const missingById = new Map([...document.querySelectorAll('.image-unavailable[data-resource-id]')]
  .map((marker) => [marker.dataset.resourceId, marker]));
for (const figure of document.querySelectorAll('.visual-fallback[data-resource-ref]')) {
  const marker = missingById.get(figure.dataset.resourceRef);
  if (marker) {
    marker.classList.add('has-teaching-visual');
    marker.after(figure);
  }
}

const bend = document.getElementById('bend-angle');
if (bend) {
  const plot = document.querySelector('.skinning-plot canvas');
  const ctx = plot.getContext('2d');
  const angleResult = document.getElementById('angle-value');
  const widthResult = document.getElementById('lbs-width');

  function drawSkinning() {
    const degrees = Number(bend.value);
    const rad = degrees * Math.PI / 180;
    const width = 0.5 * Math.cos(rad / 2);
    angleResult.value = degrees + '°';
    widthResult.textContent = width.toFixed(3) + ' m';
    ctx.clearRect(0, 0, plot.width, plot.height);
    for (const [index, color] of ['#8379ff', '#44d4ae'].entries()) {
      const x = 270 + index * 400;
      const y = 198;
      const origin = [x, y];
      const end = [x + 113 * Math.sin(rad), y - 113 * Math.cos(rad)];
      ctx.strokeStyle = '#53647e';
      ctx.lineWidth = 2;
      ctx.setLineDash([5, 8]);
      ctx.beginPath();
      ctx.moveTo(x, y + 116);
      ctx.lineTo(x, y - 130);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.strokeStyle = '#a7b8d3';
      ctx.lineWidth = 8;
      ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.moveTo(x, y + 99);
      ctx.lineTo(...origin);
      ctx.lineTo(...end);
      ctx.stroke();
      ctx.strokeStyle = color;
      ctx.fillStyle = color;
      ctx.lineWidth = 5;
      const radius = (index === 0 ? width : 0.5) * 108;
      const dx = radius * Math.cos(rad / 2);
      const dy = radius * Math.sin(rad / 2);
      ctx.beginPath();
      ctx.moveTo(x + dx, y + dy);
      ctx.lineTo(x - dx, y - dy);
      ctx.stroke();
      for (const [px, py] of [[x + dx, y + dy], [x - dx, y - dy], origin]) {
        ctx.beginPath();
        ctx.arc(px, py, 7, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.font = '600 27px sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(index === 0 ? 'LBS' : 'Preserve Volume', x, 356);
    }
  }
  bend.addEventListener('input', drawSkinning);
  drawSkinning();
}

const mix = document.getElementById('standard-mix');
if (mix) {
  const amount = document.getElementById('mix-value');
  const bars = [document.getElementById('metric-base'), document.getElementById('metric-new')];
  const labels = [document.getElementById('metric-base-result'), document.getElementById('metric-new-result')];
  const explanation = document.getElementById('metric-explanation');

  function updateMix() {
    const share = Number(mix.value) / 100;
    const old = (share * 11 + (1 - share) * 7) / 12;
    const next = (share * 12 + (1 - share) * 5) / 12;
    amount.value = mix.value + '%';
    for (const [index, value] of [old, next].entries()) {
      bars[index].style.width = (value * 100) + '%';
      labels[index].textContent = (value * 100).toFixed(1) + '%';
    }
    explanation.textContent = (old >= next ? '旧版高 ' : '新版高 ') +
      (Math.abs(next - old) * 100).toFixed(1) + ' 个百分点。';
  }
  mix.addEventListener('input', updateMix);
  updateMix();
}
