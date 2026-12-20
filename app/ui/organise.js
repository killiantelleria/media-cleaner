/* organise.js: the Organise page (one folder per film), MCUX3-9. Collection cards with the plan rows, a sticky move bar, Undo the last move.
   Same calls as 1.1.1: GET api/split, POST api/split {ids}, POST api/split-undo. The confirmation is the shared modal(). Movies only (Q4: no TV tab until TV Organise exists).
   A tick updates the page in place (sync), so keyboard focus stays on the box that was ticked. Styles: organise.css under .org. */
let splitPlan=null, splitSel=new Set();
const OI={folder:'<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',undo:'<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>',x:'<path d="M6 6l12 12M18 6 6 18"/>',warn:'<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0zM12 9v4M12 17h.01"/>'};
const oico=k=>'<svg viewBox="0 0 24 24" aria-hidden="true">'+OI[k]+'</svg>';
const obtn=(icon,text,props)=>{const b=h('button',props); b.innerHTML=oico(icon); b.append(h('span',{textContent:text})); return b};
const putBack=async b=>{b.disabled=true; const r=await api('split-undo'); splitPlan=null; await load(); toast(r.errors.length?r.errors[0]:r.done+' files put back'); go('organise')};
async function renderOrganise(){
  $('title').textContent='Organise movies'+(readOnly?' (preview, nothing can change)':''); $('filters').replaceChildren(); $('bar').style.display='none'; actions();
  $('sub').textContent='Give each film its own folder (Title (Year)), the way Radarr and Plex expect. You see the plan first, and the last move can be undone.';
  if(!splitPlan){$('content').innerHTML='<div class="empty"><b>Looking for collection folders</b>This takes a few seconds.</div>';
    try{const d=await (await fetch('api/split')).json(); splitPlan=d; splitSel=new Set(d.items.filter(i=>!i.blocked).map(i=>i.id))}
    catch(e){return $('content').replaceChildren(h('div',{className:'empty'},h('b',{textContent:'The plan did not load'}),document.createTextNode('Open Organise again in a moment.')))}}
  const p=h('div',{className:'panel org'}), items=splitPlan.items;
  if(splitPlan.undo)p.append(h('div',{className:'onote'},h('div',{},h('b',{textContent:'Last move: '+splitPlan.undo.when}),h('small',{textContent:splitPlan.undo.count+' files moved. Undo puts them all back where they were.'})),
    obtn('undo','Undo the last move',{className:'btn',disabled:readOnly,onclick:e=>putBack(e.currentTarget)})));
  if(!items.length){p.append(h('div',{className:'empty'},h('b',{textContent:'Every film already has its own folder'}),document.createTextNode('Nothing to organise.')))}
  else{
    const movable=items.filter(i=>!i.blocked), rows=[], grps=[];
    p.append(h('p',{className:'sub',textContent:items.length+' films in '+new Set(items.map(i=>i.collection)).size+' folders. Plex: watched marks are kept per file, so check them after (keep "Empty trash" off in Plex until you have).'}));
    const groups=new Map(); items.forEach(i=>{if(!groups.has(i.collection))groups.set(i.collection,[]); groups.get(i.collection).push(i)});
    groups.forEach((list,name)=>{
      const all=h('input',{type:'checkbox',ariaLabel:'Tick all of '+name}), nb=list.filter(i=>i.blocked).length, card=h('section',{className:'ogrp'});
      all.onchange=()=>{list.forEach(i=>{if(!i.blocked)all.checked?splitSel.add(i.id):splitSel.delete(i.id)}); sync()};
      card.append(h('header',{},h('label',{className:'otick'},all),h('h3',{textContent:name}),h('small',{textContent:list.length+' films · '+sz(total(list))}),
        ...(nb?[h('span',{className:'oflag'},nb+' blocked')]:[])));
      grps.push({list,all});
      list.forEach(i=>{const c=h('input',{type:'checkbox',ariaLabel:i.film,disabled:!!i.blocked}); c.onchange=()=>{c.checked?splitSel.add(i.id):splitSel.delete(i.id); sync()};
        const lab=h('label',{className:'opt film'},c,h('div',{},h('b',{textContent:i.film}),h('small',{textContent:i.files.map(f=>f.from.split('/').pop()).join('  +  ')+'  →  '+i.film+'/'}),
          ...(i.blocked?[h('small',{className:'blk',textContent:'Blocked: '+i.blocked})]:[])),h('small',{className:'osz',textContent:sz(i.size)}));
        rows.push({i,c,lab}); card.append(lab)});
      p.append(card)});
    const sum=h('div',{className:'osum'}), pick=h('button',{className:'btn'}), clr=h('button',{className:'btn oclr',ariaLabel:'Clear selection',title:'Clear selection',innerHTML:oico('x'),onclick:()=>{splitSel.clear(); sync()}}), go2=obtn('folder','',{className:'btn primary'});
    pick.onclick=()=>{movable.forEach(i=>splitSel.add(i.id)); sync()};
    go2.onclick=()=>{const ids=items.filter(i=>splitSel.has(i.id)).map(i=>i.id), n=ids.length;
      modal('Move '+n+' films?','Each film gets its own folder, named Title (Year). Nothing is overwritten and you can undo it.','Move '+n+' films','primary',async()=>{
        const r=await api('split',{ids}); splitPlan=null; await load(); toast(r.errors.length?r.done+' moved. '+r.errors[0]:r.done+' films moved'); go('organise')})};
    function sync(){const n=splitSel.size;
      rows.forEach(({i,c,lab})=>{c.checked=splitSel.has(i.id); lab.classList.toggle('sel',c.checked)});
      grps.forEach(({list,all})=>{const ok=list.filter(i=>!i.blocked), k=ok.filter(i=>splitSel.has(i.id)).length; all.checked=!!ok.length&&k===ok.length; all.indeterminate=k>0&&k<ok.length; all.disabled=!ok.length});
      sum.replaceChildren(h('b',{textContent:n+' of '+movable.length+' films'}),h('span',{textContent:' selected to move'}));
      pick.textContent=n===movable.length?'All '+movable.length+' selected':'Select all '+movable.length; pick.disabled=n===movable.length; clr.disabled=!n;
      go2.querySelector('span').textContent='Move '+n+' films into their own folders'; go2.disabled=readOnly||!n}
    p.append(h('div',{className:'obar'},sum,pick,clr,go2)); sync()}
  $('content').replaceChildren(p)}
PAGES.organise={render(){$('bar').style.display='none'; return renderOrganise()}};
