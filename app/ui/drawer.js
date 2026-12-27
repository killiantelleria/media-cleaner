/* drawer.js: the side panel of one title (MCUX3-5, spec FR-8 to FR-10 and section 5). It paints from picked and writes only through SEL; every tick repaints through repaint() (grid.js), so the cards behind follow. */
const dIcons={prev:'<path d="m15 18-6-6 6-6"/>',next:'<path d="m9 18 6-6-6-6"/>',x:'<path d="M6 6l12 12M18 6 6 18"/>',chev:'<path d="m9 18 6-6-6-6"/>',eyeoff:'<path d="M9.9 9.9a3 3 0 1 0 4.2 4.2M10.7 5.1A10.4 10.4 0 0 1 12 5c7 0 10 7 10 7a13.2 13.2 0 0 1-1.7 2.7M6.6 6.6A13.5 13.5 0 0 0 2 12s3 7 10 7a9.7 9.7 0 0 0 5.4-1.6M2 2l20 20"/>',trash:'<path d="M3 6h18M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2M10 11v6M14 11v6"/>'};
const dsvg=k=>'<svg viewBox="0 0 24 24" aria-hidden="true">'+(dIcons[k]||GI[k])+'</svg>';
let dSeas=new Map(), dFor=null;   // which seasons are open (by name), and the title they belong to
const dBaseName=f=>f.name.split('/').pop(), dExtOf=n=>{const i=n.lastIndexOf('.'); return i>0?n.slice(i).toLowerCase():''};
const dPartRe=/(?:^|[ ._\-\[(])(?:cd|disc|disk|part|pt)[ ._\-]?(\d+)(?:[ ._\-\])]|$)/i;   // the part number, as app.py PART finds it
function dDupHow(){return prefs?[(prefs.dupGood.length?prefs.dupGood.map(r=>r===2160?'4K':r+'p').join(' or ')+' first':'the highest resolution first'),prefs.dupSource?'the better source':'',prefs.dupHevc?'HEVC':'',prefs.dupSize==='smaller'?'the smaller file':'the larger file'].filter(Boolean).join(', then '):''}   // the order the suggestion follows, as a sentence
const dYears=(list,tv)=>tv?[]:[...new Set(list.map(f=>f.year).filter(Boolean))].sort();   // the films in one card: movies of one title can have different years (Halloween 1978 and 2018)
const dNever=f=>safeHere(f)?'':'. Never selected for you';   // true only while the category is not low risk in Settings
function reasonFor(f){   // one line per file, from fields already in /api/all (spec 5); the scan rules of app.py scan() in plain words
 const n=dBaseName(f).toLowerCase(), e=dExtOf(n);
 switch(f.cat){
  case 'junk': return ['thumbs.db','.ds_store','desktop.ini'].includes(n)||e==='.db'||e==='.ico'?'System leftover':e==='.nfo'?'Info file written by a downloader':e==='.txt'?'Text file left by a downloader':['.url','.website','.lnk'].includes(e)?'Web link or shortcut left by a downloader':e==='.torrent'?'Torrent file left by a downloader':['.exe','.scr','.bat'].includes(e)?'Program file: Plex does not need it':'File type you listed as junk ('+(e||n)+')';
  case 'image': return 'Picture that is not a poster, fanart or thumbnail';
  case 'sample': return 'Short preview video named sample';
  case 'folder': return 'Empty folder';
  case 'extra': return 'Video under 50 MB, such as a deleted scene'+dNever(f);
  case 'other': return 'Not a video, subtitle or picture ('+(e||'no extension')+')'+dNever(f);
  case 'parts': {const m=dPartRe.exec(n.replace(/\.[^.]+$/,'')); return m?'Part '+(+m[1])+' of a film split into pieces':'Part of a film split into pieces'}
  case 'dup': return f.best?(dDupHow()?'Suggested copy to keep: '+dDupHow()+'.':'Suggested copy to keep, by your Duplicates settings'):'Another copy of '+(libOf(f)==='tv'&&f.dupkey?f.dupkey:'this film');
  case 'junked': {const day=typeof f.junked==='string'?f.junked.slice(0,10):'', who=ARR[f.from]; return who?'Deleted by '+who+(day?' on '+day:''):day?'Moved to Junk on '+day+(f.from==='cleaner'?' by the cleaner':''):'Waiting in Junk'}
 } return ''}
