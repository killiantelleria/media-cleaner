/* drawer.js: the side panel of one title (MCUX3-5, spec FR-8 to FR-10 and section 5). It paints from picked and writes only through SEL; every tick repaints through repaint() (grid.js), so the cards behind follow. */
const DI={prev:'<path d="m15 18-6-6 6-6"/>',next:'<path d="m9 18 6-6-6-6"/>',x:'<path d="M6 6l12 12M18 6 6 18"/>',chev:'<path d="m9 18 6-6-6-6"/>',eyeoff:'<path d="M9.9 9.9a3 3 0 1 0 4.2 4.2M10.7 5.1A10.4 10.4 0 0 1 12 5c7 0 10 7 10 7a13.2 13.2 0 0 1-1.7 2.7M6.6 6.6A13.5 13.5 0 0 0 2 12s3 7 10 7a9.7 9.7 0 0 0 5.4-1.6M2 2l20 20"/>',trash:'<path d="M3 6h18M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2M10 11v6M14 11v6"/>'};
const dsvg=k=>'<svg viewBox="0 0 24 24" aria-hidden="true">'+(DI[k]||GI[k])+'</svg>';
let dSeas=new Map(), dFor=null;   // which seasons are open (by name), and the title they belong to
const baseName=f=>f.name.split('/').pop(), extOf=n=>{const i=n.lastIndexOf('.'); return i>0?n.slice(i).toLowerCase():''};
const PARTRE=/(?:^|[ ._\-\[(])(?:cd|disc|disk|part|pt)[ ._\-]?(\d+)(?:[ ._\-\])]|$)/i;   // the part number, as app.py PART finds it
function dupHow(){return prefs?[(prefs.dupGood.length?prefs.dupGood.map(r=>r+'p').join('/')+' first':'highest resolution'),prefs.dupSource?'better source':'',prefs.dupHevc?'HEVC':'',prefs.dupSize==='smaller'?'smaller file':'larger file'].filter(Boolean).join(', '):''}
function reasonFor(f){   // one line per file, from fields already in /api/all (spec 5); the scan rules of app.py scan() in plain words
 const n=baseName(f).toLowerCase(), e=extOf(n);
 switch(f.cat){
  case 'junk': return ['thumbs.db','.ds_store','desktop.ini'].includes(n)||e==='.db'||e==='.ico'?'System leftover':e==='.nfo'?'Info file written by a downloader':e==='.txt'?'Text file left by a downloader':['.url','.website','.lnk'].includes(e)?'Web link or shortcut left by a downloader':e==='.torrent'?'Torrent file left by a downloader':['.exe','.scr','.bat'].includes(e)?'Program file: Plex does not need it':'File type you listed as junk ('+(e||n)+')';
  case 'image': return 'Picture that is not a poster, fanart or thumbnail';
  case 'sample': return 'Short preview video named sample';
  case 'folder': return 'Empty folder';
  case 'extra': return 'Video under 50 MB, such as a deleted scene. Never selected for you';
  case 'other': return 'Not a video, subtitle or picture ('+(e||'no extension')+'). Never selected for you';
  case 'parts': {const m=PARTRE.exec(n.replace(/\.[^.]+$/,'')); return m?'Part '+(+m[1])+' of a film split into pieces':'Part of a film split into pieces'}
  case 'dup': return f.best?'Suggested: '+(dupHow()?'keeps the copy that '+dupHow():'the best copy by your Duplicates settings'):'Another copy of '+(libOf(f)==='tv'&&f.dupkey?f.dupkey:'this film');
  case 'junked': return typeof f.junked==='string'&&f.junked?'Moved to Junk on '+f.junked.slice(0,10):'Waiting in Junk';
 } return ''}
function qualityOf(f){   // "1080p BluRay x264": the resolution, source and codec found in the file name, in that order; the file name when none is
 const n=baseName(f).replace(/\.[^.]+$/,''), m=r=>(r.exec(n)||[])[1];
 return [m(/(?:^|[^a-z0-9])(\d{3,4}p|4k|uhd)(?![a-z0-9])/i),m(/(?:^|[^a-z0-9])(blu-?ray|bdrip|brrip|web-?dl|web-?rip|hdtv|dvdrip|hdrip|remux)(?![a-z0-9])/i),m(/(?:^|[^a-z0-9])(x\.?26[45]|h\.?26[45]|hevc|av1|xvid|divx)(?![a-z0-9])/i)].filter(Boolean).join(' ')||baseName(f)}
