"""Read-only review of actual paper fills. Never submit trades or change settings."""
import csv
import json
import sqlite3
from collections import Counter, defaultdict
from decimal import Decimal as D
from pathlib import Path
from execution import fee
from capture import ASSETS

ROOT=Path(__file__).resolve().parent

def edge(c):
    # Model confidence is not calibrated. Use actual paid fees and quantity.
    return D(c['confidence'])/100-D(c['initial_cost'])/c['qty']

def read_books(rows,root):
    needed={(c['asset'],c['start']) for c in rows}
    books=defaultdict(list)
    for asset in ASSETS:
        path=root/(asset+'_timed.csv')
        if not path.is_file() or not any(a==asset for a,_ in needed):
            continue
        with path.open(encoding='utf-8-sig',newline='') as source:
            for tick in csv.DictReader(source):
                try:
                    start=int(tick['start'])
                    if (asset,start) not in needed or tick['asset']!=asset:
                        continue
                    sent,t,bid,ask=[D(tick[k]) for k in ('sent','received','bid','ask')]
                    n,m=int(tick['bid_size']),int(tick['ask_size'])
                    if start<=sent<=t<start+900 and t-sent<=3 and 0<=bid<ask<=1 and min(n,m)>=0:
                        books[asset,start].append((sent,t,bid,n,ask,m))
                except (KeyError,TypeError,ValueError,ArithmeticError):
                    continue
    return books

def stop_event(c,book,cents):
    """Require continuous observation through exit. Fill only on a later quote."""
    last=D(str(c['entered']))
    end=c['start']+900
    threshold=D(c['entry'])-D(cents)/100
    trigger=None
    for sent,t,b,n,a,m in sorted(book):
        if sent<=last:
            continue
        if t-last>10:
            return None
        last=t
        px,size=(b,n) if c['side']=='UP' else (1-a,m)
        if trigger is not None:
            if sent<trigger+1:
                continue
            if size<c['qty']:
                return None
            return t,c['qty']*px-D(c['initial_cost'])-fee(c['qty'],px,{'fee_coefficient':c['rate']})
        if size and px<=threshold:
            trigger=t
    if end-last>10 or trigger is not None:
        return None
    return D(str(c['closed'])),D(c['net'])

def stats(label,values):
    values=list(values)
    if not values:
        print(f'{label:<24}   0     no fills')
        return
    total=peak=dd=D(0)
    for pnl in values:
        total+=pnl
        peak=max(total,peak)
        dd=max(dd,peak-total)
    print(f'{label:<24} {len(values):3} {sum(v>0 for v in values):4} {total:+9.2f} {dd:9.2f}')

def replay_limits(rows,seed):
    # Conditional on previously recorded fills, never increase historical quantity.
    from portfolio import ledger,account,reserve,release
    from sizer import plan
    cfg=dict(paused=False,mode='percent',percent_per_unit='2',daily_risk_pct='5',
             max_open_pct='6',min_edge_points='5',guarded_hold=True,max_units='1',dollars_per_unit='1',
             max_age_seconds=10,max_quote_age_seconds=3,min_time_left_seconds=20)
    w=ledger(seed)
    active={}
    values=[]
    for t,entry,i in sorted((c[k],flag,i) for i,c in enumerate(rows)
                            for flag,k in enumerate(('closed','entered'))):
        c=rows[i]
        if entry:
            snap=account(w,t)
            common=dict(market=c['market'],outcome=c['side'],close_time=c['start']+900)
            call=dict(common,action='BUY',id=c['market'],timestamp=c['start']+c['lock'],
                      confidence=c['confidence'],max_price='.99999999')
            book=dict(common,open=True,timestamp=t,ask=c['entry'],ask_size=c['qty'])
            order=plan(dict(cfg,fee_coefficient=c['rate']),snap,call,book,t,cash_only=True)
            if order['status']=='PAPER':
                cost=D(order['total_reserved'])
                reserve(w,cost)
                active[i]=cost,order['contracts']
        elif i in active:
            cost,qty=active.pop(i)
            pnl=D(c['exit'])*qty-cost
            release(w,t,cost,pnl)
            values.append(pnl)
    return values

def review(root=ROOT):
    with sqlite3.connect((root/'paper.sqlite').as_uri()+'?mode=ro',uri=True) as db:
        db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN')
        calls=[json.loads(r[0]) for r in db.execute('SELECT body FROM calls')]
        wallet=json.loads(db.execute('SELECT body FROM wallet WHERE id=1').fetchone()[0])
    db.close()
    if sum(D(c.get('net','0')) for c in calls)!=D(wallet['realized']) or sum(
            D(c['cost']) for c in calls if c['status']=='open')!=D(wallet['risk']):
        raise ValueError('Wallet and paper fills disagree. Check recorder.')
    print('PAPER ONLY   /   Wallet reconciled   /   Realized $'+format(D(wallet['realized']),'.2f'))
    print('Recorded calls',len(calls),dict(Counter(c['status'] for c in calls)))
    print('All skip reasons',dict(Counter(c['reason'] for c in calls if c['status']=='skipped')))
    rows=sorted((c for c in calls if c['status']=='settled' and c.get('target','unknown') is None
                 and len(c['fills'])==1),key=lambda c:c['closed'])
    print('\nHold to settlement only   /  '+str(len(set(c['start'] for c in rows)))+' distinct rounds')
    print('Scenario                   N Wins   Net USD    Max DD')
    stats('Recorded fills',(D(c['net']) for c in rows))
    old=[c for c in rows if not c.get('guarded')]
    stats('Before limits',(D(c['net']) for c in old))
    stats('New rules replay $100',replay_limits(old,'100'))
    stats('Actual guarded trades',(D(c['net']) for c in rows if c.get('guarded')))
    for margin in (0,3,5):
        stats(f'Model edge > {margin} cents',(D(c['net']) for c in rows if edge(c)>D(margin)/100))
    for a in ASSETS:
        stats(a,(D(c['net']) for c in rows if c['asset']==a))
    books=read_books(rows,root)
    print('\nStop comparisons on matching fills only. Missing or thin quotes excluded.')
    for distance in (5,10,20):
        pairs=[(D(c['net']),stop_event(c,books[c['asset'],c['start']],distance)) for c in rows]
        matched=[(base,test) for base,test in pairs if test is not None]
        print('Excluded',len(rows)-len(matched))
        stats('Matched hold',(v for v,_ in matched))
        stats(f'Stop {distance} cents',(v[1] for v in sorted((v for _,v in matched),key=lambda v:v[0])))
    print('\nOnly the new rules replay resizes trades. It caps size at prior fills. Modeled fees and realized drawdown.')
    print('Confidence is unverified. Same-round trades may move together.')
    print('Exploratory results only. Nothing changed.')

if __name__=='__main__':
    review()
