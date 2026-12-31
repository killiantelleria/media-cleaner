/* remove.js: the Remove page: a show or film you did not like, deleted everywhere. The list is what Sonarr and Radarr have
   (api/remove), newest first. Ticks live in the shared selection (SEL); "Delete everywhere" always shows what it found
   first (api/remove-preview) and asks for DELETE to be typed. */
let rmKind='all', rmSort='added', rmFresh=false, rmData=null, rmSeq=0, rmBusy=false, RMP={};
const rmOn=()=>tab==='remove';
const rmWord=n=>nf(n,'title');
const rmName=i=>i.title+(i.year&&!i.title.endsWith('('+i.year+')')?' ('+i.year+')':'');
const rmDone=i=>i.watched!=null&&i.episodes>0&&i.watched>=i.episodes;
const rmShown=()=>(rmData?rmData.items:[]).filter(i=>(rmKind==='all'||i.kind===rmKind)&&(!rmFresh||!rmDone(i))&&rmName(i).toLowerCase().includes(q))
  .sort((a,b)=>rmSort==='size'?b.size-a.size:String(b.added).localeCompare(a.added));
const rmTicked=()=>(rmData?rmData.items:[]).filter(i=>picked.has(i.id));
const rmSeen=i=>i.watched==null?'not in Plex':i.kind==='movies'?(i.watched?'watched':'not watched'):i.watched?i.watched+' of '+i.episodes+' watched':'not started';
const rmKindText=i=>i.kind==='movies'?'film':nf(i.seasons,'season');
function rmBuild(){
 const tabs=h('div',{className:'tabs',role:'tablist',ariaLabel:'Which titles'});
 const views=[['all','All'],['tv','TV shows'],['movies','Movies']].map(([k,t])=>{const b=h('button',{className:'tab',role:'tab',textContent:t,onclick:()=>{rmKind=k; rmDraw()}}); b.dataset.k=k; return b}); tabs.append(...views);
 const sort=h('select',{className:'field',ariaLabel:'Sort by',onchange:e=>{rmSort=e.target.value; rmDraw()}},h('option',{value:'added',textContent:'Recently added'}),h('option',{value:'size',textContent:'Largest'}));
 const fresh=h('input',{type:'checkbox',onchange:e=>{rmFresh=e.target.checked; rmDraw()}});
 const tools=h('div',{className:'inline rtools'},sort,h('label',{className:'chk'},fresh,h('span',{textContent:'Only ones I have not finished'})));
 const note=h('p',{className:'sub',role:'status'}), list=h('div',{}), recent=h('div',{}), past=h('section',{className:'card'},h('h3',{textContent:'Recently removed'}),recent);
 RMP={root:h('div',{className:'panel full cards downloads remove'},tabs,tools,note,list,past),views,note,list,recent,past}}
async function rmLoad(){
 const seq=++rmSeq; let d;
 try{const r=await fetch('api/remove'); d=await r.json(); if(!r.ok||!d.items)throw new Error('no list')}catch(e){d={failed:true,items:[]}}
 if(!rmOn()||seq!==rmSeq)return;
 rmData=d;
 if(!d.failed&&!d.errors.length){const ids=new Set(d.items.map(i=>i.id)); SEL.remove([...picked].filter(i=>!ids.has(i)))}
 rmDraw()}
function rmRow(i){
 const name=rmName(i);
 const c=h('input',{type:'checkbox',ariaLabel:'Tick '+name,checked:picked.has(i.id),disabled:i.kept});
 const info=h('div',{className:'info'},h('b',{textContent:name}),h('small',{textContent:rmKindText(i)+', '+(i.files?sz(i.size):'no files')}));
 const what=h('div',{className:'what'},h('span',{textContent:rmSeen(i)}),...(i.kept?[h('span',{className:'tag',textContent:'kept'})]:[]));
 const when=h('small',{textContent:i.added?'added '+REL(i.added):''});
 const lab=h('label',{className:'dpick'+(c.checked?' sel':'')},c,info,what,when);
 c.onchange=()=>{c.checked?SEL.add([i.id]):SEL.remove([i.id]); lab.classList.toggle('sel',c.checked); rmBar()};
 const keep=h('button',{className:'btn',textContent:i.kept?'Stop keeping':'Keep',title:i.kept?'Allow deleting it again':'Never offer to delete it',ariaLabel:(i.kept?'Stop keeping: ':'Keep: ')+name,onclick:()=>rmKeep(i.id,!i.kept)});
 return h('div',{className:'drow'},lab,h('div',{className:'dacts'},keep))}
function rmDraw(){
 const d=rmData, on=d&&!d.failed;
 RMP.views.forEach(b=>b.setAttribute('aria-selected',String(b.dataset.k===rmKind)));
 RMP.note.textContent=on&&d.errors.length?d.errors.join('. '):'';
 RMP.past.hidden=!(on&&d.log.length);
 if(on)RMP.recent.replaceChildren(...d.log.map(e=>h('div',{className:'opt'},h('div',{},h('b',{textContent:e.name}),h('small',{textContent:e.when+', '+sz(e.size)+((e.left||[]).length?'. Not everything went: '+e.left.join('; '):'')})))));
 rmBar();
 const empty=(title,...kids)=>RMP.list.replaceChildren(h('div',{className:'empty'},h('b',{textContent:title}),...kids));
 if(!d)return empty('Loading...');
 if(d.failed)return empty('The list did not load',h('div',{className:'inline'},h('button',{className:'btn',textContent:'Try again',onclick:rmLoad})));
 if(!d.connected.sonarr&&!d.connected.radarr)return empty('Connect Sonarr or Radarr first','The list is what they have.',h('div',{className:'inline'},h('button',{className:'btn',textContent:'Go to Connections',onclick:()=>{sTab='connections'; go('settings')}})));
 const shown=rmShown();
 if(!shown.length)return empty(q?'No matches':'Nothing here',q?'Try another name.':'');
 const card=h('section',{className:'card'}); shown.forEach(i=>card.append(rmRow(i))); RMP.list.replaceChildren(card)}
