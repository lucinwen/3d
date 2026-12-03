import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile, writeFile, mkdir, copyFile, readdir, rm } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { makeRenderer, escape as e } from '../markdown.mjs';

const here = fileURLToPath(new URL('.', import.meta.url));
export const web = fileURLToPath(new URL('../../website/', import.meta.url));
export const catalog = JSON.parse(await readFile(path.join(here, 'catalog.json'), 'utf8'));
const figures = JSON.parse(await readFile(path.join(here, 'figures.json'), 'utf8'));
assert.deepEqual(catalog.map(x => x.id), Array.from({length:13}, (_, j) => String(j + 1).padStart(2, '0')));
export const fileOf = x => x.id + '-' + x.slug + '.html';
export const lessonOf = n => 'lesson-' + String(n).padStart(2, '0') + '.html';
const byNumber = n => catalog[n - 1];
const packs = {
  A:'几何、配准和拟合', B:'生成模型与三维证据', C:'表面细节与材质',
  D:'发片生产', E:'角色制作与引擎交付', F:'工具工程与应用研发'
};
const fromTopic = (x, prefix = '') => `<a href="${prefix + fileOf(x)}">${x.id} · ${e(x.title)}</a>`;
const hub = '<a href="index.html">补课目录</a>';
const verification = '<a href="verification.html">验收与复跑</a>';
const header = '<a class="wb-skip" href="#main">跳到正文</a><header class="wb-header"><a href="../index.html">3D AI Data Academy</a><nav aria-label="页眉">' + hub + '<a href="../role-map.html">岗位地图</a><a href="../learning-gaps.html">知识缺口</a><a href="../hairdeck.html">HairDeck 专题</a></nav></header>';
const footer = '<footer class="wb-footer"><a href="../index.html#catalog">返回 51 讲</a>' + hub + verification + '<a href="../learning-gaps.html">查看原始缺口</a></footer>';
const wrap = (title, body) => '<!doctype html>\n<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><title>' + e(title) + ' · 3D AI Data Academy</title><link rel="stylesheet" href="../assets/katex/katex.min.css"><link rel="stylesheet" href="../assets/role-workbench/workbench.css"><link rel="stylesheet" href="supplement.css"></head><body class="wb">' + header + body + footer + '</body></html>\n';
const hero = (tag, title, question) => `<header class="wb-hero"><div><p class="sup-kicker">${e(tag)}</p><h1>${e(title)}</h1><p class="sup-dek">${e(question)}</p></div></header>`;
const render = makeRenderer();

