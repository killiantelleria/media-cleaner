/* actions.js: the calls that change files: move to Junk, restore, delete, keep (ignore), join. Move and Keep report through the banner (banner.js). */
function askClean(s){
 const videos=s.filter(f=>f.cat==='dup'||f.cat==='extra').length;
 const dk=f=>f.group+'|'+(f.dupkey||''); const tk=new Map(), al=new Map(); s.filter(f=>f.cat==='dup').forEach(f=>tk.set(dk(f),(tk.get(dk(f))||0)+1)); files.filter(f=>!f.junked&&f.lib===tab&&f.cat==='dup').forEach(f=>al.set(dk(f),(al.get(dk(f))||0)+1)); const lost=[...tk].filter(([k,n])=>n===al.get(k)).length;
 modal('Move '+s.length+' files to Junk?',sz(total(s))+' in total'+(videos?', including '+videos+' videos you ticked yourself':'')+'. Nothing is deleted and you can restore them.'+(lost?' WARNING: in '+lost+' title(s) you ticked every duplicate copy, so no copy would remain.':''),'Move to Junk','primary',()=>{
  closeDrawer(); send('quarantine',{lib:tab,paths:[...new Set(s.map(f=>f.path))]},'moved to Junk')});
}
function askDelete(){const all=inTab(); modal('Delete '+all.length+' files for good?','This deletes everything in Junk ('+nf(all.length,'file')+'), not only the titles you ticked. This frees '+sz(total(all))+' and cannot be undone.','Delete','danger',()=>{send('delete',{},'deleted')},'DELETE')}
async function send(what,body,verb){   // Move to Junk reports through the banner (busy line, then the Undo banner); the other calls through the toast
 const paths=new Set(body.paths||[]), mv=what==='quarantine'; mv?bannerBusy('Moving '+nf(paths.size,'file')+' to Junk...'):toast(what==='restore'?'Restoring...':'Working...',null,true);
 $('bar').querySelectorAll('button').forEach(b=>b.disabled=true);
 let r; try{r=await (await fetch('api/'+what,{method:'POST',headers:{'X-Cleaner':'1','Content-Type':'application/json'},body:JSON.stringify(body)})).json()}catch(e){if(mv)bannerBusy(null); toast('That did not work: '+e.message); render(); return}
 const errs=r.errors||[], failed=new Set(errs.map(e=>e.split(': ')[0])), moved=files.filter(f=>!f.junked&&paths.has(f.path)&&!failed.has(f.path)), ok=[...paths].filter(p=>!failed.has(p));
 if(what==='quarantine')files.forEach(f=>{if(!f.junked&&paths.has(f.path)&&!failed.has(f.path)){SEL.remove([f.id]); f.junked=true; f.id='junk:'+f.path}});
 else if(what==='restore')mutate(f=>!(f.junked&&paths.has(f.path)&&!failed.has(f.path)));
 else if(what==='delete')mutate(f=>!f.junked);
 SEL.reset(); if(tab==='tv'||tab==='movies')pickSafe();
 if(!mv)toast(errs.length?r.done+' '+verb+'. '+errs[0]:r.done+' files '+verb);
 else if(ok.length)bannerShow({kind:'move',lib:tab,paths:ok,files:ok.length,asked:paths.size,size:total(moved),titles:new Set(moved.map(f=>f.group)).size,err:errs[0]||''});
 else{bannerBusy(null); toast('Nothing was moved. '+(errs[0]||''))}
 render(); load(true)}  // the page already shows the result; the full scan only confirms it in the background
async function ignoreFiles(items){
  const paths=[...new Set(items.map(f=>f.path))], lib=items[0].lib||tab; closeDrawer();
  await fetch('api/ignore',{method:'POST',headers:{'X-Cleaner':'1','Content-Type':'application/json'},body:JSON.stringify({lib,paths})});
  const gone=new Set(paths); mutate(f=>!(!f.junked&&gone.has(f.path))); SEL.reset(); bannerShow({kind:'keep',lib,paths,files:paths.length,asked:paths.length}); render(); load(true)}
async function joinParts(items){
  const r=await (await fetch('api/join',{method:'POST',headers:{'X-Cleaner':'1','Content-Type':'application/json'},body:JSON.stringify({lib:items[0].lib||tab,paths:items.map(f=>f.path)})})).json();
  if(r.errors.length){toast(r.errors[0]);return}
  const tick=async()=>{const js=await (await fetch('api/jobs')).json(); const j=js[js.length-1];
    if(j.status==='running'){toast('Joining... '+j.progress+'%'); setTimeout(tick,3000)} else {toast(j.msg); load()}}; tick()}
