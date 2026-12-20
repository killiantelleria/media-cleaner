/* requests.js: the Requests page (failed Seerr requests). */
async function retryRequests(id,btn){
 const one=id!=null;
 document.querySelectorAll('#content .rrow button,#hact button').forEach(b=>b.disabled=true);
 if(btn)btn.textContent=one?'Sending...':'Sending all...';
 const note=$('content').querySelector('.panel'); if(note)note.prepend(h('p',{className:'sub sendnote',textContent:'This can take a few seconds per request'}));
 let r; try{r=await api('seerr-retry',one?{id}:{})}catch(e){toast('That did not work: '+e.message); return tab==='requests'?renderRequests(true):undefined}
 toast(one?(r.done>0&&!r.errors.length?'Sent again':'Could not send request again'):r.errors.length?r.errors[0]:'Sent again: '+r.done+'. Still failed: '+r.stillFailed); if(tab==='requests')renderRequests(true)}
async function renderRequests(quiet){
 if(tab!=='requests')return;   // never write a header for a page the owner already left
 $('title').textContent='Requests'+(readOnly?' (preview, nothing can change)':''); $('sub').textContent='Seerr requests that failed, and when they are sent again.'; $('filters').replaceChildren();
 const all=h('button',{className:'btn primary',disabled:true,onclick:()=>retryRequests(null,all)}); all.innerHTML=svg('req'); all.append('Retry all'); actions(all);
 if(!quiet)$('content').innerHTML='<div class="empty"><b>Asking Seerr</b>This can take a few seconds.</div>';
 const seq=++reqSeq; let d; try{d=await (await fetch('api/seerr-requests')).json()}catch(e){d={set:true,next:'',error:'The cleaner did not answer: '+e.message}}
 if(tab!=='requests'||seq!==reqSeq)return;   // the page moved on, or a newer answer is coming
 d.failed=d.failed||[]; d.history=d.history||[]; reqLoaded=true; if(d.set&&!d.error){seerrInfo.failed=d.failed.length; renderNav()}
 all.disabled=readOnly||!d.failed.length;
 const p=h('div',{className:'panel cards full'}), card=(title,...kids)=>{const c=h('section',{className:'card'},h('h3',{textContent:title}),...kids); p.append(c); return c};
 const fc=card('Failed requests'+(d.failed.length?' ('+d.failed.length+')':''));
 if(!d.set)fc.append(h('div',{className:'empty'},h('b',{textContent:'Seerr is not connected'}),'Add the Seerr address and key under Connections.'));
 else if(d.error)fc.append(h('div',{className:'empty alert'},h('b',{textContent:/^Seerr (did not answer|took too long)/.test(d.error)?'Seerr did not answer':'Seerr returned an error'}),d.error,h('div',{className:'inline'},h('button',{className:'btn',textContent:'Try again',onclick:()=>renderRequests(true)}))));
 else if(!d.failed.length)fc.append(h('div',{className:'empty'},h('b',{textContent:'Nothing failed'}),'Every request Seerr knows about went through.'));
 else{ if(d.total>d.failed.length)fc.append(h('p',{className:'sub note',textContent:'Showing '+d.failed.length+' of '+d.total+' failed requests'}));
 d.failed.forEach(f=>{const rb=h('button',{className:'btn',ariaLabel:'Retry '+f.title,disabled:readOnly,onclick:()=>retryRequests(f.id,rb)}); rb.innerHTML=svg('req'); rb.append('Retry'); const th=h('span',{className:'rthumb',ariaHidden:'true'}); th.style.setProperty('--h',hue(f.title||''));
  fc.append(h('div',{className:'rrow'},th,h('div',{className:'info'},h('div',{className:'ttl'},h('b',{textContent:f.title+(f.year?' ('+f.year+')':'')}),h('span',{className:'tag',textContent:f.type==='tv'?'TV':'Movie'})),h('small',{textContent:'Requested by '+(f.requestedBy||'someone')+(REL(f.created)?', '+REL(f.created):'')})),rb))})}
 const sched=h('button',{className:'btn',textContent:'Retry schedule',onclick:()=>{sTab=d.set?'seerr':'connections'; go('settings')}}), clock=h('span',{className:'rthumb clock',ariaHidden:'true'}); clock.innerHTML='<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>';
 card('Next run',h('div',{className:'nrow'},clock,h('div',{className:'info'},h('b',{textContent:d.next?'Next automatic retry: '+d.next+'.':d.set?'Automatic retry is off.':'Not connected, so nothing is retried.'}),h('small',{textContent:'Nothing is created, approved, declined or deleted.'})),sched));
 const hc=card('Last runs'); if(!d.history.length)hc.append(h('p',{className:'sub note',textContent:'No retry has run yet.'}));
 d.history.forEach(r=>hc.append(h('div',{className:'opt'},h('div',{},h('b',{textContent:r.when+', '+r.how}),h('small',{textContent:r.ok===false?'Could not reach Seerr'+(r.note?': '+r.note:''):'found '+r.found+', sent again '+r.retried+(r.stillFailed<=r.found?', still failed '+r.stillFailed:'')+'. '+(r.note||'')})))));
 $('content').replaceChildren(p)}
PAGES.requests={render(){$('bar').style.display='none'; return renderRequests(reqLoaded)}};
