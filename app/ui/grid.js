/* grid.js: the poster grid (one Seerr-style card per title), the Select all safe strip and the poster art queue. */
const GI={shield:'<path d="M20 13c0 5-3.5 7.5-7.7 9a1 1 0 0 1-.6 0C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.2-2.7a1.2 1.2 0 0 1 1.5 0C14.5 3.8 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/>',
 warn:'<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0zM12 9v4M12 17h.01"/>', check:'<path d="M20 6 9 17l-5-5"/>'};
const gsvg=k=>'<svg viewBox="0 0 24 24" aria-hidden="true">'+GI[k]+'</svg>';
const nf=(n,w)=>n+' '+w+(n===1?'':'s');
let lastOpts;   // redrawNow (poster art arriving) repeats the last renderGrid call with the same opts
function renderGrid(groups,opts){
 lastOpts=opts; $('content').replaceChildren();
 if(!groups.length){$('content').innerHTML='<div class="empty"><b>'+(q?'No matches':tab==='junk'?'Junk is empty':'This library is clean')+'</b>'+(q?'Try another name.':tab==='junk'?'Nothing is waiting to be deleted.':'A new scan will show anything that turns up.')+'</div>';return}
 const grid=h('div',{className:'grid'});
 groups.forEach(([name,list])=>grid.append(posterCard(name,list,opts)));
 $('content').append(grid);
}
// the season of a TV file: its first folder (Season 2, S02) or the episode code (S02E05); null when neither is there
const seasonNo=f=>{const m=f.name.includes('/')&&/^(?:season\s*(\d+)|s(\d{1,2}))$/i.exec(f.name.split('/')[0]); if(m)return +(m[1]||m[2]); const e=/\bs(\d{1,2})e\d+/i.exec(f.dupkey||f.name); return e?+e[1]:null};
function cardMeta(list){   // "3 seasons · 2.8 GB" on TV, "3 files · 2.8 GB" on Movies
 const n=libOf(list[0])==='tv'?new Set(list.map(seasonNo).filter(s=>s!==null)).size:0;
 return (n?nf(n,'season'):nf(list.length,'file'))+' · '+sz(total(list))}
// "3 seasons · 2.8 GB": the line breaks only after the dot, never inside "2.8 GB" or "under 1 MB", and nothing is cut off
function metaText(meta,risky){
 const parts=meta.split(' · '), t=h('span',{className:'mt'},...(risky?[]:[h('i',{className:'pdot'})]));
 parts.forEach((s,i)=>{if(i)t.append(' '); t.append(h('span',{className:'ms',textContent:i<parts.length-1?s+' ·':s}))}); return t}
// the card face: the poster, or the gradient with the title in letters when there is no poster or the file is not an image (the bad URL is remembered, so redraws do not ask for it again)
const badArt=new Set();
function artFace(a,title){
 const letters=()=>h('span',{className:'art',textContent:title,ariaHidden:'true'});
 if(!(a&&a.poster)||badArt.has(a.poster))return letters();
 const im=h('img',{src:a.poster,alt:'',loading:'lazy'}); im.onerror=()=>{badArt.add(a.poster); im.onerror=null; im.replaceWith(letters())}; return im}
