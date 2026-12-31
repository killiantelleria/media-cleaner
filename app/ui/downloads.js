/* downloads.js: the Downloads page: what is stuck in qBittorrent, Sonarr and Radarr (api/downloads, the last check of the server),
   Check now, the buttons for ticked rows, and Keep (the Ignore feature, lib "downloads"). Ticks live in the shared selection (SEL).
   The browser names downloads by the ids the list gave it. */
let dlView='attention', dlData=null, dlTimer=null, dlSeq=0, DLP={};
const dlOn=()=>tab==='downloads';
const DL_RULE_NAMES={stalled:'Stalled',metadata:'Stuck getting metadata',failed:'Failed',slow:'Slow',seeding:'Done seeding'};
const dlWord=n=>nf(n,'download');
const dlShown=()=>(dlData?dlData.items:[]).filter(i=>(dlView==='all'||i.attention)&&(i.name+' '+i.file).toLowerCase().includes(q));
const dlTicked=()=>(dlData?dlData.items:[]).filter(i=>picked.has(i.id));
function dlBuild(){
 const tabs=h('div',{className:'tabs',role:'tablist',ariaLabel:'Which downloads'});
 const views=['attention','all'].map(k=>{const b=h('button',{className:'tab',role:'tab',onclick:()=>{dlView=k; dlDraw()}}); b.dataset.k=k; return b}); tabs.append(...views);
 const note=h('p',{className:'sub',role:'status'}), list=h('div',{}), recent=h('div',{}), past=h('section',{className:'card'},h('h3',{textContent:'Recently done'}),recent);
 const check=h('button',{className:'btn primary',textContent:'Check now',onclick:dlCheckNow});
 DLP={root:h('div',{className:'panel full cards downloads'},tabs,note,list,past),views,note,list,recent,past,check}}
async function dlLoad(){
 clearTimeout(dlTimer); if(!dlOn())return;
 const seq=++dlSeq; let d;
 try{const r=await fetch('api/downloads'); d=await r.json(); if(!r.ok||!d.items)throw new Error('no list')}catch(e){d={failed:true,items:[]}}
 if(!dlOn()||seq!==dlSeq)return;
 dlData=d;
 if(!d.failed&&!d.running){const ids=new Set(d.items.map(i=>i.id)); if(!d.error)SEL.remove([...picked].filter(i=>!ids.has(i)))}
 dlDraw(); if(d.running)dlTimer=setTimeout(dlLoad,1000)}
async function dlCheckNow(){
 DLP.check.disabled=true;
 try{const r=await api('downloads-check'); if((r.errors||[]).length)toast(r.errors[0])}catch(e){toast('That did not work: '+e.message)}
 dlLoad()}
function dlRow(i){
 const name=i.name, kept=i.kept;
 const c=h('input',{type:'checkbox',ariaLabel:'Tick '+name,checked:picked.has(i.id)});
 const info=h('div',{className:'info'},h('b',{textContent:name}),...(i.file&&i.file!==name?[h('small',{textContent:i.file})]:[]));
 const what=h('div',{className:'what'},h('span',{textContent:(kept?'keeping, ':'')+i.problem}),...(i.private?[h('span',{className:'tag',textContent:'private'})]:[]));
 const plan=h('small',{textContent:kept==='tag'?'keeps trying (keep tag in qBittorrent)':i.plan});
 const lab=h('label',{className:'dpick'+(c.checked?' sel':'')},c,info,what,plan);
 c.onchange=()=>{c.checked?SEL.add([i.id]):SEL.remove([i.id]); lab.classList.toggle('sel',c.checked); dlBar()};
 const btn=(text,title,fn)=>h('button',{className:'btn',textContent:text,title,ariaLabel:text+': '+name,onclick:fn});
 const acts=h('div',{className:'dacts'});
 if(i.keys.length)acts.append(btn('Stop ignoring','The rules apply to it again',()=>dlUnkeep(i.keys)));
 else if(kept!=='tag'){acts.append(btn('Keep','Leave this download alone: it keeps trying',()=>dlKeep([i.id])));
  if(i.titled)acts.append(btn('Keep title','Also every future download of this show or film',()=>dlKeep([i.id],true)))}
 return h('div',{className:'drow'},lab,acts)}
