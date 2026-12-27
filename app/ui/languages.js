/* languages.js: the Languages page: Preview, Run now, Stop, the status and the history of the audio language job (api/audio), and
   the list of what the last scan read (api/languages, one page at a time). Ticks live in the shared selection (SEL).
   The browser names files by the ids the list gave it, never by path. The labels follow the settings. */
let lgView='fix', lgOffset=0, lgQ='', lgData=null, lgJob=null, lgSent=false, lgSeq=0, lgTimer=null, lgWait=null, LG={};
const lgRows=new Map();   // id -> row as last seen: which languages a ticked file has, also on another page of the list
const lgOn=()=>tab==='languages', lgBusy=()=>!!lgJob&&lgJob.status==='running', lgSet=()=>!!(conn.sonarrSet||conn.radarrSet);
const lgHas=(id,code)=>!lgRows.has(id)||lgRows.get(id).has.includes(code);   // a row not seen yet (kept over a sign-in): the server checks it
const languageName=c=>languages[c]||c;
const lgCodes=()=>[...new Set([prefs.audioPreferred,...prefs.audioKeep])];   // what Make default offers, beside Suggested
function audioRule(s){   // "Spanish originals in Spanish, everything else in English."
 const k=s.audioKeep.map(languageName), p=languageName(s.audioPreferred); if(!k.length)return 'Everything in '+p+'.';
 return (k.length>1?k.slice(0,-1).join(', ')+' and ':'')+k[k.length-1]+' originals in '+(k.length>1?'their own language':k[0])+', everything else in '+p+'.'}
function audioSummary(j){const n=(x,one,many)=>x+' '+(x===1?one:many), tail=j.msg?' '+j.msg+'.':'';
  if(j.status==='running'&&j.stopping)return 'Stopping after the current file...';
  if(j.status==='stopped')return j.mode==='preview'?'Preview stopped: '+j.changed+' would change so far. Nothing was touched.':'Stopped: '+j.changed+' changed, '+j.done+' of '+n(j.total,'file','files')+' looked at.'+(j.failed?' '+j.failed+' could not be changed (see below).':'')+tail;
  if(j.status==='running')return !j.total?(j.msg||'Starting')+'...':j.mode==='preview'?'Checking '+j.done+' of '+j.total+' files, '+j.changed+' would change...':'Working: '+j.done+' of '+j.total+' files, '+j.changed+' changed...';
  if(j.status==='failed')return 'It did not finish.'+tail;
  if(j.mode==='preview')return 'Preview: '+j.changed+' would change, out of '+n(j.total,'file','files')+'. Nothing was touched.'+(j.failed?' '+j.failed+' could not be read.':'')+tail;
  return 'Finished '+j.finished+': '+j.changed+' changed, '+n(j.total,'file','files')+' looked at.'+(j.failed?' '+j.failed+' could not be changed (see below).':'')+(j.waiting?' '+n(j.waiting,'file','files')+' changed in the last 10 minutes '+(j.waiting===1?'waits':'wait')+' for the next run.':'')+tail}
