"""Update only from the dedicated main branch. Trust writers to this repo."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

REMOTE='https://github.com/afbtsa/gbotai-15m.git'
ROOT=Path(__file__).resolve().parent
REQUIRED={'Review.bat','review.py','test_review.py','VERSION','Start.bat','launcher.py','updater.py','menu.py','Browser/manifest.json',
          'settings.example.json','bridge.py','capture.py','sizer.py','replay.py',
          'test_bridge.py','test_replay.py','test_capture.js','test_paper.py','paper.py','portfolio.py','research.py','test_research.py','execution.py','test_execution.py','test_dashboard.js','test_connect.js',
          'Browser/dashboard.html','Browser/dashboard.css','Browser/dashboard.js'}
VALID=re.compile(r'(?:[A-Za-z0-9_-]+\.(?:py|js|bat|txt|md)|test[_a-z]+\.json|settings\.example\.json|VERSION|\.gitignore|\.gitattributes|Browser/[A-Za-z0-9_-]+\.(?:js|html|json|css))\Z')

def require(ok,reason):
    if not ok: raise ValueError(reason)

def command(path,*args,timeout=40):
    env=dict(os.environ,GIT_TERMINAL_PROMPT='0',GCM_INTERACTIVE='never',PYTHONDONTWRITEBYTECODE='1')
    p=subprocess.run(args,cwd=path,env=env,stdin=subprocess.DEVNULL,capture_output=True,
                     timeout=timeout,encoding='utf-8',errors='replace')
    if p.returncode: raise ValueError('Failed '+str(args[1])+' — check GitHub access, tests and local files.')
    return p.stdout.strip()

def git(path,*args):
    return command(path,'git',*args)

def clean(path):
    require(git(path,'symbolic-ref','--short','HEAD')=='main','Local branch is not main.')
    require(not git(path,'status','--porcelain','--untracked-files=no'),'Local code has edits.')

def validate(stage):
    version=(stage/'VERSION').read_text().strip()
    require(re.fullmatch(r'\d+\.\d+\.\d+',version),'Invalid version.')
    require(json.loads((stage/'Browser/manifest.json').read_text())['version']==version,'Extension version mismatch.')
    json.loads((stage/'settings.example.json').read_text())
    command(stage,sys.executable,'-m','compileall','-q','.')
    command(stage,sys.executable,'-m','unittest','-q','test_bridge','test_replay','test_paper','test_research','test_execution','test_review','test_launcher_connect')
    if shutil.which('node'):
        for script in (stage/'Browser').glob('*.js'): command(stage,'node','--check',str(script))
        command(stage,'node','test_capture.js')
        command(stage,'node','test_dashboard.js')
        command(stage,'node','test_connect.js')

def update(path,remote,manual=False):
    if not manual and (path/'NO_AUTO_UPDATE').exists(): return 'Automatic updates disabled locally.'
    if not (path/'.git').is_dir(): return 'Standalone copy. Use Install.bat for automatic updates.'
    require(git(path,'remote','get-url','origin')==remote,'Unexpected origin.')
    clean(path)
    old=git(path,'rev-parse','HEAD')
    git(path,'fetch','--quiet','--no-tags','--no-recurse-submodules','origin','refs/heads/main')
    new=git(path,'rev-parse','--verify','FETCH_HEAD^{commit}')
    if old==new: return 'Up to date at '+old[:10]
    git(path,'merge-base','--is-ancestor',old,new)
    names=set()
    for entry in git(path,'ls-tree','-r',new).splitlines():
        meta,filename=entry.split('\t',1)
        require(meta.startswith('100644 blob ') and VALID.fullmatch(filename),'Unexpected file in update.')
        names.add(filename)
    require(REQUIRED<=names and len(names)==len({name.casefold() for name in names}),'Incomplete update.')
    existing=set(git(path,'ls-files').splitlines())
    for name in names-existing:
        require(not os.path.lexists(path/name),'New file would overwrite local content.')
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        stage=base/'stage'
        stage.mkdir()
        git(path,'archive','--format=zip','-o',str(base/'candidate.zip'),new)
        with zipfile.ZipFile(base/'candidate.zip') as z:
            require({i.filename for i in z.infolist() if not i.is_dir()}==names,'Archive mismatch.')
            for name in names:
                z.extract(name,stage)
        validate(stage)
    clean(path)
    require(git(path,'rev-parse','HEAD')==old,'Install changed during update.')
    git(path,'update-ref','refs/gbot/previous',old)
    try:
        git(path,'merge','--ff-only','--no-overwrite-ignore',new)
    except (OSError,ValueError,subprocess.SubprocessError):
        if git(path,'rev-parse','HEAD')!=old or git(path,'status','--porcelain','--untracked-files=no'):
            raise RuntimeError('Checkout interrupted. Review git status before starting.')
        raise
    require(git(path,'rev-parse','HEAD')==new,'Could not verify new revision.')
    return 'Updated '+old[:10]+' -> '+new[:10]+'. Reload the unpacked Chrome extension and reconnect the watcher.'

if __name__=='__main__':
    try: print(update(ROOT,REMOTE,'--manual' in sys.argv))
    except (ValueError,KeyError,OSError,subprocess.SubprocessError,zipfile.BadZipFile) as exc:
        print('Update skipped.',exc)
        sys.exit(2)
