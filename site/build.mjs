import { createHash } from 'node:crypto';
import { existsSync } from 'node:fs';
import { cp, mkdir, readFile, readdir, realpath, rm, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { zipSync } from 'fflate';
import { readCurriculum } from './curriculum.mjs';
import { diagramFigure, escape, makeRenderer } from './markdown.mjs';
import { launchBrowser, localServer } from './browser.mjs';
import { visualLabs } from './visual-labs.mjs';
import { originalRecord, readWebArchive } from './web-archive.mjs';

const home = await realpath(path.dirname(fileURLToPath(import.meta.url)));
const root = path.dirname(home);
const out = path.join(home, 'dist');
const assets = path.join(out, 'assets');
const stateLabel = {
  original: '网页原回复', partial: '网页原回复 + 补写', unverified: '网页原文待取得',
  ready: '续写讲义', planned: '规划中', missing: '网页原文待取得'
};
const webArchive = await readWebArchive(process.env.ACADEMY_WEB_ARCHIVE_DIR, process.env.ACADEMY_PREVIOUS_ARCHIVE_DIR);
const lessons = await readCurriculum(root);
const ordered = lessons.flatMap((course) => course.lessons);
for (const lesson of ordered) {
  lesson.original = webArchive?.lessons.get(lesson.number);
  if (lesson.original) lesson.state = lesson.original.missingBeginning ? 'partial' : 'original';
  else if (lesson.number <= 25 && lesson.file) lesson.state = 'unverified';
}
const collectedFiles = new Map();
const diagrams = new Map();
const prefix24 = path.join(root, 'lessons', 'supplement-24-reconstructed-opening.md');
const foundations = path.join(root, 'lessons', 'foundations');
const foundationPath = (lesson) => path.join(foundations, String(lesson.number).padStart(2, '0') + '.md');
const visuals = [
  [138, 2903, 'character-three-quarter', '角色的前三分之四视角', '中性 A 姿势的原创三维角色，从斜前方展示头肩体积、躯干与手脚轮廓。'],
  [223, 2253, 'cottage-environment', '风格化游戏场景', '用木构小屋和地台示范可读轮廓，以及屋顶、墙面和环境模块的材质分区。'],
  [236, 6001, 'silhouette-visual-hull', '轮廓体交叠示意', '多个视角的轮廓向三维空间反投影，结合相交约束得到体积近似。此为概念示意。'],
  [1288, 12106, 'quality-dashboard', '资产质量看板示意', '指标卡、质量维度、趋势和待复核队列同屏呈现。版式用于讨论，看板数据为示意。']
];
const mapLabels = ['图形学与资产', '生成与重建', '数据生产与 QA', '模型评测', '游戏技术美术', 'Agent 工程'];
const mapIdeas = ['几何、拓扑、UV、材质', '多视图、隐式场、3DGS', '采集、标注、血缘、合成', '基准、指标、人评、统计', '骨骼、蒙皮、动画、引擎', '工具、状态、验收、恢复'];
const render = makeRenderer();

function page(title, main, pageClass) {
  return '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">' +
    '<meta name="viewport" content="width=device-width,initial-scale=1">' +
    '<meta name="referrer" content="no-referrer">' +
    '<meta name="description" content="面向 3D AI Data、模型评测与技术美术的系统课程。">' +
    '<title>' + escape(title) + '</title><link rel="stylesheet" href="assets/katex/katex.min.css">' +
    '<link rel="stylesheet" href="assets/reader.css">' +
    (webArchive ? '<link rel="stylesheet" href="assets/vendor/katex/katex.min.css">' +
      '<link rel="stylesheet" href="assets/web-archive.css">' : '') +
    '<script src="assets/reader.js" defer></script></head>' +
    '<body class="' + pageClass + '"><a class="skip" href="#main">跳到主要内容</a>' +
    '<header class="topbar"><div><a class="brand" href="index.html">3D AI Data Academy</a>' +
    '<nav aria-label="页眉"><a href="index.html#course-map">课程地图</a><a href="fundamentals.html">基础手册</a><a href="visual-labs.html">交互图解</a>' +
    '<a href="https://github.com/lucinwen/3d" rel="noreferrer">课程仓库</a></nav></div></header>' +
    main + '<footer class="footer"><span>3D AI Data Academy</span><a href="index.html#catalog">课程目录</a></footer>' +
    (webArchive ? '<dialog id="original-image-viewer" aria-label="查看大图"><button type="button">关闭</button><img alt=""></dialog>' : '') +
    '</body></html>\n';
}

function lessonName(lesson) {
  return '第 ' + lesson.number + ' 讲 · ' + lesson.title;
}

function available(lesson) {
  return Boolean(lesson && (lesson.original || lesson.file || existsSync(foundationPath(lesson))));
}

function courseMap() {
  return '<section class="course-map" id="course-map" aria-labelledby="map-heading"><div class="section-header"><h2 id="map-heading">课程地图</h2>' +
    '<a href="visual-labs.html">打开交互图解</a></div><ol>' + lessons.map((course, index) => {
      const items = course.lessons;
      const range = items[0].number + '–' + items.at(-1).number;
      return '<li class="map-course" data-course="' + course.number + '"><a href="#course-' + course.number +
        '"><span class="map-range"><b>0' + course.number + '</b>第 ' + range + ' 讲</span><strong>' +
        mapLabels[index] + '</strong><span>' + mapIdeas[index] + '</span></a></li>';
    }).join('') + '</ol></section>';
}

function indexPage() {
  const next = ordered.find((lesson) => lesson.state === 'ready') ?? ordered.findLast((lesson) => lesson.file);
  const knowledgeMapImage = 'assets/visual/ai-3d-evaluation-knowledge-map.png';
  const groups = lessons.map((course) => '<section class="course" id="course-' + course.number + '">' +
    '<header><span>课程 0' + course.number + '</span><h2>' + escape(course.title) + '</h2><p>' +
    escape(course.purpose) + '</p></header><ol>' + course.lessons.map((lesson) => {
      const number = String(lesson.number).padStart(2, '0');
      const content = '<span class="lesson-number">' + number + '</span><span class="lesson-name"><strong>' +
        escape(lesson.title) + '</strong><span>' + escape(lesson.coverage) + '</span></span>' +
        '<span class="state state-' + lesson.state + '">' + stateLabel[lesson.state] + '</span>';
      const row = available(lesson) ? '<a href="' + lesson.route + '">' + content + '</a>' : '<div>' + content + '</div>';
      return '<li class="lesson-row">' + row + '</li>';
    }).join('') + '</ol></section>').join('');
  return page('3D AI Data Academy · 课程目录', '<main id="main"><section class="intro"><div>' +
    '<p class="intro-kicker">51 讲系统课程</p><h1>3D AI Data<span>从资产到工程</span></h1>' +
    '<p class="intro-description">用三维资产、数据与评测案例，串起建模、技术美术到 Agent 工程的完整路径。</p>' +
    '<div class="intro-actions"><a class="button primary" id="resume" href="' + next.route + '">阅读第 ' +
    next.number + ' 讲</a><a class="button secondary" href="fundamentals.html">零基础起步</a></div></div>' +
    '<div class="intro-art"><img src="assets/visual/course-hero.webp" alt="" width="1500" height="1000" fetchpriority="high"></div></section>' +
    '<section class="knowledge-map" id="knowledge-map" aria-labelledby="knowledge-map-heading">' +
    '<div class="section-header"><h2 id="knowledge-map-heading">生成与评测知识地图</h2><span>点击图片查看原图</span></div>' +
    '<a href="' + knowledgeMapImage + '" target="_blank" rel="noopener"><img src="' + knowledgeMapImage +
    '" width="2240" height="2736" loading="lazy" decoding="async" alt="AI 3D 从文本或图像输入，经生成或重建得到三维表示，再按需加工成可交付资产。评测制定测试协议，检查几何、外观与语义、多视图一致性和生产可用性，再定位失败并做回归复测。"></a></section>' +
    courseMap() +
    '<div id="catalog" class="catalog"><div class="catalog-toolbar"><h2>课程目录</h2>' +
    '<label class="search">搜索讲次与主题<input type="search" id="lesson-search" placeholder="如：Chamfer、Rigging、第 26 讲"></label></div>' +
    (webArchive ? '<p class="web-coverage">' + (webArchive.completeThrough === 25 ?
      '第 1–25 讲收录可取得的 ChatGPT 原回复，并附第 24 讲补写前段与四幅补绘。' :
      '第 1–23 讲来自已核验的 ChatGPT 分享快照。第 24、25 讲网页原文待取得。') +
      '第 26–51 讲是后续编写的课程。</p>' +
      '<div class="archive-links"><a href="web-context.html">课程前置回复及补充</a><a href="web-archive-report.json">网页原文核验</a></div>' :
      '<p class="web-coverage">本构建未导入网页原回复。第 1–25 讲中的现有文件为仓库留存讲义。</p>') +
    '<p id="search-feedback" class="search-feedback" role="status" hidden></p>' +
    groups + '</div></main>', 'index-page');
}

function registerDiagram(source) {
  const drawing = source.replaceAll('\r\n', '\n').replace(/(?:\\n)+[ \t\n]*$/, '\n').trimEnd();
  const id = 'diagram-' + createHash('sha256').update(drawing).digest('hex').slice(0, 16);
  if (!diagrams.has(id)) diagrams.set(id, { source, drawing });
  return id;
}

function resolveLink(href, origin) {
  if (/^[a-z][a-z0-9+.-]*:/i.test(href) || href.startsWith('#')) return href;
  const [encoded, fragment] = href.split('#');
  let local;
  try { local = path.resolve(path.dirname(origin), decodeURIComponent(encoded)); } catch { return href; }
  if (!local.startsWith(root + path.sep) || !existsSync(local)) return href;
  const relative = path.relative(root, local).replaceAll(path.sep, '/');
  const guide = /^lessons\/foundations\/(\d{2})\.md$/.exec(relative);
  if (guide) {
    const target = ordered.find((unit) => unit.number === Number(guide[1]));
    if (available(target)) return target.route + '#' + (fragment || 'foundation-entry');
  }
  const lesson = ordered.find((unit) => 'lessons/' + unit.file === relative);
  if (lesson) return lesson.route + (fragment ? '#' + fragment : '');
  if (!/\.[a-z0-9]+$/i.test(local)) return 'https://github.com/lucinwen/3d/tree/main/' + relative;
  const target = 'downloads/' + relative;
  collectedFiles.set(target, local);
  return target.split('/').map(encodeURIComponent).join('/') + (fragment ? '#' + fragment : '');
}

async function labLinks(lessonNumber, origin) {
  const folder = 'lesson' + String(lessonNumber).padStart(2, '0');
  const relativeDir = 'examples/' + folder;
  const directory = path.join(root, relativeDir);
  if (!existsSync(path.join(directory, 'README.md'))) return '';
  const readme = resolveLink('../' + relativeDir + '/README.md', origin);
  const guideLink = '<a href="' + readme + '">工程实验</a>';
  if (lessonNumber < 26) return guideLink;

  const entries = (await readdir(directory, { withFileTypes: true }))
    .filter((entry) => entry.isFile() && (entry.name === 'README.md' || /\.(?:py|json|obj|txt|blend)$/.test(entry.name)))
    .map((entry) => entry.name)
    .sort();
  const files = await Promise.all(entries.map(async (name) => {
    const relative = relativeDir + '/' + name;
    const source = path.join(directory, name);
    collectedFiles.set('downloads/' + relative, source);
    return [relative, await readFile(source)];
  }));
  const archive = 'downloads/examples/' + folder + '.zip';
  await mkdir(path.dirname(path.join(out, archive)), { recursive: true });
  await writeFile(path.join(out, archive), zipSync(Object.fromEntries(files), { mtime: new Date(2000, 0, 1) }));
  return guideLink + '<a href="' + archive + '" download>下载实验 ZIP</a>';
}

async function historicalFoundation(lesson) {
  const source = foundationPath(lesson);
  if (!existsSync(source)) return null;
  const env = { diagram: registerDiagram, mathErrors: [], formulaCount: 0,
    headingPrefix: 'foundation-section-', foundationAnchors: true, resolveLink: (href) => resolveLink(href, source) };
  const content = render(await readFile(source, 'utf8'), env);
  const original = lesson.original ? '<a href="#reply-' + lesson.original.primary.index + '">跳到网页原回复</a>' : '';
  return {
    ...content, env,
    html: '<section class="lesson-body foundation-sheet" aria-labelledby="lesson-foundation-title">' +
      '<div class="supplement-notice"><b id="lesson-foundation-title">从底层开始 · 第 ' + lesson.number +
      ' 讲导读</b>' + original + '</div>' + content.html + '</section>'
  };
}

function learningSteps(outline) {
  const links = [
    ['foundation-entry', '先懂概念'],
    ['foundation-example', '跟着算一遍'],
    ['foundation-check', '检查是否理解']
  ].filter(([id]) => outline.some((item) => item.id === id));
  if (!links.length) return '';
  return '<nav class="foundation-steps" aria-label="从底层开始的阅读路径">' +
    links.map(([id, label], index) => '<a href="#' + id + '"><b aria-hidden="true">0' + (index + 1) +
      '</b><span>' + label + '</span></a>').join('') + '</nav>';
}

async function lessonPage(lesson) {
  if (lesson.original) return originalPage(lesson);
  if (!lesson.file) {
    const guide = await historicalFoundation(lesson);
    const notice = '<p class="source-notice">当前构建提供本讲导读。网页原回复需要导入对话归档。</p>';
    await writeFile(path.join(out, lesson.route), coursePage(lesson, lessonName(lesson), guide.outline, '', notice + guide.html));
    return { lesson: lesson.number, headings: guide.outline.length, formulas: guide.env.formulaCount,
      mathErrors: guide.env.mathErrors, auxiliaryDiagrams: 0, foundations: guide.outline.filter((item) => item.id.startsWith('foundation-') && !item.id.startsWith('foundation-section-')).length };
  }
  const origin = path.join(root, 'lessons', lesson.file);
  const raw = await readFile(origin, 'utf8');
  const body = raw.replace(/^# .+\r?\n/, '');
  const sourceTitle = /^# (.+)$/m.exec(raw)?.[1]?.trim() ?? lessonName(lesson);
  const source = resolveLink('../lessons/' + lesson.file, origin);
  const rawTarget = 'downloads/lessons/' + lesson.file;
  if (source === lesson.route) collectedFiles.set(rawTarget, origin);
  const env = { diagram: registerDiagram, mathErrors: [], formulaCount: 0,
    foundationAnchors: lesson.number >= 26, resolveLink: (href) => resolveLink(href, origin) };
  const guide = lesson.number <= 25 ? await historicalFoundation(lesson) : null;
  const { outline, html } = render(body, env);
  const fullOutline = [...(guide?.outline ?? []), ...outline];
  const labLink = await labLinks(lesson.number, origin);
  const archiveDir = path.join(root, 'archive', 'lessons', String(lesson.number).padStart(2, '0'), 'assets');
  const flowFiles = [];
  for (const directory of [archiveDir, path.dirname(archiveDir)]) {
    if (existsSync(directory)) {
      for (const file of (await readdir(directory)).filter((name) => name.endsWith('.mmd'))) {
        flowFiles.push(path.join(directory, file));
      }
    }
  }
  const preexistingDiagrams = new Set(diagrams.keys());
  const extra = [];
  for (const file of flowFiles) {
    const id = registerDiagram(await readFile(file, 'utf8'));
    if (preexistingDiagrams.has(id) && html.includes(id)) continue;
    extra.push(diagramFigure(id, '本讲工程流程图'));
  }
  const htmlPage = coursePage(lesson, sourceTitle, fullOutline,
    labLink + '<a href="' + escape(rawTarget) + '">' + (lesson.number <= 25 ? '下载仓库留存讲义' : '下载续写讲义') + '</a>',
    (lesson.number <= 25 ? '<p class="source-notice">当前显示仓库留存讲义。网页 GPT 回复的完整原文尚未取得。</p>' : '') +
    (guide?.html ?? '') + '<article class="lesson-body">' + (extra.length ? '<details class="extra-diagram"><summary>课程流程图</summary>' +
      extra.join('') + '</details>' : '') + html + '</article>');
  await writeFile(path.join(out, lesson.route), htmlPage);
  return { lesson: lesson.number, headings: fullOutline.length, formulas: env.formulaCount + (guide?.env.formulaCount ?? 0),
    mathErrors: [...env.mathErrors, ...(guide?.env.mathErrors ?? [])], auxiliaryDiagrams: extra.length,
    foundations: fullOutline.filter((item) => ['foundation-entry', 'foundation-example', 'foundation-check'].includes(item.id)).length };
}

function coursePage(lesson, sourceTitle, outline, links, content) {
  const picker = '<label class="lesson-navigator"><span>跳转到讲次</span><select aria-label="跳转到讲次"><option value="">请选择讲次</option>' +
    lessons.map((course) => '<optgroup label="' + escape(course.title) + '">' + course.lessons.map((item) =>
      '<option value="' + item.route + '"' + (item.number === lesson.number ? ' selected' : '') +
      (available(item) ? '' : ' disabled') + '>' + escape(lessonName(item)) + '</option>').join('') + '</optgroup>').join('') + '</select></label>';
  const toc = '<nav aria-label="本讲目录"><ol>' + outline.filter((item) => [1, 2, 3].includes(item.level)).map((item) =>
    '<li class="depth-' + item.level + '"><a href="#' + escape(item.id) + '">' + escape(item.label) + '</a></li>').join('') + '</ol></nav>';
  const previous = ordered.find((item) => item.number === lesson.number - 1);
  const next = ordered.find((item) => item.number === lesson.number + 1);
  function adjacent(item, name) {
    if (!item) return '';
    const label = '<span>' + name + '</span><strong>' + escape(lessonName(item)) + '</strong>';
    return available(item) ? '<a href="' + item.route + '">' + label + '</a>' : '<div>' + label + '</div>';
  }

  return page(sourceTitle + ' · 3D AI Data Academy',
    '<main id="main" data-lesson="' + lesson.number + '" data-lesson-title="' + escape(lesson.title) + '"' +
    (lesson.number >= 26 ? ' data-guided-lesson' : '') + '>' +
    '<header class="lesson-hero" data-course="' + lesson.course + '"><div class="reading-meta"><nav aria-label="所在位置"><a href="index.html#course-map">课程地图</a>' +
    '<span aria-hidden="true">/</span><a href="index.html#course-' + lesson.course + '">' + mapLabels[lesson.course - 1] + '</a></nav>' + picker + '</div>' +
    '<p class="lesson-position">第 ' + lesson.number + ' 讲 <span aria-hidden="true">/</span> 51</p>' +
    '<h1>' + escape(sourceTitle) + '</h1><p>' + escape(lesson.coverage) + '</p>' +
    '<div class="lesson-tools"><span class="state state-' + lesson.state + '">' + stateLabel[lesson.state] + '</span>' +
    links + ([33, 35].includes(lesson.number) ? '<a href="visual-labs.html#lab-' + lesson.number + '">交互图解</a>' : '') + '</div>' + learningSteps(outline) + '</header>' +
    '<div class="reader"><aside class="lesson-outline"><h2>本讲目录</h2>' + toc + '</aside>' +
    '<div class="lesson-content"><details class="mobile-toc"><summary>本讲目录</summary>' + toc + '</details>' +
    content +
    '<nav class="sequential" aria-label="相邻讲次">' + adjacent(previous, '上一讲') + adjacent(next, '下一讲') +
    '</nav></div></div></main>', 'lesson-page');
}

function findReplacement(record) {
  const item = visuals.find(([order]) => order === record.sourceOrder);
  if (!item) return null;
  const [, offset, filename, title, description] = item;
  const source = record.images.find(({ id, localPath }) => !localPath && id.endsWith(':image-unresolved:' + offset + ':1'));
  return source ? { id: source.id, path: 'assets/visual/' + filename + '.webp', title, description } : null;
}

function fallbackFigures(record) {
  const replacement = findReplacement(record);
  if (!replacement) return '';
  const { id, path: image, title, description } = replacement;
    return '<figure class="visual-fallback" data-resource-ref="' + escape(id) + '">' +
    '<a href="' + image + '" data-lightbox><img src="' + image + '" alt="' + escape(description) +
    '" width="1402" height="1122" loading="lazy" decoding="async"></a>' +
    '<figcaption><strong>补绘 · ' + escape(title) + '</strong><span>' + escape(description) + '</span></figcaption></figure>';
}

async function originalPage(lesson) {
  const { primary, progress, missingBeginning } = lesson.original;
  const title = missingBeginning ? '合成数据与数据增强' :
    primary.outline.find(({ level }) => level === 1)?.label ?? lessonName(lesson);
  const origin = path.join(root, 'lessons', lesson.file ?? 'README.md');
  let supplemental = '';
  if (missingBeginning && lesson.file) {
    const target = 'downloads/lessons/' + lesson.file;
    collectedFiles.set(target, origin);
    supplemental = '<a href="' + escape(target) + '" download>下载同主题仓库讲义</a>';
  }
  const links = '<a href="' + escape(primary.path) + '" download>下载网页原文</a>' +
    '<a href="' + escape(webArchive.shareUrl) + '" rel="noreferrer">打开原分享</a>' +
    (lesson.number === 23 && webArchive.previous ?
      '<a href="' + escape(webArchive.previous.path) + '" download>下载旧快照版本</a>' : '') +
    supplemental + await labLinks(lesson.number, origin);
  const related = progress.length ? '<details class="web-progress"><summary>同讲网页进度消息（' + progress.length + ' 条）</summary>' +
    progress.map(({ fragment }) => fragment).join('') + '</details>' : '';
  const env = { diagram: registerDiagram, mathErrors: [], formulaCount: 0, resolveLink: (href) => resolveLink(href, prefix24) };
  let opening = '';
  let openingOutline = [];
  if (missingBeginning) {
    const source = await readFile(prefix24, 'utf8');
    const prefix = render(source, env);
    const download = resolveLink('supplement-24-reconstructed-opening.md', prefix24);
    openingOutline = prefix.outline;
    opening = '<section id="lesson24-supplement" class="lesson-body lesson-supplement">' +
      '<div class="supplement-notice"><b>补写讲义 · 1 至 2.8 节</b><a href="' + escape(download) + '" download>下载补写稿</a></div>' +
      prefix.html + '</section><p class="original-resumes">网页原回复 · 从 2.9 节接续</p>';
  }
  const guide = await historicalFoundation(lesson);
  const outline = [...(guide?.outline ?? []), ...openingOutline, ...primary.outline];
  const body = (guide?.html ?? '') + opening + '<div class="lesson-body web-original">' + related + primary.fragment + fallbackFigures(primary) + '</div>';
  await writeFile(path.join(out, lesson.route), coursePage(lesson, title, outline, links, body));
  return {
    lesson: lesson.number, headings: outline.length, formulas: primary.formulas + env.formulaCount + (guide?.env.formulaCount ?? 0),
    mathErrors: [...env.mathErrors, ...(guide?.env.mathErrors ?? [])], auxiliaryDiagrams: 0,
    foundations: guide?.outline.filter((item) => ['foundation-entry', 'foundation-example', 'foundation-check'].includes(item.id)).length ?? 0,
    original: { ...originalRecord(primary), missingBeginning },
    ...(missingBeginning ? { authoredOpening: { headings: openingOutline.length, formulas: env.formulaCount } } : {})
  };
}

async function writeOriginalSources() {
  if (!webArchive) return;
  await webArchive.copyTo(out);
  const contextBody = '<main id="main" class="web-context"><div class="lesson-content">' +
    '<header class="lesson-hero"><h1>课程前置回复及补充</h1><p>这里按网页顺序保留正式课程重排前的教学与答疑，以及第 10 讲后的仓库资料说明。</p>' +
    '<div class="lesson-tools"><a href="' + escape(webArchive.shareUrl) + '" rel="noreferrer">打开完整分享快照</a></div></header>' +
    '<div class="lesson-body web-original">' + webArchive.context.map((record) => record.fragment + fallbackFigures(record)).join('') + '</div></div></main>';
  await writeFile(path.join(out, 'web-context.html'), page('课程前置回复及补充', contextBody, 'lesson-page'));
  const { bytes: previousBytes, ...previous } = webArchive.previous ?? {};
  const evidence = {
    shareUrl: webArchive.shareUrl, sourceSha256: webArchive.sourceSha256,
    sourceRange: [1, webArchive.completeThrough], originalLessons: [...webArchive.lessons].map(([lesson, { primary, progress, missingBeginning }]) => ({
      lesson, reply: originalRecord(primary), progress: progress.map(originalRecord), missingBeginning
    })),
    additionalReplies: webArchive.context.map(originalRecord),
    teachingSupplements: {
      opening: webArchive.lessons.get(24)?.missingBeginning ? 'downloads/lessons/supplement-24-reconstructed-opening.md' : null,
      images: [...webArchive.lessons.values()].map(({ primary }) => primary).concat(webArchive.context)
        .map(findReplacement).filter(Boolean).map(({ id: resourceId, title, path }) =>
          ({ resourceId, title, path, basis: 'generated teaching illustration' }))
    },
    ...(previousBytes ? { previous } : {}),
    unavailable: webArchive.completeThrough === 25 ?
      [{ lesson: 24, reason: 'visible-merged-reply-and-first-source-fragment-both-start-at-2.9' }] :
      [{ lesson: 24, reason: 'share-snapshot-stops-at-23' }, { lesson: 25, reason: 'share-snapshot-stops-at-23' }]
  };
  await writeFile(path.join(out, 'web-archive-report.json'), JSON.stringify(evidence, null, 2) + '\n');
  return evidence;
}

async function buildDiagrams() {
  if (!diagrams.size) return [];
  const server = await localServer(path.join(home, 'node_modules', 'mermaid', 'dist'), { fallback: '<!doctype html>' });
  let browser;
  const errors = [];
  try {
    browser = await launchBrowser();
    const page = await browser.newPage();
    await page.route('**/*', (route) => route.request().url().startsWith(server.url) ? route.continue() : route.abort());
    await page.goto(server.url);
    await page.evaluate(async () => {
      const { default: mermaid } = await import('/mermaid.esm.min.mjs');
      mermaid.initialize({ startOnLoad: false, securityLevel: 'strict', theme: 'neutral', htmlLabels: false });
      window.courseMermaid = mermaid;
    });
    for (const [id, { source, drawing }] of diagrams) {
      await writeFile(path.join(assets, id + '.mmd'), source);
      let svg;
      try {
        const rendered = await page.evaluate(async ([id, text]) => window.courseMermaid.render(id, text), [id, drawing]);
        svg = rendered.svg;
        const viewBox = /^<svg\b[^>]*\bviewBox="([^"]+)"/.exec(svg)?.[1];
        const width = Number(viewBox?.split(/\s+/)[2]);
        if (width > 0 && Number.isFinite(width)) {
          svg = svg.replace(/^(<svg\b[^>]*?) width="100%"/, '$1 width="' + width + '"');
        }
      } catch (error) {
        const description = error.message.split('\n')[0];
        errors.push({ id, description });
        svg = '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="80" role="img" aria-label="图示编译失败">' +
          '<text x="15" y="45">图示编译失败。原始 Mermaid 源仍可读取。</text></svg>';
      }
      await writeFile(path.join(assets, id + '.svg'), svg);
    }
    return errors;
  } finally {
    await browser?.close();
    await server.close();
  }
}