function dQuality(f){   // "1080p BluRay x264": the resolution, source and codec found in the file name, in that order; the file name when none is
 const n=dBaseName(f).replace(/\.[^.]+$/,''), m=r=>(r.exec(n)||[])[1];
 return [m(/(?:^|[^a-z0-9])(\d{3,4}p|4k|uhd)(?![a-z0-9])/i),m(/(?:^|[^a-z0-9])(blu-?ray|bdrip|brrip|web-?dl|web-?rip|hdtv|dvdrip|hdrip|remux)(?![a-z0-9])/i),m(/(?:^|[^a-z0-9])(x\.?26[45]|h\.?26[45]|hevc|av1|xvid|divx)(?![a-z0-9])/i)].filter(Boolean).join(' ')||dBaseName(f)}
const dKey=(el,k)=>{el.dataset.fk=k; return el};   // fk: what keeps keyboard focus on the same control when the drawer repaints
const dFiles=(l,k)=>[...l].sort((a,b)=>Object.keys(CATS).indexOf(a.cat)-Object.keys(CATS).indexOf(b.cat)||b.size-a.size||a.name.localeCompare(b.name));
function dTick(l,label,fk,cls){   // one box over the SAFE files of a section or a season (Q3): on, mixed or off by how many of them are picked
 const s=l.filter(safeHere), n=s.filter(f=>picked.has(f.id)).length, on=n===s.length, c=h('input',{type:'checkbox',ariaLabel:label,checked:on,className:cls||''}); c.indeterminate=n>0&&!on;
 c.onchange=()=>{on?SEL.remove(s.map(f=>f.id)):SEL.add(s.map(f=>f.id)); repaint()}; return h('label',{className:'hit'},dKey(c,fk))}
function dTag(safeSect){return h('span',{className:'dpill '+(safeSect?'ok':'w'),innerHTML:gsvg(safeSect?'shield':'warn')+(safeSect?'Safe':'You choose')})}
function dFileRow(f){
 const c=h('input',{type:'checkbox',ariaLabel:'Tick '+f.name,checked:picked.has(f.id)}); c.onchange=()=>{c.checked?SEL.add([f.id]):SEL.remove([f.id]); repaint()};
 const r=h('label',{className:'frow'+(picked.has(f.id)?' sel':'')},dKey(c,'f:'+f.id),h('span',{className:'nm'},h('span',{className:'fn',textContent:f.name}),h('small',{className:'why',textContent:reasonFor(f)})),h('span',{className:'sz',textContent:sz(f.size)})); r.dataset.id=f.id; return r}
let dRad=0;
function dDupPair(l,intro,gname){   // one radio group per pair: a card per copy, then "Keep both (decide later)", the default (owner decision 1)
 l=[...l].sort((a,b)=>(b.best-a.best)||(b.size-a.size)); const ids=l.map(f=>f.id), np=ids.filter(i=>picked.has(i)).length, keep=np===0?'both':np===l.length-1?ids.find(i=>!picked.has(i)):null, name='pair'+(dRad++);
 const choose=id=>{SEL.remove(ids); if(id!=='both')SEL.add(ids.filter(i=>i!==id)); repaint()}, all=l.length===2?'both':'all '+l.length;
 const wrap=h('div',{className:'pair',role:'radiogroup',ariaLabel:'Copies of '+gname},...(intro?[intro]:[]));
 l.forEach(f=>{const q=dQuality(f), r=h('input',{type:'radio',name,checked:keep===f.id,ariaLabel:'Keep '+q+' ('+sz(f.size)+')'}); r.onchange=()=>choose(f.id);
  const v=picked.has(f.id)?'Moves to Junk':np?'Keep this copy':'Kept for now';
  const c=h('label',{className:'copy'+(keep===f.id?' on':'')},dKey(r,'r:'+f.id),h('span',{className:'nm'},h('b',{},h('span',{className:'q',textContent:q}),...(f.best?[h('span',{className:'dpill ok',textContent:'Suggested'})]:[])),h('small',{className:'why',textContent:reasonFor(f)}),...(q!==dBaseName(f)?[h('small',{className:'fname',textContent:dBaseName(f)})]:[]),h('span',{className:'verdict',textContent:v+' · '+sz(f.size)}))); c.dataset.id=f.id; wrap.append(c)});
 const nb=h('input',{type:'radio',name,checked:keep==='both',ariaLabel:'Keep '+all+' (decide later)'}); nb.onchange=()=>choose('both');
 wrap.append(h('label',{className:'copy both'+(keep==='both'?' on':'')},dKey(nb,'r:both'),h('span',{className:'nm'},h('b',{textContent:'Keep '+all+' (decide later)'}),h('small',{textContent:'Nothing moves for now'}))),
  h('div',{className:'pairbtn'},h('button',{className:'btn',textContent:'Keep '+(all==='both'?'both':all)+', never show again',title:'For alternative endings, director cuts and the like: these copies stop appearing in the lists',onclick:()=>ignoreFiles(l)})));
 return wrap}
