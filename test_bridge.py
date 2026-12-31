import tempfile,unittest,threading,json,urllib.request,urllib.error,os,time
from pathlib import Path
from bridge import accept,settings,Handler,ThreadingHTTPServer,PAIR
from replay import read,simulate
from test_replay import sample

class TestLock(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)/'calls.csv'
        self.cfg=json.loads(Path('test_bridge_config.json').read_text())
        self.s=dict(asset='SOL',side='DOWN',confidence=79,threshold=75,lock=532,left=367,start=900,ms=1433000)
    def check(self,now=1433,**kw):
        return accept({**self.s,**kw},now,self.cfg,self.path)
    def test_no_cap(self):
        self.cfg['paper_settlement_only']=True
        self.assertEqual(self.check(),'Saved for replay')
        self.assertGreater(float(next(read(self.path))['max_price']),.9999)
    def test_stale_image(self):
        self.assertEqual(self.check(now=1509,ms=1509000,left=291),'Stale lock')
    def test_wrong_threshold(self):
        self.assertEqual(self.check(asset='BNB'),'Check confidence setting')
    def test_clock(self):
        self.assertEqual(self.check(left=123),'Clock mismatch')
    def test_confidence(self):
        self.assertEqual(self.check(confidence=74),'Check confidence setting')
    def test_repeat(self):
        self.assertEqual(self.check(),'Saved for replay')
        self.assertEqual(self.check(side='UP'),'Duplicate')
        self.assertEqual(len(list(read(self.path))),1)
    def test_modes(self):
        self.cfg['mode']='recommended'
        self.assertIn('without units',self.check())
    def test_loopback(self):
        with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                url='http://127.0.0.1:%s/lock'%server.server_port
                req=urllib.request.Request(url,b'{}',{'Content-Type':'application/json','X-Pair':'bad'})
                with self.assertRaises(urllib.error.HTTPError) as cm: urllib.request.urlopen(req,timeout=2)
                self.assertEqual(cm.exception.code,403)
                cm.exception.close()
                req.add_header('X-Pair',PAIR)
                pair=urllib.request.Request(url.replace('/lock','/pair'),b'{}',{'Content-Type':'application/json','X-Pair':PAIR})
                with urllib.request.urlopen(pair,timeout=3) as r:self.assertEqual(json.load(r),{'status':'Paired'})
                with urllib.request.urlopen(req,timeout=2) as r:self.assertEqual(json.load(r)['status'],'Malformed lock')
            finally: server.shutdown()
    def test_http_lock(self):
        from unittest.mock import patch
        with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                url='http://127.0.0.1:%s/lock'%server.server_port
                req=urllib.request.Request(url,json.dumps(self.s).encode(),{'Content-Type':'application/json','X-Pair':PAIR})
                with patch('bridge.accept',side_effect=lambda s,now,cfg: accept(s,1433,self.cfg,self.path)):
                    for response in ['Saved for replay','Duplicate']:
                        with urllib.request.urlopen(req,timeout=2) as r:self.assertEqual(json.load(r)['status'],response)
                self.assertEqual(len(list(read(self.path))),1)
            finally: server.shutdown()
    def test_paired(self):
        self.check()
        row=next(read(self.path))
        row['winner']='DOWN'
        _,quotes=sample()
        for q in quotes:q['asset']='SOL'
        plans=simulate(self.cfg,row,quotes)
        self.assertEqual(len(plans),7)
        self.assertEqual(plans[0]['side'],'DOWN')
        self.assertEqual(plans[0]['entry_time'],1436)

class Reconnect(unittest.TestCase):
    def test_persistent_code(self):
        from bridge import pairing_code
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'data'
            first=pairing_code(root)
            self.assertEqual(len(first),32)
            self.assertEqual(first,pairing_code(root))
            (root/'paper-pair.key').unlink()
            self.assertNotEqual(first,pairing_code(root))
            (root/'paper-pair.key').write_text('invalid')
            with self.assertRaises(ValueError):pairing_code(root)
    def test_supervisor(self):
        import launcher
        from unittest.mock import patch
        with patch('launcher.subprocess.call',side_effect=[1,1,0]) as run,patch('launcher.time.sleep') as sleep:
            self.assertEqual(launcher.supervise(),0)
            self.assertEqual([t.args[0] for t in sleep.call_args_list],[2,4])
            self.assertIn('--recover',run.call_args.args[0])
        with patch('launcher.subprocess.call',return_value=130) as run:
            self.assertEqual(launcher.supervise(),0)
            run.assert_called_once()