function rmBar(){
 const bar=$('bar'), ticked=rmTicked(); if(!rmOn()||!ticked.length){bar.style.display='none'; return}
 if(!RMP.bar||bar.firstChild!==RMP.bar.row1){
  const clear=h('button',{className:'ibtn',ariaLabel:'Clear selection',title:'Clear selection',onclick:()=>{SEL.reset(); rmDraw()}}); clear.innerHTML=sico('<path d="M6 6l12 12M18 6 6 18"/>');
  const go_=h('button',{className:'btn danger',textContent:'Delete everywhere',onclick:rmAsk});
  const sum=h('b'), det=h('span'), row1=h('div',{className:'row1'},h('div',{className:'sum'},sum,det),clear), row2=h('div',{className:'row2'},go_);
  RMP.bar={row1,row2,sum,det,go:go_}; bar.replaceChildren(row1,h('span',{className:'sep'}),row2)}
 bar.className='bar sel dls'; bar.style.display='';
 const here=new Set(rmShown().map(i=>i.id)), off=ticked.filter(i=>!here.has(i.id)).length;
 RMP.bar.sum.textContent=ticked.length+' ticked, '+sz(ticked.reduce((n,i)=>n+i.size,0)); RMP.bar.det.textContent=off?off+' hidden by your search or tab':'';
 RMP.bar.go.disabled=rmBusy||rmData.readOnly||ticked.length>20}
const rmFew=a=>a.slice(0,5).join(', ')+(a.length>5?' and '+(a.length-5)+' more':'');
function rmText(p){
 const out=[p.name];
 out.push('- Library: '+nf(p.files,'file')+', '+sz(p.size)+'. '+(p.recycleDays>0?'In the recycle bin for '+p.recycleDays+' days.':p.recycleDays<0?'In the recycle bin until you empty it.':'No recycle bin: gone for good.'));
 if(p.torrents.length)out.push('- Torrents and their files, gone for good: '+rmFew(p.torrents.map(t=>t.name)));
 if(p.copies.length)out.push('- Download copies, '+sz(p.copySize)+', gone for good: '+rmFew(p.copies));
 if(p.plex)out.push('- Plex rescans'+(p.plex.trash?' and the entry goes':', and the entry shows as unavailable until you empty its trash')+(p.plex.watched?', with your watched marks ('+(p.episodes>1?p.plex.watched+' of '+p.episodes:'watched')+')':'')+'.');
 if(p.seerr)out.push('- Seerr request.');
 p.errors.forEach(e=>out.push('- Note: '+e+'.'));
 return out.join('\n')}
async function rmAsk(){
 const ids=rmTicked().map(i=>i.id); rmBusy=true; rmBar(); toast('Looking up what there is...',null,true); let r;
 try{r=await api('remove-preview',{ids})}catch(e){rmBusy=false; rmBar(); return toast('That did not work: '+e.message)}
 rmBusy=false; rmBar(); $('toast').classList.remove('show');
 if(!r.plans.length||!rmOn())return toast(r.errors[0]||'Nothing to delete');
 modal('Delete '+rmWord(r.plans.length)+' everywhere?',r.plans.map(rmText).concat(r.errors.map(e=>'Note: '+e+'.')).join('\n\n'),'Delete everywhere','danger',()=>rmRun(r.plans.map(p=>p.id),r.token),'DELETE');
 $('modal-text').className='rmtext'}
async function rmRun(ids,token){
 rmBusy=true; rmBar(); toast('Deleting...',null,true); let r;
 try{r=await api('remove',{ids,token})}catch(e){r={done:0,errors:[e.message]}}
 rmBusy=false; SEL.reset(); const errs=r.errors||[];
 toast(errs.length?(r.done?rmWord(r.done)+' removed. ':'')+errs[0]+(errs.length>1?' (and '+(errs.length-1)+' more)':''):rmWord(r.done)+' removed',null,!!errs.length);
 rmLoad(); load(true).catch(()=>{})}
async function rmKeep(id,keep){
 let r; try{r=await api(keep?'ignore':'unignore',{lib:'remove',paths:['remove:'+id]})}catch(e){return toast('That did not work: '+e.message)}
 if(!r.done)return toast((r.errors||[])[0]||'That did not work');
 if(keep)SEL.remove([id]); rmLoad(); load(true).catch(()=>{})}
function renderRemove(){
 $('title').textContent='Remove'+(readOnly?' (preview, nothing can change)':''); $('sub').textContent='Something you did not like: delete it from Sonarr or Radarr, the downloads, Plex and Seerr at once. Watched is your own Plex account.'; $('filters').replaceChildren(); actions();
 if(!RMP.root)rmBuild();
 const entering=!$('content').contains(RMP.root);
 if(entering){$('content').replaceChildren(RMP.root); rmData=null; rmDraw(); rmLoad()} else rmDraw()}
PAGES.remove={render:renderRemove};
