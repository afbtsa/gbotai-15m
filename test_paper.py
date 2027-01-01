from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
from decimal import Decimal as D
from pathlib import Path
import json,unittest
from paper import Paper
from capture import ASSETS
from portfolio import chronological
from test_replay import sample
from replay import simulate

def signal(a,start=900):
    return dict(asset=a,side='UP',start=start,lock=1,confidence=84)
def tick(a,t=903,bid='.47',ask='.48',depth=99):
    return [int(t)//900*900,a,t,D(bid),depth,D(ask),depth]

class PaperTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file=Path(self.tmp.name)/'account.sqlite'
        self.cfg=json.loads(Path('settings.example.json').read_text())
        self.engine=Paper(self.file,self.cfg)
    def tearDown(self):
        self.engine.db.close()
    def enter(self,a='BTC',start=900):
        self.engine.submit(signal(a,start),start+1,self.cfg)
        self.engine.quote(tick(a,start+3),start+2,self.cfg,start+3)
    def test_settlement_only(self):
        self.cfg.update(paper_settlement_only=True,percent_per_unit='10',max_order_usd='1',
                        max_open_pct='1',daily_risk_pct='1')
        for a in ('BTC','SOL'):
            self.engine.submit(signal(a),901,self.cfg)
            self.engine.quote(tick(a,903,'.97','.98'),902,self.cfg,903)
            self.engine.quote(tick(a,906,'.99','1'),905,self.cfg,906)
            c=self.engine.get(a,900)
            self.assertEqual(c['status'],'open')
            self.assertEqual(c['qty'],10 if a=='BTC' else 9)
            self.assertIsNone(c['target'])
        self.engine.settle('BTC',900,'UP',1801)
        self.engine.settle('SOL',900,'DOWN',1801)
        self.assertEqual(D(self.engine.wallet()['risk']),0)
        self.assertEqual(self.engine.get('BTC',900)['status'],'settled')
        self.enter('ETH',1800)
        self.assertEqual(self.engine.get('ETH',1800)['status'],'open')

    def test_existing_position_toggle(self):
        self.enter()
        self.cfg['paper_settlement_only']=True
        self.engine.quote(tick('BTC',906,'.95','.96'),905,self.cfg,906)
        self.assertEqual(self.engine.get('BTC',900)['status'],'open')
        self.cfg['paper_settlement_only']=False
        self.engine.quote(tick('BTC',909,'.95','.96'),908,self.cfg,909)
        self.assertEqual(self.engine.get('BTC',900)['status'],'target')

    def test_simultaneous(self):
        with ThreadPoolExecutor(6) as pool:list(pool.map(self.enter,ASSETS))
        w=self.engine.state(self.cfg,904)
        self.assertLessEqual(D(w['wallet']['risk']),D('2'))
        self.assertEqual(sum(c['status']=='open' for c in w['calls']),3)
        self.assertEqual(sum(c['status']=='skipped' for c in w['calls']),3)
        self.assertEqual(D(w['account']['available_usd']),D('98'))
    def test_restart_dedupe(self):
        self.enter()
        self.engine.db.close()
        self.engine=Paper(self.file,self.cfg)
        self.assertFalse(self.engine.submit(signal('BTC'),904,self.cfg))
        self.assertEqual(D(self.engine.wallet()['risk']),D('1'))
        self.assertEqual(self.engine.expired(1803,10),[('BTC',900)])
        self.engine.settle('BTC',900,'',1810)
        self.assertEqual(D(self.engine.wallet()['risk']),1)
        for t in (1850,1870): self.engine.settle('BTC',900,'DOWN',t)
        self.assertEqual(D(self.engine.wallet()['realized']),-1)
    def test_target_down(self):
        self.engine.submit(dict(signal('SOL'),side='DOWN'),901,self.cfg)
        self.engine.quote(tick('SOL',903,'.52','.53'),902,self.cfg,903)
        self.engine.quote(tick('SOL',906,'.05','.06',1),905,self.cfg,906)
        self.assertEqual(self.engine.get('SOL',900)['status'],'open')
        self.engine.quote(tick('SOL',909,'.05','.06'),908,self.cfg,909)
        self.assertEqual(self.engine.get('SOL',900)['status'],'target')
        self.assertEqual(D(self.engine.wallet()['realized']),D('.84'))
        self.assertEqual(D(self.engine.wallet()['risk']),0)
    def test_settle_and_daily(self):
        self.cfg['mode']='fixed'
        for s in (900,1800,2700):
            self.enter('BTC',s)
            self.engine.settle('BTC',s,'DOWN',s+900)
        self.enter('BTC',3600)
        self.assertEqual(self.engine.get('BTC',3600)['status'],'skipped')
        self.enter('BTC',86400)
        self.assertEqual(self.engine.get('BTC',86400)['status'],'open')
        self.assertEqual(D(self.engine.wallet()['loss']),0)
    def test_stale(self):
        self.engine.submit(signal('ETH'),901,self.cfg)
        self.engine.quote(tick('ETH',907),902,self.cfg,907)
        self.assertFalse(self.engine.quotes)
        self.engine.expired(913,10)
        self.assertEqual(self.engine.get('ETH',900)['status'],'skipped')
    def test_units_missing(self):
        self.cfg['mode']='recommended'
        self.enter()
        self.assertEqual(self.engine.get('BTC',900)['reason'],'no explicit units')
    def test_replay_shared(self):
        calls=[]
        for a in ASSETS:
            call,quotes=sample()
            call.update(asset=a,units='')
            for q in quotes:q.update(asset=a,bid='.47',ask='.48')
            calls.append((902,call,quotes))
        results,blocked=chronological(self.cfg,calls,(0,5),simulate)
        self.assertEqual(len(blocked),6)
        for stop in (0,5):
            self.assertEqual(sum(r['net'] for r in results if r['stop_cents']==stop),-2)
    def test_no_early_release(self):
        calls=[]
        self.cfg.update(mode='fixed',max_open_pct='1')
        for i,a in enumerate(['BTC','SOL','ETH']):
            c,q=sample()
            c.update(asset=a,received=901+i*3)
            for t in q:t.update(asset=a,bid='.47',ask='.48')
            if a=='BTC': q[2].update(bid='.93',ask='.94')
            calls.append((902+i*3,c,q))
        r,skip=chronological(self.cfg,calls,(0,),simulate)
        self.assertEqual([v['asset'] for v in skip],['SOL'])
        self.assertEqual([v['asset'] for v in r],['BTC','ETH'])
    def test_only_first_fresh_quote(self):
        self.enter()
        self.engine.quote(tick('BTC',906,'.94','.95'),905,self.cfg,906)
        self.engine.quote(tick('BTC',907,'.97','.98'),906,self.cfg,907)
        self.assertEqual(D(self.engine.wallet()['realized']),D('.85'))
    def test_paused_still_exits(self):
        self.enter()
        self.cfg['paused']=True
        self.engine.quote(tick('BTC',906,'.94','.95'),905,self.cfg,906)
        self.assertEqual(self.engine.get('BTC',900)['status'],'target')
        self.enter('ETH')
        self.assertEqual(self.engine.get('ETH',900)['reason'],'paused')
    def test_live_bridge_acceptance(self):
        from bridge import Handler,PAIR,ThreadingHTTPServer
        import urllib.request,threading,os,time
        from unittest.mock import patch
        old=os.getcwd()
        os.chdir(self.tmp.name)
        self.addCleanup(os.chdir,old)
        with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
            server.paper=self.engine
            listener=threading.Thread(target=server.serve_forever,daemon=True)
            listener.start()
            base=f'http://127.0.0.1:{server.server_port}'
            def post(path,data):
                req=urllib.request.Request(base+path,json.dumps(data).encode(),{'Content-Type':'application/json','X-Pair':PAIR})
                with urllib.request.urlopen(req,timeout=3) as response:return json.load(response)['status']
            try:
                with patch('bridge.settings',return_value=self.cfg),patch('bridge.time.time',return_value=902):
                    self.assertEqual(post('/pulse',{'asset':'BTC'}),'Connected')
                    data=dict(signal('BTC'),threshold=75,ms=902000,left=898)
                    self.assertEqual(post('/lock',data),'Saved for replay')
                    self.assertEqual(post('/lock',data),'Duplicate')
                    self.engine.quote(tick('BTC',904),903,self.cfg,904)
                    with urllib.request.urlopen(base+'/state',timeout=3) as response:
                        state=json.load(response)
                    self.assertEqual(len(state['calls']),1)
                    self.assertEqual(state['calls'][0]['status'],'open')
                    self.assertEqual(state['pulses']['BTC'],902)
                    self.assertNotIn(PAIR,json.dumps(state))
            finally: server.shutdown()

class GuardTests(unittest.TestCase):
    def setUp(self):
        self.cfg=json.loads(Path('settings.example.json').read_text())
        self.cfg.update(guarded_hold=True,paper_settlement_only=True,percent_per_unit='2',
                        daily_risk_pct='5',max_open_pct='6',paper_cash_usd='100')
        self.engine=Paper(':memory:',self.cfg)
        self.addCleanup(self.engine.db.close)
    def enter(self,a,price='.48',confidence=84):
        self.engine.submit(dict(signal(a),confidence=confidence),901,self.cfg)
        self.engine.quote(tick(a,903,str(D(price)-D('.01')),price),902,self.cfg,903)
        return self.engine.get(a,900)
    def test_margin_and_fee(self):
        self.assertEqual(self.enter('BTC','.78')['reason'],'insufficient edge after fees')
        self.assertEqual(self.enter('ETH','.77')['status'],'open')
        self.cfg['fee_coefficient']='0'
        self.assertEqual(self.enter('SOL','.79')['status'],'skipped')
    def test_daily(self):
        for a in ASSETS:self.enter(a)
        self.assertLessEqual(D(self.engine.wallet()['risk']),5)
        self.assertGreater(D(self.engine.wallet()['risk']),4)
        self.assertIsNone(self.engine.get('BTC',900)['target'])
        self.assertEqual(self.engine.state(self.cfg,904)['guard']['limited'],'daily loss')
    def test_combined(self):
        self.cfg['daily_risk_pct']='25'
        for a in ASSETS:self.enter(a)
        self.assertLessEqual(D(self.engine.wallet()['risk']),6)
        self.assertGreater(D(self.engine.wallet()['risk']),5)
    def test_net_loss(self):
        from sizer import guard_budget
        acc=dict(available_usd='95',open_risk_usd='1',start_equity_usd='100')
        self.assertEqual(guard_budget(self.cfg,acc)[0],0)
        acc.update(available_usd='95.459')
        self.assertEqual(guard_budget(self.cfg,acc)[0],D('.45'))
        acc.update(available_usd='140',open_risk_usd='0')
        self.assertEqual(guard_budget(self.cfg,acc)[0],D('2.80'))
