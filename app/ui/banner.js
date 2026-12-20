/* banner.js: the result banner with Undo in #banner (MCUX3-7, spec 4.2). It replaces the toast for Move to Junk and Keep and stays until closed.
   UB.s = {kind:'move'|'keep'|'put', lib, paths, files, asked, size, titles, err, uerr, was}; UB.busy = the "Moving F files to Junk..." text while a move runs.
   Persistence: sessionStorage mc-undo, shown again after a reload only for the paths still in Junk (move) or still ignored (keep).
   Replacement: every POST to quarantine, restore, delete, ignore, unignore, join, run, split or split-undo drops the banner. The actions in actions.js drop it explicitly;
   one fetch hook covers the calls made from other files (Organise, Settings). The hook is installed at the first paint, after boot.js ran KNAS.patchFetch, so it is the outermost wrapper
   and sees every call before any awaited step of the kNAS wrapper. The banner's own Undo call is marked by the header X-Mc-Undo and skipped by identity, never by timing. */
const UB={s:null,busy:null,shown:''}, UKEY='mc-undo', UCALLS=/(?:^|\/)api\/(?:quarantine|restore|delete|ignore|unignore|join|run|split|split-undo)(?:[?#]|$)/;
let ubHooked=false, ubChecked=false;   // ubHooked: the fetch hook is installed; ubChecked: the stored banner was read once
const UI_={undo:'<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>',busy:'<path d="M21 12a9 9 0 1 1-6.2-8.55"/>',warn:'<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0zM12 9v4M12 17h.01"/>'};
const usvg=k=>'<svg viewBox="0 0 24 24" aria-hidden="true">'+UI_[k]+'</svg>';
$('banner').setAttribute('role','status');   // one live region that stays in the page: its text is read out when it changes, and it never takes focus
const isUndoCall=init=>{try{return !!init&&new Headers(init.headers).has('X-Mc-Undo')}catch(e){return false}};
function ubHook(){ubHooked=true; const f0=window.fetch.bind(window);
 window.fetch=function(input,init){const u=typeof input==='string'?input:(input&&input.url)||String(input), m=String((init&&init.method)||(input&&input.method)||'GET').toUpperCase();
  if(m==='POST'&&UCALLS.test(u)&&!isUndoCall(init))bannerDrop(); return f0(input,init)}}
const render0=render; render=function(){const r=render0.apply(this,arguments); if(!LIBS.includes(tab)){$('banner').replaceChildren(); $('strip').replaceChildren(); UB.shown=''} return r};   // the banner and the Select all safe strip belong to TV shows, Movies and Junk
function ubSave(){try{UB.s&&UB.s.kind!=='put'?sessionStorage.setItem(UKEY,JSON.stringify(UB.s)):sessionStorage.removeItem(UKEY)}catch(e){}}
function ubLoad(){   // the banner of this tab session, cut down to the paths that are still in Junk (move) or still ignored (keep); null when none remain
 let s=null; try{s=JSON.parse(sessionStorage.getItem(UKEY)||'null')}catch(e){}
 if(!s||!Array.isArray(s.paths))return null; const want=new Set(s.paths);
 if(s.kind==='move'){const j=files.filter(f=>f.junked&&want.has(f.path)); s={...s,paths:j.map(f=>f.path),files:j.length,asked:j.length,size:total(j),titles:new Set(j.map(f=>f.group)).size}}
 else if(s.kind==='keep'){const k=ignoredList.filter(i=>want.has(i.path)).map(i=>i.path); s={...s,paths:k,files:k.length,asked:k.length}}
 else return null;
 s.err=s.uerr=''; return s.paths.length?s:null}
function bannerShow(s){UB.s=s; UB.busy=null; ubSave(); renderBanner()}
function bannerBusy(text){UB.busy=text; renderBanner()}
function bannerDrop(){UB.s=null; ubSave(); renderBanner()}
async function bannerUndo(e){
 const s=UB.s, btn=e&&e.currentTarget; if(!s||UB.undoing)return; UB.undoing=true; if(btn){btn.disabled=true; btn.setAttribute('aria-busy','true')}   // one click, one POST
 const keep=s.kind==='keep', want=new Set(s.paths); let r;
 try{r=await (await fetch('api/'+(keep?'unignore':'restore'),{method:'POST',headers:{'X-Cleaner':'1','X-Mc-Undo':'1','Content-Type':'application/json'},body:JSON.stringify(keep?{lib:s.lib,paths:s.paths}:{paths:s.paths})})).json()}
 catch(err){UB.undoing=false; if(UB.s===s)bannerShow({...s,uerr:'That did not work: '+err.message}); return}
 UB.undoing=false; if(UB.s!==s)return;   // another action replaced the banner while this call ran
 const errs=r.errors||[], done=Number(r.done)||0; if(!done)return bannerShow({...s,uerr:errs[0]||'Nothing was put back'});
 if(keep)bannerShow({kind:'put',was:'keep',files:done,note:errs[0]||''});   // unignore errors carry no paths ("3 not found"): the count is the server's done
 else{const bad=failedOf(want,errs), left=s.paths.filter(p=>bad.has(p)), ok=s.paths.length-left.length; mutate(f=>!(f.junked&&want.has(f.path)&&!bad.has(f.path)));
  if(!left.length)bannerShow({kind:'put',was:'move',files:ok,note:errs[0]||''});
  else{const rest=new Set(left), j=files.filter(f=>f.junked&&rest.has(f.path)); bannerShow({...s,paths:left,files:left.length,asked:left.length,size:total(j),titles:new Set(j.map(f=>f.group)).size,uerr:'Put back '+ok+' of '+s.paths.length+' files. '+errs[0]})}}
 render(); load(true)}
function renderBanner(){
 const el=$('banner'); if(!LIBS.includes(tab)){el.replaceChildren(); UB.shown=''; return}
 if(!ubHooked)ubHook();   // first paint: boot.js has run KNAS.patchFetch by now
 if(!ubChecked&&prefs){ubChecked=true; if(!UB.s&&!UB.busy){UB.s=ubLoad(); ubSave()}}   // first paint after the first load: bring back the banner of this tab session
 const s=UB.s, busy=UB.busy, days=prefs?prefs.purgeDays:0, key=JSON.stringify([busy,s,days]);
 if(key===UB.shown&&el.firstChild)return; UB.shown=key;   // unchanged: keep the nodes (a ticking user, a drawer or a search must not redraw it)
 if(!busy&&!s){el.replaceChildren(); return}
 const had=el.contains(document.activeElement), btn=(cls,text,fn,icon)=>{const b=h('button',{className:'btn'+cls,onclick:fn}); if(icon)b.innerHTML=usvg(icon); b.append(text); return b};
 let title, text='', cls='ok', icon=gsvg('check'), acts=[];
 if(busy){title=busy; cls='info'; icon=usvg('busy')}
 else if(s.kind==='put'){title='Put back '+nf(s.files,'file'); text=s.was==='keep'?'They show up in the lists again.':'The files are back in their folders.'}
 else{
  const F=s.files, part=s.asked>F;
  if(s.kind==='keep'){title=part?'Kept '+F+' of '+s.asked+' files: they will not show up again':'Kept '+nf(F,'file')+': they will not show up again'; text='Undo makes them show up in the lists again.'; if(part&&s.err)text+=' '+s.err}
  else{title=part?'Moved '+F+' of '+s.asked+' files. '+(s.asked-F)+' could not be moved: '+s.err:'Moved '+nf(F,'file')+' ('+sz(s.size)+') from '+nf(s.titles,'title')+' to Junk';
   text='Nothing is deleted. '+(days>0?'Junk deletes it for good after '+nf(days,'day')+'.':'Junk keeps it until you delete it.')+' Undo puts every file back where it was.'}
  if(part||s.uerr){cls='warn'; icon=usvg('warn')}
  acts.push(btn(' primary','Undo',bannerUndo,'undo')); if(s.kind==='move')acts.push(btn('','View Junk',()=>go('junk')))}
 const x=h('button',{className:'ibtn',ariaLabel:'Close this message',title:'Close',onclick:bannerDrop}); x.innerHTML=svg('x'); if(!busy)acts.push(x);
 const bt=h('div',{className:'bt'},h('b',{textContent:title}),...(text?[h('span',{textContent:text})]:[]),...(s&&s.note?[h('span',{textContent:s.note})]:[]),...(s&&s.uerr?[h('span',{className:'berr',textContent:s.uerr})]:[])), bi=h('span',{className:'bi'}); bi.innerHTML=icon;
 el.replaceChildren(h('section',{className:'banner '+cls},bi,bt,...(acts.length?[h('div',{className:'acts'},...acts)]:[])));
 if(had)x.focus()}   // the Undo button just pressed is gone: keep the keyboard user in the banner
