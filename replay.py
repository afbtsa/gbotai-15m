"""15m single-entry event study. Research only, no order routing."""
import csv,sys
from portfolio import chronological
from collections import defaultdict
from pathlib import Path
from decimal import Decimal as D,ROUND_UP
from capture import ASSETS,resolve,result,event_name
from sizer import plan,settings,number

TARGET=D('.93')
STOPS=(0,5,10,15,20,25,30)
def fee(q,p,cfg):
    return (q*p*(1-p)*number(cfg['fee_coefficient'])).quantize(D('.01'),rounding=ROUND_UP)

def entry_block(cfg,bid,ask,q,cost):
    if not 0<=bid<ask<1 or (ask-bid)*100>number(cfg.get('max_spread_cents',100)):
        return 'invalid book or spread too wide'
    upside=q*TARGET-fee(q,TARGET,cfg)-cost
    if ask>=TARGET or upside<=0: return 'no net upside at target'
    if upside*100<q*number(cfg.get('min_target_profit_cents',0)):
        return 'target profit below minimum'

def simulate(cfg,call,quotes,stops=STOPS):
    start=int(call['start'])
    market=event_name(call['asset'],start)
    side=call['side']
    issued=number(call['received'])
    win=call['winner']
    if side not in ('UP','DOWN') or win not in ('UP','DOWN'): raise ValueError('side or official settlement missing')
    if not start<=issued<start+900: raise ValueError('signal outside round')
    locked=issued
    if call.get('lock_seconds') not in (None,''):
        locked=start+number(call['lock_seconds'])
        if locked>issued+1: raise ValueError('future lock')
    cap=number(call['max_price'])
    if not 0<cap<1: raise ValueError('invalid price cap')
    cap=min(cap,number(cfg.get('paper_max_entry','.92')))
    ticks=[]
    for row in quotes:
        t=number(row['received'])
        if int(row['start'])!=start or row['asset']!=call['asset'] or not start<=t<start+900: raise ValueError('wrong round')
        if t<issued+1: continue
        b,a=number(row['bid']),number(row['ask'])
        n,m=int(row['bid_size']),int(row['ask_size'])
        if not 0<=b<a<=1 or min(n,m)<0: raise ValueError('bad quote')
        if side=='DOWN': b,n,a,m=1-a,m,1-b,n
        if ticks and not 0<t-ticks[-1][0]<=8: raise ValueError('quote gap or duplicate')
        ticks.append((t,b,n,a,m))
    if not ticks or start+900-ticks[-1][0]>8: raise ValueError('incomplete quote history')
    t,b,n,a,m=ticks[0]
    if a>=TARGET: raise ValueError('entry at or above target')
    account={k:call[k] for k in ('available_usd','start_equity_usd','loss_today_usd','open_risk_usd')}
    account['timestamp']=t
    alert=dict(id=market,action='BUY',market=market,outcome=side,max_price=cap,units=call['units'],timestamp=locked,close_time=start+900)
    book=dict(market=market,outcome=side,ask=a,ask_size=m,open=True,timestamp=t,close_time=start+900)
    order=plan(cfg,account,alert,book,t)
    if order['status']!='PAPER': raise ValueError(order['reason'])
    q=order['contracts']
    cost=D(order['total_reserved'])
    reason=entry_block(cfg,b,a,q,cost)
    if reason: raise ValueError(reason)
    rows=[]
    for cents in stops:
        floor=a-D(cents)/100
        armed=False
        prev_target=False
        reason='settled'
        px=D(int(win==side))
        when=start+900
        for tick,bid,depth,_,_ in ticks[1:]:
            if armed and depth>=q and bid>0:
                reason,px,when='stop',bid,tick
                break
            if (prev_target or cfg.get('target_samples',2)==1) and bid>=TARGET and depth>=q:
                reason,px,when='target',TARGET,tick
                break
            prev_target=bid>=TARGET and depth>=q
            if cents and bid<=floor and bid>0: armed=True
        pnl=q*px-cost-fee(q,px,cfg)
        rows.append(dict(start=start,asset=call['asset'],side=side,stop_cents=cents,
                         entry_time=t,entry=a,cost=cost,contracts=q,exit_time=when,exit_price=px,reason=reason,net=pnl))
    return rows

def read(path):
    with open(path,encoding='utf-8-sig',newline='') as f: yield from csv.DictReader(f)
def save(path,rows):
    if not rows:
        Path(path).write_text('')
        return
    with open(path,'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
def run():
    cfg=settings()
    if not Path('calls.csv').exists():
        print('Waiting for the first recorded call.')
        return
    calls=sorted(read('calls.csv'),key=lambda x:number(x['received']))
    if not calls:
        print('No calls imported. No backtest results. See README.txt.')
        return
    wanted={(x['asset'],int(x['start'])) for x in calls}
    by_key=defaultdict(list)
    for a in ASSETS:
        if Path(a+'.csv').exists():
            for row in read(a+'.csv'):
                key=a,int(row['start'])
                if key in wanted: by_key[key].append(row)
    prepared=[];skipped=[];seen=set()
    for call in calls:
        a,s=call['asset'],int(call['start'])
        try:
            if (a,s) in seen: raise ValueError('duplicate round')
            seen.add((a,s))
            if not by_key[a,s]: raise ValueError('no quotes')
            if not call['winner'] and '--resolve' in sys.argv:
                call['winner']=result(resolve(a,s))
            first=next((number(row['received']) for row in by_key[a,s]
                        if number(row['received'])>=number(call['received'])+1),None)
            if first is None: raise ValueError('no entry quote')
            prepared.append((first,call,by_key[a,s]))
        except Exception as e:
            skipped.append(dict(asset=a,start=s,stop_cents='all',reason=str(e)))
    if '--research' in sys.argv:
        from research import compare
        report=compare(cfg,prepared,STOPS,simulate)
        save('comparison.csv',report)
        save('unpaired.csv',skipped)
        print('Unpaired or duplicate calls:',len(skipped),'| see unpaired.csv')
        for row in report:
            if row['phase']!='train': print(*[f'{k}={v}' for k,v in row.items()])
        print('See comparison.csv. Settings unchanged.' if report else 'Insufficient rounds for a split.')
        return
    results,blocked=chronological(cfg,prepared,STOPS,simulate)
    save('trades.csv',results)
    save('skipped.csv',skipped+blocked)
    print('Calls',len(calls),'excluded before sizing',len(skipped),'| starting cash',cfg['paper_cash_usd'])
    if not results:
        print('No usable rounds. See skipped.csv.')
        return
    for stop in STOPS:
        rows=[r for r in results if r['stop_cents']==stop]
        print('Stop',str(stop)+'c' if stop else 'off','| trades',len(rows),'| skipped',len(calls)-len(rows),'| net USD',sum(r['net'] for r in rows),
              '| TP',sum(r['reason']=='target' for r in rows),'| SL',sum(r['reason']=='stop' for r in rows))
    print('One shared account per stop. Missing outcomes or quote gaps can bias results. Inspect skipped.csv.')
if __name__=='__main__': run()
