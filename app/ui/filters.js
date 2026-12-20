/* filters.js: what is in view (tab, category, search) and the category chips. */
const inTab=()=>files.filter(f=>tab==='junk'?f.junked:(!f.junked&&f.lib===tab));
const shown=()=>inTab().filter(f=>(!cat||f.cat===cat)&&(f.group+' '+f.name).toLowerCase().includes(q));
const groupsOf=list=>list.reduce((m,f)=>m.set(f.group,[...(m.get(f.group)||[]),f]),new Map());
const viewGroups=()=>[...groupsOf(shown())].sort();   // the titles in view, in on-screen order: [[name, files], ...]
function renderFilters(){
 const all=inTab(); $('filters').replaceChildren(); if(tab==='junk')return;
 Object.entries(CATS).forEach(([k,[label,ok]])=>{const n=all.filter(f=>f.cat===k).length; if(!n)return;
  const b=h('button',{className:'filter'+(cat===k?' on':''),title:ok?'Ticked for you':'Never ticked for you',ariaPressed:cat===k,onclick:()=>{cat=cat===k?null:k;render()}});
  b.innerHTML='<i class="dot'+(ok?'':' check')+'"></i>'+label+' <b>'+n+'</b>'; $('filters').append(b)});
}
