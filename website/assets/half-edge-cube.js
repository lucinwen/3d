(() => {
  'use strict';

  const root = document.getElementById('half-edge-cube');
  const canvas = root?.querySelector('.half-edge-canvas');
  const context = canvas?.getContext('2d');
  if (!context) return;

  const points = {
    A: [-.5, .5, .5], B: [.5, .5, .5], C: [.5, .5, -.5], D: [-.5, .5, -.5],
    E: [-.5, -.5, .5], F: [.5, -.5, .5], G: [.5, -.5, -.5], H: [-.5, -.5, -.5],
  };
  const faces = [
    { id: 'top', name: '顶面', corners: ['A', 'B', 'C', 'D'], normal: [0, 1, 0], fill: '#e4edf9' },
    { id: 'front', name: '前面', corners: ['B', 'A', 'E', 'F'], normal: [0, 0, 1], fill: '#e8edf8' },
    { id: 'right', corners: ['C', 'B', 'F', 'G'], normal: [1, 0, 0], fill: '#d9e2f2' },
    { id: 'left', corners: ['A', 'D', 'H', 'E'], normal: [-1, 0, 0], fill: '#d9e2f2' },
    { id: 'back', corners: ['D', 'C', 'G', 'H'], normal: [0, 0, -1], fill: '#e8edf8' },
    { id: 'bottom', name: '底面', corners: ['E', 'H', 'G', 'F'], normal: [0, -1, 0], fill: '#e4edf9' },
  ];
  const highlights = {
    top: { fill: '#c6dcff', stroke: '#254e9d' },
    front: { fill: '#ffe0cd', stroke: '#aa491d' },
    bottom: { fill: '#c5e9df', stroke: '#176958' },
  };
  const steps = [
    '先选顶面的 A → B。这条记录还记着两件事：沿顶面下一条是 B → C，跨过这条棱则找到前面的 B → A。',
    '沿顶面到达 B 后，接着走 B → C。换了一条棱，所在面仍是顶面。',
    '跨过 A–B 后，读到前面的 B → A。这条箭头走的是同一条完整的棱，方向反过来了。',
    '底面在立方体的另一端，虚线描出被挡住的底面。要从顶面到底面，可以先跨到前面，再从前面的下棱跨过去。',
  ];
  const records = ['顶面 · A → B', '顶面 · B → C', '前面 · B → A', '顶面 → 前面 → 底面'];
  const buttons = [...root.querySelectorAll('[data-half-step]')];
  const readout = root.querySelector('[data-half-readout]');
  const record = root.querySelector('[data-half-record]');
  const reset = root.querySelector('[data-half-reset]');
  const spatial = root.querySelector('.half-edge-spatial');
  const initialYaw = -.54;
  const initialPitch = .47;
  let width = 0;
  let height = 0;
  let ratio = 1;
  let yaw = initialYaw;
  let pitch = initialPitch;
  let step = 0;
  let drag;

  function rotate([x, y, z]) {
    const depth = z * Math.cos(yaw) - x * Math.sin(yaw);
    return [x * Math.cos(yaw) + z * Math.sin(yaw),
      y * Math.cos(pitch) - depth * Math.sin(pitch),
      y * Math.sin(pitch) + depth * Math.cos(pitch)];
  }

  function path(polygon, close = false) {
    context.beginPath();
    context.moveTo(polygon[0].x, polygon[0].y);
    for (const point of polygon.slice(1)) context.lineTo(point.x, point.y);
    if (close) context.closePath();
  }

  function line(a, b, color, lineWidth) {
    path([a, b]);
    context.strokeStyle = color;
    context.lineWidth = lineWidth;
    context.stroke();
  }

  function text(label, position, color, size = 14, outline = '#fff') {
    context.font = `700 ${size}px system-ui, sans-serif`;
    context.textAlign = 'center';
    context.textBaseline = 'middle';
    context.lineWidth = 3;
    context.strokeStyle = outline;
    context.strokeText(label, position.x, position.y);
    context.fillStyle = color;
    context.fillText(label, position.x, position.y);
  }

  function center(polygon) {
    return { x: polygon.reduce((sum, point) => sum + point.x, 0) / polygon.length,
      y: polygon.reduce((sum, point) => sum + point.y, 0) / polygon.length };
  }

  function mix(a, b, amount) {
    return { x: a.x + (b.x - a.x) * amount, y: a.y + (b.y - a.y) * amount };
  }

  function arrow(from, to, faceCenter, color) {
    // Inset each arrow toward the center of its own face so the common ridge remains visible.
    const a = mix(mix(from, to, .15), faceCenter, .27);
    const b = mix(mix(from, to, .84), faceCenter, .27);
    const length = Math.hypot(b.x - a.x, b.y - a.y);
    if (length < 10) return;
    const x = (b.x - a.x) / length;
    const y = (b.y - a.y) / length;
    const tail = Math.min(12, length * .34);
    const base = { x: b.x - x * tail, y: b.y - y * tail };
    line(a, base, '#fff', 7);
    line(a, base, color, 4);
    path([b, { x: base.x - y * 5, y: base.y + x * 5 }, { x: base.x + y * 5, y: base.y - x * 5 }], true);
    context.fillStyle = color;
    context.strokeStyle = '#fff';
    context.lineWidth = 2;
    context.stroke();
    context.fill();
  }

  function draw() {
    if (!width || !height) return;
    const scale = Math.min(width, height) * .48;
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    context.clearRect(0, 0, width, height);
    context.lineCap = 'round';
    context.lineJoin = 'round';

    const projection = Object.fromEntries(Object.entries(points).map(([id, point]) => {
      const [x, y, z] = rotate(point);
      return [id, { x: width / 2 + x * scale, y: height / 2 - y * scale, z }];
    }));
    const activeFaces = ['top'];
    if (step === 2) activeFaces.push('front');
    if (step === 3) activeFaces.push('bottom');
    const walls = faces.map((face) => {
      const polygon = face.corners.map((id) => projection[id]);
      const depth = polygon.reduce((sum, point) => sum + point.z, 0) / polygon.length;
      return { ...face, polygon, depth, midpoint: center(polygon), visible: rotate(face.normal)[2] > .005 };
    });

    const visibleWalls = walls.filter((wall) => wall.visible).sort((a, b) => a.depth - b.depth);
    for (const face of visibleWalls) {
      path(face.polygon, true);
      context.fillStyle = activeFaces.includes(face.id) ? highlights[face.id].fill : face.fill;
      context.fill();
      context.strokeStyle = '#59739e';
      context.lineWidth = 1.5;
      context.stroke();
    }

    for (const id of activeFaces) {
      const face = walls.find((wall) => wall.id === id);
      if (face.visible) continue;
      const paint = highlights[id];
      context.save();
      path(face.polygon, true);
      context.fillStyle = paint.fill;
      context.globalAlpha = .57;
      context.fill();
      context.globalAlpha = 1;
      context.setLineDash([5, 5]);
      context.strokeStyle = paint.stroke;
      context.lineWidth = 2;
      context.stroke();
      context.restore();
    }

    if (step !== 3) {
      const { A, B } = projection;
      line(A, B, '#fff', 6);
      line(A, B, '#263b67', 3.2);
      arrow(A, B, walls[0].midpoint, '#254e9d');
      if (step === 1) arrow(B, projection.C, walls[0].midpoint, '#aa491d');
      if (step === 2) arrow(B, A, walls[1].midpoint, highlights.front.stroke);
      for (const id of ['A', 'B']) {
        const point = projection[id];
        context.beginPath();
        context.arc(point.x, point.y, 4.5, 0, Math.PI * 2);
        context.fillStyle = '#263b67';
        context.fill();
        context.strokeStyle = '#fff';
        context.lineWidth = 1.5;
        context.stroke();
        const x = point.x - width / 2;
        const y = point.y - height / 2;
        const distance = Math.max(1, Math.hypot(x, y));
        text(id, { x: point.x + x * 15 / distance, y: point.y + y * 15 / distance }, '#263b67');
      }
    }

    for (const id of step < 2 ? ['top', 'front'] : activeFaces) {
      const face = walls.find((wall) => wall.id === id);
      if (!face.visible && !activeFaces.includes(id)) continue;
      const paint = highlights[id];
      text(face.name, face.midpoint, activeFaces.includes(id) ? paint.stroke : '#4c6285', 14,
        activeFaces.includes(id) ? paint.fill : face.fill);
    }
  }

  function resize() {
    width = canvas.clientWidth;
    height = canvas.clientHeight;
    if (!width || !height) return;
    ratio = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
    draw();
  }

  function setStep(next) {
    step = next;
    root.dataset.halfCurrent = String(step);
    for (const button of buttons) button.setAttribute('aria-pressed', String(Number(button.dataset.halfStep) === step));
    readout.textContent = steps[step];
    record.textContent = records[step];
    if (step === 3) spatial.open = true;
    draw();
  }

  function setAngle(nextYaw, nextPitch) {
    yaw = nextYaw;
    pitch = Math.max(-1.45, Math.min(1.45, nextPitch));
    draw();
  }

  for (const button of buttons) button.addEventListener('click', () => setStep(Number(button.dataset.halfStep)));
  reset?.addEventListener('click', () => setAngle(initialYaw, initialPitch));
  canvas.addEventListener('pointerdown', (event) => {
    if (drag || event.button !== 0) return;
    drag = { id: event.pointerId, x: event.clientX, y: event.clientY, yaw, pitch };
    canvas.style.cursor = 'grabbing';
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener('pointermove', (event) => {
    if (event.pointerId !== drag?.id) return;
    setAngle(drag.yaw + (event.clientX - drag.x) * .012, drag.pitch + (event.clientY - drag.y) * .012);
  });
  canvas.addEventListener('lostpointercapture', (event) => {
    if (event.pointerId !== drag?.id) return;
    drag = null;
    canvas.style.cursor = 'grab';
  });
  canvas.addEventListener('keydown', (event) => {
    const turns = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
    if (!Object.hasOwn(turns, event.key)) return;
    event.preventDefault();
    const [x, y] = turns[event.key];
    setAngle(yaw + x * .16, pitch + y * .16);
  });

  canvas.hidden = false;
  if (reset) reset.hidden = false;
  for (const button of buttons) button.hidden = false;
  const tools = root.querySelector('[data-half-tools]');
  const fallback = root.querySelector('[data-half-fallback]');
  if (tools) tools.hidden = false;
  if (fallback) fallback.hidden = true;
  readout.hidden = false;
  setStep(0);
  new ResizeObserver(resize).observe(canvas);
  window.addEventListener('resize', resize);
  resize();
})();
