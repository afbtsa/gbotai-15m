"""Offline split by round, independent cash per scenario, no settings writes."""
from collections import Counter
from decimal import Decimal as D
from portfolio import chronological
from sizer import number

def score(cfg,data,cap,stop,simulate,phase,variant):
    params=dict(cfg,paper_max_entry=str(cap/100))
    trades,blocked=chronological(params,data,(stop,),simulate)
    total=peak=drawdown=D(0)
    events=[f for row in trades for f in row['fills']]
    for event in sorted(events,key=lambda f:f['time']):
        total+=D(event['net'])
        peak=max(peak,total)
        drawdown=max(drawdown,peak-total)
    reasons=Counter(x['reason'] for x in blocked)
    return dict(phase=phase,variant=variant,cap_cents=cap,stop_cents=stop,
                trades=len(trades),skipped=len(blocked),net_usd=total,drawdown_usd=drawdown,
                targets=sum(x['reason']=='target' for x in trades),
                stops=sum(x['reason']=='stop' for x in trades),
                exclusions=' | '.join(f'{k} ({v})' for k,v in sorted(reasons.items())))

def compare(cfg,prepared,stops,simulate):
    rounds=sorted({int(c['start']) for _,c,_ in prepared})
    if len(rounds)<2: return []
    split=rounds[len(rounds)*7//10]
    train=[x for x in prepared if int(x[1]['start'])<split]
    test=[x for x in prepared if int(x[1]['start'])>=split]
    ceiling=number(cfg['paper_max_entry'])*100
    caps=sorted({min(ceiling,D(v)) for v in (70,80,85,90,92)}|{ceiling})
    rows=[score(cfg,train,c,s,simulate,'train','grid') for c in caps for s in stops]
    choices=[r for r in rows if r['trades']]
    variants=[('baseline',ceiling,0)]
    if choices:
        best=max(choices,key=lambda r:(r['net_usd'],-r['drawdown_usd'],r['trades'],
                                      -r['stop_cents'],r['cap_cents']))
        variants.append(('selected',best['cap_cents'],best['stop_cents']))
    # Stress entry by waiting two extra seconds. Move the ledger event too.
    late=[]
    for _,call,ticks in test:
        after=number(call['received'])+3
        quotes=[t for t in ticks if number(t.get('sent',t['received']))>=after]
        late.append((number(quotes[0]['received']) if quotes else after,call,quotes))
    for name,cap,stop in variants:
        rows.append(score(cfg,test,cap,stop,simulate,'holdout',name))
        rows.append(score(dict(cfg,target_samples=2),late,cap,stop,simulate,'delayed',name))
    return rows
