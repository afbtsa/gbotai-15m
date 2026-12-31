"""Persistent single-account paper execution. Serialized decisions and idempotent settlement."""
from decimal import Decimal as D
import sqlite3,threading,json,time
from portfolio import ledger,account,reserve,release
from replay import TARGET,fee,entry_block
from sizer import plan,number
from capture import resolve,result,ASSETS,stop

class Paper:
    def __init__(self,path,cfg):
        self.db=sqlite3.connect(path,check_same_thread=False)
        self.guard=threading.RLock()
        self.quotes={}
        self.pulses={}
        self.error=''
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS wallet(id INTEGER PRIMARY KEY, body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS calls(asset TEXT,start INTEGER,status TEXT,body TEXT,
            PRIMARY KEY(asset,start));
        CREATE INDEX IF NOT EXISTS active ON calls(status,start);
        """)
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO wallet VALUES(1,?)',(json.dumps(ledger(cfg['paper_cash_usd'])),))

    def wallet(self):
        return json.loads(self.db.execute('SELECT body FROM wallet WHERE id=1').fetchone()[0])

    def _save(self,w,c):
        self.db.execute('UPDATE wallet SET body=? WHERE id=1',(json.dumps(w),))
        self.db.execute('INSERT OR REPLACE INTO calls VALUES(?,?,?,?)',
                        (c['asset'],c['start'],c['status'],json.dumps(c,default=str)))

    def get(self,a,s):
        with self.guard:
            r=self.db.execute('SELECT body FROM calls WHERE asset=? AND start=?',(a,s)).fetchone()
        return json.loads(r[0]) if r else None

    def submit(self,s,now,cfg):
        with self.guard,self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.get(s['asset'],s['start']): return False
            w=self.wallet()
            c=dict(asset=s['asset'],start=s['start'],side=s['side'],confidence=s['confidence'],
                   received=round(now,3),lock=s['lock'],status='waiting',cap=cfg['paper_max_entry'])
            self._save(w,c)
            return True

    def _exit(self,w,c,t,px,reason):
        pnl=c['qty']*px-D(c['cost'])-fee(c['qty'],px,{'fee_coefficient':c['rate']})
        release(w,t,c['cost'],pnl)
        c.update(status=reason,net=str(pnl),exit=str(px),closed=t)

    def quote(self,row,sent,cfg,now=None):
        akey,a,t,b,n,ask,m=row
        with self.guard,self.db:
            self.db.execute("BEGIN IMMEDIATE")
            now=round(time.time() if now is None else now,3)
            if not akey<=sent<=t<=now<akey+900 or number(now)-number(sent)>number(cfg['max_quote_age_seconds']):
                return
            if self.quotes.get(a,{}).get('time',-1)>=t: return
            self.quotes[a]=dict(time=t,bid=str(b) if n else None,ask=str(ask) if m else None,start=akey)
            c=self.get(a,akey)
            if not c or c['status'] not in ('waiting','open'): return
            if c['side']=='DOWN': b,n,ask,m=1-ask,m,1-b,n
            w=self.wallet()
            if c['status']=='open':
                if t<=max(c['entered'],c.get('hit',-1)): return
                hit=b>=TARGET and n>=c['qty']
                if hit and (c['samples']==1 or 0<t-c.get('hit',-100)<=8):
                    self._exit(w,c,now,TARGET,'target')
                elif hit or 'hit' in c:
                    if hit: c['hit']=t
                    else: c.pop('hit',None)
                else: return
            else:
                if sent<c['received']+1: return
                acc=account(w,now)
                common=dict(market=f'{a}-{akey}',outcome=c['side'],close_time=akey+900)
                signal=dict(common,action='BUY',id=common['market'],timestamp=akey+c['lock'],
                            max_price=min(D(c['cap']),number(cfg['paper_max_entry'])),units=1)
                book=dict(common,open=True,ask=ask,ask_size=m,timestamp=sent)
                if cfg['mode']=='recommended':
                    order=dict(status='SKIP',reason='no explicit units')
                elif self.db.execute("SELECT 1 FROM calls WHERE status='open' AND start+900<=?",(now,)).fetchone():
                    order=dict(status='SKIP',reason='pending settlement')
                elif sum((D(json.loads(r[0])['cost']) for r in self.db.execute(
                        "SELECT body FROM calls WHERE status='open'")),D(0))!=D(w['risk']):
                    order=dict(status='SKIP',reason='wallet risk mismatch')
                else: order=plan(cfg,acc,signal,book,now)
                if order['status']=='PAPER':
                    qty=order['contracts']
                    cost=D(order['total_reserved'])
                    reason=entry_block(cfg,b,ask,qty,cost)
                    if reason:
                        order=dict(status='SKIP',reason=reason)
                    else:
                        reserve(w,cost)
                        c.update(status='open',entry=str(ask),qty=qty,cost=str(cost),entered=now,
                                 samples=cfg['target_samples'],rate=cfg['fee_coefficient'])
                if order['status']=='SKIP': c.update(status='skipped',reason=order['reason'])
            self._save(w,c)

    def expired(self,now,max_age):
        with self.guard,self.db:
            self.db.execute("BEGIN IMMEDIATE")
            for body, in self.db.execute("SELECT body FROM calls WHERE status='waiting'").fetchall():
                c=json.loads(body)
                if now-c['start']-c['lock']>max_age or now>=c['start']+900:
                    c.update(status='skipped',reason='no timely quote')
                    self._save(self.wallet(),c)
            return self.db.execute("SELECT asset,start FROM calls WHERE status='open' AND start+900<=?",(now,)).fetchall()

    def settle(self,a,s,winner,now):
        if winner not in ('UP','DOWN') or now<s+900:return
        with self.guard,self.db:
            self.db.execute("BEGIN IMMEDIATE")
            c=self.get(a,s)
            if c and c['status']=='open':
                w=self.wallet()
                self._exit(w,c,now,D(int(winner==c['side'])),'settled')
                self._save(w,c)

    def reconcile(self,settings):
        next_check={}
        while not stop.is_set():
            try:
                now=time.time()
                due=self.expired(now,float(settings()['max_age_seconds']))
                self.error=''
                for a,s in due:
                    if next_check.get((a,s),0)>now: continue
                    next_check[a,s]=now+45
                    try:
                        win=result(resolve(a,s))
                        self.settle(a,s,win,round(time.time(),3))
                        if win: next_check.pop((a,s),None)
                    except Exception as exc: print('Settlement pending',a,s,type(exc).__name__)
            except Exception as exc:
                self.error='Check local settings or database'
                print('Reconciliation issue',type(exc).__name__)
            stop.wait(2)

    def state(self,cfg,now):
        with self.guard:
            w=self.wallet()
            acc=account(w,now)
            calls=[json.loads(r[0]) for r in self.db.execute("""
              SELECT body FROM calls WHERE status IN ('open','waiting') OR rowid IN
              (SELECT rowid FROM calls ORDER BY rowid DESC LIMIT 20) ORDER BY rowid DESC""")]
            return dict(now=now,wallet=w,account=acc,quotes=dict(self.quotes),pulses=dict(self.pulses),
                        calls=calls,assets=ASSETS,error=self.error,paused=cfg['paused'],
                        daily=cfg['daily_risk_pct'],maxOpen=cfg['max_open_pct'],mode=cfg['mode'])
