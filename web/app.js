'use strict';
const $=(id)=>document.getElementById(id);
const escape=(value)=>String(value??'').replace(/[&<>"']/g,(c)=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const link=(url,label)=>{try{const u=new URL(url);if(u.protocol!=='https:'||u.username||u.password)return escape(label);}catch{return escape(label);}return '<a class="text-link" href="'+escape(url)+'" target="_blank" rel="noopener">'+escape(label)+'</a>';};
const numeric=(value)=>{if(value===null||value===undefined)return 'Unknown';const s=String(value);return /^-?[0-9]+$/.test(s)?BigInt(s).toLocaleString():Number(s).toLocaleString(undefined,{maximumFractionDigits:4});};
const money=(value)=>value===null||value===undefined?'Unknown':new Intl.NumberFormat(undefined,{style:'currency',currency:'USD',notation:'compact',maximumFractionDigits:2}).format(Number(value));
const dateLabel=(value)=>value?new Date(value+'T00:00:00').toLocaleDateString(undefined,{year:'numeric',month:'short',day:'numeric'}):'Unavailable';
const timeLabel=(value)=>value?new Date(value).toLocaleString():'Not checked';
const metricName=(value)=>value==='fund_nav_return'?'Fund NAV return':'Share-price return';
const empty=(n,text)=>'<tr><td class="empty" colspan="'+n+'">'+escape(text)+'</td></tr>';
let state=null,selected='pershing',groupId=null,busy=false;

function message(text,error=false){$('message').hidden=false;$('message').className=error?'error':'';$('message').textContent=text;}
async function api(path,body){
  const response=await fetch(path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const result=await response.json();
  if(!response.ok)throw new Error(result.error||'Request failed');
  return result;
}
async function task(fn){
  if(busy)return;busy=true;document.body.classList.add('busy');
  document.querySelectorAll('button,input,select').forEach((e)=>{e.disabled=true;});
  try{await fn();}catch(error){message(error.message,true);}
  finally{busy=false;document.body.classList.remove('busy');document.querySelectorAll('button,input,select').forEach((e)=>{e.disabled=false;});}
}
function manager(id){return state.managers.find((m)=>m.id===id);}
function watched(key){return state.watchlist.some((w)=>w.key===key);}
function meta(label,value){return '<div class="meta-item"><span>'+escape(label)+'</span><strong>'+escape(value)+'</strong></div>';}

function renderPerformance(){
  const groups=state.performance_groups;
  if(!groups.some((g)=>g.id===groupId))groupId=(groups.find((g)=>g.metric==='fund_nav_return'&&g.fee_basis==='net')||groups[0]||{}).id;
  $('performance-group').innerHTML=groups.map((g)=>'<option value="'+escape(g.id)+'">'+escape(g.start_date+' to '+g.end_date+' · '+metricName(g.metric)+' · '+g.currency+' · '+g.fee_basis)+'</option>').join('');
  $('performance-group').value=groupId||'';
  const group=groups.find((g)=>g.id===groupId);
  $('performance-table').innerHTML=group?group.records.map((r)=>'<tr><td>'+r.rank+'</td><td class="name-cell">'+escape(r.vehicle)+'</td><td><button class="small" data-select="'+escape(r.manager_id)+'">'+escape(manager(r.manager_id)?.name||r.manager_id)+'</button></td><td class="'+(r.return_pct<0?'negative':'positive')+'">'+(r.return_pct>0?'+':'')+r.return_pct.toFixed(1)+'%</td><td>'+link(r.source_url,'Source')+'</td></tr>').join(''):empty(5,'No comparable performance records. Import sourced performance CSV.');
  const covered=group?new Set(group.records.map((r)=>r.manager_id)).size:0;
  $('performance-note').textContent=covered+' of '+state.managers.length+' tracked filers have records in this group. Ranks apply only to these vehicles and this exact reporting period; they are not personal profits or an all-market ranking. Different strategies, leverage and risk remain.';
}

function renderWatchlist(){
  $('watchlist').innerHTML=state.watchlist.map((w)=>'<div class="watch-row"><span>'+escape(w.label)+'</span><button data-remove-watch="'+escape(w.key)+'" aria-label="Remove '+escape(w.label)+'">Remove</button></div>').join('')||'<p class="caption">Watch a filer or a security to save it locally.</p>';
}

function renderProfile(){
  const m=manager(selected)||state.managers[0];if(!m)return;selected=m.id;
  $('manager-list').innerHTML=state.managers.map((row)=>'<button class="manager-button '+(row.id===selected?'active':'')+'" data-select="'+escape(row.id)+'" aria-pressed="'+(row.id===selected)+'"><strong>'+escape(row.name)+'</strong><span>'+escape(row.person)+'</span></button>').join('');
  $('profile-name').textContent=m.name;$('profile-person').textContent=m.person+' · CIK '+m.cik;
  $('profile-note').textContent=m.note;
  $('watch-manager').textContent=watched('manager:'+m.id)?'Unwatch filer':'Watch filer';
  const snapshot=state.snapshots[m.id];
  if(!snapshot){
    $('profile-meta').innerHTML=meta('Holdings as of','Unavailable')+meta('Filed','Unavailable')+meta('Retrieved','Unavailable')+meta('Coverage','No snapshot');
    $('holdings-table').innerHTML=empty(6,'No holdings snapshot. Check source status or import an original 13F information table.');
    $('holdings-note').textContent='Unavailable is not a zero position.';
    $('profile-source').innerHTML='<p>'+link(m.source_url,'Filing entity source')+'</p>';return;
  }
  $('profile-meta').innerHTML=meta('Holdings as of',dateLabel(snapshot.period_end))+meta('Filing published',dateLabel(snapshot.filing_date))+meta('Last retrieved',timeLabel(snapshot.retrieved_at))+meta('Coverage',snapshot.review_required?'Amendment review required':snapshot.coverage==='partial'?'Partial reference':'Complete comparable SH table');
  const query=$('stock-search').value.trim().toLowerCase();
  const only=$('watched-only').checked;
  const rows=snapshot.holdings.filter((h)=>(!query||[h.issuer,h.ticker,h.cusip].some((v)=>String(v||'').toLowerCase().includes(query)))&&(!only||watched('stock:'+h.key)));
  $('holdings-table').innerHTML=rows.map((h)=>{
    const activity=h.reported_activity==='Buy'?'Provider: newly disclosed':h.reported_activity?'Provider: '+h.reported_activity:'Not supplied';
    return '<tr><td class="name-cell"><strong>'+escape(h.ticker||h.cusip||'Security')+'</strong><small>'+escape(h.issuer)+'</small></td><td>'+Number(h.weight_pct).toFixed(2)+'%</td><td>'+numeric(h.quantity)+'</td><td>'+money(h.value_usd)+'</td><td>'+escape(activity)+'</td><td><button class="small" data-watch-stock="'+escape(h.key)+'">'+(watched('stock:'+h.key)?'Saved':'Watch')+'</button></td></tr>';
  }).join('')||empty(6,'No holdings match these filters.');
  $('holdings-note').textContent=snapshot.holdings.length+' of '+snapshot.reported_positions+' reported positions shown; '+rows.length+' match filters. '+snapshot.weight_basis+'. Dollar displays are rounded period-end values, not purchase prices.';
  const status=state.statuses[m.id];
  $('profile-source').innerHTML='<p>'+link(snapshot.source_url,snapshot.provider==='dataroma_reference'?'DATAROMA reference excerpt':'Disclosure source')+' · '+link(m.source_url,'Filing entity')+'</p><p>'+escape(snapshot.note)+'</p>'+(snapshot.source_sha256?'<p>Source SHA-256: <code>'+escape(snapshot.source_sha256)+'</code></p>':'')+(status?.notes?.length?'<p>'+escape(status.notes.join(' '))+'</p>':'');
}

function renderDisclosures(){
  const labels={newly_disclosed:'Newly disclosed',no_longer_disclosed:'No longer disclosed',increased_shares:'Increased shares',reduced_shares:'Reduced shares'};
  $('changes-table').innerHTML=state.changes.map((c)=>'<tr><td class="name-cell">'+escape(manager(c.manager_id)?.name||c.manager_id)+'</td><td class="name-cell">'+escape(c.ticker||c.issuer)+'</td><td>'+escape(labels[c.kind])+'</td><td>'+numeric(c.quantity_change)+'</td><td>'+dateLabel(c.period_end)+'</td><td>'+dateLabel(c.filing_date)+'</td><td>'+link(c.source_url,'Filing')+'</td></tr>').join('')||empty(7,'No comparable full adjacent-period snapshots. Partial references never generate inferred buys or exits.');
  $('transactions-table').innerHTML=state.transactions.map((r)=>'<tr><td class="name-cell">'+escape(r.owners.map((o)=>o.name).join(', '))+'</td><td>'+escape(r.ticker||r.issuer)+'</td><td>'+escape(r.kind)+'</td><td>'+numeric(r.quantity)+'</td><td>'+(r.reported_price===null?'Unknown':numeric(r.reported_price))+'</td><td>'+dateLabel(r.transaction_date)+'</td><td>'+dateLabel(r.filing_date)+'</td><td>'+link(r.source_url,'Form 4')+'</td></tr>').join('')||empty(8,'No matching Form 4 purchases/sales available. A blocked connector or missing filing is not evidence of no trading. XML imports remain available.');
}

function renderSources(){
  $('sources-table').innerHTML=state.managers.map((m)=>{
    const s=state.statuses[m.id]||{};
    return '<tr><td class="name-cell">'+escape(m.name)+'</td><td>'+escape(s.sec||'Not checked')+'</td><td>'+escape(s.reference||'Not checked')+'</td><td>'+escape(timeLabel(s.checked_at))+'</td><td class="status-details">'+escape((s.notes||[]).join(' ')||'Saved records are available; no successful live check is asserted.')+'</td></tr>';
  }).join('');
  const old=$('import-manager').value;
  $('import-manager').innerHTML=state.managers.map((m)=>'<option value="'+escape(m.id)+'">'+escape(m.name)+'</option>').join('');
  $('import-manager').value=state.managers.some((m)=>m.id===old)?old:selected;
}

function render(data){
  state=data;
  if(!manager(selected))selected=state.managers[0]?.id;
  renderPerformance();renderProfile();renderWatchlist();renderDisclosures();renderSources();
  const failed=Object.values(state.statuses).filter((s)=>s.sec==='unavailable').length;
  $('sync-label').textContent=!state.network_enabled?'Offline mode · saved records and manual imports':state.sync.running?'Checking sources in background…':failed?'SEC unavailable for '+failed+' filers · last-known source records retained':'Saved records · public-source refresh every '+Math.round(state.refresh_interval_seconds/60)+' minutes';
  $('sync-time').textContent=state.sync.error||('Last refresh: '+timeLabel(state.sync.last_finished));
}

function showView(view){
  document.querySelectorAll('.tab').forEach((tab)=>{const active=tab.dataset.view===view;tab.classList.toggle('active',active);tab.setAttribute('aria-pressed',String(active));});
  for(const name of ['investors','disclosures','sources'])$(name+'-view').hidden=name!==view;
}
document.querySelectorAll('.tab').forEach((button)=>button.addEventListener('click',()=>showView(button.dataset.view)));
for(const id of ['manager-list','performance-table'])$(id).addEventListener('click',(event)=>{const button=event.target.closest('[data-select]');if(button){selected=button.dataset.select;renderProfile();}});
$('performance-group').addEventListener('change',(event)=>{groupId=event.target.value;renderPerformance();});
$('stock-search').addEventListener('input',()=>{if(state)renderProfile();});
$('watched-only').addEventListener('change',()=>{if(state)renderProfile();});
$('refresh-button').addEventListener('click',()=>task(async()=>{const r=await api('/api/refresh',{});message(r.message);render(await api('/api/state'));}));
$('watch-manager').addEventListener('click',()=>{if(!state)return;const m=manager(selected);task(async()=>{await api('/api/watch',{key:'manager:'+m.id,kind:'manager',label:m.name,remove:watched('manager:'+m.id)});render(await api('/api/state'));});});
$('holdings-table').addEventListener('click',(event)=>{
  const button=event.target.closest('[data-watch-stock]');if(!button||!state)return;
  const h=state.snapshots[selected].holdings.find((row)=>row.key===button.dataset.watchStock);
  task(async()=>{await api('/api/watch',{key:'stock:'+h.key,kind:'stock',label:(h.ticker||h.cusip)+' · '+h.issuer,remove:watched('stock:'+h.key)});render(await api('/api/state'));});
});
$('watchlist').addEventListener('click',(event)=>{
  const button=event.target.closest('[data-remove-watch]');if(!button)return;
  const record=state.watchlist.find((w)=>w.key===button.dataset.removeWatch);
  task(async()=>{await api('/api/watch',{...record,remove:true});render(await api('/api/state'));});
});
$('manager-form').addEventListener('submit',(event)=>{
  event.preventDefault();const body=Object.fromEntries(new FormData(event.target));
  task(async()=>{await api('/api/managers',body);event.target.reset();render(await api('/api/state'));message('Filing entity added. Check sources or import its XML; expertise and performance are unverified.');});
});
$('import-kind').addEventListener('change',(event)=>{$('period-field').hidden=event.target.value!=='13F';});
$('xml-form').addEventListener('submit',(event)=>{
  event.preventDefault();const body=Object.fromEntries(new FormData(event.target));const file=$('xml-file').files[0];
  task(async()=>{if(!file||file.size>7_000_000)throw new Error('Select an XML file smaller than 7 MB.');body.content=await file.text();const result=await api('/api/import/xml',body);render(await api('/api/state'));message(result.message+'. Imported source identity is user supplied.');});
});
$('performance-form').addEventListener('submit',(event)=>{
  event.preventDefault();const file=$('performance-file').files[0];
  task(async()=>{if(!file||file.size>2_000_000)throw new Error('Select a CSV smaller than 2 MB.');const result=await api('/api/import/performance',{csv:await file.text()});render(await api('/api/state'));message(result.message+'. Verify all cited sources.');});
});
task(async()=>render(await api('/api/state')));
setInterval(async()=>{if(busy||document.hidden)return;try{render(await api('/api/state'));}catch{$('sync-label').textContent='Dashboard connection unavailable; the displayed records have not been refreshed.';}},15000);
