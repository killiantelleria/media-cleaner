/* filters.js: what is in view (tab, search, Show, sort) and the Filters popover + sort menu at the right of the page head (MCUX3-6, spec FR-11). viewGroups() is the one list the grid, the strip, the bar, the keys and the drawer walk. */
const inTab=()=>files.filter(f=>tab==='junk'?f.junked:(!f.junked&&f.lib===tab));
const shown=()=>inTab().filter(f=>(f.group+' '+f.name).toLowerCase().includes(q));   // the search only: a title's files in the drawer
const gkey=f=>f.junked?f.group+'\n'+f.lib:f.group, gname=k=>k.split('\n')[0];   // Junk holds both libraries: a film and a series can share a title
const groupsOf=list=>list.reduce((m,f)=>m.set(gkey(f),[...(m.get(gkey(f))||[]),f]),new Map());
const SORTS=[['safe','Safe junk first'],['size','Largest first'],['name','Name A to Z']], SHOWS=[['all','All'],['safe','Safe junk'],['risky','Needs your choice']];
let fShow='all', fSort='safe', fTab=tab;   // kept for the visit: the sort stays across TV shows and Movies, Show starts at All on every page
const coll=new Intl.Collator(undefined,{numeric:true,sensitivity:'base'}), byName=(a,b)=>coll.compare(gname(a[0]),gname(b[0]))||(a[0]<b[0]?-1:a[0]>b[0]?1:0);
function viewGroups(){   // the titles in view, in on-screen order: [[name, files], ...]
 if(tab!==fTab){fTab=tab; fShow='all'}
 let g=[...groupsOf(shown())]; if(tab!=='tv'&&tab!=='movies')return g.sort(byName);   // Junk: by name until its own page sorts it
 if(fShow!=='all')g=g.filter(([,l])=>l.some(f=>safe(f)===(fShow==='safe')));
 const k=new Map(g.map(([n,l])=>[n,[l.some(safe)?1:0,total(l.filter(safe)),total(l)]]));   // the sort keys, worked out once per title
 const by=fSort==='name'?byName:fSort==='size'?(a,b)=>k.get(b[0])[2]-k.get(a[0])[2]:(a,b)=>k.get(b[0])[0]-k.get(a[0])[0]||k.get(b[0])[1]-k.get(a[0])[1];
 return g.sort((a,b)=>by(a,b)||byName(a,b))}
// ---- the controls: built once, then updated in place (keyboard focus stays on the button that was pressed)
const fx={}, fMQ=matchMedia('(max-width:760px)');
document.querySelector('.phead').append($('filters'));   // ui.html keeps #filters under the banner; it sits at the right of the page head (the other pages empty it)
const fico=d=>'<svg viewBox="0 0 24 24" aria-hidden="true">'+d+'</svg>';
const fKinds=()=>{const v=viewGroups().flatMap(([,l])=>l);   // each category present in view: its files and the ones a tick selects (Duplicates: every copy except the suggested one)
 return Object.entries(CATS).map(([k,[label,ok]])=>{const all=v.filter(f=>f.cat===k); return all.length?{k,label,ok,all,tg:k==='dup'?all.filter(f=>!f.best):all}:null}).filter(Boolean)};