function lgLine(e,text,flag){const t=h('div',{},h('b',{textContent:e.title+(e.detail?', '+e.detail:'')})); if(flag)t.append(h('span',{className:'risk',textContent:flag})); t.append(h('small',{textContent:text})); return h('div',{className:'opt'},t)}
function lgBuild(){
 const tabs=h('div',{className:'tabs',role:'tablist',ariaLabel:'Which files'});
 const views=['fix','all'].map(k=>{const b=h('button',{className:'tab',role:'tab',onclick:()=>{lgView=k; lgOffset=0; lgTabs(); lgList()}}); b.dataset.k=k; return b}); tabs.append(...views);
 const state=h('p',{className:'sub',role:'status'}), meter=h('progress',{ariaLabel:'Progress'}), stop=h('button',{className:'btn',textContent:'Stop',onclick:()=>{stop.disabled=true; lgStart('audio-stop')}});
 const stopRow=h('div',{className:'inline'},stop), job=h('section',{className:'card',hidden:true},state,meter,stopRow), list=h('div',{});
 const would=h('div',{}), wouldCard=h('section',{className:'card',hidden:true},h('h3',{textContent:'Preview result'}),would);
 const none=h('p',{className:'sub',textContent:'Nothing changed yet.',hidden:true}), recent=h('div',{}), past=h('section',{className:'card'},h('h3',{textContent:'Recently changed'}),none,recent);
 const preview=h('button',{className:'btn',textContent:'Preview',onclick:()=>lgStart('audio-preview')});
 const run=h('button',{className:'btn primary',textContent:'Run now',onclick:()=>modal('Set the default audio tracks now?',audioRule(prefs)+' Files where you chose a language keep it. No track is removed or re-encoded. The first run reads the whole library and can take hours.','Run now','primary',()=>lgStart('audio-run'))});
 const root=h('div',{className:'panel cards langs'},tabs,job,list,wouldCard,past);
 LG={root,views,job,state,meter,stop,stopRow,list,would,wouldCard,none,recent,preview,run}}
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
 if(!d.scanned)return empty('Nothing has been scanned yet','Preview reads your library without changing anything. Run now also sets the default tracks.');
 if(!d.total)return empty(q?'No matches':lgView==='fix'?'Nothing needs fixing':'Nothing to list',q?'Try another name.':lgView==='fix'?'Every scanned file plays the track it should, or has no such track.':'No scanned file has 2 or more languages, or lacks the wanted one.');
 const card=h('section',{className:'card'}); d.items.forEach(i=>card.append(lgRow(i)));
 const page=(text,to,off)=>h('button',{className:'btn',textContent:text,disabled:off,onclick:()=>{lgOffset=to; lgList()}});
 LG.list.replaceChildren(card,...(d.total>d.limit?[h('div',{className:'inline lpager'},h('span',{className:'sub',textContent:(d.offset+1)+'–'+(d.offset+d.items.length)+' of '+d.total}),
  page('Previous',Math.max(0,d.offset-d.limit),!d.offset),page('Next',d.offset+d.limit,d.offset+d.limit>=d.total))]:[]))}
function lgBar(){   // "2 ticked · Make default: Suggested English Spanish": the shared sticky bar
 const bar=$('bar'), ids=[...picked]; if(!lgOn()||!ids.length){bar.style.display='none'; return}
 const codes=lgCodes();
 if(!LG.bar||LG.bar.key!==codes.join()||bar.firstChild!==LG.bar.row1){
  const clear=h('button',{className:'ibtn',ariaLabel:'Clear selection',title:'Clear selection',onclick:()=>{SEL.reset(); lgDraw()}}); clear.innerHTML=sico('<path d="M6 6l12 12M18 6 6 18"/>');
  const btns=['suggested',...codes].map(to=>{const b=h('button',{className:'btn'+(to==='suggested'?' primary':''),textContent:to==='suggested'?'Suggested':languageName(to),onclick:()=>lgAsk(to)}); b.dataset.to=to; return b});
  const sum=h('b'), det=h('span'), row1=h('div',{className:'row1'},h('div',{className:'sum'},sum,det),clear), row2=h('div',{className:'row2'},h('span',{className:'lmake',textContent:'Make default:'}),...btns);
  LG.bar={key:codes.join(),row1,row2,sum,det,btns}; bar.replaceChildren(row1,h('span',{className:'sep'}),row2)}
 bar.className='bar sel'; bar.style.display='';
 LG.bar.sum.textContent=ids.length+' ticked'; const off=lgOff(ids); LG.bar.det.textContent=off?off+' not on this page':'';
 LG.bar.btns.forEach(b=>{const to=b.dataset.to; b.disabled=readOnly||lgBusy()||(to!=='suggested'&&!ids.some(i=>lgHas(i,to)))})}
