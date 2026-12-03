(() => {
  'use strict';

  const initialYaw = -0.33;
  const initialPitch = 0.27;
  const ink = '#233d67';
  const accents = [
    { label: '面 A', fill: '#cbddff', selected: '#8db7ff', ink: '#193e86' },
    { label: '面 B', fill: '#c5eae4', selected: '#84d8c8', ink: '#165b53' },
  ];

  function signedArea(a, b, c) {
    return (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
  }

  function onFace(point, [a, b, c]) {
    const area = signedArea(a, b, c);
    if (Math.abs(area) < 1) return false;
    return signedArea(a, b, point) * area >= 0 && signedArea(b, c, point) * area >= 0 &&
      signedArea(c, a, point) * area >= 0;
  }

  function distanceToSegment(point, a, b) {
    const x = b.x - a.x;
    const y = b.y - a.y;
    const lengthSquared = x * x + y * y;
    if (lengthSquared < 1) return Infinity;
    const ratio = Math.max(0, Math.min(1, ((point.x - a.x) * x + (point.y - a.y) * y) / lengthSquared));
    return Math.hypot(point.x - a.x - ratio * x, point.y - a.y - ratio * y);
  }

  function mount(root, { vertices, faces, onPreview, onSelect }) {
    const canvas = root.querySelector('.indexed-mesh-canvas');
    const context = canvas.getContext('2d');
    const reset = root.querySelector('[data-mesh-reset]');
    if (!context) return null;

    const center = vertices[0].map((_, axis) =>
      vertices.reduce((sum, point) => sum + point[axis], 0) / vertices.length);
    const centered = vertices.map((point) => point.map((value, axis) => value - center[axis]));
    const radius = Math.max(...centered.map((point) => Math.hypot(...point)));
    const edges = new Map();
    for (const face of faces) {
      for (let index = 0; index < face.length; index += 1) {
        const ends = [face[index], face[(index + 1) % face.length]].sort((a, b) => a - b);
        const key = ends.join('-');
        const edge = edges.get(key) || { ends, count: 0 };
        edge.count += 1;
        edges.set(key, edge);
      }
    }
    const shared = [...edges.values()].find((edge) => edge.count === 2);
    let width = 0;
    let height = 0;
    let pixelRatio = 1;
    let yaw = initialYaw;
    let pitch = initialPitch;
    let active = null;
    let hovered = null;
    let drag;
    let projected = [];

    function rotate([x, y, z]) {
      const depth = z * Math.cos(yaw) - x * Math.sin(yaw);
      return [x * Math.cos(yaw) + z * Math.sin(yaw),
        y * Math.cos(pitch) - depth * Math.sin(pitch),
        y * Math.sin(pitch) + depth * Math.cos(pitch)];
    }

    function drawSegment(a, b, stroke, lineWidth) {
      context.beginPath();
      context.moveTo(a.x, a.y);
      context.lineTo(b.x, b.y);
      context.strokeStyle = stroke;
      context.lineWidth = lineWidth;
      context.stroke();
    }

    function drawLabel(text, x, y, color, size, outline = '#f6f9ff') {
      context.font = `700 ${size}px system-ui, sans-serif`;
      context.textAlign = 'center';
      context.textBaseline = 'middle';
      context.lineWidth = 3.5;
      context.strokeStyle = outline;
      context.strokeText(text, x, y);
      context.fillStyle = color;
      context.fillText(text, x, y);
    }

    function drawAxes() {
      const origin = { x: 24, y: height - 23 };
      const axes = [
        { direction: [1, 0, 0], label: 'X', color: '#93522d' },
        { direction: [0, 1, 0], label: 'Y', color: '#357462' },
        { direction: [0, 0, 1], label: 'Z', color: '#42689c' },
      ];
      for (const { direction, label, color } of axes) {
        const [x, y] = rotate(direction);
        if (Math.hypot(x, y) < 0.3) continue;
        const end = { x: origin.x + x * 17, y: origin.y - y * 17 };
        drawSegment(origin, end, color, 1.4);
        drawLabel(label, origin.x + x * 24, origin.y - y * 24, color, 9);
      }
    }

    function highlightFace(index) {
      if (!active) return false;
      if (active.kind === 'face') return active.index === index;
      if (active.kind === 'vertex') return faces[index].includes(active.index);
      return shared.ends.every((vertex) => faces[index].includes(vertex));
    }

    function highlightVertex(index) {
      if (!active) return false;
      if (active.kind === 'vertex') return active.index === index;
      if (active.kind === 'face') return faces[active.index].includes(index);
      return shared.ends.includes(index);
    }

    function vertexLabel(point) {
      const x = point.x - width / 2;
      const y = point.y - height / 2;
      const distance = Math.max(Math.hypot(x, y), 1);
      return { x: point.x + 15 * x / distance, y: point.y + 15 * y / distance };
    }

    function draw() {
      if (!width || !height) return;
      context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
      context.clearRect(0, 0, width, height);
      context.lineCap = 'round';
      context.lineJoin = 'round';

      const origin = { x: width / 2, y: height / 2 };
      const scale = Math.min(width, height) * 0.43 / radius;
      projected = centered.map((point) => {
        const [x, y, z] = rotate(point);
        return { x: origin.x + x * scale, y: origin.y - y * scale, z };
      });

      for (const [index, face] of faces.entries()) {
        const [a, ...other] = face.map((vertex) => projected[vertex]);
        const palette = accents[index];
        context.beginPath();
        context.moveTo(a.x, a.y);
        for (const point of other) context.lineTo(point.x, point.y);
        context.closePath();
        context.fillStyle = highlightFace(index) ? palette.selected : palette.fill;
        context.fill();
      }

      for (const edge of edges.values()) {
        const [a, b] = edge.ends.map((index) => projected[index]);
        if (edge === shared && active?.kind === 'edge') {
          drawSegment(a, b, '#fff', 7);
          drawSegment(a, b, '#aa490f', 4);
        } else {
          drawSegment(a, b, edge === shared ? '#3e5891' : '#5773a6', edge === shared ? 2.5 : 1.5);
        }
      }

      for (const [index, face] of faces.entries()) {
        const [a, b, c] = face.map((vertex) => projected[vertex]);
        if (Math.abs(signedArea(a, b, c)) < 2300) continue;
        drawLabel(accents[index].label, (a.x + b.x + c.x) / 3, (a.y + b.y + c.y) / 3,
          accents[index].ink, 13, highlightFace(index) ? accents[index].selected : accents[index].fill);
      }

      for (const [index, point] of projected.entries()) {
        const selected = highlightVertex(index);
        context.beginPath();
        context.arc(point.x, point.y, selected ? 6 : 4.5, 0, Math.PI * 2);
        context.fillStyle = selected ? '#aa490f' : ink;
        context.fill();
        context.lineWidth = 1.6;
        context.strokeStyle = '#fff';
        context.stroke();
        const label = vertexLabel(point);
        drawLabel(String(index), label.x, label.y, selected ? '#8c3c0e' : ink, 14);
      }

      drawAxes();
    }

    function resize() {
      width = canvas.clientWidth;
      height = canvas.clientHeight;
      if (!width || !height) return;
      pixelRatio = window.devicePixelRatio || 1;
      canvas.width = Math.round(width * pixelRatio);
      canvas.height = Math.round(height * pixelRatio);
      draw();
    }

    function hit(event) {
      if (!projected.length) return null;
      const bounds = canvas.getBoundingClientRect();
      const point = { x: event.clientX - bounds.left - canvas.clientLeft,
        y: event.clientY - bounds.top - canvas.clientTop };
      const touch = event.pointerType === 'touch';
      let vertex = null;
      let nearest = touch ? 19 : 13;
      for (const [index, marker] of projected.entries()) {
        const label = vertexLabel(marker);
        const distance = Math.min(Math.hypot(point.x - marker.x, point.y - marker.y),
          Math.hypot(point.x - label.x, point.y - label.y) + 3);
        if (distance < nearest) {
          vertex = { kind: 'vertex', index };
          nearest = distance;
        }
      }
      if (vertex) return vertex;
      const [a, b] = shared.ends.map((index) => projected[index]);
      if (distanceToSegment(point, a, b) < (touch ? 11 : 8)) return { kind: 'edge', index: 0 };
      const index = faces.findIndex((face) => onFace(point, face.map((vertex) => projected[vertex])));
      return index < 0 ? null : { kind: 'face', index };
    }

    function preview(next) {
      canvas.style.cursor = next ? 'pointer' : 'grab';
      if (hovered?.kind === next?.kind && hovered?.index === next?.index) return;
      hovered = next;
      onPreview(next);
    }

    canvas.addEventListener('pointerdown', (event) => {
      if (drag || (event.pointerType === 'mouse' && event.button !== 0)) return;
      drag = { pointer: event.pointerId, x: event.clientX, y: event.clientY, yaw, pitch, moved: false };
      canvas.setPointerCapture(event.pointerId);
    });

    canvas.addEventListener('pointermove', (event) => {
      if (!drag) {
        if (event.pointerType !== 'touch') preview(hit(event));
        return;
      }
      if (event.pointerId !== drag.pointer) return;
      const dx = event.clientX - drag.x;
      const dy = event.clientY - drag.y;
      if (!drag.moved && Math.hypot(dx, dy) < 5) return;
      if (!drag.moved) {
        drag.moved = true;
        preview(null);
        canvas.style.cursor = 'grabbing';
      }
      yaw = drag.yaw + dx * 0.012;
      pitch = drag.pitch + dy * 0.012;
      draw();
    });

    canvas.addEventListener('pointerup', (event) => {
      if (event.pointerId !== drag?.pointer) return;
      const moved = drag.moved;
      drag = null;
      const target = hit(event);
      if (!moved) onSelect(target);
      preview(event.pointerType !== 'touch' && !moved ? target : null);
    });

    canvas.addEventListener('pointerleave', () => { if (!drag) preview(null); });
    canvas.addEventListener('lostpointercapture', (event) => {
      if (event.pointerId !== drag?.pointer) return;
      drag = null;
      preview(null);
    });

    canvas.addEventListener('keydown', (event) => {
      const turns = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
      if (!Object.hasOwn(turns, event.key)) return;
      event.preventDefault();
      const [x, y] = turns[event.key];
      yaw += x * 0.16;
      pitch += y * 0.16;
      preview(null);
      draw();
    });

    reset.addEventListener('click', () => {
      yaw = initialYaw;
      pitch = initialPitch;
      preview(null);
      draw();
    });

    new ResizeObserver(resize).observe(canvas);
    window.addEventListener('resize', resize);
    resize();

    return { setActive(target) { active = target; draw(); } };
  }

  window.mountIndexedMeshStage = mount;
})();
