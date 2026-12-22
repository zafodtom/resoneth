import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from core.catalog import V2, V3, V4
from core.db import SCHEMA, Store

class ExternalMigrationTests(unittest.TestCase):
    def test_v4_preserves_articles_and_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'core.sqlite'
            mbid = 'e464e167-83ab-3b59-88bd-262cf552056e'
            with sqlite3.connect(path) as c:
                c.executescript(SCHEMA + V2 + V3 + V4 + 'PRAGMA user_version=4;')
                c.execute('INSERT INTO articles VALUES(?,?,?,?,?,?)',
                          ('album','local','MusicBrainz','und',1,json.dumps({'mbid':mbid})))
                c.execute('INSERT INTO articles VALUES(?,?,?,?,?,?)',
                          ('album','local','manual','cs',2,json.dumps({'text':'note'})))
                c.execute('INSERT INTO settings VALUES(?,?)',('example','preserved'))
            store = Store(path)
            self.assertEqual(store.one('PRAGMA user_version')['user_version'],5)
            self.assertEqual(store.one('SELECT count(*) AS n FROM articles')['n'],2)
            self.assertEqual(store.one('SELECT * FROM external_links')['external_id'],mbid)
            self.assertEqual(store.one('SELECT * FROM external_links')['state'],'legacy')
            self.assertEqual(store.one("SELECT value FROM settings WHERE key='example'")['value'],'preserved')
            store.execute("INSERT INTO external_jobs(id,mode,state,scope,updated) VALUES('job','incremental','paused','{}',1)")
            store = Store(path)
            self.assertEqual(store.one('SELECT state FROM external_jobs')['state'],'paused')
            self.assertEqual(store.one('SELECT count(*) AS n FROM external_links')['n'],1)
            backups = list(Path(tmp).glob('core.sqlite.v4-*.sqlite'))
            self.assertEqual(len(backups),1)
            with sqlite3.connect(backups[0]) as old:
                self.assertEqual(old.execute('PRAGMA user_version').fetchone()[0],4)
                self.assertEqual(old.execute('SELECT count(*) FROM articles').fetchone()[0],2)
