/* junk.js: the Junk page (MCUX3-8, spec FR-13): the junked titles as a poster grid with a days-left badge, soonest first, and a band for the titles that go within 3 days.
   core.js keeps the day the server stamped in f.junked (a "YYYY-MM-DD" string, true when there is none); the drawer reads it for "Moved to Junk on <date>".
   Junk reuses the library parts: posterCard/renderGrid get their badge and meta through opts (the renderGrid wrapper below), the band takes the #strip slot, viewGroups() is sorted here. */
const jDate=f=>typeof f.junked==='string'?f.junked:'', jDays=Date.UTC;
const jAge=s=>{const m=/^(\d{4})-(\d\d)-(\d\d)/.exec(s), n=new Date(); return m?Math.max(0,(jDays(n.getFullYear(),n.getMonth(),n.getDate())-jDays(+m[1],m[2]-1,+m[3]))/864e5):null};   // days since it went to Junk; null with no date
const jOld=list=>Math.max(-1,...list.map(f=>jAge(jDate(f))).map(a=>a===null?-1:a));   // the oldest file of a title: it goes first
const jLeft=list=>{const o=jOld(list), p=prefs?prefs.purgeDays:0; return p>0&&o>=0?Math.max(0,p-o):null};   // days until that file is deleted for good; null when Delete-after is off or the date is unknown
const vg0=viewGroups; viewGroups=function(){const g=vg0.apply(this,arguments); if(tab!=='junk')return g;   // Junk: soonest first (the oldest date), no date last, then by name
 const k=new Map(g.map(([n,l])=>[n,jOld(l)])); return g.sort((a,b)=>k.get(b[0])-k.get(a[0])||byName(a,b))};
const JO={badge:(n,l)=>{const d=jLeft(l); return d===null?'':d+' d'}, meta:(n,l)=>(libOf(l[0])==='movies'?'Movie':'TV')+' · '+sz(total(l))};
const jClock='<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>';
const rg0=renderGrid; renderGrid=function(g,o){const r=rg0.call(this,g,tab==='junk'?{...JO,...o}:o);
 if(tab==='junk')document.querySelectorAll('#content .poster .timer').forEach(t=>{const n=parseInt(t.textContent,10), c=t.closest('.poster'); t.classList.toggle('soon',n<=3); t.insertAdjacentHTML('afterbegin',jClock);   // the days-left badge: a clock, amber from 3 days
  t.title='Deleted for good in '+nf(n,'day'); c.querySelector('.open').ariaLabel+=', deleted for good in '+nf(n,'day')});
 return r};
let ju=null;   // the band's nodes are kept and updated in place (keyboard focus on Select them survives the tick)
function jBand(){   // "N titles are deleted for good in 3 days or less" + Select them, in the #strip slot; absent when none qualify or Delete-after is off
 const el=$('strip'), soon=viewGroups().filter(([,l])=>{const d=jLeft(l); return d!==null&&d<=3}); if(!soon.length){el.replaceChildren(); ju=null; return}
 if(!ju||!el.contains(ju.root)){const btn=h('button',{className:'btn',onclick:()=>{SEL.add(ju.ids); repaint()}}), ic=h('span',{className:'bi'}), b=h('b');
  ic.innerHTML=jClock; ju={b,btn,root:h('div',{className:'jband'},ic,h('div',{className:'bt'},b,h('span',{textContent:'Select them to restore, or leave them to go.'})),btn)}; el.replaceChildren(ju.root)}
 const n=soon.length; ju.ids=soon.flatMap(([,l])=>l.map(f=>f.id)); const all=ju.ids.every(i=>picked.has(i));
 ju.b.textContent=nf(n,'title')+(n===1?' is':' are')+' deleted for good in 3 days or less'; ju.btn.textContent=all?(n===1?'Selected':n===2?'Both selected':'All '+n+' selected'):'Select them'; ju.btn.classList.toggle('done',all)}
const rs0=renderStrip; renderStrip=function(){return tab==='junk'?jBand():rs0.apply(this,arguments)};
const rn0=render; render=function(){$('main').classList.toggle('onjunk',tab==='junk'); return rn0.apply(this,arguments)};   // .onjunk: the stylesheet's hook (no shield mark, no green dot on a Junk card)
function renderJunk(){$('bar').className='bar'; $('bar').style.display=''; renderHead(); const p=prefs?prefs.purgeDays:0, s=$('sub'); if(p>0)s.textContent=s.textContent.replace(/for good\.$/,'for good after '+nf(p,'day')+'.');
 renderBanner(); renderStrip(); renderFilters(); renderGrid(viewGroups()); renderBar(); renderDrawer()}
PAGES.junk={render:renderJunk};
