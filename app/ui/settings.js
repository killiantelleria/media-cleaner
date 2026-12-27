/* settings.js: the Settings page, seven tabs and one save bar. */
const HELP={junk:['Junk file types','Text files, info files, links, torrents and system leftovers.'],image:['Loose images','Pictures that are not posters, fanart or episode thumbnails.'],sample:['Samples','Short preview videos named sample.'],folder:['Empty folders','Folders with nothing inside.'],extra:['Extras','Videos under 50 MB, such as deleted scenes.'],other:['Other files','Anything else: mp3, documents and so on.']};
const STABS=[['cleaning','Cleaning','What counts as low risk, and when it gets cleaned on its own.'],['duplicates','Duplicates','Which copy to suggest keeping when a film or episode is there twice.'],['audio','Audio language','Which sound track plays by default.'],['connections','Connections','How the cleaner talks to Seerr, Plex, Sonarr and Radarr.'],['seerr','Seerr retry','Sending failed Seerr requests again once a day.'],['logs','Logs','What the cleaner did, kept 14 days.'],['about','About','Which version is running.']];
let sTab='cleaning', draft=null, dirty=false, connDraft={}, saving=false;
const GITHUB='https://github.com/killiantelleria/media-cleaner';
const touch=()=>{dirty=true; saveBar()};
const toggle=(on,set,title,text,extra,locked)=>{const c=h('input',{type:'checkbox',checked:on,disabled:!!locked,ariaLabel:title}); c.onchange=()=>{set(c.checked); touch()};
 const t=h('div',{},h('b',{textContent:title})); if(extra)t.append(h('span',{className:'risk',textContent:extra})); t.append(h('small',{textContent:text})); return h('label',{className:'opt'},c,t)};
const sel=(opts,val,set,label)=>{const e=h('select',{className:'field',ariaLabel:label}); opts.forEach(([v,t])=>e.append(h('option',{value:v,textContent:t,selected:String(v)===String(val)}))); e.onchange=()=>{set(e.value); touch()}; return e};
const num=(v,set,label)=>{const e=h('input',{type:'number',min:0,className:'field',value:v,ariaLabel:label}); e.style.width='96px'; e.onchange=()=>{set(Number(e.value)); touch()}; return e};
const cv=k=>connDraft[k]!==undefined?connDraft[k]:(k.endsWith('Url')?conn[k]||'':'');
const CONN_KEYS=['seerrUrl','seerrKey','plexUrl','plexToken','sonarrUrl','sonarrKey','radarrUrl','radarrKey'];
function saveBar(){
 const bar=$('bar'); bar.className='bar sbar'; bar.style.display='';
 bar.replaceChildren(h('p',{},h('b',{className:dirty?'dirty':'',textContent:dirty?'Unsaved changes':'All saved'}),readOnly?h('small',{textContent:'  Preview: nothing can be saved'}):''),h('button',{className:'btn primary',textContent:saving?'Saving...':'Save',disabled:saving||readOnly,onclick:saveAll}))}
async function saveAll(){
 if(saving)return; saving=true; saveBar(); const errs=[], did=[]; let note='';
 try{
  let r=await api('settings',draft); errs.push(...(r.errors||[])); if(!errs.length){did.push('settings'); prefs=JSON.parse(JSON.stringify(draft))}
  if(!errs.length&&Object.keys(connDraft).length){r=await api('secrets',Object.fromEntries(CONN_KEYS.map(k=>[k,cv(k)]))); errs.push(...(r.errors||[])); if(!errs.length){did.push('connections'); note=r.note||''}}
 }catch(e){errs.push('That did not work: '+e.message)}
 saving=false;
 if(errs.length){toast((did.length?'Settings saved, connections not: ':'')+errs[0]); saveBar(); return}
 toast('Saved: '+did.join(' and ')+(note?'. '+note:''),null,!!note); draft=null; dirty=false; connDraft={}; document.querySelectorAll('#content input[type=password]').forEach(i=>i.value=''); saveBar();   // say All saved now: /api/all can be slow
 try{await load(true)}catch(e){render()}}
