/* shell.js: the left menu and the page header. */
const navFade=()=>{const n=$('nav'); n.classList.toggle('more',n.scrollWidth>n.clientWidth+n.scrollLeft+2)};
addEventListener('resize',()=>navFade()); 
function renderNav(){
 const nav=$('nav'), sl=nav.scrollLeft; nav.innerHTML='';
 const item=(k,label,icon,count,badge)=>{const b=h('button',{className:'nav'+(tab===k?' on':''),onclick:()=>go(k)}); b.innerHTML=svg(icon)+'<span>'+label+'</span>'; if(count!=null)b.append(h('small',{className:badge?'badge':'',textContent:count})); $('nav').append(b)};
 [['tv','TV shows'],['movies','Movies'],['junk','Junk']].forEach(([k,t])=>item(k,t,k,files.filter(f=>k==='junk'?f.junked:(!f.junked&&f.lib===k)).length));
 item('organise','Organise','movies');
 if(seerrInfo.set)item('requests','Requests','req',seerrInfo.failed>0?seerrInfo.failed:null,true);
 item('settings','Settings','gear');
 $('nav').insertAdjacentHTML('beforeend','<div class="disk">Media disk<div class="meter"><i style="width:'+Math.round(100*disk.used/disk.total)+'%"></i></div>'+Math.round(100*disk.used/disk.total)+' % used · '+((disk.total-disk.used)/1e12).toFixed(1)+' TB free</div>');
 nav.scrollLeft=sl; const on=nav.querySelector('.nav.on');   // keep the strip where it was, but bring the active item into view
 if(on&&(on.offsetLeft<nav.scrollLeft||on.offsetLeft+on.offsetWidth>nav.scrollLeft+nav.clientWidth))nav.scrollLeft=on.offsetLeft-(nav.clientWidth-on.offsetWidth)/2;
 navFade()
}
// page header: extra buttons first, then Update Plex (only when Plex is set up, and only on the pages you open: TV shows, Movies, Junk, Organise), right next to the title
function actions(...extra){
 const px=h('button',{className:'btn',textContent:'Update Plex',title:'Ask Plex to rescan its libraries',disabled:readOnly,onclick:async()=>{px.disabled=true;
  try{const r=await api('plex-scan'); toast(r.errors.length?r.errors[0]:'Plex is rescanning'+(r.done?' '+r.done+' libraries':''))}catch(e){toast('That did not work: '+e.message)} px.disabled=readOnly}});
 $('hact').replaceChildren(...extra,...(plexSet&&[...LIBS,'organise'].includes(tab)?[px]:[]))}
function renderHead(){
 const all=inTab(); $('title').textContent={tv:'TV shows',movies:'Movies',junk:'Junk'}[tab]+(readOnly?' (preview, nothing can change)':'');
 $('sub').textContent=tab==='junk'?(all.length?all.length+' files waiting, '+sz(total(all))+'. Restore them or delete them for good.':'Cleaned files wait here until you delete them.')
  :all.length+' files to review in '+groupsOf(all).size+' titles, '+sz(total(all.filter(safe)))+' of safe junk already ticked.';
 actions()}
