"""Offline binary-contract sizing. No network, order submission or credential handling."""
from decimal import Decimal as D, ROUND_DOWN, ROUND_UP
from pathlib import Path
import json

CENT = D('0.01')

def number(v):
    try: x = D(str(v))
    except ArithmeticError as exc: raise ValueError('missing or invalid number') from exc
    if not x.is_finite() or x < 0 or x > 10**10 or x.as_tuple().exponent < -8:
        raise ValueError('invalid nonnegative number')
    return x

def settings():
    path = Path(__file__).with_name('settings.json')
    defaults = path.with_name('settings.example.json')
    if not path.exists():
        try:
            with path.open('xb') as out:
                out.write(defaults.read_bytes())
        except FileExistsError:
            pass
    cfg = json.loads(defaults.read_text(encoding='utf-8-sig'))
    cfg.update(json.loads(path.read_text(encoding='utf-8-sig')))
    return cfg

def paper_cap(cfg):
    # Largest valid price below one dollar at the supported decimal precision.
    return D('0.99999999') if cfg.get('paper_settlement_only') is True else number(cfg['paper_max_entry'])

def guard_budget(cfg,account):
    cash=number(account['available_usd'])
    exposure=number(account['open_risk_usd'])
    opening=number(account['start_equity_usd'])
    per,cap,daily,margin=[number(cfg[k])/100 for k in
        ('percent_per_unit','max_open_pct','daily_risk_pct','min_edge_points')]
    if cfg['mode']!='percent' or not 0<per<=cap<=1 or not 0<daily<=1 or margin>1:
        raise ValueError('invalid paper limits')
    # Cash already excludes all reserved costs, including simulated fees.
    limits={'position size':cash*per,'combined exposure':(cash+exposure)*cap-exposure,
            'daily loss':cash-opening*(1-daily)}
    reason=min(limits,key=limits.get)
    return max(D(0),limits[reason]).quantize(CENT,rounding=ROUND_DOWN),reason

def plan(cfg, account, alert, book, now, *, cash_only=False):
    def skip(reason):
        return dict(status='SKIP', reason=reason, contracts=0)
    if cfg['paused'] is not False:
        return skip('paused')
    if alert['action'] != 'BUY' or alert['outcome'] not in ('UP','DOWN','YES','NO'):
        return skip('unsupported signal')
    if not all(isinstance(alert[k],str) and alert[k].strip() for k in ('id','market')):
        return skip('missing identifiers')
    if any(alert[k]!=book[k] for k in ('market','outcome','close_time')):
        return skip('contract mismatch')
    if book['open'] is not True:
        return skip('market closed')
    now = number(now)
    for obj, key in [(alert,'max_age_seconds'),(book,'max_quote_age_seconds'),(account,'max_quote_age_seconds')]:
        if not 0 <= now-number(obj['timestamp']) <= number(cfg[key]):
            return skip('stale or future data')
    if number(book['close_time'])-now <= number(cfg['min_time_left_seconds']):
        return skip('too close to expiry')
    p, cap = number(book['ask']),number(alert['max_price'])
    if not 0 < p <= cap < 1:
        return skip('price outside limit')
    units = number(alert['units']) if cfg['mode']=='recommended' else D(1)
    if not 0 < units <= number(cfg['max_units']):
        return skip('unit count outside limits')
    cash, start, exposure, loss = [number(account[k]) for k in
        ('available_usd','start_equity_usd','open_risk_usd','loss_today_usd')]
    pct, max_open, daily = [number(cfg[k])/100 for k in
        ('percent_per_unit','max_open_pct','daily_risk_pct')]
    theta = number(cfg['fee_coefficient'])
    if max(pct,max_open,daily,theta)>1:
        raise ValueError('invalid rate')
    unit = {'percent':cash*pct,'recommended':cash*pct,'fixed':number(cfg['dollars_per_unit'])}[cfg['mode']]
    budget = min(cash, unit*units)
    guarded=cash_only and cfg.get('guarded_hold') is True
    if guarded:
        budget,reason=guard_budget(cfg,account)
        if budget<=0: return skip(reason+' limit')
    elif not cash_only:
        budget = min(budget, number(cfg['max_order_usd']), start*max_open-exposure, start*daily-loss-exposure)
    budget = budget.quantize(CENT,rounding=ROUND_DOWN)
    if budget <= 0:
        return skip('no remaining budget')
    depth = number(book['ask_size'])
    if depth!=int(depth) or depth<1:
        return skip('no whole contracts at ask')
    def reserve(n):
        return (n*p*(1-p)*theta).quantize(CENT,rounding=ROUND_UP)
    low, high = 0, min(int(depth), int(budget//p))
    while low < high:
        n = (low+high+1)//2
        if n*p+reserve(n) <= budget:
            low = n
        else:
            high = n-1
    if not low:
        return skip('one contract exceeds budget')
    fee = reserve(low)
    if guarded:
        confidence=number(alert.get('confidence'))
        if confidence>100 or (confidence-number(cfg['min_edge_points']))*low<=100*(low*p+fee):
            return skip('insufficient edge after fees')
    return dict(status='PAPER', market=alert['market'], outcome=alert['outcome'],
                contracts=low, limit=str(p), fee_reserve=str(fee),
                total_reserved=str(low*p+fee), budget=str(budget))
