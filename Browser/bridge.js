const chart=/^https:\/\/gbotai\.org\/chart\/?(?:[?#]|$)/
chrome.runtime.onMessage.addListener((msg,sender,reply)=>{
 if(sender.id!==chrome.runtime.id||!chart.test(sender.url||'')||!['lock','pulse'].includes(msg.type))return
 ;(async()=>{
    const {pair}=await chrome.storage.session.get('pair')
    if(!pair)return reply({status:'Pair first'})
    const res=await fetch('http://127.0.0.1:18493/'+msg.type,{method:'POST',redirect:'error',credentials:'omit',headers:{'Content-Type':'application/json','X-Pair':pair},body:JSON.stringify(msg.data),signal:AbortSignal.timeout(1600)})
    const data=await res.json()
    reply({...data,retry:res.status>=500})
 })().catch(()=>reply({status:'Check local paper bridge',retry:true}))
 return true
})
// activeTab grants are limited to tabs selected by the user on the same origin.
chrome.tabs.onUpdated.addListener(async(id,info,tab)=>{
 if(info.status!=='complete'||!chart.test(tab.url||''))return
 const key='watch-'+id
 if(!(await chrome.storage.session.get(key))[key])return
 try{await chrome.scripting.executeScript({target:{tabId:id},files:['parser.js','select.js']})}
 catch{console.warn('Reopen Watch this chart to grant access.')}
})
chrome.tabs.onRemoved.addListener(id=>chrome.storage.session.remove('watch-'+id))
