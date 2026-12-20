/* junk.js: the Junk page (MCUX3-8, spec FR-13): the junked titles as a poster grid with a days-left badge, soonest first, and a band for the titles that go within 3 days.
   The server stamps every junk file ("junkedTs", epoch seconds; "junked" is the same moment as a day for the drawer's "Moved to Junk on <date>"). core.js keeps `junked` as that string (true when none).
   Days left = floor((oldest stamp of the WHOLE title + Delete-after days - now) / 1 day), at least 0: "N d" means at least N full days, never more than the purge allows. No time zone is involved.
   A title with no stamp, or only a stamp in the future (a clock that is off), is unknown: no badge, last place, not in the band. The search never changes a title's age.
   Junk reuses the library parts: posterCard/renderGrid get their badge and meta through opts (the renderGrid wrapper below), the band takes the #strip slot, viewGroups() is sorted here. */
function jInfo(){   // now (once) and the oldest valid stamp of every title in Junk, from all its files whatever the search says
 const now=Date.now()/1000, old=new Map(); inTab().forEach(f=>{const t=+f.junkedTs; if(t>0&&t<=now&&(!old.has(f.group)||t<old.get(f.group)))old.set(f.group,t)}); return {now,old}}
function jLeft(name,info){const t=info.old.get(name), p=prefs?prefs.purgeDays:0; return p>0&&t?Math.max(0,Math.floor((t+p*86400-info.now)/86400)):null}   // null: Delete-after is off or the age is unknown
const vg0=viewGroups; viewGroups=function(){const g=vg0.apply(this,arguments); if(tab!=='junk')return g;   // Junk: soonest first (the oldest stamp), unknown last, then by name
 const old=jInfo().old, k=n=>old.get(n)||Infinity; return g.sort((a,b)=>(k(a[0])-k(b[0]))||byName(a,b))};
let jCur=null;   // the info of the grid being drawn: every badge of one draw counts from the same "now"
const JO={badge:(n)=>{const d=jLeft(n,jCur); return d===null?'':d+' d'}, meta:(n,l)=>(libOf(l[0])==='movies'?'Movie':'TV')+' · '+sz(total(l))};
const jWords=n=>n?'at least '+nf(n,'day')+' left before it is deleted for good':'due now: it is deleted for good at the next cleaning';
const jClock='<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>';
const rg0=renderGrid; renderGrid=function(g,o){jCur=tab==='junk'?jInfo():null; const r=rg0.call(this,g,tab==='junk'?{...JO,...o}:o);
 if(tab==='junk')document.querySelectorAll('#content .poster').forEach(c=>{const t=c.querySelector('.timer'), d=jLeft(c.dataset.group,jCur); if(!t||d===null)return;   // the days-left badge: a clock, amber from 3 days
  t.dataset.days=d; t.classList.toggle('soon',d<=3); t.insertAdjacentHTML('afterbegin',jClock); t.title=jWords(d).replace(/^./,x=>x.toUpperCase()); c.querySelector('.open').ariaLabel+=', '+jWords(d)});
 return r};
let ju=null;   // the band's nodes are kept and updated in place (keyboard focus on Select them survives the tick)
function jBand(){   // "N titles are deleted for good in 3 days or less" + Select them, in the #strip slot; absent when none qualify or Delete-after is off
 const el=$('strip'), info=jInfo(), soon=viewGroups().filter(([n])=>{const d=jLeft(n,info); return d!==null&&d<=3}); if(!soon.length){el.replaceChildren(); ju=null; return}
 if(!ju||!el.contains(ju.root)){const btn=h('button',{className:'btn',onclick:()=>{SEL.add(ju.ids); repaint()}}), ic=h('span',{className:'bi'}), b=h('b');
  ic.innerHTML=jClock; ju={b,btn,root:h('div',{className:'jband'},ic,h('div',{className:'bt'},b,h('span',{textContent:'Select them to restore, or leave them to go.'})),btn)}; el.replaceChildren(ju.root)}
 const n=soon.length, names=new Set(soon.map(g=>g[0])); ju.ids=inTab().filter(f=>names.has(f.group)).map(f=>f.id); const all=ju.ids.every(i=>picked.has(i));   // every file of those titles, also the ones a search hides
 ju.b.textContent=nf(n,'title')+(n===1?' is':' are')+' deleted for good in 3 days or less'; ju.btn.textContent=all?(n===1?'Selected':n===2?'Both selected':'All '+n+' selected'):'Select them'; ju.btn.classList.toggle('done',all)}
const rs0=renderStrip; renderStrip=function(){return tab==='junk'?jBand():rs0.apply(this,arguments)};
const rn0=render; render=function(){$('main').classList.toggle('onjunk',tab==='junk'); return rn0.apply(this,arguments)};   // .onjunk: the stylesheet's hook (no shield mark, no green dot on a Junk card)
function renderJunk(){$('bar').className='bar'; $('bar').style.display=''; renderHead(); const p=prefs?prefs.purgeDays:0, s=$('sub'); if(p>0)s.textContent=s.textContent.replace(/for good\.$/,'for good after '+nf(p,'day')+'.');
 renderBanner(); renderStrip(); renderFilters(); renderGrid(viewGroups()); renderBar(); renderDrawer()}
PAGES.junk={render:renderJunk};
