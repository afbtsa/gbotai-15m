"""Public Polymarket US market data only."""
import csv, json, time, sys, concurrent.futures, urllib.request, threading
stop=threading.Event()
from datetime import datetime, timezone
from pathlib import Path
from decimal import Decimal as D

ASSETS='BTC ETH SOL XRP ZEC BNB'.split()
FIELDS=['start','asset','received','bid','bid_size','ask','ask_size']
def event_name(asset,start):
    if asset not in ASSETS or start%900: raise ValueError('invalid round')
    return asset.lower()+'-updown-15m-'+time.strftime('%Y-%m-%d-%H%Mz',time.gmtime(start))
def fetch(path):
    book=path.endswith('/book')
    if book: path+='?ts='+str(int(time.time()))
    req=urllib.request.Request('https://gateway.polymarket.us/v1/'+path,headers={'Accept':'application/json','User-Agent':'15m-paper-research/1.0'})
    with urllib.request.urlopen(req,timeout=8) as res:
        if book and int(res.headers.get('Age','0'))!=0:
            raise ValueError('cached book')
        return json.load(res,parse_float=D)
def market_slug(asset,start):
    return ('cpc' if asset=='BTC' else 'cpc'+asset.lower())+'-'+event_name(asset,start)
def resolve(asset,start):
    name=event_name(asset,start)
    e=fetch('events/slug/'+name)['event']
    ts=lambda s: datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
    if e['slug']!=name or ts(e['startDate'])!=start or ts(e['endDate'])!=start+900:
        raise ValueError('wrong window')
    m,=e['markets']
    if m['slug']!=market_slug(asset,start) or 'settle to Up' not in m['description'] or 'CF Benchmarks' not in m['description']:
        raise ValueError('check settlement rule')
    return m['slug']
def result(slug):
    b=fetch('markets/'+slug+'/bbo')['marketData']
    if b['marketSlug']!=slug or b.get('state') not in ('MARKET_STATE_EXPIRED','MARKET_STATE_SETTLED','MARKET_STATE_RESOLVED') or not b.get('settlementPx'): return ''
    return {D(0):'DOWN',D(1):'UP'}.get(D(b['settlementPx']['value']),'')
def snapshot(asset,start,slug):
    sent=time.time()
    b=fetch('markets/'+slug+'/book')['marketData']
    now=round(time.time(),3)
    if now-sent>3 or not start<=now<start+900: raise ValueError('late snapshot')
    if b['marketSlug']!=slug or b['state']!='MARKET_STATE_OPEN': raise ValueError('inactive')
    def top(side,fn,empty):
        rows=b.get(side) or []
        if not rows: return D(empty),0
        row=fn(rows,key=lambda r:D(r['px']['value']))
        if row['px']['currency']!='USD': raise ValueError('wrong currency')
        return D(row['px']['value']),int(D(row['qty']))
    bid,n=top('bids',max,0)
    ask,m=top('offers',min,1)
    if not 0<=bid<ask<=1 or min(n,m)<0: raise ValueError('invalid quote')
    return [start,asset,now,bid,n,ask,m]
def append(path,fields,row):
    with open(path,'a',newline='') as f:
        w=csv.writer(f)
        if not f.tell(): w.writerow(fields)
        w.writerow(row)
def record(asset,once,on_quote=None):
    cached=None
    last=0
    while not stop.is_set():
        start=int(time.time())//900*900
        try:
            if cached!=start:
                slug=resolve(asset,start)
                cached=start
                print('Verified',slug,flush=True)
            sent=round(time.time(),3)
            row=snapshot(asset,start,slug)
            append(asset+'_timed.csv',FIELDS+['sent'],[*row,sent])
            if on_quote: on_quote(row,sent)
            if once or time.time()-last>=60:
                print(datetime.now(timezone.utc).strftime('%H:%M:%S UTC'),asset,'UP bid',row[3],'ask',row[5],flush=True)
                last=time.time()
            if once: return
            stop.wait(2)
        except Exception as e:
            print('NO QUOTE',asset,e,flush=True)
            if once: return
            cached=None
            stop.wait(2)
def main():
    assets=ASSETS if '--all' in sys.argv else ['BTC']
    if len(assets)==1: return record('BTC','--once' in sys.argv)
    with concurrent.futures.ThreadPoolExecutor(len(assets)) as pool:
        try: list(pool.map(lambda a:record(a,'--once' in sys.argv),assets))
        except KeyboardInterrupt: stop.set()
if __name__=='__main__': main()
