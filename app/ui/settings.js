/* settings.js: the Settings page, eight tabs and one save bar. */
const HELP={junk:['Junk file types','Text files, info files, links, torrents and system leftovers.'],image:['Loose images','Pictures that are not posters, fanart or episode thumbnails.'],sample:['Samples','Short preview videos named sample.'],folder:['Empty folders','Folders with nothing inside.'],extra:['Extras','Videos under 50 MB, such as deleted scenes.'],other:['Other files','Anything else: mp3, documents and so on.']};
const STABS=[['cleaning','Cleaning','What counts as low risk, and when it gets cleaned on its own.'],['duplicates','Duplicates','Which copy to suggest keeping when a film or episode is there twice.'],['audio','Audio language','Which sound track plays by default.'],['downloads','Downloads','What may be fixed on its own when a download is stuck.'],['connections','Connections','How the cleaner talks to Seerr, Plex, Sonarr, Radarr and qBittorrent.'],['seerr','Seerr retry','Sending failed Seerr requests again once a day.'],['logs','Logs','What the cleaner did, kept 14 days.'],['about','About','Which version is running.']];
let sTab='cleaning', draft=null, dirty=false, connDraft={}, saving=false;
const DAYS=['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'];
const GITHUB='https://github.com/killiantelleria/media-cleaner';
const touch=()=>{dirty=true; saveBar()};
const toggle=(on,set,title,text,extra,locked)=>{const c=h('input',{type:'checkbox',checked:on,disabled:!!locked,ariaLabel:title}); c.onchange=()=>{set(c.checked); touch()};
 const t=h('div',{},h('b',{textContent:title})); if(extra)t.append(h('span',{className:'risk',textContent:extra})); t.append(h('small',{textContent:text})); return h('label',{className:'opt'},c,t)};
