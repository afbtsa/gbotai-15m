(()=>{
 if(location.origin!=='https://gbotai.org'||!/^\/chart\/?$/.test(location.pathname))return
 if(globalThis.gbotWatching)return
 globalThis.gbotWatching=true
 const badge=document.createElement('div')
 badge.style.cssText='position:fixed;bottom:6px;left:6px;padding:10px;background:#064534;color:white;z-index:2147483647;font:14px system-ui;pointer-events:none'
 document.body.appendChild(badge)
 const seen=new Map()
 const born=Date.now()
 let stopped=false,pulseAt=0,busy=false,lastPulse=''
 function show(t){if(!stopped)badge.textContent='Paper only • '+t}
 function stop(){globalThis.gbotWatching=false;stopped=true;clearInterval(timer);badge.remove()}
 globalThis.stopGBOTLog=stop
 async function heartbeat(asset){
   pulseAt=Date.now()
   try{
     const r=await chrome.runtime.sendMessage({type:'pulse',data:{asset}})
     lastPulse=r.status==='Connected'?'':r.status
   }catch{lastPulse='Recorder unreachable'}
 }
 async function check(){
   if(!chrome.runtime.id||!/^\/chart\/?$/.test(location.pathname)){stop();return}
   if(busy||stopped)return
   const text=document.body.innerText,s=globalThis.parseLock(text)
   const titles=[...text.matchAll(/\b(BTC|XRP|ETH|SOL|BNB|ZEC)\s+15[-‐‑–— ]minute call\b/gi)]
   const asset=titles.length===1?titles[0][1].toUpperCase():null
   const ms=Date.now(),start=Math.floor(ms/900000)*900
   if(asset&&ms-pulseAt>=5000)heartbeat(asset)
   for(const [key,item] of seen)if(item.start!==start)seen.delete(key)
   if(!s){show(lastPulse||'Waiting for one locked 15m card');return}
   const key=s.asset+'-'+start
   const label=s.asset+' '+s.side+' '+s.confidence+'%'
   if(Math.abs(start+900-s.left-ms/1000)>3){show('Round clock mismatch');return}
   let item=seen.get(key)
   if(!item){
     const age=900-s.left-s.lock
     item={start,tries:0,next:0,lock:s.lock,side:s.side,confidence:s.confidence,threshold:s.threshold,
           prior:ms-born<2000||age>10||age< -1}
     seen.set(key,item)
   }
   if(item.done){show(lastPulse||label+' • '+item.status);return}
   if(ms<item.next)return
   busy=true
   try{
     const changed=['lock','side','confidence','threshold'].some(k=>s[k]!==item[k])
     let status='Already locked or stale'
     if(changed)status='Conflicting lock blocked'
     else if(!item.prior&&ms/1000-start-s.lock<=10){
       let r
       item.tries++
       try{r=await chrome.runtime.sendMessage({type:'lock',data:{...s,start,ms}})}
       catch{r={status:'Recorder unreachable',retry:true}}
       if(!r||r.retry){
         if(item.tries<5){
           item.next=Date.now()+Math.min(1500,250*2**(item.tries-1))
           show('Retrying '+label)
           return
         }
         status='Delivery failed'
       }else status=r.status
     }
     item.done=true;item.status=status
     show(label+' • '+status)
     try{await chrome.runtime.sendMessage({type:'observation',data:{...s,start,time:ms,status,attempts:item.tries}})}
     catch{show('Local log unavailable')}
   }finally{busy=false}
 }
 const timer=setInterval(check,500)
 check()
})()
