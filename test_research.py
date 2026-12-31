import json,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from paper import Paper
from replay import STOPS,simulate,D
from research import compare
from test_paper import signal,tick
from test_replay import sample

def fixture(i,asset='BTC'):
    call,quotes=sample()
    start=900*i
    call.update(asset=asset,start=start,received=start+1,max_price='.92')
    for t in quotes:
        t.update(asset=asset,start=start,received=t['received']+start-900)
    quotes[2].update(bid='.93',ask='.95')
    return start+2,call,quotes

class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.cfg=json.loads(Path('settings.example.json').read_text())
    def test_split(self):
        data=[fixture(i,a) for i in range(1,11) for a in ('BTC','ETH')]
        rows=compare(self.cfg,data,STOPS,simulate)
        self.assertEqual(len(rows),39)
        self.assertEqual(rows[0]['trades'],14)
        self.assertEqual(rows[-2]['trades'],6)
        self.assertEqual(rows[-2]['targets'],6)
        self.assertEqual(rows[-1]['targets'],0)
        self.assertGreater(rows[-1]['drawdown_usd'],0)
        for _,call,q in data[-6:]:
            call['winner']='UP'
            q[2].update(bid='.39',ask='.40')
        changed=compare(self.cfg,data,STOPS,simulate)
        self.assertEqual(rows[:-4],changed[:-4])
        for k in ('stop_cents','cap_cents'): self.assertEqual(rows[-1][k],changed[-1][k])
    def test_empty(self):
        self.assertFalse(compare(self.cfg,[fixture(1)],STOPS,simulate))
        a,b=fixture(1),fixture(2)
        a[1]['winner']=''
        b[2].pop(3)
        b[2].pop(3)
        rows=compare(self.cfg,[a,b],STOPS,simulate)
        self.assertFalse(any(r['variant']=='selected' for r in rows))
        self.assertIn('gap',rows[-2]['exclusions'])
    def test_filters(self):
        call,quotes=sample()
        for key,value in [('paper_max_entry','.39'),('min_target_profit_cents','51'),('max_spread_cents','0.9')]:
            with self.assertRaises(ValueError): simulate(dict(self.cfg,**{key:value}),call,quotes)
        self.assertEqual(simulate(dict(self.cfg,max_spread_cents='1'),call,quotes)[0]['entry'],D('.40'))
    def test_pending_and_mismatch(self):
        with TemporaryDirectory() as tmp:
            db=Paper(Path(tmp)/'paper.db',self.cfg)
            try:
                for i in (1,2,3):
                    s=900*i
                    db.submit(signal('BTC',s),s+1,self.cfg)
                    db.quote(tick('BTC',s+3),s+2,self.cfg,s+3)
                    if i==2:
                        self.assertEqual(db.get('BTC',s)['reason'],'pending settlement')
                        db.settle('BTC',900,'UP',s+5)
                        wallet=db.wallet()
                        wallet['risk']='0.01'
                        with db.db: db.db.execute('UPDATE wallet SET body=?',(json.dumps(wallet),))
                self.assertEqual(db.get('BTC',2700)['reason'],'wallet risk mismatch')
            finally: db.db.close()
    def test_restart_target(self):
        self.cfg['target_samples']=2
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'paper.db'
            db=Paper(path,self.cfg)
            try:
                db.submit(signal('BTC'),901,self.cfg)
                db.quote(tick('BTC'),902,self.cfg,903)
                for t in (906,906,909):
                    db.quote(tick('BTC',t,'.93','.94'),t-1,self.cfg,t)
                    self.assertEqual(db.get('BTC',900)['status'],'target' if t==909 else 'open')
                    db.db.close()
                    db=Paper(path,self.cfg)
            finally: db.db.close()
