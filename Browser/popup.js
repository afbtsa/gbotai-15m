const el=id=>document.getElementById(id)
const origin={origins:['https://gbotai.org/*']}
const local=chrome.storage.local
const trusted=local.setAccessLevel({accessLevel:'TRUSTED_CONTEXTS'})
const manifest=chrome.runtime.getManifest()
function offerReload(){
 el('select').textContent='Reload extension'
 el('select').onclick=()=>chrome.runtime.reload()
 el('status').textContent='Chrome loaded v'+manifest.version+'. Reload, then reopen this popup and click Pair & watch all charts.'
}
async function observations(){
 await trusted
 return Object.entries(await local.get(null)).filter(([k])=>/^(BTC|ETH|SOL|ZEC|XRP|BNB)-\d+$/.test(k))
}
async function connect(){
 if(!await chrome.permissions.request(origin))throw Error('Allow GBOTai site access to reconnect.')
 await trusted
 let pair=el('pair').value.trim()
 if(!pair){
  try{
   const file=await fetch(chrome.runtime.getURL('connect.local.key'),{cache:'no-store'})
   if(file.ok)pair=(await file.text()).trim()
  }catch{}
 }
 pair=pair||(await local.get('pair')).pair
 if(!pair||!/^([0-9a-f]{32})$/.test(pair))throw Error('Run Connect G Bot.bat again and click Pair while it is open.')
 const res=await fetch('http://127.0.0.1:18493/pair',{method:'POST',redirect:'error',credentials:'omit',headers:{'Content-Type':'application/json','X-Pair':pair},body:'{}',signal:AbortSignal.timeout(3000)})
 if(!res.ok||(await res.json()).status!=='Paired')throw Error('Check the pairing code.')
 await local.set({pair})
 el('pair').value=''
 const r=await chrome.runtime.sendMessage({type:'resume'})
 el('status').textContent=r?.ok?'Paired. Check connected charts on the paper dashboard.':'Paired. Refresh the chart tabs.'
}
async function disconnect(){
 await trusted
 await local.remove('pair')
 const tabs=await chrome.tabs.query({url:origin.origins})
 await Promise.allSettled(tabs.filter(t=>/^https:\/\/gbotai\.org\/chart\/?(?:[?#]|$)/.test(t.url)).map(t=>chrome.scripting.executeScript({target:{tabId:t.id},files:['stop.js']})))
 await chrome.permissions.remove(origin)
 el('status').textContent='Pairing forgotten.'
}
el('select').onclick=()=>connect().catch(e=>{
 if(/only permissions specified in the manifest/i.test(e.message))return offerReload()
 el('status').textContent=e.message
})
el('stop').onclick=()=>disconnect().catch(e=>el('status').textContent=e.message)
el('save').onclick=async()=>{
 const rows=(await observations()).map(([,v])=>v).sort((a,b)=>a.time-b.time)
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([JSON.stringify(rows,null,2)],{type:'application/json'}))
 a.download='GBOTai_observations.json'
 a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}
el('clear').onclick=async()=>{
 if(confirm('Delete locally stored observations?')){await local.remove((await observations()).map(([k])=>k));el('status').textContent='Cleared'}
}
if(!manifest.optional_host_permissions?.includes(origin.origins[0])){
 offerReload()
}else trusted.then(()=>local.get('pair')).then(({pair})=>{el('status').textContent=pair?'Pairing saved on this device.':'Ready to pair.'})
