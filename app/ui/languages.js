/* languages.js: the Languages page. The list is what the last scan read (GET api/languages, one page at a time). Ticks live in the
   shared selection (SEL); Make default and Run now are the audio language job (status and Stop as in Settings > Audio language).
   The browser names files by the ids the list gave it, never by path. */
let lgView='fix', lgOffset=0, lgQ='', lgData=null, lgJob=null, lgSent=false, lgSeq=0, lgTimer=null, lgWait=null, LG={};
const lgRows=new Map();   // id -> row as last seen: which languages a ticked file has, also on another page of the list
const lgOn=()=>tab==='languages', lgBusy=()=>!!lgJob&&lgJob.status==='running', lgSet=()=>!!(conn.sonarrSet||conn.radarrSet);
const LGN={eng:'English',spa:'Spanish'};
const lgHas=(id,code)=>!lgRows.has(id)||lgRows.get(id).has.includes(code);   // a row not seen yet (kept over a sign-in): the server checks it
function lgBuild(){
 const tabs=h('div',{className:'tabs',role:'tablist',ariaLabel:'Which files'});
 const views=['fix','all'].map(k=>{const b=h('button',{className:'tab',role:'tab',onclick:()=>{lgView=k; lgOffset=0; lgTabs(); lgList()}}); b.dataset.k=k; return b}); tabs.append(...views);
 const state=h('p',{className:'sub',role:'status'}), meter=h('progress',{ariaLabel:'Progress'}), stop=h('button',{className:'btn',textContent:'Stop',onclick:()=>{stop.disabled=true; lgStart('audio-stop')}});
 const stopRow=h('div',{className:'inline'},stop), job=h('section',{className:'card',hidden:true},state,meter,stopRow), list=h('div',{});
 const run=h('button',{className:'btn primary',textContent:'Run now',onclick:()=>modal('Set the default audio tracks now?','Spanish originals get Spanish, everything else English, except files where you chose a language. No track is removed or re-encoded. The first run reads the whole library and can take hours.','Run now','primary',()=>lgStart('audio-run'))});
 const root=h('div',{className:'panel cards langs'},tabs,job,list);
 LG={root,views,job,state,meter,stop,stopRow,list,run}}
function lgTabs(){LG.views.forEach(b=>{const k=b.dataset.k; b.textContent=(k==='fix'?'Needs fixing':'All with 2+ languages')+(lgData?' ('+lgData[k]+')':''); b.setAttribute('aria-selected',String(k===lgView))})}
async function lgList(){
 const seq=++lgSeq; let d;
 try{const r=await fetch('api/languages?'+new URLSearchParams({view:lgView,q,offset:lgOffset})); d=await r.json(); if(!r.ok||!d.items)throw new Error('no list')}catch(e){d={failed:true}}
 if(!lgOn()||seq!==lgSeq)return;   // the page moved on, or a newer answer is coming
 lgData=d.failed?null:d; if(lgData){lgOffset=d.offset; d.items.forEach(i=>lgRows.set(i.id,i))} lgDraw(d.failed)}
function lgRow(i){
 const name=i.title+(i.detail?' '+i.detail:'');
 const c=h('input',{type:'checkbox',ariaLabel:'Tick '+name,checked:picked.has(i.id)});
 const lab=h('label',{className:'opt lrow'+(c.checked?' sel':'')},c,h('div',{},h('b',{textContent:name}),h('small',{textContent:i.tracks.map(t=>t.name+(t.default?'*':'')).join(' · ')||'No audio track'})),
  h('span',{className:i.status==='correct'?'tag':'risk',textContent:i.status+(i.choice&&i.choice===i.want?', your choice':'')}));
 c.onchange=()=>{c.checked?SEL.add([i.id]):SEL.remove([i.id]); lab.classList.toggle('sel',c.checked); lgBar()};
 return lab}
function lgDraw(failed){
 lgTabs(); lgBar(); const d=lgData, empty=(title,...kids)=>LG.list.replaceChildren(h('div',{className:'empty'},h('b',{textContent:title}),...kids));
 if(!d){if(failed)empty('The list did not load',h('div',{className:'inline'},h('button',{className:'btn',textContent:'Try again',onclick:lgList}))); else empty('Loading...'); return}
 if(!lgSet()&&!d.scanned)return empty('Add Sonarr or Radarr first','They say which language each title was made in.',h('div',{className:'inline'},h('button',{className:'btn',textContent:'Go to Connections',onclick:()=>{sTab='connections'; go('settings')}})));
 if(!d.scanned)return empty('Nothing has been scanned yet','Run now reads your library and fixes the default tracks. Preview, under Settings > Audio language, only reads.');
 if(!d.total)return empty(q?'No matches':lgView==='fix'?'Nothing needs fixing':'Nothing to list',q?'Try another name.':lgView==='fix'?'Every scanned file plays the track it should, or has no such track.':'No scanned file has 2 or more languages, or lacks the wanted one.');
 const card=h('section',{className:'card'}); d.items.forEach(i=>card.append(lgRow(i)));
 const page=(text,to,off)=>h('button',{className:'btn',textContent:text,disabled:off,onclick:()=>{lgOffset=to; lgList()}});
 LG.list.replaceChildren(card,...(d.total>d.limit?[h('div',{className:'inline lpager'},h('span',{className:'sub',textContent:(d.offset+1)+'–'+(d.offset+d.items.length)+' of '+d.total}),
  page('Previous',Math.max(0,d.offset-d.limit),!d.offset),page('Next',d.offset+d.limit,d.offset+d.limit>=d.total))]:[]))}
