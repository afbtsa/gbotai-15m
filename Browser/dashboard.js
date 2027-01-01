'use strict'
const el=id=>document.getElementById(id)
const text=(id,value)=>{el(id).textContent=value}
const money=n=>Number(n).toLocaleString('en-US',{style:'currency',currency:'USD'})
const cents=p=>p==null?'—':Number((100*p).toFixed(2))+'¢'
const tone=n=>n>0?'pos':n<0?'neg':''
const two=n=>String(n).padStart(2,'0')
const symbol={BTC:'₿',ETH:'♦',SOL:'≡',XRP:'X',ZEC:'Z',BNB:'◇'}
const ct=new Intl.DateTimeFormat('en-US',{timeZone:'America/Chicago',hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'})
const roundCT=new Intl.DateTimeFormat('en-US',{timeZone:'America/Chicago',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'})
const time=t=>ct.format(t*1000)
function review(calls){
 const holds=calls.filter(c=>c.target===null&&c.qty>0&&c.initial_cost!=null)
 const open=holds.filter(c=>c.status==='open')
 const expensive=open.filter(c=>c.confidence*c.qty<=100*Number(c.initial_cost)+1e-8)
 text('entryReview',open.length?'Open positions at or above model confidence after fees · '+expensive.length+'/'+open.length+
   (expensive.length?' · '+expensive.map(c=>c.asset+' '+c.confidence+'% vs '+(100*c.initial_cost/c.qty).toFixed(2)+'% break-even').join(' · '):''):'No open hold-to-settlement trades.')
 const closed=holds.filter(c=>c.status==='settled'&&c.net!=null)
 const net=closed.reduce((v,c)=>v+Number(c.net),0)
 text('outcomes','Recent activity only · '+closed.length+' settled holds · '+closed.filter(c=>Number(c.net)>0).length+' profitable · '+(closed.length?money(net):'No results yet'))
}
let state, filter='Recent'
function cell(tr,value,cls=''){
 const td=tr.insertCell()
 const col=td.cellIndex
 if(col>=2)td.dataset.name=tr.closest("table").tHead.rows[0].cells[col].textContent
 td.textContent=value
 td.className=value==='—'?'muted':cls
 return td
}
function render(){
 const {wallet:w,account:acc,calls,assets,now,quotes,pulses}=state
 const start=Math.floor(now/900)*900
 const left=900-Math.floor(now-start)
 text('timer',two(Math.floor(left/60))+':'+two(left%60))
 text('clock',time(now)+' CT')
 text('cash',money(acc.available_usd))
 text('equity','Starting cash '+money(w.seed))
 text('pnl',money(w.realized));el('pnl').className=tone(+w.realized)
 text('risk',money(w.risk))
 const hold=state.settlementOnly, guard=state.guard
 text('policy',guard?'Paper · Hold to settlement · Confidence must exceed break-even by more than '+guard.points+' points · Daily net loss limit '+state.daily+'% of opening equity at 00:00 UTC · No stop or target':hold?'Paper · Hold to settlement · Entry cap and risk limits off · No take profit':'Polymarket US · 93¢ target · No automatic stop')
 text('riskcap',guard?'Limit '+state.maxOpen+'% · '+money((+acc.available_usd + +w.risk)*state.maxOpen/100):hold?'No exposure cap':'Limit '+money(w.opening*state.maxOpen/100))
 const showSize=hold&&state.mode==='percent'
 text('budgetLabel',showSize?'Next entry budget':'Daily risk left')
 text('budget',guard?money(guard.budget):showSize?money(Math.floor(acc.available_usd*state.percent+1e-8)/100):hold?'Off':money(Math.max(0,w.opening*state.daily/100-w.loss-w.risk)))
 text('daily',guard?state.percent+'% of free cash · Limited by '+guard.limited:showSize?state.percent+'% of free cash incl. fees':hold?'Available cash only':'Resets at 00:00 UTC')
 text('mode','Sizing · '+state.mode+'   /   No orders sent')
 text('halt',state.halted?'Resume entries':'Pause entries')
 el('halt').disabled=busy
 el('halt').className=state.halted?'pos':'neg'
 review(calls)
 const missing=[],delayed=[]
 let watched=0,fresh=0
 el('markets').replaceChildren()
 for(const a of assets){
   const q=quotes[a],age=q?Math.max(0,now-q.time):Infinity
   const live=age<8&&q.start===start, ok=now-(pulses[a]||0)<15
   if(live)fresh++;else delayed.push(a)
   if(ok)watched++;else missing.push(a)
   const c=calls.find(x=>x.asset===a&&x.start===start)
   const tr=el('markets').insertRow()
   const td=cell(tr,a)
   const icon=document.createElement('span');icon.className='coin '+a;icon.textContent=symbol[a];td.prepend(icon)
   cell(tr,ok?'Watching':pulses[a]?'Silent':'Not paired',ok?'dot pos':'dot muted')
   cell(tr,live?cents(q.ask):'—')
   cell(tr,live&&q.bid!=null?cents(1-q.bid):'—')
   cell(tr,c?c.side+'  '+c.confidence+'%':'—',c?.side==='UP'?'pos':'neg')
   cell(tr,cents(c?.entry))
   cell(tr,c&&live&&c.status==='open'?cents(c.side==='UP'?q.bid:q.ask!=null?1-q.ask:null):'—')
   cell(tr,q?Math.floor(age)+'s':'—',live?'muted':'warn')
 }
 text('feed',fresh+'/6 feeds current')
 el('feed').className='dot '+(fresh===6?'pos':'warn')
 text('watched',watched+' of 6 charts connected')
 const settling=calls.filter(c=>c.status==='open'&&c.start+900<=now)
 const msg=[guard&&+guard.budget<=0?'No entry budget remaining under the '+guard.limited+' limit.':'',state.halted?'Emergency pause active. Open positions still exit.':'',state.error,
  state.paused?'New entries paused.':'',
  missing.length?'No recent chart signal from '+missing.join(', ')+'. Check pairing and tabs.':'',
  delayed.length?'Delayed quotes for '+delayed.join(', ')+'.':'',
  settling.length?'New entries blocked pending settlement for '+settling.map(x=>x.asset).join(', ')+'.':''
 ].filter(Boolean).join(' ')
 el('notice').hidden=!msg;text('notice',msg)
 const body=el('activity')
 body.replaceChildren()
 for(const c of calls){
   if(filter==='Open'&&c.status!=='open'||filter==='Skipped'&&c.status!=='skipped')continue
   const tr=body.insertRow()
   cell(tr,roundCT.format(c.start*1000),'muted')
   cell(tr,c.asset+' '+c.side,c.side==='UP'?'pos':'neg')
   cell(tr,c.confidence+'%');cell(tr,c.qty?((c.remaining??(c.status==='open'?c.qty:0))+' / '+c.qty):'—');cell(tr,cents(c.entry));cell(tr,cents(c.fills?.at(-1)?.price??c.exit))
   const status=c.reason||({waiting:'Awaiting quote',target:'Target hit',settled:'Settled',open:c.start+900<=now?'Settling':hold?'Hold to settlement':c.fills?.length?'Partial · 93¢':'Open · 93¢'})[c.status]||c.status
   cell(tr,status,c.reason?'warn':c.status==='target'?'pos':'')
   cell(tr,c.net==null?'—':money(c.net),tone(+c.net))
 }
 if(!body.rows.length)cell(body.insertRow(),'No matching calls yet','empty').colSpan=8
}
for(const b of document.querySelectorAll('#tabs button'))b.onclick=()=>{
 filter=b.textContent
 for(const other of document.querySelectorAll('#tabs button'))other.setAttribute('aria-pressed',String(b===other))
 if(state)render()
}
let busy=false
el('halt').onclick=async()=>{
 if(!state||busy)return
 const halted=!state.halted
 if(!halted&&!confirm('Allow new paper entries again?'))return
 busy=true
 el('halt').disabled=true
 try{
  const response=await fetch('/halt',{method:'POST',headers:{'Content-Type':'application/json','X-Desk':'paper'},
    body:JSON.stringify({halted}),signal:AbortSignal.timeout(3500)})
  if(!response.ok)throw Error()
  if(state){state.halted=halted;render()}
 }catch{alert('Change unconfirmed. Check the recorder and pause status.')}
 finally{busy=false;el('halt').disabled=!state}
}
async function poll(){
 try{
   const r=await fetch('/state',{cache:'no-store',signal:AbortSignal.timeout(3500)})
   if(!r.ok)throw Error()
   state=await r.json();render()
 }catch{
   state=null;el('halt').disabled=true
   text('feed','Disconnected');el('feed').className='dot neg'
   text('notice','Recorder unavailable. Values are frozen. Reconnecting…')
   el('notice').hidden=false;text('timer','--:--')
   el('markets').replaceChildren()
 }finally{setTimeout(poll,1000)}
}
poll()
