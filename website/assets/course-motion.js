(() => {
  'use strict';

  const source = document.getElementById('lesson-motion-data');
  if (!source) return;

  const svgNS = 'http://www.w3.org/2000/svg';
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const shapeTags = { poly: 'polygon', path: 'polyline', arrow: 'path' };
  let activePlayer;

  function svgElement(tag, attributes = {}) {
    const node = document.createElementNS(svgNS, tag);
    for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
    return node;
  }

  function place(node, names, values) {
    names.forEach((name, index) => node.setAttribute(name, Math.round(values[index] * 100) / 100));
  }

  function arrowPath([x1, y1, x2, y2]) {
    const angle = Math.atan2(y2 - y1, x2 - x1);
    const size = Math.min(9, Math.hypot(x2 - x1, y2 - y1) / 2);
    const a = [x2 - size * Math.cos(angle - .5), y2 - size * Math.sin(angle - .5)];
    const b = [x2 - size * Math.cos(angle + .5), y2 - size * Math.sin(angle + .5)];
    return `M ${x1} ${y1} L ${x2} ${y2} M ${a.join(' ')} L ${x2} ${y2} L ${b.join(' ')}`;
  }

  function createMark(mark) {
    const group = svgElement('g', { class: `motion-mark motion-${mark.kind}`, 'data-mark': mark.id });
    const shape = mark.kind === 'label' ? null : svgElement(shapeTags[mark.kind] || mark.kind);
    const text = ['label', 'rect', 'circle'].includes(mark.kind) ? svgElement('text') : null;
    if (shape) group.append(shape);
    if (text) group.append(text);
    return { group, shape, text };
  }

  function drawMark({ group, shape, text }, mark, opacity) {
    const { geometry, kind, tone, align } = mark;
    const [x, y, w, h] = geometry;
    if (group.dataset.tone !== tone) group.dataset.tone = tone;
    if (group.dataset.style !== (mark.style || '')) group.dataset.style = mark.style || '';
    if (shape) shape.setAttribute('opacity', mark.alpha ?? 1);
    group.setAttribute('opacity', opacity);
    if (kind === 'rect') {
      place(shape, ['x', 'y', 'width', 'height', 'rx'], [x, y, w, h, Math.min(w / 4, h / 4, 8)]);
      place(text, ['x', 'y'], [x + w / 2, y + h / 2]);
    } else if (kind === 'circle') {
      place(shape, ['cx', 'cy', 'r'], geometry);
      place(text, ['x', 'y'], geometry);
    } else if (kind === 'line') {
      place(shape, ['x1', 'y1', 'x2', 'y2'], geometry);
    } else if (kind === 'arrow') {
      shape.setAttribute('d', arrowPath(geometry));
    } else if (kind === 'poly' || kind === 'path') {
      shape.setAttribute('points', geometry.join(' '));
    } else {
      place(text, ['x', 'y'], geometry);
    }
    if (text) {
      text.setAttribute('text-anchor', align);
      if (text.textContent !== mark.text) text.textContent = mark.text;
    }
  }

  function resample(geometry, count, closed) {
    const points = [];
    for (let i = 0; i < geometry.length; i += 2) points.push([geometry[i], geometry[i + 1]]);
    if (closed) points.push(points[0]);
    const distance = [0];
    for (let i = 1; i < points.length; i += 1) {
      distance.push(distance[i - 1] + Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]));
    }
    let edge = 1;
    const total = distance.at(-1);
    if (!total) return Array.from({ length: count }, () => points[0]).flat();
    return Array.from({ length: count }, (_, i) => {
      const target = total * i / (closed ? count : count - 1);
      while (distance[edge] < target && edge < points.length - 1) edge += 1;
      const t = (target - distance[edge - 1]) / (distance[edge] - distance[edge - 1] || 1);
      return points[edge - 1].map((value, axis) => value + (points[edge][axis] - value) * t);
    }).flat();
  }

  function painter(svg, transitionLength) {
    const shown = new Map();
    const nodes = new Map();
    let raf = 0;

    return (marks, animate) => {
      cancelAnimationFrame(raf);
      const ending = new Map(marks.map((mark) => [mark.id, mark]));
      const transitions = [];
      for (const id of new Set([...shown.keys(), ...ending.keys()])) {
        const start = shown.get(id);
        const end = ending.get(id);
        const exemplar = end || start.mark;
        const compatible = start && end && start.mark.kind === end.kind;
        let from = start?.mark.geometry;
        let to = end?.geometry;
        if (compatible && from.length !== to.length) {
          const count = Math.max(from.length, to.length) / 2;
          from = resample(from, count, end.kind === 'poly');
          to = resample(to, count, end.kind === 'poly');
        }
        let node = nodes.get(id);
        if (node && start.mark.kind !== exemplar.kind) {
          node.group.remove();
          node = null;
        }
        if (!node) {
          node = createMark(exemplar);
          nodes.set(id, node);
          svg.append(node.group);
        }
        transitions.push({ id, start, end, exemplar, compatible, from, to, node });
      }
      for (const { id } of marks) svg.append(nodes.get(id).group);

      function render(progress) {
        for (const { id, start, end, exemplar, compatible, from, to, node } of transitions) {
          if (!end && progress === 1) {
            node.group.remove();
            nodes.delete(id);
            shown.delete(id);
            continue;
          }
          let mark = exemplar;
          if (compatible && progress < 1) {
            const state = progress < .52 ? start.mark : end;
            const alpha = (start.mark.alpha ?? 1) + ((end.alpha ?? 1) - (start.mark.alpha ?? 1)) * progress;
            mark = { ...state, alpha, geometry: to.map((value, index) => from[index] + (value - from[index]) * progress) };
          }
          const firstOpacity = compatible || !end ? start.opacity : 0;
          const opacity = firstOpacity + ((end ? 1 : 0) - firstOpacity) * progress;
          drawMark(node, mark, opacity);
          shown.set(id, { mark, opacity });
        }
      }

      if (!animate || reducedMotion.matches) {
        render(1);
        return;
      }
      const time = performance.now();
      function tick(now) {
        const elapsed = Math.min(1, Math.max(0, (now - time) / transitionLength));
        render(1 - (1 - elapsed) ** 3);
        if (elapsed < 1) raf = requestAnimationFrame(tick);
      }
      render(0);
      raf = requestAnimationFrame(tick);
    };
  }

  function frameViewport(svg, frames, draw) {
    let left = Infinity;
    let top = Infinity;
    let right = -Infinity;
    let bottom = -Infinity;
    for (const { marks } of frames) {
      draw(marks, false);
      const { x, y, width, height } = svg.getBBox();
      if (!(width > 0 || height > 0)) continue;
      left = Math.min(left, x);
      top = Math.min(top, y);
      right = Math.max(right, x + width);
      bottom = Math.max(bottom, y + height);
    }
    if (!Number.isFinite(left)) return;
    const width = Math.ceil(Math.max(400, right - left + 44));
    const height = Math.ceil(Math.max(148, bottom - top + 32));
    svg.setAttribute('viewBox', `${Math.round((left + right - width) / 2)} ${Math.round((top + bottom - height) / 2)} ${width} ${height}`);
    // Keep the diagram's intrinsic ratio when the view is cropped to its marks.
    svg.style.aspectRatio = `${width} / ${height}`;
    svg.style.setProperty('--motion-zoom-width', `${Math.max(520, width)}px`);
  }

  function mount(scene) {
    const root = document.getElementById(`motion-${scene.id}`);
    const stage = root.querySelector('.motion-stage');
    const panHint = root.querySelector('.motion-pan-hint');
    const description = root.querySelector('.motion-description');
    const stepName = root.querySelector('.motion-step-name');
    const position = root.querySelector('.motion-position');
    const progress = root.querySelector('input');
    const play = root.querySelector('[data-move="play"]');
    const prev = root.querySelector('[data-move="prev"]');
    const next = root.querySelector('[data-move="next"]');
    const zoom = root.querySelector('[data-move="zoom"]');
    const compact = window.matchMedia('(max-width: 37rem)');
    const svg = svgElement('svg', { viewBox: '0 0 620 254', 'aria-hidden': 'true', focusable: 'false' });
    stage.append(svg);
    const sweep = scene.mode === 'parameter';
    const stageLength = sweep ? 660 : 2350;
    const draw = painter(svg, sweep ? 340 : 570);
    const last = scene.frames.length - 1;
    let step = 0;
    let playing = false;
    let timer;

    function updatePlayButton() {
      play.textContent = playing ? '暂停' : step === last ? '重播' : '播放';
      play.dataset.playing = String(playing);
    }

    function show(index, animate = true) {
      step = index;
      const frame = scene.frames[index];
      draw(frame.marks, animate);
      stepName.textContent = frame.label;
      position.textContent = `${index + 1} / ${last + 1}`;
      description.textContent = frame.note;
      progress.value = index + 1;
      progress.setAttribute('aria-valuetext', sweep ? frame.label : `第 ${index + 1} 步，共 ${last + 1} 步，${frame.label}`);
      prev.disabled = index === 0;
      next.disabled = index === last;
      updatePlayButton();
    }

    function pause() {
      clearTimeout(timer);
      playing = false;
      if (sweep) description.parentElement.setAttribute('aria-live', 'polite');
      if (activePlayer === pause) activePlayer = undefined;
      updatePlayButton();
    }

    function advance() {
      show(step + 1);
      if (step === last) pause();
      else timer = setTimeout(advance, stageLength);
    }

    function seek(index, animate = true) {
      pause();
      show(index, animate);
    }

    play.addEventListener('click', () => {
      if (playing) {
        pause();
        return;
      }
      activePlayer?.();
      activePlayer = pause;
      playing = true;
      if (sweep) description.parentElement.setAttribute('aria-live', 'off');
      if (step === last) show(0, false);
      updatePlayButton();
      timer = setTimeout(advance, stageLength);
    });
    prev.addEventListener('click', () => seek(step - 1));
    next.addEventListener('click', () => seek(step + 1));
    progress.addEventListener('input', () => seek(Number(progress.value) - 1, !sweep));
    function setZoom(zoomed) {
      zoom.setAttribute('aria-pressed', String(zoomed));
      stage.classList.toggle('motion-zoomed', zoomed);
      panHint.hidden = !zoomed;
      if (zoomed) {
        stage.tabIndex = 0;
        stage.setAttribute('role', 'region');
        stage.setAttribute('aria-label', '放大的图面，可左右滚动');
        stage.scrollLeft = (stage.scrollWidth - stage.clientWidth) / 2;
      } else {
        stage.removeAttribute('tabindex');
        stage.removeAttribute('role');
        stage.removeAttribute('aria-label');
        stage.scrollLeft = 0;
      }
    }
    zoom.addEventListener('click', () => setZoom(zoom.getAttribute('aria-pressed') !== 'true'));
    compact.addEventListener('change', () => { if (!compact.matches) setZoom(false); });
    document.addEventListener('visibilitychange', () => { if (document.hidden && playing) pause(); });
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(([entry]) => { if (!entry.isIntersecting && playing) pause(); }).observe(root);
    }
    reducedMotion.addEventListener('change', () => {
      if (reducedMotion.matches) show(step, false);
    });

    root.querySelector('.motion-interactive').hidden = false;
    frameViewport(svg, scene.frames, draw);
    show(0, false);
    root.dataset.ready = 'true';
  }

  for (const scene of JSON.parse(source.textContent)) {
    mount(scene);
    const stage = document.querySelector(`[data-motion-preview="${scene.id}"] .motion-stage`);
    if (!stage) continue;
    const svg = svgElement('svg', { 'aria-hidden': 'true', focusable: 'false' });
    stage.append(svg);
    stage.hidden = false;
    const draw = painter(svg, 0);
    frameViewport(svg, scene.frames.slice(0, 1), draw);
  }
})();
