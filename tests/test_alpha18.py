"""Isolated v7 WAL upgrade, physical identity and cross-module contracts."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from core import catalog, artist_match, dr_catalog
from core.db import Store, SCHEMA
from core.ingest_schema import V7
from core.main import create_app, studio_selection
from core.models import QueueChange
from core.management import project
from core.ingest import Ingest
from core.dr import METHOD


class Alpha18(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.db=self.root/'core.sqlite'

    def legacy(self,imports=True):
        c=sqlite3.connect(self.db)
        self.addCleanup(c.close)
        c.execute('PRAGMA journal_mode=WAL')
        c.executescript(SCHEMA+catalog.V2+catalog.V3+catalog.V4+catalog.V5+catalog.V6+V7+"""
            ALTER TABLE sources DROP COLUMN original;
            ALTER TABLE edits DROP COLUMN value;
            PRAGMA user_version=7;
            INSERT INTO albums VALUES('work','Record','Band');
            INSERT INTO devices VALUES('dev','player','Test','none',0);
            INSERT INTO queues(device_id) VALUES('dev');
            INSERT INTO playlists VALUES('p','Test',4);
            INSERT INTO articles VALUES('album','work','manual','cs',1,'{"history":"Keep"}');
            INSERT INTO settings VALUES('provenance:album:work:cs:history','manual');
            INSERT INTO external_links VALUES('album','work','Discogs','42','manual',1);
        """)
        for i,path in enumerate(('Band/A/Band - A [CD1]/a.flac','Band/A/Band - A [CD2]/b.flac','Band/B/c.flac')):
            t,r=str(i),'r'+str(i)
            c.execute("INSERT INTO releases VALUES(?,'work',?)",(r,path.rsplit('/',1)[0]))
            c.execute("""INSERT INTO tracks VALUES(?,?,?,'Band','Record','Band','Pop',0,1,100,44100,
                16,2,'FLAC','07','08',NULL,0,10)""",(t,path,'ZAB'[i]))
            c.execute("INSERT INTO catalog VALUES(?,?,'{}','','2000','',0,0)",(t,r))
            c.execute("INSERT INTO identities VALUES(?,'artist','work',?)",(t,r))
            c.execute("INSERT INTO sources VALUES(?,?)",(t,'digest'+t))
            c.execute("INSERT INTO preferences VALUES(?,?)",(t,1 if i<2 else -1))
            c.execute("INSERT INTO queue_entries VALUES(?,'dev',?,?)",(t,i,t))
            c.execute("INSERT INTO playlist_items VALUES(?,'p',?,?)",(t,t,i))
            c.execute("INSERT INTO history VALUES(?,'dev',?,?,1,1,2,1,180,'stop')",(t,t,t))
        c.execute("INSERT INTO edits VALUES('0','title',1)")
        c.execute("INSERT INTO illustrations VALUES('r2','2')")
        c.execute("INSERT INTO settings VALUES('cover:r2',?)",(b'cover',))
        c.execute("INSERT INTO choices VALUES('work','r2')")
        catalog.install_editions(c)
        if imports:
            c.execute("""INSERT INTO import_drafts VALUES('d','_nove/test',3,'completed','s',0,'{"files":[]}',0,0)""")
            c.execute("""INSERT INTO import_drafts VALUES('open','_nove/new',1,'draft','s',0,'{"files":[]}',0,0)""")
            c.execute("INSERT INTO import_plans VALUES('d',3,'hash','{}')")
            c.execute("INSERT INTO import_jobs VALUES('j','d',3,'hash','epoch','completed',1,NULL)")
            c.execute("INSERT INTO import_receipts VALUES('j','hash','proof',1)")
            c.execute("INSERT INTO settings VALUES('pending-source:j','evidence')")
        c.commit()
        return c

    def test_backup_rollback_restart_and_proofs(self):
        c=self.legacy()
        from core.overview import install
        install(c)
        c.execute("UPDATE overview_sections SET revision=17,built=17 WHERE name='catalog'")
        c.commit()
        before=list(c.execute('SELECT * FROM import_receipts'))
        with patch('core.albums.validate',side_effect=RuntimeError('synthetic fault')):
            with self.assertRaises(RuntimeError):Store(self.db)
        self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],7)
        self.assertEqual(c.execute('SELECT count(*) FROM releases').fetchone()[0],3)
        store=Store(self.db)
        self.assertEqual(Store(self.db).one('PRAGMA user_version')['user_version'],8)
        self.assertEqual(store.one("SELECT revision,built FROM overview_sections WHERE name='catalog'"),dict(revision=17,built=-1))
        self.assertEqual(len(list(self.root.glob('*.v7-*.sqlite'))),2)
        for path in self.root.glob('*.v7-*.sqlite'):
            with sqlite3.connect(path) as old:
                self.assertEqual(old.execute('PRAGMA integrity_check').fetchone()[0],'ok')
                self.assertEqual(old.execute('SELECT * FROM import_receipts').fetchall(),before)
        self.assertFalse(store.one("SELECT 1 FROM sqlite_master WHERE name IN ('releases','edition_keys','choices')"))
        self.assertFalse(store.one("SELECT 1 FROM migration_counts WHERE before_n<>after_n"))
        self.assertEqual(store.one('SELECT published FROM import_receipts')['published'],'proof')
        self.assertEqual(store.one("SELECT value FROM settings WHERE key='pending-source:j'")['value'],'evidence')
        self.assertEqual(store.one("SELECT state FROM import_drafts WHERE id='open'")['state'],'draft')
        self.assertEqual(store.one("SELECT value FROM settings WHERE key='cover:r2'")['value'],b'cover')
        self.assertEqual(store.one("SELECT track_id FROM illustrations")['track_id'],'2')
        for table in ('queue_entries','history','playlist_items','preferences'):
            self.assertEqual({r['track_id'] for r in store.all('SELECT track_id FROM '+table)},set('012'))
        self.assertFalse(store.one('PRAGMA foreign_key_check'))

    def test_offline_snapshot_database_and_ipc_restore_together(self):
        import shutil
        c=self.legacy()
        # A stopped pair: preserve the old database together with its message
        # files and immutable publication evidence. Nothing replays here.
        c.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        c.close()
        ipc=self.root/'ipc';ipc.mkdir()
        (ipc/'requests').mkdir();(ipc/'results').mkdir()
        (ipc/'requests'/'j.json').write_text('{"job":"j","epoch":"epoch","plan":"hash"}')
        (ipc/'results'/'j.journal.json').write_text('{"phase":"published","proof":"proof"}')
        (ipc/'results'/'j.receipt.json').write_text('{"job":"j","published":"proof"}')
        before={str(p.relative_to(ipc)):p.read_bytes() for p in ipc.rglob('*.json')}
        backup=self.root/'offline';backup.mkdir()
        with sqlite3.connect(self.db) as src,sqlite3.connect(backup/'db') as dest:
            src.backup(dest)
        shutil.copytree(ipc,backup/'ipc')
        store=Store(self.db)
        self.assertEqual(store.one('PRAGMA user_version')['user_version'],8)
        self.assertEqual({str(p.relative_to(ipc)):p.read_bytes() for p in ipc.rglob('*.json')},before)
        # Simulate later IPC changes and restore the *matching* stopped set
        # to a third location, never mix the v7 DB with the newer IPC.
        (ipc/'results'/'j.journal.json').write_text('{"phase":"later"}')
        restored=self.root/'restored';shutil.copytree(backup,restored)
        with sqlite3.connect(restored/'db') as old:
            self.assertEqual(old.execute('PRAGMA user_version').fetchone()[0],7)
            self.assertEqual(old.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            self.assertEqual(old.execute('PRAGMA foreign_key_check').fetchall(),[])
            self.assertEqual(old.execute('SELECT published FROM import_receipts').fetchone()[0],'proof')
        self.assertEqual({str(p.relative_to(restored/'ipc')):p.read_bytes() for p in (restored/'ipc').rglob('*.json')},before)

    def test_multidisc_legacy_split_and_album_projection(self):
        self.legacy(False)
        s=Store(self.db)
        self.assertEqual(s.all('SELECT folder FROM albums ORDER BY folder'),[dict(folder='Band/A'),dict(folder='Band/B')])
        self.assertEqual([x['disc'] for x in s.all('SELECT disc FROM tracks ORDER BY id')],[1,2,1])
        self.assertEqual(len(s.all('SELECT * FROM album_migration')),3)
        for r in s.all('SELECT id FROM albums'):
            ident=r['id']
            self.assertEqual(s.one('SELECT external_id FROM external_links WHERE entity=?',(ident,))['external_id'],'42')
            self.assertEqual(json.loads(s.one('SELECT data FROM articles WHERE entity=?',(ident,))['data'])['history'],'Keep')
            self.assertTrue(s.one('SELECT 1 FROM settings WHERE key=?',('provenance:album:'+ident+':cs:history',)))
        self.assertEqual(s.one('PRAGMA integrity_check')['integrity_check'],'ok')

    def test_legacy_specific_link_resolves_without_work_guess(self):
        self.legacy(False)
        app=create_app(self.db,self.root)
        client=TestClient(app)
        url='/api/v1/studio/catalog'
        page=client.get(url,params=dict(view='tracks',release='r1',album='work')).json()
        self.assertEqual(page['total'],2)
        self.assertEqual(client.get(url,params=dict(view='tracks',album='work')).status_code,409)

    def test_rating_playlist_and_queue_snapshot(self):
        self.legacy(False)
        app=create_app(self.db,self.root)
        store=app.state.store
        client=TestClient(app,headers={'X-Resoneth':'1'})
        url='/api/v1/studio/playlists/liked'
        page=client.get(url+'?sort=name').json()
        self.assertEqual([r['id'] for r in page['items']],['1','0'])
        request=QueueChange(scope='playlist',value='liked',playlist_revision=page['revision'],playlist_sort='name',revision=0)
        self.assertEqual(studio_selection(store,request),['1','0'])
        self.assertEqual(studio_selection(store,request.model_copy(update={'values':['0']})),['0'])
        self.assertEqual(client.put(url+'/batch',json=dict(action='remove',ids=['1'],revision=page['revision'])).status_code,409)
        copy=client.put(url+'/batch',json=dict(action='copy',sort='name',name='Snapshot',revision=page['revision']))
        self.assertEqual(copy.status_code,200,copy.text)
        store.execute("DELETE FROM preferences WHERE track_id='0'")
        self.assertEqual(client.get(url).json()['total'],1)
        self.assertEqual(client.get('/api/v1/studio/playlists/'+copy.json()['id']).json()['total'],2)
        from fastapi import HTTPException
        with self.assertRaises(HTTPException):studio_selection(store,request)

    def test_filtered_playlist_copy_and_queue_share_selection(self):
        self.legacy(False)
        app=create_app(self.db,self.root)
        store=app.state.store
        client=TestClient(app,headers={'X-Resoneth':'1'})
        url='/api/v1/studio/playlists/liked'
        store.execute("UPDATE tracks SET bits=24 WHERE id='0'")
        page=client.get(url,params=dict(bits=24,sort='codec')).json()
        self.assertEqual([r['id'] for r in page['items']],['0'])
        request=QueueChange(scope='playlist',value='liked',playlist_revision=page['revision'],
                            playlist_bits=24,playlist_sort='codec',revision=0)
        self.assertEqual(studio_selection(store,request),['0'])
        self.assertEqual(client.get(url,params=dict(dr='7')).json()['total'],2)
        self.assertEqual(client.get('/api/v1/studio/catalog',params=dict(dr='7')).json()['total'],3)
        copy=client.put(url+'/batch',json=dict(action='copy',sort='codec',bits=24,ids=['0'],
                                              name='Filtered',revision=page['revision']))
        self.assertEqual(copy.status_code,200,copy.text)
        self.assertEqual(client.get('/api/v1/studio/playlists/'+copy.json()['id']).json()['total'],1)
        self.assertEqual(client.put(url+'/batch',json=dict(action='copy',bits=24,ids=['1'],
                                      name='Invalid',revision=page['revision'])).status_code,422)

    def test_homonyms_are_distinct_in_catalog_search_and_queue(self):
        self.legacy(False)
        app=create_app(self.db,self.root)
        store=app.state.store
        with store.connect() as c:
            c.executemany("INSERT INTO contributors VALUES(?, 'Band')",[('p1',),('p2',)])
            for track,person in [('0','p1'),('1','p1'),('2','p2')]:
                c.executemany("INSERT INTO roles VALUES(?,?,?,0)",[(track,role,person) for role in ('artist','album_artist')])
        client=TestClient(app)
        url='/api/v1/studio/catalog'
        rows=client.get(url,params=dict(view='artists')).json()['items']
        self.assertEqual({r['id']:r['n'] for r in rows},{'person:p1':2,'person:p2':1})
        self.assertEqual(client.get(url,params=dict(view='albums',artist='person:p1')).json()['total'],1)
        found=client.get('/api/v1/studio/find?q=Band&section=artists').json()['artists']['items']
        self.assertEqual({r['id'] for r in found},{'person:p1','person:p2'})
        request=QueueChange(scope='catalog_artist',value='person:p2',revision=0)
        self.assertEqual(studio_selection(store,request),['2'])
        self.assertEqual(client.get('/api/v1/info/resolve?kind=artist&value=person:p2').json()['track'],'person-p2')
        self.assertEqual(client.get('/api/v1/studio/tracks/2').json()['artist_key'],'person:p2')
        result=client.get('/api/v1/library/albums',params=dict(artist='Band',artist_track='2',by_release=True)).json()
        self.assertEqual(result['total'],1)
        self.assertEqual(result['items'][0]['anchor'],'2')

    def test_tips_use_available_credits_and_skip_disliked_tracks(self):
        self.legacy(False)
        app=create_app(self.db,self.root)
        store=app.state.store
        with store.connect() as c:
            c.execute("INSERT INTO contributors VALUES('a','Artist')")
            c.execute("INSERT INTO roles VALUES('0','artist','a',0)")
            c.execute("INSERT INTO unavailable VALUES('1',0)")
        with TestClient(app) as client:
            tip='/api/v1/studio/tips/'
            self.assertEqual(client.get(tip+'artist').json()['albums'],1)
            self.assertEqual(client.get(tip+'album').json()['n'],1)
            self.assertEqual(client.get(tip+'track').json()['id'],'0')
            store.execute("UPDATE preferences SET value=-1")
            for kind in ('artist','album','track'):
                self.assertIsNone(client.get(tip+kind).json())

    def test_artist_choices_and_reindex(self):
        self.legacy(False)
        store=Store(self.db)
        with store.connect() as c:
            c.execute("INSERT INTO contributors VALUES('a','Petr')")
            c.execute("INSERT INTO aliases VALUES('a','Péťa')")
            data=dict(draft_key='draft',files=[dict(role='audio',selected=True,path='new',effective=dict(artist=' PETA '))])
            row,=artist_match.suggestions(c,data)
            self.assertEqual(row['selected'],'a')
            c.execute("INSERT INTO contributors VALUES('b','Peta')")
            with self.assertRaises(ValueError):artist_match.bindings(c,data)
            data['people']={row['token']:dict(id='b',alias=True)}
            mapping=artist_match.bindings(c,data)
            t=dict(c.execute("SELECT * FROM tracks WHERE id='0'").fetchone())
            t.update(artist='PETA',credit_bindings=mapping['new'])
            project(c,t)
            t.pop('credit_bindings')
            project(c,t)
            self.assertEqual(c.execute("SELECT artist_id FROM identities WHERE track_id='0'").fetchone()[0],'b')

    def test_dr_remeasure_preserves_previous_and_serializes(self):
        self.legacy(False)
        store=Store(self.db)
        engine=Ingest(store,self.root,self.root/'requests',self.root/'results')
        result=dict(payload='digest0',decoder='test',dynamic_range=dict(method=METHOD,value=11,db=11))
        dr_catalog.record(engine,result)
        result['dynamic_range']['value']=None
        dr_catalog.record(engine,result)
        self.assertEqual(dr_catalog.results(engine,'r0')['tracks'][0]['dynamic_range']['value'],11)
        with patch.object(engine,'online',return_value=True):
            self.assertEqual(dr_catalog.control(engine,'all','start_missing')['total'],0)
            self.assertEqual(dr_catalog.control(engine,'all','remeasure')['total'],3)
            for _ in range(2):
                job=dr_catalog.control(engine,'r0','remeasure')
                self.assertEqual(job['pending'],[['r0','remeasure']])
            self.assertNotIn('pending',dr_catalog.control(engine,'all','cancel'))

    def test_queued_remeasure_accepts_only_verified_current_cycle(self):
        self.legacy(False)
        store=Store(self.db)
        engine=Ingest(store,self.root,self.root/'requests',self.root/'results',clock=lambda:20)
        result=dict(payload='digest0',decoder='test',dynamic_range=dict(method=METHOD,value=11,db=11))
        dr_catalog.record(engine,result)
        path=self.root/'synthetic.flac'
        path.write_bytes(b'isolated')
        row=dict(digest='digest0',source=path.name,size=path.stat().st_size,mtime_ns=path.stat().st_mtime_ns)
        job=dict(action='remeasure',started=21)
        self.assertFalse(dr_catalog.reuse(engine,job,row))
        job['cycle']=19
        with patch.object(dr_catalog,'fingerprint',return_value='digest0'):
            self.assertTrue(dr_catalog.reuse(engine,job,row))
        with patch.object(dr_catalog,'fingerprint',return_value='different'):
            with self.assertRaises(ValueError):dr_catalog.reuse(engine,job,row)
        self.assertEqual(job['reused'],1)
