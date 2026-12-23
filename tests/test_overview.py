import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from core.db import Store
from core.overview import Overview, calculate
from core.backup import copy_db


class OverviewTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store=Store(Path(tmp.name)/'test.sqlite')
        self.snapshot=Overview(self.store)

    def test_isolated_refresh_last_good_and_daily(self):
        s=self.snapshot
        old=s.read()
        s.invalidate()
        with patch('core.overview.calculate', side_effect=ValueError):
            with self.assertRaises(ValueError):
                s.refresh()
        self.assertIs(s.read(),old)
        s.refresh()
        self.store.execute("INSERT INTO devices VALUES('dev','player','Test','none',0)")
        s.refresh()
        self.assertEqual(s.status['sections'],['history'])
        with patch('time.time',return_value=time.time()+86401):
            s.refresh()
            self.assertEqual(s.status['reason'],'daily')

    def test_concurrent_invalidation(self):
        s=self.snapshot
        def change(c,section):
            if section=='catalog':
                self.store.execute("INSERT INTO settings VALUES('full_scan','1')")
            return calculate(c,section)
        with patch('core.overview.calculate',side_effect=change):
            s.refresh()
        self.assertFalse(s.read()['full'])
        s.refresh()
        self.assertTrue(s.read()['full'])
        self.assertEqual(s.status['sections'],['catalog'])

    def test_full_size_restart_and_backup(self):
        with self.store.connect() as c:
            c.execute("""WITH RECURSIVE n(i) AS (VALUES(1) UNION ALL SELECT i+1 FROM n WHERE i<22500)
                INSERT INTO tracks SELECT i,i,'title','artist','album','artist','genre',1,i,180,
                44100,16,2,'FLAC',NULL,NULL,NULL,0,1 FROM n""")
            c.execute("INSERT INTO albums SELECT DISTINCT CAST(track/15 AS INT),'album',artist FROM tracks")
            c.execute("INSERT INTO releases SELECT id,id,id FROM albums")
            c.execute("""INSERT INTO catalog SELECT id,CAST(track/15 AS INT),NULL,'','2001',NULL,0,0 FROM tracks""")
            c.execute("INSERT INTO selected_facts VALUES('album','1','Discogs','42','styles','Jazz',1)")
        s=self.snapshot
        s.refresh()
        self.assertEqual(s.read()['tracks'],22500)
        start=time.perf_counter()
        with patch.object(self.store,'connect',side_effect=AssertionError):
            for _ in range(1000):
                self.assertEqual(s.read()['tracks'],22500)
        print('overview 22500 rebuild ms',s.status['elapsed_ms'],'1000 RAM reads ms',round(1000*(time.perf_counter()-start),2))
        dest=self.store.path.with_name('copy.sqlite')
        copy_db(self.store.path,dest)
        restored=Store(dest)
        self.assertEqual(restored.one("SELECT value FROM selected_facts")['value'],'Jazz')
        with patch('core.overview.calculate',side_effect=AssertionError):
            self.assertEqual(Overview(restored).read(),s.read())
