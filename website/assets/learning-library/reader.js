(() => {
  'use strict';
  const form = document.querySelector('.lib-search');
  const flags = document.querySelector('.lib-flags');
  const counter = document.querySelector('[data-counter]');
  const note = document.querySelector('[data-local-note]');
  const empty = document.querySelector('.lib-empty');
  const resume = document.querySelector('[data-resume]');
  const { q, kind, domain, status } = form.elements;
  const cards = [...document.querySelectorAll('[data-card]')];
  const normalize = s => s.normalize('NFKC').toLocaleLowerCase().replace(/[-_·／/]/g,' ').replace(/\s+/g,' ').trim();
  const index = new Map(cards.map(el => {
    const anchor = el.querySelector('h3 a');
    return [el.dataset.id,{
      el, anchor,
      label:anchor.textContent,
      haystack:normalize(el.querySelector('.lib-item-copy').textContent+' '+el.dataset.keywords),
      done:el.querySelector('[data-done]')
    }];
  }));
  const key = 'academy.learning-library.reader.v1';
  let canSave = true;
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(key) || '{}') || {}; }
  catch { canSave = false; }
  const read = new Set(Array.isArray(saved.read) ? saved.read.filter(id => index.has(id)) : []);
  let last = index.has(saved.last) ? saved.last : null;
  function persist(){
    if (canSave) {
      try { localStorage.setItem(key,JSON.stringify({read:[...read],last})); }
      catch { canSave=false; }
    }
    if (!canSave) note.textContent='浏览器未保存记录；本页当前操作仍然有效。';
  }
  function updateResume() {
    const card = index.get(last);
    resume.hidden=!card;
    if(card){resume.href=card.anchor.getAttribute('href');resume.textContent='继续：'+card.label;}
  }
  function update(){
    const terms = normalize(q.value).split(' ').filter(Boolean);
    let shown = 0;
    for (const [id,{el,haystack,done,label}] of index) {
      const isRead=read.has(id);
      const match=terms.every(w=>haystack.includes(w))
        && (!kind.value||el.dataset.kind===kind.value)
        && (!domain.value||el.dataset.domain===domain.value)
        && (!status.value||isRead===(status.value==='read'));
      el.hidden=!match;
      if(match) shown++;
      done.setAttribute('aria-pressed',String(isRead));
      done.setAttribute('aria-label',(isRead?'取消已读：':'标记已读：')+label);
      done.textContent=isRead?'已读 · 取消':'标为已读';
    }
    counter.textContent='找到 '+shown+' / '+index.size+' 篇 · 已标已读 '+read.size+' 篇';
    empty.hidden=shown!==0;
  }
  const initial=new URLSearchParams(location.search).get('q');
  if(initial) q.value=initial.slice(0,120);
  form.hidden=false; flags.hidden=false;
  index.forEach(x=>x.done.hidden=false);
  form.addEventListener('input',update);
  form.addEventListener('change',update);
  form.addEventListener('submit',event=>{event.preventDefault();update();});
  form.addEventListener('reset',()=>queueMicrotask(()=>{update();q.focus();}));
  document.querySelector('.lib-suggestions').addEventListener('click',event=>{
    const btn=event.target.closest('[data-query]');
    if(!btn)return;
    for(const select of [kind,domain,status]) select.value='';
    q.value=btn.dataset.query;
    update();
    q.focus();
  });
  document.querySelector('.lib-results').addEventListener('click',event=>{
    const btn=event.target.closest('[data-done]');
    if(!btn)return;
    const id=btn.dataset.done;
    if(read.has(id))read.delete(id);else read.add(id);
    persist();update();
    if(index.get(id).el.hidden) q.focus();
  });
  document.addEventListener('click',event=>{
    const open = event.target.closest('[data-read-link]');
    if(open && index.has(open.dataset.readLink)){
      last=open.dataset.readLink;
      persist();updateResume();
    }
  });
  document.addEventListener('keydown',event=>{
    if(event.key==='/'&&!event.altKey&&!event.ctrlKey&&!event.metaKey
      && !event.target.closest('input,textarea,select,[contenteditable]')){
      event.preventDefault();q.focus();
    }
  });
  updateResume();update();
})();
