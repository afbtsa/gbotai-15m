'use strict'
const fs=require('fs'),vm=require('vm'),assert=require('assert/strict')
const nodes={},tabs=['Recent','Open','Skipped'].map(textContent=>({textContent,setAttribute(){}}))
const node=id=>nodes[id]??=( {
 rows:[],replaceChildren(){this.rows=[]},
 insertRow(){
  const row={closest:()=>({tHead:{rows:[{cells:Array(8).fill({textContent:'Test'})}]}}),cells:[],insertCell(){
    const td={cellIndex:this.cells.length,dataset:{},closest:()=>({tHead:{rows:[{cells:Array(8).fill({textContent:'Test'})}]}}),prepend(){}}
    this.cells.push(td)
    return td
  }}
  this.rows.push(row)
  return row
 }
})
let halted=false,confirmed=false,refresh
const context={
 document:{getElementById:node,createElement:()=>({}),querySelectorAll:q=>q==='#tabs button'?tabs:[]},
 AbortSignal:{timeout(){}},confirm:()=>confirmed,alert:msg=>assert.fail(msg),
 setTimeout:fn=>{refresh=fn},
 async fetch(route,options){
  if(route==='/halt'){
   assert.equal(options.headers['X-Desk'],'paper')
   halted=JSON.parse(options.body).halted
   return {ok:true}
  }
  return {ok:true,json:async()=>({now:910,settlementOnly:true,mode:'percent',percent:'10',wallet:{seed:100,opening:100,realized:0,risk:0},
    account:{available_usd:'87.52'},daily:3,maxOpen:2,assets:['BTC'],pulses:{},quotes:{},halted,
    calls:[{asset:'BTC',side:'UP',start:900,confidence:81,qty:2,remaining:1,entry:'.4',
            status:'open',net:'.5',fills:[{price:'.93'}]}]})}
 }
}
vm.runInNewContext(fs.readFileSync('Browser/dashboard.js','utf8'),context)
setImmediate(async()=>{
 assert.equal(node('budget').textContent,'$8.75')
 vm.runInNewContext("state.guard={budget:'.45',points:'5',limited:'daily loss'};render()",context)
 assert.equal(node('budget').textContent,'$0.45')
 assert.match(node('policy').textContent,/more than 5 points/)
 assert.match(node('notice').textContent,/BTC/)
 vm.runInNewContext("review([{asset:'SOL',target:null,qty:10,initial_cost:'8.12',confidence:81,status:'open'}])",context)
 assert.match(node('entryReview').textContent,/81.20%/)
 const cells=node('activity').rows[0].cells
 assert.equal(cells[3].textContent,'1 / 2')
 assert.equal(cells[5].textContent,'93¢')
 await node('halt').onclick()
 assert.equal(halted,true)
 await refresh()
 assert.equal(node('halt').textContent,'Resume entries')
 await node('halt').onclick()
 assert.equal(halted,true)
 confirmed=true
 await node('halt').onclick()
 assert.equal(halted,false)
 tabs[2].onclick()
 assert.equal(node('activity').rows[0].cells[0].textContent,'No matching calls yet')
 console.log('Dashboard controls passed')
})
