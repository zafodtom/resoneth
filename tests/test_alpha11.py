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

    def index(self,editions=None):
        job=uid()
        self.store.execute("INSERT INTO jobs(id,state,started) VALUES(?,'running',1)",(job,))
        def read(f,path):
            return dict(title='Song '+f.stem,artist='Band',album_artist='Band',album='Record',
                genre='Pop',disc=0,track=int(f.stem),duration=210,codec='FLAC',discs=2,
                raw_tags=dict(artist='Band',album='Record',title=f.stem,tracknumber=f.stem,edition=(editions or {}).get(f.stem,''),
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
            artist=catalog.identity('artist','band')
            album,release=c.execute("SELECT album_id,id FROM releases").fetchone()
            c.execute("INSERT INTO identities VALUES('t',?,?,?)",(artist,album,release))
            c.execute("INSERT INTO artist_names VALUES('band',?)",(artist,))
            c.execute("INSERT INTO articles VALUES('artist',?,'manual','cs',1,?)",(artist,json.dumps(dict(biography='Local'))))
            c.execute("INSERT INTO articles VALUES('artist',?,'selected','cs',2,?)",(artist,json.dumps(dict(biography='Old',origin='CZ'))))
            c.execute("INSERT INTO external_links VALUES('artist',?,'Discogs','42','manual',1)",(artist,))
            c.execute("INSERT INTO devices VALUES('d','fixture','Fixture','fixture',1)")
            c.execute("INSERT INTO queues(device_id,revision) VALUES('d',3)")
            c.execute("INSERT INTO queue_entries VALUES('e','d',0,'t')")
            c.execute("INSERT INTO history VALUES('h','d','t','e',3,1,45,44,44,'completed')")
            c.execute("INSERT INTO playlists VALUES('p','Fixture',4)")
            c.execute("INSERT INTO playlist_items VALUES('item','p','t',0)")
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
        self.assertEqual(tuple(self.store.one("SELECT artist_id,album_id,release_id FROM identities WHERE track_id='t'").values()),(artist,album,release))
        for table in ('history','queue_entries','playlist_items'):
            self.assertEqual(self.store.all(f"SELECT track_id FROM {table}"),[dict(track_id='t')])
        self.assertEqual(self.store.one("SELECT revision FROM queues")['revision'],3)
        self.assertEqual(self.store.one("SELECT revision FROM playlists")['revision'],4)
        profile=self.client.get('/api/v1/info/t/artist').json()
        self.assertEqual(profile['external_ids'][0]['external_id'],'42')
        self.assertEqual([x['data'] for x in profile['rows']],[{'biography':'Local'},{'origin':'CZ'}])
        self.assertEqual((self.music/'1.flac').read_bytes(),b'test')
        from core.backup import snapshot,restore
        snapshot(self.path,self.root/'snapshot')
        restore(self.root/'snapshot',self.root/'restored')
        restored=Store(self.root/'restored'/'resoneth.sqlite')
        self.assertEqual(restored.one('PRAGMA integrity_check')['integrity_check'],'ok')
        self.assertEqual(restored.one('SELECT count(*) n FROM edits')['n'],4)
        self.assertEqual(restored.one('SELECT track_id FROM queue_entries')['track_id'],'t')
        # Read-only client contract after migration, including an offline player.
        api='/api/v1/players/fixture/'
        self.assertEqual(self.client.get(api+'status').json()['queue_revision'],3)
        now=self.client.get(api+'now-playing').json()
        self.assertEqual((now['total'],now['cursor'],now['track']['preference']),(1,0,1))
        self.assertTrue({'id','title','artist','album','codec','duration','bits','sample_rate'}<=now['track'].keys())
        self.assertEqual(self.client.get(api+'queue').json()['items'][0]['entry_id'],'e')

    def test_alpha17_disc_queue_order_cover_and_conflicts(self):
        from core.main import studio_selection
        from types import SimpleNamespace
        for disc,count in [(2,12),(1,13)]:
            folder=self.music/'Band'/'Record'/f'CD{disc}'
            folder.mkdir(parents=True)
            for i in range(count,0,-1):
                (folder/f'{i}.flac').write_bytes(bytes([disc,i]))
        self.start()
        self.index()
        release,=self.store.all('SELECT id,id album_id FROM albums')
        selection=studio_selection(self.store,SimpleNamespace(scope='release',value=release['id'],
            operation='append',mode='sequential',start=False,values=[],genre_main=''))
        rows=self.store.all('SELECT id FROM tracks ORDER BY disc,track')
        self.assertEqual(len(rows),25)
        self.assertEqual(selection,[r['id'] for r in rows])
        self.store.execute("INSERT INTO settings VALUES(?,?)",('info-image:album:'+release['album_id'],b'album image'))
        self.assertEqual(self.client.get('/api/v1/tracks/'+selection[-1]+'/artwork').content,b'album image')
        self.assertFalse(catalog.disc_agrees(dict(disc=2),1))
        self.assertFalse(catalog.disc_agrees(dict(album='Band CD2'),1))
        self.assertFalse(catalog.disc_agrees(dict(discs=1),2))
        self.assertEqual(catalog.disc_folder(Path('CD1 CD2'))[1],0)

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
        self.assertEqual(len({x['album_id'] for x in ids}),2)
        self.assertEqual(len({x['release_id'] for x in ids}),2)
        for release in {x['release_id'] for x in ids}:
            discs=self.client.get('/api/v1/studio/discs/'+release).json()
            self.assertEqual([(d['disc'],d['n'],d['seconds']) for d in discs],[(1,12,2520),(2,6,1260)])
        self.assertFalse(self.store.one('SELECT 1 FROM tracks WHERE artwork IS NULL'))
        albums=self.client.get('/api/v1/library/albums?artist=Band&by_release=true').json()
        self.assertEqual(albums['total'],2)
        for album in albums['items']:
            tracks=self.client.get('/api/v1/library',params=dict(edition_track=album['anchor'])).json()
            self.assertEqual([r['disc'] for r in tracks['items']],[1]*12+[2]*6)
        self.assertEqual(len(self.store.all("SELECT DISTINCT person FROM roles WHERE role IN ('composer','conductor')")),1)

    def test_edition_keys_in_one_folder(self):
        for i in ('1','2','3'):
            (self.music/(i+'.flac')).write_bytes(i.encode())
        self.start()
        editions={'1':'Deluxe','2':' deluxe ','3':'Standard'}
        self.index(editions)
        def rows():
            return self.store.all('SELECT t.id,x.release_id FROM tracks t JOIN catalog x ON t.id=x.track_id ORDER BY t.track')
        initial=rows()
        self.assertEqual(initial[0]['release_id'],initial[1]['release_id'])
        self.assertEqual(initial[0]['release_id'],initial[2]['release_id'])
        self.edit([initial[2]['id']],genre='Rock')
        self.start()
        self.index(editions)
        self.assertEqual(rows(),initial)
        self.index(dict(editions,**{'3':'Reissue'}))
        self.assertEqual(rows(),initial)

    def test_edition_labels_do_not_split_annotated_album(self):
        for i in range(1,6):
            (self.music/f'{i}.flac').write_bytes(bytes([i]))
        self.start()
        self.index()
        old=self.store.one('SELECT id FROM albums')['id']
        self.store.execute("INSERT INTO articles VALUES('release',?,'manual','cs',1,'{}')",(old,))
        with self.store.connect() as c:
            c.execute("UPDATE catalog SET edition=CASE WHEN track_id IN (SELECT id FROM tracks WHERE track<4) THEN 'A' ELSE 'B' END")
            self.assertFalse(c.execute("SELECT 1 FROM sqlite_master WHERE name='edition_keys'").fetchone())
        self.start()
        labels={str(i):'A' if i<4 else 'B' for i in range(1,6)}
        self.index(labels)
        self.index(labels)
        self.assertEqual(self.store.all("SELECT release_id,count(*) n FROM catalog GROUP BY release_id ORDER BY n DESC")[0],dict(release_id=old,n=5))
        self.assertEqual(len(self.store.all('SELECT id FROM albums')),1)

    def test_join_preview_backup_and_reindex(self):
        for i in ('1','2'):
            folder=self.music/i
            folder.mkdir()
            (folder/(i+'.flac')).write_bytes(i.encode())
        self.start()
        self.index()
        rows=self.store.all('SELECT t.id,x.release_id FROM tracks t JOIN catalog x ON t.id=x.track_id ORDER BY t.track')
        target,source=[r['release_id'] for r in rows]
        for release in (target,source):
            self.store.execute("INSERT INTO articles VALUES('release',?,'manual','cs',1,?)",(release,json.dumps({'history':release})))
        self.store.execute("INSERT INTO selected_facts VALUES('release',?,'iTunes','99','genres','Jazz',12)",(source,))
        self.store.execute("INSERT INTO preferences VALUES(?,1)",(rows[1]['id'],))
        url='/api/v1/manage/discs/'+target
        def post(**params):
            return self.client.post(url,json=dict({'source':source,'disc':2},**params))
        self.assertEqual(len(self.client.get(url).json()),2)
        self.assertEqual(post(disc=1).status_code,409)
        before=post().json()
        self.assertEqual(post(confirm=before['token']).status_code,409)
        self.store.execute("INSERT INTO external_links VALUES('release',?,'iTunes','99','manual',1)",(source,))
        choices={before['conflicts'][0]['name']:'source'}
        self.assertEqual(post(confirm=before['token'],choices=choices).status_code,409)
        token=post().json()['token']
        with patch('core.disc_join.copy_db',side_effect=OSError):
            self.assertEqual(post(confirm=token,choices=choices).status_code,503)
        self.assertEqual(len(self.client.get(url).json()),2)
        result=post(confirm=token,choices=choices)
        self.assertEqual(result.status_code,200,result.text)
        with sqlite3.connect(self.root/result.json()['backup']) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM albums').fetchone()[0],2)
        self.start()
        self.index()
        after=self.store.all('SELECT t.id,t.disc,x.release_id FROM tracks t JOIN catalog x ON t.id=x.track_id ORDER BY t.track')
        self.assertEqual(after,[dict(id=r['id'],disc=i,release_id=target) for i,r in enumerate(rows,1)])
        self.assertEqual(self.store.one('SELECT entity,updated FROM selected_facts'),dict(entity=target,updated=12))
        self.assertEqual(json.loads(self.store.one("SELECT data FROM articles WHERE kind='release'")['data'])['history'],source)
        self.assertEqual(self.store.one('SELECT entity FROM external_links')['entity'],target)
        self.assertTrue(self.store.one('SELECT 1 FROM preferences'))
        self.assertEqual((self.music/'2'/'2.flac').read_bytes(),b'2')

    def test_unknown_origin_and_legacy_guard(self):
        (self.music/'1.flac').write_bytes(b'test')
        self.start()
        self.index()
        row=self.store.one('SELECT * FROM identities')
        url='/api/v1/info/'+row['track_id']+'/artist'
        self.store.execute("INSERT INTO articles VALUES('artist',?,'selected','cs',1,?)",(row['artist_id'],json.dumps({'biography':'Old'})))
        old=self.client.get(url).json()
        self.assertEqual(old['provenance']['cs:biography']['origin'],'unknown')
        body=dict(language='cs',data={'biography':'New'})
        self.assertEqual(self.client.put(url,json=body).status_code,409)
        self.store.execute("INSERT INTO external_links VALUES('artist',?,'iTunes','99','manual',1)",(row['artist_id'],))
        self.assertEqual(self.client.put(url,json=dict(body,stamp=old['stamp'])).status_code,409)
        current=self.client.get(url).json()
        self.assertEqual(self.client.put(url,json=dict(body,stamp=current['stamp'])).status_code,200)
        self.assertEqual(self.client.get(url).json()['provenance']['cs:biography']['origin'],'unknown')

    def test_embedded_front_over_back(self):
        from types import SimpleNamespace
        from core.library import embedded_covers
        tags={'covr':[b'\x89PNG\r\n\x1a\nfixture']}
        pics=[SimpleNamespace(type=n,mime='image/jpeg',data=bytes([n])) for n in (4,0,3)]
        self.assertEqual(list(embedded_covers(SimpleNamespace(tags=tags,pictures=pics))),
                         [(bytes([3]),'image/jpeg'),(bytes([0]),'image/jpeg'),(tags['covr'][0],'image/png')])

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
        self.assertIn('biography',preview['unsupported'])
        self.assertNotIn('genres',preview['missing'])
        body=dict(language='und',data={'genres':'Fusion'},stamp=current['stamp'])
        self.assertEqual(self.client.put(url,json=body).status_code,200)
        current=self.client.get(url).json()
        self.assertEqual(current['provenance']['und:genres']['external_id'],'99')
        body=dict(language='und',data={'genres':''},stamp=current['stamp'])
        self.assertEqual(self.client.put(url,json=body).status_code,200)
        self.assertEqual(self.client.put(url,json=body).status_code,409)
        self.assertFalse(self.client.get(url).json()['selected_fields'])
        self.assertNotIn('und:genres',self.client.get(url).json()['provenance'])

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
        from core.main import studio_selection
        from core.models import QueueChange
        request=QueueChange(scope='person',value=person['id'],revision=0)
        self.assertEqual(studio_selection(self.store,request),[row['id']])
        self.assertEqual(self.client.get(base+'catalog?role=composer&person='+person['id']).json()['total'],1)
        self.store.execute("INSERT INTO devices VALUES('dev','zone','Test','fixture',0)")
        self.store.execute("INSERT INTO history VALUES('h','dev',?,'entry',1,5,20,15,210,'skip')",(row['id'],))
        for query,n in [('device=dev&reason=skip&after=19',1),('before=20',0),('device=other',0),('reason=stop',0)]:
            self.assertEqual(self.client.get(base+'catalog?view=history&'+query).json()['total'],n)

    def test_shared_profiles_and_distinct_homonyms(self):
        for i in (1,2):
            (self.music/f'{i}.flac').write_bytes(bytes([i]))
        self.start()
        self.index()
        rows=self.store.all("SELECT * FROM tracks ORDER BY track")
        from core.management import project
        from core.discovery import available_fields
        ids=[uid(),uid()]
        with self.store.connect() as c:
            for i,row in enumerate(rows):
                project(c,dict(row,raw_tags={'musicbrainz_artistid':ids[i],'musicbrainz_albumartistid':ids[i]}))
        base='/api/v1/info/'
        a,b=[r['id'] for r in rows]
        first=base+a+'/artist'
        credit=base+'credit-'+a+'/artist'
        self.assertEqual(self.client.put(first,json={'data':{'biography':'Profile A'}}).status_code,200)
        data=self.client.get(credit).json()
        self.assertEqual(data['rows'][0]['data']['biography'],'Profile A')
        self.assertFalse(self.client.get(base+b+'/artist').json()['rows'])
        self.assertEqual(self.client.get(base+'resolve?kind=artist&value=Band').status_code,409)
        self.assertEqual(self.client.put(credit,json={'stamp':data['stamp'],'data':{'biography':''}}).status_code,200)
        person=self.store.one("SELECT artist_id FROM identities WHERE track_id=?",(a,))['artist_id']
        with self.store.connect() as c:
            self.assertEqual(available_fields(c,'artist',person,'cs',dict(biography='stale')),{})

    def test_mosaic_and_technical_refresh(self):
        for i in range(1,9):
            directory=self.music/str(i)
            directory.mkdir()
            (directory/f'{i}.flac').write_bytes(bytes([i]))
            if i>=5:
                (directory/'folder.jpg').write_bytes(b'fixture')
        self.start()
        self.index()
        for row in self.store.all('SELECT id,track FROM tracks'):
            self.edit([row['id']],album='Album '+str(row['track']))
        r=self.client.get('/api/v1/studio/catalog?view=artists').json()['items'][0]
        ids=r['covers'].split(',')
        self.assertEqual(len(set(ids)),4)
        for track in ids:
            self.assertTrue(self.store.one('SELECT artwork FROM tracks WHERE id=?',(track,))['artwork'])
        with self.store.connect() as c:
            c.execute("INSERT INTO playlists VALUES('m','Mosaic',1)")
            c.execute("INSERT INTO playlist_items SELECT id,'m',id,track FROM tracks")
        self.assertEqual(set(self.client.get('/api/v1/studio/playlists').json()[0]['covers'].split(',')),set(ids))
        self.store.execute("UPDATE tracks SET duration=0 WHERE id=?",(track,))
        self.edit([track],genre='Edited')
        self.assertEqual(self.client.get('/api/v1/manage/review?field=duration').json()['total'],1)
        with patch('core.library.read_tags',return_value=dict(duration=71,sample_rate=48000,bits=24,channels=2)):
            self.assertEqual(self.client.post('/api/v1/manage/technical/'+track,json={}).status_code,200)
        self.assertEqual(self.client.get('/api/v1/manage/review?field=duration').json()['total'],0)
        self.assertEqual(self.store.one('SELECT genre,duration FROM tracks WHERE id=?',(track,)),dict(genre='Edited',duration=71))

    def test_paged_review_is_accent_insensitive(self):
        self.start()
        with self.store.connect() as c:
            c.execute("INSERT INTO albums(id,title,artist,folder) VALUES('r','Album','Band','path')")
            for i in range(132):
                c.execute("""INSERT INTO tracks VALUES(?,?,'Příliš','Band','Album','Band','',1,?,120,44100,16,2,'FLAC',NULL,NULL,NULL,0,1)""",(str(i),str(i),i+1))
                c.execute("INSERT INTO catalog VALUES(?,'r',NULL,'genre',NULL,NULL,0,0)",(str(i),))
        page=self.client.get('/api/v1/manage/review?offset=100&q=PRILIS&field=genre&limit=50').json()
        self.assertEqual((len(page['items']),page['total']),(32,132))
        url='/api/v1/manage/review'
        params=dict(step=1,pivot=json.dumps([3,'genre','Album','r',24]),field='genre',q='prilis',limit=25)
        page=self.client.get(url,params=params).json()
        self.assertEqual((page['offset'],page['index'],page['items'][0]['id']),(25,0,'25'))
        self.store.execute("UPDATE tracks SET genre='Jazz' WHERE id='24'")
        for step,expected in [(1,'25'),(-1,'23')]:
            page=self.client.get(url,params=dict(params,step=step)).json()
            self.assertEqual(page['items'][page['index']]['id'],expected)
        self.assertEqual(self.client.get(url,params=dict(params,pivot='{}')).status_code,422)
