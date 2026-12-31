const el=id=>document.getElementById(id)
const log=async()=>Object.values(await chrome.storage.local.get(null)).sort((a,b)=>a.time-b.time)
async function run(action){
  const [tab]=await chrome.tabs.query({currentWindow:true,active:true})
  const url=new URL(tab.url)
  if(url.origin!=='https://gbotai.org'||!/^\/chart\/?$/.test(url.pathname))throw Error('Open the GBOTai chart first.')
  if(action==='select'){
    const pair=el('pair').value.trim()
    if(pair)await chrome.storage.session.set({pair})
    if(!(await chrome.storage.session.get('pair')).pair)throw Error('Enter the pairing code')
  }
  const key='watch-'+tab.id
  if(action==='select') await chrome.storage.session.set({[key]:true})
  else await chrome.storage.session.remove(key)
  await chrome.scripting.executeScript({target:{tabId:tab.id},files:action==='select'?['parser.js','select.js']:['stop.js']})
  window.close()
}
for(const action of ['select','stop'])el(action).onclick=()=>run(action).catch(e=>el('status').textContent=e.message)
el('save').onclick=async()=>{
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([JSON.stringify(await log(),null,2)],{type:'application/json'}))
  a.download='GBOTai_observations.json'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}
el('clear').onclick=async()=>{
  if(confirm('Delete all locally stored observations?')){await chrome.storage.local.clear();el('status').textContent='Cleared'}
}
log().then(rows=>el('status').textContent=rows.length+' local records. Keep the chart open.')
