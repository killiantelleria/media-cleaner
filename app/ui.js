/* Media Cleaner page script (moved out of ui.html so the page can run under a strict Content-Security-Policy). */
function reportError(m){try{fetch('api/clienterror',{method:'POST',headers:{'X-Cleaner':'1','Content-Type':'application/json'},body:JSON.stringify({m:String(m).slice(0,300),tab:typeof tab==='string'?tab:'',ua:navigator.userAgent.slice(0,80),w:innerWidth})})}catch(e){}}
addEventListener('error',e=>reportError((e.message||'error')+' @'+(e.filename||'').split('/').pop()+':'+e.lineno));
addEventListener('unhandledrejection',e=>reportError('promise: '+(e.reason&&e.reason.message||e.reason)));

const CATS={junk:['Junk files',1],image:['Loose images',1],sample:['Samples',1],folder:['Empty folders',1],dup:['Duplicates',0],parts:['Multi-part films',0],extra:['Extras',0],other:['Other files',0]};
const ICON={tv:'<rect x="3" y="7" width="18" height="12" rx="2"/><path d="m8 3 4 4 4-4"/>',movies:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 4v16M17 4v16M3 9h4M3 15h4M17 9h4M17 15h4"/>',junk:'<path d="M4 7h16M10 11v6M14 11v6M5 7l1 13h12l1-13M9 7V4h6v3"/>',gear:'<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1"/>',broom:'<path d="m19 4-7 7M9 10l5 5-3 6-8-8zM6 16l2-2"/>',x:'<path d="M6 6l12 12M18 6 6 18"/>',req:'<path d="M4 4v6h6M20 20v-6h-6"/><path d="M20 10A8 8 0 0 0 6 6L4 10M4 14a8 8 0 0 0 14 4l2-4"/>'};
const svg=k=>'<svg viewBox="0 0 24 24">'+ICON[k]+'</svg>';
const files=[]; let disk={used:0,total:1}, readOnly=false, prefs=null, runs=[], nextRun='', ignoredList=[], plexSet=false, conn={}, seerrInfo={}, versionInfo={}, reqLoaded=false, reqSeq=0;
let tab='tv', cat=null, q='', openGroup=null;
const picked=new Set();
const safe=f=>!!CATS[f.cat]&&CATS[f.cat][1]===1;
const pickSafe=()=>{picked.clear(); files.forEach(f=>{if(!f.junked&&f.lib===tab&&safe(f))picked.add(f.id)})};
const $=id=>document.getElementById(id);
const sz=b=>b>=1e9?(b/1e9).toFixed(1)+' GB':b>=1e6?Math.round(b/1e6)+' MB':b>0?'under 1 MB':'empty';
const total=a=>a.reduce((t,f)=>t+f.size,0);
const hue=s=>[...s].reduce((h,c)=>(h*31+c.charCodeAt(0))%360,7);
const inTab=()=>files.filter(f=>tab==='junk'?f.junked:(!f.junked&&f.lib===tab));
const shown=()=>inTab().filter(f=>(!cat||f.cat===cat)&&(f.group+' '+f.name).toLowerCase().includes(q));
const groupsOf=list=>list.reduce((m,f)=>m.set(f.group,[...(m.get(f.group)||[]),f]),new Map());
function h(tag,props={},...kids){const e=Object.assign(document.createElement(tag),props); e.append(...kids); return e}
function check(list,label){const c=h('input',{type:'checkbox',ariaLabel:label}); const n=list.filter(f=>picked.has(f.id)).length; c.checked=n===list.length&&n>0; c.indeterminate=n>0&&n<list.length;
 c.onclick=e=>e.stopPropagation(); c.onchange=()=>{list.forEach(f=>c.checked?picked.add(f.id):picked.delete(f.id)); render()}; return c}

const api=async(path,body)=>(await fetch('api/'+path,{method:'POST',headers:{'X-Cleaner':'1','Content-Type':'application/json'},body:JSON.stringify(body||{})})).json();
const LIBS=['tv','movies','junk'];
function go(t){
 if(tab==='settings'&&dirty&&t!=='settings')return modal('Leave without saving?','The changes you made in Settings are not saved yet.','Leave','primary',()=>{dirty=false; go(t)});
 if(t==='organise')splitPlan=null; if(t==='settings'&&tab!=='settings'){draft=null;dirty=false;connDraft={}} if(t==='requests')reqLoaded=false; tab=t;cat=null;closeDrawer();picked.clear(); if(t==='tv'||t==='movies')pickSafe(); render()}
const navFade=()=>{const n=$('nav'); n.classList.toggle('more',n.scrollWidth>n.clientWidth+n.scrollLeft+2)};
addEventListener('resize',()=>navFade()); 
function renderNav(){
 const nav=$('nav'), sl=nav.scrollLeft; nav.innerHTML='';
 const item=(k,label,icon,count,badge)=>{const b=h('button',{className:'nav'+(tab===k?' on':''),onclick:()=>go(k)}); b.innerHTML=svg(icon)+'<span>'+label+'</span>'; if(count!=null)b.append(h('small',{className:badge?'badge':'',textContent:count})); $('nav').append(b)};
 [['tv','TV shows'],['movies','Movies'],['junk','Junk']].forEach(([k,t])=>item(k,t,k,files.filter(f=>k==='junk'?f.junked:(!f.junked&&f.lib===k)).length));
 item('organise','Organise','movies');
 if(seerrInfo.set)item('requests','Requests','req',seerrInfo.failed>0?seerrInfo.failed:null,true);
 item('settings','Settings','gear');
 $('nav').insertAdjacentHTML('beforeend','<div class="disk">Media disk<div class="meter"><i style="width:'+Math.round(100*disk.used/disk.total)+'%"></i></div>'+Math.round(100*disk.used/disk.total)+' % used · '+((disk.total-disk.used)/1e12).toFixed(1)+' TB free</div>');
 nav.scrollLeft=sl; const on=nav.querySelector('.nav.on');   // keep the strip where it was, but bring the active item into view
 if(on&&(on.offsetLeft<nav.scrollLeft||on.offsetLeft+on.offsetWidth>nav.scrollLeft+nav.clientWidth))nav.scrollLeft=on.offsetLeft-(nav.clientWidth-on.offsetWidth)/2;
 navFade()
}
// page header: extra buttons first, then Update Plex (only when Plex is set up, and only on the pages you open: TV shows, Movies, Junk, Organise), right next to the title
function actions(...extra){
 const px=h('button',{className:'btn',textContent:'Update Plex',title:'Ask Plex to rescan its libraries',disabled:readOnly,onclick:async()=>{px.disabled=true;
  try{const r=await api('plex-scan'); toast(r.errors.length?r.errors[0]:'Plex is rescanning'+(r.done?' '+r.done+' libraries':''))}catch(e){toast('That did not work: '+e.message)} px.disabled=readOnly}});
 $('hact').replaceChildren(...extra,...(plexSet&&[...LIBS,'organise'].includes(tab)?[px]:[]))}
function renderHead(){
 const all=inTab(); $('title').textContent={tv:'TV shows',movies:'Movies',junk:'Junk'}[tab]+(readOnly?' (preview, nothing can change)':'');
 $('sub').textContent=tab==='junk'?(all.length?all.length+' files waiting, '+sz(total(all))+'. Restore them or delete them for good.':'Cleaned files wait here until you delete them.')
  :all.length+' files to review in '+groupsOf(all).size+' titles, '+sz(total(all.filter(safe)))+' of safe junk already ticked.';
 actions(); $('filters').replaceChildren(); if(tab==='junk')return;
 Object.entries(CATS).forEach(([k,[label,ok]])=>{const n=all.filter(f=>f.cat===k).length; if(!n)return;
  const b=h('button',{className:'filter'+(cat===k?' on':''),title:ok?'Ticked for you':'Never ticked for you',ariaPressed:cat===k,onclick:()=>{cat=cat===k?null:k;render()}});
  b.innerHTML='<i class="dot'+(ok?'':' check')+'"></i>'+label+' <b>'+n+'</b>'; $('filters').append(b)});
}
function renderGrid(){
 const groups=groupsOf(shown()); $('content').replaceChildren();
 if(!groups.size){$('content').innerHTML='<div class="empty"><b>'+(q?'No matches':tab==='junk'?'Junk is empty':'This library is clean')+'</b>'+(q?'Try another name.':tab==='junk'?'Nothing is waiting to be deleted.':'A new scan will show anything that turns up.')+'</div>';return}
 const grid=h('div',{className:'grid'});
 [...groups].sort().forEach(([name,list])=>{const card=h('div',{className:'poster'}); card.style.setProperty('--h',hue(name));
  const open=h('button',{className:'open',onclick:()=>openDrawer(name)});
  const checkFirst=list.some(f=>!safe(f))&&tab!=='junk';
  const seed=list[0], a=artFor(seed); if(a&&a.poster)card.append(h('img',{src:a.poster,alt:'',loading:'lazy'}));
  open.append(h('span',{className:'mono',textContent:a&&a.poster?'':name.split(' ').filter(w=>/^[A-Za-z0-9]/.test(w)).slice(0,2).map(w=>w[0]).join('')}),
   h('span',{className:'cap'},h('span',{className:'ptitle',textContent:(a&&a.title)||name}),h('span',{className:'pmeta'},h('i',{className:'dot'+(checkFirst?' check':'')}),sz(total(list))+(checkFirst?', check first':''))));
  const cb=check(list,'Tick everything in '+name), pick=h('span',{className:'pick',onclick:e=>{if(e.target!==cb)cb.click()}},cb);
  card.append(open,pick,h('span',{className:'count',textContent:list.length})); grid.append(card)});
 $('content').append(grid);
}
const arts=new Map(), queue=[]; let busy=0;
const libOf=f=>f.lib||tab;
function artFor(f){const key=libOf(f)+'|'+f.group; if(arts.has(key))return arts.get(key); arts.set(key,null); queue.push([key,f,libOf(f)]); pump(); return null}
function pump(){while(busy<3&&queue.length){const [key,f,lib]=queue.shift(); busy++;
 fetch('api/art?'+new URLSearchParams({lib,title:f.group,year:f.year||'',folder:f.folder||''})).then(r=>r.json()).then(a=>{arts.set(key,a)}).catch(()=>{}).finally(()=>{busy--; redraw(); pump()})}}
let pending; function redraw(){clearTimeout(pending); pending=setTimeout(()=>{if(!$('modal').classList.contains('show'))redrawNow()},150)}
function dupRows(sect,items){
  const byKey=new Map(); items.forEach(f=>{const k=f.dupkey||'same film'; if(!byKey.has(k))byKey.set(k,[]); byKey.get(k).push(f)});
  const how=prefs?[(prefs.dupGood.length?prefs.dupGood.map(r=>r+'p').join('/')+' first':'highest resolution'),prefs.dupSource?'better source':'',prefs.dupHevc?'HEVC':'',prefs.dupSize==='smaller'?'smaller file':'larger file'].filter(Boolean).join(', '):'';
  sect.append(h('div',{className:'hint'},h('button',{className:'btn',textContent:'Suggest what to remove, for every pair',onclick:()=>{items.filter(f=>!f.best).forEach(f=>picked.add(f.id)); render()}}),h('small',{textContent:'  keeps the copy that '+how+'. Change this in Settings.'})));
  [...byKey].sort((a,b)=>a[0].localeCompare(b[0],undefined,{numeric:true})).forEach(([key,l])=>{
    l.sort((a,b)=>(b.best-a.best)||(b.size-a.size));
    sect.append(h('div',{className:'hint'},h('b',{textContent:key+' - '+l.length+' copies  '}),h('button',{className:'btn',textContent:'suggest',onclick:()=>{l.filter(f=>!f.best).forEach(f=>picked.add(f.id)); render()}}),' ',h('button',{className:'btn',textContent:'Keep all '+l.length+', never show again',title:'For alternative endings, director cuts and the like: these copies stop appearing in the lists',onclick:()=>ignoreFiles(l)})));
    l.forEach(f=>{const c=check([f],'Tick '+f.name); sect.append(h('label',{className:'row'+(picked.has(f.id)?' sel':'')},c,h('span',{textContent:f.name}),h('small',{textContent:(f.best?'suggested to keep, ':'')+sz(f.size)})))})})}
function renderDrawer(){
 const d=$('drawer'); const list=shown().filter(f=>f.group===openGroup);
 if(!openGroup||!list.length){d.classList.remove('show');$('scrim').classList.remove('show');openGroup=null;return}
 const scroll=d.querySelector('.body')?.scrollTop||0;
 d.style.setProperty('--h',hue(openGroup));
 const close=h('button',{className:'close',ariaLabel:'Close',onclick:closeDrawer}); close.innerHTML=svg('x');
 const body=h('div',{className:'body'});
 Object.entries(CATS).forEach(([k,[label,ok]])=>{const items=list.filter(f=>f.cat===k); if(!items.length)return;
  const sect=h('section',{className:'sect'},h('h3',{},h('label',{className:'hit'},check(items,'Tick all '+label)),label,h('small',{textContent:items.length+', '+sz(total(items))})));
  if(k==='dup')dupRows(sect,items); else items.sort((a,b)=>b.size-a.size).forEach(f=>{const c=check([f],'Tick '+f.name); const row=h('label',{className:'row'+(picked.has(f.id)?' sel':'')},c,h('span',{textContent:f.name}),h('small',{textContent:sz(f.size)})); sect.append(row)});
  if(k==='dup')sect.append(h('p',{className:'hint',textContent:'Tick the copy you want to remove, or use "Keep all, never show again" when each copy is wanted (alternative ending, director cut). You can undo it from the message that appears.'}));
  if(k==='parts'){const jb=h('button',{className:'btn primary',textContent:'Join these '+items.length+' parts into one file',disabled:readOnly,onclick:()=>joinParts(items)}); sect.append(h('div',{className:'hint'},jb),h('p',{className:'hint',textContent:'Joins without re-encoding, checks the length, then moves the parts to Junk. Takes a few minutes for a big film.'}))}
  else if(!ok&&k!=='dup')sect.append(h('p',{className:'hint',textContent:'Not ticked for you: you may want to keep these.'}));
  body.append(sect)});
 const n=list.filter(f=>picked.has(f.id)).length;
 d.replaceChildren(h('div',{className:'hero'},close,h('h2',{textContent:(artFor(list[0])||{}).title||openGroup}),h('p',{className:'sub',textContent:[(artFor(list[0])||{}).year,list.length+' files',sz(total(list))].filter(Boolean).join(', ')})),body,
  h('div',{className:'foot'},h('p',{textContent:n+' ticked here'}),h('button',{className:'btn',textContent:'Close',onclick:closeDrawer}),
   tab!=='junk'?h('button',{className:'btn',disabled:!n,textContent:'Keep '+n+' here',title:'Ignore: stop showing these',onclick:()=>ignoreFiles(list.filter(f=>picked.has(f.id)))}):'',
   h('button',{className:'btn primary',disabled:!n,textContent:tab==='junk'?'Restore '+n:'Clean '+n+(n===1?' file':' files')+' here',onclick:()=>{const mine=list.filter(f=>picked.has(f.id));
    if(tab==='junk'){closeDrawer();send('restore',{paths:mine.map(f=>f.path)},'restored')}else askClean(mine)}})));
 body.scrollTop=scroll; d.classList.add('show'); $('scrim').classList.add('show');
}
const openDrawer=name=>{openGroup=name;renderDrawer();$('drawer').querySelector('.close').focus()};
const closeDrawer=()=>{openGroup=null;$('drawer').classList.remove('show');$('scrim').classList.remove('show')};
function renderBar(){
 const s=inTab().filter(f=>picked.has(f.id)); const bar=$('bar'); const p=h('p'); p.innerHTML='<b>'+s.length+'</b> ticked, '+sz(total(s));
 const every=shown(), allOn=every.length>0&&every.every(f=>picked.has(f.id));
 bar.replaceChildren(p,h('button',{className:'btn',textContent:allOn?'Untick all':(cat||q?'Tick these ':'Tick all ')+every.length,disabled:!every.length,onclick:()=>{if(allOn)picked.clear(); else every.forEach(f=>picked.add(f.id)); render()}}));
 if(tab!=='junk')bar.append(h('button',{className:'btn',textContent:'Keep (ignore) ticked',title:'These files will stop appearing in the lists',disabled:!s.length,onclick:()=>ignoreFiles(s)}));
 if(tab==='junk')bar.append(h('button',{className:'btn primary',textContent:'Restore ticked',disabled:!s.length,onclick:()=>{send('restore',{paths:s.map(f=>f.path)},'restored')}}),
  h('button',{className:'btn danger',textContent:'Delete for good',disabled:!inTab().length,onclick:askDelete}));
 else bar.append(h('button',{className:'btn primary',textContent:s.length?'Clean '+s.length+' files':'Clean',disabled:!s.length,onclick:()=>askClean(s)}));
}
function modal(title,text,okText,okClass,onOk,word){
 const m=$('modal'); const done=()=>m.classList.remove('show');
 const ok=h('button',{className:'btn '+okClass,textContent:okText,onclick:()=>{done();onOk()}});
 const box=h('div',{className:'box',role:'alertdialog'},h('h2',{textContent:title}),h('p',{textContent:text}));
 if(word){ok.disabled=true; const i=h('input',{placeholder:'Type '+word+' to confirm',autocomplete:'off',oninput:()=>ok.disabled=i.value!==word}); box.append(i)}
 box.append(h('div',{className:'actions'},h('button',{className:'btn',textContent:'Cancel',onclick:done}),ok)); m.replaceChildren(box); m.classList.add('show'); (box.querySelector('input')||ok).focus();
}
function askClean(s){
 const videos=s.filter(f=>f.cat==='dup'||f.cat==='extra').length;
 const dk=f=>f.group+'|'+(f.dupkey||''); const tk=new Map(), al=new Map(); s.filter(f=>f.cat==='dup').forEach(f=>tk.set(dk(f),(tk.get(dk(f))||0)+1)); files.filter(f=>!f.junked&&f.lib===tab&&f.cat==='dup').forEach(f=>al.set(dk(f),(al.get(dk(f))||0)+1)); const lost=[...tk].filter(([k,n])=>n===al.get(k)).length;
 modal('Move '+s.length+' files to Junk?',sz(total(s))+' in total'+(videos?', including '+videos+' videos you ticked yourself':'')+'. Nothing is deleted and you can restore them.'+(lost?' WARNING: in '+lost+' title(s) you ticked every duplicate copy, so no copy would remain.':''),'Move to Junk','primary',()=>{
  closeDrawer(); send('quarantine',{lib:tab,paths:[...new Set(s.map(f=>f.path))]},'moved to Junk',()=>send('restore',{paths:s.map(f=>f.path)},'restored'))});
}
function askDelete(){const all=inTab(); modal('Delete '+all.length+' files for good?','This frees '+sz(total(all))+' and cannot be undone.','Delete','danger',()=>{send('delete',{},'deleted')},'DELETE')}
let timer; function toast(text,undo,stay){const t=$('toast'); t.replaceChildren(h('span',{textContent:text})); if(undo)t.append(h('button',{textContent:'Undo',onclick:()=>{undo();t.classList.remove('show')}})); t.classList.add('show'); clearTimeout(timer); if(!stay)timer=setTimeout(()=>t.classList.remove('show'),6000)}
async function load(silent){
 if(!silent)$('content').innerHTML='<div class="empty"><b>Scanning your library</b>This can take a minute.</div>';
 const d=await (await fetch('api/all')).json(); disk=d.disk; readOnly=d.readOnly; prefs=d.settings; runs=d.runs; nextRun=d.next; ignoredList=d.ignored||[]; plexSet=!!(d.plex&&d.plex.set); conn=d.conn||{}; seerrInfo=d.seerr||{}; versionInfo=d.version||{}; files.length=0;
 Object.keys(prefs.low).forEach(k=>CATS[k][1]=prefs.low[k]?1:0);
 ['tv','movies'].forEach(lib=>{const seen=new Set(); d[lib].forEach(f=>{if(seen.has(f.path))return; seen.add(f.path); files.push({...f,id:f.path,lib,junked:false})})});
 d.junk.forEach(f=>files.push({...f,id:'junk:'+f.path,junked:true}));
 if(silent){const ids=new Set(files.map(f=>f.id)); [...picked].forEach(i=>{if(!ids.has(i))picked.delete(i)})} else {picked.clear(); if(tab==='tv'||tab==='movies')pickSafe()}
 render()}
new ResizeObserver(()=>document.documentElement.style.setProperty('--barh',$('bar').offsetHeight+'px')).observe($('bar'));
const mutate=fn=>{const keep=files.filter(fn); files.length=0; files.push(...keep)};
async function send(what,body,verb,undo){
 const paths=new Set(body.paths||[]); toast(what==='quarantine'?'Moving '+paths.size+' files to Junk...':what==='restore'?'Restoring...':'Working...',null,true);
 $('bar').querySelectorAll('button').forEach(b=>b.disabled=true);
 let r; try{r=await (await fetch('api/'+what,{method:'POST',headers:{'X-Cleaner':'1','Content-Type':'application/json'},body:JSON.stringify(body)})).json()}catch(e){toast('That did not work: '+e.message); render(); return}
 const failed=new Set((r.errors||[]).map(e=>e.split(': ')[0]));
 if(what==='quarantine')files.forEach(f=>{if(!f.junked&&paths.has(f.path)&&!failed.has(f.path)){picked.delete(f.id); f.junked=true; f.id='junk:'+f.path}});
 else if(what==='restore')mutate(f=>!(f.junked&&paths.has(f.path)&&!failed.has(f.path)));
 else if(what==='delete')mutate(f=>!f.junked);
 picked.clear(); if(tab==='tv'||tab==='movies')pickSafe(); render();
 toast(r.errors.length?r.done+' '+verb+'. '+r.errors[0]:r.done+' files '+verb, r.done&&!r.errors.length?undo:null);
 load(true)}  // the page already shows the result; the full scan only confirms it in the background
const HELP={junk:['Junk file types','Text files, info files, links, torrents and system leftovers.'],image:['Loose images','Pictures that are not posters, fanart or episode thumbnails.'],sample:['Samples','Short preview videos named sample.'],folder:['Empty folders','Folders with nothing inside.'],extra:['Extras','Videos under 50 MB, such as deleted scenes.'],other:['Other files','Anything else: mp3, documents and so on.']};
const STABS=[['cleaning','Cleaning','What counts as low risk, and when it gets cleaned on its own.'],['duplicates','Duplicates','Which copy to suggest keeping when a film or episode is there twice.'],['connections','Connections','How the cleaner talks to Seerr and Plex.'],['seerr','Seerr retry','Sending failed Seerr requests again once a day.'],['logs','Logs','What the cleaner did, kept 14 days.'],['about','About','Which version is running.']];
let sTab='cleaning', draft=null, dirty=false, connDraft={}, saving=false;
const GITHUB='https://github.com/killiantelleria/media-cleaner';
const touch=()=>{dirty=true; saveBar()};
const toggle=(on,set,title,text,extra,locked)=>{const c=h('input',{type:'checkbox',checked:on,disabled:!!locked,ariaLabel:title}); c.onchange=()=>{set(c.checked); touch()};
 const t=h('div',{},h('b',{textContent:title})); if(extra)t.append(h('span',{className:'risk',textContent:extra})); t.append(h('small',{textContent:text})); return h('label',{className:'opt'},c,t)};
const sel=(opts,val,set,label)=>{const e=h('select',{className:'field',ariaLabel:label}); opts.forEach(([v,t])=>e.append(h('option',{value:v,textContent:t,selected:String(v)===String(val)}))); e.onchange=()=>{set(e.value); touch()}; return e};
const num=(v,set,label)=>{const e=h('input',{type:'number',min:0,className:'field',value:v,ariaLabel:label}); e.style.width='96px'; e.onchange=()=>{set(Number(e.value)); touch()}; return e};
const cv=k=>connDraft[k]!==undefined?connDraft[k]:(k==='seerrUrl'||k==='plexUrl'?conn[k]||'':'');
function saveBar(){
 const bar=$('bar'); bar.className='bar sbar'; bar.style.display='';
 bar.replaceChildren(h('p',{},h('b',{className:dirty?'dirty':'',textContent:dirty?'Unsaved changes':'All saved'}),readOnly?h('small',{textContent:'  Preview: nothing can be saved'}):''),h('button',{className:'btn primary',textContent:saving?'Saving...':'Save',disabled:saving||readOnly,onclick:saveAll}))}
async function saveAll(){
 if(saving)return; saving=true; saveBar(); const errs=[], did=[];
 try{
  let r=await api('settings',draft); errs.push(...(r.errors||[])); if(!errs.length){did.push('settings'); prefs=JSON.parse(JSON.stringify(draft))}
  if(!errs.length&&Object.keys(connDraft).length){r=await api('secrets',{seerrUrl:cv('seerrUrl'),seerrKey:cv('seerrKey'),plexUrl:cv('plexUrl'),plexToken:cv('plexToken')}); errs.push(...(r.errors||[])); if(!errs.length)did.push('connections')}
 }catch(e){errs.push('That did not work: '+e.message)}
 saving=false;
 if(errs.length){toast((did.length?'Settings saved, connections not: ':'')+errs[0]); saveBar(); return}
 toast('Saved: '+did.join(' and ')); draft=null; dirty=false; connDraft={}; saveBar();   // say All saved now: /api/all can be slow
 try{await load(true)}catch(e){render()}}
function connButtons(){
 const post=async(what,body)=>{try{return await api(what,body)}catch(e){return {errors:['That did not work: '+e.message]}}};
 const forget=(key,title,text,done)=>h('button',{className:'btn',textContent:'Forget '+title,onclick:()=>modal('Forget the saved '+title+'?',text,'Forget','primary',async()=>{const r=await post('secrets',{clear:[key]}); toast(r.errors.length?r.errors[0]:done); load(true)})});
 return [forget('seerrKey','Seerr key','Daily retries stop until you type a key again.','Seerr key forgotten'),forget('plexToken','Plex token','The cleaner will stop telling Plex to rescan until you type a token again.','Plex token forgotten'),
  h('button',{className:'btn',textContent:'Test Seerr',onclick:async()=>{const r=await post('seerr-test',{seerrUrl:cv('seerrUrl'),seerrKey:cv('seerrKey')}); toast(r.errors.length?r.errors[0]:'Seerr works: signed in as '+r.who+'. Failed requests waiting: '+r.failed)}}),
  h('button',{className:'btn',textContent:'Test Plex',onclick:async()=>{const r=await post('plex-test',{plexUrl:cv('plexUrl'),plexToken:cv('plexToken')}); toast(r.errors.length?r.errors[0]:'Plex works: '+r.libraries+' libraries')}})]}
function cleaningTab(s,p){
 p.append(h('h3',{textContent:'Low risk: ticked for you and allowed on the schedule'}));
 Object.entries(HELP).forEach(([k,[title,text]])=>{p.append(toggle(s.low[k],v=>s.low[k]=v,title,text,(k==='extra'||k==='other')?'high risk by default':''))});
 p.append(toggle(false,()=>{},'Duplicates','Never cleaned automatically: only you know which copy to keep.','always high risk',true));
 const list=(label,value,set,ph)=>{const i=h('input',{className:'field wide',value,placeholder:ph,ariaLabel:label}); i.oninput=()=>{set(i.value.split(',').map(x=>x.trim()).filter(Boolean)); touch()}; p.append(h('h3',{textContent:label}),i)};
 list('File types treated as junk (comma separated)',s.extensions.join(', '),v=>s.extensions=v,'.txt, .nfo, .url');
 list('Never touch names containing',s.keep.join(', '),v=>s.keep=v,'for example: Director, Extras');
 p.append(h('h3',{textContent:'Schedule'}));
 p.append(toggle(s.schedule.on,v=>s.schedule.on=v,'Clean low-risk files automatically','They are moved to Junk, where you can restore them.'+(nextRun?' Next run: '+nextRun+'.':'')));
 const time=h('input',{type:'time',className:'field',value:s.schedule.time,ariaLabel:'Time'}); time.onchange=()=>{s.schedule.time=time.value; touch()};
 p.append(h('div',{className:'inline'},sel([['daily','Every day'],['weekly','Every week']],s.schedule.every,v=>s.schedule.every=v,'How often'),sel(['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'].map((d,i)=>[i,d]),s.schedule.day,v=>s.schedule.day=Number(v),'Day, for weekly'),'at',time));
 p.append(h('h3',{textContent:'Safety'}),h('div',{className:'inline'},'Delete from Junk after',num(s.purgeDays,v=>s.purgeDays=v,'Days'),'days (0 = never)'),h('div',{className:'inline'},'Stop an automatic run above',num(s.limit,v=>s.limit=v,'Limit'),'files'));
 p.append(h('h3',{textContent:'Clean now'}),h('div',{className:'inline'},h('button',{className:'btn',textContent:'Run low-risk clean now',onclick:()=>modal('Clean all low-risk files now?','They are moved to Junk and can be restored. The saved settings are used'+(dirty?', not the changes you have not saved yet.':'.'),'Clean now','primary',()=>send('run',{},'moved to Junk'))})));
 p.append(h('h3',{textContent:'Kept (ignored) items: '+ignoredList.length}));
 if(!ignoredList.length)p.append(h('p',{className:'sub',textContent:'Nothing ignored. Use "Keep (ignore)" on files you want left alone, such as an alternate ending.'}));
 ignoredList.forEach(i=>p.append(h('div',{className:'opt'},h('div',{},h('b',{textContent:i.group+' / '+i.name}),h('small',{textContent:i.cat+', since '+i.when})),h('button',{className:'btn',textContent:'Stop ignoring',onclick:async()=>{await api('unignore',{lib:i.lib,paths:[i.path]}); load()}}))))}
function duplicatesTab(s,p){
 const again=()=>{touch(); renderSettings()};
 p.append(h('h3',{textContent:'Which copy to suggest keeping'}));
 const presets=h('div',{className:'inline'},h('small',{textContent:'Presets: '}),
  h('button',{className:'btn',textContent:'Save space',onclick:()=>{s.dupGood=[1080,720]; s.dupSource=true; s.dupHevc=true; s.dupSize='smaller'; again()}}),
  h('button',{className:'btn',textContent:'Best quality',onclick:()=>{s.dupGood=[]; s.dupSource=true; s.dupHevc=true; s.dupSize='larger'; again()}}));
 const res=h('div',{className:'inline'},h('span',{textContent:'Good enough (all equal):'}));
 [2160,1080,720,480].forEach(r=>{const c=h('input',{type:'checkbox',checked:s.dupGood.includes(r),ariaLabel:r+'p'}); c.onchange=()=>{s.dupGood=c.checked?[...new Set([...s.dupGood,r])].sort((a,b)=>b-a):s.dupGood.filter(x=>x!==r); touch()}; res.append(h('label',{className:'chk'},c,r===2160?'4K':r+'p'))});
 const yn=(opts,val,set,label)=>sel(opts.map(([v,t])=>[String(v),t]),String(val),v=>set(v==='true'),label);
 p.append(presets,res,h('div',{className:'inline'},yn([[true,'Prefer a better source'],[false,'Ignore where the video came from']],s.dupSource,v=>s.dupSource=v,'Source')),
  h('div',{className:'inline'},yn([[true,'Prefer HEVC (x265)'],[false,'Ignore the encoding']],s.dupHevc,v=>s.dupHevc=v,'HEVC')),
  h('div',{className:'inline'},sel([['smaller','Between equals, keep the smaller file'],['larger','Between equals, keep the larger file']],s.dupSize,v=>s.dupSize=v,'Size')),
  h('p',{className:'sub',textContent:'A better source means BluRay and WEB-DL over HDTV, DVD or a camera copy. HEVC (x265) gives smaller files at the same quality. With nothing ticked, the highest resolution wins. This only suggests which boxes to tick: nothing is removed until you press Clean.'}))}
function connectionsTab(s,p){
 p.append(h('p',{className:'sub',textContent:'Saved on the server in the cleaner\'s own settings. Keys are never shown again: leave a key box empty to keep the saved one. Test checks what is typed in the boxes, before you save.'}));
 p.append(h('details',{className:'sub'},h('summary',{textContent:'Where do I find these?'}),
  h('p',{},h('b',{textContent:'Seerr address'}),': the address you open Seerr at in your browser, with its port, for example http://192.168.1.20:5055 (use the server\'s IP address, not "localhost").'),
  h('ol',{},h('li',{textContent:'Open Seerr and sign in as the admin.'}),h('li',{textContent:'Click the gear (Settings), then General.'}),h('li',{textContent:'Copy the API Key shown at the top and paste it into "Seerr API key" here.'}),h('li',{textContent:'Press Test Seerr: it should say who it signed in as.'})),
  h('p',{},h('b',{textContent:'Plex address'}),': http://<server IP>:32400, for example http://192.168.1.20:32400.'),
  h('ol',{},h('li',{textContent:'Open Plex in a browser (app.plex.tv) and sign in to your server.'}),h('li',{textContent:'Open any movie or episode, click the three dots, then Get Info, then View XML.'}),h('li',{textContent:'In the address bar of the new tab find X-Plex-Token= and copy what follows it (up to the next &).'}),h('li',{textContent:'Paste it into "Plex token" here and press Test Plex. Never share that token: it works like a password.'})),
  h('p',{textContent:'The cleaner keeps these in its own settings on the server and never shows a key again. Use the Forget buttons to remove a saved key.'})));
 const field=(k,label,ph,type)=>{const i=h('input',{className:'field wide',value:cv(k),placeholder:ph,type:type||'text',autocomplete:'off',ariaLabel:label}); i.oninput=()=>{connDraft[k]=i.value; touch()}; return i};
 p.append(h('h3',{textContent:'Seerr'}),field('seerrUrl','Seerr address','Seerr address, for example http://192.168.1.20:5055'),field('seerrKey','Seerr API key',conn.seerrSet?'Seerr API key: saved (type to replace)':'Seerr API key (Seerr > Settings > General)','password'),
  h('h3',{textContent:'Plex'}),field('plexUrl','Plex address','Plex address, for example http://192.168.1.20:32400'),field('plexToken','Plex token',conn.plexSet?'Plex token: saved (type to replace)':'Plex token','password'),
  h('div',{className:'inline'},...connButtons()));
 p.append(h('h3',{textContent:'Telling Plex'}));
 if(!plexSet)p.append(h('p',{className:'sub',textContent:'Not connected. Add the Plex address and token above to let the cleaner tell Plex to rescan after changes.'}));
 else p.append(toggle(s.plexAuto,v=>s.plexAuto=v,'Tell Plex to rescan after every change','After a join, a move into folders, or cleaning videos.'),
  toggle(s.plexTrash,v=>s.plexTrash=v,'Also empty Plex\'s trash after the rescan','Joined parts and cleaned copies stop showing as Unavailable. Only entries whose file is gone are removed; anything with a file on disk stays, with its watched marks.'),
  h('p',{className:'sub',textContent:'To rescan right now, use the Update Plex button at the top of the page.'}))}
function seerrTab(s,p){
 if(!seerrInfo.set){p.append(h('p',{className:'sub',textContent:'Add the Seerr address and key under Connections first.'}),h('div',{className:'inline'},h('button',{className:'btn',textContent:'Go to Connections',onclick:()=>{sTab='connections'; renderSettings()}}))); return}
 const last=seerrInfo.last;
 p.append(h('h3',{textContent:'Daily retry'}),toggle(s.seerrRetry.on,v=>s.seerrRetry.on=v,'Retry failed requests once a day','Requests Seerr marked as failed (for example when a movie lookup was blocked) are sent again. Nothing is created, approved, declined or deleted.'+(seerrInfo.next?' Next run: '+seerrInfo.next+'.':'')));
 const st=h('input',{type:'time',className:'field',value:s.seerrRetry.time,ariaLabel:'Retry time'}); st.onchange=()=>{s.seerrRetry.time=st.value; touch()};
 p.append(h('div',{className:'inline'},'Every day at',st),
  h('p',{className:'sub',textContent:last?'Last run: '+last.when+' ('+last.how+'): '+last.found+' failed, '+last.retried+' sent again, '+last.stillFailed+' still failed. '+(last.note||''):'No retry has run yet.'}),
  h('div',{className:'inline'},h('button',{className:'btn',textContent:'See the failed requests',onclick:()=>go('requests')})))}
function logsTab(s,p){
 p.append(h('h3',{textContent:'Log (kept 14 days)'}));
 const pre=h('pre',{className:'log',textContent:'Loading...'});
 const loadLog=async()=>{pre.textContent=(await (await fetch('api/log?lines=150')).text())||'Nothing logged yet.'; pre.scrollTop=pre.scrollHeight};
 p.append(h('div',{className:'inline'},h('button',{className:'btn',textContent:'Refresh',onclick:loadLog}),h('a',{href:'api/log?lines=5000',download:'cleaner-log.txt',textContent:'Download',className:'btn'})),pre); loadLog();
 p.append(h('h3',{textContent:'Last runs'}));
 if(!runs.length)p.append(h('p',{className:'sub',textContent:'No automatic runs yet.'}));
 runs.forEach(r=>p.append(h('div',{className:'opt'},h('div',{},h('b',{textContent:r.when+', '+r.how}),h('small',{textContent:r.moved+' moved to Junk, '+r.deleted+' deleted. '+r.note})))))}
function aboutTab(s,p){
 const v=versionInfo||{}, built=[v.build?'Build '+v.build:'',v.deployed?(v.build?'deployed ':'Deployed ')+v.deployed:''].filter(Boolean).join(', ');
 p.append(h('h3',{textContent:'Media Cleaner'}),h('div',{className:'about'},h('p',{},h('b',{textContent:v.number?'Version '+v.number:'Version unknown'})),built?h('p',{className:'sub',textContent:built}):'',
  h('p',{className:'inline'},h('a',{className:'btn',href:GITHUB,target:'_blank',rel:'noopener',textContent:'GitHub: killiantelleria/media-cleaner'}))))}
function renderSettings(){
 const info=STABS.find(t=>t[0]===sTab)||STABS[0]; sTab=info[0];
 $('title').textContent='Settings'+(readOnly?' (preview, nothing can change)':''); $('sub').textContent=info[2]; $('filters').replaceChildren(); actions();
 if(!draft)draft=JSON.parse(JSON.stringify(prefs));
 const tabs=h('div',{className:'tabs',role:'tablist',ariaLabel:'Settings'}); let on=null;
 STABS.forEach(([k,t])=>{const b=h('button',{className:'tab',role:'tab',textContent:t,onclick:()=>{sTab=k; renderSettings()}}); b.setAttribute('aria-selected',String(k===sTab)); if(k===sTab)on=b; tabs.append(b)});
 const p=h('div',{className:'panel',role:'tabpanel'}); ({cleaning:cleaningTab,duplicates:duplicatesTab,connections:connectionsTab,seerr:seerrTab,logs:logsTab,about:aboutTab})[sTab](draft,p);
 $('content').replaceChildren(tabs,p); saveBar(); on.scrollIntoView({block:'nearest',inline:'center'})}
function redrawNow(){if(LIBS.includes(tab))renderGrid()}
async function ignoreFiles(items){
  const paths=[...new Set(items.map(f=>f.path))], lib=items[0].lib||tab; closeDrawer();
  const r=await (await fetch('api/ignore',{method:'POST',headers:{'X-Cleaner':'1','Content-Type':'application/json'},body:JSON.stringify({lib,paths})})).json();
  const gone=new Set(paths); mutate(f=>!(!f.junked&&gone.has(f.path))); picked.clear(); render(); load(true); toast(r.done+' kept: they will not show up again',async()=>{await fetch('api/unignore',{method:'POST',headers:{'X-Cleaner':'1','Content-Type':'application/json'},body:JSON.stringify({lib,paths})}); load()})}
async function joinParts(items){
  const r=await (await fetch('api/join',{method:'POST',headers:{'X-Cleaner':'1','Content-Type':'application/json'},body:JSON.stringify({lib:items[0].lib||tab,paths:items.map(f=>f.path)})})).json();
  if(r.errors.length){toast(r.errors[0]);return}
  const tick=async()=>{const js=await (await fetch('api/jobs')).json(); const j=js[js.length-1];
    if(j.status==='running'){toast('Joining... '+j.progress+'%'); setTimeout(tick,3000)} else {toast(j.msg); load()}}; tick()}
const REL=(s)=>{const t=new Date(/(Z|[+-]\d\d:?\d\d)$/i.test(String(s))?s:s+'Z').getTime();   // Seerr's time is UTC; a string with no zone is read as UTC too
 if(!t)return ''; const m=Math.floor((Date.now()-t)/60000); return m<1?'just now':m<60?m+' min ago':m<1440?Math.floor(m/60)+' h ago':Math.floor(m/1440)+(m<2880?' day ago':' days ago')};
async function retryRequests(id,btn){
 const one=id!=null;
 document.querySelectorAll('#content .rrow button,#hact button').forEach(b=>b.disabled=true);
 if(btn)btn.textContent=one?'Sending...':'Sending all...';
 const note=$('content').querySelector('.panel'); if(note)note.prepend(h('p',{className:'sub sendnote',textContent:'This can take a few seconds per request'}));
 let r; try{r=await api('seerr-retry',one?{id}:{})}catch(e){toast('That did not work: '+e.message); return tab==='requests'?renderRequests(true):undefined}
 toast(one?(r.done>0&&!r.errors.length?'Sent again':'Could not send request again'):r.errors.length?r.errors[0]:'Sent again: '+r.done+'. Still failed: '+r.stillFailed); if(tab==='requests')renderRequests(true)}
async function renderRequests(quiet){
 if(tab!=='requests')return;   // never write a header for a page the owner already left
 $('title').textContent='Requests'+(readOnly?' (preview, nothing can change)':''); $('sub').textContent='Seerr requests that failed, and when they are sent again.'; $('filters').replaceChildren();
 const all=h('button',{className:'btn primary',textContent:'Retry all',disabled:true,onclick:()=>retryRequests(null,all)}); actions(all);
 if(!quiet)$('content').innerHTML='<div class="empty"><b>Asking Seerr</b>This can take a few seconds.</div>';
 const seq=++reqSeq; let d; try{d=await (await fetch('api/seerr-requests')).json()}catch(e){d={set:true,next:'',error:'The cleaner did not answer: '+e.message}}
 if(tab!=='requests'||seq!==reqSeq)return;   // the page moved on, or a newer answer is coming
 d.failed=d.failed||[]; d.history=d.history||[]; reqLoaded=true; if(d.set&&!d.error){seerrInfo.failed=d.failed.length; renderNav()}
 all.disabled=readOnly||!d.failed.length;
 const p=h('div',{className:'panel'}); p.append(h('h3',{textContent:'Failed requests'+(d.failed.length?' ('+d.failed.length+')':'')}));
 if(!d.set)p.append(h('div',{className:'empty'},h('b',{textContent:'Seerr is not connected'}),'Add the Seerr address and key under Connections.'));
 else if(d.error)p.append(h('div',{className:'empty alert'},h('b',{textContent:/^Seerr (did not answer|took too long)/.test(d.error)?'Seerr did not answer':'Seerr returned an error'}),d.error,h('div',{className:'inline'},h('button',{className:'btn',textContent:'Try again',onclick:()=>renderRequests(true)}))));
 else if(!d.failed.length)p.append(h('div',{className:'empty'},h('b',{textContent:'Nothing failed'}),'Every request Seerr knows about went through.'));
 else{ if(d.total>d.failed.length)p.append(h('p',{className:'sub',textContent:'Showing '+d.failed.length+' of '+d.total+' failed requests'}));
 d.failed.forEach(f=>{const rb=h('button',{className:'btn',textContent:'Retry',ariaLabel:'Retry '+f.title,disabled:readOnly,onclick:()=>retryRequests(f.id,rb)}); p.append(h('div',{className:'rrow'},h('div',{},h('b',{textContent:f.title+(f.year?' ('+f.year+')':'')}),h('span',{className:'tag',textContent:f.type==='tv'?'TV':'Movie'}),h('small',{textContent:'Requested by '+(f.requestedBy||'someone')+(REL(f.created)?', '+REL(f.created):'')})),rb))})}
 p.append(h('h3',{textContent:'Next run'}),h('p',{className:'sub',textContent:d.next?'Next automatic retry: '+d.next+'.':d.set?'Automatic retry is off.':'Not connected, so nothing is retried.'}),
  h('div',{className:'inline'},h('button',{className:'btn',textContent:'Retry schedule',onclick:()=>{sTab=d.set?'seerr':'connections'; go('settings')}})));
 p.append(h('h3',{textContent:'Last runs'})); if(!d.history.length)p.append(h('p',{className:'sub',textContent:'No retry has run yet.'}));
 d.history.forEach(r=>p.append(h('div',{className:'opt'},h('div',{},h('b',{textContent:r.when+', '+r.how}),h('small',{textContent:r.ok===false?'Could not reach Seerr'+(r.note?': '+r.note:''):'found '+r.found+', sent again '+r.retried+(r.stillFailed<=r.found?', still failed '+r.stillFailed:'')+'. '+(r.note||'')})))));
 $('content').replaceChildren(p)}
let splitPlan=null, splitSel=new Set();
async function renderOrganise(){
  $('title').textContent='Organise movies'+(readOnly?' (preview, nothing can change)':''); $('filters').replaceChildren(); $('bar').style.display='none'; actions();
  $('sub').textContent='Give each film its own folder (Title (Year)), the way Radarr and Plex expect. You see the plan first, and the last move can be undone.';
  if(!splitPlan){$('content').innerHTML='<div class="empty"><b>Looking for collection folders</b>This takes a few seconds.</div>';
    const d=await (await fetch('api/split')).json(); splitPlan=d; splitSel=new Set(d.items.filter(i=>!i.blocked).map(i=>i.id))}
  const p=h('div',{className:'panel'}); const items=splitPlan.items;
  if(splitPlan.undo)p.append(h('div',{className:'opt'},h('div',{},h('b',{textContent:'Last move: '+splitPlan.undo.when}),h('small',{textContent:splitPlan.undo.count+' files moved. Undo puts them all back where they were.'})),
    h('button',{className:'btn',textContent:'Undo the last move',disabled:readOnly,onclick:async()=>{const r=await (await fetch('api/split-undo',{method:'POST',headers:{'X-Cleaner':'1','Content-Type':'application/json'},body:'{}'})).json(); splitPlan=null; await load(); toast(r.errors.length?r.errors[0]:r.done+' files put back'); go('organise')}})));
  if(!items.length){p.append(h('div',{className:'empty'},h('b',{textContent:'Every film already has its own folder'}),document.createTextNode('Nothing to organise.')))}
  else{
    const sel=items.filter(i=>splitSel.has(i.id));
    p.append(h('p',{className:'sub',textContent:items.length+' films in '+new Set(items.map(i=>i.collection)).size+' folders. Plex: watched marks are kept per file, so check them after (keep "Empty trash" off in Plex until you have).'}));
    const go2=h('button',{className:'btn primary',textContent:'Move '+sel.length+' films into their own folders',disabled:readOnly||!sel.length,onclick:async()=>{
      if(!confirm('Move '+sel.length+' films? Nothing is overwritten and you can undo it.'))return;
      const r=await (await fetch('api/split',{method:'POST',headers:{'X-Cleaner':'1','Content-Type':'application/json'},body:JSON.stringify({ids:sel.map(i=>i.id)})})).json();
      splitPlan=null; await load(); toast(r.errors.length?r.done+' moved. '+r.errors[0]:r.done+' films moved'); go('organise')}});
    p.append(h('div',{className:'inline'},go2,h('button',{className:'btn',textContent:'Untick all',onclick:()=>{splitSel.clear(); renderOrganise()}})));
    const groups=new Map(); items.forEach(i=>{if(!groups.has(i.collection))groups.set(i.collection,[]); groups.get(i.collection).push(i)});
    groups.forEach((list,name)=>{
      const all=h('input',{type:'checkbox',checked:list.every(i=>splitSel.has(i.id)||i.blocked),ariaLabel:'Tick all of '+name}); all.onchange=()=>{list.forEach(i=>{if(!i.blocked)all.checked?splitSel.add(i.id):splitSel.delete(i.id)}); renderOrganise()};
      p.append(h('h3',{},h('label',{className:'hit'},all),' '+name+' ',h('small',{textContent:list.length+' films'})));
      list.forEach(i=>{const c=h('input',{type:'checkbox',checked:splitSel.has(i.id),disabled:!!i.blocked,ariaLabel:i.film}); c.onchange=()=>{c.checked?splitSel.add(i.id):splitSel.delete(i.id); renderOrganise()};
        p.append(h('label',{className:'opt'},c,h('div',{},h('b',{textContent:i.film}),h('small',{textContent:i.files.map(f=>f.from.split('/').pop()).join('  +  ')+(i.blocked?'   BLOCKED: '+i.blocked:'')})),h('small',{textContent:sz(i.size)})))})})}
  $('content').replaceChildren(p)}
function render(){renderNav(); document.querySelector('.search').hidden=!LIBS.includes(tab); if(tab==='organise'){$('bar').style.display='none'; return renderOrganise()} if(tab==='settings')return renderSettings(); if(tab==='requests'){$('bar').style.display='none'; return renderRequests(reqLoaded)}
 $('bar').className='bar'; $('bar').style.display=''; renderHead();renderGrid();renderBar();renderDrawer()}
$('q').oninput=e=>{q=e.target.value.trim().toLowerCase();render()};
$('scrim').onclick=closeDrawer; $('nav').addEventListener('scroll',navFade,{passive:true});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){$('modal').classList.contains('show')?$('modal').classList.remove('show'):closeDrawer()}});
// kNAS sign-in: the bar on top, the CSRF token on every change, and no lost ticks when the session ends
KNAS.patchFetch(); KNAS.noticeTarget='main';
KNAS.whenSignedOut=()=>{try{sessionStorage.setItem('mc-picked',JSON.stringify({tab,ids:[...picked]}))}catch(e){} $('bar').querySelectorAll('button').forEach(b=>b.disabled=true)};
KNAS.init('cleaner').then(()=>load()).then(()=>{
 let kept=null; try{kept=JSON.parse(sessionStorage.getItem('mc-picked')||'null'); sessionStorage.removeItem('mc-picked')}catch(e){}
 if(kept&&kept.ids&&kept.ids.length){if(kept.tab!==tab)go(kept.tab); const ids=new Set(files.map(f=>f.id)); picked.clear(); kept.ids.forEach(i=>{if(ids.has(i))picked.add(i)}); render(); toast(picked.size+' ticked files kept from before you signed in again')}
 else if(location.hash==='#settings')go('settings'); else if(location.hash==='#requests')go('requests'); else if(location.hash.startsWith('#open='))openDrawer(decodeURIComponent(location.hash.slice(6)))});