function connButtons(){
 const post=async(what,body)=>{try{return await api(what,body)}catch(e){return {errors:['That did not work: '+e.message]}}};
 const forget=(key,title,text,done)=>h('button',{className:'btn',textContent:'Forget '+title,onclick:()=>modal('Forget the saved '+title+'?',text,'Forget','primary',async()=>{const r=await post('secrets',{clear:[key]}); toast(r.errors.length?r.errors[0]:done); load(true)})});
 const arr=['Sonarr','Radarr'].flatMap(name=>{const low=name.toLowerCase(); return [forget(low+'Key',name+' key','Audio language stops reading '+name+' until you type a key again.',name+' key forgotten'),
  h('button',{className:'btn',textContent:'Test '+name,onclick:async()=>{const r=await post(low+'-test',{[low+'Url']:cv(low+'Url'),[low+'Key']:cv(low+'Key')}); toast(r.errors.length?r.errors[0]:name+' works'+(r.version?': version '+r.version:''))}})]});
 return {arr,main:[forget('seerrKey','Seerr key','Daily retries stop until you type a key again.','Seerr key forgotten'),forget('plexToken','Plex token','The cleaner will stop telling Plex to rescan until you type a token again.','Plex token forgotten'),
  h('button',{className:'btn',textContent:'Test Seerr',onclick:async()=>{const r=await post('seerr-test',{seerrUrl:cv('seerrUrl'),seerrKey:cv('seerrKey')}); toast(r.errors.length?r.errors[0]:'Seerr works: signed in as '+r.who+'. Failed requests waiting: '+r.failed)}}),
  h('button',{className:'btn',textContent:'Test Plex',onclick:async()=>{const r=await post('plex-test',{plexUrl:cv('plexUrl'),plexToken:cv('plexToken')}); toast(r.errors.length?r.errors[0]:'Plex works: '+r.libraries+' libraries')}})]}}
const purgeNote=d=>d>0?' Files that have been in Junk for more than '+d+' days are deleted for good, checked once a day even with this off.':'';
let cleaning=false;
async function runClean(expect){   // the saved settings run; expect = the deletions the dialog showed (the server refuses the run if more are due now); the toast says what moved and what was deleted from Junk
 if(cleaning)return; cleaning=true; toast('Working...',null,true); let r;
 try{r=await api('run',{expectDeletes:expect})}catch(e){cleaning=false; return toast('That did not work: '+e.message)}
 cleaning=false; const msg=(r.errors||[])[0]||r.error||'', done=Number(r.done)||0, del=Number(r.deleted)||0;
 if(r.stale){toast(msg,null,true); try{await load(true)}catch(e){render()} return}   // nothing was done: the note stays until dismissed
 toast((del?done+' moved to Junk, '+del+' deleted from Junk':msg?done+' moved to Junk':done+' files moved to Junk')+(msg?'. '+msg:''));
 try{await load(true)}catch(e){render()}}
async function askRunClean(){   // the dialog says what this run will do, counted by the server with the saved settings (GET api/clean-preview)
 const tail=dirty?', not the changes you have not saved yet.':'.';
 if(readOnly)return modal('Clean all low-risk files now?','They are moved to Junk and can be restored. The saved settings are used'+tail,'Clean now','primary',()=>runClean());
 toast('Checking what would be cleaned...',null,true); let pv;
 try{const res=await fetch('api/clean-preview'); pv=await res.json(); if(!res.ok||typeof pv.moves!=='number'||typeof pv.deletes!=='number')throw new Error('not a count')}
 catch(e){return toast('Could not check what would be cleaned. Try again in a moment.')}
 $('toast').classList.remove('show');
 if(!pv.deletes&&pv.overLimit)return modal('Clean all low-risk files now?','This run will stop: '+pv.overLimit+' files is over the limit of '+pv.limit+', so nothing is moved to Junk. Check the list by hand, or raise the limit under Safety. The saved settings are used'+tail,'Clean now','primary',()=>runClean(0));
 if(!pv.deletes)return modal('Clean all low-risk files now?','They are moved to Junk and can be restored. The saved settings are used'+tail,'Clean now','primary',()=>runClean(0));
 const mv=pv.overLimit?'Nothing will be moved to Junk: '+pv.overLimit+' files is over the limit of '+pv.limit+'.':pv.moves?nf(pv.moves,'file')+' will be moved to Junk and can be restored.':'Nothing will be moved to Junk.';
 modal('Clean all low-risk files now?',mv+' '+nf(pv.deletes,'file')+' will be deleted for good: '+(pv.deletes===1?'it has':'they have')+' been in Junk for more than '+pv.purgeDays+' days ('+sz(pv.deleteSize)+'). This cannot be undone. The saved settings are used'+tail,'Clean and delete','danger',()=>runClean(pv.deletes),'DELETE')}
