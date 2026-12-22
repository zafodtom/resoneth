import sqlite3
import tempfile
import unittest
from pathlib import Path
from threading import Barrier

from core.backup import copy_db
from core.communication import configure, events, note
from core.db import Store
from core.discovery import retry_deferred_details
from core.edition_evidence import apple_record, brainz_record, discogs_record, local_record
from core.matching import score_candidate
from core.metadata_manager import MetadataManager, Result


class EvidenceTests(unittest.TestCase):
    def test_conflicts_despite_equal_totals(self):
        rows=[dict(title=t,album='Album',artist='Band',duration=60,
                   raw_tags='{"catalognumber":"A-1","media":"CD"}') for t in ['東京','Praha']]
        local=local_record(rows)
        hit=discogs_record(dict(title='Album',artists=[dict(name='Band')],labels=[dict(catno='A1')],
                                formats=[dict(name='CD')],tracklist=[dict(title=t,duration='1:00') for t in ['東京','Praha']]))
        self.assertEqual(score_candidate('release',local,hit)['confidence'],'strong')
        for change in (dict(seconds=[50,70]),dict(catalog_number='A2'),dict(tracks=['Praha','東京'])):
            self.assertEqual(score_candidate('release',local,dict(hit,**change))['confidence'],'conflict')
        rows[0]['duration']=None
        self.assertIsNone(local_record(rows)['duration'])

    def test_manual_retry_has_priority_but_obeys_rate(self):
        now=[0]
        manager=MetadataManager({'a':lambda *_:Result('ready')},{'a':30},lambda:now[0])
        self.assertEqual(manager.attempt('a','detail',{},background=True).state,'ready')
        self.assertEqual(manager.attempt('a','compare',{}).retry,2)
        now[0]=2
        self.assertEqual(manager.attempt('a','detail',{},background=True).state,'waiting')
        self.assertEqual(manager.attempt('a','compare',{}).state,'ready')
        now[0]=4
        self.assertEqual(manager.attempt('a','detail',{},background=True).state,'ready')

    def test_incomplete_listing(self):
        self.assertNotIn('tracks',brainz_record({'media':[{'track-count':2,'tracks':[{'title':'A'}]}]}))
        self.assertNotIn('tracks',discogs_record({'tracklist':[{'type_':'index','title':'Act'}]}))
        item=dict(collectionId=1,trackName='A',trackNumber=1,wrapperType='track')
        match=dict(collectionId=1,trackCount=2)
        self.assertNotIn('tracks',apple_record(match,[item,item]))
        self.assertEqual(apple_record(match,[dict(item,trackNumber=2,trackName='B'),item])['tracks'],['A','B'])

    def test_independent_retries_and_cache_free_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'core.sqlite'
            store=Store(path)
            barrier=Barrier(2,timeout=4)
            def fetch(op,query):
                barrier.wait()
                return Result('ready',{'name':'Transient'})
            providers=['Discogs','iTunes']
            for name in providers:
                store.execute("INSERT INTO external_links VALUES('album',?,?,'1','manual',1)",(name,name))
                store.execute("INSERT INTO external_fields(kind,entity,provider,field,state,updated,expires) VALUES('album',?,?,'detail','pending',1,1)",(name,name))
            manager=MetadataManager(dict.fromkeys(providers,fetch),dict.fromkeys(providers,30))
            self.assertEqual(retry_deferred_details(store,manager,limit=1),2)
            target=Path(tmp)/'snapshot.sqlite'
            copy_db(path,target)
            self.assertEqual(store.one("SELECT value FROM external_fields WHERE provider='Discogs' AND field='name'")['value'],'Transient')
            with sqlite3.connect(target) as db:
                self.assertEqual(db.execute('SELECT count(value) FROM external_fields').fetchone()[0],0)
                self.assertEqual(db.execute('SELECT count(*) FROM external_links').fetchone()[0],2)

    def test_safe_header_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'core.sqlite')
            configure(store)
            try:
                note('Discogs','Detail','OK',headers={'X-Discogs-Ratelimit-Remaining':'17',
                     'Retry-After':'secret','Authorization':'secret'},agent='Resoneth/0.9 secret')
                self.assertEqual(events()[0]['meta'],{'X-Discogs-Ratelimit-Remaining':17,'User-Agent':'Resoneth/0.9'})
                self.assertNotIn('secret',str(events()))
            finally:
                configure(None)
