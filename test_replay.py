import unittest
from replay import simulate,settings,STOPS,D
from capture import event_name
import json
from pathlib import Path

def sample():
    call=dict(asset='BTC',start=900,received=901,side='UP',units=2,max_price='.70',
              available_usd=100,start_equity_usd=100,loss_today_usd=0,open_risk_usd=0,winner='DOWN')
    quotes=[dict(asset='BTC',start=900,received=t,bid='.39',ask='.40',bid_size=30,ask_size=30) for t in range(902,1800,3)]
    return call,quotes
class Tests(unittest.TestCase):
    def setUp(self):
        self.cfg=json.loads(Path('test_config.json').read_text())
        self.call,self.rows=sample()
    def replay(self): return simulate(self.cfg,self.call,self.rows)
    def test_modes(self):
        for mode,n in [('percent',2),('fixed',2),('recommended',4)]:
            self.cfg['mode']=mode
            self.assertEqual(self.replay()[0]['contracts'],n)
    def test_bad_units(self):
        self.cfg['mode']='recommended'
        self.call['units']=''
        self.assertRaises(ValueError,self.replay)
    def test_down(self):
        self.call['side']='DOWN'
        for q in self.rows[2:4]: q.update(bid='.05',ask='.07')
        r=self.replay()[0]
        self.assertEqual((r['entry'],r['reason'],r['exit_price']),(D('.61'),'target',D('.93')))
    def test_target(self):
        for row in self.rows[1:3]: row.update(bid='.93',ask='.94')
        self.assertEqual(self.replay()[0]['net'],D('1.01'))
    def test_first_bid(self):
        self.cfg['target_samples']=1
        self.rows[2].update(bid='.95',ask='.96')
        self.assertEqual(self.replay()[0]['reason'],'target')
    def test_touch(self):
        self.rows[2].update(bid='.95',ask='.96')
        self.assertEqual(self.replay()[0]['reason'],'settled')
    def test_depth(self):
        for row in self.rows[2:5]: row.update(bid='.93',ask='.94',bid_size=1)
        self.assertEqual(self.replay()[0]['reason'],'settled')
    def test_stop(self):
        self.rows[1].update(bid='.29')
        self.rows[2].update(bid='.20')
        r=self.replay()
        self.assertEqual(r[STOPS.index(10)]['exit_price'],D('.20'))
        self.assertEqual(r[0]['net'],D('-.84'))
    def test_gap(self):
        del self.rows[60:65]
        self.assertRaises(ValueError,self.replay)
    def test_stale(self):
        del self.rows[:4]
        self.assertRaises(ValueError,self.replay)
    def test_target_entry(self):
        self.call['max_price']='.99'
        self.rows[0]['ask']='.93'
        self.assertRaises(ValueError,self.replay)
    def test_window(self):
        self.assertRaises(ValueError,event_name,'BTC',1200)
        self.rows[0]['asset']='ETH'
        self.assertRaises(ValueError,self.replay)
    def test_risk(self):
        self.call['loss_today_usd']=3
        self.assertRaises(ValueError,self.replay)
    def test_missing_settle(self):
        self.call['winner']=''
        self.assertRaises(ValueError,self.replay)
    def test_missing_end(self):
        self.rows=self.rows[:-5]
        self.assertRaises(ValueError,self.replay)
if __name__=='__main__': unittest.main()
