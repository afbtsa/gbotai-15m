import unittest
from unittest.mock import patch
from pathlib import Path
import tempfile
import connect

class TestConnect(unittest.TestCase):
    def test_handoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'Browser').mkdir()
            (root/'data').mkdir()
            key=root/'data'/'paper-pair.key'
            key.write_text('test')
            link=root/'Browser'/'connect.local.key'
            with self.assertRaises(KeyboardInterrupt):
                with connect.handoff(root):
                    self.assertTrue(link.samefile(key))
                    raise KeyboardInterrupt
            self.assertFalse(link.exists())
            link.write_text('other')
            with self.assertRaises(ValueError):
                with connect.handoff(root):
                    self.fail()
            self.assertEqual(link.read_text(),'other')
            self.assertEqual(key.read_text(),'test')

    def test_start_or_reuse(self):
        for offline in (False,True):
            readings=([None] if offline else [])+[set(),connect.ASSETS]
            with patch('connect.status',side_effect=readings), patch('connect.handoff'), \
                 patch('connect.webbrowser.open') as browser, patch('connect.time.sleep'), \
                 patch('connect.subprocess.CREATE_NEW_CONSOLE',1,create=True),patch('connect.subprocess.Popen') as start:
                connect.connect()
                self.assertEqual(start.call_count,int(offline))
                browser.assert_called_once_with(connect.URL+'#connect')
