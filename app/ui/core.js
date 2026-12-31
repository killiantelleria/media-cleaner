/* Media Cleaner page script (moved out of ui.html so the page can run under a strict Content-Security-Policy). */
/* core.js: state, helpers, modal, toast, load and render() with the PAGES registry. The files load in the order of ui.html, all in one global scope. */
function reportError(m){try{fetch('api/clienterror',{method:'POST',headers:{'X-Cleaner':'1','Content-Type':'application/json'},body:JSON.stringify({m:String(m).slice(0,300),tab:typeof tab==='string'?tab:'',ua:navigator.userAgent.slice(0,80),w:innerWidth})})}catch(e){}}
addEventListener('error',e=>reportError((e.message||'error')+' @'+(e.filename||'').split('/').pop()+':'+e.lineno));
addEventListener('unhandledrejection',e=>reportError('promise: '+(e.reason&&e.reason.message||e.reason)));
// built-in password login: a lost session goes to the sign-in page (the gate's 401 carries no "login", so nothing changes there)
const netFetch=window.fetch.bind(window);
window.fetch=async(...a)=>{const r=await netFetch(...a); if(r.status===401){let d=null; try{d=await r.clone().json()}catch(e){} if(d&&d.login){location.replace('login'); return new Promise(()=>{})}} return r};
const CATS={junk:['Junk files',1],image:['Loose images',1],sample:['Samples',1],folder:['Empty folders',1],dup:['Duplicates',0],parts:['Multi-part films',0],extra:['Extras',0],other:['Other files',0]};
const ICON={tv:'<rect x="3" y="7" width="18" height="12" rx="2"/><path d="m8 3 4 4 4-4"/>',movies:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 4v16M17 4v16M3 9h4M3 15h4M17 9h4M17 15h4"/>',junk:'<path d="M4 7h16M10 11v6M14 11v6M5 7l1 13h12l1-13M9 7V4h6v3"/>',gear:'<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1"/>',broom:'<path d="m19 4-7 7M9 10l5 5-3 6-8-8zM6 16l2-2"/>',x:'<path d="M6 6l12 12M18 6 6 18"/>',req:'<path d="M4 4v6h6M20 20v-6h-6"/><path d="M20 10A8 8 0 0 0 6 6L4 10M4 14a8 8 0 0 0 14 4l2-4"/>'};
const svg=k=>'<svg viewBox="0 0 24 24">'+ICON[k]+'</svg>';
const ARR={radarr:'Radarr',sonarr:'Sonarr'};   // a Junk file's "from" when it sits in one of their recycle bins (ARR[from] is empty for the cleaner's own)
const files=[]; let disk={used:0,total:1}, readOnly=false, prefs=null, runs=[], nextRun='', ignoredList=[], plexSet=false, conn={}, languages={}, seerrInfo={}, versionInfo={}, reqLoaded=false, reqSeq=0, authMode='';
let tab='tv', cat=null, q='', openGroup=null;
const $=id=>document.getElementById(id);
const sz=b=>b>=1e9?(b/1e9).toFixed(1)+' GB':b>=1e6?Math.round(b/1e6)+' MB':b>0?'under 1 MB':'empty';
const total=a=>a.reduce((t,f)=>t+f.size,0);
const hue=s=>[...s].reduce((h,c)=>(h*31+c.charCodeAt(0))%360,7);
function h(tag,props={},...kids){const e=Object.assign(document.createElement(tag),props); e.append(...kids); return e}
const api=async(path,body)=>(await fetch('api/'+path,{method:'POST',headers:{'X-Cleaner':'1','Content-Type':'application/json'},body:JSON.stringify(body||{})})).json();
const LIBS=['tv','movies','junk'];
let hCur=history.state&&Number.isInteger(history.state.i)?history.state.i:0;   // the index of the history entry we show (kept in history.state): Back with unsaved Settings can undo its step exactly
history.replaceState({i:hCur},'');
let fromHash=false;   // set while boot.js follows Back / Forward: the address is already right
function go(t){
 if(tab==='settings'&&dirty&&t!=='settings')return modal('Leave without saving?','The changes you made in Settings are not saved yet.','Leave','primary',()=>{dirty=false; go(t)});
 closeModal(false);   // a confirmation belongs to the page it opened on: a page change (menu, Back, a hash edit) closes it
 if($('toast').dataset.stay)$('toast').classList.remove('show'); if(t==='organise')splitPlan=null; if(t==='settings'&&tab!=='settings'){draft=null;dirty=false;connDraft={}} if(t==='requests')reqLoaded=false; tab=t;cat=null;closeDrawer();SEL.reset(); if(t==='tv'||t==='movies')pickSafe();
 if(!fromHash&&location.hash!=='#'+t){hCur=(hCur===null?0:hCur)+1; history.pushState({i:hCur},'','#'+t)}   // the page is in the address: a reload comes back to it and Back / Forward switch pages (boot.js listens to hashchange)
 render()}
const PAGES={};   // tab -> {render}: tv and movies use the library renderer below; junk.js, organise.js, requests.js and settings.js add their own
function renderLibrary(){$('bar').className='bar'; $('bar').style.display=''; renderHead(); renderBanner(); renderStrip(); renderFilters(); renderGrid(viewGroups()); renderBar(); renderDrawer()}
PAGES.tv={render:renderLibrary}; PAGES.movies={render:renderLibrary};
function render(){renderNav(); document.querySelector('.search').hidden=!LIBS.includes(tab)&&tab!=='languages'&&tab!=='downloads'&&tab!=='remove'; return PAGES[tab].render()}
let mOpener=null;   // the control that opened the dialog: it gets the focus back on Cancel, Esc and OK
function closeModal(back=true){const m=$('modal'); if(!m.classList.contains('show'))return; m.classList.remove('show'); const o=mOpener; mOpener=null; if(m.contains(document.activeElement))document.activeElement.blur(); if(!back)return;
 if(o&&o.isConnected&&!o.disabled)o.focus(); else if(LIBS.includes(tab)&&typeof kBack==='function')kBack(); if(document.activeElement===document.body||!document.activeElement){const mn=$('main'); mn.tabIndex=-1; mn.focus({preventScroll:true})}}   // the opener is gone or off: the grid, else the page
function modal(title,text,okText,okClass,onOk,word){
 const m=$('modal'); if(!m.classList.contains('show')){const a=document.activeElement; mOpener=a&&a!==document.body&&!m.contains(a)?a:null}
 const ok=h('button',{className:'btn '+okClass,textContent:okText,onclick:()=>{closeModal();onOk()}}), cancel=h('button',{className:'btn',textContent:'Cancel',onclick:closeModal});
 const box=h('div',{className:'box',role:'alertdialog'},h('h2',{id:'modal-title',textContent:title}),h('p',{id:'modal-text',textContent:text})); box.setAttribute('aria-modal','true'); box.setAttribute('aria-describedby','modal-text'); box.setAttribute('aria-labelledby','modal-title');
 if(word){ok.disabled=true; const i=h('input',{placeholder:'Type '+word+' to confirm',autocomplete:'off',ariaLabel:'Type '+word+' to confirm',oninput:()=>ok.disabled=i.value!==word}); box.append(i)}
 box.append(h('div',{className:'actions'},cancel,ok)); m.replaceChildren(box); m.classList.add('show'); (box.querySelector('input')||cancel).focus();   // the safe choice has the focus: a stray Enter must not move or delete anything
}
document.addEventListener('keydown',e=>{   // Tab stays inside the open dialog and wraps both ways
 const m=$('modal'); if(e.key!=='Tab'||!m.classList.contains('show'))return;
 const f=[...m.querySelectorAll('button,input')].filter(x=>!x.disabled&&x.getClientRects().length), i=f.indexOf(document.activeElement);
 if(f.length&&(i<0||(e.shiftKey&&i===0)||(!e.shiftKey&&i===f.length-1))){e.preventDefault(); f[e.shiftKey?f.length-1:0].focus()}},true);
let timer; function toast(text,undo,stay){const t=$('toast'); t.replaceChildren(h('span',{textContent:text})); if(undo)t.append(h('button',{textContent:'Undo',onclick:()=>{undo();t.classList.remove('show')}})); t.classList.add('show'); clearTimeout(timer); t.dataset.stay=stay?'1':''; if(stay)t.append(h('button',{ariaLabel:'Dismiss',title:'Dismiss',style:'flex:none;width:44px;height:44px;margin:-10px -8px -10px 0;display:grid;place-items:center;text-decoration:none',innerHTML:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>',onclick:()=>t.classList.remove('show')})); else timer=setTimeout(()=>t.classList.remove('show'),6000)}   // a persistent toast has a Dismiss X and goes when you change page (go)
async function load(silent){
 if(!silent)$('content').innerHTML='<div class="empty"><b>Scanning your library</b>This can take a minute.</div>';
 const d=await (await fetch('api/all')).json(); disk=d.disk; readOnly=d.readOnly; prefs=d.settings; runs=d.runs; nextRun=d.next; ignoredList=d.ignored||[]; plexSet=!!(d.plex&&d.plex.set); conn=d.conn||{}; languages=d.languages||{}; seerrInfo=d.seerr||{}; versionInfo=d.version||{}; authMode=d.auth||''; files.length=0;
 Object.keys(prefs.low).forEach(k=>CATS[k][1]=prefs.low[k]?1:0);
 ['tv','movies'].forEach(lib=>{const seen=new Set(); d[lib].forEach(f=>{if(seen.has(f.path))return; seen.add(f.path); files.push({...f,id:f.path,lib,junked:false})})});
 d.junk.forEach(f=>files.push({...f,id:'junk:'+f.path,junked:f.junked||true}));   // junked: the day the server stamped (a string, read by the drawer and the Junk page), true when it has none
 if(silent){const ids=new Set(files.map(f=>f.id)); if(tab!=='languages'&&tab!=='downloads'&&tab!=='remove')SEL.remove([...picked].filter(i=>!ids.has(i)))} else {SEL.reset(); if(tab==='tv'||tab==='movies')pickSafe()}
 render()}
new ResizeObserver(()=>document.documentElement.style.setProperty('--barh',$('bar').offsetHeight+'px')).observe($('bar'));
const mutate=fn=>{const keep=files.filter(fn); files.length=0; files.push(...keep)};
const REL=(s)=>{const t=new Date(/(Z|[+-]\d\d:?\d\d)$/i.test(String(s))?s:s+'Z').getTime();   // Seerr's time is UTC; a string with no zone is read as UTC too
 if(!t)return ''; const m=Math.floor((Date.now()-t)/60000); return m<1?'just now':m<60?m+' min ago':m<1440?Math.floor(m/60)+' h ago':Math.floor(m/1440)+(m<2880?' day ago':' days ago')};
