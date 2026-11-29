import { createHash } from 'node:crypto';
import { existsSync } from 'node:fs';
import { cp, mkdir, readFile, readdir, realpath, rm, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { zipSync } from 'fflate';
import { readCurriculum } from './curriculum.mjs';
import { diagramFigure, escape, makeRenderer } from './markdown.mjs';
import { launchBrowser, localServer } from './browser.mjs';

const home = await realpath(path.dirname(fileURLToPath(import.meta.url)));
const root = path.dirname(home);
const out = path.join(home, 'dist');
const assets = path.join(out, 'assets');
const stateLabel = { taught: '已授课 · 待验收', ready: '讲义可读', planned: '规划中', missing: '历史稿待补' };
const lessons = await readCurriculum(root);
const ordered = lessons.flatMap((course) => course.lessons);
const collectedFiles = new Map();
const diagrams = new Map();
const render = makeRenderer();

function page(title, main, pageClass) {
  return '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">' +
    '<meta name="viewport" content="width=device-width,initial-scale=1">' +
    '<meta name="referrer" content="no-referrer">' +
    '<meta name="description" content="面向 3D AI Data、模型评测与技术美术的系统课程。">' +
    '<title>' + escape(title) + '</title><link rel="stylesheet" href="assets/katex/katex.min.css">' +
    '<link rel="stylesheet" href="assets/reader.css"><script src="assets/reader.js" defer></script></head>' +
    '<body class="' + pageClass + '"><a class="skip" href="#main">跳到主要内容</a>' +
    '<header class="topbar"><div><a class="brand" href="index.html">3D AI Data Academy</a>' +
    '<nav aria-label="页眉"><a href="index.html#catalog">课程目录</a>' +
    '<a href="https://github.com/lucinwen/3d" rel="noreferrer">课程仓库</a></nav></div></header>' +
    main + '<footer class="footer"><span>3D AI Data Academy</span><a href="index.html#catalog">课程目录</a></footer></body></html>\n';
}

function lessonName(lesson) {
  return '第 ' + lesson.number + ' 讲 · ' + lesson.title;
}

function indexPage() {
  const available = ordered.filter((lesson) => lesson.file).length;
  const next = ordered.find((lesson) => lesson.state === 'ready') ?? ordered.findLast((lesson) => lesson.file);
  const groups = lessons.map((course) => '<section class="course" id="course-' + course.number + '">' +
    '<header><span>课程 ' + course.number + '</span><h2>' + escape(course.title) + '</h2><p>' +
    escape(course.purpose) + '</p></header><ol>' + course.lessons.map((lesson) => {
      const number = String(lesson.number).padStart(2, '0');
      const content = '<span class="lesson-number">' + number + '</span><span class="lesson-name"><strong>' +
        escape(lesson.title) + '</strong><span>' + escape(lesson.coverage) + '</span></span>' +
        '<span class="state state-' + lesson.state + '">' + stateLabel[lesson.state] + '</span>';
      const row = lesson.file ? '<a href="' + lesson.route + '">' + content + '</a>' : '<div>' + content + '</div>';
      return '<li class="lesson-row">' + row + '</li>';
    }).join('') + '</ol></section>').join('');
  return page('3D AI Data Academy · 课程目录', '<main id="main"><section class="intro"><div>' +
    '<p>三维数据、模型评测与技术美术</p><h1>3D AI Data<br>系统课程</h1>' +
    '<p class="intro-description">从三维资产与生成模型到可复现的评测、生产验收和 Agent 工程。</p>' +
    '<div class="intro-actions"><a class="button primary" id="resume" href="' + next.route + '">阅读第 ' +
    next.number + ' 讲</a><a class="button secondary" href="#catalog">浏览课程</a></div></div>' +
    '<dl class="intro-stats"><div><dt>课程</dt><dd>6</dd></div><div><dt>知识单元</dt><dd>51</dd></div>' +
    '<div><dt>可阅读讲义</dt><dd>' + available + '</dd></div></dl></section>' +
    '<div id="catalog" class="catalog"><div class="catalog-toolbar"><h2>课程目录</h2>' +
    '<label class="search">搜索讲次与主题<input type="search" id="lesson-search" placeholder="如：Chamfer、Rigging、第 26 讲"></label></div>' +
    '<p id="search-feedback" class="search-feedback" role="status" hidden></p>' +
    '<nav class="course-jumps" aria-label="跳到课程">' + lessons.map((course) =>
      '<a href="#course-' + course.number + '">' + escape(course.title) + '</a>').join('') + '</nav>' +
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
    .filter((entry) => entry.isFile() && (entry.name === 'README.md' || /\.(?:py|json)$/.test(entry.name)))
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

async function lessonPage(lesson) {
  const origin = path.join(root, 'lessons', lesson.file);
  const raw = await readFile(origin, 'utf8');
  const body = raw.replace(/^# .+\r?\n/, '');
  const sourceTitle = /^# (.+)$/m.exec(raw)?.[1]?.trim() ?? lessonName(lesson);
  const source = resolveLink('../lessons/' + lesson.file, origin);
  const rawTarget = 'downloads/lessons/' + lesson.file;
  if (source === lesson.route) collectedFiles.set(rawTarget, origin);
  const env = { diagram: registerDiagram, mathErrors: [], formulaCount: 0, resolveLink: (href) => resolveLink(href, origin) };
  const { outline, html } = render(body, env);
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
  const toc = '<nav aria-label="本讲目录"><ol>' + outline.filter((item) => [1, 2, 3].includes(item.level)).map((item) =>
    '<li class="depth-' + item.level + '"><a href="#' + item.id + '">' + escape(item.label) + '</a></li>').join('') + '</ol></nav>';
  const previous = ordered.find((item) => item.number === lesson.number - 1);
  const next = ordered.find((item) => item.number === lesson.number + 1);
  function adjacent(item, name) {
    if (!item) return '';
    const label = '<span>' + name + '</span><strong>' + escape(lessonName(item)) + '</strong>';
    return item.file ? '<a href="' + item.route + '">' + label + '</a>' : '<div>' + label + '</div>';
  }

  const htmlPage = page(sourceTitle + ' · 3D AI Data Academy',
    '<main id="main" data-lesson="' + lesson.number + '" data-lesson-title="' + escape(lesson.title) + '">' +
    '<header class="lesson-hero"><nav aria-label="所在位置"><a href="index.html#catalog">课程目录</a>' +
    '<span>/</span><a href="index.html#course-' + lesson.course + '">课程 ' + lesson.course + '</a></nav>' +
    '<h1>' + escape(sourceTitle) + '</h1><p>' + escape(lesson.coverage) + '</p>' +
    '<div class="lesson-tools"><span class="state state-' + lesson.state + '">' + stateLabel[lesson.state] + '</span>' +
    labLink + '<a href="' + escape(rawTarget) + '">Markdown 原文</a></div></header>' +
    '<div class="reader"><aside class="lesson-outline"><h2>本讲目录</h2>' + toc + '</aside>' +
    '<div class="lesson-content"><details class="mobile-toc"><summary>本讲目录</summary>' + toc + '</details>' +
    '<article class="lesson-body">' + (extra.length ? '<details class="extra-diagram"><summary>课程流程图</summary>' +
      extra.join('') + '</details>' : '') + html + '</article>' +
    '<nav class="sequential" aria-label="相邻讲次">' + adjacent(previous, '上一讲') + adjacent(next, '下一讲') +
    '</nav></div></div></main>', 'lesson-page');
  await writeFile(path.join(out, lesson.route), htmlPage);
  return { lesson: lesson.number, headings: outline.length, formulas: env.formulaCount, mathErrors: env.mathErrors, auxiliaryDiagrams: extra.length };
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
const verifiedLessons = [];
for (const lesson of ordered.filter((unit) => unit.file)) verifiedLessons.push(await lessonPage(lesson));
for (const [target, source] of collectedFiles) {
  const file = path.join(out, target);
  await mkdir(path.dirname(file), { recursive: true });
  await cp(source, file);
}
const diagramErrors = await buildDiagrams();
const summary = {
  curriculum: ordered.length, rendered: verifiedLessons.length, diagrams: diagrams.size, diagramErrors,
  mathErrors: verifiedLessons.reduce((sum, lesson) => sum + lesson.mathErrors.length, 0),
  formulas: verifiedLessons.reduce((sum, lesson) => sum + lesson.formulas, 0), lessons: verifiedLessons
};
await writeFile(path.join(out, 'build-report.json'), JSON.stringify(summary, null, 2) + '\n');
console.log(JSON.stringify({ ...summary, lessons: undefined }, null, 2));