if (existsSync(out) && await realpath(out) !== out) throw new Error('Unexpected output directory');
await rm(out, { recursive: true, force: true });
await mkdir(assets, { recursive: true });
await cp(path.join(home, 'src'), assets, { recursive: true });
const katex = path.join(home, 'node_modules', 'katex');
await mkdir(path.join(assets, 'katex'));
await cp(path.join(katex, 'dist', 'katex.min.css'), path.join(assets, 'katex', 'katex.min.css'));
await cp(path.join(katex, 'dist', 'fonts'), path.join(assets, 'katex', 'fonts'), { recursive: true });
if (existsSync(path.join(katex, 'LICENSE'))) await cp(path.join(katex, 'LICENSE'), path.join(assets, 'katex', 'LICENSE'));
await writeFile(path.join(out, 'index.html'), indexPage());
await writeFile(path.join(out, 'visual-labs.html'), page('交互图解 · 3D AI Data Academy', visualLabs(), 'visual-page'));
const handbook = path.join(foundations, 'handbook.md');
const handbookEnv = { diagram: registerDiagram, mathErrors: [], formulaCount: 0, resolveLink: (href) => resolveLink(href, handbook) };
const handbookBody = render(await readFile(handbook, 'utf8'), handbookEnv);
await writeFile(path.join(out, 'fundamentals.html'), page('基础手册 · 3D AI Data Academy',
  '<main id="main" class="visual-labs"><header class="lesson-hero"><nav aria-label="所在位置"><a href="index.html#course-map">课程地图</a></nav>' +
  '<h1>基础手册</h1><p>从任意一讲遇到的概念返回这里，补齐算式、单位、坐标和证据。</p></header>' +
  '<article class="lesson-body handbook-body">' + handbookBody.html + '</article></main>', 'visual-page'));