function cleaningTab(s,p){
 p.append(h('h3',{textContent:'Low risk: ticked for you and allowed on the schedule'}));
 Object.entries(HELP).forEach(([k,[title,text]])=>{p.append(toggle(s.low[k],v=>s.low[k]=v,title,text,(k==='extra'||k==='other')?'high risk by default':''))});
 p.append(toggle(false,()=>{},'Duplicates','Never cleaned automatically: only you know which copy to keep.','always high risk',true));
 const list=(label,value,set,ph)=>{const i=h('input',{className:'field wide',value,placeholder:ph,ariaLabel:label}); i.oninput=()=>{set(i.value.split(',').map(x=>x.trim()).filter(Boolean)); touch()}; p.append(h('h3',{textContent:label}),i)};
 list('File types treated as junk (comma separated)',s.extensions.join(', '),v=>s.extensions=v,'.txt, .nfo, .url');
 list('Never touch names containing',s.keep.join(', '),v=>s.keep=v,'for example: Director, Extras');
 p.append(h('h3',{textContent:'Schedule'}));
 const auto=toggle(s.schedule.on,v=>s.schedule.on=v,'Clean low-risk files automatically','They are moved to Junk, where you can restore them.'+purgeNote(s.purgeDays)+(nextRun?' Next run: '+nextRun+'.':'')); p.append(auto);   // the text follows the Delete from Junk days below
 const time=h('input',{type:'time',className:'field',value:s.schedule.time,ariaLabel:'Time'}); time.onchange=()=>{s.schedule.time=time.value; touch()};
 p.append(h('div',{className:'inline'},sel([['daily','Every day'],['weekly','Every week']],s.schedule.every,v=>s.schedule.every=v,'How often'),sel(['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'].map((d,i)=>[i,d]),s.schedule.day,v=>s.schedule.day=Number(v),'Day, for weekly'),'at',time));
 p.append(h('h3',{textContent:'Safety'}),h('div',{className:'inline'},'Delete from Junk after',num(s.purgeDays,v=>{s.purgeDays=v; auto.querySelector('small').textContent='They are moved to Junk, where you can restore them.'+purgeNote(v)+(nextRun?' Next run: '+nextRun+'.':'')},'Days'),'days (0 = never)'),h('div',{className:'inline'},'Stop an automatic run above',num(s.limit,v=>s.limit=v,'Limit'),'files'));
 p.append(h('h3',{textContent:'Clean now'}),h('div',{className:'inline'},h('button',{className:'btn',textContent:'Run low-risk clean now',onclick:askRunClean})));
 p.append(h('h3',{textContent:'Kept (ignored) items: '+ignoredList.length}));
 if(!ignoredList.length)p.append(h('p',{className:'sub',textContent:'Nothing ignored. Use "Keep" on files you want left alone, such as an alternate ending.'}));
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
  h('p',{className:'sub',textContent:'A better source means BluRay and WEB-DL over HDTV, DVD or a camera copy. HEVC (x265) gives smaller files at the same quality. With nothing ticked, the highest resolution wins. This only suggests which copy to keep: nothing moves to Junk until you press Move to Junk.'}))}