function dlDraw(){
 const d=dlData, on=d&&!d.failed;
 DLP.views.forEach(b=>{const k=b.dataset.k; b.textContent=(k==='attention'?'Needs attention':'All')+(on&&!d.error?' ('+d.items.filter(i=>k==='all'||i.attention).length+')':''); b.setAttribute('aria-selected',String(k===dlView))});
 DLP.check.disabled=!d||!!d.running||!(on&&d.connected.qbit);
 const empty=(title,...kids)=>DLP.list.replaceChildren(h('div',{className:'empty'},h('b',{textContent:title}),...kids));
 DLP.note.textContent=!on?'':d.running?'Checking...':d.checked?'Checked '+REL(d.checked)+'. Automatic fixing is '+(d.auto&&!d.readOnly?'on.':'off: nothing happens on its own.'):'';
 DLP.past.hidden=!(on&&d.log.length);
 if(on)DLP.recent.replaceChildren(...d.log.map(e=>h('div',{className:'opt'},h('div',{},h('b',{textContent:e.name}),h('small',{textContent:e.when+', '+(e.how==='automatic'?'automatically':'you')+': '+e.what+(e.why?' ('+e.why+')':'')})))));
 dlBar();
 if(!d)return empty('Loading...');
 if(d.failed)return empty('The list did not load',h('div',{className:'inline'},h('button',{className:'btn',textContent:'Try again',onclick:dlLoad})));
 if(!d.connected.qbit)return empty('Connect qBittorrent first','Add Sonarr and Radarr too, so it can tell which show or film a download is.',h('div',{className:'inline'},h('button',{className:'btn',textContent:'Go to Connections',onclick:()=>{sTab='connections'; go('settings')}})));
 if(d.error)return empty('Nothing was judged',d.error);
 if(!d.checked)return empty(d.running?'Checking...':'Not checked yet');
 const shown=dlShown();
 if(!shown.length)return empty(q?'No matches':dlView==='attention'?'Nothing needs attention':'No downloads',q?'Try another name.':dlView==='attention'?'Kept downloads are listed under All.':'qBittorrent has no downloads.');
 const card=h('section',{className:'card'}); shown.forEach(i=>card.append(dlRow(i))); DLP.list.replaceChildren(card)}
const DL_ACTS=[['import','Import',i=>i.can.import],['search','Remove and search again',i=>i.can.search],['remove','Remove, keep files',i=>i.can.remove],['keep','Keep',i=>!i.keys.length&&i.kept!=='tag'],['resume','Resume',()=>true]];
function dlBar(){   // the shared sticky bar
 const bar=$('bar'), ticked=dlTicked(); if(!dlOn()||!ticked.length){bar.style.display='none'; return}
 if(!DLP.bar||bar.firstChild!==DLP.bar.row1){
  const clear=h('button',{className:'ibtn',ariaLabel:'Clear selection',title:'Clear selection',onclick:()=>{SEL.reset(); dlDraw()}}); clear.innerHTML=sico('<path d="M6 6l12 12M18 6 6 18"/>');
  const btns=DL_ACTS.map(([k,text])=>{const b=h('button',{className:'btn'+(k==='import'?' primary':''),textContent:text,onclick:()=>k==='keep'?dlKeep(dlTicked().filter(DL_ACTS[3][2]).map(i=>i.id)):dlAsk(k)}); b.dataset.act=k; return b});
  const sum=h('b'), det=h('span'), row1=h('div',{className:'row1'},h('div',{className:'sum'},sum,det),clear), row2=h('div',{className:'row2'},...btns);
  DLP.bar={row1,row2,sum,det,btns}; bar.replaceChildren(row1,h('span',{className:'sep'}),row2)}
 bar.className='bar sel dls'; bar.style.display='';
 const here=new Set(dlShown().map(i=>i.id)), off=ticked.filter(i=>!here.has(i.id)).length;
 DLP.bar.sum.textContent=ticked.length+' ticked'; DLP.bar.det.textContent=off?off+' hidden by your search or tab':'';
 DLP.bar.btns.forEach(b=>{const [k,,fits]=DL_ACTS.find(a=>a[0]===b.dataset.act); b.disabled=(k!=='keep'&&dlData.readOnly)||!ticked.some(fits)})}
