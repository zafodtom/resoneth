import unittest
from threading import Barrier
from core.metadata_manager import MetadataManager,Result

class IndependentProviders(unittest.TestCase):
    def test_outage_does_not_block_other_provider(self):
        barrier=Barrier(2,timeout=3)
        def unavailable(op,query):
            barrier.wait()
            return Result('temporary')
        def available(op,query):
            barrier.wait()
            return Result('ready',{'name':'Album'})
        manager=MetadataManager({'A':unavailable,'B':available},{'A':30,'B':30},clock=lambda:100)
        results=dict(manager.independent([('A','detail',{}),('B','detail',{})]))
        self.assertEqual(results['A'].state,'temporary')
        self.assertEqual(results['B'].state,'ready')
        status={x['provider']:x for x in manager.status()}
        self.assertEqual(status['A']['retry'],15)
        self.assertEqual(status['B']['failures'],0)
        self.assertEqual(manager.attempt('A','detail',{}).state,'waiting')

    def test_waiting_detail_is_persisted(self):
        import tempfile
        from pathlib import Path
        from core.db import Store
        from core.discovery import inspect_alternative_fields
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'core.sqlite')
            store.execute("INSERT INTO external_links VALUES('album','a','Discogs','1','manual',1)")
            manager=MetadataManager({'Discogs':lambda op,q:Result('temporary')},{'Discogs':30})
            manager.attempt('Discogs','detail',{})
            inspect_alternative_fields(store,manager,'album','a')
            self.assertEqual(store.one("SELECT state FROM external_fields WHERE field='detail'")['state'],'pending')

    def test_due_retry_survives_reopen(self):
        import tempfile
        from pathlib import Path
        from core.db import Store
        from core.discovery import retry_deferred_details
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'core.sqlite'
            store=Store(path)
            store.execute("INSERT INTO external_links VALUES('album','a','Discogs','1','manual',1)")
            store.execute("INSERT INTO external_fields(kind,entity,provider,field,state,updated,expires) VALUES('album','a','Discogs','detail','pending',1,1)")
            manager=MetadataManager({'Discogs':lambda op,q:Result('ready',{'name':'Album'})},{'Discogs':30})
            self.assertEqual(retry_deferred_details(Store(path),manager),1)
            self.assertEqual(retry_deferred_details(Store(path),manager),0)

    def test_retry_limit_is_durable(self):
        import tempfile
        from pathlib import Path
        from core.db import Store
        from core.discovery import inspect_alternative_fields,retry_deferred_details
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'core.sqlite'
            store=Store(path)
            store.execute("INSERT INTO external_links VALUES('album','a','Discogs','1','manual',1)")
            for i in range(6):
                manager=MetadataManager({'Discogs':lambda op,q:Result('temporary')},{'Discogs':30})
                inspect_alternative_fields(store,manager,'album','a','incremental')
                store.execute("UPDATE external_fields SET expires=0")
            self.assertEqual(retry_deferred_details(Store(path),manager),0)
            self.assertEqual(store.one("SELECT value FROM settings WHERE key='external-exhausted:album:a:Discogs:1'")['value'],'1')
