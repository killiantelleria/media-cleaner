/* actions.js: the calls that change files: move to Junk, restore, delete, keep (ignore), join. Move and Keep report through the banner (banner.js). */
const HIDDEN=' hidden by your search or filter';   // picks the user cannot see are named in every dialog (never act silently on them)
function askClean(s){
 const videos=s.filter(f=>f.cat==='dup'||f.cat==='extra').length, hid=hiddenOf(s).length, lib=tab;   // lib: the page the dialog opened on, not the one that is live when OK is clicked
 const dk=f=>f.group+'|'+(f.dupkey||''); const tk=new Map(), al=new Map(); s.filter(f=>f.cat==='dup').forEach(f=>tk.set(dk(f),(tk.get(dk(f))||0)+1)); files.filter(f=>!f.junked&&f.lib===tab&&f.cat==='dup').forEach(f=>al.set(dk(f),(al.get(dk(f))||0)+1)); const lost=[...tk].filter(([k,n])=>n===al.get(k)).length;
 const inc=[hid?nf(hid,'file')+HIDDEN:'',videos?nf(videos,'video')+' you ticked yourself':''].filter(Boolean);
 modal('Move '+nf(s.length,'file')+' to Junk?',sz(total(s))+' in total'+(inc.length?', including '+inc.join(', and '):'')+'. Nothing is deleted and you can restore them.'+(lost?' WARNING: in '+lost+' title(s) you ticked every duplicate copy, so no copy would remain.':''),'Move to Junk','primary',()=>{
  closeDrawer(); send('quarantine',{lib,paths:[...new Set(s.map(f=>f.path))]},'moved to Junk')});
}
function askKeep(s){   // Keep acts at once, unless some of the picks are hidden: then it says so first
 const hid=hiddenOf(s).length; if(!hid)return ignoreFiles(s);
 modal('Keep '+nf(s.length,'file')+'?','They will stop showing up in the lists, including '+nf(hid,'file')+HIDDEN+'. Undo is offered right after.','Keep','primary',()=>ignoreFiles(s))}
function askRestore(s){
 const hid=hiddenOf(s).length; if(!hid)return send('restore',{paths:s.map(f=>f.path)},'restored');
 modal('Restore '+nf(s.length,'file')+'?',sz(total(s))+' goes back to the library folders, including '+nf(hid,'file')+HIDDEN+'.','Restore','primary',()=>send('restore',{paths:s.map(f=>f.path)},'restored'))}
function askDelete(s){const l=s||inTab(), F=nf(l.length,'file'), hid=s?hiddenOf(s).length:0;   // s: the chosen files; without it, everything in Junk
 modal('Delete '+F+' for good?',(s?'This deletes '+F+(hid?', including '+nf(hid,'file')+HIDDEN:'')+'.':'This deletes everything in Junk ('+F+'), not only the titles you ticked.')+' This frees '+sz(total(l))+' and cannot be undone.','Delete','danger',()=>{closeDrawer(); send('delete',s?{paths:l.map(f=>f.path)}:{},'deleted')},'DELETE')}
