import assert from 'node:assert/strict';
import { readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { catalog, fileOf, lessonOf, web } from './build.mjs';
import { escape } from '../markdown.mjs';

const reference = (x,label) => '<a href="supplements/'+fileOf(x)+'">'+escape(label ?? x.id+' · '+x.title)+'</a>';
const hub = '<a href="supplements/index.html">13 篇补课讲义</a>';
const root = process.argv[2] ? path.resolve(process.argv[2]) : web;
assert.ok(process.argv.length <= 3,'Usage: node connect.mjs [website directory]');
const planned = new Map();
function schedule(file, fn) {
  const updates = planned.get(file) ?? [];
  updates.push(fn);
  planned.set(file,updates);
}
function place(content, anchor, id, markup) {
  const start = '<!-- academy-supp:'+id+' -->';
  const end = '<!-- /academy-supp:'+id+' -->';
  const block = start+markup+end;
  if (content.includes(start)) {
    const a = content.indexOf(start), b = content.indexOf(end,a);
    assert.ok(b > a,'Unclosed insertion '+id);
    return content.slice(0,a)+block+content.slice(b+end.length);
  }
  assert.equal(content.split(anchor).length,2,'Expected one insertion point: '+id);
  return content.replace(anchor,anchor+block);
}
schedule('index.html',s=>place(s,'<div class="intro-actions">','hub','<a class="button secondary" href="supplements/index.html">13 篇补课讲义</a>'));
for (const p of ['role-map','learning-gaps','hairdeck']) {
  schedule(p+'.html',s=>place(s,'<nav aria-label="页眉">','hub',hub));
}
schedule('role-map.html',s=>place(s,'<article class="wb-article" data-workbench-page="role-map">','article','<p><strong>知识补课：</strong>'+hub+'，按几何、生成、生产和工具串起现有课程。</p>'));
schedule('learning-gaps.html',s=>place(s,'<article class="wb-article" data-workbench-page="learning-gaps">','article','<p><strong>开始补课：</strong>'+hub+'。每项下方可直达正文。</p>'));
for (const x of catalog) {
  schedule('learning-gaps.html',s=>{
    const match = s.match(new RegExp('<h3 id="learning-gaps-'+x.gap+'">[^<]+</h3>'));
    assert.ok(match,'Missing original gap '+x.id);
    return place(s, match[0], 'gap-'+x.id, '<p class="sup-gap-link">'+reference(x,'阅读补课 '+x.id+'：'+x.title)+'</p>');
  });
}
schedule('hairdeck.html',s=>place(s,'<article class="wb-article" data-workbench-page="hairdeck">','article','<p><strong>相关讲义：</strong>'+[3,4,7].map(i=>reference(catalog[i-1])).join(' · ')+'</p>'));
for (const lesson of [...new Set(catalog.flatMap(x=>x.lessons))]) {
  const links = catalog.filter(x=>x.lessons.includes(lesson)).map(x=>reference(x)).join(' · ');
  const file = lessonOf(lesson);
  schedule(file,s=>{
    const anchor = s.match(/<header class="lesson-hero"[^>]*>/)?.[0];
    assert.ok(anchor,'No lesson hero in '+file);
    return place(s,anchor,'related','<nav aria-label="相关补课" class="reading-meta sup-lesson-links"><strong>相关补课：</strong> '+links+'</nav>');
  });
}
const edits = [];
for (const [file,updates] of planned) {
  const full = path.join(root,file);
  const before = await readFile(full,'utf8');
  const after = updates.reduce((s,fn)=>fn(s),before);
  if (after !== before) edits.push([full,after]);
}
for (const [file,body] of edits) await writeFile(file,body);
console.log('Checked '+planned.size+' existing navigation pages; '+edits.length+' changed.');
