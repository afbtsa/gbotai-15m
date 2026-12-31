"""One cash ledger per paper session or replay variant, in USD and UTC."""
from decimal import Decimal as D
import heapq
from sizer import number,plan

def ledger(cash):
    return dict(seed=str(number(cash)),realized='0',risk='0',loss='0',day=None,opening=str(cash))

def account(state,t):
    equity = D(state['seed'])+D(state['realized'])
    day=int(t)//86400
    if state['day']!=day:
        state.update(day=day,opening=str(equity),loss='0')
    return dict(start_equity_usd=state['opening'],available_usd=str(equity-D(state['risk'])),
                open_risk_usd=state['risk'],loss_today_usd=state['loss'],timestamp=t)

def reserve(state,cost):
    risk=D(state['risk'])+D(cost)
    if risk>D(state['seed'])+D(state['realized']):
        raise ValueError('cash already reserved')
    state['risk']=str(risk)

def release(state,t,cost,pnl):
    account(state,t)
    risk=D(state['risk'])-D(cost)
    if risk<0: raise ValueError('position already released')
    state.update(risk=str(risk),realized=str(D(state['realized'])+pnl),
                 loss=str(D(state['loss'])+max(-pnl,D(0))))

def chronological(cfg,prepared,stops,simulate):
    """Only release funds when the modeled exit time has passed."""
    entries=sorted(prepared,key=lambda x:(x[0],number(x[1]['received']),x[1]['asset']))
    trades,excluded=[],[]
    for stop in stops:
        state=ledger(cfg['paper_cash_usd'])
        due=[]
        for seq,(at,call,ticks) in enumerate(entries):
            while due and due[0][0]<=at:
                end,_,cost,pnl=heapq.heappop(due)
                release(state,end,cost,pnl)
            snap=account(state,at)
            try:
                row=simulate(cfg,{**call,**snap},ticks,stops=(stop,))[0]
            except (ValueError,ArithmeticError) as exc:
                excluded.append(dict(asset=call['asset'],start=call['start'],stop_cents=stop,reason=str(exc)))
                continue
            cost=row['cost']
            reserve(state,cost)
            for event in row['fills']:
                heapq.heappush(due,(event['time'],seq,D(event['cost']),D(event['net'])))
            trades.append(dict(**row,cash_before=snap['available_usd'],open_risk_after=state['risk']))
    return trades,excluded
