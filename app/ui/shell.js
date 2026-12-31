/* shell.js: the left menu (full, 72 px rail, phone off-canvas panel) and the page header. --menu-w on :root is the menu's width for the files that lay out beside it. */
const navFade=()=>{};   // 1.1.1 faded the end of the horizontal strip; boot.js still wires it, so it stays as a no-op
const MQ=matchMedia('(max-width:760px)'); let rail=false, menuOpen=false; try{rail=localStorage.getItem('mc-menu')==='rail'}catch(e){}
const MI={folder:'<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.7-.9L9.6 3.9A2 2 0 0 0 7.9 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/>',panel:'<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M9 3v18"/>',x:'<path d="M6 6l12 12M18 6 6 18"/>',
 trash:'<path d="M3 6h18M8 6V4h8v2m3 0-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6m5 5v6m4-6v6"/>',
 lang:'<path d="m5 8 6 6M4 14l6-6 2-3M2 5h12M7 2h1M22 22l-5-10-5 10M14 18h6"/>',
 dl:'<path d="M12 3v12m-5-5 5 5 5-5M4 21h16"/>',
 drive:'<path d="M22 12H2M5.5 5.1 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.5-6.9A2 2 0 0 0 16.8 4H7.2a2 2 0 0 0-1.7 1.1zM6 16h.01M10 16h.01"/>'};
const msvg=k=>'<svg viewBox="0 0 24 24" aria-hidden="true">'+MI[k]+'</svg>';
function menuW(){document.documentElement.style.setProperty('--menu-w',MQ.matches?'0px':rail?'72px':'248px'); $('app').classList.toggle('rail',rail&&!MQ.matches); $('nav').inert=MQ.matches}   // inert: the closed phone panel is off screen, out of the tab order and out of the reading order
function setMenu(open,back){menuOpen=open&&MQ.matches; $('app').classList.toggle('menu-open',menuOpen); $('nav').inert=MQ.matches&&!menuOpen; $('main').inert=menuOpen; menuOpen?$('main').setAttribute('aria-hidden','true'):$('main').removeAttribute('aria-hidden'); document.body.style.overflow=menuOpen?'hidden':''; $('menubtn').setAttribute('aria-expanded',menuOpen);
 if(menuOpen){const n=$('nav'); (n.querySelector('.nav.on')||$('menuclose')).focus()} else if(back&&MQ.matches)$('menubtn').focus()}   // no highlighted page: Close menu (the first button is the collapse control, hidden on a phone)
$('menubtn').onclick=()=>setMenu(!menuOpen); $('navscrim').onclick=()=>setMenu(false,true);
// The browser may blur a button the narrow layout hides BEFORE this change event, leaving focus on body. So remember the last focused menu
// button, and forget it only when it loses focus while still on screen (the user moved away).
let menuFocus=null; $('nav').addEventListener('focusin',e=>{menuFocus=e.target}); $('nav').addEventListener('focusout',e=>{if(e.target.getClientRects().length)menuFocus=null});
MQ.addEventListener('change',()=>{const a=document.activeElement, f=a===document.body?menuFocus:a; if(MQ.matches&&f&&f.dataset&&f.dataset.k==='collapse')$('menubtn').focus(); menuW(); setMenu(false)}); menuW();   // narrowing to a phone hides the collapse button: keep focus on the menu button
document.addEventListener('keydown',e=>{if(!menuOpen)return; if(e.key==='Escape'){e.stopImmediatePropagation(); e.preventDefault(); setMenu(false,true)}
 else if(e.key==='Tab'){const f=[...$('nav').querySelectorAll('button')].filter(b=>b.getClientRects().length), i=f.indexOf(document.activeElement); if(i<0||(e.shiftKey&&i===0)||(!e.shiftKey&&i===f.length-1)){e.preventDefault(); f[e.shiftKey?f.length-1:0].focus()}}},true);