const dKey=(el,k)=>{el.dataset.fk=k; return el};   // fk: what keeps keyboard focus on the same control when the drawer repaints
const dFiles=(l,k)=>[...l].sort((a,b)=>Object.keys(CATS).indexOf(a.cat)-Object.keys(CATS).indexOf(b.cat)||b.size-a.size||a.name.localeCompare(b.name));
function dTick(l,label,fk,cls){   // one box over the SAFE files of a section or a season (Q3): on, mixed or off by how many of them are picked
 const s=l.filter(safeHere), n=s.filter(f=>picked.has(f.id)).length, on=n===s.length, c=h('input',{type:'checkbox',ariaLabel:label,checked:on,className:cls||''}); c.indeterminate=n>0&&!on;
 c.onchange=()=>{on?SEL.remove(s.map(f=>f.id)):SEL.add(s.map(f=>f.id)); repaint()}; return h('label',{className:'hit'},dKey(c,fk))}
function dTag(safeSect){return h('span',{className:'dpill '+(safeSect?'ok':'w'),innerHTML:gsvg(safeSect?'shield':'warn')+(safeSect?'Safe':'You choose')})}
function fileRow(f){
 const c=h('input',{type:'checkbox',ariaLabel:'Tick '+f.name,checked:picked.has(f.id)}); c.onchange=()=>{c.checked?SEL.add([f.id]):SEL.remove([f.id]); repaint()};
 const r=h('label',{className:'frow'+(picked.has(f.id)?' sel':'')},dKey(c,'f:'+f.id),h('span',{className:'nm'},h('span',{className:'fn',textContent:f.name}),h('small',{className:'why',textContent:reasonFor(f)})),h('span',{className:'sz',textContent:sz(f.size)})); r.dataset.id=f.id; return r}
let dRad=0;
function dupPair(l,intro){   // one radio group per pair: a card per copy, then "Keep both (decide later)", the default (owner decision 1)
 l=[...l].sort((a,b)=>(b.best-a.best)||(b.size-a.size)); const ids=l.map(f=>f.id), np=ids.filter(i=>picked.has(i)).length, keep=np===0?'both':np===l.length-1?ids.find(i=>!picked.has(i)):null, name='pair'+(dRad++);
 const choose=id=>{SEL.remove(ids); if(id!=='both')SEL.add(ids.filter(i=>i!==id)); repaint()}, all=l.length===2?'both':'all '+l.length;
 const wrap=h('div',{className:'pair'},...(intro?[intro]:[]));
 l.forEach(f=>{const q=qualityOf(f), r=h('input',{type:'radio',name,checked:keep===f.id,ariaLabel:'Keep '+q+' ('+sz(f.size)+')'}); r.onchange=()=>choose(f.id);
  const v=picked.has(f.id)?'Moves to Junk':np?'Keep this copy':'Kept for now';
  const c=h('label',{className:'copy'+(keep===f.id?' on':'')},dKey(r,'r:'+f.id),h('span',{className:'nm'},h('b',{},h('span',{className:'q',textContent:q}),...(f.best?[h('span',{className:'dpill ok',textContent:'Suggested'})]:[])),h('small',{className:'why',textContent:reasonFor(f)}),...(q!==baseName(f)?[h('small',{className:'fname',textContent:baseName(f)})]:[]),h('span',{className:'verdict',textContent:v+' · '+sz(f.size)}))); c.dataset.id=f.id; wrap.append(c)});
 const nb=h('input',{type:'radio',name,checked:keep==='both',ariaLabel:'Keep '+all+' (decide later)'}); nb.onchange=()=>choose('both');
 wrap.append(h('label',{className:'copy both'+(keep==='both'?' on':'')},dKey(nb,'r:both'),h('span',{className:'nm'},h('b',{textContent:'Keep '+all+' (decide later)'}),h('small',{textContent:'Nothing moves for now'}))),
  h('div',{className:'pairbtn'},h('button',{className:'btn',textContent:'Keep '+(all==='both'?'both':all)+', never show again',title:'For alternative endings, director cuts and the like: these copies stop appearing in the lists',onclick:()=>ignoreFiles(l)})));
 return wrap}
