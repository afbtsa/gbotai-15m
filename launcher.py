"""Hold one local application lock so an update cannot interrupt a recorder."""
import os
from pathlib import Path
import time
import subprocess
import sys
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parent

@contextmanager
def exclusive(path):
    with open(path, 'a+b') as f:
        if f.tell()==0: f.write(b'1'); f.flush()
        f.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield

def supervise():
    delay=2
    retry=False
    while True:
        started=time.monotonic()
        command=[sys.executable,'bridge.py']
        if retry: command.append('--recover')
        try:
            code=subprocess.call(command)
        except KeyboardInterrupt:
            return 0
        if code in (0,130,-2,3221225786,-1073741510): return 0
        if time.monotonic()-started>120: delay=2
        print(f'Recorder exited ({code}). Restarting in {delay}s. Ctrl+C stops recovery.',flush=True)
        try: time.sleep(delay)
        except KeyboardInterrupt: return 0
        retry=True
        delay=min(60,delay*2)

def launch():
    os.chdir(ROOT)
    with exclusive('session.lock'):
        process = subprocess.run([sys.executable,'updater.py'])
        if process.returncode not in (0,2):
            print('Updater interrupted. Check the installation before restarting.')
            return 1
        # The console delivers Ctrl+C to the whole process group. Keep the lock
        # while the menu handles an interrupted recording.
        if '--record' in sys.argv: return supervise()
        child=subprocess.Popen([sys.executable,'menu.py'])
        while True:
            try: return child.wait()
            except KeyboardInterrupt: continue

if __name__=='__main__':
    try: sys.exit(launch())
    except OSError as e:
        print('Close any other GBOTai session and check the folder permissions.', e)
        sys.exit(1)
