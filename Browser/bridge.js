const chart=/^https:\/\/gbotai\.org\/chart\/?(?:[?#]|$)/
const origin={origins:['https://gbotai.org/*']}
const trusted=chrome.storage.local.setAccessLevel({accessLevel:'TRUSTED_CONTEXTS'})
async function paired(){
 await trusted
 return (await chrome.storage.local.get('pair')).pair
}
async function inject(tab){
 if(!chart.test(tab.url||'')||tab.discarded||tab.incognito)return
 await chrome.scripting.executeScript({target:{tabId:tab.id},files:['parser.js','select.js']})
}
async function resume(){
 if(!await paired()||!await chrome.permissions.contains(origin))return
 const tabs=await chrome.tabs.query({url:origin.origins})
 await Promise.allSettled(tabs.map(inject))
}
chrome.runtime.onInstalled.addListener(resume)
chrome.runtime.onStartup.addListener(resume)
chrome.tabs.onUpdated.addListener(async(id,info,tab)=>{
 if(!(info.status==='complete'||info.url)||!chart.test(tab.url||'')||!await paired())return
 try{await inject(tab)}catch{console.warn('Check GBOTai site permission.')}
})
chrome.runtime.onMessage.addListener((msg,sender,reply)=>{
 if(sender.id!==chrome.runtime.id)return
 if(msg.type==='resume'&&sender.url===chrome.runtime.getURL('popup.html')){
  resume().then(()=>reply({ok:true})).catch(()=>reply({ok:false}))
  return true
 }
 if(!chart.test(sender.url||'')||sender.frameId!==0||!sender.tab||sender.tab.incognito||
    !['lock','pulse','observation'].includes(msg.type))return
 ;(async()=>{
    const pair=await paired()
    if(!pair)return reply({status:'Pair first'})
    if(msg.type==='observation'){
      const {asset,start}=msg.data
      if(!/^(BTC|ETH|XRP|BNB|SOL|ZEC)$/.test(asset)||!Number.isSafeInteger(start))return reply({status:'Invalid'})
      await chrome.storage.local.set({[asset+'-'+start]:msg.data})
      return reply({status:'Stored'})
    }
    const res=await fetch('http://127.0.0.1:18493/'+msg.type,{method:'POST',redirect:'error',credentials:'omit',headers:{'Content-Type':'application/json','X-Pair':pair},body:JSON.stringify(msg.data),signal:AbortSignal.timeout(1600)})
    const data=await res.json()
    reply({...data,retry:res.status>=500})
 })().catch(()=>reply({status:'Check local paper bridge',retry:true}))
 return true
})
