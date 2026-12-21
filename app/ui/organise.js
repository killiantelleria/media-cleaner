/* organise.js: the Organise page (one folder per film), MCUX3-9. Collection cards with the plan rows, a sticky move bar, Undo the last move.
   Same calls as 1.1.1: GET api/split, POST api/split {ids}, POST api/split-undo. The confirmation is the shared modal(). Movies only (Q4: no TV tab until TV Organise exists).
   Nothing is ticked for you: Organise moves real library files. A tick updates the page in place (orgSync), so keyboard focus stays where it was.
   One move or undo at a time (splitBusy): the controls lock while it runs and while the refreshed plan is on its way (splitPlan null). Any reply that is not a clean answer says so and stays up.
   After a move the page is refreshed once, silently (load(true) re-renders this page, which fetches the plan). Styles: organise.css under .org. */
let splitPlan=null, splitSel=new Set(), splitBusy='', OC=null, OBS=null;
const OI={folder:'<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',undo:'<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>',x:'<path d="M6 6l12 12M18 6 6 18"/>',warn:'<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0zM12 9v4M12 17h.01"/>'};
const oico=k=>'<svg viewBox="0 0 24 24" aria-hidden="true">'+OI[k]+'</svg>';
const obtn=(icon,text,props)=>{const b=h('button',props); b.innerHTML=oico(icon); b.append(h('span',{textContent:text})); return b};
const oplural=(n,one,many)=>n+' '+(n===1?one:many), PUTTING='Putting back...', UNSURE='Could not confirm the result. Reload Organise to see the current state.';
const oLocked=()=>!!splitBusy||!splitPlan;   // a move is running, or the plan on screen is the old one
async function fetchPlan(){const res=await fetch('api/split'), d=await res.json(); if(!res.ok||!d||!Array.isArray(d.items))throw new Error('not a plan'); splitPlan=d; splitSel=new Set()}
function orgSync(){   // paint the selection, the counts and the locks from splitSel, splitBusy and splitPlan
  if(!OC)return; const lock=oLocked(), n=splitSel.size, m=OC.movable.length;
  OC.rows.forEach(({i,c,lab})=>{c.checked=splitSel.has(i.id); c.disabled=!!i.blocked||lock; lab.classList.toggle('sel',c.checked)});
  OC.grps.forEach(({list,all})=>{const ok=list.filter(i=>!i.blocked), k=ok.filter(i=>splitSel.has(i.id)).length; all.checked=!!ok.length&&k===ok.length; all.indeterminate=k>0&&k<ok.length; all.disabled=!ok.length||lock});
  if(OC.undo){OC.undo.disabled=readOnly||lock; OC.unote.textContent=splitBusy===PUTTING?PUTTING:OC.unoteText}
  if(!OC.sum)return;
  OC.sum.replaceChildren(...(splitBusy?[h('b',{textContent:splitBusy})]:!m?[h('b',{textContent:'No film can be moved yet'}),h('span',{textContent:': see the reason on each'})]:[h('b',{textContent:n+' of '+oplural(m,'film','films')}),h('span',{textContent:' selected to move'})]));
  OC.go2.style.display=OC.clr.style.display=m?'':'none'; OC.pick.style.display=m?'':'none';   // nothing movable: no buttons that cannot do anything
  OC.pick.textContent=n===m?'All '+m+' selected':'Select all '+m; OC.pick.setAttribute('aria-disabled',lock||n===m); OC.clr.setAttribute('aria-disabled',lock||!n);   // aria-disabled, not disabled: a keyboard user keeps focus when the button goes inactive
  OC.go2.querySelector('span').textContent=n===1?'Move 1 film into its own folder':'Move '+n+' films into their own folders'; OC.go2.disabled=readOnly||!n||lock}
async function organiseRun(path,body,busy,verdict){   // POST one call; the busy lock is always released; a reply that is not a clean answer is reported as unconfirmed
  if(oLocked())return; let msg=UNSURE, stay=true, ok=false;
  try{splitBusy=busy; orgSync(); const res=await fetch('api/'+path,{method:'POST',headers:{'X-Cleaner':'1','Content-Type':'application/json'},body:JSON.stringify(body)}), r=await res.json();
    if(!res.ok||typeof r.done!=='number'||!Array.isArray(r.errors))throw new Error('unexpected reply'); [msg,stay]=verdict(r); ok=true}
  catch(e){msg=UNSURE; stay=true}
  finally{splitBusy=''}
  toast(msg,null,stay); if(!ok)return orgSync();
  splitPlan=null; orgSync();   // the plan on screen is old now: locked until the refreshed one is drawn
  try{await load(true)}catch(e){toast(msg+' The page could not refresh: Reload Organise to see the current state.',null,true)}}
const putBack=()=>{if(oLocked())return; const c=splitPlan.undo.count||0; organiseRun('split-undo',{},PUTTING,r=>{const f=Math.max(r.errors.length,c-r.done);
  return r.errors.length?[r.done+' put back, '+f+' not put back: '+r.errors[0],true]:[oplural(r.done,'file','files')+' put back',false]})};
