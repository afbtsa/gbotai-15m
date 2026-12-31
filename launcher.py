"""Hold one local application lock so an update cannot interrupt a recorder."""
import os
from pathlib import Path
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

def launch():
    os.chdir(ROOT)
    with exclusive('session.lock'):
        process = subprocess.run([sys.executable,'updater.py'])
        if process.returncode not in (0,2):
            print('Updater interrupted. Check the installation before restarting.')
            return 1
        # The console delivers Ctrl+C to the whole process group. Keep the lock
        # while the menu handles an interrupted recording.
        child=subprocess.Popen([sys.executable,'bridge.py' if '--record' in sys.argv else 'menu.py'])
        while True:
            try: return child.wait()
            except KeyboardInterrupt: continue

if __name__=='__main__':
    try: sys.exit(launch())
    except OSError as e:
        print('Close any other GBOTai session and check the folder permissions.', e)
        sys.exit(1)
