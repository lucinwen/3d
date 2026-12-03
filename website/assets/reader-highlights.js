'use strict';

(() => {
  const reader = document.querySelector('main#main');
  if (!reader) return;

  const storageKey = `academy-highlights-v1:${location.pathname}`;
  const excluded = 'nav, button, input, select, textarea, script, style, noscript, svg, ' +
    '[contenteditable], [aria-hidden="true"], .lesson-tools, .course-motion, .katex, [data-course-visual]';
  const action = document.createElement('button');
  action.id = 'reader-highlight-action';
  action.type = 'button';
  action.hidden = true;

  const status = document.createElement('div');
  status.id = 'reader-highlight-status';
  status.setAttribute('role', 'status');
  status.hidden = true;
  document.body.append(action, status);

  const marks = new Map();
  let pending;
  let selectingWithMouse = false;
  let selectionFrame;
  let positionFrame;
  let statusTimer;

  function announce(message) {
    status.hidden = false;
    status.textContent = message;
    clearTimeout(statusTimer);
    statusTimer = setTimeout(() => {
      status.hidden = true;
      status.textContent = '';
    }, 3600);
  }

  function readHighlights() {
    try {
      const data = JSON.parse(localStorage.getItem(storageKey));
      if (Array.isArray(data)) {
        return data.filter((item) => Number.isSafeInteger(item?.start) && item.start >= 0 &&
          typeof item.quote === 'string' && item.quote.trim());
      }
    } catch { /* A blocked or unreadable store leaves the page readable. */ }
    return [];
  }

  // Text offsets stay stable when inline marks split nodes or the reader hides search results.
  function indexText() {
    const walker = document.createTreeWalker(reader, NodeFilter.SHOW_TEXT, (node) =>
      node.length && !node.parentElement.closest(excluded) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT);
    const nodes = [];
    const parts = [];
    let length = 0;
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      nodes.push({ node, start: length, end: length + node.length });
      parts.push(node.data);
      length += node.length;
    }
    return { nodes, text: parts.join('') };
  }

  function offsetOf(nodes, container, offset) {
    const prefix = document.createRange();
    prefix.setStart(reader, 0);
    prefix.setEnd(container, offset);
    let inclusive = 0;
    let exclusive = nodes.length;
    while (inclusive < exclusive) {
      const mid = Math.floor((inclusive + exclusive) / 2);
      if (prefix.comparePoint(nodes[mid].node, 0) > 0) exclusive = mid;
      else inclusive = mid + 1;
    }
    const last = nodes[inclusive - 1];
    if (!last) return 0;
    return last.node === container ? last.start + offset : last.end;
  }

  function locate(text, saved) {
    const { start, quote } = saved;
    if (text.startsWith(quote, start)) return { start, end: start + quote.length };
    const found = text.indexOf(quote);
    if (found === -1 || text.indexOf(quote, found + 1) !== -1) return null;
    return { start: found, end: found + quote.length };
  }

  function draw(saved) {
    const parents = new Set();
    for (const mark of marks.keys()) {
      parents.add(mark.parentNode);
      mark.replaceWith(...mark.childNodes);
    }
    for (const parent of parents) parent.normalize();
    marks.clear();
    if (!saved.length) return;

    const { nodes, text } = indexText();
    const ranges = [];
    for (const item of saved) {
      const position = locate(text, item);
      if (position) ranges.push({ ...position, item, fragments: [] });
    }
    ranges.sort((first, second) => first.start - second.start || second.end - first.end);
    const visible = [];
    for (const range of ranges) {
      if (!visible.length || range.start >= visible.at(-1).end) visible.push(range);
    }

    let firstRange = 0;
    for (const { node, start, end } of nodes) {
      while (visible[firstRange]?.end <= start) firstRange++;
      let pastRange = firstRange;
      while (visible[pastRange]?.start < end) pastRange++;
      for (let index = pastRange - 1; index >= firstRange; index--) {
        const range = visible[index];
        const from = Math.max(range.start, start) - start;
        const to = Math.min(range.end, end) - start;
        if (!node.data.slice(from, to).trim()) continue;

        if (to < node.length) node.splitText(to);
        const selected = from ? node.splitText(from) : node;
        const mark = document.createElement('mark');
        mark.className = 'reader-highlight';
        if (!range.focusable && !selected.parentElement.closest('a')) {
          mark.tabIndex = 0;
          range.focusable = true;
        }
        selected.replaceWith(mark);
        mark.append(selected);
        range.fragments.push(mark);
        marks.set(mark, range);
      }
    }
  }

  function hideAction() {
    pending?.entry?.fragments.forEach((mark) => mark.classList.remove('reader-highlight-active'));
    pending = null;
    action.hidden = true;
  }

  function positionAction() {
    if (!pending) return;
    const { anchor, atStart } = pending;
    const viewport = window.visualViewport;
    const left = viewport?.offsetLeft ?? 0;
    const top = viewport?.offsetTop ?? 0;
    const right = left + (viewport?.width ?? document.documentElement.clientWidth);
    const bottom = top + (viewport?.height ?? document.documentElement.clientHeight);
    const rects = Array.from(anchor.getClientRects());
    if (!atStart) rects.reverse();
    const rect = rects.find((item) => item.width && item.height && item.bottom > top &&
      item.top < bottom && item.right > left && item.left < right);
    action.hidden = !rect;
    if (!rect) return;

    const width = action.offsetWidth;
    const height = action.offsetHeight;
    const x = (Math.max(rect.left, left) + Math.min(rect.right, right)) / 2 - width / 2;
    const above = rect.top - height - 8;
    const y = above >= top + 8 ? above : rect.bottom + 8;
    action.style.left = `${Math.max(left + 8, Math.min(x, right - width - 8))}px`;
    action.style.top = `${Math.max(top + 8, Math.min(y, bottom - height - 8))}px`;
  }

  function showAction(next) {
    hideAction();
    pending = next;
    next.entry?.fragments.forEach((mark) => mark.classList.add('reader-highlight-active'));
    action.dataset.mode = next.entry ? 'remove' : 'add';
    action.textContent = next.entry ? '移除高亮' : '高亮';
    positionAction();
  }

  function readingSelection() {
    const selection = window.getSelection();
    if (!selection?.rangeCount || selection.isCollapsed) return null;
    const range = selection.getRangeAt(0);
    if (!reader.contains(range.startContainer) || !reader.contains(range.endContainer)) return null;
    if (!range.toString().trim()) return null;
    return { selection, range };
  }

  function updateSelection() {
    if (selectingWithMouse || document.activeElement === action) return;
    const selected = readingSelection();
    if (!selected) {
      if (pending && !pending.entry) hideAction();
      return;
    }

    const { range, selection } = selected;
    const startParent = range.startContainer.parentElement;
    const endParent = range.endContainer.parentElement;
    if (startParent?.closest(excluded) && endParent?.closest(excluded)) {
      hideAction();
      return;
    }

    const startMark = startParent?.closest('mark.reader-highlight');
    const endMark = endParent?.closest('mark.reader-highlight');
    const entry = marks.get(startMark);
    const atStart = selection.focusNode === range.startContainer && selection.focusOffset === range.startOffset;
    showAction({ anchor: range.cloneRange(), atStart, entry: entry === marks.get(endMark) ? entry : null });
  }

  function queueSelection() {
    cancelAnimationFrame(selectionFrame);
    selectionFrame = requestAnimationFrame(updateSelection);
  }

  function queuePosition() {
    if (!pending) return;
    cancelAnimationFrame(positionFrame);
    positionFrame = requestAnimationFrame(positionAction);
  }

  function addRange(range, saved) {
    const { nodes, text } = indexText();
    let start = offsetOf(nodes, range.startContainer, range.startOffset);
    let end = offsetOf(nodes, range.endContainer, range.endOffset);
    const selection = text.slice(start, end);
    const quote = selection.trim();
    if (!quote) return null;
    start += selection.indexOf(quote);
    end = start + quote.length;

    const retained = [];
    const positioned = [];
    for (const item of saved) {
      const position = locate(text, item);
      if (position) positioned.push({ item, ...position });
      else retained.push(item);
    }
    positioned.sort((first, second) => first.start - second.start);
    for (const item of positioned) {
      if (item.end <= start || item.start >= end) retained.push(item.item);
      else {
        start = Math.min(start, item.start);
        end = Math.max(end, item.end);
      }
    }
    retained.push({ start, quote: text.slice(start, end) });
    return retained;
  }

  action.addEventListener('pointerdown', (event) => event.preventDefault());
  action.addEventListener('click', () => {
    if (!pending) return;
    const { anchor, entry } = pending;
    const saved = readHighlights();
    const next = entry
      ? saved.filter(({ start, quote }) => start !== entry.item.start || quote !== entry.item.quote)
      : addRange(anchor, saved);
    if (!next) {
      hideAction();
      return;
    }

    try {
      if (next.length) localStorage.setItem(storageKey, JSON.stringify(next));
      else localStorage.removeItem(storageKey);
    } catch {
      announce('浏览器存储不可用，高亮更改未保存');
      return;
    }
    hideAction();
    window.getSelection()?.removeAllRanges();
    draw(next);
    announce(entry ? '已移除高亮' : '高亮已保存');
  });

  document.addEventListener('selectionchange', queueSelection);
  document.addEventListener('pointerdown', (event) => {
    if (event.target === action) return;
    selectingWithMouse = event.pointerType === 'mouse' && event.button === 0;
    hideAction();
  });
  for (const type of ['pointerup', 'pointercancel']) {
    document.addEventListener(type, () => {
      selectingWithMouse = false;
      queueSelection();
    });
  }

  function offerRemoval(event) {
    const mark = event.target.closest('mark.reader-highlight');
    const entry = marks.get(mark);
    if (entry && !selectingWithMouse && !mark.closest('a') && !readingSelection()) {
      showAction({ anchor: mark, entry });
    }
  }

  reader.addEventListener('click', offerRemoval);
  reader.addEventListener('focusin', offerRemoval);
  document.addEventListener('keydown', (event) => {
    if (action.hidden) return;
    if (event.key === 'Escape') hideAction();
    if (event.key === 'Tab' && !event.shiftKey && !event.ctrlKey && !event.altKey && !event.metaKey &&
      (document.activeElement !== action) && (pending?.entry || readingSelection())) {
      event.preventDefault();
      action.focus({ preventScroll: true });
    }
  });
  document.addEventListener('scroll', queuePosition, { capture: true, passive: true });
  window.addEventListener('resize', queuePosition);
  window.visualViewport?.addEventListener('scroll', queuePosition);
  window.visualViewport?.addEventListener('resize', queuePosition);

  function refresh() {
    hideAction();
    draw(readHighlights());
  }

  window.addEventListener('storage', (event) => {
    if (event.key === storageKey || event.key === null) refresh();
  });
  window.addEventListener('pageshow', (event) => {
    if (event.persisted) refresh();
  });
  refresh();
})();
