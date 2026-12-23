import unittest
from contextlib import ExitStack
from unittest.mock import patch
from urllib.error import HTTPError

from core import providers as p
from core.communication import Temporary
from core.metadata_adapters import request_json
from core.metadata_manager import MetadataManager


class TransportGateTests(unittest.TestCase):
    def setUp(self):
        stack=ExitStack()
        self.addCleanup(stack.close)
        for key in ('_next','_cooldown','_failures'):
            stack.enter_context(patch.object(p,key,{}))
        stack.enter_context(patch.object(p,'_active',set()))
        self.clock=stack.enter_context(patch('core.providers.time.monotonic',return_value=100))
        stack.enter_context(patch('core.providers.note'))
        stack.enter_context(patch('core.metadata_adapters.note'))

    def test_test_probe_and_direct_call_share_retry_after(self):
        url='https://musicbrainz.org/ws/2/artist'
        with patch('core.metadata_adapters.build_opener') as build:
            build.return_value.open.side_effect=HTTPError(url,503,'busy',{'Retry-After':'91'},None)
            self.assertEqual(request_json('MusicBrainz',url,{}).retry,91)
        with patch('core.providers.build_opener') as direct:
            with self.assertRaises(Temporary) as error:
                p.fetch(url)
            self.assertTrue(error.exception.deferred)
            direct.assert_not_called()
        states={x['provider']:x for x in p.transport_status([])}
        self.assertEqual(states['MusicBrainz']['retry'],91)
        self.assertFalse(states['MusicBrainz']['active'])
        self.assertEqual(states['Wikipedia']['retry'],0)
        self.clock.return_value=191
        with patch('core.providers.build_opener') as direct:
            response=direct.return_value.open.return_value.__enter__.return_value
            response.read.return_value=b'{}'
            self.assertEqual(p.fetch(url),b'{}')
        self.assertNotIn('MusicBrainz',p._failures)

    def test_active_call_defers_instead_of_failing_other_operation(self):
        p.reserve('MusicBrainz','Detail')
        self.clock.return_value=103
        manager=MetadataManager({'MusicBrainz':lambda *_:request_json('MusicBrainz','https://musicbrainz.org',{})},{'MusicBrainz':30})
        with patch('core.metadata_adapters.build_opener') as build:
            result=manager.attempt('MusicBrainz','test',{})
            build.assert_not_called()
        self.assertEqual(result.state,'waiting')
        self.assertEqual(manager.status()[0]['failures'],0)
        self.assertIn('MusicBrainz',p._active)
        p.reserve('Commons','Photo')
        self.assertIn('Commons',p._active)

    def test_error_delays_and_recovery(self):
        self.assertEqual([p.failed('Wikipedia') for _ in range(6)],[15,30,120,300,900,900])
        p.recovered('Wikipedia')
        self.assertEqual(p.failed('Wikipedia'),15)


class DueFieldsTests(unittest.TestCase):
    def test_scoped_queries_do_not_reschedule_unrelated_sources(self):
        import tempfile
        from pathlib import Path
        from core.db import Store
        from core.discovery import enrichment_entities,record_field
        with tempfile.TemporaryDirectory() as root:
            store=Store(Path(root)/'test.sqlite')
            def due(mode):
                return store.all(enrichment_entities(mode,{'MusicBrainz':True},'artist'))
            with store.connect() as c:
                c.execute("INSERT INTO articles VALUES('artist','a','MusicBrainz','und',1,'{}')")
                record_field(c,'artist','a','Wikidata','identity','missing')
                record_field(c,'artist','a','Discogs','detail','failed')
            self.assertEqual(due('incremental'),[])
            self.assertEqual(due('retry'),[])
            self.assertEqual(len(due('refresh')),1)
            self.assertEqual(store.all(enrichment_entities('refresh',{},'artist')),[])
            row=store.one("SELECT expires-updated ttl FROM external_fields WHERE field='identity'")
            self.assertEqual(row['ttl'],7*86400)
            store.execute("UPDATE external_fields SET expires=1 WHERE field='identity'")
            self.assertEqual(len(due('retry')),1)
            with store.connect() as c:
                record_field(c,'artist','a','Wikidata','identity','ready')
                record_field(c,'artist','a','Wikipedia','article','missing')
                record_field(c,'artist','a','Commons','portrait','missing')
            self.assertEqual(due('incremental'),[])
            self.assertEqual(due('expired'),[])
            store.execute("UPDATE external_fields SET expires=1 WHERE field='portrait'")
            self.assertEqual(len(due('incremental')),1)
            self.assertEqual(len(due('expired')),1)

    def test_paged_resume_bounded_sorted_and_scoped(self):
        import tempfile
        from pathlib import Path
        from core.db import Store
        from core.discovery import enrichment_page
        with tempfile.TemporaryDirectory() as root:
            store=Store(Path(root)/'test.sqlite')
            with store.connect() as c:
                c.executemany("INSERT INTO external_links VALUES(?,?,'Discogs','1','manual',1)",
                              [(kind,f'{i:04d}') for kind in ('release','artist') for i in range(300)])
            job=dict(cursor='',mode='incremental',scope='release')
            ids=[]
            for size in (128,128,44,0):
                page=enrichment_page(Store(store.path),job,['Discogs'])
                self.assertEqual(len(page),size)
                if page:
                    ids.extend(row['id'] for row in page)
                    job['cursor']=page[-1]['id']
            self.assertEqual(ids,[f'release:{i:04d}' for i in range(300)])
