import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core.db import Store
from core.discovery import record_field, field_due, clear_extra

class IncrementalFields(unittest.TestCase):
    def test_missing_retry_and_identity_invalidation(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'core.sqlite')
            with patch('core.discovery.time.time',return_value=100):
                self.assertTrue(field_due(store,'artist','a','Commons','portrait'))
                with store.connect() as c:
                    record_field(c,'artist','a','Commons','portrait','missing')
                    record_field(c,'artist','a','Wikipedia','article','failed')
                self.assertFalse(field_due(store,'artist','a','Commons','portrait'))
                self.assertTrue(field_due(store,'artist','a','Wikipedia','article'))
            with patch('core.discovery.time.time',return_value=100+31*86400):
                self.assertTrue(field_due(store,'artist','a','Commons','portrait'))
                with store.connect() as c:
                    clear_extra(c,'artist','a')
                self.assertEqual(store.all('SELECT * FROM external_fields'),[])