const dupSets=items=>{const m=new Map(); items.forEach(f=>{const k=f.dupkey||'same film'; if(!m.has(k))m.set(k,[]); m.get(k).push(f)}); return [...m].sort((a,b)=>a[0].localeCompare(b[0],undefined,{numeric:true}))};
const nWord=n=>({2:'two',3:'three',4:'four'})[n]||String(n);
const epName=k=>{const m=/^S\d+E(\d+)$/i.exec(k); return m?'Episode '+(+m[1]):k};
function movieSections(list,body){
 [...Object.keys(CATS),'junked'].forEach(k=>{const items=list.filter(f=>f.cat===k); if(!items.length)return; const lab=k==='junked'?'In Junk':CATS[k][0], ok=safeHere(items[0]);
  const sect=h('section',{className:'sect'},h('h3',{},...(ok?[dTick(items,'Tick all '+lab,'sec:'+k)]:[]),lab,h('small',{textContent:items.length+', '+sz(total(items))}),dTag(ok)));
  if(k==='dup'){const sets=dupSets(items); sect.querySelector('h3 small').textContent=(sets.length===1?'keep one of '+items.length+' copies':sets.length+' sets of copies')+', '+sz(total(items));
   sets.forEach(([key,l])=>sect.append(dupPair(l,h('p',{className:'hint',textContent:(sets.length>1?key+': ':'')+(l.length===2?'Two copies of this film. The one you do not keep moves to Junk.':l.length+' copies of this film. The ones you do not keep move to Junk.')}))))}
  else dFiles(items).forEach(f=>sect.append(fileRow(f)));
  if(k==='parts'){sect.append(h('div',{className:'hint'},h('button',{className:'btn primary',textContent:'Join these '+items.length+' parts into one file',disabled:readOnly,onclick:()=>joinParts(items)})),h('p',{className:'hint',textContent:'Joins without re-encoding, checks the length, then moves the parts to Junk. Takes a few minutes for a big film.'}))}
  body.append(sect)})}
function seasonOf(list){   // [[label, files, number|null]] in season order, "Other files" last
 const m=new Map(); list.forEach(f=>{const s=seasonNo(f), k=s===null?'o':'s'+s; if(!m.has(k))m.set(k,[s===null?'Other files':'Season '+s,[],s]); m.get(k)[1].push(f)});
 return [...m.values()].sort((a,b)=>(a[2]===null)-(b[2]===null)||a[2]-b[2])}
function tvSeasons(list,body){
 const gs=seasonOf(list), open=(g)=>dSeas.has(g[0])?dSeas.get(g[0]):g[1].some(f=>!safeHere(f))||gs.length===1;
 const all=v=>()=>{gs.forEach(g=>dSeas.set(g[0],v)); renderDrawer()};
 body.append(h('div',{className:'stools'},dKey(h('button',{className:'linkbtn',textContent:'Expand all',onclick:all(true)}),'expand'),dKey(h('button',{className:'linkbtn',textContent:'Collapse all',onclick:all(false)}),'collapse')));
 gs.forEach((g,i)=>{const [label,fl]=g, o=open(g), s=fl.filter(safeHere), risky=fl.length-s.length, id='dsea'+i;
  const small=h('small',{textContent:[nf(fl.length,'file'),sz(total(fl))].join(' · ')}); if(s.length)small.append(' · ',h('span',{className:'ok',textContent:s.length+' safe'})); if(risky)small.append(' · ',h('span',{className:'w',textContent:risky+' need your choice'}));
  const flip=()=>{dSeas.set(label,!o); renderDrawer()}, tog=h('button',{className:'stog',onclick:flip},h('span',{className:'tt'},h('b',{textContent:label}),small)); tog.setAttribute('aria-expanded',String(o)); tog.setAttribute('aria-controls',id);
  const chev=h('button',{className:'schev',tabIndex:-1,innerHTML:dsvg('chev'),onclick:flip}); chev.setAttribute('aria-hidden','true');   // a bigger target for the same toggle; the title button is the one the keyboard and screen readers use
  const inner=h('div',{className:'inner',id,hidden:!o}), pairs=dupSets(fl.filter(f=>f.cat==='dup')), rest=dFiles(fl.filter(f=>f.cat!=='dup'));
  pairs.forEach(([key,l])=>inner.append(dupPair(l,h('div',{className:'ep',textContent:epName(key)+' · '+nWord(l.length)+' copies, keep one'}))));
  if(pairs.length&&rest.length&&label!=='Other files')inner.append(h('div',{className:'ep',textContent:'Other files'})); rest.forEach(f=>inner.append(fileRow(f)));
  body.append(h('div',{className:'season'},h('div',{className:'shead'},chev,s.length?dTick(fl,'Tick the safe files of '+label,'s:'+label,'stick'):h('span',{className:'tickgap'}),dKey(tog,'t:'+label)),inner))})}