export async function build(root = path.join(web, 'supplements')) {
  const rendered = [];
  const reports = [];
  for (const x of catalog) {
    const filename = x.id + '-' + x.slug + '.md';
    const raw = await readFile(path.join(here, 'topics', filename), 'utf8');
    const heading = raw.match(/^# ([^\n]+)\r?\n/);
    assert.ok(heading && raw.trim().length > 1600, filename + ' needs a title and full content');
    const env = {headingPrefix:'topic-' + x.id + '-', formulaCount:0, mathErrors:[],
      diagram: () => { throw new Error('Use a static image or text diagram in ' + filename); },
      resolveLink: href => href.replace(/^(lesson-\d\d\.html|hairdeck\.html|learning-gaps\.html|role-map\.html)(?=#|$)/, '../$1')};
    const {outline, html} = render(raw.slice(heading[0].length).trimStart(), env);
    assert.deepEqual(env.mathErrors, [], filename);
    const toc = outline.filter(h => h.level === 2);
    assert.ok(toc.length >= 4, filename + ' requires at least four sections');
    const [caption,...steps] = figures[x.id] ?? [];
    const figure = caption ? `<figure class="sup-figure"><figcaption>${e(caption)}</figcaption><ol class="sup-steps">${steps.map(s=>'<li>'+e(s)+'</li>').join('')}</ol></figure>` : '';
    const firstHeading = html.indexOf('<h2');
    assert.ok(firstHeading >= 0, filename);
    const body = (html.slice(0,firstHeading) + figure + html.slice(firstHeading)).replaceAll('<button type="button" class="copy-code">复制代码</button>', '');
    const lessonLinks = x.lessons.map(n => '<a href="../'+lessonOf(n)+'">第 '+n+' 讲</a>').join('');
    const aside = '<aside class="wb-sidebar"><nav aria-label="本讲目录"><p>本讲目录</p><ol>' + toc.map(h => `<li><a href="#${h.id}">${e(h.label)}</a></li>`).join('') + '</ol></nav></aside>';
    const extras = x.id === '13' ? '<p><strong>按需延伸：</strong><a href="08-lighting-npr-inverse.html#topic-08-3">2D Alpha 与线性混合（补课 08）</a> · <a href="../lesson-40.html">场景模块化、碰撞与 PCG（第 40 讲）</a></p>' : '';
    const followUps = '<section aria-label="继续阅读"><h2 id="related">继续阅读</h2><p class="sup-links">' + x.next.map(n=>fromTopic(byNumber(n))).join('') + '</p>' + extras + '</section>';
    const seq = '<nav class="sup-rail" aria-label="依编号浏览">'+(x.id === '01' ? '' : fromTopic(byNumber(Number(x.id)-1))) + hub + (x.id === '13' ? '' : fromTopic(byNumber(Number(x.id)+1)))+'</nav>';
    const extraDownload = x.id === '11' || x.id === '12' || x.id === '13'
      ? '<a href="downloads/h07-checks.py" download>下载 H07 教学核验脚本</a>' : '';
    const result = wrap(x.title, '<main id="main" data-supplement="'+x.id+'">' + hero('补课 '+x.id+' / 13 · '+packs[x.pack],x.title,x.question) + '<div class="sup-meta"><a href="../learning-gaps.html#learning-gaps-'+x.gap+'">查看本项缺口</a>' + lessonLinks + '<a href="downloads/'+filename+'" download>下载 Markdown 源稿</a>' + extraDownload + '</div><div class="wb-grid">'+aside+'<article class="wb-article sup-article">'+body+followUps+'</article></div>'+seq+'</main>');
    rendered.push([fileOf(x),result],[path.join('downloads',filename),raw]);
    reports.push({id:x.id, file:fileOf(x), source:filename, sha256:createHash('sha256').update(raw).digest('hex'), formulas:env.formulaCount, headings:toc.length, relatedLessons:x.lessons, localFigure:Boolean(figure || /class="language-text"/.test(html))});
  }
  const groups = Object.entries(packs).map(([key, label]) => `<section class="sup-group" id="pack-${key}"><h2>${key} · ${e(label)}</h2><ol>${catalog.filter(x=>x.pack===key).map(x=>`<li>${fromTopic(x)}<p>${e(x.question)}</p></li>`).join('')}</ol></section>`).join('');
  const pathGuide = '<nav class="sup-rail" aria-label="建议阅读顺序"><a href="#pack-A">基础：01–05</a><a href="#pack-C">生产：06–10</a><a href="#pack-F">工具和评测：11–13</a><a href="../learning-library.html">跨课程查找</a>'+verification+'</nav>';
  const intro = '从一束头发怎样保形、怎么验证，到一个工具任务怎样安全复跑。13 篇独立讲义补在原 51 讲旁边，含手算、故障对照和原始来源。';
  rendered.push(['index.html',wrap('知识补全 · 13 篇讲义','<main id="main">'+hero('学习工作台 · 知识补全','13 篇工程补课讲义',intro)+pathGuide+'<div class="sup-index">'+groups+'</div></main>')]);
  const progress = (await readFile(path.join(here,'progress.md'),'utf8')).replace(/^# [^\n]+\n+/,'');
  const parsed = render(progress,{headingPrefix:'review-', formulaCount:0, mathErrors:[],
    diagram: () => { throw new Error('Unexpected diagram in progress.md'); }, resolveLink: href => href});
  const replay = '<h2 id="rebuild">复跑命令</h2><p>在 Git 工作分支的仓库根目录运行。专题产物只写入 <code>website/supplements/</code>，不覆盖原课程构建。</p><pre><code>npm --prefix site ci\nnode site/supplements/build.mjs\nnode site/supplements/connect.mjs\npython site/supplements/verify.py\npython site/supplements/h07-checks.py</code></pre><p><a href="build-report.json">查看逐页构建报告（JSON）</a> · <a href="downloads/h07-checks.py" download>下载 H07 小例脚本</a></p>';
  rendered.push(['verification.html',wrap('验收与复跑','<main id="main">'+hero('学习工作台 · 公开课程材料','复审与验收','已核实的阅读功能，以及没有冒充实测的部分。')+'<article class="wb-article sup-article">'+parsed.html+replay+'</article></main>')]);
  await mkdir(path.join(root,'downloads'),{recursive:true});
  // Remove only our own numbered output if its slug changed. Never traverse the host site.
  for (const name of await readdir(root)) if (/^\d\d-[a-z0-9-]+\.html$/.test(name) && !rendered.some(([f])=>f===name)) await rm(path.join(root,name));
  for (const name of await readdir(path.join(root,'downloads'))) if (/^\d\d-[a-z0-9-]+\.md$/.test(name) && !rendered.some(([f])=>f===path.join('downloads',name))) await rm(path.join(root,'downloads',name));
  for (const [name, content] of rendered) await writeFile(path.join(root,name),content);
  await mkdir(path.join(root,'figures'),{recursive:true});
  for (const name of await readdir(path.join(here,'figures'))) {
    assert.match(name, /^\d\d-[a-z0-9-]+\.svg$/);
    await copyFile(path.join(here,'figures',name),path.join(root,'figures',name));
  }
  await copyFile(path.join(here,'supplement.css'),path.join(root,'supplement.css'));
  await copyFile(path.join(here,'h07-checks.py'),path.join(root,'downloads','h07-checks.py'));
  await writeFile(path.join(root,'build-report.json'),JSON.stringify({format:1, topics:reports},null,2)+'\n');
  console.log('Built '+reports.length+' supplements; '+reports.reduce((n,x)=>n+x.formulas,0)+' pre-rendered formulas.');
  return reports;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  assert.ok(process.argv.length <= 3,'Usage: node build.mjs [output directory]');
  await build(process.argv[2] ? path.resolve(process.argv[2]) : undefined);
}