function connectionsTab(s,p){
 const buttons=connButtons();
 p.append(h('p',{className:'sub',textContent:'Saved on the server in the cleaner\'s own settings. Keys are never shown again: leave a key box empty to keep the saved one. If you change an address, type its key again. Test checks what is typed in the boxes, before you save.'}));
 p.append(h('details',{className:'sub'},h('summary',{textContent:'Where do I find these?'}),
  h('p',{},h('b',{textContent:'Seerr address'}),': the address you open Seerr at in your browser, with its port, for example http://192.168.1.20:5055 (use the server\'s IP address, not "localhost").'),
  h('ol',{},h('li',{textContent:'Open Seerr and sign in as the admin.'}),h('li',{textContent:'Click the gear (Settings), then General.'}),h('li',{textContent:'Copy the API Key shown at the top and paste it into "Seerr API key" here.'}),h('li',{textContent:'Press Test Seerr: it should say who it signed in as.'})),
  h('p',{},h('b',{textContent:'Plex address'}),': http://<server IP>:32400, for example http://192.168.1.20:32400.'),
  h('ol',{},h('li',{textContent:'Open Plex in a browser (app.plex.tv) and sign in to your server.'}),h('li',{textContent:'Open any movie or episode, click the three dots, then Get Info, then View XML.'}),h('li',{textContent:'In the address bar of the new tab find X-Plex-Token= and copy what follows it (up to the next &).'}),h('li',{textContent:'Paste it into "Plex token" here and press Test Plex. Never share that token: it works like a password.'})),
  h('p',{textContent:'The cleaner keeps these in its own settings on the server and never shows a key again. Use the Forget buttons to remove a saved key.'})));
 const field=(k,label,ph,type)=>{const i=h('input',{className:'field wide',value:cv(k),placeholder:ph,type:type||'text',autocomplete:type==='password'?'new-password':'off',ariaLabel:label}); i.oninput=()=>{connDraft[k]=i.value; touch()}; return i};
 p.append(h('h3',{textContent:'Seerr'}),field('seerrUrl','Seerr address','Seerr address, for example http://192.168.1.20:5055'),field('seerrKey','Seerr API key',conn.seerrSet?'Seerr API key: saved (type to replace)':'Seerr API key (Seerr > Settings > General)','password'),
  h('h3',{textContent:'Plex'}),field('plexUrl','Plex address','Plex address, for example http://192.168.1.20:32400'),field('plexToken','Plex token',conn.plexSet?'Plex token: saved (type to replace)':'Plex token','password'),
  h('div',{className:'inline'},...buttons.main));
 p.append(h('h3',{textContent:'Sonarr and Radarr'}),h('p',{className:'sub',textContent:'Optional, only for Audio language: they say which language each title was made in. In each app, Settings > General > Security shows the API Key. The cleaner only reads from them.'}),
  field('sonarrUrl','Sonarr address','Sonarr address, for example http://192.168.1.20:8989'),field('sonarrKey','Sonarr API key',conn.sonarrSet?'Sonarr API key: saved (type to replace)':'Sonarr API key','password'),
  field('radarrUrl','Radarr address','Radarr address, for example http://192.168.1.20:7878'),field('radarrKey','Radarr API key',conn.radarrSet?'Radarr API key: saved (type to replace)':'Radarr API key','password'),
  h('div',{className:'inline'},...buttons.arr));
 p.append(h('h3',{textContent:'Telling Plex'}));
 if(!plexSet)p.append(h('p',{className:'sub',textContent:'Not connected. Add the Plex address and token above to let the cleaner tell Plex to rescan after changes.'}));
 else p.append(toggle(s.plexAuto,v=>s.plexAuto=v,'Tell Plex to rescan after every change','After a join, a move into folders, or cleaning videos.'),
  toggle(s.plexTrash,v=>s.plexTrash=v,'Also empty Plex\'s trash after the rescan','Joined parts and cleaned copies stop showing as Unavailable. Only entries whose file is gone are removed; anything with a file on disk stays, with its watched marks.'),
  h('p',{className:'sub',textContent:'To rescan right now, use the Update Plex button at the top of the page.'}))}