function dlAsk(what){
 const ticked=dlTicked(), fit=ticked.filter(DL_ACTS.find(a=>a[0]===what)[2]), n=fit.length, left=ticked.length-n, priv=fit.filter(i=>i.private).length;
 const skip=left?' '+left+' of the ticked '+(left===1?'is':'are')+' left as '+(left===1?'it is':'they are')+'.':'';
 const risk=priv?' '+priv+' '+(priv===1?'is':'are')+' from a private tracker: removing early can count as a hit-and-run.':'';
 const [title,text,ok,cls]={
  import:['Import '+dlWord(n)+'?','Sonarr or Radarr import the files they can match for certain. Nothing is deleted.','Import','primary'],
  search:['Remove '+dlWord(n)+' and search again?','The downloaded data of '+dlWord(n)+' is deleted, those releases are blocked and Sonarr or Radarr search for another. Files already in the library are not touched.'+risk,'Delete and search','danger'],
  remove:['Remove '+dlWord(n)+', keep the files?','qBittorrent forgets '+(n===1?'it':'them')+'. No file is deleted.'+risk,'Remove','primary'],
  resume:['Resume '+dlWord(n)+'?','qBittorrent starts '+(n===1?'it':'them')+' again. Nothing is deleted.','Resume','primary']}[what];
 modal(title,text+skip,ok,cls,async()=>{
  toast('Working...',null,true); let r;
  try{r=await api('downloads-act',{do:what,ids:fit.map(i=>i.id)})}catch(e){return toast('That did not work: '+e.message)}
  const errs=r.errors||[]; SEL.reset();
  toast(errs.length?(r.done?dlWord(r.done)+' done. ':'')+errs[0]+(errs.length>1?' (and '+(errs.length-1)+' more)':''):{import:'Import asked for ',search:'Removed and searching again: ',remove:'Removed: ',resume:'Resumed '}[what]+dlWord(r.done),null,!!errs.length);
  dlLoad()})}
async function dlKeep(ids,title){   // as Keep on a file: at once, with Undo
 let r; try{r=await api('ignore',{lib:'downloads',paths:ids,title:!!title})}catch(e){return toast('That did not work: '+e.message)}
 const errs=r.errors||[]; SEL.remove(ids);
 if(!r.done)return toast(errs[0]||'Nothing was kept');
 toast('Kept '+(title?'every download of the title':dlWord(r.done))+': automation leaves '+(r.done===1&&!title?'it':'them')+' alone'+(errs.length?'. '+errs[0]:''),r.keys.length?()=>dlUnkeep(r.keys):null);
 dlLoad(); load(true).catch(()=>{})}
async function dlUnkeep(keys){
 let r; try{r=await api('unignore',{lib:'downloads',paths:keys})}catch(e){return toast('That did not work: '+e.message)}
 if((r.errors||[]).length&&!r.done)toast(r.errors[0]);
 dlLoad(); load(true).catch(()=>{})}
function renderDownloads(){
 $('title').textContent='Downloads'+(readOnly?' (preview, nothing can change)':''); $('sub').textContent='Downloads that are stuck, failed or waiting, in qBittorrent, Sonarr and Radarr.'; $('filters').replaceChildren();
 if(!DLP.root)dlBuild(); actions(DLP.check);
 const entering=!$('content').contains(DLP.root);
 if(entering){$('content').replaceChildren(DLP.root); dlData=null; dlDraw(); dlCheckNow()} else dlDraw()}
PAGES.downloads={render:renderDownloads};