function lgBar(){   // "2 ticked · Make default: Suggested English Spanish": the shared sticky bar
 const bar=$('bar'), ids=[...picked]; if(!lgOn()||!ids.length){bar.style.display='none'; return}
 if(!LG.bar||bar.firstChild!==LG.bar.row1){
  const clear=h('button',{className:'ibtn',ariaLabel:'Clear selection',title:'Clear selection',onclick:()=>{SEL.reset(); lgDraw()}}); clear.innerHTML=sico('<path d="M6 6l12 12M18 6 6 18"/>');
  const btns=['suggested','eng','spa'].map(to=>{const b=h('button',{className:'btn'+(to==='suggested'?' primary':''),textContent:LGN[to]||'Suggested',onclick:()=>lgAsk(to)}); b.dataset.to=to; return b});
  const sum=h('b'), det=h('span'), row1=h('div',{className:'row1'},h('div',{className:'sum'},sum,det),clear), row2=h('div',{className:'row2'},h('span',{className:'lmake',textContent:'Make default:'}),...btns);
  LG.bar={row1,row2,sum,det,btns}; bar.replaceChildren(row1,h('span',{className:'sep'}),row2)}
 bar.className='bar sel'; bar.style.display='';
 const here=new Set(lgData?lgData.items.map(i=>i.id):[]), off=ids.filter(i=>!here.has(i)).length;
 LG.bar.sum.textContent=ids.length+' ticked'; LG.bar.det.textContent=off?off+' not on this page':'';
 LG.bar.btns.forEach(b=>{const to=b.dataset.to; b.disabled=readOnly||lgBusy()||(to!=='suggested'&&!ids.some(i=>lgHas(i,to)))})}
function lgAsk(to){
 const ids=[...picked], name=LGN[to], fit=name?ids.filter(i=>lgHas(i,to)).length:ids.length, left=ids.length-fit, here=new Set(lgData?lgData.items.map(i=>i.id):[]), off=ids.filter(i=>!here.has(i)).length;
 modal(name?'Make '+name+' the default on '+nf(fit,'file')+'?':'Set '+nf(fit,'file')+' back to the suggested language?',
  (name?'Your choice is remembered for each file, and the automatic run keeps it.':'Spanish originals get Spanish, everything else English, and any choice you made for these files is forgotten.')
  +(left?' '+left+' without '+(to==='eng'?'an ':'a ')+name+' track '+(left===1?'stays as it is':'stay as they are')+'.':'')+(off?' Includes '+nf(off,'file')+' not on this page.':'')+' No track is removed or re-encoded.',
  'Make default','primary',()=>lgStart('audio-default',{ids,to}))}
async function lgStart(what,body){
 let r; try{r=await api(what,body)}catch(e){r={errors:['That did not work: '+e.message]}}
 if((r.errors||[]).length)toast(r.errors[0]);
 else if(what!=='audio-stop'){lgSent=true; SEL.reset(); if(r.skipped)toast(nf(r.skipped,'file')+' left as is: no track in that language'); if(lgOn())lgDraw()}
 lgLook()}
function lgStatus(){   // the running or last job, Stop, and which buttons may be pressed
 const j=lgJob, busy=lgBusy();
 LG.job.hidden=!j||j.status==='idle'; if(!LG.job.hidden)LG.state.textContent=audioSummary(j,'see Settings, Audio language');
 LG.meter.hidden=LG.stopRow.hidden=!busy; if(busy){LG.stop.disabled=!!j.stopping; if(j.total){LG.meter.max=j.total; LG.meter.value=j.done}else LG.meter.removeAttribute('value')}
 LG.run.disabled=busy||readOnly||!lgSet(); lgBar()}
async function lgLook(){
 clearTimeout(lgTimer); if(!lgOn())return;   // another page: stop looking
 let d; try{const r=await fetch('api/audio'); d=await r.json(); if(!r.ok||!d.job)throw new Error('no status')}catch(e){lgTimer=setTimeout(lgLook,5000); return}
 if(!lgOn())return;
 const was=lgBusy(); lgJob=d.job; lgStatus();
 if(lgBusy()){clearTimeout(lgTimer); lgTimer=setTimeout(lgLook,2000)} else if(was||lgSent){lgSent=false; lgList()}}   // the job ended: the list is new
function renderLanguages(){
 $('title').textContent='Languages'+(readOnly?' (preview, nothing can change)':''); $('sub').textContent='Which sound track plays by default, marked *.'; $('filters').replaceChildren();
 if(!LG.root)lgBuild(); actions(LG.run);
 const entering=!$('content').contains(LG.root); if(entering){$('content').replaceChildren(LG.root); lgData=null; lgDraw()}
 lgStatus(); clearTimeout(lgWait);
 if(entering){lgQ=q; lgOffset=0; lgList(); lgLook()}
 else if(q!==lgQ){lgQ=q; lgOffset=0; lgWait=setTimeout(lgList,250)}}   // a search waits for the typing to pause
PAGES.languages={render:renderLanguages};
