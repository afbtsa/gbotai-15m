"""Offline order and restart tests. Only the loopback dashboard is contacted."""
import json,threading,unittest
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from bridge import Handler,ThreadingHTTPServer
from paper import Paper
from test_paper import signal,tick
from test_replay import sample
from replay import simulate
from portfolio import chronological
from capture import resolve,market_slug,event_name,ASSETS

class ExecutionTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'desk.sqlite'
        self.cfg=json.loads(Path('settings.example.json').read_text())
        self.db=Paper(self.path,self.cfg)
        self.addCleanup(lambda:self.db.db.close())
    def restart(self):
        self.db.db.close()
        self.db=Paper(self.path,self.cfg)
    def enter(self):
        self.db.submit(signal('BTC'),901,self.cfg)
        self.db.quote(tick('BTC',903,'.39','.40'),902,self.cfg,903)
    def bid(self,t,depth=1):
        self.db.quote(tick('BTC',t,'.93','.94',depth),t-1,self.cfg,t)
    def test_partial_restart_settlement(self):
        self.enter()
        self.bid(906)
        self.assertEqual(D(self.db.wallet()['risk']),D('.42'))
        self.restart()
        self.bid(906)
        self.bid(910)
        c=self.db.get('BTC',900)
        self.assertEqual((c['remaining'],len(c['fills'])),(1,1))
        self.assertEqual(D(c['net']),D('.50'))
        self.db.settle('BTC',900,'DOWN',1800)
        self.db.settle('BTC',900,'UP',1801)
        self.assertEqual(D(self.db.wallet()['realized']),D('.08'))
        self.assertEqual(D(self.db.wallet()['risk']),0)
        self.assertEqual(D(self.db.wallet()['loss']),D('.42'))
    def test_stream_and_replay(self):
        self.enter()
        self.bid(906)
        self.bid(909)
        self.bid(912,2)
        call,quotes=sample()
        for i,row in enumerate(quotes[1:4]):
            row.update(bid='.93',ask='.94',bid_size=(1,1,2)[i])
        r=simulate(self.cfg,call,quotes,(0,))[0]
        self.assertEqual((r['target_qty'],r['fill_count'],r['net']),(2,2,D('1.00')))
        self.assertEqual(D(self.db.wallet()['realized']),r['net'])
    def test_concurrent_duplicate(self):
        self.enter()
        other=Paper(self.path,self.cfg)
        self.addCleanup(other.db.close)
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda d:d.quote(tick('BTC',906,'.93','.94',1),905,self.cfg,906),[self.db,other]))
        self.assertEqual(len(self.db.get('BTC',900)['fills']),1)
    def test_partial_cash_timing(self):
        self.cfg.update(max_open_pct='1',mode='fixed')
        call,quotes=sample()
        quotes[1].update(bid='.93',ask='.94',bid_size=1)
        entries=[(902,call,quotes)]
        for a,t in [('ETH',903),('SOL',906)]:
            c,q=sample()
            c.update(asset=a,received=t-1)
            for row in q: row.update(asset=a,received=row['received']+t-902)
            entries.append((t,c,[r for r in q if r['received']<1800]))
        trades,blocked=chronological(self.cfg,entries,(0,),simulate)
        self.assertEqual([r['asset'] for r in blocked],['ETH'])
        self.assertEqual([r['contracts'] for r in trades],[2,1])
    def test_halt(self):
        self.enter()
        self.db.submit(signal('ETH'),901,self.cfg)
        self.db.halt(True)
        self.restart()
        self.assertTrue(self.db.halted())
        self.db.submit(signal('SOL'),902,self.cfg)
        self.bid(906,2)
        self.db.halt(False)
        for a in ('ETH','SOL'):
            self.assertEqual(self.db.get(a,900)['status'],'skipped')
        self.assertEqual(self.db.get('BTC',900)['status'],'target')
    def test_local_control(self):
        with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
            server.paper=self.db
            threading.Thread(target=server.serve_forever,daemon=True).start()
            base=f'http://127.0.0.1:{server.server_port}'
            def request(origin):
                req=Request(base+'/halt',b'{"halted":true}',{'Content-Type':'application/json','X-Desk':'paper','Origin':origin})
                with urlopen(req,timeout=3) as response:return response.status
            try:
                with self.assertRaises(HTTPError) as ex: request('https://example.invalid')
                self.assertEqual(ex.exception.code,403)
                ex.exception.close()
                self.assertFalse(self.db.halted())
                self.assertEqual(request(base),200)
                self.assertTrue(self.db.halted())
            finally: server.shutdown()
    def test_verified_market(self):
        for a in ASSETS:
            slug=market_slug(a,900)
            event=dict(slug=event_name(a,900),startDate='1970-01-01T00:15:00Z',endDate='1970-01-01T00:30:00Z',
                       markets=[dict(slug=slug,description='settle to Up CF Benchmarks')])
            with patch('capture.fetch',return_value={'event':event}):
                self.assertEqual(resolve(a,900),slug)
                event['markets'][0]['slug']=market_slug(a,1800)
                self.assertRaises(ValueError,resolve,a,900)

class RecoveryTests(unittest.TestCase):
    def test_reconnect_revalidates(self):
        from capture import record
        with patch('capture.stop') as flag,patch('capture.resolve',return_value='slug') as resolve_mock, \
                patch('capture.snapshot',side_effect=[TimeoutError(),[900,'BTC',905,D('.4'),2,D('.41'),3]]), \
                patch('capture.append') as append,patch('capture.time.time',return_value=905):
            flag.is_set.side_effect=[False,False,True]
            record('BTC',False)
            self.assertEqual(resolve_mock.call_count,2)
            append.assert_called_once()

class FreshnessTests(unittest.TestCase):
    def test_cache_age(self):
        from capture import fetch
        with patch('capture.urllib.request.urlopen') as open_url:
            response=open_url.return_value.__enter__.return_value
            response.headers={'Age':'29'}
            with self.assertRaisesRegex(ValueError,'cached'): fetch('markets/example/book')
            self.assertIn('/book?ts=',open_url.call_args.args[0].full_url)
            response.headers={'Age':'0'}
            response.read.return_value=b'{}'
            self.assertEqual(fetch('markets/example/book'),{})
    def test_before_lock_and_late(self):
        cfg=json.loads(Path('settings.example.json').read_text())
        call,q=sample()
        q[0].update(sent=900,ask='.50')
        q[1].update(sent=901,ask='.60')
        self.assertEqual(simulate(cfg,call,q,(0,))[0]['entry_time'],908)
        q[2].update(sent=909)
        with self.assertRaisesRegex(ValueError,'future request'): simulate(cfg,call,q,(0,))