const dTail=/[ ._\-\[(]*(S\d{1,2}(E\d{1,3})?|\d{3,4}p|(19|20)\d{2}|BluRay|WEB[- .]?(DL|Rip)|HDTV|x26[45]|HEVC)(?![A-Za-z0-9]).*$/i;   // app.py TAIL
function dFilmKey(f){   // mirrors film_key() in app.py: the same title and year is one film. The server gives every film dupkey "same film", so the pair is found again here; null = cannot be shown to be one film
 const n=dBaseName(f), i=n.lastIndexOf('.'), stem=i>0?n.slice(0,i):n; if(dPartRe.test(stem))return null;
 const ys=[...stem.matchAll(/(?<!\d)((?:19|20)\d{2})(?!\d)/g)], y=ys.length?ys[ys.length-1]:null, head=y?stem.slice(0,y.index):stem.replace(dTail,''), t=head.toLowerCase().replace(/&/g,' and ').replace(/[^a-z0-9]+/g,' ').trim();
 return t?t+'|'+(y?y[1]:''):null}
const dFilmName=k=>{const [t,y]=k.split('|'); return t.replace(/\b[a-z]/g,c=>c.toUpperCase())+(y?' '+y:'')};
function dDupSets(items){   // [[[key, copies]...], loose]: one set per film (movies) or per episode code (TV); a lone copy or a file that cannot be placed is loose and gets a plain tick
 if(!items.length)return [[],[]]; const tv=libOf(items[0])==='tv', m=new Map(), loose=[]; items.forEach(f=>{const k=tv?(f.dupkey||null):dFilmKey(f); if(k===null)loose.push(f); else{if(!m.has(k))m.set(k,[]); m.get(k).push(f)}});
 const sets=[]; m.forEach((l,k)=>l.length>1?sets.push([k,l]):loose.push(...l)); return [sets.sort((a,b)=>a[0].localeCompare(b[0],undefined,{numeric:true})),loose]}
const dWord=n=>({2:'two',3:'three',4:'four'})[n]||String(n);
const dEp=k=>{const m=/^S\d+E(\d+)$/i.exec(k); return m?'Episode '+(+m[1]):k};
function dMovie(list,body){
 [...Object.keys(CATS),'junked'].forEach(k=>{const items=list.filter(f=>f.cat===k); if(!items.length)return; const lab=k==='junked'?'In Junk':CATS[k][0], ok=safeHere(items[0]);
  const sect=h('section',{className:'sect'},h('h3',{},...(ok?[dTick(items,'Tick all '+lab,'sec:'+k)]:[]),lab,h('small',{textContent:items.length+', '+sz(total(items))}),dTag(ok)));
  if(k==='dup'){const [sets,loose]=dDupSets(items); sect.querySelector('h3 small').textContent=(sets.length===1&&!loose.length?'keep one of '+items.length+' copies':sets.length?sets.length+' sets of copies':nf(items.length,'file'))+', '+sz(total(items));
   sets.forEach(([key,l])=>{const nm=dFilmName(key); sect.append(dDupPair(l,h('p',{className:'hint',textContent:(sets.length>1?nm+': ':'')+(l.length===2?'Two copies of this film. The one you do not keep moves to Junk.':l.length+' copies of this film. The ones you do not keep move to Junk.')}),nm))});
   if(loose.length){sect.append(h('p',{className:'hint',textContent:'These could not be matched to one film, so each is ticked on its own: you choose.'})); dFiles(loose).forEach(f=>sect.append(dFileRow(f)))}}
  else dFiles(items).forEach(f=>sect.append(dFileRow(f)));
  if(k==='parts'){sect.append(h('div',{className:'hint'},h('button',{className:'btn primary',textContent:'Join these '+items.length+' parts into one file',disabled:readOnly,onclick:()=>joinParts(items)})),h('p',{className:'hint',textContent:'Joins without re-encoding, checks the length, then moves the parts to Junk. Takes a few minutes for a big film.'}))}
  body.append(sect)})}
function dSeasonOf(list){   // [[label, files, number|null]] in season order, "Other files" last
 const m=new Map(); list.forEach(f=>{const s=seasonNo(f), k=s===null?'o':'s'+s; if(!m.has(k))m.set(k,[s===null?'Other files':'Season '+s,[],s]); m.get(k)[1].push(f)});
 return [...m.values()].sort((a,b)=>(a[2]===null)-(b[2]===null)||a[2]-b[2])}
function dTv(list,body){
 const gs=dSeasonOf(list), open=(g)=>dSeas.has(g[0])?dSeas.get(g[0]):g[1].some(f=>!safeHere(f))||gs.length===1;
 const all=v=>()=>{gs.forEach(g=>dSeas.set(g[0],v)); renderDrawer()};
 body.append(h('div',{className:'stools'},dKey(h('button',{className:'linkbtn',textContent:'Expand all',onclick:all(true)}),'expand'),dKey(h('button',{className:'linkbtn',textContent:'Collapse all',onclick:all(false)}),'collapse')));
 gs.forEach((g,i)=>{const [label,fl]=g, o=open(g), pr=fl.filter(f=>!safeHere(f)&&picked.has(f.id)).length, s=fl.filter(safeHere), risky=fl.length-s.length, id='dsea'+i;
  const small=h('small',{textContent:[nf(fl.length,'file'),sz(total(fl))].join(' · ')}); if(s.length)small.append(' · ',h('span',{className:'ok',textContent:s.length+' safe'})); if(risky)small.append(' · ',h('span',{className:'w',textContent:risky+' need your choice'})); if(pr)small.append(' · ',h('span',{className:'sel',textContent:pr+' selected'}));   // a choice made inside a collapsed season stays visible
  const flip=()=>{dSeas.set(label,!o); renderDrawer()}, tog=h('button',{className:'stog',onclick:flip},h('span',{className:'tt'},h('b',{textContent:label}),small)); tog.setAttribute('aria-expanded',String(o)); tog.setAttribute('aria-controls',id);
  const chev=h('button',{className:'schev',tabIndex:-1,innerHTML:dsvg('chev'),onclick:flip}); chev.setAttribute('aria-hidden','true');   // a bigger target for the same toggle; the title button is the one the keyboard and screen readers use
  const inner=h('div',{className:'inner',id,hidden:!o}), [pairs,loose]=dDupSets(fl.filter(f=>f.cat==='dup')), rest=dFiles([...fl.filter(f=>f.cat!=='dup'),...loose]);
  pairs.forEach(([key,l])=>inner.append(dDupPair(l,h('div',{className:'ep',textContent:dEp(key)+' · '+dWord(l.length)+' copies, keep one'}),dEp(key))));
  if(pairs.length&&rest.length&&label!=='Other files')inner.append(h('div',{className:'ep',textContent:'Other files'})); rest.forEach(f=>inner.append(dFileRow(f)));
  body.append(h('div',{className:'season'},h('div',{className:'shead'},chev,s.length?dTick(fl,'Tick the safe files of '+label,'s:'+label,'stick'):h('span',{className:'tickgap'}),dKey(tog,'t:'+label)),inner))})}
function dSummary(list,tv){
 const s=list.filter(safeHere), st=SEL.stateOf(list), jk=tab==='junk', ns=tv?dSeasonOf(s).filter(g=>g[2]!==null).length:0;
 const yrs=dYears(list,tv), films=yrs.length>1?nf(yrs.length,'film')+' here: ':'';   // more than one film in the card: say so
 const head=films+(jk?nf(list.length,'file')+' in Junk, '+sz(total(list)):s.length?nf(s.length,'safe file')+(ns?' in '+nf(ns,'season'):'')+', '+sz(total(s)):'No safe files in this title');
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
 d.style.setProperty('--h',hue(gname(openGroup)));
 const a=artFor(list[0]), title=(a&&a.title)||gname(openGroup); d.setAttribute('aria-label',title); d.tabIndex=-1;
 const nav=(cls,label,ico,to)=>{const b=h('button',{className:'ibtn '+cls,ariaLabel:label,disabled:!to,onclick:()=>{openGroup=to; renderDrawer()}}); b.innerHTML=dsvg(ico); return dKey(b,cls)};
 const close=h('button',{className:'ibtn close',ariaLabel:'Close',onclick:closeDrawer}); close.innerHTML=dsvg('x'); close.append('Close');   // aria-label for readers; the text node keeps the button findable as text 'Close' (1.1.1 tests), pushed out of sight and clipped by css   // the name is real text (collapsed by css), so the button reads Close to everything, 1.1.1 tests included
 const tile=h('span',{className:'tile'}); if(a&&a.poster)tile.append(h('img',{src:a.poster,alt:''})); else tile.append(h('span',{className:'art',textContent:title,ariaHidden:'true'}));
 const ns=tv?new Set(list.map(seasonNo).filter(x=>x!==null)).size:0, yrs=dYears(list,tv);
 const hero=h('div',{className:'hero'},h('span',{className:'handle'}),h('div',{className:'dnav'},nav('dprev','Previous title','prev',at>0&&vg[at-1][0]),h('span',{className:'dpos',textContent:(at+1)+' of '+vg.length}),nav('dnext','Next title','next',at<vg.length-1&&vg[at+1][0]),h('span',{className:'sp'}),dKey(close,'close')),
  h('div',{className:'dhead'},h('span',{className:'dposter'},tile),h('div',{},h('h2',{textContent:title}),h('p',{className:'sub',textContent:[yrs.length>1?(yrs.length<4?yrs.slice(0,-1).join(', ')+' and '+yrs[yrs.length-1]:yrs.length+' films'):(a&&a.year)||list[0].year,ns?nf(ns,'season'):'',nf(list.length,'file'),sz(total(list))].filter(Boolean).join(' · ')}))));
 const body=h('div',{className:'body'},h('section',{className:'sect first'},dSummary(list,tv))); if(tv)dTv(list,body); else dMovie(list,body);
 const mine=list.filter(f=>picked.has(f.id)), n=mine.length, nsafe=mine.filter(safeHere).length, jk=tab==='junk';
 const sub=!n?'Nothing is ticked here':jk?'Ready to put back':[nsafe?nf(nsafe,'safe file'):'',n>nsafe?(n-nsafe)+' you chose':''].filter(Boolean).join(' and ');
 const keep=h('button',{className:'btn',disabled:!n,title:'Stop showing the '+(n===1?'selected file':n+' selected files'),onclick:()=>ignoreFiles(mine)}); keep.innerHTML=dsvg('eyeoff'); keep.append('Keep');
 const go=h('button',{className:'btn primary',disabled:!n,onclick:()=>{if(jk){closeDrawer(); send('restore',{paths:mine.map(f=>f.path)},'restored')} else askClean(mine)}}); go.innerHTML=jk?'':dsvg('trash'); go.append(jk?'Restore '+n:'Move '+n+' to Junk');
 const gone=h('button',{className:'btn delsel',textContent:'Delete for good...',disabled:!n,onclick:()=>askDelete(mine)});
 d.replaceChildren(hero,body,h('div',{className:'foot'},h('p',{role:'status'},h('b',{textContent:n}),' selected here',h('small',{textContent:sub})),jk?dKey(gone,'gone'):dKey(keep,'keep'),dKey(go,'go')));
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
