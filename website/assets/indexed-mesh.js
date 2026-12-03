(() => {
  'use strict';

  const root = document.getElementById('indexed-mesh-explorer');
  if (!root || typeof window.mountIndexedMeshStage !== 'function') return;

  const rows = [...root.querySelectorAll('[data-mesh-kind]')].map((button) => ({
    button,
    kind: button.dataset.meshKind,
    index: Number(button.dataset.meshIndex),
  }));
  const values = (kind) => rows.filter((row) => row.kind === kind)
    .map(({ button }) => button.dataset.meshValues.split(' ').map(Number));
  const vertices = values('vertex');
  const faces = values('face');
  const sharedEdge = faces[0].filter((index) => faces[1].includes(index));
  const faceName = (index) => `面 ${String.fromCharCode(65 + index)}`;
  const readout = root.querySelector('[data-mesh-readout]');
  const labels = (indexes) => indexes.join('、');
  const canvas = root.querySelector('.indexed-mesh-canvas');
  const corners = [...root.querySelectorAll('[data-mesh-corner]')];
  let selected = { kind: 'face', index: 0 };
  let previewed = null;
  let rendered = null;

  function description({ kind, index }) {
    if (kind === 'face') {
      const corners = labels(faces[index]);
      return `${faceName(index)} 给出编号 ${corners}。去 vertices 取这三行的坐标，再把三个点围成一个三角形。`;
    }
    if (kind === 'vertex') {
      const usedBy = faces.flatMap((indices, face) => indices.includes(index) ? [faceName(face)] : []);
      return `顶点 ${index} 放在 (${vertices[index].join(', ')})。${labels(usedBy)}用到这个点，都从 vertices 的第 ${index} 行取坐标。`;
    }
    const [a, b] = sharedEdge;
    return `面 A 和面 B 都用编号 ${a} 和 ${b}，都指向 vertices 的同两行。两面沿图中的这条对角线接在一起。`;
  }

  function isLinked(row, target) {
    if (target.kind === 'face') return row.kind === 'vertex' && faces[target.index].includes(row.index);
    if (target.kind === 'vertex') return row.kind === 'face' && faces[row.index].includes(target.index);
    return row.kind === 'face' || row.kind === 'vertex' && sharedEdge.includes(row.index);
  }

  function render() {
    const target = previewed ?? selected;
    for (const row of rows) {
      const active = row.kind === target.kind && row.index === target.index;
      const pressed = row.kind === selected.kind && row.index === selected.index;
      row.button.classList.toggle('is-active', active);
      row.button.classList.toggle('is-linked', isLinked(row, target));
      row.button.setAttribute('aria-pressed', String(pressed));
    }
    if (rendered?.kind === target.kind && rendered.index === target.index) return;
    rendered = target;
    const referenced = target.kind === 'vertex' ? [target.index] : target.kind === 'edge' ? sharedEdge : [];
    for (const corner of corners) {
      corner.classList.toggle('is-reference', referenced.includes(Number(corner.dataset.meshCorner)));
    }
    stage.setActive(target);
    readout.textContent = description(target);
  }

  function preview(target) {
    previewed = target;
    render();
  }

  function select(target) {
    if (!target) {
      preview(null);
      return;
    }
    selected = target;
    previewed = null;
    render();
  }

  canvas.hidden = false;
  const stage = window.mountIndexedMeshStage(root, { vertices, faces, onPreview: preview, onSelect: select });
  if (!stage) {
    canvas.hidden = true;
    return;
  }
  root.querySelector('.indexed-mesh-static').hidden = true;
  root.querySelector('.indexed-mesh-tools').hidden = false;
  root.querySelector('.indexed-mesh-help').hidden = false;
  for (const row of rows) {
    const { button, kind, index } = row;
    const target = { kind, index };
    button.disabled = false;
    button.addEventListener('pointerenter', (event) => {
      if (event.pointerType === 'mouse') preview(target);
    });
    button.addEventListener('pointerleave', () => preview(null));
    button.addEventListener('focus', () => preview(target));
    button.addEventListener('blur', () => preview(null));
    button.addEventListener('click', () => select(target));
  }
  render();
})();
