const assert=require('node:assert/strict')
require('./Browser/parser.js')
const text='SOL 15-minute call 4:51 left in this round Call confidence · adjustable 70% 75% 80% 85% 90% G BOT’S MOOD Locked in G BOT reached 75% and locked its call for this round. ▼ Down 79% confident Locked call · 8:52 into round Why this call Live chance of Down: 90%. Polymarket 86.5¢'
const card=parseLock(text)
assert.deepEqual(card,{asset:'SOL',side:'DOWN',confidence:79,threshold:75,lock:532,left:291})
const push=parsePush('G BOT · SOL DOWN from GBOTai 79% confident. Locked 8 min into the 15-minute round, about 6 min left.')
assert.deepEqual(push,{asset:'SOL',side:'DOWN',confidence:79,lockMinute:8,leftMinutes:6,entryEligible:false})
assert.equal(900-card.left-card.lock,77)
assert.equal(parseLock(text.replace('15-minute','5-minute')),null)
assert.equal(parseLock(text.replace('Locked call','Best guess')),null)
assert.equal(parseLock(text+' '+text),null)
assert.equal(parseLock(text.replace('Down','Up')).side,'UP')
assert.equal(parseLock(text.replace('90%','99%')).confidence,79)
assert.equal(parseLock(text.replace('8:52','8:75')),null)
assert.equal(parseLock('G BOT · SOL DOWN 79% confident'),null)
console.log('Card and push fixtures passed')
async function monitor(){
 let tick,now=900000
 const logs=[],sent=[]
 Date.now=()=>now
 global.location=new URL('https://gbotai.org/chart')
 global.setInterval=fn=>{tick=fn;return 1}
 global.clearInterval=()=>{tick=null}
 global.document={body:{innerText:text,appendChild:()=>{}},createElement:()=>({style:{},remove(){}})}
 global.chrome={runtime:{id:'fixture',sendMessage:async m=>{if(m.type==='observation'){logs.push({item:m.data});return}
   if(m.type==='pulse')return {status:'Connected'};sent.push(m);return {status:'saved'}}}}
 now=1509000
 require('./Browser/select.js')
 assert.equal(sent.length,0)
 now=2333000
 document.body.innerText=text.replace('4:51','6:07')
 await tick()
 await tick()
 assert.equal(sent.length,1)
 assert.equal(sent[0].data.start,1800)
 assert.equal(sent[0].data.lock,532)
 assert.equal(sent[0].data.confidence,79)
 assert.equal(logs.length,2)
 // A brief bridge outage must not permanently consume the round.
 now=3233000
 let attempts=0
 chrome.runtime.sendMessage=async m=>{
   if(m.type==='observation'){logs.push({item:m.data});return}
   if(m.type==='pulse')return {status:'Connected'}
   if(++attempts===1)throw Error('temporary outage')
   return {status:'Saved for replay'}
 }
 await tick()
 now+=500
 await tick()
 await tick()
 assert.equal(attempts,2)
 assert.equal(Object.values(logs.at(-1))[0].status,'Saved for replay')
 now=4133000
 chrome.runtime.sendMessage=async m=>{
   if(m.type==='observation'){logs.push({item:m.data});return}
   if(m.type==='pulse')return {status:'Connected'}
   attempts++
   return {status:'No response',retry:true}
 }
 await tick()
 now+=11000
 document.body.innerText=text.replace('4:51','5:56')
 await tick()
 assert.equal(attempts,3)
 assert.equal(Object.values(logs.at(-1))[0].status,'Already locked or stale')
 require('./Browser/stop.js')
 assert.equal(tick,null)
 console.log('Watcher test passed')
}
monitor().catch(e=>{console.error(e);process.exitCode=1})
