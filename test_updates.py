"""Local Git fixture, no external network and no GitHub credentials."""
import tempfile
import shutil
from pathlib import Path
import unittest
from launcher import exclusive
from updater import update,git,VALID,ROOT

@unittest.skipUnless(shutil.which('git'),'Git not installed')
class UpdateTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src=Path(tmp.name)/'source'
        self.src.mkdir()
        self.dest=Path(tmp.name)/'install'
        for f in ROOT.rglob('*'):
            rel=f.relative_to(ROOT)
            if VALID.fullmatch(rel.as_posix()) and f.is_file():
                (self.src/rel).parent.mkdir(exist_ok=True)
                shutil.copyfile(f,self.src/rel)
        git(self.src,'init','-q','-b','main')
        self.commit()
        git(self.src,'clone','-q',str(self.src),str(self.dest))
        self.old=git(self.dest,'rev-parse','HEAD')
    def commit(self):
        git(self.src,'add','-f','.')
        git(self.src,'-c','user.name=Test','-c','user.email=test@example.invalid','-c','commit.gpgsign=false','commit','-qm','fixture')
    def run_update(self):
        return update(self.dest,git(self.dest,'remote','get-url','origin'))
    def test_happy(self):
        for name in ('settings.json','calls.csv','BTC.csv'):
            (self.dest/name).write_text('local only')
        (self.src/'README.txt').write_text('New guide')
        self.commit()
        self.assertIn('Updated',self.run_update())
        self.assertEqual(git(self.dest,'rev-parse','refs/gbot/previous'),self.old)
        self.assertEqual((self.dest/'README.txt').read_text(),'New guide')
        for name in ('settings.json','calls.csv','BTC.csv'):
            self.assertEqual((self.dest/name).read_text(),'local only')
        self.assertIn('Up to date',self.run_update())
    def test_broken_code(self):
        (self.src/'menu.py').write_text('syntax error here')
        self.commit()
        with self.assertRaises(ValueError): self.run_update()
        self.assertEqual(git(self.dest,'rev-parse','HEAD'),self.old)
    def test_user_file(self):
        (self.src/'settings.json').write_text('bad')
        self.commit()
        with self.assertRaisesRegex(ValueError,'Unexpected file'): self.run_update()
    def test_dirty(self):
        (self.dest/'menu.py').write_text('custom')
        with self.assertRaisesRegex(ValueError,'edits'): self.run_update()
    def test_unexpected_origin(self):
        with self.assertRaisesRegex(ValueError,'origin'): update(self.dest,'untrusted')
    def test_pause(self):
        (self.dest/'NO_AUTO_UPDATE').touch()
        self.assertIn('disabled',self.run_update())
    def test_lock(self):
        path=self.dest/'session.lock'
        with exclusive(path):
            with self.assertRaises(OSError):
                with exclusive(path): pass
