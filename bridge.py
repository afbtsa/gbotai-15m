"""Receive new 15m locks from the local browser. No account or order endpoints."""
import csv,json,secrets,threading,time
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from capture import ASSETS,record,stop,event_name,append
from sizer import settings,number

FIELDS='asset start received side units max_price available_usd start_equity_usd loss_today_usd open_risk_usd winner confidence threshold lock_seconds'.split()
PAIR=secrets.token_hex(10)
mutex=threading.Lock()

def accept(s,now,cfg,path='calls.csv'):
    if not isinstance(s,dict) or any(type(s.get(k)) is not int for k in ('ms','start','lock','left','threshold','confidence')):
        return 'Malformed lock'
    a,side,start=s['asset'],s['side'],s['start']
    if cfg['paused'] is not False: return 'Paused'
    if a not in ASSETS or side not in ('UP','DOWN') or start!=int(now)//900*900:
        return 'Invalid market or round'
    if not 0<=s['lock']<900 or not 0<s['left']<=900: return 'Invalid clock'
    t=s['ms']/1000
    if not 0<=now-t<=4 or not start<=t<start+900 or abs(start+900-t-s['left'])>3: return 'Clock mismatch'
    if not -1<=now-start-s['lock']<=float(number(cfg['max_age_seconds'])): return 'Stale lock'
    if start+900-now<=float(number(cfg['min_time_left_seconds'])): return 'Too late'
    if not (cfg['thresholds'][a]==s['threshold']<=s['confidence']<=100): return 'Check confidence setting'
    amount=number(cfg['paper_cash_usd'])
    cap=number(cfg['paper_max_entry'])
    if not amount or not 0<cap<number('0.93'): return 'Check paper settings'
    with mutex:
        if Path(path).exists():
            with open(path,encoding='utf-8-sig',newline='') as f:
                rdr=csv.DictReader(f)
                if rdr.fieldnames!=FIELDS: return 'Check calls.csv header'
                if any(r['asset']==a and int(r['start'])==start for r in rdr):return 'Duplicate'
        append(path,FIELDS,[a,start,round(now,3),side,'',cap,amount,amount,0,0,'',s['confidence'],s['threshold'],s['lock']])
    print('LOCK RECORDED',event_name(a,start),side,s['confidence'],flush=True)
    return 'Saved for replay' if cfg['mode']!='recommended' else 'Saved without units, sizing blocked'

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):
        try:
            if self.path!='/lock' or not secrets.compare_digest(self.headers.get('X-Pair',''),PAIR):
                return self.respond('Pairing required',403)
            n=int(self.headers.get('Content-Length','0'))
            if not 1<=n<=1024 or self.headers.get('Content-Type')!='application/json': return self.respond('Invalid input',400)
            self.connection.settimeout(3)
            s=json.loads(self.rfile.read(n))
            status=accept(s,time.time(),settings())
        except Exception as e:
            print('Input blocked',type(e).__name__,flush=True)
            return self.respond('Check data or settings',400)
        self.respond(status,200)
    def respond(self,status,code):
        out=json.dumps(dict(status=status)).encode()
        self.send_response(code)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(out)))
        self.end_headers()
        self.wfile.write(out)

if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',18493),Handler) as http:
        print('PAPER ONLY. Pair your chart extension using this local code:',PAIR,flush=True)
        for asset in ASSETS:
            threading.Thread(target=record,args=(asset,False),daemon=True).start()
        try: http.serve_forever()
        except KeyboardInterrupt: stop.set()
