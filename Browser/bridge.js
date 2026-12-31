chrome.runtime.onMessage.addListener((msg,sender,reply)=>{
 if(sender.id!==chrome.runtime.id||!/^https:\/\/gbotai\.org\/chart\/?(?:[?#]|$)/.test(sender.url||'')||msg.type!=='lock')return
 ;(async()=>{
    const {pair}=await chrome.storage.session.get('pair')
    if(!pair)return reply({status:'Pair first'})
    const res=await fetch('http://127.0.0.1:18493/lock',{method:'POST',redirect:'error',credentials:'omit',headers:{'Content-Type':'application/json','X-Pair':pair},body:JSON.stringify(msg.data),signal:AbortSignal.timeout(4500)})
    reply(await res.json())
 })().catch(()=>reply({status:'Check local paper bridge'}))
 return true
})