function renderNav(){
 const nav=$('nav'), on=document.activeElement, fk=on&&nav.contains(on)?on.dataset.k:null; nav.replaceChildren();
 const btn=(k,label,cls,fn)=>{const b=h('button',{className:cls,title:label,onclick:fn}); b.dataset.k=k; b.setAttribute('aria-label',label); return b};
 const item=(k,label,icon,count,badge)=>{const b=btn(k,label,'nav'+(tab===k?' on':''),()=>{setMenu(false,true); go(k)}); if(tab===k)b.setAttribute('aria-current','page');
  if(count!=null)b.setAttribute('aria-label',label+', '+count+(badge?' failed':count===1?' file':' files')); b.innerHTML=(ICON[icon]?svg(icon):msvg(icon))+'<span>'+label+'</span>'; if(count!=null)b.append(h('small',{className:badge?'badge':'',textContent:count})); list.append(b)};
 const list=h('nav',{className:'mitems'}); list.setAttribute('aria-label','Pages');
 [['tv','TV shows'],['movies','Movies'],['junk','Junk']].forEach(([k,t])=>item(k,t,k,files.filter(f=>k==='junk'?f.junked:(!f.junked&&f.lib===k)).length));
 item('organise','Organise','folder'); item('languages','Languages','lang'); item('downloads','Downloads','dl'); item('remove','Remove','trash'); if(seerrInfo.set)item('requests','Requests','req',seerrInfo.failed>0?seerrInfo.failed:null,true); item('settings','Settings','gear');
 const head=h('div',{className:'sidehead'},h('img',{src:'logo.svg',alt:'',width:28,height:28}),h('span',{textContent:'Media Cleaner'})), x=btn('close','Close menu','mbtn',()=>setMenu(false,true)); x.id='menuclose'; x.innerHTML=msvg('x');
 // MC-UX-3.1: the collapse control is a small icon in the header (not a row under the pages, where it read as one more page). Name and tooltip follow the state.
 const col=btn('collapse',rail?'Expand menu':'Collapse menu','cbtn',()=>{rail=!rail; try{rail?localStorage.setItem('mc-menu','rail'):localStorage.removeItem('mc-menu')}catch(e){} paint(); menuW()}), paint=()=>{const t=rail?'Expand menu':'Collapse menu'; col.setAttribute('aria-label',t); col.title=t};
 paint(); col.innerHTML=msvg('panel'); head.append(col,x);
 const pct=disk.total?Math.round(100*disk.used/disk.total):0, ver=versionInfo&&versionInfo.number?'Version '+versionInfo.number:'Version unknown';
 const foot=h('div',{className:'mfoot'}); foot.innerHTML='<div class="disk"><div class="dt"><span class="lbl">Media disk</span><span class="lbl">'+pct+' %</span></div><div class="meter" role="img" aria-label="'+pct+' percent of the media disk is used"><i style="width:'+pct+'%"></i></div><div class="ds">'+pct+' % used · '+((disk.total-disk.used)/1e12).toFixed(1)+' TB free</div></div><div class="ver">'+msvg('drive')+'<span class="lbl"><b>Media Cleaner</b><span></span></span></div>';
 foot.querySelector('.ver .lbl span').textContent=ver; foot.querySelector('.ver').title='Media Cleaner '+ver;
 nav.append(head,list,foot); if(fk){const k=nav.querySelector('[data-k="'+fk+'"]'); if(k)k.focus()}
}
// page header: extra buttons first, then Update Plex (only when Plex is set up, and only on the pages you open: TV shows, Movies, Junk, Organise), right next to the title
function actions(...extra){
 const px=h('button',{className:'btn',textContent:'Update Plex',title:'Ask Plex to rescan its libraries',disabled:readOnly,onclick:async()=>{px.disabled=true;
  try{const r=await api('plex-scan'); toast(r.errors.length?r.errors[0]:'Plex is rescanning'+(r.done?' '+r.done+' libraries':''))}catch(e){toast('That did not work: '+e.message)} px.disabled=readOnly}});
 $('hact').replaceChildren(...extra,...(plexSet&&[...LIBS,'organise'].includes(tab)?[px]:[]))}
function renderHead(){
 const all=inTab(); $('title').textContent={tv:'TV shows',movies:'Movies',junk:'Junk'}[tab]+(readOnly?' (preview, nothing can change)':'');
 $('sub').textContent=tab==='junk'?(all.length?nf(all.length,'file')+' waiting, '+sz(total(all))+'. Restore them or delete them for good.':'Cleaned files wait here until you delete them.')
  :nf(all.length,'file')+' to review in '+nf(groupsOf(all).size,'title')+'. Safe junk is suggested, never ticked for you.';
 actions()}
