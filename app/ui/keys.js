/* keys.js: shift-click range and the keyboard of the poster grid (MCUX3-4, spec 4.1): the anchor, a roving tab stop over the card ticks, Arrow / Space / Ctrl+A / Enter / Esc and the one-time hint. It reads SEL and the card DOM of grid.js and never writes picked. */
const KC='#content .grid>.poster';
let kAnchor=null, kRov=null, kIn=false, kTip=null, kTipT;   // kAnchor {name,on,tab}: the last plain tick; kRov: the title holding the tab stop; kIn: focus was in the grid (given back after a redraw)
const kOverlay=()=>$('modal').classList.contains('show')||$('app').classList.contains('menu-open')||$('drawer').classList.contains('show')||[...$('popover').children].some(c=>c.getClientRects().length);
function kView(){   // the cards on screen in order, each with its group, files and focus target (the tick, or the Review pill); a card is resolved through the group name grid.js stamps on it
 const m=new Map(viewGroups());
 return [...document.querySelectorAll(KC)].map(card=>{const list=m.get(card.dataset.group); if(!list)return null;
  const cb=card.querySelector('.pick input'); return {card,name:card.dataset.group,list,cb,ctl:cb||card.querySelector('.reviewpill')}}).filter(Boolean)}
const kAt=v=>kAnchor&&kAnchor.tab===tab?v.findIndex(x=>x.name===kAnchor.name):-1;
function kSpan(v,a,b,on){for(let i=Math.min(a,b);i<=Math.max(a,b);i++){const x=v[i]; if(!x.cb)continue; on?SEL.add(x.list.filter(safeHere).map(f=>f.id)):SEL.remove(x.list.map(f=>f.id))}}   // Review cards (no tick) are skipped
function kMark(v,j){kRov=v[j].name; kIn=true; v.forEach((y,i)=>y.ctl.tabIndex=i===j?0:-1)}
function kFocus(v,j){kMark(v,j); const x=v[j]; x.card.style.scrollMarginBottom='calc(var(--barh,0px) + 16px)'; x.ctl.focus({preventScroll:true}); x.card.scrollIntoView({block:'nearest'})}
let kRun=null;   // {anchor, prev: card name -> the file ids picked there before}: what the current Shift+Arrow run changed, so moving back inside the span undoes it
function kRunSpan(v,a,j){if(!kRun||kRun.anchor!==kAnchor)kRun={anchor:kAnchor,prev:new Map()}; const lo=Math.min(a,j), hi=Math.max(a,j);
 v.forEach((x,i)=>{if(!x.cb)return; if(i<lo||i>hi){const ids=kRun.prev.get(x.name); if(ids){SEL.remove(x.list.map(f=>f.id)); SEL.add(ids); kRun.prev.delete(x.name)}}
  else if(!kRun.prev.has(x.name))kRun.prev.set(x.name,x.list.filter(f=>picked.has(f.id)).map(f=>f.id))});
 kSpan(v,a,j,kAnchor.on)}
function kRange(v,i){kRun=null; const a=kAt(v); if(a<0){if(v[i].cb)v[i].cb.click(); return}   // no anchor: a plain tick
 kSpan(v,a,i,kAnchor.on); kHide(); repaint()}
function kNext(v,i,k){const n=v.length; if(k==='ArrowRight')return Math.min(i+1,n-1); if(k==='ArrowLeft')return Math.max(i-1,0);
 const c=v.filter(x=>x.card.offsetTop===v[0].card.offsetTop).length, j=k==='ArrowDown'?i+c:i-c;   // the column count is read from the layout
 return j<0?i:j<n?j:Math.floor(i/c)<Math.floor((n-1)/c)?n-1:i}
function kRove(){   // one tab stop for the whole grid; runs after every rebuild of the grid
 const v=kView(); if(!v.length)return; const r=v.findIndex(x=>x.name===kRov), j=r<0?0:r; kRov=v[j].name;
 v.forEach((x,i)=>{x.ctl.tabIndex=i===j?0:-1; x.card.querySelector('.open').tabIndex=-1});
 const a=document.activeElement; if(kIn&&(!a||a===document.body))v[j].ctl.focus({preventScroll:true})}
function kBack(){const a=document.activeElement; if(a&&a!==document.body&&!$('drawer').contains(a))return; const v=kView(), j=Math.max(0,v.findIndex(x=>x.name===kRov)); if(v.length)kFocus(v,j)}
new MutationObserver(kRove).observe($('content'),{childList:true}); kRove();
document.addEventListener('focusin',e=>{kIn=!!e.target.closest('#content'); if(kIn){const v=kView(), i=v.findIndex(x=>x.ctl===e.target); if(i>=0)kMark(v,i)}});
$('content').addEventListener('focusout',e=>{if(!e.relatedTarget){const t=e.target; setTimeout(()=>{if(t.isConnected&&(!document.activeElement||document.activeElement===document.body))kIn=false})}});   // focus dropped on the page: not ours to give back
$('content').addEventListener('change',e=>{const x=kView().find(y=>y.cb===e.target); if(x)kAnchor={name:x.name,on:SEL.stateOf(x.list)!=='none',tab}});   // a plain tick sets the anchor
{const r=SEL.reset; SEL.reset=()=>{kAnchor=null; r()}}   // every reset of the selection (page change, full load, Clear, Move, Keep, Esc) ends the anchor too
['strip','bar'].forEach(id=>$(id).addEventListener('click',()=>{kAnchor=null}));   // Select all safe, Clear, Move and Keep end the anchor
document.addEventListener('mousedown',e=>{if(e.shiftKey&&e.target.closest&&e.target.closest(KC+':not(.review)'))e.preventDefault()},true);   // a shift-click selects cards, not text
let kSwallow=false;   // set when a shift-click lands on a tick: the browser still toggles the box and fires change, which must not reach grid.js
document.addEventListener('click',e=>{if(!e.shiftKey||!e.target.closest)return; const c=e.target.closest(KC); if(!c||c.classList.contains('review'))return;
 const v=kView(), i=v.findIndex(x=>x.card===c); if(i<0)return; const box=e.target.matches('input[type=checkbox]'); if(!box)e.preventDefault(); e.stopPropagation(); kFocus(v,i); kRange(v,i); kSwallow=box; setTimeout(()=>{kSwallow=false})},true);