function audioSummary(j,failed='see below'){const n=(x,one,many)=>x+' '+(x===1?one:many), tail=j.msg?' '+j.msg+'.':'';
  if(j.status==='running'&&j.stopping)return 'Stopping after the current file...';
  if(j.status==='stopped')return j.mode==='preview'?'Preview stopped: '+j.changed+' would change so far. Nothing was touched.':'Stopped: '+j.changed+' changed, '+j.done+' of '+n(j.total,'file','files')+' looked at.'+(j.failed?' '+j.failed+' could not be changed ('+failed+').':'')+tail;
  if(j.status==='running')return !j.total?(j.msg||'Starting')+'...':j.mode==='preview'?'Checking '+j.done+' of '+j.total+' files, '+j.changed+' would change...':'Working: '+j.done+' of '+j.total+' files, '+j.changed+' changed...';
  if(j.status==='failed')return 'It did not finish.'+tail;
  if(j.status!=='done')return 'Preview lists what would change and touches nothing.';
  if(j.mode==='preview')return 'Preview: '+j.changed+' would change, out of '+n(j.total,'file','files')+'. Nothing was touched.'+(j.failed?' '+j.failed+' could not be read.':'')+tail;
  return 'Finished '+j.finished+': '+j.changed+' changed, '+n(j.total,'file','files')+' looked at.'+(j.failed?' '+j.failed+' could not be changed ('+failed+').':'')+(j.waiting?' '+n(j.waiting,'file','files')+' changed in the last 10 minutes '+(j.waiting===1?'waits':'wait')+' for the next run.':'')+tail}
// Audio language: the switch is a setting (saved with the Save bar); Preview and Run now start a job the page then follows.
let auTimer=null;
function audioTab(s,p){
 const set=!!(conn.sonarrSet||conn.radarrSet);
 p.append(h('h3',{textContent:'Default audio track'}),toggle(s.audioDefault,v=>s.audioDefault=v,'Set the default audio track automatically','Spanish originals in Spanish, everything else in English. Runs with the scheduled cleaning.'+(nextRun?' Next run: '+nextRun+'.':' The scheduled cleaning is off (Cleaning tab), so for now it only runs when you press Run now.')));
 if(!set)p.append(h('p',{className:'sub',textContent:'Add Sonarr or Radarr under Connections first: they say which language each title was made in.'}),h('div',{className:'inline'},h('button',{className:'btn',textContent:'Go to Connections',onclick:()=>{sTab='connections'; renderSettings()}})));
 const preview=h('button',{className:'btn',textContent:'Preview',disabled:true,onclick:()=>start('audio-preview')});
 const run=h('button',{className:'btn',textContent:'Run now',disabled:true,onclick:()=>modal('Set the default audio tracks now?','Spanish originals get Spanish, everything else English. No track is removed or re-encoded. The first run reads the whole library and can take hours.','Run now','primary',()=>start('audio-run'))});
 const stop=h('button',{className:'btn',textContent:'Stop',disabled:true,onclick:()=>{stop.disabled=true; start('audio-stop')}});
 const state=h('p',{className:'sub',role:'status',textContent:'Loading...'}), meter=h('progress',{hidden:true,ariaLabel:'Progress'}), would=h('div',{});
 const none=h('p',{className:'sub',hidden:true,textContent:'Nothing changed yet.'}), recent=h('div',{});
 p.append(h('h3',{textContent:'Preview or run'}),h('div',{className:'inline'},preview,run,stop),state,meter,would,h('h3',{textContent:'Recently changed'}),none,recent);
 const name=e=>e.title+(e.detail?', '+e.detail:'');
 const line=(e,text,flag)=>{const t=h('div',{},h('b',{textContent:name(e)})); if(flag)t.append(h('span',{className:'risk',textContent:flag})); t.append(h('small',{textContent:text})); return h('div',{className:'opt'},t)};
 const draw=d=>{const j=d.job, busy=j.status==='running', items=j.mode==='preview'&&(j.status==='done'||j.status==='stopped')?j.items||[]:[];
  preview.disabled=busy||!set; run.disabled=busy||!set||readOnly; stop.disabled=!busy||!!j.stopping; state.textContent=audioSummary(j);
  meter.hidden=!busy; if(busy&&j.total){meter.max=j.total; meter.value=j.done}else meter.removeAttribute('value');
  would.replaceChildren(...items.map(e=>line(e,e.error||(e.from?e.from+' → '+e.to:'Set to '+e.to),e.error?'failed':'')));
  if(items.length&&j.changed+j.failed>items.length)would.append(h('div',{className:'opt'},h('small',{textContent:'And '+(j.changed+j.failed-items.length)+' more.'})));
  const failures=d.failures||[], history=d.history||[]; none.hidden=!!(failures.length||history.length);
  recent.replaceChildren(...[...failures,...history].map(e=>line(e,e.error?e.when+': '+e.error:e.when+', '+(e.from?e.from+' → '+e.to:'set to '+e.to),e.error?'failed':'')))};
 const look=async()=>{clearTimeout(auTimer); let d; try{const r=await fetch('api/audio'); d=await r.json(); if(!r.ok||!d.job)throw new Error('no status')}catch(e){d=null}
  if(!state.isConnected)return;   // another tab or page: stop looking
  if(!d){state.textContent='Could not load the audio language status.'; auTimer=setTimeout(look,5000); return}
  draw(d); if(d.job.status==='running')auTimer=setTimeout(look,2000)};
 const start=async what=>{preview.disabled=run.disabled=true; let r; try{r=await api(what)}catch(e){r={errors:['That did not work: '+e.message]}} if((r.errors||[]).length)toast(r.errors[0]); look()};
 clearTimeout(auTimer); auTimer=setTimeout(look,0)}   // the first look comes after the tab is on the page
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
 runs.forEach(r=>p.append(h('div',{className:'opt'},h('div',{},h('b',{textContent:r.when+', '+r.how}),h('small',{textContent:r.moved+' moved to Junk, '+r.deleted+' deleted from Junk. '+r.note})))))}
