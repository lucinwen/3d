import assert from 'node:assert/strict';
import { mkdir, readFile, writeFile, copyFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { readCurriculum } from '../curriculum.mjs';
import { escape as e } from '../markdown.mjs';
import { catalog, fileOf, web } from '../supplements/build.mjs';

const here = fileURLToPath(new URL('.', import.meta.url));
const root = path.resolve(here,'../..');
const courses = await readCurriculum(root);
const roots = ['图形与空间','生成与重建','数据治理','模型评测','游戏生产','工具与 Agent'];
const topics = [
  ['1','网格 角点 UV 重心 插值 最近点 骨权重 接缝 发片 鬓角'],
  ['1','左右 镜像 坐标换算 位姿 ICP 最近面 射线 相机投影 发片'],
  ['1','根梢 旋转最小标架 弧长 曲线 扫掠 多路径 发片 拟合'],
  ['2','HairDeck DINOv3 Dora-VAE Card VAE Flow Matching patch attention 条件 监督'],
  ['2','单图 多视角 视差 点云 隐式场 SDF NeRF 3DGS 生成先验'],
  ['5','低模 高模烘焙 高模 烘焙失败 法线接缝 法线翻了 轮廓 Cage 烘焙 串烘 MikkTSpace 切线法线 镜像'],
  ['5','HairDeck 发片 发片穿模 穿模 远处漏头皮 发束 Groom 发流 Alpha 高光 骨链 过绘'],
  ['5','光照 Shader sRGB Alpha 预乘 色阶 去光 逆渲染 toon'],
  ['5','手腕 绑定 发片穿模 发片 穿模 肩部穿插 LBS IK 重定向 服装 碰撞 变形 穿插'],
  ['5','Blender Unreal glTF VRM FBX 坐标 导入 运行时 LOD 产线'],
  ['6','DCC 工具 命令行 Blender 后台执行 正例 负例 合同 回读'],
  ['6','超时 重试 重试重复写入 回执丢了 幂等 异步 回执 去重 审批 版本 回滚'],
  ['4','评测 三路对照 返工 成本 失败归因 最小复现 模型反馈 数据 QA']
];
const supplemental=catalog.map((item,i)=>({
  id:'S'+item.id,title:item.title,coverage:item.question,kind:'supplement',
  domain:topics[i][0],keywords:topics[i][1],href:'supplements/'+fileOf(item)
}));
const lessons=courses.flatMap(({number,lessons})=>lessons.map(l=>({
  id:'L'+String(l.number).padStart(2,'0'),title:l.title,coverage:l.coverage,kind:'lesson',
  domain:String(number),keywords:'第'+l.number+'讲 '+roots[number-1],href:l.route
})));
const records=[...supplemental,...lessons];
assert.equal(new Set(records.map(x=>x.id)).size,64);
const ids = new Map(records.map(x=>[x.id,x]));
const routes=JSON.parse(await readFile(path.join(here,'routes.json'),'utf8'));
const cards=routes.map((r,i)=>`<section class="lib-route" aria-labelledby="journey-${i}">
 <h3 id="journey-${i}">${e(r.title)}</h3><p>${e(r.problem)}</p><ol>
 ${r.steps.map(([id,note])=>{const x=ids.get(id);assert.ok(x,id);return `<li><a href="${x.href}" data-read-link="${id}">${e(x.title)}</a><span>${e(note)}</span></li>`}).join('')}
 </ol><p class="lib-outcome">${e(r.outcome)}</p></section>`).join('');
const listing = records.map(x=>{
  const tag=(x.kind==='supplement'?'补课 ':'第 ')+x.id.slice(1)+(x.kind==='lesson'?' 讲':'');
  return `<li data-card data-id="${x.id}" data-kind="${x.kind}" data-domain="${x.domain}" data-keywords="${e(x.keywords)}">
  <div class="lib-item-copy"><p class="lib-meta">${e(tag)} <span>·</span> ${e(roots[Number(x.domain)-1])}</p>
  <h3><a data-read-link="${x.id}" href="${x.href}">${e(x.title)}</a></h3><p data-coverage>${e(x.coverage)}</p></div>
  <button type="button" data-done="${x.id}" hidden aria-pressed="false" aria-label="标记已读：${e(x.title)}">标为已读</button></li>`;
}).join('');
const result=`<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="按生产问题检索 64 篇原课与工程补课，按路线继续学习。"><meta name="referrer" content="no-referrer">
<title>学习导航 · 3D AI Data Academy</title><link rel="stylesheet" href="assets/role-workbench/workbench.css">
<link rel="stylesheet" href="assets/learning-library/style.css"><script defer src="assets/learning-library/reader.js"></script></head>
<body class="wb lib"><a class="wb-skip" href="#main">跳到正文</a>
<header class="wb-header"><a href="index.html">3D AI Data Academy</a><nav aria-label="页眉"><a href="index.html#catalog">51 讲课程</a><a href="supplements/index.html">13 篇补课</a><a href="role-map.html">岗位地图</a><a href="math-lab.html">数学图解</a></nav></header>
<main id="main"><header class="wb-hero lib-hero"><div><p class="lib-kicker">学习工作台 · 51 讲 + 13 篇补课</p><h1>从手头的问题开始学</h1>
<p>在一处查找原理、故障例和下一篇。不确定从哪开始时，先选一条与你的资产任务相近的路线。</p>
<nav class="lib-actions" aria-label="快捷入口"><a class="wb-button" href="#lookup">查知识与故障</a><a href="#journeys">选一条学习路线</a><a data-resume hidden href="#lookup">继续上次打开</a></nav></div></header>
<section id="journeys" aria-labelledby="journey-title"><div class="lib-sectionline"><h2 id="journey-title">按问题选路线</h2><p>每条路线把原理、实作和验收放在一起。</p></div><div class="lib-routes">${cards}</div></section>
<section id="lookup" aria-labelledby="lookup-title"><div class="lib-sectionline"><h2 id="lookup-title">查找知识</h2><p>查标题、主题词、讲次和故障关键词。</p></div>
<form class="lib-search" role="search" hidden>
<label class="lib-query">输入关键词 <input name="q" type="search" placeholder="例如：烘焙、回执、HairDeck" autocomplete="off"></label>
<label>篇目 <select name="kind"><option value="">全部</option><option value="lesson">原 51 讲</option><option value="supplement">13 篇补课</option></select></label>
<label>领域 <select name="domain"><option value="">全部领域</option>${roots.map((r,i)=>`<option value="${i+1}">${e(r)}</option>`).join('')}</select></label>
<label>阅读状态 <select name="status"><option value="">不限</option><option value="unread">未标已读</option><option value="read">已读</option></select></label>
<button type="reset">清空筛选</button>
</form>
<div class="lib-flags" hidden><div class="lib-suggestions" aria-label="关键词示例">试试
${['发片','坐标','烘焙','回执','三路对照'].map(q=>`<button type="button" data-query="${q}">${q}</button>`).join('')}</div><p><output data-counter aria-live="polite"></output><span data-local-note>已读由你手动标记，只记在这个浏览器，不代表掌握。</span></p></div>
<p class="lib-empty" hidden>没找到符合条件的讲义。试试更短的词，或者清空领域、篇目和阅读状态。</p>
<noscript><p>脚本未启用。仍可按下方清单打开全部内容，或使用浏览器的页面查找。</p></noscript>
<ul class="lib-results" aria-label="原讲和补课清单">${listing}</ul></section></main>
<footer class="wb-footer"><a href="index.html">返回课程首页</a><a href="learning-gaps.html">查看补课依据</a><a href="supplements/verification.html">验收与复跑</a></footer>
</body></html>\n`;
const output=path.join(web,'assets','learning-library');
await mkdir(output,{recursive:true});
await writeFile(path.join(web,'learning-library.html'),result);
for(const file of ['style.css','reader.js']) await copyFile(path.join(here,file),path.join(output,file));

const placements=[
  ['index.html','<div class="intro-actions">','<a class="button primary" href="learning-library.html">按问题找知识</a>'],
  ['role-map.html','<nav aria-label="页眉">','<a href="learning-library.html">学习导航</a>'],
  ['learning-gaps.html','<nav aria-label="页眉">','<a href="learning-library.html">学习导航</a>']
];
const start='<!-- learning-library-entry -->',end='<!-- /learning-library-entry -->';
for(const [file,anchor,link] of placements){
  const full=path.join(web,file);
  let raw=await readFile(full,'utf8');
  const block=start+link+end;
  if(raw.includes(start)){
    assert.ok(raw.includes(end),file);
    raw=raw.slice(0,raw.indexOf(start))+block+raw.slice(raw.indexOf(end)+end.length);
  }else{
    assert.equal(raw.split(anchor).length,2,file);
    raw=raw.replace(anchor,anchor+block);
  }
  await writeFile(full,raw);
}
console.log('Built the learning navigator: 64 entries, '+routes.length+' reading routes.');