// opts: badge (text or fn(name,list), e.g. "2 d" on Junk), meta (text or fn). On Junk every file counts as safe through tab (safeHere); there is no allSafe option
function posterCard(name,list,opts={}){
 const card=h('div',{className:'poster'}); card.dataset.group=name; card.style.setProperty('--h',hue(gname(name)));   // the stamp keys.js resolves a card to its files by
 const a=artFor(list[0]), title=(a&&a.title)||gname(name), risky=list.filter(f=>!safeHere(f)).length, review=SEL.stateOf(list)==='review';
 const val=v=>typeof v==='function'?v(name,list):v, meta=val(opts.meta)||cardMeta(list), badge=val(opts.badge);
 const tile=h('span',{className:'tile'}); tile.append(artFace(a,title));
 const chip=h('span',{className:'chip'}), mrow=h('span',{className:'pmeta'},metaText(meta,risky),chip);
 const shade=h('span',{className:'shade'},h('span',{className:'ptitle',textContent:title}),mrow,...(risky?[h('span',{className:'pmeta w',textContent:risky+' need your choice'})]:[]));
 const mark=h('span',{className:badge?'timer':'rmark '+(risky?'warn':'ok'),title:risky?'Has files you must choose':'Only safe junk',textContent:badge||''}); if(!badge)mark.innerHTML=gsvg(risky?'warn':'shield');
 card.append(tile,h('button',{className:'open',ariaLabel:'Open '+title+': '+meta,onclick:()=>openDrawer(name)}),shade,mark);
 let cb=null;
 if(review){card.classList.add('review'); const rp=h('button',{className:'reviewpill',ariaLabel:'Review '+title,onclick:()=>openDrawer(name)},h('span',{textContent:'Review'})); card.append(rp)}
 else{cb=h('input',{type:'checkbox',ariaLabel:(tab==='junk'?'Select every file of ':'Select the safe files of ')+title}); cb.onclick=e=>e.stopPropagation(); cb.onchange=()=>{SEL.toggleTitle(list); repaint()};
  card.append(h('span',{className:'pick',onclick:e=>{if(e.target!==cb)cb.click()}},cb))}
 card._paint=()=>{const st=SEL.stateOf(list), n=list.filter(f=>picked.has(f.id)).length;   // the state is derived from picked each time, never stored
  card.classList.toggle('sel',n>0); if(cb){cb.checked=st==='ticked'; cb.indeterminate=st==='mixed'}
  chip.hidden=!(n&&st!=='ticked'); chip.textContent=n+' selected'};
 card._paint(); return card}
// a tick changes a few cards, the strip and the bar: repaint them in place (no rebuild, focus stays where it is)
function repaint(){document.querySelectorAll('#content .poster').forEach(c=>c._paint&&c._paint()); renderStrip(); renderBar(); renderDrawer()}
let su=null;   // the strip's nodes are kept and updated in place (keyboard focus on Select all safe survives)
function renderStrip(){   // "Safe junk in S of T titles: F files, size" and the Select all safe button; hidden when there is no safe file
 const el=$('strip'); if(tab==='junk'){el.replaceChildren(); su=null; return}
 const g=viewGroups(), ok=g.filter(([,l])=>SEL.stateOf(l)!=='review'), f=ok.flatMap(([,l])=>l.filter(safeHere)); if(!f.length){el.replaceChildren(); su=null; return}
 if(!su||!el.contains(su.root)){
  const btn=h('button',{className:'btn primary',onclick:()=>{SEL.selectAllSafe(); repaint()}}), ic=h('span',{className:'bi'}), b=h('b'), lab=document.createTextNode(''); ic.innerHTML=gsvg('shield'); btn.innerHTML=gsvg('check'); btn.append(lab);
  su={b,lab,root:h('div',{className:'strip'},ic,h('div',{className:'bt'},b,h('span',{textContent:'A tick selects the safe files only. Nothing is ticked for you.'})),btn)}; el.replaceChildren(su.root)}
 su.b.textContent='Safe junk in '+ok.length+' of '+g.length+' titles: '+nf(f.length,'file')+', '+sz(total(f)); su.lab.nodeValue='Select all safe ('+ok.length+')'}
const arts=new Map(), queue=[]; let busy=0;
const libOf=f=>f.lib||tab;
function artFor(f){const key=libOf(f)+'|'+f.group; if(arts.has(key))return arts.get(key); arts.set(key,null); queue.push([key,f,libOf(f)]); pump(); return null}
function pump(){while(busy<3&&queue.length){const [key,f,lib]=queue.shift(); busy++;
 fetch('api/art?'+new URLSearchParams({lib,title:f.group,year:f.year||'',folder:f.folder||''})).then(r=>r.json()).then(a=>{arts.set(key,a)}).catch(()=>{}).finally(()=>{busy--; redraw(); pump()})}}
let pending; function redraw(){clearTimeout(pending); pending=setTimeout(()=>{if(!$('modal').classList.contains('show'))redrawNow()},150)}
function redrawNow(){if(LIBS.includes(tab))renderGrid(viewGroups(),lastOpts)}