async function renderOrganise(){
  $('title').textContent='Organise movies'+(readOnly?' (preview, nothing can change)':''); $('filters').replaceChildren(); $('bar').style.display='none'; actions();
  $('sub').textContent='Give each film its own folder (Title (Year)), the way Radarr and Plex expect. You see the plan first, and the last move can be undone.';
  if(!splitPlan){if(!$('content').querySelector('.org'))$('content').innerHTML='<div class="empty"><b>Looking for collection folders</b>This takes a few seconds.</div>'; else orgSync();   // after a move the old page stays (locked) until the new plan is in
    try{await fetchPlan()}catch(e){OC=null; return $('content').replaceChildren(h('div',{className:'empty'},h('b',{textContent:'The plan did not load'}),document.createTextNode('Open Organise again in a moment.')))}}
  if(tab!=='organise')return;   // the owner went to another page while the plan was coming
  const p=h('div',{className:'panel org'}), items=splitPlan.items; OC={rows:[],grps:[],movable:items.filter(i=>!i.blocked)};
  if(splitPlan.undo){OC.unoteText=oplural(splitPlan.undo.count,'file','files')+' moved. Undo puts them all back where they were.'; OC.unote=h('small',{textContent:OC.unoteText});
    OC.undo=obtn('undo','Undo the last move',{className:'btn',onclick:putBack}); p.append(h('div',{className:'onote'},h('div',{},h('b',{textContent:'Last move: '+splitPlan.undo.when}),OC.unote),OC.undo))}
  const left=Array.isArray(splitPlan.left)?splitPlan.left:[];   // films the last move left alone in a shared folder: the plan does not list them, the page must not say all is done
  if(!items.length&&left.length){p.append(h('div',{className:'empty'},h('b',{textContent:oplural(left.length,'film is','films are')+' still in a shared folder'}),document.createTextNode(left.slice(0,3).map(x=>x.film+' is the only film left in '+x.folder).join('. ')+(left.length>3?'. And '+(left.length-3)+' more':'')+'. There is nothing to split there: rename the folder to Title (Year) yourself.')))}
  else if(!items.length){p.append(h('div',{className:'empty'},h('b',{textContent:'Every film already has its own folder'}),document.createTextNode('Nothing to organise.')))}
  else{
    const nbk=items.filter(i=>i.blocked).length; if(nbk)p.append(h('p',{className:'sub oblk',role:'status',textContent:oplural(nbk,'film','films')+' cannot be moved yet (see the reason on each).'}));
    p.append(h('p',{className:'sub',textContent:oplural(items.length,'film','films')+' in '+oplural(new Set(items.map(i=>i.collection)).size,'folder','folders')+'. Plex: watched marks are kept per file, so check them after (keep "Empty trash" off in Plex until you have).'}));
    const groups=new Map(); items.forEach(i=>{if(!groups.has(i.collection))groups.set(i.collection,[]); groups.get(i.collection).push(i)});
    groups.forEach((list,name)=>{
      const all=h('input',{type:'checkbox',ariaLabel:'Tick all of '+name}), nb=list.filter(i=>i.blocked).length, card=h('section',{className:'ogrp'});
      all.onchange=()=>{if(oLocked())return orgSync(); list.forEach(i=>{if(!i.blocked)all.checked?splitSel.add(i.id):splitSel.delete(i.id)}); orgSync()};
      card.append(h('header',{},h('label',{className:'otick'},all),h('h3',{textContent:name}),h('small',{textContent:oplural(list.length,'film','films')+' · '+sz(total(list))}),
        ...(nb?[h('span',{className:'oflag'},nb+' blocked')]:[])));
      OC.grps.push({list,all});
      list.forEach(i=>{const c=h('input',{type:'checkbox',ariaLabel:i.film}); c.onchange=()=>{if(oLocked())return orgSync(); c.checked?splitSel.add(i.id):splitSel.delete(i.id); orgSync()};
        const lab=h('label',{className:'opt film'},c,h('div',{},h('b',{textContent:i.film}),h('small',{textContent:i.files.map(f=>f.from.split('/').pop()).join('  +  ')+'  →  '+i.film+'/'}),
          ...(i.blocked?[h('small',{className:'blk',textContent:'Blocked: '+i.blocked})]:[])),h('small',{className:'osz',textContent:sz(i.size)}));
        OC.rows.push({i,c,lab}); card.append(lab)});
      p.append(card)});
    const live=e=>e.currentTarget.getAttribute('aria-disabled')!=='true';
    OC.sum=h('div',{className:'osum',role:'status'}); OC.pick=h('button',{className:'btn',onclick:e=>{if(!live(e))return; OC.movable.forEach(i=>splitSel.add(i.id)); orgSync()}});
    OC.clr=h('button',{className:'btn oclr',ariaLabel:'Clear selection',title:'Clear selection',innerHTML:oico('x'),onclick:e=>{if(!live(e))return; splitSel.clear(); orgSync()}});
    OC.go2=obtn('folder','',{className:'btn primary',onclick:()=>{if(oLocked())return; const ids=items.filter(i=>splitSel.has(i.id)&&!i.blocked).map(i=>i.id), n=ids.length; if(!n)return; const w=oplural(n,'film','films');
      modal('Move '+w+'?','Each film gets its own folder, named Title (Year). Nothing is overwritten and you can undo it.','Move '+w,'primary',()=>organiseRun('split',{ids},'Moving '+w+'...',r=>
        r.errors.length?[r.done+' moved, '+Math.max(n-r.done,1)+' not moved: '+r.errors[0],true]:[oplural(r.done,'film','films')+' moved',false]))}});
    const bar=h('div',{className:'obar'},OC.sum,OC.pick,OC.clr,OC.go2); p.append(bar);
    if(OBS)OBS.disconnect(); OBS=new ResizeObserver(()=>document.documentElement.style.setProperty('--obarh',bar.offsetHeight+'px')); OBS.observe(bar)}   // the toast rides above the bar
  orgSync(); $('content').replaceChildren(p)}
PAGES.organise={render(){$('bar').style.display='none'; return renderOrganise()}};
