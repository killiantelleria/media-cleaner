/* boot.js: event wiring, kNAS sign-in and the first load. Loaded last. */
$('q').oninput=e=>{q=e.target.value.trim().toLowerCase();render()};
$('scrim').onclick=closeDrawer; $('nav').addEventListener('scroll',navFade,{passive:true});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){$('modal').classList.contains('show')?closeModal():closeDrawer()}});
// the page lives in location.hash (#tv #movies #junk #organise #requests #settings): reload restores it, Back and Forward switch pages without a reload
let booted=false; const hashPage=()=>{const r=location.hash.slice(1); return Object.hasOwn(PAGES,r)?r:'tv'};
addEventListener('hashchange',()=>{if(!booted)return; const t=hashPage(); if(t===tab)return; fromHash=true; try{go(t)}finally{fromHash=false} if(tab!==t)history.replaceState(null,'','#'+tab)});   // go() can refuse (unsaved Settings): the address follows the page that stays
// kNAS sign-in: the bar on top, the CSRF token on every change, and no lost ticks when the session ends
KNAS.patchFetch(); KNAS.noticeTarget='main';
KNAS.whenSignedOut=()=>{try{sessionStorage.setItem('mc-picked',JSON.stringify({tab,ids:[...picked]}))}catch(e){} $('bar').querySelectorAll('button').forEach(b=>b.disabled=true)};
KNAS.init('cleaner').then(()=>load()).then(()=>{
 let kept=null; try{kept=JSON.parse(sessionStorage.getItem('mc-picked')||'null'); sessionStorage.removeItem('mc-picked')}catch(e){}
 if(kept&&kept.ids&&kept.ids.length){if(kept.tab!==tab)go(kept.tab); const ids=new Set(files.map(f=>f.id)); SEL.reset(); SEL.add(kept.ids.filter(i=>ids.has(i))); render(); toast(nf(picked.size,'ticked file')+' kept from before you signed in again')}
 else if(hashPage()!=='tv')go(hashPage()); else if(location.hash.startsWith('#open='))openDrawer(decodeURIComponent(location.hash.slice(6)));
 booted=true});
