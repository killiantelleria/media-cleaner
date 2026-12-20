/* select.js: the selection. SEL is the only writer of picked; a card's state is derived from picked, never stored (spec 4.1). */
const picked=new Set();
const safe=f=>!!CATS[f.cat]&&CATS[f.cat][1]===1;
const pickSafe=()=>{};   // nothing is pre-ticked (owner decision, MCUX3-3): core.js and actions.js still call it after SEL.reset()
function check(list,label){const c=h('input',{type:'checkbox',ariaLabel:label}); const n=list.filter(f=>picked.has(f.id)).length; c.checked=n===list.length&&n>0; c.indeterminate=n>0&&n<list.length;
 c.onclick=e=>e.stopPropagation(); c.onchange=()=>{list.forEach(f=>c.checked?picked.add(f.id):picked.delete(f.id)); render()}; return c}
const safeHere=f=>tab==='junk'||safe(f);   // on Junk every file counts as safe
const SEL={add(ids){ids.forEach(i=>picked.add(i))}, remove(ids){ids.forEach(i=>picked.delete(i))}, reset(){picked.clear()},
 stateOf(list){const s=list.filter(safeHere), n=list.filter(f=>picked.has(f.id)).length; return !s.length?'review':!n?'none':n===s.length&&s.every(f=>picked.has(f.id))?'ticked':'mixed'},
 toggleTitle(list){const st=SEL.stateOf(list); if(st==='none')SEL.add(list.filter(safeHere).map(f=>f.id)); else if(st!=='review')SEL.remove(list.map(f=>f.id)); return SEL.stateOf(list)},
 selectAllSafe(groups=viewGroups()){groups.forEach(([,list])=>SEL.add(list.filter(safeHere).map(f=>f.id)))}};
const sico=d=>'<svg viewBox="0 0 24 24" aria-hidden="true">'+d+'</svg>';
function renderBar(){   // the sticky bar: hidden when nothing is picked; library, and Junk variant
 const bar=$('bar'), s=inTab().filter(f=>picked.has(f.id)); bar.className='bar sel'; bar.replaceChildren();
 if(!s.length){bar.style.display='none'; return}
 bar.style.display='';
 const risky=s.filter(f=>!safeHere(f)).length, ok=viewGroups().filter(([,l])=>SEL.stateOf(l)!=='review'), all=ok.length>0&&ok.every(([,l])=>SEL.stateOf(l)==='ticked'), F=nf(s.length,'file');
 const sum=h('div',{className:'sum'},h('b',{textContent:new Set(s.map(f=>f.group)).size+' selected'}),h('span',{textContent:F+' · '+sz(total(s))+(tab==='junk'?'':risky?', including '+risky+' you chose':' safe junk')}));
 const clear=h('button',{className:'ibtn',ariaLabel:'Clear selection',title:'Clear selection',onclick:()=>{SEL.reset(); repaint()}}); clear.innerHTML=sico('<path d="M6 6l12 12M18 6 6 18"/>');
 const selAll=h('button',{className:'linkbtn'+(all?' done':''),textContent:all?'All '+ok.length+' selected':'Select all '+ok.length,disabled:!ok.length,onclick:()=>{SEL.selectAllSafe(); repaint()}});
 const row2=h('div',{className:'row2'}); const btn=(cls,text,fn,title)=>h('button',{className:'btn'+cls,textContent:text,title:title||'',onclick:fn});
 if(tab==='junk')row2.append(btn(' danger','Delete for good...',askDelete),btn(' primary','Restore '+F,()=>send('restore',{paths:s.map(f=>f.path)},'restored')));
 else row2.append(btn('','Keep',()=>ignoreFiles(s),'These files will stop appearing in the lists'),btn(' primary','Move '+F+' to Junk',()=>askClean(s)));
 bar.append(h('div',{className:'row1'},sum,selAll,clear),h('span',{className:'sep'}),row2);
}