function dSummary(list,tv){
 const s=list.filter(safeHere), st=SEL.stateOf(list), jk=tab==='junk', ns=tv?seasonOf(s).filter(g=>g[2]!==null).length:0;
 const head=jk?nf(list.length,'file')+' in Junk, '+sz(total(list)):s.length?nf(s.length,'safe file')+(ns?' in '+nf(ns,'season'):'')+', '+sz(total(s)):'No safe files in this title';
 const note=!s.length?'Everything here needs your choice. Nothing is ticked for you.':st==='ticked'?'Ticked, because this title is selected. Untick any file you want to keep.':st==='mixed'?'Some of these files are ticked. Tick or untick any file below.':tv?'Ticking a season selects its safe files only.':jk?'Tick the files you want back.':'Nothing is ticked yet. Tick a section, or any file below.';
 const ic=h('span',{className:'bi',innerHTML:gsvg(s.length?'shield':'warn')}), box=h('div',{className:'dsum'+(s.length?'':' warn')},ic,h('div',{className:'bt'},h('b',{textContent:head}),h('span',{textContent:note})));
 if(tv&&s.length){const all=h('button',{className:'btn',innerHTML:gsvg('check'),onclick:()=>{SEL.add(s.map(f=>f.id)); repaint()}}); all.append('Tick all safe'); box.append(dKey(all,'tickall'))}   // idempotent: it adds, it never unticks
 return box}