function fBuild(){
 const sortBtn=h('button',{className:'btn fsort',onclick:()=>fx.menu.hidden?sOpen():sClose(true),onkeydown:e=>{if(e.key==='ArrowDown'){e.preventDefault(); sOpen()}}}); sortBtn.setAttribute('aria-haspopup','listbox'); sortBtn.setAttribute('aria-expanded','false');
 sortBtn.innerHTML=fico('<path d="m21 16-4 4-4-4M17 20V4M3 8l4-4 4 4M7 4v16"/>')+'<span class="hp"></span><span class="pp">Sort</span>'+fico('<path d="m6 9 6 6 6-6"/>');
 const menu=h('div',{className:'smenu',role:'listbox',hidden:true,ariaLabel:'Sort'}), opts=SORTS.map(([k,t])=>{const o=h('button',{className:'sopt',role:'option',textContent:t,onclick:()=>{fSort=k; sClose(false); render(); sortBtn.focus()}}); o.dataset.k=k; return o}); menu.append(...opts);
 menu.addEventListener('keydown',e=>{const i=opts.indexOf(document.activeElement); if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault(); opts[(i+(e.key==='ArrowDown'?1:opts.length-1))%opts.length].focus()} else if(e.key==='Tab')sClose(false)});
 const fb=h('button',{className:'btn fbtn',onclick:()=>fx.pop.hidden?fOpen():fClose(true)}); fb.setAttribute('aria-haspopup','dialog'); fb.setAttribute('aria-expanded','false'); fb.innerHTML=fico('<path d="M22 3H2l8 9.46V19l4 2v-8.54z"/>')+'<span>Filters</span><b class="fcount" hidden></b>';
 const seg=h('div',{className:'seg',role:'group',ariaLabel:'Show'}), segs=SHOWS.map(([k,t])=>{const b=h('button',{textContent:t,onclick:()=>{fShow=k; render()}}); b.dataset.k=k; return b}); seg.append(...segs);
 const rst=h('button',{className:'linkbtn',textContent:'Reset',onclick:()=>{fShow='all'; fSort='safe'; render()}}), x=h('button',{className:'ibtn',ariaLabel:'Close filters',onclick:()=>fClose(true)}); x.innerHTML=fico('<path d="M6 6l12 12M18 6 6 18"/>');
 const list=h('div',{className:'plist'}), sum=h('b'), det=h('span',{className:'pdet'}), done=h('button',{className:'btn primary',textContent:'Done',onclick:()=>fClose(true)});
 const pop=h('div',{className:'pop',role:'dialog',hidden:true,ariaLabel:'Filters'},h('header',{},h('b',{textContent:'Filters'}),rst,x),
  h('div',{className:'pbody'},h('div',{className:'grp',textContent:'Show'}),seg,h('div',{className:'grp ln',textContent:'Select by what is wrong'}),h('p',{className:'pnote',textContent:'Tick a kind of file to select every file of that kind in this view.'}),list),
  h('footer',{className:'pfoot'},h('p',{},sum,h('span',{className:'sr',textContent:' · '}),det),done)); pop.setAttribute('aria-modal','true');
 const scrim=h('div',{className:'popscrim',hidden:true,onclick:()=>fClose(true)}); $('popover').append(scrim,pop);
 Object.assign(fx,{ctls:h('div',{className:'ctls'},h('div',{className:'sortw'},sortBtn,menu),fb),sortBtn,menu,opts,fb,pop,scrim,segs,list,sum,det,rows:new Map(),shownKeys:''})}
function fRow(c){   // one "Select by what is wrong" row, kept between paints
 let r=fx.rows.get(c.k); if(!r){const cb=h('input',{type:'checkbox'}), k=h('span',{className:'k',textContent:c.label}), sub=h('small'), ct=h('span',{className:'ct'}), lab=h('label',{className:'prow'+(c.ok?'':' choose')},cb,h('span',{className:'nm'},k,sub),ct);
  r={cb,sub,ct,lab,k:c.k}; cb.onchange=()=>{const x=fx.cur.find(y=>y.k===c.k); if(!x)return; cb.checked?SEL.add(x.tg.map(f=>f.id)):SEL.remove(x.all.map(f=>f.id)); if(typeof kAnchor!=='undefined')kAnchor=null; repaint(); fPaint()}; fx.rows.set(c.k,r)}
 r.lab.classList.toggle('choose',!c.ok); const n=c.tg.filter(f=>picked.has(f.id)).length; r.cb.checked=n>0&&n===c.tg.length; r.cb.indeterminate=n>0&&n<c.tg.length; r.cb.disabled=!c.tg.length;
 r.ct.textContent=c.all.length; r.sub.textContent=c.ok?'Safe junk':'You choose, never selected for you'+(c.k==='dup'?' · keeps the best copy of each pair':''); return r}