const sel=(opts,val,set,label)=>{const e=h('select',{className:'field',ariaLabel:label}); opts.forEach(([v,t])=>e.append(h('option',{value:v,textContent:t,selected:String(v)===String(val)}))); e.onchange=()=>{set(e.value); touch()}; return e};
const num=(v,set,label)=>{const e=h('input',{type:'number',min:0,className:'field',value:v,ariaLabel:label}); e.style.width='96px'; e.onchange=()=>{set(Number(e.value)); touch()}; return e};
const cv=k=>connDraft[k]!==undefined?connDraft[k]:(k.endsWith('Url')?conn[k]||'':'');
const CONN_KEYS=['seerrUrl','seerrKey','plexUrl','plexToken','sonarrUrl','sonarrKey','radarrUrl','radarrKey','qbitUrl','qbitUser','qbitPassword'];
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
 const arr=['Sonarr','Radarr'].flatMap(name=>{const low=name.toLowerCase(); return [forget(low+'Key',name+' key','Audio language and Downloads stop using '+name+' until you type a key again.',name+' key forgotten'),
  h('button',{className:'btn',textContent:'Test '+name,onclick:async()=>{const r=await post(low+'-test',{[low+'Url']:cv(low+'Url'),[low+'Key']:cv(low+'Key')}); toast(r.errors.length?r.errors[0]:name+' works'+(r.version?': version '+r.version:''))}})]});
 const qbit=[forget('qbitPassword','qBittorrent password','The Downloads page stops until you type it again.','qBittorrent password forgotten'),
  h('button',{className:'btn',textContent:'Test qBittorrent',onclick:async()=>{const r=await post('qbit-test',{qbitUrl:cv('qbitUrl'),qbitUser:cv('qbitUser'),qbitPassword:cv('qbitPassword')}); toast(r.errors.length?r.errors[0]:'qBittorrent works: '+r.version+', '+nf(r.torrents,'torrent'))}})];
 return {arr,qbit,main:[forget('seerrKey','Seerr key','Daily retries stop until you type a key again.','Seerr key forgotten'),forget('plexToken','Plex token','The cleaner will stop telling Plex to rescan until you type a token again.','Plex token forgotten'),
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
 p.append(h('div',{className:'inline'},sel([['daily','Every day'],['weekly','Every week']],s.schedule.every,v=>s.schedule.every=v,'How often'),sel(DAYS.map((d,i)=>[i,d]),s.schedule.day,v=>s.schedule.day=Number(v),'Day, for weekly'),'at',time));
 p.append(h('h3',{textContent:'Safety'}),h('div',{className:'inline'},'Delete from Junk after',num(s.purgeDays,v=>{s.purgeDays=v; auto.querySelector('small').textContent='They are moved to Junk, where you can restore them.'+purgeNote(v)+(nextRun?' Next run: '+nextRun+'.':'')},'Days'),'days (0 = never)'),h('div',{className:'inline'},'Stop an automatic run above',num(s.limit,v=>s.limit=v,'Limit'),'files'));
 p.append(h('h3',{textContent:'Clean now'}),h('div',{className:'inline'},h('button',{className:'btn',textContent:'Run low-risk clean now',onclick:askRunClean})));
 const ignored=ignoredList.filter(i=>i.lib!=='downloads');   // kept downloads are listed on the Downloads tab
 p.append(h('h3',{textContent:'Kept (ignored) items: '+ignored.length}));
 if(!ignored.length)p.append(h('p',{className:'sub',textContent:'Nothing ignored. Use "Keep" on files you want left alone, such as an alternate ending.'}));
 ignored.forEach(i=>p.append(keptRow(i,()=>load())))}
function keptRow(i,after,...extra){return h('div',{className:'opt'},h('div',{},h('b',{textContent:i.group+' / '+i.name}),h('small',{textContent:i.cat+', since '+i.when}),...extra),h('button',{className:'btn',textContent:'Stop ignoring',onclick:async()=>{await api('unignore',{lib:i.lib,paths:[i.path]}); after()}}))}
function downloadsTab(s,p){
 const r=s.dlRules, set=!!conn.qbitUrl;
 p.append(h('h3',{textContent:'Automatic fixing'}),toggle(s.dlAuto,v=>s.dlAuto=v,'Fix download problems automatically','Off: the Downloads page only shows what is wrong, and nothing is removed, searched or changed on its own.'));
 if(!set)p.append(h('p',{className:'sub',textContent:'Add qBittorrent, Sonarr and Radarr under Connections first.'}),h('div',{className:'inline'},h('button',{className:'btn',textContent:'Go to Connections',onclick:()=>{sTab='connections'; renderSettings()}})));
 p.append(h('div',{className:'inline'},'Check every',num(s.dlEvery,v=>s.dlEvery=v,'Minutes between checks'),'minutes'),
  toggle(s.dlPrivate,v=>s.dlPrivate=v,'Also remove private torrents','Removing early from a private tracker can count as a hit-and-run.','risky'),
  h('div',{className:'inline'},h('button',{className:'btn',textContent:'Open the Downloads page',onclick:()=>go('downloads')})));
 p.append(h('h3',{textContent:'What may be fixed'}),h('p',{className:'sub',textContent:'Stuck, failed and slow downloads are removed, their release is blocked and Sonarr or Radarr search again. At most 5 in one check. Never on its own: downloads waiting to be imported, programs or scripts, downloads Sonarr and Radarr do not know, and anything kept or tagged keep.'}));
 const limit=(rule,key,label)=>num(r[rule][key],v=>r[rule][key]=v,DL_RULE_NAMES[rule]+': '+label);
 const rule=(k,text)=>p.append(toggle(r[k].on,v=>r[k].on=v,DL_RULE_NAMES[k],text));
 for(const [k,text] of [['stalled','No one is sending data.'],['metadata','A magnet link that never gets its file list.'],['failed','Sonarr or Radarr say the download failed. An error in qBittorrent itself (disk full, missing folder) is left to you.']]){
  rule(k,text); p.append(h('div',{className:'inline'},'After',limit(k,'strikes','checks in a row'),'checks in a row and',limit(k,'hours','hours without progress'),'hours without progress'))}
 rule('slow','Removed only after at least 24 hours of being slow. Not counted while qBittorrent is throttled or its download limit is nearly used up.'); p.append(h('div',{className:'inline'},'Below',limit('slow','kbps','KB per second'),'KB/s on',limit('slow','strikes','checks in a row'),'checks in a row'));
 rule('seeding','Removed with its downloaded files once qBittorrent\'s own ratio or time limit is met and Sonarr or Radarr have imported all of it.');
 const kept=ignoredList.filter(i=>i.lib==='downloads');
 p.append(h('h3',{textContent:'Kept (ignored) downloads and titles: '+kept.length}));
 if(!kept.length)p.append(h('p',{className:'sub',textContent:'Nothing ignored. Use "Keep" on a download you want left alone, or "Keep title" for every download of a show or film.'}));
 kept.forEach(i=>{const boxes=h('div',{className:'krules'}), all=Object.keys(DL_RULE_NAMES), on=i.rules&&i.rules.length?i.rules:all;
  all.forEach(k=>{const c=h('input',{type:'checkbox',checked:on.includes(k),ariaLabel:'Kept from the '+DL_RULE_NAMES[k]+' rule: '+i.group});
   c.onchange=async()=>{const rules=all.filter((x,n)=>boxes.querySelectorAll('input')[n].checked); if(!rules.length){c.checked=true; return toast('Use Stop ignoring to drop it')}
    const res=await api('ignore',{lib:'downloads',paths:[i.path],rules}); if(res.errors.length)toast(res.errors[0]); load(true)};
   boxes.append(h('label',{className:'chk'},c,DL_RULE_NAMES[k]))});
  p.append(keptRow(i,()=>load(true),boxes))})}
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
 p.append(h('h3',{textContent:'Sonarr and Radarr'}),h('p',{className:'sub',textContent:'Optional, for Audio language and Downloads. In each app, Settings > General > Security shows the API Key. Audio language only reads. Downloads imports or removes when you press a button, or on its own if you switch that on.'}),
  field('sonarrUrl','Sonarr address','Sonarr address, for example http://192.168.1.20:8989'),field('sonarrKey','Sonarr API key',conn.sonarrSet?'Sonarr API key: saved (type to replace)':'Sonarr API key','password'),
  field('radarrUrl','Radarr address','Radarr address, for example http://192.168.1.20:7878'),field('radarrKey','Radarr API key',conn.radarrSet?'Radarr API key: saved (type to replace)':'Radarr API key','password'),
  h('div',{className:'inline'},...buttons.arr));
 p.append(h('h3',{textContent:'qBittorrent'}),h('p',{className:'sub',textContent:'Optional, for Downloads: the address of its Web UI with its user name and password.'}),
  field('qbitUrl','qBittorrent address','qBittorrent address, for example http://192.168.1.20:8080'),field('qbitUser','qBittorrent user name',conn.qbitUserSet?'qBittorrent user name: saved (type to replace)':'qBittorrent user name'),field('qbitPassword','qBittorrent password',conn.qbitSet?'qBittorrent password: saved (type to replace)':'qBittorrent password','password'),
  h('div',{className:'inline'},...buttons.qbit));
 p.append(h('h3',{textContent:'Telling Plex'}));
 if(!plexSet)p.append(h('p',{className:'sub',textContent:'Not connected. Add the Plex address and token above to let the cleaner tell Plex to rescan after changes.'}));
 else p.append(toggle(s.plexAuto,v=>s.plexAuto=v,'Tell Plex to rescan after every change','After a join, a move into folders, or cleaning videos.'),
  toggle(s.plexTrash,v=>s.plexTrash=v,'Also empty Plex\'s trash after the rescan','Joined parts and cleaned copies stop showing as Unavailable. Only entries whose file is gone are removed; anything with a file on disk stays, with its watched marks.'),
  h('p',{className:'sub',textContent:'To rescan right now, use the Update Plex button at the top of the page.'}))}