function renderDrawer(){
 const d=$('drawer'); if(!openGroup){d.classList.remove('show'); $('scrim').classList.remove('show'); return}   // closed: a tick elsewhere costs nothing here
 const vg=viewGroups(), at=vg.findIndex(([n])=>n===openGroup), list=at<0?[]:vg[at][1];
 if(!list.length)return closeDrawer();   // the title is gone (moved, kept, or searched away)
 const ae=document.activeElement, fk=ae&&d.contains(ae)?ae.dataset.fk:null, scroll=dFor===openGroup?(d.querySelector('.body')?.scrollTop||0):0, tv=libOf(list[0])==='tv';
 if(dFor!==openGroup){dFor=openGroup; dSeas=new Map()} dRad=0;
 d.style.setProperty('--h',hue(openGroup));
 const a=artFor(list[0]), title=(a&&a.title)||openGroup; d.setAttribute('aria-label',title); d.tabIndex=-1;
 const nav=(cls,label,ico,to)=>{const b=h('button',{className:'ibtn '+cls,ariaLabel:label,disabled:!to,onclick:()=>{openGroup=to; renderDrawer()}}); b.innerHTML=dsvg(ico); return dKey(b,cls)};
 const close=h('button',{className:'ibtn close',onclick:closeDrawer}); close.innerHTML=dsvg('x'); close.append('Close');   // the name is real text (collapsed by css), so the button reads Close to everything, 1.1.1 tests included
 const tile=h('span',{className:'tile'}); if(a&&a.poster)tile.append(h('img',{src:a.poster,alt:''})); else tile.append(h('span',{className:'art',textContent:title,ariaHidden:'true'}));
 const ns=tv?new Set(list.map(seasonNo).filter(x=>x!==null)).size:0;
 const hero=h('div',{className:'hero'},h('span',{className:'handle'}),h('div',{className:'dnav'},nav('dprev','Previous title','prev',at>0&&vg[at-1][0]),h('span',{className:'dpos',textContent:(at+1)+' of '+vg.length}),nav('dnext','Next title','next',at<vg.length-1&&vg[at+1][0]),h('span',{className:'sp'}),dKey(close,'close')),
  h('div',{className:'dhead'},h('span',{className:'dposter'},tile),h('div',{},h('h2',{textContent:title}),h('p',{className:'sub',textContent:[(a&&a.year)||list[0].year,ns?nf(ns,'season'):'',nf(list.length,'file'),sz(total(list))].filter(Boolean).join(' · ')}))));
 const body=h('div',{className:'body'},h('section',{className:'sect first'},dSummary(list,tv))); if(tv)tvSeasons(list,body); else movieSections(list,body);
 const mine=list.filter(f=>picked.has(f.id)), n=mine.length, nsafe=mine.filter(safeHere).length, jk=tab==='junk';
 const sub=!n?'Nothing is ticked here':jk?'Ready to put back':[nsafe?nf(nsafe,'safe file'):'',n>nsafe?(n-nsafe)+' you chose':''].filter(Boolean).join(' and ');
 const keep=h('button',{className:'btn',disabled:!n,title:'Ignore: stop showing these',onclick:()=>ignoreFiles(mine)}); keep.innerHTML=dsvg('eyeoff'); keep.append('Keep');
 const go=h('button',{className:'btn primary',disabled:!n,onclick:()=>{if(jk){closeDrawer(); send('restore',{paths:mine.map(f=>f.path)},'restored')} else askClean(mine)}}); go.innerHTML=jk?'':dsvg('trash'); go.append(jk?'Restore '+n:'Move '+n+' to Junk');
 d.replaceChildren(hero,body,h('div',{className:'foot'},h('p',{},h('b',{textContent:n}),' selected here',h('small',{textContent:sub})),...(jk?[]:[dKey(keep,'keep')]),dKey(go,'go')));
 body.scrollTop=scroll; d.classList.add('show'); $('scrim').classList.add('show');
 if(fk){const t=[...d.querySelectorAll('[data-fk]')].find(e=>e.dataset.fk===fk); (t&&!t.disabled?t:d).focus({preventScroll:true})}}   // a repaint keeps the focus on the same control (or on the panel when that control is gone or disabled)
function openDrawer(name){openGroup=name; renderDrawer(); const c=$('drawer').querySelector('.close'); if(c)c.focus()}
function closeDrawer(){
 const d=$('drawer'), name=openGroup, ae=document.activeElement, mine=!ae||ae===document.body||d.contains(ae); openGroup=null; dFor=null;
 d.classList.remove('show'); $('scrim').classList.remove('show');
 if(name&&mine){const c=[...document.querySelectorAll('#content .grid>.poster')].find(x=>x.dataset.group===name); const t=c&&(c.querySelector('.pick input')||c.querySelector('.reviewpill')||c.querySelector('.open')); if(t)t.focus()}}   // focus goes back to the card, unless it already went elsewhere (a page change)
document.addEventListener('keydown',e=>{   // Tab stays inside the open drawer (a modal over it keeps its own focus)
 if(e.key!=='Tab'||!openGroup||$('modal').classList.contains('show'))return; const d=$('drawer');
 const f=[...d.querySelectorAll('button,input')].filter(x=>!x.disabled&&x.getClientRects().length&&!x.closest('[hidden]')&&(x.type!=='radio'||x.checked||![...d.querySelectorAll('input[type=radio]')].some(r=>r.name===x.name&&r.checked))), i=f.indexOf(document.activeElement);
 if(f.length&&(i<0||(e.shiftKey&&i===0)||(!e.shiftKey&&i===f.length-1))){e.preventDefault(); f[e.shiftKey?f.length-1:0].focus()}},true);
