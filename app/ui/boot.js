/* boot.js: event wiring, kNAS sign-in and the first load. Loaded last. */
$('q').oninput=e=>{q=e.target.value.trim().toLowerCase();render()};
$('scrim').onclick=closeDrawer; $('nav').addEventListener('scroll',navFade,{passive:true});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){$('modal').classList.contains('show')?closeModal():closeDrawer()}});
// the page lives in location.hash (#tv #movies #junk #organise #languages #downloads #remove #requests #settings): reload restores it, Back and Forward switch pages without a reload
let booted=false, early=false; const hashPage=()=>{const r=location.hash.slice(1); return Object.hasOwn(PAGES,r)?r:'tv'};
function followHash(){const t=hashPage(); if(t===tab)return; const ni=history.state&&Number.isInteger(history.state.i)?history.state.i:null;
 fromHash=true; try{go(t)}finally{fromHash=false}
 if(tab===t){hCur=ni; return}
 if(ni!==null&&hCur!==null&&ni!==hCur)history.go(hCur-ni); else history.replaceState(history.state,'','#'+tab)}   // go() refused (unsaved Settings): undo the Back / Forward step itself, so the entries stay; the hashchange it causes finds the page already right
addEventListener('hashchange',()=>{if(!booted){early=true; return} followHash()});   // one that came before the first load is followed once the load is done
// kNAS sign-in: the bar on top, the CSRF token on every change, and no lost ticks when the session ends
if(!window.KNAS)window.KNAS={patchFetch(){},init:()=>Promise.resolve()};   // password login: there are no kNAS files
KNAS.patchFetch(); KNAS.noticeTarget='main';
KNAS.whenSignedOut=()=>{try{sessionStorage.setItem('mc-picked',JSON.stringify({tab,ids:[...picked]}))}catch(e){} $('bar').querySelectorAll('button').forEach(b=>b.disabled=true)};
KNAS.init('cleaner').then(()=>load()).then(()=>{
 try{
  let kept=null; try{kept=JSON.parse(sessionStorage.getItem('mc-picked')||'null'); sessionStorage.removeItem('mc-picked')}catch(e){}
  if(kept&&kept.ids&&kept.ids.length){if(kept.tab!==tab)go(kept.tab); const ids=new Set(files.map(f=>f.id)); SEL.reset(); SEL.add(kept.ids.filter(i=>kept.tab==='languages'||kept.tab==='downloads'||kept.tab==='remove'||ids.has(i))); render(); toast(nf(picked.size,'ticked file')+' kept from before you signed in again')}
  else if(hashPage()!=='tv')go(hashPage());
  else if(location.hash.startsWith('#open=')){let name=''; try{name=decodeURIComponent(location.hash.slice(6))}catch(e){} if(name)openDrawer(name)}   // a malformed %-escape opens nothing
 }finally{booted=true; if(early)followHash()}});
