import tempfile
import unittest
from pathlib import Path
from core.db import Store
from core.discovery import enrichment_entities,inspect_alternative_fields
from core.metadata_manager import MetadataManager,Result

class AlternativeBatch(unittest.TestCase):
    def test_alternative_only_and_incremental_skip(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'core.sqlite')
            store.execute("INSERT INTO external_links VALUES(?,?,?,?,?,?)",('album','a','Discogs','123','manual',1))
            calls=[]
            def adapter(op,query):
                calls.append(query)
                return Result('ready',{'name':'Album'})
            manager=MetadataManager({'Discogs':adapter},{'Discogs':30})
            sql=enrichment_entities('incremental',manager.adapters)
            self.assertEqual(len(store.all(sql)),1)
            inspect_alternative_fields(store,manager,'album','a')
            self.assertEqual(calls,[{'kind':'album','external_id':'123'}])
            self.assertEqual(store.all(sql),[])
            self.assertEqual(len(store.all(enrichment_entities('refresh',manager.adapters))),1)
            self.assertEqual(store.one("SELECT state FROM external_links")['state'],'manual')
