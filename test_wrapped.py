"""Synthetic database and report checks. No phone or local history required."""
from contextlib import closing
import datetime as dt
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import backup
import report


def fixture(root):
    db = sqlite3.connect(root/'sample.db')
    db.executescript("""
        create table message(_id integer primary key, chat_row_id, from_me, timestamp, message_type, text_data, sender_jid_row_id);
        create table message_media(message_row_id primary key, media_duration);
        create table chat(_id, jid_row_id, subject);
        create table jid(_id,user,server);
        create table jid_map(lid_row_id,jid_row_id);
        create table lid_display_name(lid_row_id,display_name);
        create table group_participant_user(group_jid_row_id,user_jid_row_id);
        insert into jid values(1,'11','lid'),(2,'22','lid'),(3,'33','g.us'),(4,'44','lid');
        insert into lid_display_name values(1,'Amina'),(2,'Samir'),(4,'Zara');
        insert into chat values(1,1,null),(2,2,null),(3,3,'Book club');
        insert into group_participant_user values(3,4);
    """)
    def add(y,m,d,h,chat,mine,kind=0):
        stamp=int(dt.datetime(y,m,d,h).timestamp()*1000)
        row=db.execute("insert into message values(null,?,?,?,?,?,?)",
                       (chat,mine,stamp,kind,'wach secret_marker 😂 hhhhh </script>',1))
        if kind==2:
            db.execute('insert into message_media values(?,75)',(row.lastrowid,))
    add(2023,2,2,14,3,0,20)
    add(2024,1,1,12,1,0)
    for m in range(1,13):
        for d in range(1,10):
            add(2025,m,d,3,1,1)
            add(2025,m,d,4,1,0,2)
            add(2025,m,d,5,1,1,2)
            add(2025,m,d,6,3,0,20)
            if d<m:
                add(2025,m,d,7,2,0,1)
                add(2025,m,d,8,2,1)
    db.commit()
    db.close()
    for f in ('template.html','wrapped.js'):
        (root/f).write_bytes((backup.HERE/f).read_bytes())


class WrappedTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        fixture(self.root)
        patches=patch.multiple(backup, HERE=self.root, DB=self.root/'sample.db',
                               CONTACTS=self.root/'missing', _tz=False, phone_connected=lambda:False)
        patches.start()
        self.addCleanup(patches.stop)

    def test_stats(self):
        d=report.analyse(backup.chats([2025]),[2025],backup.first_years())
        a,b=d['people']
        self.assertFalse(a['new'])
        self.assertTrue(b['new'])
        self.assertEqual((a['their_reply'],a['reply']),(60,60))
        self.assertEqual(a['audio'],75*108)
        self.assertEqual(d['insights']['stats']['audio'],75*108)
        self.assertEqual(d['insights']['terms']['wach'],171)
        self.assertEqual(d['groups'][0]['leaders']['Stickers'],['Amina',108])
        self.assertEqual(d['groups'][0]['quiet'],['Zara'])

    def test_optional_tables(self):
        with closing(sqlite3.connect(backup.DB)) as db, db:
            db.executescript('drop table message_media; drop table group_participant_user;')
        d=report.analyse(backup.chats([2025]),[2025],backup.first_years())
        self.assertFalse(d['insights']['known'])
        self.assertFalse(d['groups'][0]['quiet'])

    def test_html(self):
        with patch.object(sys,'argv',['report.py','--years','2023','2024','2025','--name','Demo']):
            report.main()
        html=(self.root/'report.html').read_text()
        for token in ['secret_marker','/*WRAPPED*/','/*DATA*/']:
            self.assertNotIn(token,html)
        self.assertIn('function story(',html)


if __name__=='__main__':
    unittest.main()