// Audio language: the settings only (saved with the Save bar). Preview, Run now, Stop and the history are on the Languages page.
function audioTab(s,p){
 const set=!!(conn.sonarrSet||conn.radarrSet), plan=prefs.schedule;
 const when=plan.on?', every '+(plan.every==='daily'?'day':DAYS[plan.day])+' at '+plan.time+'.'+(nextRun?' Next run: '+nextRun+'.':''):'. The scheduled cleaning is off (Cleaning tab), so for now it only runs when you press Run now on the Languages page.';
 p.append(h('h3',{textContent:'Default audio track'}),toggle(s.audioDefault,v=>{s.audioDefault=v},'Set the default audio track automatically',audioRule(s)+' Runs with the scheduled cleaning'+when));
 if(!set)p.append(h('p',{className:'sub',textContent:'Add Sonarr or Radarr under Connections first: they say which language each title was made in.'}),h('div',{className:'inline'},h('button',{className:'btn',textContent:'Go to Connections',onclick:()=>{sTab='connections'; renderSettings()}})));
 p.append(h('div',{className:'inline'},h('button',{className:'btn',textContent:'Open the Languages page',onclick:()=>go('languages')})));
 const names=Object.entries(languages).sort((a,b)=>a[1].localeCompare(b[1]));
 const redraw=label=>{renderSettings(); const e=$('content').querySelector('[aria-label="'+label+'"]'); if(e)e.focus()};   // the sentence above follows the choice
 const pref=sel(names,s.audioPreferred,v=>{s.audioPreferred=v; redraw('Preferred language')},'Preferred language');
 const add=sel([['','Add a language...'],...names.filter(([c])=>!s.audioKeep.includes(c))],'',v=>{if(v){s.audioKeep=[...s.audioKeep,v]; redraw('Add a language to keep')}},'Add a language to keep');
 const kept=s.audioKeep.map(c=>h('button',{className:'btn',textContent:languageName(c)+' ×',ariaLabel:'Stop keeping '+languageName(c),onclick:()=>{s.audioKeep=s.audioKeep.filter(x=>x!==c); touch(); redraw('Add a language to keep')}}));
 p.append(h('h3',{textContent:'Languages'}),h('div',{className:'inline'},'Preferred language',pref),
  h('p',{className:'sub',textContent:'Keep original audio for: a title made in one of these languages plays in its own language. A change is applied by the next scan.'}),h('div',{className:'inline'},...kept,add))}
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
 const p=h('div',{className:'panel',role:'tabpanel'}); ({cleaning:cleaningTab,duplicates:duplicatesTab,audio:audioTab,downloads:downloadsTab,connections:connectionsTab,seerr:seerrTab,logs:logsTab,about:aboutTab})[sTab](draft,p);
 $('content').replaceChildren(tabs,cards(p)); saveBar(); on.scrollIntoView({block:'nearest',inline:'center'})}
PAGES.settings={render:()=>renderSettings()};