const failedOf=(paths,errs)=>new Set([...paths].filter(p=>errs.some(e=>e.startsWith(p+': '))));   // a path with ': ' in it still matches: by prefix, never by splitting the message
async function send(what,body,verb){   // Move to Junk reports through the banner (busy line, then the Undo banner); the other calls through the toast
 const paths=new Set(body.paths||[]), mv=what==='quarantine', lib=tab, before=new Set(files.filter(f=>f.junked).map(f=>f.path));   // before: what was already in Junk
 bannerDrop(); const bid=mv?bannerBusy('Moving '+nf(paths.size,'file')+' to Junk...'):0; if(!mv)toast(what==='restore'?'Restoring...':'Working...',null,true);
 $('bar').querySelectorAll('button').forEach(b=>b.disabled=true);
 let r, tok; try{const q=fetch('api/'+what,{method:'POST',headers:{'X-Cleaner':'1','X-Mc-Own':'1','Content-Type':'application/json'},body:JSON.stringify(body)}); tok=UB.tok; r=await (await q).json()}catch(e){bannerIdle(bid); toast('That did not work: '+e.message); render(); return}
 const errs=r.errors||[], msg=errs[0]||r.error||'', done=Number(r.done)||0, failed=failedOf(paths,errs);   // tok (above): taken when the request left, after the fetch hook dropped the banner for it: a newer action changes it, so an older reply cannot overwrite a newer banner
 if(mv&&!done){bannerIdle(bid); toast(msg||'Nothing was moved'); render(); return}   // the server moved nothing: no banner, nothing marked as junked
 const known=!mv||done===paths.size-failed.size;   // else the failed paths are unknown (errors are capped at 20, some carry no path): the server's Junk list decides below
 const moved=files.filter(f=>!f.junked&&paths.has(f.path)&&!failed.has(f.path)), ok=[...paths].filter(p=>!failed.has(p));
 if(mv&&known)files.forEach(f=>{if(!f.junked&&paths.has(f.path)&&!failed.has(f.path)){SEL.remove([f.id]); f.junked=true; f.id='junk:'+f.path}});
 else if(what==='restore')mutate(f=>!(f.junked&&paths.has(f.path)&&!failed.has(f.path)));
 else if(what==='delete')mutate(f=>!(f.junked&&(!body.paths||paths.has(f.path))&&!failed.has(f.path)));
 SEL.reset(); if(tab==='tv'||tab==='movies')pickSafe();
 if(!mv)toast(msg?r.done+' '+verb+'. '+msg:nf(Number(r.done)||0,'file')+' '+verb);
 else if(known){if(UB.tok===tok)bannerShow({kind:'move',lib,paths:ok,files:done,asked:paths.size,size:total(moved),titles:new Set(moved.map(f=>f.group)).size,err:msg}); else bannerIdle(bid)}
 render(); let fresh=true; try{await load(true)}catch(e){fresh=false}   // the page already shows the result; the full scan only confirms it in the background
 if(mv&&!known){
  if(UB.tok!==tok){bannerIdle(bid); return}   // another action came in while the refresh ran: its banner stays
  if(!fresh){bannerIdle(bid); toast(done+' moved to Junk, but the page could not refresh. Reload it to see the result.'); return}
  const now=files.filter(f=>f.junked&&paths.has(f.path)&&!before.has(f.path));   // the Undo covers what is now in Junk and was not before
  if(now.length)bannerShow({kind:'move',lib,paths:now.map(f=>f.path),files:done,asked:paths.size,size:total(now),titles:new Set(now.map(f=>f.group)).size,err:msg});
  else{bannerIdle(bid); toast(done+' moved to Junk. '+msg)}}}
async function ignoreFiles(items){
  const paths=[...new Set(items.map(f=>f.path))], lib=items[0].lib||tab, before=new Set(ignoredList.map(i=>i.path)); closeDrawer(); bannerDrop(); let r;   // before: what was already ignored
  let tok; try{const q=fetch('api/ignore',{method:'POST',headers:{'X-Cleaner':'1','X-Mc-Own':'1','Content-Type':'application/json'},body:JSON.stringify({lib,paths})}); tok=UB.tok; const res=await q; if(!res.ok)throw new Error('the server answered '+res.status); r=await res.json()}
  catch(e){toast('That did not work: '+e.message); return}
  const errs=r.errors||[], msg=errs[0]||r.error||'', done=Number(r.done)||0; if(!done){toast(msg||'Nothing was kept'); return}   // nothing kept: no banner, the lists stay as they are
  const gone=new Set(paths); mutate(f=>!(!f.junked&&gone.has(f.path))); SEL.reset();
  if(done===paths.length){if(UB.tok===tok)bannerShow({kind:'keep',lib,paths,files:done,asked:paths.length,err:msg}); render(); load(true).catch(()=>{}); return}
  render(); let fresh=true; try{await load(true)}catch(e){fresh=false}   // some were not kept (or were already kept): the server's list says which ones this Keep ignored
  if(UB.tok!==tok)return;
  const now=paths.filter(p=>ignoredList.some(i=>i.path===p)&&!before.has(p));
  if(!fresh||!now.length){toast(done+' kept. '+msg+(fresh?'':' The page could not refresh.')); return}
  bannerShow({kind:'keep',lib,paths:now,files:done,asked:paths.length,err:msg})}
async function joinParts(items){
  bannerDrop();
  const r=await (await fetch('api/join',{method:'POST',headers:{'X-Cleaner':'1','Content-Type':'application/json'},body:JSON.stringify({lib:items[0].lib||tab,paths:items.map(f=>f.path)})})).json();
  if(r.errors.length){toast(r.errors[0]);return}
  const tick=async()=>{const js=await (await fetch('api/jobs')).json(); const j=js[js.length-1];
    if(j.status==='running'){toast('Joining... '+j.progress+'%'); setTimeout(tick,3000)} else {toast(j.msg); load()}}; tick()}