await writeFile(path.join(out, 'README.md'), '# 3D AI Data 课程阅读版\n\n解压整个目录后，用浏览器打开 `index.html`。正文、公式、已取得的图片和实验文件可离线查看。外部引用链接需要联网。\n\n' +
  (webArchive ? '网页原文的覆盖范围、缺失与校验值见 `web-archive-report.json`。第 26–51 讲为逐章重写的续写讲义。每讲提供跟算示例、工程实验和迁移题。\n' : '此构建包含仓库讲义。\n') +
  '课程构建结果见 `build-report.json`。\n');
const verifiedLessons = [];
for (const lesson of ordered.filter(available)) verifiedLessons.push(await lessonPage(lesson));
for (const [target, source] of collectedFiles) {
  const file = path.join(out, target);
  await mkdir(path.dirname(file), { recursive: true });
  await cp(source, file);
}
const webSources = await writeOriginalSources();
const diagramErrors = await buildDiagrams();
const summary = {
  curriculum: ordered.length, rendered: verifiedLessons.length, diagrams: diagrams.size, diagramErrors,
  originalLessons: webSources?.originalLessons.length ?? 0,
  originalSourceMathFallbacks: webSources?.originalLessons.reduce((sum, { reply }) => sum + reply.mathFallbacks, 0) ?? 0,
  foundationLessons: verifiedLessons.filter((lesson) => lesson.foundations === 3).length,
  handbookFormulas: handbookEnv.formulaCount,
  mathErrors: verifiedLessons.reduce((sum, lesson) => sum + lesson.mathErrors.length, handbookEnv.mathErrors.length),
  formulas: verifiedLessons.reduce((sum, lesson) => sum + lesson.formulas, 0), lessons: verifiedLessons
};
await writeFile(path.join(out, 'build-report.json'), JSON.stringify(summary, null, 2) + '\n');
console.log(JSON.stringify({ ...summary, lessons: undefined }, null, 2));