document.addEventListener('change',e=>{if(kSwallow){kSwallow=false; e.stopPropagation(); repaint()}},true);   // paint the box from the selection again: the browser had flipped it
document.addEventListener('keyup',e=>{if(e.key===' '&&e.target.closest&&e.target.closest(KC))e.preventDefault()},true);   // Space is handled on keydown; the browser must not toggle the tick a second time
document.addEventListener('keydown',e=>{
 const k=e.key, mod=e.ctrlKey||e.metaKey;
 if(k==='Escape'){   // closes the top overlay (boot.js and the overlays do that); with none open it clears the selection
  if(!LIBS.includes(tab))return;
  if(kOverlay()){if(!$('modal').classList.contains('show')&&$('drawer').classList.contains('show'))setTimeout(()=>{if(!$('drawer').classList.contains('show'))kBack()}); return}
  if(picked.size){SEL.reset(); kAnchor=null; kHide(); repaint()} return}
 if(mod&&!e.altKey&&!e.shiftKey&&e.code==='KeyA'){   // Ctrl/Cmd+A: all safe files in view, except in a field, behind an overlay or in the menu
  const a=document.activeElement;
  if(!LIBS.includes(tab)||kOverlay()||(a&&(a.isContentEditable||/^(TEXTAREA|SELECT)$/.test(a.tagName)||(a.tagName==='INPUT'&&!/^(checkbox|radio|button|submit)$/.test(a.type))||a.closest('#nav'))))return;
  e.preventDefault(); SEL.selectAllSafe(); kAnchor=null; repaint(); return}
 if(e.altKey||mod||!e.target.closest||!e.target.closest(KC))return;
 const v=kView(), i=v.findIndex(x=>x.ctl===e.target); if(i<0)return; const x=v[i];
 if(k.startsWith('Arrow')){e.preventDefault(); const j=kNext(v,i,k); if(j===i)return; if(!e.shiftKey)kRun=null;   // a plain arrow ends the run
  if(e.shiftKey){const a=kAt(v), fresh=a<0; if(fresh)kAnchor={name:x.name,on:true,tab}; kRunSpan(v,fresh?i:a,j); kHide(); repaint()}   // Shift+Arrow: the same range as a shift-click, from the anchor (the last plain tick) to the new focus; with no anchor, from here
  kFocus(v,j)}
 else if(k===' '){e.preventDefault(); if(!e.repeat){if(e.shiftKey)kRange(v,i); else if(x.cb)x.cb.click()}}
 else if(k==='Enter'){e.preventDefault(); if(!e.repeat)openDrawer(x.name)}
},true);
// the hint: once per browser, after the first tick; it goes with the selection (or after 9 s) and never sits on the bar (it rides on --barh)
function kHide(){clearTimeout(kTipT); if(kTip)kTip.remove(); kTip=null}
function kHint(){
 if(kTip&&!picked.size)return kHide();
 let seen=true; try{seen=!!localStorage.getItem('mc-hint')}catch(e){}
 if(kTip||seen||!picked.size||!LIBS.includes(tab)||matchMedia('(hover:none)').matches)return;   // a phone has no Shift key
 try{localStorage.setItem('mc-hint','1')}catch(e){}
 const kb=t=>h('kbd',{textContent:t,style:'font:600 11px var(--font);background:var(--surface);color:var(--ink);border:1px solid var(--line);border-bottom-width:2px;border-radius:var(--r1);padding:0 6px'});
 kTip=h('div',{id:'mc-hint',role:'status',style:'position:fixed;left:calc(var(--menu-w,248px) + 24px);bottom:calc(var(--barh,0px) + 12px);z-index:3;max-width:calc(100vw - var(--menu-w,248px) - 48px);background:var(--ink);color:var(--canvas);border-radius:18px;padding:6px 14px;font-size:12px;font-weight:600;line-height:1.6;pointer-events:none;box-shadow:var(--overlay-shadow)'},
  kb('Shift'),' click another card to select a range ',h('span',{textContent:'·',style:'opacity:.55'}),' ',kb('Esc'),' clears');
 document.body.append(kTip); kTipT=setTimeout(kHide,9000)}
new MutationObserver(kHint).observe($('bar'),{attributes:true,attributeFilter:['style']});
