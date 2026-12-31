globalThis.parseLock=function(raw){
  const t=raw.replace(/[‐‑–—]/g,'-').replace(/\s+/g,' ').trim()
  const cards=[...t.matchAll(/\b(BTC|XRP|ETH|SOL|BNB|ZEC)\s+15[- ]minute call\b/gi)]
  if(cards.length!==1)return null
  const card=t.slice(cards[0].index,cards[0].index+900).split(/why this call|live chance of|is the price worth/i)[0]
  if(/best[- ]guess|\b5[- ]minute call/i.test(card))return null
  const left=card.match(/\b(\d{1,2}):([0-5]\d)\s+left in this round/i)
  const threshold=card.match(/reached\s+(\d{2,3})\s*%\s+and locked its call for this round/i)
  const locks=[...card.matchAll(/\b(Down|Up)\s+(\d{1,3})\s*%\s+confident\s+Locked call\s*[·•-]?\s*(\d{1,2}):([0-5]\d)\s+into round\b/gi)]
  if(!left||!threshold||locks.length!==1||!(/locked in/i.test(card)))return null
  const m=locks[0]
  return {asset:cards[0][1].toUpperCase(),side:m[1].toUpperCase(),confidence:+m[2],threshold:+threshold[1],
          lock:60*+m[3]+Number(m[4]),left:60*+left[1]+Number(left[2])}
}
// Phone notifications use rounded minutes. These can corroborate a call only.
globalThis.parsePush=function(raw){
  const t=raw.replace(/[‐‑–—]/g,'-').replace(/\s+/g,' ')
  const m=t.match(/G BOT\s*·\s*(BTC|XRP|ETH|SOL|BNB|ZEC) (UP|DOWN) (?:from GBOTai )?(\d{1,3})% confident\. Locked (\d+) min into the 15-minute round, about (\d+) min left/i)
  if(!m||+m[3]>100||+m[4]>14||+m[5]>15)return null
  return {asset:m[1].toUpperCase(),side:m[2].toUpperCase(),confidence:+m[3],lockMinute:+m[4],leftMinutes:+m[5],entryEligible:false}
}
