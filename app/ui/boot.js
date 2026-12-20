/* boot.js: event wiring, kNAS sign-in and the first load. Loaded last. */
$('q').oninput=e=>{q=e.target.value.trim().toLowerCase();render()};
$('scrim').onclick=closeDrawer; $('nav').addEventListener('scroll',navFade,{passive:true});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){$('modal').classList.contains('show')?$('modal').classList.remove('show'):closeDrawer()}});
// kNAS sign-in: the bar on top, the CSRF token on every change, and no lost ticks when the session ends
KNAS.patchFetch(); KNAS.noticeTarget='main';
KNAS.whenSignedOut=()=>{try{sessionStorage.setItem('mc-picked',JSON.stringify({tab,ids:[...picked]}))}catch(e){} $('bar').querySelectorAll('button').forEach(b=>b.disabled=true)};
KNAS.init('cleaner').then(()=>load()).then(()=>{
 let kept=null; try{kept=JSON.parse(sessionStorage.getItem('mc-picked')||'null'); sessionStorage.removeItem('mc-picked')}catch(e){}
 if(kept&&kept.ids&&kept.ids.length){if(kept.tab!==tab)go(kept.tab); const ids=new Set(files.map(f=>f.id)); SEL.reset(); SEL.add(kept.ids.filter(i=>ids.has(i))); render(); toast(picked.size+' ticked files kept from before you signed in again')}
 else if(location.hash==='#settings')go('settings'); else if(location.hash==='#requests')go('requests'); else if(location.hash.startsWith('#open='))openDrawer(decodeURIComponent(location.hash.slice(6)))});
