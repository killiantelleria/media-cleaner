/* select.js: the selection. SEL is the only writer of picked; a card's state is derived from picked, never stored (spec 4.1). */
const picked=new Set();
const safe=f=>!!CATS[f.cat]&&CATS[f.cat][1]===1;
const pickSafe=()=>{picked.clear(); files.forEach(f=>{if(!f.junked&&f.lib===tab&&safe(f))picked.add(f.id)})};
function check(list,label){const c=h('input',{type:'checkbox',ariaLabel:label}); const n=list.filter(f=>picked.has(f.id)).length; c.checked=n===list.length&&n>0; c.indeterminate=n>0&&n<list.length;
 c.onclick=e=>e.stopPropagation(); c.onchange=()=>{list.forEach(f=>c.checked?picked.add(f.id):picked.delete(f.id)); render()}; return c}
const safeHere=f=>tab==='junk'||safe(f);   // on Junk every file counts as safe
const SEL={add(ids){ids.forEach(i=>picked.add(i))}, remove(ids){ids.forEach(i=>picked.delete(i))}, reset(){picked.clear()},
 stateOf(list){const s=list.filter(safeHere), n=list.filter(f=>picked.has(f.id)).length; return !s.length?'review':!n?'none':n===s.length&&s.every(f=>picked.has(f.id))?'ticked':'mixed'},
 toggleTitle(list){const st=SEL.stateOf(list); if(st==='none')SEL.add(list.filter(safeHere).map(f=>f.id)); else if(st!=='review')SEL.remove(list.map(f=>f.id)); return SEL.stateOf(list)},
 selectAllSafe(groups=viewGroups()){groups.forEach(([,list])=>SEL.add(list.filter(safeHere).map(f=>f.id)))}};
function renderBar(){
 const s=inTab().filter(f=>picked.has(f.id)); const bar=$('bar'); const p=h('p'); p.innerHTML='<b>'+s.length+'</b> ticked, '+sz(total(s));
 const every=shown(), allOn=every.length>0&&every.every(f=>picked.has(f.id));
 bar.replaceChildren(p,h('button',{className:'btn',textContent:allOn?'Untick all':(cat||q?'Tick these ':'Tick all ')+every.length,disabled:!every.length,onclick:()=>{if(allOn)picked.clear(); else every.forEach(f=>picked.add(f.id)); render()}}));
 if(tab!=='junk')bar.append(h('button',{className:'btn',textContent:'Keep (ignore) ticked',title:'These files will stop appearing in the lists',disabled:!s.length,onclick:()=>ignoreFiles(s)}));
 if(tab==='junk')bar.append(h('button',{className:'btn primary',textContent:'Restore ticked',disabled:!s.length,onclick:()=>{send('restore',{paths:s.map(f=>f.path)},'restored')}}),
  h('button',{className:'btn danger',textContent:'Delete for good',disabled:!inTab().length,onclick:askDelete}));
 else bar.append(h('button',{className:'btn primary',textContent:s.length?'Clean '+s.length+' files':'Clean',disabled:!s.length,onclick:()=>askClean(s)}));
}
