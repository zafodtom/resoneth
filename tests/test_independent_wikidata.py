import unittest
from unittest.mock import patch
from core.providers import wikidata_candidates

class IndependentWikidata(unittest.TestCase):
    def test_search_deduplicates_and_validates_ids(self):
        with patch('core.providers.get',side_effect=[
            {'search':[{'id':'Q1','label':'Test'},{'id':'bad','label':'Invalid'}]},
            {'search':[{'id':'Q1','label':'Duplicate'},{'id':'Q2','label':'Other'}]}
        ]) as get:
            self.assertEqual([x['id'] for x in wikidata_candidates('Test')],['Q1','Q2'])
            self.assertEqual([c.kwargs['language'] for c in get.call_args_list],['cs','en'])
            self.assertTrue(all(c.args[0]=='https://www.wikidata.org/w/api.php' for c in get.call_args_list))

    def test_confirmed_identity_enriches_without_musicbrainz(self):
        import tempfile
        from pathlib import Path
        from core.db import Store
        from core.discovery import enrich_wikidata
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'core.sqlite')
            store.execute("INSERT INTO external_links VALUES('artist','a','Wikidata','Q1','manual',1)")
            with patch('core.providers.wikidata_entity',return_value={'id':'Q1'}), patch('core.providers.biography',return_value=('cs','Text','https://cs.wikipedia.org/w/index.php?oldid=1')) as bio:
                enrich_wikidata(store,'artist','a')
                enrich_wikidata(store,'artist','a')
                self.assertEqual(bio.call_count,1)
            self.assertEqual(store.one("SELECT source FROM articles")['source'],'Wikipedia')

    def test_independent_batch_selection(self):
        import tempfile
        from pathlib import Path
        from core.db import Store
        from core.discovery import enrichment_entities,record_field
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'core.sqlite')
            store.execute("INSERT INTO external_links VALUES('artist','a','Wikidata','Q1','manual',1)")
            self.assertEqual(len(store.all(enrichment_entities('incremental',{}))),1)
            with store.connect() as c:
                record_field(c,'artist','a','Wikipedia','independent_article','ready')
            self.assertEqual(store.all(enrichment_entities('incremental',{})),[])
            self.assertEqual(len(store.all(enrichment_entities('refresh',{}))),1)
