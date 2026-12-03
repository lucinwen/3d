(() => {
  'use strict';

  const root = document.getElementById('pipeline-walkthrough');
  const board = root?.querySelector('.rp-canvas');
  const ctx = board?.getContext('2d');
  if (!ctx) return;

  const width = 36;
  const height = 26;
  const near = 0.7;
  const far = 8;
  const fy = 1 / Math.tan(52 * Math.PI / 360);
  const fx = fy * height / width;
  const mesh = [
    { name: 'A', ink: '#64e5e7', base: [86, 222, 227], translation: [0.10, 0.04, 0], offset: 0 },
    { name: 'B', ink: '#ffac73', base: [250, 159, 99], translation: [-0.06, -0.02, 0], offset: 3 },
  ];
  const positions = [
    [-0.94, -0.73, 2.10], [1.05, -0.66, 2.55], [-0.32, 1.03, 2.32],
    [-1.48, 0.69, 3.65], [-0.42, -1.20, 3.90], [1.55, 0.71, 4.25],
  ];
  const indices = [[0, 1, 2], [3, 4, 5]];
  const uvs = [[0, 0], [1, 0], [0.28, 1]];
  const state = { stage: 0, camera: 0, light: -30, depth: true, x: 17, y: 12 };
  const background = '#0b171f';
  const clearColor = [23, 41, 55];
  const gridInk = '#29424f';
  const captionInk = '#b4ced8';
  const activeInk = '#ffdc94';
  const full = { x: 108, y: 29, cell: 14 };
  const left = { x: 28, y: 93, cell: 8.75 };
  const right = { x: 377, y: 93, cell: 8.75 };
  const transformed = { x: 327, y: 63, cell: 9.8 };

  const stages = [
    {
      view: '空间中的相机与网格', title: '顶点按索引组装成面', note: '斜视示意 · 单位 m',
      explanation: '两组索引各选三个顶点。每个顶点还带着自己的 UV。相机前方两块面之间留有距离，投到屏幕上会部分重叠。',
      input: '点位置、UV、三角面索引', output: '带顶点属性的三角形 A、B',
    },
    {
      view: '从模型坐标到屏幕坐标', title: '先裁剪，再除以 w', note: '虚线标出裁剪前投影',
      explanation: '模型平移 M 给出世界位置，观察变换 V 减去相机位置。投影 P 给出齐次坐标。对三角面按裁剪平面切边，然后除以 w，再映射到画布。',
      input: '物体顶点、模型矩阵、相机', output: '屏幕顶点、z/w、1/w、UV',
    },
    {
      view: '像素中心的覆盖与插值', title: '同一像素可以收到多个片元', note: '重叠样本用淡紫色表示',
      explanation: '取每格中心 (X+0.5, Y+0.5)。用三角形边函数判断是否覆盖，并得到屏幕重心权重。UV 用 1/w 校正，窗口深度直接插值。',
      input: '屏幕三角形及顶点属性', output: '每个覆盖样本的 UV 与深度',
    },
    {
      view: '两张候选着色图', title: '用同一个 UV 找颜色，再加光照', note: '两块面分别着色',
      explanation: '用 UV 取程序棋盘的明暗，再乘材质颜色和简单漫反射系数。改变光向只会重算这里之后的颜色，覆盖和深度保持原值。',
      input: '片元 UV、面法线、光向', output: '每个候选片元的 RGB',
    },
    {
      view: '同时检查颜色与深度缓冲', title: '通过深度测试的片元写入缓冲', note: '灰阶深度 · 更暗表示更近',
      explanation: '先画 A，再画 B。检查候选深度是否小于该格已存深度。通过时一起更新颜色与深度。关闭测试时，这个实验让后提交的 B 覆盖 A。',
      input: '片元颜色、窗口深度、已有缓冲', output: '颜色缓冲、深度缓冲',
    },
    {
      view: '颜色缓冲放大输出', title: '最终像素来自整条管线', note: '36 × 26 · 每格一个像素',
      explanation: '屏幕只显示最后写进颜色缓冲的那个值。回到前面任一阶段，仍然能追踪选中的这一格及它的候选来源。',
      input: '完成写入的颜色缓冲', output: '显示的 36 × 26 像素图像',
    },
  ];

  const lookup = (name) => root.querySelector(`[data-pipeline-${name}]`);
  const refs = Object.fromEntries([
    'count', 'view', 'canvas-note', 'title', 'explanation', 'input', 'output', 'readout-title', 'readout',
    'prev', 'next', 'camera', 'camera-value', 'light', 'light-value', 'depth', 'reset', 'x', 'y',
  ].map((name) => [name, lookup(name)]));
  const buttons = Array.from(root.querySelectorAll('[data-pipeline-stage]'));
  const samples = root.querySelector('.rp-sample-controls');
  const flow = root.querySelector('.rp-flow');

  const clamp = (value, min, max) => Math.min(max, Math.max(min, value));
  const add = (a, b) => a.map((value, i) => value + b[i]);
  const subtract = (a, b) => a.map((value, i) => value - b[i]);
  const dot = (a, b) => a.reduce((total, value, i) => total + value * b[i], 0);
  const scale = (a, amount) => a.map((value) => amount * value);
  const norm = (a) => scale(a, 1 / Math.sqrt(dot(a, a)));
  const fixed = (value, digits = 3) => value.toFixed(digits).replace(/^-/u, '−');
  const values = (list, digits = 2) => `(${list.map((value) => fixed(value, digits)).join(', ')})`;
  const rgb = (color) => `rgb(${color.join(', ')})`;
  const sampleID = () => state.y * width + state.x;

  function cross(a, b) {
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  }

  function transform(position, uv, face) {
    const world = add(position, face.translation);
    const view = subtract(world, [state.camera, 0, 0]);
    const [x, y, z] = view;
    const clip = [fx * x, fy * y, (far / (far - near)) * (z - near), z];
    return { position, uv, world, view, clip };
  }

  const planes = [
    { test: ([x, , , w]) => w + x, name: '左' },
    { test: ([x, , , w]) => w - x, name: '右' },
    { test: ([, y, , w]) => w + y, name: '下' },
    { test: ([, y, , w]) => w - y, name: '上' },
    { test: ([, , z]) => z, name: '近' },
    { test: ([, , z, w]) => w - z, name: '远' },
  ];

  function clipPolygon(source) {
    let polygon = source;
    const crossed = [];
    for (const plane of planes) {
      if (polygon.length === 0) break;
      if (polygon.some(({ clip }) => plane.test(clip) < 0)) crossed.push(plane.name);
      const result = [];
      for (let i = 0; i < polygon.length; i += 1) {
        const next = polygon[i];
        const prev = polygon[(i + polygon.length - 1) % polygon.length];
        const dNext = plane.test(next.clip);
        const dPrev = plane.test(prev.clip);
        if ((dNext < 0) !== (dPrev < 0)) {
          const t = dPrev / (dPrev - dNext);
          const lerp = (a, b) => a.map((value, j) => value + (b[j] - value) * t);
          result.push({ clip: lerp(prev.clip, next.clip), uv: lerp(prev.uv, next.uv) });
        }
        if (dNext >= 0) result.push(next);
      }
      polygon = result;
    }
    return { polygon, crossed };
  }

  function viewport(vertex) {
    const invW = 1 / vertex.clip[3];
    const ndc = scale(vertex.clip.slice(0, 3), invW);
    return { ...vertex, ndc, invW, depth: ndc[2], xy: [(ndc[0] + 1) * width / 2, (1 - ndc[1]) * height / 2] };
  }

  function edge(a, b, point) {
    return (b[0] - a[0]) * (point[1] - a[1]) - (b[1] - a[1]) * (point[0] - a[0]);
  }

  function sampleTriangle(vertices, point) {
    const [a, b, c] = vertices.map(({ xy }) => xy);
    const area = edge(a, b, c);
    if (Math.abs(area) < 1e-9) return null;
    const weight = [edge(b, c, point), edge(c, a, point), edge(a, b, point)].map((value) => value / area);
    if (weight.some((value) => value < -1e-9)) return null;
    const rho = weight.map((value, i) => value * vertices[i].invW);
    const sum = rho.reduce((total, value) => total + value, 0);
    const uv = [0, 1].map((axis) => dot(rho, vertices.map((vertex) => vertex.uv[axis])) / sum);
    return { weight, uv, depth: clamp(dot(weight, vertices.map((vertex) => vertex.depth)), 0, 1) };
  }

  function samplePolygon(polygon, point) {
    for (let i = 1; i < polygon.length - 1; i += 1) {
      const sample = sampleTriangle([polygon[0], polygon[i], polygon[i + 1]], point);
      if (sample) return sample;
    }
    return null;
  }

  function frame() {
    const angle = state.light * Math.PI / 180;
    const light = [Math.sin(angle), 0, -Math.cos(angle)];
    const faces = mesh.map((face, i) => {
      const input = indices[i].map((index, j) => transform(positions[index], uvs[j], face));
      const { polygon, crossed } = clipPolygon(input);
      const [a, b, c] = input.map(({ world }) => world);
      const geometricNormal = norm(cross(subtract(c, a), subtract(b, a)));
      const normal = geometricNormal[2] > 0 ? scale(geometricNormal, -1) : geometricNormal;
      const diffuse = Math.max(0, dot(normal, light));
      return { ...face, input, polygon: polygon.map(viewport), crossed, normal, diffuse };
    });

    const raster = Array.from({ length: width * height }, (_, index) => {
      const point = [index % width + 0.5, Math.floor(index / width) + 0.5];
      let depth = 1;
      let winner = null;
      const candidates = faces.map((face) => {
        const fragment = samplePolygon(face.polygon, point);
        if (!fragment) return null;
        const dark = (Math.floor(fragment.uv[0] * 8) + Math.floor(fragment.uv[1] * 8)) % 2;
        const texture = dark ? 0.57 : 1;
        const light = 0.27 + 0.73 * face.diffuse;
        const color = face.base.map((channel) => Math.round(channel * light * texture));
        const pass = !state.depth || fragment.depth < depth;
        const candidate = { ...fragment, face, color, texture, pass, previousDepth: depth };
        if (pass) {
          winner = candidate;
          if (state.depth) depth = fragment.depth;
        }
        return candidate;
      });
      return { candidates, winner, depth };
    });
    return { faces, raster };
  }

  function line(a, b, color, size = 1) {
    ctx.beginPath();
    ctx.moveTo(...a);
    ctx.lineTo(...b);
    ctx.strokeStyle = color;
    ctx.lineWidth = size;
    ctx.stroke();
  }

  function path(points, color, fill, size = 2) {
    if (points.length === 0) return;
    ctx.beginPath();
    ctx.moveTo(...points[0]);
    points.slice(1).forEach((point) => ctx.lineTo(...point));
    ctx.closePath();
    if (fill) {
      ctx.fillStyle = fill;
      ctx.fill();
    }
    ctx.strokeStyle = color;
    ctx.lineWidth = size;
    ctx.stroke();
  }

  function label(value, x, y, color = captionInk, size = 19, align = 'left') {
    ctx.font = `600 ${size}px system-ui, "Microsoft YaHei", sans-serif`;
    ctx.textAlign = align;
    ctx.textBaseline = 'alphabetic';
    ctx.fillStyle = color;
    ctx.fillText(value, x, y);
  }

  function point(position, color, radius = 5) {
    ctx.beginPath();
    ctx.arc(...position, radius, 0, 2 * Math.PI);
    ctx.fillStyle = color;
    ctx.fill();
  }

  function arrow(a, b, color) {
    line(a, b, color, 1.5);
    const angle = Math.atan2(b[1] - a[1], b[0] - a[0]);
    for (const sign of [-1, 1]) {
      const arm = angle + sign * 0.55;
      line(b, [b[0] - 11 * Math.cos(arm), b[1] - 11 * Math.sin(arm)], color, 1.5);
    }
  }

  function scene({ faces }) {
    const iso = ([x, y, z]) => [135 + z * 95 + x * 36, 266 - y * 75 + x * 15 - z * 17];
    const baseline = -0.93;
    const eye = iso([state.camera, 0, 0]);
    for (let z = 0; z <= 5; z += 1) line(iso([-2.05, baseline, z]), iso([2.05, baseline, z]), '#253e4d');
    for (let x = -2; x <= 2; x += 0.5) line(iso([x, baseline, 0]), iso([x, baseline, 5]), '#253e4d');

    const plane = [[-0.67, 0.49], [0.67, 0.49], [0.67, -0.49], [-0.67, -0.49]];
    const rims = [1.12, 4.42].map((distance) => plane.map(([x, y]) => iso([state.camera + x * distance, y * distance, distance])));
    ctx.setLineDash([7, 7]);
    rims[1].forEach((end) => line(eye, end, '#527684', 1.3));
    path(rims[1], '#527684');
    ctx.setLineDash([]);
    path(rims[0], '#5f8491', '#67b5c015', 1.5);
    label('取景方向 +Z', 44, 182, '#91c1cf');
    arrow([104, 195], [eye[0] + 55, eye[1] - 31], '#91c1cf');

    [...faces].reverse().forEach((face) => {
      const corners = face.input.map(({ world }) => iso(world));
      corners.forEach(([x, y], i) => {
        const world = face.input[i].world;
        line([x, y], iso([world[0], baseline, world[2]]), `${face.ink}55`);
      });
      path(corners, face.ink, `${face.ink}40`, 2.6);
      corners.forEach(([x, y], i) => {
        point([x, y], face.ink, 4);
        label(`v${face.offset + i}`, x - 15, y - 12, face.ink, 16);
      });
      const [x, y] = scale(corners.reduce((total, corner) => add(total, corner), [0, 0]), 1 / 3);
      label(face.name, x, y + 9, face.ink, 30, 'center');
    });

    const cameraBody = [[-19, -10], [-4, -17], [15, -11], [15, 9], [-4, 17], [-19, 11]].map((p) => add(p, eye));
    path(cameraBody, '#cdf3fa', '#294b5a', 2);
    point(add([10, 0], eye), '#cdf3fa', 4);
    label('相机', eye[0] - 2, eye[1] + 45, '#e5f5fa', 19, 'center');

    const o = [42, 393];
    arrow(o, [88, 393], '#a1b9c4');
    arrow(o, [42, 349], '#a1b9c4');
    arrow(o, [65, 417], '#a1b9c4');
    label('Z', 95, 398, captionInk, 15);
    label('Y', 35, 342, captionInk, 15);
    label('X', 68, 420, captionInk, 15);
  }

  function bounds(box, fill = '#111f2b') {
    const { x, y, cell } = box;
    ctx.fillStyle = fill;
    ctx.fillRect(x, y, width * cell, height * cell);
    ctx.strokeStyle = '#728e9c';
    ctx.lineWidth = 1.4;
    ctx.strokeRect(x - 1, y - 1, width * cell + 2, height * cell + 2);
  }

  function pixel(box, x, y, color) {
    ctx.fillStyle = color;
    ctx.fillRect(box.x + x * box.cell, box.y + y * box.cell, box.cell + 0.1, box.cell + 0.1);
  }

  function grid(box) {
    const { x, y, cell } = box;
    for (let col = 1; col < width; col += 1) line([x + col * cell, y], [x + col * cell, y + height * cell], gridInk, 0.7);
    for (let row = 1; row < height; row += 1) line([x, y + row * cell], [x + width * cell, y + row * cell], gridInk, 0.7);
  }

  function highlight(box, crosshair = false) {
    const x = box.x + box.cell * state.x;
    const y = box.y + box.cell * state.y;
    const pad = 2;
    ctx.lineWidth = 4.5;
    ctx.strokeStyle = background;
    ctx.strokeRect(x - pad, y - pad, box.cell + pad * 2, box.cell + pad * 2);
    ctx.lineWidth = 2;
    ctx.strokeStyle = activeInk;
    ctx.strokeRect(x - pad, y - pad, box.cell + pad * 2, box.cell + pad * 2);
    if (crosshair) point([x + box.cell / 2, y + box.cell / 2], activeInk, 2.4);
  }

  function faceOutline(box, faces, originals = false) {
    [...faces].reverse().forEach((face) => {
      const screen = (source) => source.map(({ xy }) => add([box.x, box.y], scale(xy, box.cell)));
      if (originals && face.crossed.length > 0) {
        ctx.setLineDash([6, 5]);
        path(screen(face.input.map(viewport)), `${face.ink}9a`, null, 1.5);
        ctx.setLineDash([]);
      }
      const points = screen(face.polygon);
      path(points, face.ink, originals ? `${face.ink}36` : null, 2.15);
      if (originals) points.forEach((corner) => point(corner, face.ink, 3.3));
    });
  }

  function projection(data) {
    const x = 54;
    const stack = [
      ['模型空间', '顶点位置'], ['世界空间', '模型平移 M'], ['相机空间', '相机变换 V'],
      ['裁剪空间', '透视投影 P'], ['NDC → 屏幕', '裁剪 → 除 w → 视口'],
    ];
    stack.forEach(([space, step], i) => {
      const y = 72 + i * 70;
      point([34, y - 8], i === 4 ? activeInk : mesh[0].ink, 4.4);
      label(space, x, y, '#e6f3f7', 22);
      label(step, x, y + 25, captionInk, 16);
      if (i < stack.length - 1) arrow([34, y + 4], [34, y + 47], '#4c6a78');
    });
    label('视口边界', transformed.x, 41, '#e6f3f7', 19);
    bounds(transformed);
    grid(transformed);
    faceOutline(transformed, data.faces, true);
    label('四周边界对应 NDC 的 x、y = ±1', transformed.x, 353, captionInk, 16);
    const clipped = data.faces.filter((face) => face.crossed.length);
    if (clipped.length) label(`已裁剪 ${clipped.map(({ name }) => name).join('、')}`, transformed.x, 382, activeInk, 18);
    else label('移动相机以触发边界裁剪', transformed.x, 382, captionInk, 17);
  }

  function colorGrid(box, data, colorFor, fill) {
    bounds(box, fill);
    data.raster.forEach((sample, index) => {
      const color = colorFor(sample);
      if (color) pixel(box, index % width, Math.floor(index / width), color);
    });
  }

  function coverage(data) {
    colorGrid(full, data, ({ candidates: [a, b] }) => {
      if (a && b) return '#786b9d';
      if (a) return '#226d78';
      if (b) return '#805239';
      return null;
    });
    grid(full);
    data.raster.forEach(({ candidates }, index) => {
      if (candidates[0] || candidates[1]) {
        const x = full.x + (index % width + 0.5) * full.cell;
        const y = full.y + (Math.floor(index / width) + 0.5) * full.cell;
        point([x, y], '#e5f3f58b', 1.9);
      }
    });
    faceOutline(full, data.faces);
    highlight(full, true);
    label('0', 93, 44, captionInk, 15);
    label('X →', 547, 420, captionInk, 18);
    label('Y ↓', 50, 74, captionInk, 18);
  }

  function twoPanels(data, first, second) {
    [first, second].forEach(({ title, subtitle, color, fill }, index) => {
      const box = index ? right : left;
      label(title, box.x, 64, '#e6f3f7', 22);
      colorGrid(box, data, color, fill);
      highlight(box);
      label(subtitle, box.x, 354, captionInk, 16);
    });
  }

  function fragmentColors(data) {
    twoPanels(data, ...[0, 1].map((index) => ({
      title: `${mesh[index].name} 的候选颜色`, subtitle: 'UV 棋盘 × 材质 × 光照',
      color: ({ candidates }) => candidates[index] ? rgb(candidates[index].color) : null,
    })));
    label('同一格可以同时有 A、B 两个颜色', 28, 400, activeInk, 19);
  }

  function depthBuffers(data) {
    twoPanels(data, {
      title: '颜色缓冲', subtitle: '最终写入的颜色', fill: rgb(clearColor),
      color: ({ winner }) => winner ? rgb(winner.color) : null,
    }, {
      title: '深度缓冲', subtitle: '深度值 [0, 1]，背景初始值为 1', fill: '#c0cad0',
      color: ({ depth }) => {
        const grey = Math.round(depth * 185);
        return depth < 1 ? `rgb(${grey}, ${grey}, ${grey})` : null;
      },
    });
    label(state.depth ? 'A → B · 较小深度胜出' : 'A → B · 后提交的颜色覆盖', 28, 400, activeInk, 19);
  }

  function image(data) {
    colorGrid(full, data, ({ winner }) => winner ? rgb(winner.color) : null, rgb(clearColor));
    highlight(full);
    label('颜色缓冲 · 像素放大', 108, 420, captionInk, 18);
    label('36 × 26', 612, 420, captionInk, 18, 'right');
  }

  const draws = [scene, projection, coverage, fragmentColors, depthBuffers, image];

  function rows(element, entries) {
    element.replaceChildren(...entries.map(([term, description]) => {
      const div = document.createElement('div');
      const dt = document.createElement('dt');
      const dd = document.createElement('dd');
      dt.textContent = term;
      dd.textContent = description;
      div.append(dt, dd);
      return div;
    }));
  }

  function inspector(data) {
    const [a, b] = data.faces;
    if (state.stage === 0) return ['追踪 A 的 v₀', [
      ['模型位置', `${values(a.input[0].position)} m`], ['模型平移', `${values(a.translation)} m`],
      ['A · 索引', `[${indices[0].join(', ')}]`], ['B · 索引', `[${indices[1].join(', ')}]`],
      ['v₀ · UV', values(a.input[0].uv)],
    ]];
    if (state.stage === 1) {
      const vertex = viewport(a.input[0]);
      const clippedVertex = planes.some(({ test }) => test(vertex.clip) < 0);
      return ['追踪 A 的原始顶点 v₀', [
        ['世界', values(vertex.world)], ['相机', values(vertex.view)], ['齐次裁剪', values(vertex.clip)],
        ...(clippedVertex ? [['v₀ 去留', '越界，裁剪后舍弃此顶点']] : [
          ['NDC', values(vertex.ndc)], ['屏幕', values(vertex.xy)],
        ]),
        ['裁剪', [a, b].map((face) => `${face.name} ${face.crossed.length ? face.crossed.join('、') + '平面 / ' : ''}${face.polygon.length} 顶点`).join(' · ')],
      ]];
    }

    const { candidates, winner, depth } = data.raster[sampleID()];
    const sample = `像素 (${state.x}, ${state.y})`;
    if (state.stage === 2) return [sample, candidates.flatMap((item, i) => item ? [
      [`${item.face.name} · 权重`, values(item.weight)],
      ['UV / 深度', `${values(item.uv)} / ${fixed(item.depth)}`],
    ] : [[mesh[i].name, '未覆盖']])];
    if (state.stage === 3) return [sample, candidates.flatMap((item, i) => item ? [
      [`${item.face.name} · 光照`, `max(0, N·L) = ${fixed(item.face.diffuse)}`],
      ['纹理明度', fixed(item.texture, 2)],
      ['候选 RGB', values(item.color, 0)],
    ] : [[mesh[i].name, '无片元']])];
    if (state.stage === 4) return [sample, [
      ...candidates.map((item, i) => [mesh[i].name, item
        ? (state.depth ? `${fixed(item.depth)} ${item.pass ? '<' : '≥'} ${fixed(item.previousDepth)} · ${item.pass ? '通过' : '拒绝'}` : `${fixed(item.depth)} · 跳过测试，写颜色`)
        : '无片元']),
      ['颜色来源', winner ? winner.face.name : '背景'], ['最终深度', fixed(depth)],
    ]];
    return [sample, [['颜色来源', winner ? winner.face.name : '背景'],
      ['RGB', values(winner ? winner.color : clearColor, 0)], ['缓冲深度', fixed(depth)]]];
  }

  function render() {
    const stage = stages[state.stage];
    const data = frame();
    const [readoutTitle, readout] = inspector(data);
    for (const name of ['view', 'title', 'explanation', 'input', 'output']) refs[name].textContent = stage[name];
    refs.count.textContent = `${String(state.stage + 1).padStart(2, '0')} / 06`;
    refs['canvas-note'].textContent = stage.note;
    refs['readout-title'].textContent = readoutTitle;
    rows(refs.readout, readout);
    refs['camera-value'].textContent = `${fixed(state.camera, 2)} m`;
    refs['light-value'].textContent = `${fixed(state.light, 0)}°`;
    refs.x.value = state.x;
    refs.y.value = state.y;
    refs.prev.disabled = state.stage === 0;
    refs.next.disabled = state.stage === stages.length - 1;
    for (const [i, button] of buttons.entries()) {
      if (i === state.stage) button.setAttribute('aria-current', 'step');
      else button.removeAttribute('aria-current');
    }
    samples.hidden = state.stage < 2;
    board.toggleAttribute('data-sampling', state.stage >= 2);
    board.setAttribute('aria-label', `${stage.view}。${stage.note}。数值见紧邻面板。`);
    ctx.fillStyle = background;
    ctx.fillRect(0, 0, board.width, board.height);
    draws[state.stage](data);
  }

  function go(index) {
    state.stage = clamp(index, 0, stages.length - 1);
    render();
  }

  buttons.forEach((button, index) => button.addEventListener('click', () => go(index)));
  flow.addEventListener('keydown', (event) => {
    const directions = { ArrowLeft: state.stage - 1, ArrowRight: state.stage + 1, Home: 0, End: stages.length - 1 };
    if (!(event.key in directions)) return;
    event.preventDefault();
    go(directions[event.key]);
    buttons[state.stage].focus();
  });
  refs.prev.addEventListener('click', () => go(state.stage - 1));
  refs.next.addEventListener('click', () => go(state.stage + 1));
  refs.camera.addEventListener('input', () => { state.camera = refs.camera.valueAsNumber / 100; render(); });
  refs.light.addEventListener('input', () => { state.light = refs.light.valueAsNumber; render(); });
  refs.depth.addEventListener('change', () => { state.depth = refs.depth.checked; render(); });
  for (const [axis, size] of [['x', width], ['y', height]]) {
    refs[axis].addEventListener('change', () => {
      const n = refs[axis].valueAsNumber;
      if (Number.isFinite(n)) state[axis] = clamp(Math.trunc(n), 0, size - 1);
      render();
    });
  }
  refs.reset.addEventListener('click', () => {
    Object.assign(state, { camera: 0, light: -30, depth: true, x: 17, y: 12 });
    refs.camera.value = 0;
    refs.light.value = -30;
    refs.depth.checked = true;
    render();
  });
  board.addEventListener('click', (event) => {
    if (state.stage < 2) return;
    const rect = board.getBoundingClientRect();
    const x = (event.clientX - rect.left) * board.width / rect.width;
    const y = (event.clientY - rect.top) * board.height / rect.height;
    const boxes = state.stage === 2 || state.stage === 5 ? [full] : [left, right];
    for (const box of boxes) {
      const col = Math.floor((x - box.x) / box.cell);
      const row = Math.floor((y - box.y) / box.cell);
      if (col < 0 || col >= width || row < 0 || row >= height) continue;
      state.x = col;
      state.y = row;
      render();
      break;
    }
  });

  render();
  root.querySelector('.rp-interactive').hidden = false;
})();
