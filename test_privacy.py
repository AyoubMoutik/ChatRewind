"""Local checks using fictional inputs only."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import backup
import build_demo


class PrivacyTests(unittest.TestCase):
    def test_demo(self):
        with patch.object(backup, 'adb', side_effect=AssertionError('unexpected phone access')):
            html = build_demo.build()
        self.assertIn('Amina', html)
        self.assertNotIn('secret_marker', html)

    def test_decryption_handoff(self):
        # Stand-in CLI checks argument order without needing a backup or dependency.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            package = root/'wa_crypt_tools'
            package.mkdir()
            (package/'__init__.py').touch()
            (package/'wadecrypt.py').write_text(
                "import sys, pathlib\n"
                "assert sys.argv[1] == 'a'*64\n"
                "assert sys.argv[2].endswith('fixture.crypt15')\n"
                "pathlib.Path(sys.argv[3]).write_bytes(b'SQLite format 3\\x00')\n")
            db = root/'test.db'
            with patch.dict(sys.modules, wa_crypt_tools=object()), \
                 patch.dict('os.environ', PYTHONPATH=folder), \
                 patch.multiple(backup, DB=db, ENCRYPTED=root/'fixture.crypt15'), \
                 patch('getpass.getpass', return_value='a'*64), \
                 patch('subprocess.run', wraps=backup.subprocess.run) as run:
                self.assertTrue(backup.decrypt())
                self.assertNotIn('a'*64, ' '.join(run.call_args.args[0]))
