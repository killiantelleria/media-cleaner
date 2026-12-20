/* drawer.js: the side panel of one title. */
function dupRows(sect,items){
  const byKey=new Map(); items.forEach(f=>{const k=f.dupkey||'same film'; if(!byKey.has(k))byKey.set(k,[]); byKey.get(k).push(f)});
  const how=prefs?[(prefs.dupGood.length?prefs.dupGood.map(r=>r+'p').join('/')+' first':'highest resolution'),prefs.dupSource?'better source':'',prefs.dupHevc?'HEVC':'',prefs.dupSize==='smaller'?'smaller file':'larger file'].filter(Boolean).join(', '):'';
  sect.append(h('div',{className:'hint'},h('button',{className:'btn',textContent:'Suggest what to remove, for every pair',onclick:()=>{SEL.add(items.filter(f=>!f.best).map(f=>f.id)); render()}}),h('small',{textContent:'  keeps the copy that '+how+'. Change this in Settings.'})));
  [...byKey].sort((a,b)=>a[0].localeCompare(b[0],undefined,{numeric:true})).forEach(([key,l])=>{
    l.sort((a,b)=>(b.best-a.best)||(b.size-a.size));
    sect.append(h('div',{className:'hint'},h('b',{textContent:key+' - '+l.length+' copies  '}),h('button',{className:'btn',textContent:'suggest',onclick:()=>{SEL.add(l.filter(f=>!f.best).map(f=>f.id)); render()}}),' ',h('button',{className:'btn',textContent:'Keep all '+l.length+', never show again',title:'For alternative endings, director cuts and the like: these copies stop appearing in the lists',onclick:()=>ignoreFiles(l)})));
    l.forEach(f=>{const c=check([f],'Tick '+f.name); sect.append(h('label',{className:'row'+(picked.has(f.id)?' sel':'')},c,h('span',{textContent:f.name}),h('small',{textContent:(f.best?'suggested to keep, ':'')+sz(f.size)})))})})}
function renderDrawer(){
 const d=$('drawer'); const list=shown().filter(f=>f.group===openGroup);
 if(!openGroup||!list.length){d.classList.remove('show');$('scrim').classList.remove('show');openGroup=null;return}
 const scroll=d.querySelector('.body')?.scrollTop||0;
 d.style.setProperty('--h',hue(openGroup));
 const close=h('button',{className:'close',ariaLabel:'Close',onclick:closeDrawer}); close.innerHTML=svg('x');
 const body=h('div',{className:'body'});
 Object.entries(CATS).forEach(([k,[label,ok]])=>{const items=list.filter(f=>f.cat===k); if(!items.length)return;
  const sect=h('section',{className:'sect'},h('h3',{},h('label',{className:'hit'},check(items,'Tick all '+label)),label,h('small',{textContent:items.length+', '+sz(total(items))})));
  if(k==='dup')dupRows(sect,items); else items.sort((a,b)=>b.size-a.size).forEach(f=>{const c=check([f],'Tick '+f.name); const row=h('label',{className:'row'+(picked.has(f.id)?' sel':'')},c,h('span',{textContent:f.name}),h('small',{textContent:sz(f.size)})); sect.append(row)});
  if(k==='dup')sect.append(h('p',{className:'hint',textContent:'Tick the copy you want to remove, or use "Keep all, never show again" when each copy is wanted (alternative ending, director cut). You can undo it from the message that appears.'}));
  if(k==='parts'){const jb=h('button',{className:'btn primary',textContent:'Join these '+items.length+' parts into one file',disabled:readOnly,onclick:()=>joinParts(items)}); sect.append(h('div',{className:'hint'},jb),h('p',{className:'hint',textContent:'Joins without re-encoding, checks the length, then moves the parts to Junk. Takes a few minutes for a big film.'}))}
  else if(!ok&&k!=='dup')sect.append(h('p',{className:'hint',textContent:'Not ticked for you: you may want to keep these.'}));
  body.append(sect)});
 const n=list.filter(f=>picked.has(f.id)).length;
 d.replaceChildren(h('div',{className:'hero'},close,h('h2',{textContent:(artFor(list[0])||{}).title||openGroup}),h('p',{className:'sub',textContent:[(artFor(list[0])||{}).year,list.length+' files',sz(total(list))].filter(Boolean).join(', ')})),body,
  h('div',{className:'foot'},h('p',{textContent:n+' ticked here'}),h('button',{className:'btn',textContent:'Close',onclick:closeDrawer}),
   tab!=='junk'?h('button',{className:'btn',disabled:!n,textContent:'Keep '+n+' here',title:'Ignore: stop showing these',onclick:()=>ignoreFiles(list.filter(f=>picked.has(f.id)))}):'',
   h('button',{className:'btn primary',disabled:!n,textContent:tab==='junk'?'Restore '+n:'Clean '+n+(n===1?' file':' files')+' here',onclick:()=>{const mine=list.filter(f=>picked.has(f.id));
    if(tab==='junk'){closeDrawer();send('restore',{paths:mine.map(f=>f.path)},'restored')}else askClean(mine)}})));
 body.scrollTop=scroll; d.classList.add('show'); $('scrim').classList.add('show');
}
const openDrawer=name=>{openGroup=name;renderDrawer();$('drawer').querySelector('.close').focus()};
const closeDrawer=()=>{openGroup=null;$('drawer').classList.remove('show');$('scrim').classList.remove('show')};
