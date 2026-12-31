"""Receive new 15m locks from the local browser. No account or order endpoints."""
import os,re,sys,csv,json,secrets,threading,time,webbrowser
from paper import Paper
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from capture import ASSETS,record,stop,event_name,append
from sizer import settings,number,paper_cap

FIELDS='asset start received side units max_price available_usd start_equity_usd loss_today_usd open_risk_usd winner confidence threshold lock_seconds'.split()
PAIR=secrets.token_hex(10)
mutex=threading.Lock()

def pairing_code(directory):
    """Persist only for the real server, never for test imports."""
    directory.mkdir(mode=0o700,exist_ok=True)
    path=directory/'paper-pair.key'
    try:
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError:
        pass
    else:
        with os.fdopen(fd,'w',encoding='ascii') as out:
            out.write(secrets.token_hex(16))
    code=path.read_text(encoding='ascii').strip()
    if not re.fullmatch('[0-9a-f]{32}',code):
        raise ValueError('Invalid paper pairing file. Stop and reset pairing.')
    return code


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
    cap=paper_cap(cfg)
    if not amount or (cfg.get('paper_settlement_only') is not True and not 0<cap<number('0.93')): return 'Check paper settings'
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
    def do_GET(self):
        if self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}':
            return self.respond('Local access only',403)
        if self.path=='/state':
            try:
                payload=json.dumps(self.server.paper.state(settings(),round(time.time(),3))).encode()
            except Exception: return self.respond('Check settings and ledger',503)
            kind='application/json'
        elif self.path in ('/','/dashboard.css','/dashboard.js'):
            filename=self.path[1:] or 'dashboard.html'
            kind={'html':'text/html','css':'text/css','js':'text/javascript'}[filename.split('.')[-1]]
            payload=(Path(__file__).parent/'Browser'/filename).read_bytes()
        else: return self.respond('Missing',404)
        self.send_response(200)
        self.send_header('Content-Type',kind+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self'; frame-ancestors 'none'")
        self.send_header('Content-Length',str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
    def log_message(self,*args): pass
    def do_POST(self):
        try:
            if self.path=='/halt':
                host=f'127.0.0.1:{self.server.server_port}'
                self.connection.settimeout(3)
                size=int(self.headers.get('Content-Length',0))
                if not 0<size<=64: return self.respond('Invalid control',400)
                body=self.rfile.read(size)
                if (self.headers.get('Host')!=host or self.headers.get('Origin')!='http://'+host
                    or self.headers.get('X-Desk')!='paper' or self.headers.get('Content-Type')!='application/json'):
                    return self.respond('Local dashboard required',403)
                value=json.loads(body).get('halted')
                if type(value) is not bool: return self.respond('Invalid control',400)
                self.server.paper.halt(value)
                return self.respond('Paused' if value else 'Pause cleared',200)
            n=int(self.headers.get('Content-Length','0'))
            if not 1<=n<=1024 or self.headers.get('Content-Type')!='application/json': return self.respond('Invalid input',400)
            self.connection.settimeout(3)
            raw=self.rfile.read(n)
            if self.path not in ('/lock','/pulse','/pair') or not secrets.compare_digest(self.headers.get('X-Pair',''),PAIR):
                return self.respond('Pairing required',403)
            if self.path=='/pair': return self.respond('Paired',200)
            s=json.loads(raw)
            now=time.time()
            desk=getattr(self.server,'paper',None)
            if self.path=='/pulse':
                if not desk or s.get('asset') not in ASSETS: return self.respond('Unknown asset',400)
                with desk.guard: desk.pulses[s['asset']]=now
                return self.respond('Connected',200)
            cfg=settings()
            status=accept(s,now,cfg)
            if desk and (status.startswith('Saved') or status=='Duplicate'):
                if status!='Duplicate':
                    desk.submit(s,now,cfg)
                elif not desk.get(s['asset'],s['start']):
                    # A previous crash may have left only the original CSV row.
                    with mutex,open('calls.csv',encoding='utf-8-sig') as f:
                        original=next(r for r in csv.DictReader(f) if r['asset']==s['asset'] and int(r['start'])==s['start'])
                    if (original['side']==s['side'] and int(original['lock_seconds'])==s['lock']
                        and int(original['confidence'])==s['confidence']):
                        desk.submit(s,float(original['received']),cfg)
        except Exception as e:
            print('Input blocked',type(e).__name__,flush=True)
            return self.respond('Check data or settings',503)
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
        PAIR=pairing_code(Path(__file__).resolve().parent/'data')
        desk=http.paper=Paper('paper.sqlite',settings())
        threading.Thread(target=desk.reconcile,args=(settings,),daemon=True).start()
        print('Dashboard  http://127.0.0.1:18493/',flush=True)
        def on_quote(row,sent):
            desk.quote(row,sent,settings())
        print('PAPER ONLY. Pair your chart extension using this local code:',PAIR,flush=True)
        for asset in ASSETS:
            threading.Thread(target=record,args=(asset,False,on_quote),daemon=True).start()
        if '--recover' not in sys.argv:
            threading.Thread(target=webbrowser.open,args=('http://127.0.0.1:18493/',),daemon=True).start()
        try: http.serve_forever()
        except KeyboardInterrupt: stop.set()
