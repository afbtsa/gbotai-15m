const assert=require('node:assert/strict')
const vm=require('node:vm'),fs=require('node:fs')
const code='a'.repeat(32)
let data={'BTC-900':{time:1,status:'prior'}},access=false,level,urls=[],exported
const nodes={pair:{}},url='https://gbotai.org/chart'
const tabs=Array.from({length:6},(_,id)=>({id,url}))
tabs.push({id:7,url:url+'s'},{id:8,url,incognito:true},{id:9,url,discarded:true})
const event=()=>({addListener(fn){this.fire=fn}})
let manifest=JSON.parse(fs.readFileSync('Browser/manifest.json')),reloads=0
const chrome={
 storage:{local:{
  setAccessLevel:async o=>{level=o.accessLevel},
  set:async o=>Object.assign(data,o),
  get:async key=>key?{[key]:data[key]}:{...data},
  remove:async keys=>{for(const k of [].concat(keys))delete data[k]}
 }},
 permissions:{request:async()=>access,contains:async()=>access,remove:async()=>{access=false}},
 runtime:{getManifest:()=>manifest,reload:()=>reloads++,id:'self',getURL:p=>'chrome-extension://self/'+p,onStartup:event(),onInstalled:event(),onMessage:event(),
 sendMessage:msg=>new Promise(reply=>chrome.runtime.onMessage.fire(msg,{id:'self',url:chrome.runtime.getURL('popup.html')},reply))},
 tabs:{query:async()=>tabs,onUpdated:event()},
 scripting:{executeScript:async req=>urls.push(req.target.tabId)}
}
const fetch=async(path,args)=>path===chrome.runtime.getURL("connect.local.key")?{ok:true,text:async()=>code}:({ok:args.headers['X-Pair']===code,json:async()=>({status:'Paired'})})
const document={getElementById:id=>nodes[id]??={value:''},createElement:()=>({click(){}})}
function run(name){
 vm.runInNewContext(fs.readFileSync('Browser/'+name+'.js','utf8'),{chrome,document,fetch,AbortSignal,console,confirm:()=>true,
  Blob,URL:{createObjectURL:b=>{exported=b}},setTimeout:()=>{}})
}
async function test(){
 run('bridge');run('popup')
 nodes.pair.value=code
 await nodes.select.onclick()
 assert.equal(data.pair,undefined)
 access=true
 nodes.pair.value='b'.repeat(32)
 await nodes.select.onclick()
 assert.equal(data.pair,undefined)
 nodes.pair.value=code
 await nodes.select.onclick()
 assert.equal(level,'TRUSTED_CONTEXTS')
 assert.equal(data.pair,code)
 assert.deepEqual(urls,[0,1,2,3,4,5])
 urls=[]
 run('bridge')
 await chrome.runtime.onStartup.fire()
 assert.deepEqual(urls,[0,1,2,3,4,5])
 await nodes.save.onclick()
 assert.deepEqual(JSON.parse(await exported.text()),[data['BTC-900']])
 await nodes.clear.onclick()
 assert.deepEqual(Object.keys(data),['pair'])
 await nodes.stop.onclick()
 assert.equal(data.pair,undefined)
 urls=[]
 await chrome.runtime.onStartup.fire()
 assert.deepEqual(urls,[])
 const trigger=()=>chrome.tabs.onUpdated.fire(11,{status:'complete'},{url:'http://127.0.0.1:18493/#connect'})
 await trigger()
 assert.equal(data.pair,undefined)
 access=true
 await nodes.select.onclick()
 assert.equal(data.pair,code)
 urls=[]
 data.pair='b'.repeat(32)
 await trigger()
 assert.equal(data.pair,code)
 assert.deepEqual(urls,[0,1,2,3,4,5])
 const request=chrome.permissions.request
 chrome.permissions.request=async()=>{throw Error('Only permissions specified in the manifest may be requested.')}
 await nodes.select.onclick()
 assert.equal(nodes.select.textContent,'Reload extension')
 await nodes.select.onclick()
 assert.equal(reloads,1)
 chrome.permissions.request=request
 manifest={version:'2.4.1'}
 run('popup')
 assert.match(nodes.status.textContent,/2.4.1/)
 await nodes.select.onclick()
 assert.equal(reloads,2)
 console.log('Permission, pairing, six-chart restore, export and disconnect passed')
}
test().catch(e=>{console.error(e);process.exitCode=1})