function aboutTab(s,p){
 const v=versionInfo||{}, built=[v.build?'Build '+v.build:'',v.deployed?(v.build?'deployed ':'Deployed ')+v.deployed:''].filter(Boolean).join(', ');
 p.append(h('h3',{textContent:'Media Cleaner'}),h('div',{className:'about'},h('p',{},h('b',{textContent:v.number?'Version '+v.number:'Version unknown'})),built?h('p',{className:'sub',textContent:built}):'',
  h('p',{className:'inline'},h('a',{className:'btn',href:GITHUB,target:'_blank',rel:'noopener',textContent:'GitHub: killiantelleria/media-cleaner'}))))}
function cards(p){   // the tab functions append a flat list: each h3 starts a card (wireframe 8), anything before the first h3 gets a card of its own
 const out=h('div',{className:'panel cards',role:'tabpanel'}); let c=null;
 [...p.childNodes].forEach(n=>{if(!c||n.tagName==='H3'){c=h('section',{className:'card'}); out.append(c)} c.append(n)}); return out}
function renderSettings(){
 const info=STABS.find(t=>t[0]===sTab)||STABS[0]; sTab=info[0];
 $('title').textContent='Settings'+(readOnly?' (preview, nothing can change)':''); $('sub').textContent=info[2]; $('filters').replaceChildren(); actions(...(authMode==='password'?[h('button',{className:'btn',textContent:'Sign out',onclick:async()=>{await api('logout'); location.replace('login')}})]:[]));
 if(!draft)draft=JSON.parse(JSON.stringify(prefs));
 const tabs=h('div',{className:'tabs',role:'tablist',ariaLabel:'Settings'}); let on=null;
 STABS.forEach(([k,t])=>{const b=h('button',{className:'tab',role:'tab',textContent:t,onclick:()=>{sTab=k; renderSettings()}}); b.setAttribute('aria-selected',String(k===sTab)); if(k===sTab)on=b; tabs.append(b)});
 const p=h('div',{className:'panel',role:'tabpanel'}); ({cleaning:cleaningTab,duplicates:duplicatesTab,audio:audioTab,connections:connectionsTab,seerr:seerrTab,logs:logsTab,about:aboutTab})[sTab](draft,p);
 $('content').replaceChildren(tabs,cards(p)); saveBar(); on.scrollIntoView({block:'nearest',inline:'center'})}
PAGES.settings={render:()=>renderSettings()};
