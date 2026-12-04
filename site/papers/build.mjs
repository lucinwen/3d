import assert from 'node:assert/strict';
import { mkdir, readFile, writeFile, copyFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { makeRenderer, escape as esc } from '../markdown.mjs';

const here=fileURLToPath(new URL('./',import.meta.url));
const website=path.resolve(here,'../../website');
const pages=['index','hairstep','instantmesh','qem','body-cloth','cases'];
const render=makeRenderer();
const out=path.join(website,'papers');
await mkdir(out,{recursive:true});
for(const slug of pages){
  const raw=await readFile(path.join(here,slug+'.md'),'utf8');
  const match=raw.match(/^# ([^\n]+)\n/);
  assert.ok(match,slug);
  const title=esc(match[1]);
  const env={headingPrefix:'read-',formulaCount:0,mathErrors:[],resolveLink:s=>s};
  const {html,outline}=render(raw.slice(match[0].length),env);
  assert.deepEqual(env.mathErrors,[],slug);
  assert.ok(outline.length>=3,slug);
  const toc=outline.filter(x=>x.level===2).map(x=>`<li><a href="#${x.id}">${esc(x.label)}</a></li>`).join('');
  const toolLinks=slug==='index' ? '<p class="sup-links"><a href="cases.html">按生产故障查</a><a href="research-card.md" download>下载一页调研卡</a><a href="checks.py" download>下载手算核对脚本</a></p>' : '';
  const fig = {
    hairstep:['原始观测：一张肖像','中间表示：带方向的发流＋深度','输出：三维发丝，尚未转成发片'],
    instantmesh:['原始观测：一张物体图','生成条件：六张合成视图','三维表示：特征平面与重建','生产端另做：网格回读与验收'],
    qem:['原始输入：带连通关系的高模','几何目标：累计平面误差','输出：较少三角形；不默认保住骨骼边流'],
    'body-cloth':['标准体形状与骨架','未摆姿态时的衣服位移','蒙皮后的服装位置','生产端另做：动态穿插测试']
  }[slug];
  const diagram=fig?`<figure class="sup-figure"><figcaption>先看输入和输出</figcaption><ol class="sup-steps">${fig.map(x=>'<li>'+esc(x)+'</li>').join('')}</ol></figure>`:'';
  const result=`<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><title>${title} · 3D AI Data Academy</title><link rel="stylesheet" href="../assets/role-workbench/workbench.css"><link rel="stylesheet" href="../supplements/supplement.css"><link rel="stylesheet" href="papers.css"></head>
<body class="wb paper"><a class="wb-skip" href="#main">跳到正文</a><header class="wb-header"><a href="../index.html">3D AI Data Academy</a><nav aria-label="页眉"><a href="index.html">论文调研</a><a href="cases.html">生产问题矩阵</a><a href="../learning-library.html">学习导航</a></nav></header>
<main id="main"><header class="wb-hero"><div><p class="sup-kicker">生产调研 · 公开资料</p><h1>${title}</h1>${toolLinks}</div></header><div class="wb-grid"><aside class="wb-sidebar"><nav aria-label="本页目录"><p>本页目录</p><ol>${toc}</ol></nav></aside>
<article class="wb-article sup-article">${diagram}${html.replaceAll('<table>','<div class="paper-table" tabindex="0" role="region" aria-label="可横向滚动的对照表"><table>').replaceAll('</table>','</table></div>')}</article></div></main><footer class="wb-footer"><a href="index.html">回到论文调研</a><a href="cases.html">生产问题矩阵</a><a href="../supplements/index.html">13 篇工程补课</a></footer></body></html>\n`;
  await writeFile(path.join(out,slug+'.html'),result);
}
for(const x of ['research-card.md','papers.css','checks.py']) await copyFile(path.join(here,x),path.join(out,x));
for(const [file,anchor,link] of [
 ['index.html','<div class="intro-actions">','<a class="button" href="papers/index.html">读论文与做调研</a>'],
 ['learning-library.html','<nav class="lib-actions" aria-label="快捷入口">','<a href="papers/index.html">读论文与做调研</a>'],
 ['role-map.html','<nav aria-label="页眉">','<a href="papers/index.html">论文调研</a>'],
 ['supplements/index.html','<nav class="sup-rail" aria-label="建议阅读顺序">','<a href="../papers/index.html">读论文与做调研</a>']
]){
  const dest=path.join(website,file);
  const raw=await readFile(dest,'utf8');
  assert.equal(raw.split(anchor).length,2,file);
  await writeFile(dest,raw.includes(link)?raw:raw.replace(anchor,anchor+link));
}
console.log('Built 6 research pages and connected 4 existing entry points.');
