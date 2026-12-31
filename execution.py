"""Deterministic paper-only target orders shared by streaming and replay."""
from decimal import Decimal as D, ROUND_UP, ROUND_DOWN
from sizer import number

TARGET=D('.93')

def fee(q,p,cfg):
    return (q*p*(1-p)*number(cfg['fee_coefficient'])).quantize(D('.01'),rounding=ROUND_UP)

def position(q,cost,rate,samples):
    if samples not in (1,2) or q<1 or cost<=0:
        raise ValueError('invalid simulated order')
    return dict(qty=q,remaining=q,cost=str(cost),initial_cost=str(cost),rate=str(rate),
                samples=samples,target=str(TARGET),fills=[],status='open')

def fill(c,t,px,qty,reason):
    left=c.get('remaining',c['qty'])
    if c['status']!='open' or not 0<qty<=left or not 0<=px<=1:
        raise ValueError('invalid fill')
    cost=D(c['cost'])
    c.setdefault('initial_cost',str(cost))
    basis=cost if qty==left else (cost*qty/left).quantize(D('.00000001'),rounding=ROUND_DOWN)
    charge=fee(qty,px,{'fee_coefficient':c['rate']})
    pnl=qty*px-basis-charge
    event=dict(time=t,price=str(px),qty=qty,reason=reason,cost=str(basis),fee=str(charge),net=str(pnl))
    c.setdefault('fills',[]).append(event)
    c.update(cost=str(cost-basis),remaining=left-qty,net=str(D(c.get('net','0'))+pnl))
    if not c['remaining']:
        c.update(status=reason,exit=str(px),closed=t)
    return event

def target(c,t,bid,depth,now):
    """Use incremental displayed liquidity. A repeated book cannot refill an order."""
    if c['status']!='open' or t<=max(c.get('last_tick',-1),c.get('entered',-1),c.get('hit',-1)):
        return None
    c['last_tick']=t
    if bid<TARGET or depth<=0:
        for key in ('hit','level','used'): c.pop(key,None)
        return None
    confirmed=c['samples']==1 or ('hit' in c and t-c['hit']<=8)
    c['hit']=t
    used=min(c.get('used',0),depth) if D(c.get('level','0'))==bid else 0
    c.update(level=str(bid),used=used)
    if not confirmed or depth<=used: return None
    qty=min(depth-used,c.get('remaining',c['qty']))
    c['used']+=qty
    return fill(c,now,TARGET,qty,'target')
