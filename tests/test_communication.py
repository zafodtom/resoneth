import tempfile
import unittest
from pathlib import Path
from core.communication import configure, events, note
from core.db import Store


class CommunicationPersistenceTests(unittest.TestCase):
    def test_bounded_events_survive_store_reopen_and_clear(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'resoneth.sqlite'
            first=Store(path)
            configure(first)
            self.addCleanup(configure,None)
            note('MusicBrainz','Hledání vydání','OK',status=200)
            self.assertEqual(events(store=first)[0]['service'],'MusicBrainz')
            second=Store(path)
            configure(second)
            rows=events(store=second)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['operation'],'Hledání vydání')
            self.assertEqual(events(clear=True,store=second),[])
            self.assertEqual(events(store=second),[])