function fPaint(){   // the popover follows the view and the selection; the Filters button shows that a Show choice is on
 if(!fx.pop)return; fx.cur=fKinds(); const rows=fx.cur.map(fRow), key=fx.cur.map(c=>c.k).join(); if(key!==fx.shownKeys){fx.shownKeys=key; fx.list.replaceChildren(...rows.map(r=>r.lab))}
 fx.segs.forEach(b=>{const on=b.dataset.k===fShow; b.classList.toggle('on',on); b.setAttribute('aria-pressed',on)});
 const s=picks(), nm=new Set(s.map(f=>f.group)).size; fx.sum.textContent=nm+' selected'; fx.det.textContent=s.length?nf(s.length,'file')+' · '+sz(total(s)):'Tick a kind to select its files';
 const on=fShow==='all'?0:1, c=fx.fb.querySelector('.fcount'); c.hidden=!on; c.textContent=on; fx.fb.setAttribute('aria-label',on?'Filters, '+on+' on':'Filters')}
function fPlace(){   // desktop: under the Filters button; a phone gets the bottom sheet from the stylesheet
 const s=fx.pop.style; if(fMQ.matches){s.top=s.right=s.maxHeight=''; return}
 const r=fx.fb.getBoundingClientRect(); s.top=Math.round(r.bottom+8)+'px'; s.right=Math.max(12,Math.round(innerWidth-r.right))+'px'; s.maxHeight=Math.max(240,innerHeight-r.bottom-24)+'px'}
function fOpen(){sClose(false); fPaint(); fx.pop.hidden=fx.scrim.hidden=false; fx.fb.setAttribute('aria-expanded','true'); fPlace(); if(fMQ.matches)document.body.style.overflow='hidden';
 (fx.segs.find(b=>b.classList.contains('on'))||fx.segs[0]).focus()}
function fClose(back){if(!fx.pop||fx.pop.hidden)return; fx.pop.hidden=fx.scrim.hidden=true; fx.fb.setAttribute('aria-expanded','false'); document.body.style.overflow=''; if(back)fx.fb.focus()}
function sOpen(){fClose(false); fx.menu.hidden=false; fx.sortBtn.setAttribute('aria-expanded','true'); (fx.opts.find(o=>o.dataset.k===fSort)||fx.opts[0]).focus()}
function sClose(back){if(!fx.menu||fx.menu.hidden)return; fx.menu.hidden=true; fx.sortBtn.setAttribute('aria-expanded','false'); if(back)fx.sortBtn.focus()}
function renderFilters(){
 const el=$('filters'); if(tab!=='tv'&&tab!=='movies'){el.replaceChildren(); fClose(false); return}
 if(!fx.ctls)fBuild(); if(!el.contains(fx.ctls))el.replaceChildren(fx.ctls);
 const cur=SORTS.find(s=>s[0]===fSort); fx.sortBtn.querySelector('.hp').textContent=cur[1]; fx.sortBtn.setAttribute('aria-label','Sort: '+cur[1]);
 fx.opts.forEach(o=>o.setAttribute('aria-selected',o.dataset.k===fSort)); fPaint()}
document.addEventListener('keydown',e=>{if(!fx.pop)return; const open=!fx.pop.hidden, menu=!fx.menu.hidden;   // capture: runs before keys.js, so Esc closes the popover or the menu and does not clear the selection
 if(e.key==='Escape'&&(open||menu)){e.stopImmediatePropagation(); e.preventDefault(); open?fClose(true):sClose(true)}
 else if(e.key==='Tab'&&open){const f=[...fx.pop.querySelectorAll('button,input')].filter(b=>!b.disabled&&b.getClientRects().length), i=f.indexOf(document.activeElement);
  if(i<0||(e.shiftKey&&i===0)||(!e.shiftKey&&i===f.length-1)){e.preventDefault(); f[e.shiftKey?f.length-1:0].focus()}}},true);
document.addEventListener('click',e=>{if(fx.menu&&!fx.menu.hidden&&!e.target.closest('.sortw'))sClose(false)});
addEventListener('resize',()=>{if(fx.pop&&!fx.pop.hidden)fPlace()}); addEventListener('scroll',()=>{if(fx.pop&&!fx.pop.hidden)fPlace()},true);   // the popover stays under its button
