"""Start or reuse the local paper recorder and reconnect the unpacked extension."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request
import webbrowser
from contextlib import contextmanager
from launcher import ROOT, exclusive

URL='http://127.0.0.1:18493/'
ASSETS=set('BTC ETH SOL XRP BNB ZEC'.split())

class LocalOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

def status():
    try:
        client=urllib.request.build_opener(urllib.request.ProxyHandler({}),LocalOnly())
        with client.open(URL+'state',timeout=3) as result:
            state=json.load(result)
        return {asset for asset,stamp in state['pulses'].items()
                if asset in ASSETS and 0<=time.time()-stamp<=15}
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        return None

@contextmanager
def handoff(root):
    key=root/'data'/'paper-pair.key'
    link=root/'Browser'/'connect.local.key'
    if not link.exists():
        os.link(key,link)
    if not link.samefile(key):
        raise ValueError('Unexpected local link. No changes made.')
    try:
        yield
    finally:
        if link.exists() and link.samefile(key):
            link.unlink()

def connect():
    if status() is None:
        print('Starting the paper recorder...',flush=True)
        subprocess.Popen([sys.executable,'launcher.py','--record'],cwd=ROOT,
                         creationflags=subprocess.CREATE_NEW_CONSOLE)
        for _ in range(90):
            time.sleep(1)
            if status() is not None:
                break
        else:
            raise ValueError('Recorder unavailable. Check the recorder window.')
    print('Keep this window open. In Chrome, reload the GBOTai extension once after updating.')
    print('If prompted, click Pair & watch all charts and allow site access. Leave the code blank.',flush=True)
    with handoff(ROOT):
        webbrowser.open(URL+'#connect')
        last=None
        for _ in range(120):
            active=status()
            if active is None:
                raise ValueError('Recorder stopped responding.')
            if active!=last:
                print(f'{len(active)}/6 charts connected.', 'Missing:', ', '.join(sorted(ASSETS-active)) or 'none',flush=True)
                last=active
            if active==ASSETS:
                return
            time.sleep(1)
    raise ValueError('Check missing signed-in chart tabs and site access, then run Connect again.')

if __name__=='__main__':
    try:
        with exclusive(ROOT/'connect.lock'):
            connect()
    except (OSError,ValueError) as error:
        sys.exit(str(error))
