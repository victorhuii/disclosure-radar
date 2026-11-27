const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const html=fs.readFileSync('web/index.html','utf8');
const source=fs.readFileSync('web/app.js','utf8');
const managers=JSON.parse(fs.readFileSync('data/managers.json','utf8'));
const snapshots=Object.fromEntries(JSON.parse(fs.readFileSync('data/reference-excerpts.json','utf8')).map((s)=>[s.manager_id,s]));
const performance=JSON.parse(fs.readFileSync('data/performance.json','utf8'));
const records=performance.filter((r)=>r.end_date==='2025-12-31'&&r.metric==='fund_nav_return').sort((a,b)=>b.return_pct-a.return_pct).map((r,i)=>({...r,rank:i+1}));
const data={managers,snapshots,changes:[],transactions:[],performance,performance_groups:[{id:'2025-net',start_date:'2025-01-01',end_date:'2025-12-31',metric:'fund_nav_return',fee_basis:'net',currency:'USD',records}],statuses:{},watchlist:[],sync:{running:false,last_finished:null},network_enabled:false,refresh_interval_seconds:900};
function harness(){
  const nodes=new Map();
  const element=(id)=>({id,value:'',innerHTML:'',textContent:'',disabled:false,hidden:false,checked:false,dataset:{},classList:{add(){},remove(){},toggle(){}},setAttribute(){},addEventListener(){}});
  for(const m of html.matchAll(/\bid="([^"]+)"/g))nodes.set(m[1],element(m[1]));
  const tabs=['investors','disclosures','sources'].map((view)=>({...element(view),dataset:{view}}));
  const context=vm.createContext({console,URL,setInterval(){},document:{getElementById(id){assert.ok(nodes.has(id),'missing HTML ID '+id);return nodes.get(id);},querySelectorAll(s){return s==='.tab'?tabs:[...nodes.values()];},body:element('body')},fetch:async()=>({ok:true,json:async()=>structuredClone(data)})});
  vm.runInContext(source,context);return {nodes,context};
}
test('sourced partial holdings render without invented filing dates or trades',async()=>{
  const h=harness();await new Promise(setImmediate);
  assert.match(h.nodes.get('holdings-table').innerHTML,/UBER/);
  assert.match(h.nodes.get('profile-meta').innerHTML,/Unavailable/);
  assert.match(h.nodes.get('profile-meta').innerHTML,/Partial reference/);
  assert.match(h.nodes.get('changes-table').innerHTML,/No comparable full/);
  assert.match(h.nodes.get('performance-note').textContent,/2 of 4/);
  assert.equal(h.nodes.get('refresh-button').disabled,false);
});
test('search and watch-only filters work',async()=>{
  const h=harness();await new Promise(setImmediate);
  h.nodes.get('stock-search').value='UBER';vm.runInContext('renderProfile()',h.context);
  assert.match(h.nodes.get('holdings-table').innerHTML,/UBER/);
  assert.doesNotMatch(h.nodes.get('holdings-table').innerHTML,/NFLX/);
  h.nodes.get('watched-only').checked=true;vm.runInContext('renderProfile()',h.context);
  assert.match(h.nodes.get('holdings-table').innerHTML,/No holdings match/);
});
test('unsafe text and links cannot become executable markup',async()=>{
  const h=harness();await new Promise(setImmediate);
  h.context.bad=structuredClone(data);
  h.context.bad.snapshots.pershing.holdings[0].issuer='<img src=x onerror=alert(1)>';
  h.context.bad.snapshots.pershing.source_url='javascript:alert(1)';
  vm.runInContext('render(bad)',h.context);
  assert.doesNotMatch(h.nodes.get('holdings-table').innerHTML,/<img/);
  assert.match(h.nodes.get('holdings-table').innerHTML,/&lt;img/);
  assert.doesNotMatch(h.nodes.get('profile-source').innerHTML,/href="javascript/);
});
test('API errors restore controls and keep the last rendered data',async()=>{
  const h=harness();await new Promise(setImmediate);
  const before=h.nodes.get('holdings-table').innerHTML;
  h.context.fetch=async()=>({ok:false,json:async()=>({error:'source unavailable'})});
  await vm.runInContext("task(async()=>{await api('/api/refresh',{})})",h.context);
  assert.equal(h.nodes.get('message').className,'error');
  assert.equal(h.nodes.get('holdings-table').innerHTML,before);
  assert.equal(h.nodes.get('refresh-button').disabled,false);
});
