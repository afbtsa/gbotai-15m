from launcher import supervise
import subprocess
import sys
import os
from pathlib import Path
from sizer import settings

def menu():
    settings()
    print('GBOTai 15m | PAPER ONLY | v'+Path('VERSION').read_text().strip())
    print('Folder',Path.cwd())
    actions={'9':['replay.py','--resolve','--research'],'1':['bridge.py'],'2':['capture.py','--all'],'3':['replay.py','--resolve'],
             '5':['-m','unittest','-q'],'7':['updater.py','--manual']}
    while True:
        print("""
1  Dashboard and recorder         5  Run tests
2  Record all six books only       6  Read setup guide
3  Replay stops and 93c target     7  Check for updates now
4  Edit local settings             8  Quit
9  Compare entry caps and stops on earlier and later rounds
""")
        try: choice=input('Select 1-9 > ').strip()
        except (KeyboardInterrupt,EOFError): return
        if choice=='8': return
        if choice in ('4','6'):
            os.startfile('settings.json' if choice=='4' else 'README.txt')
        if choice in actions:
            try:
                status=supervise() if choice=='1' else subprocess.call([sys.executable,*actions[choice]])
                if choice=='7':
                    print('Restart Start.bat to use the checked version.')
                    return
                if status: print('Command ended with status',status)
            except KeyboardInterrupt:
                print('Recording stopped.')
if __name__=='__main__': menu()
