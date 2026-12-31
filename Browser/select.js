(()=>{
 if(location.origin!=='https://gbotai.org'||!/^\/chart\/?$/.test(location.pathname))return
 globalThis.stopGBOTLog?.()
 const badge=document.createElement('div')
 badge.style.cssText='position:fixed;bottom:6px;left:6px;padding:10px;background:#064534;color:white;z-index:2147483647;font:14px system-ui;pointer-events:none'
 document.body.appendChild(badge)
 const seen=new Set()
 const born=Date.now()
 function show(t){badge.textContent='Paper only • '+t}
 function stop(){clearInterval(timer);badge.remove()}
 globalThis.stopGBOTLog=stop
 async function check(){
   if(!/^\/chart\/?$/.test(location.pathname)){stop();return}
   const s=globalThis.parseLock(document.body.innerText)
   if(!s){show('Waiting for one locked 15m card');return}
   const ms=Date.now(),start=Math.floor(ms/900000)*900
   const key=s.asset+'-'+start
   if(seen.has(key))return
   if(Math.abs(start+900-s.left-ms/1000)>3){show('Round clock mismatch');return}
   seen.add(key)
   const label=s.asset+' '+s.side+' '+s.confidence+'%'
   const age=900-s.left-s.lock
   const prior=ms-born<2000||age>10||age< -1
   let status='Already locked or stale'
   if(!prior){
     try{status=(await chrome.runtime.sendMessage({type:'lock',data:{...s,start,ms}})).status}
     catch{status='No response from bridge'}
   }
   show(label+' • '+status)
   try{await chrome.storage.local.set({[key]:{...s,start,time:ms,status}})}
   catch{show('Local log unavailable')}
 }
 const timer=setInterval(check,500)
 check()
})()
