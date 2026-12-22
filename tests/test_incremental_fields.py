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


    def test_alternative_modes_select_only_eligible_links(self):
        from core.discovery import verify_alternatives
        from core.metadata_manager import Result
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'core.sqlite')
            manager=Mock()
            manager.adapters={'Discogs':None,'TheAudioDB':None,'iTunes':None}
            manager.attempt.return_value=Result('ready')
            with store.connect() as c:
                for provider in manager.adapters:
                    c.execute("INSERT INTO external_links VALUES('album','a',?,'123','manual',100)",(provider,))
                with patch('core.discovery.time.time',return_value=100):
                    record_field(c,'album','a','Discogs','verification','failed')
                    record_field(c,'album','a','TheAudioDB','verification','ready')
            with patch('core.discovery.time.time',return_value=100):
                self.assertEqual([x['provider'] for x in verify_alternatives(store,manager,'album','a','retry')],['Discogs'])
                self.assertEqual(verify_alternatives(store,manager,'album','a','expired'),[])
                self.assertEqual([x['provider'] for x in verify_alternatives(store,manager,'album','a','incremental')],['iTunes'])


    def test_detail_evidence_caches_only_allowed_facts(self):
        from core.discovery import inspect_alternative_fields
        from core.metadata_manager import Result
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'core.sqlite')
            manager=Mock()
            manager.adapters={'Discogs':None}
            manager.attempt.return_value=Result('ready',{'name':'External title','label':'External label'})
            with store.connect() as c:
                c.execute("INSERT INTO external_links VALUES('album','a','Discogs','123','manual',100)")
            self.assertEqual(inspect_alternative_fields(store,manager,'album','a'),[{'provider':'Discogs','state':'ready'}])
            rows=store.all("SELECT field,state FROM external_fields WHERE provider='Discogs'")
            states={r['field']:r['state'] for r in rows}
            self.assertEqual(states['label'],'ready')
            self.assertEqual(states['history'],'missing')
            self.assertEqual(store.one("SELECT value FROM external_fields WHERE field='name'")['value'],'External title')
            self.assertIsNone(store.one("SELECT value FROM external_fields WHERE field='history'")['value'])
            self.assertEqual(inspect_alternative_fields(store,manager,'album','a'),[])
            self.assertEqual(manager.attempt.call_count,1)

    def test_expired_values_are_removed_without_losing_identity(self):
        from core.discovery import purge_expired_external_values
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'core.sqlite')
            with store.connect() as c:
                c.execute("INSERT INTO external_links VALUES('album','a','Discogs','123','manual',100)")
                with patch('core.discovery.time.time',return_value=100):
                    record_field(c,'album','a','Discogs','name','ready')
                c.execute("UPDATE external_fields SET value='Album',expires=200")
            with patch('core.discovery.time.time',return_value=201):
                purge_expired_external_values(store)
            self.assertIsNone(store.one("SELECT value FROM external_fields")['value'])
            self.assertEqual(store.one("SELECT external_id FROM external_links")['external_id'],'123')