const lgOff=ids=>{const here=new Set(lgData?lgData.items.map(i=>i.id):[]); return ids.filter(i=>!here.has(i)).length};
function lgAsk(to){
 const ids=[...picked], name=to==='suggested'?'':languageName(to), fit=name?ids.filter(i=>lgHas(i,to)).length:ids.length, left=ids.length-fit, off=lgOff(ids);
 modal(name?'Make '+name+' the default on '+nf(fit,'file')+'?':'Set '+nf(fit,'file')+' back to the suggested language?',
  (name?'Your choice is remembered for each file, and the automatic run keeps it.':audioRule(prefs)+' Any choice you made for these files is forgotten.')
  +(left?' '+left+' without '+(/^[AEIOU]/.test(name)?'an ':'a ')+name+' track '+(left===1?'stays as it is':'stay as they are')+'.':'')+(off?' Includes '+nf(off,'file')+' not on this page.':'')+' No track is removed or re-encoded.',
  'Make default','primary',()=>lgStart('audio-default',{ids,to}))}
async function lgStart(what,body){
 if(what!=='audio-stop')LG.preview.disabled=LG.run.disabled=true;
 let r; try{r=await api(what,body)}catch(e){r={errors:['That did not work: '+e.message]}}
 if((r.errors||[]).length)toast(r.errors[0]);
 else if(what!=='audio-stop'){lgSent=true; if(what==='audio-default'){SEL.reset(); if(r.skipped)toast(nf(r.skipped,'file')+' left as is: no track in that language'); if(lgOn())lgDraw()}}
 lgLook()}
function lgStatus(){   // the running or last job, Stop, and which buttons may be pressed
 const j=lgJob, busy=lgBusy();
 LG.job.hidden=!j||j.status==='idle'; if(!LG.job.hidden)LG.state.textContent=audioSummary(j);
 LG.meter.hidden=LG.stopRow.hidden=!busy; if(busy){LG.stop.disabled=!!j.stopping; if(j.total){LG.meter.max=j.total; LG.meter.value=j.done}else LG.meter.removeAttribute('value')}
 LG.preview.disabled=!j||busy||!lgSet(); LG.run.disabled=!j||busy||!lgSet()||readOnly; lgBar()}
function lgHistory(d){   // what a preview would change, and what was changed or failed
 const j=d.job, items=j.mode==='preview'&&(j.status==='done'||j.status==='stopped')?j.items||[]:[];
 LG.wouldCard.hidden=!items.length;
 LG.would.replaceChildren(...items.map(e=>lgLine(e,e.error||(e.from?e.from+' → '+e.to:'Set to '+e.to),e.error?'failed':'')));
 if(items.length&&j.changed+j.failed>items.length)LG.would.append(h('div',{className:'opt'},h('small',{textContent:'And '+(j.changed+j.failed-items.length)+' more.'})));
 const all=[...(d.failures||[]),...(d.history||[])]; LG.none.hidden=!!all.length;
 LG.recent.replaceChildren(...all.map(e=>lgLine(e,e.error?e.when+': '+e.error:e.when+', '+(e.from?e.from+' → '+e.to:'set to '+e.to),e.error?'failed':'')))}
async function lgLook(){
 clearTimeout(lgTimer); if(!lgOn())return;   // another page: stop looking
 let d; try{const r=await fetch('api/audio'); d=await r.json(); if(!r.ok||!d.job)throw new Error('no status')}catch(e){d=null}
 if(!lgOn())return;
 clearTimeout(lgTimer);
 if(!d){LG.job.hidden=false; LG.state.textContent='Could not load the audio language status.'; lgTimer=setTimeout(lgLook,5000); return}
 const was=lgBusy(); lgJob=d.job; lgStatus(); lgHistory(d);
 if(lgBusy())lgTimer=setTimeout(lgLook,2000); else if(was||lgSent){lgSent=false; lgList()}}   // the job ended: the list is new
function renderLanguages(){
 $('title').textContent='Languages'+(readOnly?' (preview, nothing can change)':''); $('sub').textContent=audioRule(prefs)+' * marks the default track.'; $('filters').replaceChildren();
 if(!LG.root)lgBuild(); actions(LG.preview,LG.run);
 const entering=!$('content').contains(LG.root); if(entering){$('content').replaceChildren(LG.root); lgData=null; lgDraw()}
 lgStatus(); clearTimeout(lgWait);
 if(entering){lgQ=q; lgOffset=0; lgList(); lgLook()}
 else if(q!==lgQ){lgQ=q; lgOffset=0; lgWait=setTimeout(lgList,250)}}   // a search waits for the typing to pause
PAGES.languages={render:renderLanguages};
