/* organise.js: the Organise page (one folder per film). */
let splitPlan=null, splitSel=new Set();
async function renderOrganise(){
  $('title').textContent='Organise movies'+(readOnly?' (preview, nothing can change)':''); $('filters').replaceChildren(); $('bar').style.display='none'; actions();
  $('sub').textContent='Give each film its own folder (Title (Year)), the way Radarr and Plex expect. You see the plan first, and the last move can be undone.';
  if(!splitPlan){$('content').innerHTML='<div class="empty"><b>Looking for collection folders</b>This takes a few seconds.</div>';
    const d=await (await fetch('api/split')).json(); splitPlan=d; splitSel=new Set(d.items.filter(i=>!i.blocked).map(i=>i.id))}
  const p=h('div',{className:'panel'}); const items=splitPlan.items;
  if(splitPlan.undo)p.append(h('div',{className:'opt'},h('div',{},h('b',{textContent:'Last move: '+splitPlan.undo.when}),h('small',{textContent:splitPlan.undo.count+' files moved. Undo puts them all back where they were.'})),
    h('button',{className:'btn',textContent:'Undo the last move',disabled:readOnly,onclick:async()=>{const r=await (await fetch('api/split-undo',{method:'POST',headers:{'X-Cleaner':'1','Content-Type':'application/json'},body:'{}'})).json(); splitPlan=null; await load(); toast(r.errors.length?r.errors[0]:r.done+' files put back'); go('organise')}})));
  if(!items.length){p.append(h('div',{className:'empty'},h('b',{textContent:'Every film already has its own folder'}),document.createTextNode('Nothing to organise.')))}
  else{
    const sel=items.filter(i=>splitSel.has(i.id));
    p.append(h('p',{className:'sub',textContent:items.length+' films in '+new Set(items.map(i=>i.collection)).size+' folders. Plex: watched marks are kept per file, so check them after (keep "Empty trash" off in Plex until you have).'}));
    const go2=h('button',{className:'btn primary',textContent:'Move '+sel.length+' films into their own folders',disabled:readOnly||!sel.length,onclick:async()=>{
      if(!confirm('Move '+sel.length+' films? Nothing is overwritten and you can undo it.'))return;
      const r=await (await fetch('api/split',{method:'POST',headers:{'X-Cleaner':'1','Content-Type':'application/json'},body:JSON.stringify({ids:sel.map(i=>i.id)})})).json();
      splitPlan=null; await load(); toast(r.errors.length?r.done+' moved. '+r.errors[0]:r.done+' films moved'); go('organise')}});
    p.append(h('div',{className:'inline'},go2,h('button',{className:'btn',textContent:'Untick all',onclick:()=>{splitSel.clear(); renderOrganise()}})));
    const groups=new Map(); items.forEach(i=>{if(!groups.has(i.collection))groups.set(i.collection,[]); groups.get(i.collection).push(i)});
    groups.forEach((list,name)=>{
      const all=h('input',{type:'checkbox',checked:list.every(i=>splitSel.has(i.id)||i.blocked),ariaLabel:'Tick all of '+name}); all.onchange=()=>{list.forEach(i=>{if(!i.blocked)all.checked?splitSel.add(i.id):splitSel.delete(i.id)}); renderOrganise()};
      p.append(h('h3',{},h('label',{className:'hit'},all),' '+name+' ',h('small',{textContent:list.length+' films'})));
      list.forEach(i=>{const c=h('input',{type:'checkbox',checked:splitSel.has(i.id),disabled:!!i.blocked,ariaLabel:i.film}); c.onchange=()=>{c.checked?splitSel.add(i.id):splitSel.delete(i.id); renderOrganise()};
        p.append(h('label',{className:'opt'},c,h('div',{},h('b',{textContent:i.film}),h('small',{textContent:i.files.map(f=>f.from.split('/').pop()).join('  +  ')+(i.blocked?'   BLOCKED: '+i.blocked:'')})),h('small',{textContent:sz(i.size)})))})})}
  $('content').replaceChildren(p)}
PAGES.organise={render(){$('bar').style.display='none'; return renderOrganise()}};
