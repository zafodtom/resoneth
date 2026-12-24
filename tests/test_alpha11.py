"""Offline v5 upgrade, catalogue and interaction fixtures."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from core import catalog
from core.db import Store, SCHEMA, uid
from core.library import scan
from core.main import create_app

class Refinement(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.path=self.root/'core.sqlite'
        self.music=self.root/'music'
        self.music.mkdir()

    def start(self):
        app=create_app(self.path,self.music)
        self.store=app.state.store
        self.client=TestClient(app,headers={'X-Resoneth':'1'})
        self.addCleanup(self.client.close)

    def index(self):
        job=uid()
        self.store.execute("INSERT INTO jobs(id,state,started) VALUES(?,'running',1)",(job,))
        def read(f,path):
            return dict(title='Song '+f.stem,artist='Band',album_artist='Band',album='Record',
                genre='Pop',disc=0,track=int(f.stem),duration=210,codec='FLAC',discs=2,
                raw_tags=dict(artist='Band',album='Record',title=f.stem,tracknumber=f.stem,
                              genre='Pop',composer='Petr',conductor='Petr',date='1999'))
        scan(self.store,self.music,job,read,full=True)
        self.assertEqual(self.store.one('SELECT state FROM jobs WHERE id=?',(job,))['state'],'completed')

    def edit(self,ids,**changes):
        path='/api/v1/manage/edit'
        body=dict(ids=ids,changes=changes)
        token=self.client.post(path,json=body).json()['token']
        self.assertEqual(self.client.post(path,json=dict(body,confirm=token)).status_code,200)

    def test_v5_upgrade_and_blank(self):
        (self.music/'1.flac').write_bytes(b'test')
        with sqlite3.connect(self.path) as c:
            c.row_factory=sqlite3.Row
            c.executescript(SCHEMA+catalog.V2+catalog.V3+catalog.V4+catalog.V5+'PRAGMA user_version=5;')
            c.execute("INSERT INTO tracks VALUES('t','1.flac','Title','Band','Record','Band','Jazz',1,1,44,44100,16,2,'FLAC','12','11',NULL,0,1)")
            catalog.index_track(c,dict(c.execute('SELECT * FROM tracks').fetchone()))
            c.execute("INSERT INTO sources VALUES('t',NULL,'{}')")
            c.executemany("INSERT INTO edits VALUES('t',?,?,1)",[('genre',json.dumps('Jazz')),('composer',json.dumps('Composer'))])
            c.execute("INSERT INTO preferences VALUES('t',1)")
        with patch('core.catalog.roles',side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                Store(self.path)
        with sqlite3.connect(self.path) as c:
            self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],5)
            self.assertEqual(c.execute('SELECT count(*) FROM edits').fetchone()[0],2)
        self.start()
        self.assertEqual(len(list(self.root.glob('core.sqlite.v5-*.sqlite'))),2)
        self.index()
        self.assertEqual(self.store.one('SELECT genre FROM tracks')['genre'],'Jazz')
        self.assertEqual(self.client.get('/api/v1/studio/tracks/t').json()['composer'],'Composer')
        self.edit(['t'],genre='',year='',composer='',track='')
        self.index()
        self.start()
        row=self.client.get('/api/v1/studio/tracks/t').json()
        self.assertEqual([row[k] for k in ('genre','year','composer','track','preference')],['','','',0,1])
        self.assertEqual(self.store.all("PRAGMA foreign_key_check"),[])

    def test_two_discs_and_editions(self):
        for year in (1999,2010):
            for disc,n in [(1,12),(2,6)]:
                folder=self.music/'Band'/'Record'/f'Band – Record (CD{disc}) ({year}) [FLAC]'
                folder.mkdir(parents=True)
                for i in range(1,n+1):
                    (folder/f'{i}.flac').write_bytes(bytes([disc,i]))
                if disc==1:
                    (folder/'Band - Record.jpg').write_bytes(b'fixture')
        self.start()
        self.index()
        ids=self.store.all('SELECT * FROM identities ORDER BY track_id')
        self.index()
        self.assertEqual(self.store.all('SELECT * FROM identities ORDER BY track_id'),ids)
        self.assertEqual(len({x['album_id'] for x in ids}),1)
        self.assertEqual(len({x['release_id'] for x in ids}),2)
        for release in {x['release_id'] for x in ids}:
            discs=self.client.get('/api/v1/studio/discs/'+release).json()
            self.assertEqual([(d['disc'],d['n'],d['seconds']) for d in discs],[(1,12,2520),(2,6,1260)])
        self.assertFalse(self.store.one('SELECT 1 FROM tracks WHERE artwork IS NULL'))
        self.assertEqual(len(self.store.all("SELECT DISTINCT person FROM roles WHERE role IN ('composer','conductor')")),1)

    def test_itunes_selected_fields_and_clear(self):
        from core.metadata_manager import Result
        (self.music/'1.flac').write_bytes(b'test')
        self.start()
        self.index()
        row=self.store.one('SELECT * FROM identities')
        self.store.execute("INSERT INTO external_links VALUES('artist',?,'iTunes','99','manual',1)",(row['artist_id'],))
        url='/api/v1/info/'+row['track_id']+'/artist'
        with patch('core.metadata_manager.MetadataManager.independent',return_value=[
                ('iTunes',Result('ready',dict(genre='Jazz',name='Band',image='never')))]):
            preview=self.client.post(url+'/external',json={}).json()['sources'][0]
        self.assertEqual(preview['eligible'],['genres','name'])
        self.assertEqual(self.client.post(url+'/external/select',json=dict(token=preview['token'],fields=['genres'])).status_code,200)
        self.start()
        current=self.client.get(url).json()
        self.assertEqual(current['selected_fields'][0]['value'],'Jazz')
        self.assertEqual(current['selected_fields'][0]['provider'],'iTunes')
        body=dict(language='und',data={'genres':''},stamp=current['stamp'])
        self.assertEqual(self.client.put(url,json=body).status_code,200)
        self.assertEqual(self.client.put(url,json=body).status_code,409)
        self.assertFalse(self.client.get(url).json()['selected_fields'])

    def test_decisions_and_revalidation(self):
        for i in (1,3):
            (self.music/f'{i}.flac').write_bytes(b'same')
        self.start()
        self.index()
        base='/api/v1/manage/'
        self.assertEqual(self.client.get(base+'review?field=gap').json()['total'],1)
        self.assertEqual(self.client.get(base+'coverage').json()['missing'],1)
        g=self.client.get(base+'groups').json()['items'][0]
        decision=dict(accept=True,groups={g['digest']:g['stamp']})
        self.assertEqual(self.client.put(base+'groups',json=decision).status_code,200)
        self.start()
        self.assertEqual(self.client.get(base+'groups').json()['total'],0)
        self.assertEqual(self.client.get(base+'groups?status=accepted').json()['total'],1)
        (self.music/'2.flac').write_bytes(b'same')
        self.index()
        self.assertEqual(self.client.get(base+'review?field=gap').json()['total'],0)
        self.assertEqual(self.client.get(base+'groups?status=changed').json()['total'],1)
        self.assertEqual(self.client.put(base+'groups',json=decision).status_code,409)
        self.assertEqual(len(list(self.music.iterdir())),3)

    def test_grouped_search_roles_and_history(self):
        (self.music/'1.flac').write_bytes(b'test')
        self.start()
        self.index()
        row=self.store.one('SELECT * FROM tracks')
        self.edit([row['id']],title='Příliš',artist='Příliš',album='Příliš',album_artist='Příliš')
        base='/api/v1/studio/'
        result=self.client.get(base+'find?q=PRILIS').json()
        for k in ('artists','albums','tracks'):
            self.assertEqual(result[k]['items'][0]['name'],'Příliš')
        person=self.client.get(base+'find?q=petr').json()['people']['items'][0]
        self.assertIn('composer',person['detail'])
        self.assertEqual(self.client.get(base+'catalog?role=composer&person='+person['id']).json()['total'],1)
        self.store.execute("INSERT INTO devices VALUES('dev','zone','Test','fixture',0)")
        self.store.execute("INSERT INTO history VALUES('h','dev',?,'entry',1,5,20,15,210,'skip')",(row['id'],))
        for query,n in [('device=dev&reason=skip&after=19',1),('before=20',0),('device=other',0),('reason=stop',0)]:
            self.assertEqual(self.client.get(base+'catalog?view=history&'+query).json()['total'],n)
