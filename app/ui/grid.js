/* grid.js: the poster grid, one card per title, and the poster art queue. */
function renderGrid(groups,opts){
 $('content').replaceChildren();
 if(!groups.length){$('content').innerHTML='<div class="empty"><b>'+(q?'No matches':tab==='junk'?'Junk is empty':'This library is clean')+'</b>'+(q?'Try another name.':tab==='junk'?'Nothing is waiting to be deleted.':'A new scan will show anything that turns up.')+'</div>';return}
 const grid=h('div',{className:'grid'});
 groups.forEach(([name,list])=>grid.append(posterCard(name,list,opts)));
 $('content').append(grid);
}
function posterCard(name,list,opts={}){const card=h('div',{className:'poster'}); card.style.setProperty('--h',hue(name));
  const open=h('button',{className:'open',onclick:()=>openDrawer(name)});
  const checkFirst=list.some(f=>!safe(f))&&tab!=='junk';
  const seed=list[0], a=artFor(seed); if(a&&a.poster)card.append(h('img',{src:a.poster,alt:'',loading:'lazy'}));
  open.append(h('span',{className:'mono',textContent:a&&a.poster?'':name.split(' ').filter(w=>/^[A-Za-z0-9]/.test(w)).slice(0,2).map(w=>w[0]).join('')}),
   h('span',{className:'cap'},h('span',{className:'ptitle',textContent:(a&&a.title)||name}),h('span',{className:'pmeta'},h('i',{className:'dot'+(checkFirst?' check':'')}),sz(total(list))+(checkFirst?', check first':''))));
  const cb=check(list,'Tick everything in '+name), pick=h('span',{className:'pick',onclick:e=>{if(e.target!==cb)cb.click()}},cb);
  card.append(open,pick,h('span',{className:'count',textContent:list.length})); return card}
function renderStrip(){}   // the strip above the grid in #strip (MCUX3-3). Empty in R0.
const arts=new Map(), queue=[]; let busy=0;
const libOf=f=>f.lib||tab;
function artFor(f){const key=libOf(f)+'|'+f.group; if(arts.has(key))return arts.get(key); arts.set(key,null); queue.push([key,f,libOf(f)]); pump(); return null}
function pump(){while(busy<3&&queue.length){const [key,f,lib]=queue.shift(); busy++;
 fetch('api/art?'+new URLSearchParams({lib,title:f.group,year:f.year||'',folder:f.folder||''})).then(r=>r.json()).then(a=>{arts.set(key,a)}).catch(()=>{}).finally(()=>{busy--; redraw(); pump()})}}
let pending; function redraw(){clearTimeout(pending); pending=setTimeout(()=>{if(!$('modal').classList.contains('show'))redrawNow()},150)}
function redrawNow(){if(LIBS.includes(tab))renderGrid(viewGroups())}
