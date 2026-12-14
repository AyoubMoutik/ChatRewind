"""Rebuild demo.html exclusively from the synthetic test fixture."""
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import backup
import report
from test_wrapped import fixture


def build():
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        fixture(root)
        args = ['report.py', '--years', '2023', '2024', '2025', '--name', 'Demo']
        with patch.multiple(backup, HERE=root, DB=root/'sample.db',
                            CONTACTS=root/'missing', TIMEZONE=root/'timezone.txt',
                            _tz=False, phone_connected=lambda: False), patch.object(sys, 'argv', args):
            report.main()
        html = (root/'report.html').read_text(encoding='utf-8')
        if 'secret_marker' in html or 'Amina' not in html:
            raise ValueError('Unexpected demo content')
        return html


if __name__ == '__main__':
    (backup.HERE/'demo.html').write_text(build(), encoding='utf-8')
