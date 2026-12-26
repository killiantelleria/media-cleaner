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
let bu=null;   // the bar's nodes are kept between renders and only updated, so keyboard focus stays on a button that was pressed
const picks=()=>inTab().filter(f=>picked.has(f.id));
const hiddenOf=s=>{const on=new Set(viewGroups().flatMap(g=>g[1]).map(f=>f.id)); return s.filter(f=>!on.has(f.id))};   // picked files the search or the Show filter hides, also inside a title that stays on screen: a pick the user cannot see
function buildBar(bar,jk){
 const btn=(cls,text,fn,title)=>h('button',{className:'btn'+cls,textContent:text,title:title||'',onclick:fn});
 const clear=h('button',{className:'ibtn',ariaLabel:'Clear selection',title:'Clear selection',onclick:()=>{SEL.reset(); repaint()}}); clear.innerHTML=sico('<path d="M6 6l12 12M18 6 6 18"/>');
 const b={jk,sum:h('b'),det:h('span'),selAll:h('button',{className:'linkbtn',onclick:()=>{SEL.selectAllSafe(); repaint()}}),clear,row2:h('div',{className:'row2'})}; b.row1=h('div',{className:'row1'},h('div',{className:'sum'},b.sum,b.det),b.selAll,clear);
 if(jk){b.del=btn(' danger','',()=>askDelete(),'Deletes everything in Junk, not only the titles you ticked'); b.delsel=btn(' delsel','',()=>askDelete(picks())); b.main=btn(' primary','',()=>askRestore(picks())); b.row2.append(b.del,h('span',{className:'sep'}),b.delsel,b.main)}
 else{b.keep=btn('','Keep',()=>askKeep(picks()),'These files will stop appearing in the lists'); b.main=btn(' primary','',()=>askClean(picks())); b.row2.append(b.keep,b.main)}
 bar.replaceChildren(b.row1,h('span',{className:'sep'}),b.row2); return b}
function renderBar(){   // the sticky bar: hidden when nothing is picked; library, and Junk variant
 const bar=$('bar'), s=picks(), jk=tab==='junk'; bar.className='bar sel'+(jk?' jk':'');
 if(!s.length){bar.style.display='none'; return}
 bar.style.display=''; if(!bu||bu.jk!==jk||bar.firstChild!==bu.row1)bu=buildBar(bar,jk);
 const risky=s.filter(f=>!safeHere(f)).length, ok=viewGroups().filter(([,l])=>SEL.stateOf(l)!=='review'), all=ok.length>0&&ok.every(([,l])=>SEL.stateOf(l)==='ticked'), F=nf(s.length,'file'), hid=hiddenOf(s).length;
 bu.sum.textContent=new Set(s.map(f=>f.group)).size+' selected'; bu.det.textContent=F+' · '+sz(total(s))+(jk?'':risky?', including '+risky+' you chose':' safe junk')+(hid?', '+nf(hid,'file')+' hidden by your search or filter':'');
 bu.selAll.textContent=all?'All '+ok.length+' selected':'Select all '+ok.length; bu.selAll.classList.toggle('done',all); bu.selAll.disabled=!ok.length;
 bu.main.textContent=jk?'Restore '+F:'Move '+F+' to Junk'; if(jk){bu.del.textContent='Delete all junk ('+nf(inTab().length,'file')+')...'; bu.delsel.textContent='Delete '+F+' for good...'}   // Delete acts on ALL of Junk, so it shows the whole-Junk count
 bar.querySelectorAll('button').forEach(x=>{x.disabled=x===bu.selAll?!ok.length:false})   // send() disables the bar while it works
}
