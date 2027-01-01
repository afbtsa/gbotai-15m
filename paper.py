"""Persistent single-account paper execution. Serialized decisions and idempotent settlement."""
from decimal import Decimal as D
import sqlite3,threading,json,time
from portfolio import ledger,account,reserve,release
from replay import entry_block
from execution import position,target,fill
from capture import market_slug
from sizer import plan,number,paper_cap,guard_budget
from capture import resolve,result,ASSETS,stop

class Paper:
    def __init__(self,path,cfg):
        self.db=sqlite3.connect(path,check_same_thread=False)
        self.guard=threading.RLock()
        self.quotes={}
        self.pulses={}
        self.error=''
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS control(id INTEGER PRIMARY KEY, halted INTEGER NOT NULL);
        INSERT OR IGNORE INTO control VALUES(1,0);
        CREATE TABLE IF NOT EXISTS wallet(id INTEGER PRIMARY KEY, body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS calls(asset TEXT,start INTEGER,status TEXT,body TEXT,
            PRIMARY KEY(asset,start));
        CREATE INDEX IF NOT EXISTS active ON calls(status,start);
        """)
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO wallet VALUES(1,?)',(json.dumps(ledger(cfg['paper_cash_usd'])),))

    def halted(self):
        return bool(self.db.execute('SELECT halted FROM control WHERE id=1').fetchone()[0])

    def halt(self,value):
        if type(value) is not bool: raise ValueError('boolean required')
        with self.guard,self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.db.execute("UPDATE control SET halted=? WHERE id=1",(value,))
            if value:
                for body, in self.db.execute("SELECT body FROM calls WHERE status='waiting'").fetchall():
                    c=json.loads(body)
                    c.update(status='skipped',reason='emergency pause')
                    self._save(self.wallet(),c)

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
                   received=round(now,3),lock=s['lock'],status='waiting',cap=str(paper_cap(cfg)))
            c['market']=market_slug(c['asset'],c['start'])
            if self.halted(): c.update(status='skipped',reason='emergency pause')
            self._save(w,c)
            return True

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
            hold=cfg.get('paper_settlement_only') is True
            if c['status']=='open':
                if hold: return
                if t<=max(c['entered'],c.get('last_tick',-1)): return
                event=target(c,t,b,n,now)
                if event: release(w,now,event['cost'],D(event['net']))
            else:
                if sent<c['received']+1: return
                acc=account(w,now)
                common=dict(market=market_slug(a,akey),outcome=c['side'],close_time=akey+900)
                signal=dict(common,action='BUY',confidence=c['confidence'],id=common['market'],timestamp=akey+c['lock'],
                            max_price=paper_cap(cfg) if hold else min(D(c['cap']),paper_cap(cfg)),units=1)
                book=dict(common,open=True,ask=ask,ask_size=m,timestamp=sent)
                if self.halted():
                    order=dict(status='SKIP',reason='emergency pause')
                elif cfg['mode']=='recommended':
                    order=dict(status='SKIP',reason='no explicit units')
                elif self.db.execute("SELECT 1 FROM calls WHERE status='open' AND start+900<=?",(now,)).fetchone():
                    order=dict(status='SKIP',reason='pending settlement')
                elif sum((D(json.loads(r[0])['cost']) for r in self.db.execute(
                        "SELECT body FROM calls WHERE status='open'")),D(0))!=D(w['risk']):
                    order=dict(status='SKIP',reason='wallet risk mismatch')
                else: order=plan(cfg,acc,signal,book,now,cash_only=hold)
                if order['status']=='PAPER':
                    qty=order['contracts']
                    cost=D(order['total_reserved'])
                    reason=entry_block(cfg,b,ask,qty,cost,hold=hold)
                    if reason:
                        order=dict(status='SKIP',reason=reason)
                    else:
                        reserve(w,cost)
                        c.update(position(qty,cost,cfg['fee_coefficient'],cfg['target_samples']))
                        if hold: c['target']=None
                        if hold and cfg.get('guarded_hold') is True:
                            c['guarded']=True
                            c['budget']=order['budget']
                        c.update(entry=str(ask),entered=now,market=common['market'])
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
                event=fill(c,now,D(int(winner==c['side'])),c.get('remaining',c['qty']),'settled')
                release(w,now,event['cost'],D(event['net']))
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
            guard=None
            if cfg.get('paper_settlement_only') is True and cfg.get('guarded_hold') is True:
                budget,limited=guard_budget(cfg,acc)
                guard=dict(budget=str(budget),limited=limited,points=cfg['min_edge_points'])
            return dict(guard=guard,now=now,wallet=w,account=acc,quotes=dict(self.quotes),pulses=dict(self.pulses),
                        calls=calls,assets=ASSETS,error=self.error,paused=cfg['paused'],halted=self.halted(),
                        settlementOnly=cfg.get('paper_settlement_only') is True,percent=cfg['percent_per_unit'],
                        daily=cfg['daily_risk_pct'],maxOpen=cfg['max_open_pct'],mode=cfg['mode'])
