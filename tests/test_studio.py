import time
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from core.db import Store, SCHEMA, uid
from core.library import scan, search, read_tags
from core.main import create_app

API = '/api/v1/studio/'
HEADERS = {'X-Resoneth':'1'}

class StudioTests(unittest.TestCase):
    def test_structured_facts_keep_date_precision(self):
        from core.selection import structured_facts
        def claim(value):
            return {'mainsnak':{'datavalue':{'value':value}}}
        item={'claims':{'P569':[claim(dict(time='+1961-00-00T00:00:00Z',precision=9))],
                        'P856':[claim('https://example.org')], 'P570':[dict(claim('unknown'),rank='deprecated')]}}
        self.assertEqual(structured_facts(item,'artist'),dict(dates='1961',website='https://example.org'))
        self.assertEqual(structured_facts(item,'album'),{})

    def test_selected_article_media_conflict_and_restore(self):
        from core.backup import snapshot,restore
        from core.selection import references
        client=self.app()
        (self.music/'a.flac').write_bytes(b'frames')
        self.index()
        row=self.store.one('SELECT * FROM identities')
        url='/api/v1/info/'+row['track_id']+'/artist'
        entity={'id':'Q42','claims':{'P31':[{'mainsnak':{'datavalue':{'value':{'id':'Q5'}}}}]}}
        credit=dict(author='Author',source='https://commons.wikimedia.org/?curid=1',license='CC0')
        def preview():
            with patch('core.providers.wikidata_entity',return_value=entity), \
                 patch('core.providers.biography',return_value=('en','History','https://en.wikipedia.org/?oldid=1')), \
                 patch('core.providers.portrait',return_value=(b'jpeg',credit)):
                return client.post(url+'/preview',json=dict(provider='Wikidata',external_id='Q42')).json()['token']
        def save(token,*fields):
            return client.post(url+'/select',json=dict(token=token,fields=fields))
        stale=preview()
        self.assertFalse(client.get(url).json()['rows'])
        self.assertEqual(save(preview(),'raw').status_code,422)
        self.assertEqual(client.put(url,json=dict(language='de',data={'biography':'Eigener Text'})).status_code,200)
        self.assertEqual(save(stale,'photo').status_code,409)
        self.assertEqual(save(preview(),'biography').status_code,200)
        self.assertFalse(references(self.path))
        self.assertEqual(save(preview(),'photo').status_code,200)
        self.assertEqual(client.get(url.rsplit('/',1)[0]+'/photo/local').content,b'jpeg')
        self.store.execute("UPDATE articles SET updated=1")
        restored=self.path.parent/'restored'
        backup=self.path.parent/'snapshot'
        snapshot(self.path,backup)
        restore(backup,restored)
        with TestClient(create_app(restored/'resoneth.sqlite',self.music),headers=HEADERS) as offline:
            result=offline.get(url).json()
            self.assertEqual(result['rows'][0]['data']['biography'],'Eigener Text')
            self.assertEqual(result['rows'][1]['data']['biography'],'History')
            self.assertEqual(result['provenance']['en:biography']['external_id'],'Q42')
            self.assertEqual(offline.get(url.rsplit('/',1)[0]+'/photo/local').content,b'jpeg')
        self.assertEqual((self.music/'a.flac').read_bytes(),b'frames')

    def test_selection_scoped_to_kind_and_language(self):
        client=self.app()
        (self.music/'a.flac').write_bytes(b'frames')
        self.index()
        base='/api/v1/info/'+self.store.one('SELECT track_id FROM identities')['track_id']+'/'
        for kind in ('artist','album','release','track'):
            url=base+kind
            with patch('core.encyclopedia.request',return_value={'id':(key:=uid()),'title':'Example','name':'Example'}):
                token=client.post(url+'/preview',json=dict(provider='MusicBrainz',external_id=key)).json()['token']
            self.assertEqual(client.post(url+'/select',json=dict(token=token,fields=['name'])).status_code,200)
            self.assertEqual(client.get(url).json()['rows'][0]['data'],{'name':'Example'})
        for lang,data in [('en',{'lyrics':'[00:02]Example'}),('cs',{'translation':'Ukázka'})]:
            self.assertEqual(client.put(base+'track',json=dict(language=lang,data=data)).status_code,200)
        self.assertEqual(len(client.get(base+'track').json()['rows']),3)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root/'core.sqlite'
        self.music = self.root/'audio'
        self.music.mkdir()

    def legacy(self):
        c = sqlite3.connect(self.path)
        self.addCleanup(c.close)
        c.executescript('PRAGMA journal_mode=WAL;'+SCHEMA+'PRAGMA user_version=1;')
        c.executescript("""
            INSERT INTO tracks VALUES('t','a.flac','Title','Band','Album','Band','Rock',1,1,44,44100,16,2,'FLAC','12','11',NULL,0,1);
            INSERT INTO devices VALUES('dev','zone','Test','fixture',0);
            INSERT INTO queues VALUES('dev',42,0,'random','{"shuffle_order":["entry"]}');
            INSERT INTO queue_entries VALUES('entry','dev',0,'t');
            INSERT INTO preferences VALUES('t',1);
            INSERT INTO history VALUES('h','dev','t','entry',42,0,5,5,44,'skip');
            INSERT INTO settings VALUES('analytics','1');
            INSERT INTO analytics VALUES('a',1,'c','s','dev','play','playback','old');
        """)
        return c

    def test_migration_wal_rollback_and_retry(self):
        c = self.legacy()
        tables = ['tracks','devices','queues','queue_entries','history','preferences','settings','analytics']
        def snapshot(db):
            return [db.execute('SELECT * FROM '+table).fetchall() for table in tables]
        before = snapshot(c)
        with patch('core.catalog.index_track',side_effect=RuntimeError('test')):
            with self.assertRaises(RuntimeError):
                Store(self.path)
        self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],1)
        self.assertFalse(c.execute("SELECT 1 FROM sqlite_master WHERE name='catalog'").fetchone())
        self.assertEqual(snapshot(c),before)
        s = Store(self.path)
        self.assertEqual(snapshot(c),before)
        self.assertEqual(search(s,'title',0,1)['items'][0]['id'],'t')
        self.assertEqual(s.queue('dev')['revision'],42)
        self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],8)
        Store(self.path)
        copies = list(self.root.glob('core.sqlite.v1-*.sqlite'))
        self.assertEqual(len(copies),2)
        for file in copies:
            backup = sqlite3.connect(file)
            self.assertEqual(snapshot(backup),before)
            self.assertEqual(backup.execute('PRAGMA user_version').fetchone()[0],1)
            backup.close()

    def test_incompatible_db(self):
        c = self.legacy()
        c.execute('PRAGMA user_version=9')
        with self.assertRaises(RuntimeError):
            Store(self.path)

    def app(self, *, musicbrainz=True):
        app = create_app(self.path,self.music)
        self.store = app.state.store
        client = TestClient(app,headers=HEADERS)
        self.addCleanup(client.close)
        if musicbrainz:
            self.assertEqual(client.put('/api/v1/discovery/providers/MusicBrainz/enabled',json={'enabled':True}).status_code,200)
        return client

    def index(self,read=None,full=False,state='running'):
        def tags(file,path):
            return dict(title='Píseň',artist=file.stem,album='OST',album_artist='Various Artists',
                genre='Art Rock; Pop',track=1,disc=2 if 'CD 2' in path else 1,duration=120,
                codec='FLAC',dr='10',album_dr='12' if 'CD 2' in path else '11',
                raw_tags={'albumartist':'Various Artists','artist':file.stem,'album':'OST','genre':'Art Rock; Pop'})
        job=uid()
        self.store.execute("INSERT INTO jobs(id,state,started) VALUES(?,?,1)",(job,state))
        scan(self.store,self.music,job,read or tags,full=full)
        return self.store.one('SELECT state FROM jobs WHERE id=?',(job,))['state']

    def test_catalog_dr_and_aliases(self):
        c = self.app()
        for filename in ['First/CD 1/A.flac','First/CD 2/B.flac','Second/A.flac']:
            file = self.music/filename
            file.parent.mkdir(parents=True)
            file.touch()
        self.assertEqual(self.index(),'completed')
        def page(**params):
            result = c.get(API+'catalog',params=params)
            self.assertEqual(result.status_code,200)
            return result.json()
        self.assertEqual(page(view='artists')['total'],3)
        albums=page(view='albums',q='pisen')
        self.assertEqual(albums['total'],2)
        self.assertEqual({a['album_type'] for a in albums['items']},{'various'})
        disc=next(a for a in albums['items'] if a['discs']==2)
        self.assertTrue(disc['dr_conflict'])
        self.assertIsNone(disc['album_dr'])
        track = page(release=disc['id'],sort='disc',limit=1,offset=1)['items'][0]
        self.assertEqual(track['disc'],2)
        for sort in ('album','codec','dr','artist','name','duration','disc'):
            for desc in (False, True):
                rows = page(sort=sort,desc=desc)['items']
                self.assertEqual(len(rows),3)
                self.assertEqual(len({row['id'] for row in rows}),3)
                self.assertEqual(page(sort=sort,desc=desc,limit=1,offset=1)['items'][0]['id'],rows[1]['id'])
        self.assertEqual(page(status='issues')['total'],3)
        self.assertEqual(c.put(API+'genres',json={'alias':'Art Rock','main':'Rock','sub':'Art'}).status_code,200)
        self.assertEqual(page(genre='Rock')['total'],3)
        self.assertEqual(self.index(full=True),'completed')
        detail = c.get(API+'tracks/'+track['id']).json()
        self.assertEqual(detail['raw_tags']['genre'],'Art Rock; Pop')
        self.assertIn({'main':'Rock','sub':'Art'},detail['genres'])
        self.assertEqual(c.get(API+'overview').json()['albums'],2)
        self.assertEqual(c.get(API+'catalog?sort=bad').status_code,422)

    def test_availability_and_interruption(self):
        c = self.app()
        a,b = self.music/'A.flac',self.music/'B.flac'
        a.touch()
        b.touch()
        self.index()
        original = self.store.one("SELECT id FROM tracks WHERE path='A.flac'")['id']
        a.unlink()
        self.assertEqual(self.index(state='cancelling'),'cancelled')
        self.assertEqual(self.index(lambda *_:1/0,True),'partial')
        self.assertEqual(search(self.store,'',0,5)['total'],2)
        self.assertEqual(self.index(),'completed')
        self.assertEqual(search(self.store,'',0,5)['total'],1)
        b.unlink()
        self.assertEqual(self.index(),'empty')
        self.assertEqual(c.get(API+'catalog?status=missing').json()['items'][0]['id'],original)
        a.touch()
        self.index()
        self.assertEqual(search(self.store,'',0,1)['items'][0]['id'],original)
        self.assertEqual(c.put(API+'settings',json={'full':True}).status_code,200)
        self.assertTrue(c.get(API+'overview').json()['full'])
        self.assertEqual(c.put(API+'settings',json={'full':False}).status_code,200)
        self.assertFalse(c.get(API+'overview').json()['full'])

    def test_playlists_history_and_conflicts(self):
        self.legacy()
        c = self.app()
        self.assertEqual(c.get(API+'catalog?view=history&sort=recent').json()['items'][0]['reason'],'skip')
        self.assertEqual(c.get(API+'catalog?status=liked').json()['total'],1)
        url = API+'playlists/'+c.post(API+'playlists',json={'name':'Mix'}).json()['id']
        def edit(rev,action,value='',expected=200):
            result = c.put(url,json={'revision':rev,'action':action,'value':value})
            self.assertEqual(result.status_code,expected,result.text)
        edit(0,'append','t')
        edit(0,'append','t',409)
        edit(1,'append','t')
        edit(2,'append','t')
        first = c.get(url).json()['items'][0]['item_id']
        edit(3,'up',first,422)
        edit(3,'down',first)
        self.assertEqual(c.get(url).json()['items'][1]['item_id'],first)
        edit(4,'remove',first)
        self.assertEqual([r['position'] for r in c.get(url).json()['items']],[0,1])
        edit(5,'rename','Other')
        edit(6,'delete')
        self.assertEqual(c.get(url).status_code,404)
        self.assertEqual(self.store.queue('dev')['revision'],42)

    def test_playlist_cover_copy_reset_and_conflict(self):
        import base64,io
        from PIL import Image
        client=self.app()
        buf=io.BytesIO()
        Image.new('RGB',(16,16)).save(buf,'PNG')
        base=API+'playlists'
        url=base+'/'+client.post(base,json={'name':'Test','cover':base64.b64encode(buf.getvalue()).decode()}).json()['id']
        raw=client.get(url+'/cover').content
        self.assertTrue(raw.startswith(b'\xff\xd8'))
        copy=client.put(url+'/batch',json=dict(action='copy',revision=0,name='Copy')).json()['id']
        self.assertEqual(client.get(base+'/'+copy+'/cover').content,raw)
        data=dict(action='details',revision=0,name='Test',cover='')
        self.assertEqual(client.put(url+'/batch',json=data).status_code,200)
        self.assertEqual(client.put(url+'/batch',json=data).status_code,409)
        self.assertEqual(client.get(url+'/cover').status_code,404)
        self.assertEqual(client.get(base+'/'+copy+'/cover').content,raw)

    def test_batch_playlist_and_multidisc(self):
        c=self.app()
        for disc in (1,2):
            file=self.music/f'First/CD {disc}/A.flac'
            file.parent.mkdir(parents=True)
            file.touch()
        self.assertEqual(self.index(),'completed')
        self.assertEqual(c.get('/api/v1/manage/quality').json(),[])
        a,b=[r['id'] for r in self.store.all('SELECT id FROM tracks ORDER BY disc')]
        self.store.execute("UPDATE tracks SET disc=1 WHERE id=?",(b,))
        self.assertEqual(len(c.get('/api/v1/manage/quality').json()),2)
        url=API+'playlists/'+c.post(API+'playlists',json={'name':'Mix','description':'Notes'}).json()['id']
        def batch(rev,action,ids,expected=200,**extra):
            r=c.put(url+'/batch',json=dict(revision=rev,action=action,ids=ids,**extra))
            self.assertEqual(r.status_code,expected,r.text)
            return r.json()
        batch(0,'add',[a,b,a])
        batch(0,'remove',['bad'],409)
        batch(1,'add',[a],422)
        batch(1,'add',[a,'bad'],422,duplicates=True)
        items=c.get(url).json()['items']
        self.assertEqual([x['id'] for x in items],[a,b])
        x,y=[i['item_id'] for i in items]
        batch(1,'order',[x,x],422)
        batch(1,'order',[x],422)
        batch(1,'order',[y,x])
        self.assertEqual([i['item_id'] for i in c.get(url).json()['items']],[y,x])
        copy=batch(2,'copy',[],name='Copy',description='Notes')['id']
        batch(2,'remove',[y])
        self.assertEqual(c.get(url).json()['items'][0]['position'],0)
        self.assertEqual(c.get(API+'playlists/'+copy).json()['total'],2)
        self.assertEqual(c.get(API+'playlists').json()[0]['description'],'Notes')

    def test_queue_playlist_revisions_and_play(self):
        from core.main import studio_selection
        from core.models import QueueChange
        self.legacy()
        c=self.app()
        pid=c.post(API+'playlists',json={'name':'Mix'}).json()['id']
        url=API+'playlists/'+pid+'/batch'
        body=dict(revision=0,action='queue',device_id='dev',queue_revision=41)
        self.assertEqual(c.put(url,json=body).status_code,409)
        self.assertEqual(c.put(url,json=dict(body,queue_revision=42)).status_code,200)
        for mode in ('random','sequential'):
            change=QueueChange(revision=42,scope='playlist',value=pid,playlist_revision=1,start=True,mode=mode)
            self.assertEqual(studio_selection(self.store,change),['t'])
        self.assertEqual(self.store.queue('dev')['revision'],42)

    def test_tag_sources(self):
        from types import SimpleNamespace
        audio = SimpleNamespace(tags={'TXXX:DYNAMIC RANGE':['DR12'],'TXXX:ALBUM DYNAMIC RANGE':['11'],
            'TPE1':['Artist'],'TRCK':['2/10'],'TCON':['Metal','Rock']},info=SimpleNamespace(length=123))
        with patch.dict('sys.modules',mutagen=SimpleNamespace(File=lambda file:audio)):
            data=read_tags(Path('Song.dsf'),'Band/Album/Song.dsf')
        self.assertEqual((data['dr'],data['album_dr'],data['track']),('DR12','11',2))
        self.assertEqual(data['raw_tags']['title'],'')
        self.assertEqual(data['title'],'Song')

    def test_outage_during_scan_recovers_without_restart(self):
        import time
        import threading
        self.legacy().close()
        client = self.app()
        offline = self.root/'offline'
        failed_write = threading.Event()
        execute = self.store.execute
        def observe(sql,args=()):
            try:
                return execute(sql,args)
            except sqlite3.Error:
                failed_write.set()
                raise
        def outage(store,root,id,full):
            store.execute("UPDATE jobs SET state='cancelling' WHERE id=?",(id,))
            self.path.rename(offline)
            scan(store,root,id)
        with client, patch('core.main.scan',outage), patch.object(self.store,'execute',observe):
            self.assertEqual(client.post('/api/v1/library/scan',json={}).status_code,202)
            self.assertTrue(failed_write.wait(3))
            self.assertEqual(client.get('/api/v1/health').status_code,503)
            self.assertEqual(client.get(API+'jobs').status_code,503)
            self.assertFalse(self.path.exists())
            self.assertEqual(client.post('/api/v1/library/scan',json={}).status_code,409)
            offline.rename(self.path)
            for _ in range(60):
                job=client.get(API+'jobs').json()[0]
                if job['state']=='failed':
                    break
                time.sleep(.05)
            self.assertEqual(job['state'],'failed')
            self.assertTrue(job['ended'])
            self.assertEqual(client.get('/api/v1/health').status_code,200)
            self.assertEqual(self.store.queue('dev')['revision'],42)

    def test_v2_upgrade(self):
        from core.catalog import V2,index_track
        c=self.legacy()
        c.row_factory=sqlite3.Row
        c.executescript(V2+'PRAGMA user_version=2;')
        index_track(c,dict(c.execute('SELECT * FROM tracks').fetchone()))
        c.execute("UPDATE genre_map SET main='Rock',sub='Art'")
        c.execute("INSERT INTO playlists VALUES('mix','Mix',7)")
        c.execute("INSERT INTO playlist_items VALUES('item','mix','t',0)")
        c.commit()
        s=Store(self.path)
        self.assertEqual(s.one("SELECT * FROM genre_map")['assigned'],1)
        self.assertEqual(s.one("SELECT track_id FROM playlist_items")['track_id'],'t')
        self.assertEqual(s.queue('dev')['revision'],42)
        self.assertEqual(s.one('SELECT revision FROM playlists')['revision'],7)
        self.assertEqual(len(list(self.root.glob('*.v2-*.sqlite'))),1)

    def test_letters_tree_preview_and_atomic_mapping(self):
        client=self.app()
        for name in ['Čaj','42','Čas']:
            (self.music/(name+'.flac')).touch()
        self.index()
        def catalog(**params):
            return client.get(API+'catalog',params=params).json()
        artists=catalog(view='artists',letter='C',codec='FLAC')
        self.assertEqual(artists['total'],2)
        self.assertTrue(artists['items'][0]['covers'])
        self.assertEqual(catalog(view='artists',letter='#')['total'],1)
        self.assertEqual(catalog(letter='P',q='pisen')['total'],3)
        aliases=['art rock','pop']
        self.assertEqual(client.post(API+'genres/preview',json={'aliases':aliases}).json()['n'],3)
        def assign(names,reset=False):
            return client.put(API+'genres/batch',json=dict(aliases=names,main='Rock',sub='Art',reset=reset))
        self.assertEqual(assign(['pop','unknown']).status_code,404)
        self.assertEqual(catalog(genre='Rock')['total'],0)
        self.assertEqual(assign(aliases).status_code,200)
        self.assertEqual(catalog(genre='Rock',sub='Art')['total'],3)
        self.assertEqual(catalog(genre='Rock',sub='Other')['total'],0)
        self.assertIn({'main':'Rock','sub':'Art','n':3,'managed':1},client.get(API+'genre-tree').json())
        self.index(full=True)
        self.assertEqual(catalog(genre='Rock')['total'],3)
        self.assertEqual(assign(aliases,True).status_code,200)
        self.assertEqual(catalog(genre='Rock')['total'],0)
        self.assertEqual(catalog(genre='Pop')['total'],3)

    def test_catalog_accent_insensitive_order(self):
        client = self.app()
        names = ['Myrkur', 'Münchner', 'Mňága a Žďorp', 'Mr & Mrs Cello']
        for name in names:
            (self.music/(name+'.flac')).touch()
        self.index()
        expected = ['Mňága a Žďorp', 'Mr & Mrs Cello', 'Münchner', 'Myrkur']
        for desc in (False, True):
            ordered = expected[::-1] if desc else expected
            for view, sort, field in [('artists','name','name'), ('tracks','artist','artist')]:
                items = []
                for offset in (0, 2):
                    response = client.get(API+'catalog', params=dict(view=view,sort=sort,desc=desc,letter='M',limit=2,offset=offset) if view=='artists' else dict(view=view,sort=sort,desc=desc,limit=2,offset=offset))
                    self.assertEqual(response.status_code,200)
                    items.extend(row[field] for row in response.json()['items'])
                self.assertEqual(items,ordered)

    def test_genre_scoped_shortcuts(self):
        from core.main import studio_selection
        from core.models import QueueChange
        client=self.app()
        for name in ('A','B'):
            (self.music/(name+'.flac')).touch()
        self.index()
        tracks=client.get(API+'catalog',params={'view':'tracks'}).json()['items']
        chosen=next(t for t in tracks if t['artist']=='A')
        other=next(t for t in tracks if t['artist']=='B')
        self.store.execute("DELETE FROM track_genres WHERE track_id=?",(other['id'],))
        for view in ('artists','albums','tracks'):
            result=client.get(API+'catalog',params={'view':view,'genre':'Pop'})
            self.assertEqual(result.status_code,200)
            self.assertTrue(result.json()['items'])
        for scope,value in [('release',chosen['release_id']),('catalog_artist','Various Artists')]:
            for operation in ('append','insert','replace'):
                body=QueueChange(revision=0,scope=scope,value=value,operation=operation,genre_main='Pop')
                self.assertEqual(studio_selection(self.store,body),[chosen['id']])
                values=[chosen['release_id'],other['release_id']] if scope=='release' else ['A','B','Various Artists']
                bulk=QueueChange(revision=0,scope=scope,value=value,values=values+values,operation=operation,genre_main='Pop')
                self.assertEqual(studio_selection(self.store,bulk),[chosen['id']])
                bulk.genre_main=''
                self.assertCountEqual(studio_selection(self.store,bulk),[chosen['id'],other['id']])

    def test_random_sample_and_album_tip(self):
        from core.main import studio_selection
        from core.models import QueueChange
        client=self.app()
        for i in range(105):
            (self.music/f'{i}.flac').touch()
        self.index()
        tracks=client.get(API+'catalog',params={'view':'tracks','limit':100}).json()['items']
        missing=tracks[0]['id']
        self.store.execute("INSERT INTO unavailable VALUES(?,1)",(missing,))
        for operation in ('append','insert','replace'):
            body=QueueChange(revision=0,scope='random_sample',operation=operation)
            ids=studio_selection(self.store,body)
            self.assertEqual(len(ids),100)
            self.assertEqual(len(set(ids)),100)
            self.assertNotIn(missing,ids)
        tip=client.get(API+'album-tip').json()
        self.assertTrue(tip['default_release'])
        self.assertNotEqual(tip['cover'],missing)
        self.store.execute("INSERT OR IGNORE INTO unavailable SELECT id,1 FROM tracks")
        self.assertIsNone(client.get(API+'album-tip').json())
        self.assertEqual(studio_selection(self.store,body),[])

    def test_save_queue_as_playlist(self):
        self.legacy()
        client=self.app()
        self.store.execute("INSERT INTO tracks SELECT 'u','b.flac',title,artist,album,album_artist,genre,disc,track,duration,sample_rate,bits,channels,codec,dr,album_dr,artwork,mtime_ns,size FROM tracks WHERE id='t'")
        self.store.revise_queue('dev',42,[('a','t'),('b','u'),('c','t')],1,'random',{'shuffle_order':['b','a','c']})
        before=self.store.entries('dev')
        def save(name,revision=43,device='dev'):
            return client.post(API+'playlists/from-queue',json=dict(name=name,revision=revision,device_id=device))
        self.assertEqual(save('Old',42).status_code,409)
        self.assertEqual(save('Unknown',device='missing').status_code,404)
        self.assertEqual(save(' ').status_code,422)
        self.store.execute("CREATE TRIGGER fail_playlist_item BEFORE INSERT ON playlist_items WHEN NEW.position=1 BEGIN SELECT RAISE(ABORT,'test rollback'); END")
        self.assertEqual(save('Rollback').status_code,503)
        self.assertEqual(self.store.one('SELECT count(*) n FROM playlist_items')['n'],0)
        self.assertEqual(client.get(API+'playlists').json(),[])
        self.store.execute('DROP TRIGGER fail_playlist_item')
        result=save('Saved')
        self.assertEqual(result.status_code,201)
        playlist=client.get(API+'playlists/'+result.json()['id']).json()
        self.assertEqual([x['id'] for x in playlist['items']],['t','u','t'])
        self.assertEqual([x['position'] for x in playlist['items']],[0,1,2])
        self.assertEqual(save('Saved').status_code,409)
        self.assertEqual(len(client.get(API+'playlists').json()),1)
        self.assertEqual(self.store.entries('dev'),before)
        self.assertEqual(self.store.queue('dev')['revision'],43)
        self.store.revise_queue('dev',43,[])
        self.assertEqual(save('Empty',44).status_code,422)
        self.assertEqual(len(client.get(API+'playlists').json()),1)

    def test_random_sample_queue_operations(self):
        from unittest.mock import AsyncMock
        self.legacy()
        client=self.app()
        players=client.app.state.players
        with patch.object(players,'get'), patch.object(players,'sync',new_callable=AsyncMock):
            for revision,operation,total in [(42,'append',2),(43,'insert',3),(44,'replace',1)]:
                body=dict(revision=revision,operation=operation,scope='random_sample')
                self.assertEqual(client.post('/api/v1/players/dev/queue',json={**body,'start':True}).status_code,422)
                result=client.post('/api/v1/players/dev/queue',json=body)
                self.assertEqual(result.status_code,200)
                self.assertEqual(result.json()['total'],total)

    def test_shortcuts_queue_operations(self):
        from unittest.mock import AsyncMock
        self.legacy()
        client=self.app()
        players=client.app.state.players
        release=client.get(API+'catalog?view=albums').json()['items'][0]['default_release']
        self.store.execute("INSERT INTO playlists VALUES('mix','Mix',7)")
        for i in range(2):
            self.store.execute("INSERT INTO playlist_items VALUES(?,'mix','t',?)",(str(i),i))
        def send(scope,value,revision,**extra):
            return client.post('/api/v1/players/dev/queue',json=dict(
                operation=extra.pop('operation','append'),scope=scope,value=value,revision=revision,**extra))
        with patch.object(players,'get'), patch.object(players,'sync',new_callable=AsyncMock):
            self.assertEqual(send('release',release,42,start=True).status_code,422)
            self.assertEqual(send('release',release,42).status_code,200)
            self.assertEqual(send('release',release,42).status_code,409)
            self.assertEqual(send('catalog_artist','Band',43,values=['Band','Band']).status_code,200)
            self.assertEqual(send('mapped_genre','Rock',44).status_code,200)
            self.assertEqual(send('playlist','mix',45,playlist_revision=6).status_code,409)
            self.assertEqual(send('playlist','mix',45,playlist_revision=7).json()['total'],6)
            self.store.execute("INSERT INTO unavailable VALUES('t',1)")
            self.assertEqual(send('release',release,46).status_code,422)
            self.assertEqual(self.store.entries('dev')[0],('entry','t'))
            self.store.execute("DELETE FROM unavailable WHERE track_id='t'")
            before=self.store.entries('dev')
            self.assertEqual(send('release',release,46,operation='insert',values=[release,release]).status_code,200)
            after=self.store.entries('dev')
            self.assertEqual(after[0],before[0])
            self.assertEqual(after[2:],before[1:])
            self.assertEqual(send('release',release,46,operation='replace').status_code,409)
            self.assertEqual(send('release',release,47,operation='replace',start=True).status_code,422)
            self.assertEqual(send('release',release,47,operation='replace',values=[release,release]).json()['total'],1)
            self.assertNotEqual(self.store.entries('dev')[0][0],before[0][0])

    def test_cancel_before_first_batch_commit(self):
        client=self.app()
        self.assertEqual(client.get('/api/v1/health').json()['schema'],8)
        for i in range(10):
            (self.music/f'{i}.flac').touch()
        job=uid()
        self.store.execute("INSERT INTO jobs(id,state,started) VALUES(?,'running',1)",(job,))
        reads=[]
        def read(file,path):
            reads.append(path)
            self.store.execute("UPDATE jobs SET state='cancelling' WHERE id=?",(job,))
            return {}
        from types import SimpleNamespace
        import time
        with patch('core.library.time',SimpleNamespace(time=time.time,monotonic=iter(range(30)).__next__)):
            scan(self.store,self.music,job,read)
        self.assertEqual(len(reads),1)
        result=client.get(API+'jobs').json()[0]
        self.assertEqual((result['state'],result['total'],result['scanned']),('cancelled',10,0))
        self.assertEqual(self.store.all("SELECT * FROM tracks"),[])

    def test_move_retag_preserves_user_data(self):
        self.legacy()
        client=self.app()
        f=self.music/'a.flac'
        f.write_bytes(b'fLaC\x80\0\0\1Aframes')
        self.index()
        self.store.execute("INSERT INTO playlists VALUES('mix','Mix',1)")
        self.store.execute("INSERT INTO playlist_items VALUES('item','mix','t',0)")
        url='/api/v1/manage/edit'
        body=dict(ids=['t'],changes={'title':'Manual'})
        preview=client.post(url,json=body).json()
        self.assertEqual(client.post(url,json=dict(body,confirm=preview['token'])).status_code,200)
        self.assertEqual(client.post(url,json=dict(body,confirm=preview['token'])).status_code,409)
        dest=f.rename(self.music/'moved.flac')
        dest.write_bytes(b'fLaC\x80\0\0\2BCframes')
        self.assertEqual(self.index(),'completed')
        self.assertEqual(self.store.one('SELECT id,title,path FROM tracks'),dict(id='t',title='Manual',path='moved.flac'))
        self.assertEqual(self.store.queue('dev')['items'][0]['path'],'moved.flac')
        for table in ('history','playlist_items','preferences','queue_entries'):
            self.assertEqual(self.store.one('SELECT track_id FROM '+table)['track_id'],'t')
        self.enterContext(patch('core.library.read_tags',return_value={'title':'Píseň'}))
        body['changes']={'title':None}
        preview=client.post(url,json=body).json()
        self.assertEqual(client.post(url,json=dict(body,confirm=preview['token'])).status_code,200)
        self.assertEqual(self.store.one('SELECT title FROM tracks')['title'],'Píseň')
        with patch('core.library.fingerprint',side_effect=AssertionError):
            self.assertEqual(self.index(),'completed')

    def test_ambiguous_copy_and_bulk_validation(self):
        client=self.app()
        f=self.music/'a.flac'
        f.write_bytes(b'payload')
        (self.music/'anchor.flac').write_bytes(b'anchor')
        self.index()
        f.rename(self.music/'b.flac')
        (self.music/'c.flac').write_bytes(b'payload')
        self.index()
        rows=client.get('/api/v1/manage/duplicates').json()
        self.assertEqual(len(rows),3)
        self.assertTrue(rows[0]['since'])
        ids=[t['id'] for t in self.store.all('SELECT id FROM tracks')]
        self.assertEqual(client.post('/api/v1/manage/edit',json=dict(ids=ids,changes={'track':'-1'})).status_code,422)
        self.assertEqual(client.post('/api/v1/manage/genres',json=dict(main='Pop',target='Rock')).json()['aliases'],1)
        self.assertEqual(client.put('/api/v1/manage/edition/'+ids[0]+'?action=prefer',json={}).status_code,422)

    def test_info_offline_precedence_and_provider_errors(self):
        client=self.app()
        (self.music/'a.flac').write_bytes(b'frames')
        (self.music/'a.lrc').write_text('[00:01]Line',encoding='utf8')
        self.index()
        url='/api/v1/info/'+self.store.one('SELECT id FROM tracks')['id']
        self.assertEqual(client.get(url+'/track').json()['lyrics']['source'],'.lrc')
        url+='/artist'
        manual={'data':{'origin':'Manual','notes':'Private'}}
        self.assertEqual(client.put(url,json=manual).status_code,200)
        self.assertEqual(client.put(url,json=manual).status_code,409)
        mbid=uid()
        with patch('core.encyclopedia.request',return_value={'id':mbid,'name':'Band','country':'US'}):
            choice=client.post(url+'/match',json={'mbid':mbid}).json()
        self.assertEqual(len(client.get(url).json()['rows']),1)
        self.assertEqual(client.post(url+'/match',json=dict(mbid=mbid,confirm=choice['confirm'])).status_code,200)
        with patch('core.encyclopedia.request',side_effect=TimeoutError):
            self.assertEqual(client.post(url+'/match',json={'mbid':mbid}).status_code,502)
        rows=client.get(url).json()['rows']
        self.assertEqual([x['data']['origin'] for x in rows],['Manual','US'])
        self.assertEqual(client.post(url+'/match',json={'mbid':'../'}).status_code,422)

    def test_isolated_backup_and_system(self):
        from core.backup import snapshot,restore
        self.legacy()
        client=self.app()
        url='/api/v1/system/'
        report=client.get(url+'overview')
        self.assertEqual(report.status_code,200)
        for private in ['fixture','zone',str(self.root),'token','Band']:
            self.assertNotIn(private,report.text)
        for group in ('artist','album','genre','device','day','month'):
            self.assertEqual(client.get(url+'statistics?group='+group).json()[0]['seconds'],5)
        with patch('core.system.build_opener',side_effect=TimeoutError):
            self.assertEqual(client.post(url+'check',json={}).status_code,502)
        self.assertEqual(TestClient(client.app).post(url+'check',json={}).status_code,403)
        config=self.root/'config'
        config.write_text('fixture')
        backup=self.root/'copy'
        restored=self.root/'isolated'
        with self.store.connect() as live:
            live.execute("INSERT INTO articles VALUES('track','t','manual','cs',1,'{}')")
            live.commit()
            snapshot(self.path,backup,config)
            restore(backup,restored)
            self.assertEqual((restored/'.env').read_text(),'fixture')
            isolated=Store(restored/'resoneth.sqlite')
            for table in ('history','devices','queue_entries','articles','preferences','settings'):
                self.assertEqual(isolated.all('SELECT * FROM '+table),self.store.all('SELECT * FROM '+table))
            with self.assertRaises(FileExistsError):
                restore(backup,self.root)
            (backup/'.env').write_text('changed')
            with self.assertRaises(ValueError):
                restore(backup,self.root/'invalid')

    def test_v3_snapshot_and_interrupted_job(self):
        from core.catalog import V2,V3
        c=self.legacy()
        c.executescript(V2+V3+"INSERT INTO jobs(id,state,started) VALUES('scan','running',1);PRAGMA user_version=3;")
        self.app()
        self.assertEqual(self.store.one('SELECT state FROM jobs')['state'],'interrupted')
        backup=next(self.root.glob('*.v3-*.sqlite'))
        with sqlite3.connect(backup) as old:
            self.assertEqual(old.execute('PRAGMA user_version').fetchone()[0],3)
            self.assertEqual(old.execute('SELECT track_id FROM history').fetchone()[0],'t')

    def test_disjoint_album_does_not_inherit_path_and_full_retag_keeps_id(self):
        self.app()
        (self.music/'anchor.flac').write_bytes(b'anchor')
        folder=self.music/'Reuse'
        folder.mkdir()
        (folder/'old.flac').write_bytes(b'old')
        self.assertEqual(self.index(),'completed')
        previous=self.store.one("SELECT id FROM albums WHERE folder='Reuse'")['id']
        (folder/'old.flac').unlink()
        for name in ('new1','new2'):(folder/(name+'.flac')).write_bytes(name.encode())
        self.assertEqual(self.index(),'completed')
        sql="""SELECT DISTINCT a.id,a.title FROM albums a JOIN catalog x ON a.id=x.album_id
            JOIN tracks t ON t.id=x.track_id WHERE t.path LIKE 'Reuse/new%'"""
        new,=self.store.all(sql)
        self.assertNotEqual(new['id'],previous)
        def retag(file,path):
            return dict(title='Track',artist='Artist',album='Renamed',album_artist='Artist',genre='Pop',
                track=1,disc=1,duration=120,codec='FLAC',raw_tags=dict(artist='Artist',album='Renamed',albumartist='Artist'))
        self.assertEqual(self.index(retag,full=True),'completed')
        self.assertEqual(self.store.all(sql),[dict(id=new['id'],title='Renamed')])

    def test_move_edition_and_replaced_payload(self):
        client=self.app()
        directory=self.music/'old'
        directory.mkdir()
        for i in range(2):
            (directory/f'{i}.flac').write_bytes(b'fLaC\x80\0\0\1A'+bytes([i]))
        self.index()
        row=self.store.one('SELECT * FROM identities')
        path='/api/v1/info/'+row['track_id']+'/release'
        self.assertEqual(client.put(path,json={'data':{'notes':'Keep'}}).status_code,200)
        directory.rename(self.music/'new')
        self.assertEqual(self.index(),'completed')
        self.assertEqual(self.store.one('SELECT id,folder FROM albums'),dict(id=row['release_id'],folder='new'))
        self.assertEqual(client.get(path).json()['rows'][0]['data']['notes'],'Keep')
        self.assertEqual(self.index(full=True),'completed')
        (self.music/'new/0.flac').write_bytes(b'other')
        self.assertEqual(self.index(),'partial')
        self.assertEqual(self.store.one('SELECT count(*) n FROM unavailable')['n'],1)
        self.assertEqual(search(self.store,'',0,10)['total'],1)

    def test_playback_never_refreshes_even_with_legacy_setting(self):
        client=self.app()
        (self.music/'a.flac').write_bytes(b'frames')
        self.index()
        row=self.store.one('SELECT * FROM identities')
        url='/api/v1/info/'+row['track_id']+'/artist'
        mbid=uid()
        import json
        self.store.execute("INSERT INTO articles VALUES('artist',?,'MusicBrainz','und',1,?)",
                           (row['artist_id'],json.dumps({'mbid':mbid,'name':'A'})))
        with patch('core.encyclopedia.lookup',return_value={'name':'Updated','mbid':mbid}) as fetch:
            client.get(url)
            fetch.assert_not_called()
            self.store.execute("INSERT INTO settings VALUES(?,'1')",('info-refresh:artist:'+row['artist_id'],))
            self.assertEqual(client.put(url+'/refresh',json={'enabled':True}).status_code,409)
            self.assertEqual(client.get(url).json()['rows'][0]['data']['name'],'A')
            self.assertEqual(client.get(url).json()['rows'][0]['data']['name'],'A')
            fetch.assert_not_called()

    def test_internal_art_and_quality(self):
        import base64,io
        from PIL import Image
        client=self.app()
        for name in ['a.flac','b.flac']:
            (self.music/name).write_bytes(b'frames')
        self.index()
        ids=[t['id'] for t in self.store.all('SELECT id FROM tracks')]
        data=io.BytesIO()
        Image.new('RGB',(90,90),'blue').save(data,'PNG')
        url='/api/v1/manage/image/'+ids[0]
        self.assertEqual(client.put(url,json={'image':'!'}).status_code,422)
        self.assertEqual(client.put(url,json={'image':base64.b64encode(data.getvalue()).decode()}).status_code,200)
        for endpoint in ['artwork','touch-cover']:
            self.assertEqual(client.get('/api/v1/tracks/'+ids[1]+'/'+endpoint).headers['content-type'],'image/jpeg')
        self.assertEqual(len(client.get('/api/v1/manage/quality').json()),2)
        self.assertEqual(client.put('/api/v1/manage/edition/'+ids[0]+'?action=reset',json={}).status_code,200)
        self.assertFalse(self.store.one("SELECT 1 FROM settings WHERE key LIKE 'cover:%'"))
        self.assertEqual((self.music/'a.flac').read_bytes(),b'frames')
        (self.music/'other.png').write_bytes(data.getvalue())
        self.store.execute("UPDATE tracks SET artwork='lost.jpg' WHERE id=?",(ids[0],))
        self.store.execute("UPDATE tracks SET artwork='other.png' WHERE id=?",(ids[1],))
        self.assertEqual(client.get('/api/v1/tracks/'+ids[0]+'/artwork').content,data.getvalue())

    def test_bulk_atomicity_and_independent_albums(self):
        client=self.app()
        for i in range(2):
            directory=self.music/str(i)
            directory.mkdir()
            (directory/'a.flac').write_bytes(bytes([i]))
        self.index()
        rows=self.store.all('SELECT track_id,release_id FROM catalog ORDER BY release_id')
        ids=[t['track_id'] for t in rows]
        result=client.put('/api/v1/manage/edition/'+ids[1]+'?action=prefer',json={})
        self.assertEqual(result.status_code,422)
        albums=client.get(API+'catalog?view=albums').json()['items']
        self.assertEqual({a['id'] for a in albums},{r['release_id'] for r in rows})
        url='/api/v1/manage/edit'
        body=dict(ids=ids,changes={'genre':'Pop','disc':'3','year':'2008','composer':'Author'})
        preview=client.post(url,json=body).json()
        self.assertEqual(client.post(url,json=dict(body,confirm='invalid')).status_code,409)
        self.assertEqual(self.store.all("SELECT * FROM edits"),[])
        self.assertEqual(client.post(url,json=dict(body,confirm=preview['token'])).status_code,200)
        self.index(full=True)
        self.assertEqual(client.get(API+'tracks/'+ids[0]).json()['composer'],'Author')
        self.assertEqual(client.get(API+'catalog?view=artists&year=2007').json()['total'],0)
        self.assertEqual(self.store.one("SELECT count(*) n FROM catalog WHERE year='2008'")['n'],2)
        self.assertEqual(self.store.one("SELECT count(*) n FROM tracks WHERE genre='Pop' AND disc=3")['n'],2)

    def test_signature_dsf_and_mp3(self):
        from core.identity import fingerprint
        for ext,a,b in [
            ('dsf',b'DSD '+bytes(16)+(32).to_bytes(8,'little')+b'dataA',
                   b'DSD '+bytes(16)+(32).to_bytes(8,'little')+b'dataBC'),
            ('mp3',b'ID3\x03\0\0\0\0\0\1Aframes',b'ID3\x03\0\0\0\0\0\2XYframes')
        ]:
            f=self.music/('sample.'+ext)
            f.write_bytes(a)
            before=fingerprint(f,lambda:None)
            f.write_bytes(b)
            self.assertEqual(before,fingerprint(f,lambda:None))

    def test_mp3_info_frame_is_not_audio(self):
        from core.identity import fingerprint
        f=self.music/'song.mp3'
        audio=b'\xff\xfb\x50\xc0'+b'frames'
        def signature(header,length,marker,payload):
            info=header+bytes(17)+marker
            f.write_bytes(info.ljust(length,b'\0')+payload)
            return fingerprint(f,lambda:None)
        before=signature(b'\xff\xfb\x40\xc0',182,b'Info',audio)
        self.assertEqual(before,signature(b'\xff\xfb\x50\xc0',208,b'Xing',audio))
        self.assertNotEqual(before,signature(b'\xff\xfb\x50\xc0',208,b'Xing',audio+b'changed'))
        self.assertNotEqual(before,signature(b'\xff\xfb\x50\xc0',208,b'nope',audio))

    def test_manual_group_rename_and_reset_preserve_notes(self):
        client=self.app()
        (self.music/'a.flac').write_bytes(b'frames')
        def tags(*_):
            return dict(title='Song',artist='Band',album_artist='Band',album='Record',
                        genre='Rock',track=1,disc=1,duration=15,codec='FLAC')
        self.index(tags)
        row=self.store.one('SELECT * FROM identities')
        path='/api/v1/info/'+row['track_id']+'/'
        for kind in ('album','artist','release'):
            self.assertEqual(client.put(path+kind,json={'data':{'notes':kind}}).status_code,200)
        self.enterContext(patch('core.library.read_tags',side_effect=tags))
        for changes in ({'artist':'New band','album_artist':'New band','album':'Remastered'},
                        {'artist':None,'album_artist':None,'album':None}):
            body={'ids':[row['track_id']],'changes':changes}
            url='/api/v1/manage/edit'
            preview=client.post(url,json=body).json()
            self.assertEqual(client.post(url,json=dict(body,confirm=preview['token'])).status_code,200)
            self.index(tags,full=True)
            self.assertEqual(self.store.one('SELECT * FROM identities'),row)
            for kind in ('album','artist','release'):
                self.assertEqual(client.get(path+kind).json()['rows'][0]['data']['notes'],kind)

    def discovery_fixture(self):
        client=self.app()
        for i in (1,2):
            (self.music/f'{i}.flac').write_bytes(bytes([i]))
        def tags(file,path):
            return dict(title='Song '+file.stem,artist='Band',album_artist='Band',album='Record',
                        genre='Rock',track=int(file.stem),disc=0,duration=120,codec='FLAC',
                        raw_tags={'date':'2004-01-03','artist':'Band','album':'Record','tracknumber':file.stem})
        self.assertEqual(self.index(tags),'completed')
        row=self.store.one('SELECT * FROM identities')
        remote={'id':uid(),'title':'Record','date':'2004-01-03',
                'artist-credit':[{'name':'Band','artist':{'name':'Band','id':uid()}}],
                'release-group':{'id':uid(),'title':'Record'},
                'media':[{'position':1,'tracks':[{'position':i,'length':120000,'title':f'Song {i}',
                'recording':{'title':f'Song {i}','id':uid()}} for i in (1,2)]}]}
        return client,'/api/v1/info/'+row['track_id']+'/',remote

    def batch(self,client,action):
        import time
        path='/api/v1/discovery'
        self.assertEqual(client.post(path+'/'+action,json={}).status_code,200)
        for _ in range(150):
            report=client.get(path).json()
            if not report['active']:
                return report
            time.sleep(.015)
        self.fail('Worker did not stop')

    def test_compare_reject_restore_and_automatic_review(self):
        client,_,remote=self.discovery_fixture()
        release=self.store.one('SELECT release_id FROM identities')['release_id']
        root='/api/v1/discovery/'
        key=release+'/release/MusicBrainz/'+remote['id']
        endpoint=root+'compare/'+release+'/MusicBrainz/'+remote['id']
        self.assertEqual(client.post(endpoint,json={}).status_code,409)
        with patch('core.providers.search',return_value=([{'name':'Record','mbid':remote['id']}],True)), patch(
                'core.metadata_adapters.request_json',return_value={'results':[]}):
            hits=client.get(root+'candidates/'+release+'/release')
        self.assertIn(remote['id'],hits.text)
        client.app.state.metadata_manager.next.clear()
        with patch('core.providers.request',return_value=remote):
            result=client.post(endpoint,json={})
        self.assertEqual(result.json()['candidate']['confidence'],'strong',result.text)
        self.assertEqual(client.post(root+'reject/'+key,json={}).status_code,200)
        self.assertEqual(client.post(endpoint,json={}).status_code,409)
        with patch('core.providers.request',return_value={'count':1,'releases':[remote]}):
            self.assertEqual(self.batch(client,'start')['linked'],0)
        self.assertEqual(client.post(root+'restore-rejected/'+release+'/release',json={}).json()['restored'],1)
        with patch('core.providers.request',side_effect=[{'count':1,'releases':[remote]},remote]):
            self.assertEqual(self.batch(client,'start')['linked'],1)
        self.assertEqual(self.store.one("SELECT state FROM external_links WHERE kind='release' AND provider='MusicBrainz'")['state'],'automatic')
        with patch('core.providers.request',return_value=dict(remote,title='Other')):
            report=self.batch(client,'recheck')
        self.assertEqual(report['flagged_total'],1,report)
        self.assertEqual(self.store.one('SELECT count(*) n FROM articles')['n'],5)
        self.assertEqual(client.post(root+'enrich?scope=invalid',json={}).status_code,422)

    def test_discovery_batch_resume_and_enrich(self):
        c,url,remote=self.discovery_fixture()
        with patch('core.providers.request',side_effect=TimeoutError):
            self.assertEqual(self.batch(c,'start')['state'],'paused')
        with patch('core.providers.request',side_effect=[{'count':1,'releases':[remote]},remote]):
            report=self.batch(c,'resume')
        self.assertEqual(report['linked'],1,report)
        self.assertEqual(self.store.one('SELECT count(*) n FROM articles')['n'],5)
        self.assertEqual(c.put(url+'artist',json={'data':{'biography':'Private'}}).status_code,200)
        with patch('core.providers.wikidata',return_value={'id':'Q1'}), patch(
                'core.providers.biography',return_value=('en','External','https://en.wikipedia.org/')), patch(
                'core.providers.portrait',return_value=(b'photo',{'source':'Commons'})), patch(
                'core.providers.cover',return_value=(b'cover',{'source':'CAA'})):
            report=self.batch(c,'enrich')
        self.assertEqual(report['linked'],3,report)
        self.assertEqual(self.batch(c,'enrich')['linked'],0)
        self.assertEqual(c.get(url+'photo/local').content,b'photo')
        (self.music/'artist.jpg').write_bytes(b'\xff\xd8\xffuser')
        self.assertTrue(c.get(url+'photo/local').content.endswith(b'user'))
        self.assertEqual(c.get(url.replace('/info/','/tracks/')+'artwork').content,b'cover')
        rows=c.get(url+'artist').json()['rows']
        self.assertEqual(rows[0]['data']['biography'],'Private')
        self.assertTrue(any(x['data'].get('biography')=='External' for x in rows))
        new=uid()
        with patch('core.encyclopedia.request',return_value={'id':new,'name':'Other'}):
            choice=c.post(url+'artist/match',json={'mbid':new}).json()
        self.assertEqual(c.post(url+'artist/match',json={'mbid':new,'confirm':choice['confirm']}).status_code,200)
        page=c.get(url+'artist').json()
        self.assertIsNone(page['credit'])
        self.assertEqual([x['source'] for x in page['rows']],['manual','MusicBrainz'])

    def test_provider_settings_test_connections_without_returning_secrets(self):
        with patch.dict('os.environ',{'RESONETH_DISCOGS_TOKEN':'private-test-token','RESONETH_AUDIODB_ENABLED':'1'}):
            client=self.app()
            status=client.get('/api/v1/discovery/providers').json()['providers']
            self.assertEqual([x['name'] for x in status],['MusicBrainz','Discogs','TheAudioDB','iTunes'])
            self.assertTrue(all(x['enabled'] for x in status))
            bodies=[{'artists':[]},{'id':123,'username':'private-user'},{'artists':[{'idArtist':'456'}]},{'results':[{'wrapperType':'collection','collectionId':1001}]}]
            with patch('core.metadata_adapters.request_json',side_effect=bodies) as request:
                results=[client.post('/api/v1/discovery/providers/'+name+'/test',json={}).json()
                    for name in ('MusicBrainz','Discogs','TheAudioDB','iTunes')]
            self.assertEqual([x['state'] for x in results],['ready','ready','ready','ready'])
            self.assertNotIn('private-test-token',str(results))
            self.assertNotIn('private-user',str(results))
            self.assertEqual(request.call_count,4)
            self.assertEqual(client.post('/api/v1/discovery/providers/unknown/test',json={}).status_code,422)
            for i,state in enumerate(('ready','missing','failed','pending')):
                self.store.execute("INSERT INTO external_fields VALUES(?,?,?,?,?,?,?,?,?)",
                    ('artist','private-entity','Discogs',str(i),'und',state,None,1,None))
            summary=client.get('/api/v1/discovery/completeness').json()['providers']
            self.assertEqual(summary,[dict(provider='Discogs',total=4,ready=1,missing=1,failed=1)])
            self.assertNotIn('private-entity',str(summary))

    def test_discography_fallback_privacy_and_changed_id(self):
        from core.metadata_manager import Result
        with patch.dict('os.environ',{'RESONETH_DISCOGS_TOKEN':'sample','RESONETH_AUDIODB_ENABLED':'1'}):
            client,url,_=self.discovery_fixture()
        route=url+'artist/discography'
        artist=self.store.one('SELECT artist_id FROM identities')['artist_id']
        with patch('core.metadata_adapters.request_json') as send:
            self.assertEqual(client.post(route,json={}).json()['sources'],[])
            send.assert_not_called()
        for name,key in [('Discogs','11'),('TheAudioDB','22')]:
            self.store.execute("INSERT INTO external_links VALUES('artist',?,?,?,'manual',1)",(artist,name,key))
        albums={'album':[{'idArtist':'22','strAlbum':'External album','intYearReleased':'2020'},
                         {'idArtist':'33','strAlbum':'Wrong artist'}]}
        with patch('core.metadata_adapters.request_json',side_effect=[Result('temporary',retry=72),albums]):
            response=client.post(route,json={})
        self.assertEqual(response.headers['cache-control'],'no-store')
        rows=response.json()['sources']
        self.assertEqual([x['state'] for x in rows],['temporary','ready'])
        self.assertEqual(rows[1]['data']['discography'],'2020 · External album')
        self.assertEqual(self.store.one("SELECT count(*) n FROM albums")['n'],1)
        self.assertEqual(self.store.one("SELECT count(*) n FROM articles")['n'],0)
        field=self.store.one("SELECT * FROM external_fields WHERE field='discography'")
        self.assertIsNone(field['value'])
        self.assertEqual(field['expires']-field['updated'],90*86400)
        manager=client.app.state.metadata_manager
        manager.next.clear()
        manager.cooldown.clear()
        def replace_id(*args,**kwargs):
            self.store.execute("UPDATE external_links SET external_id='44' WHERE provider='Discogs'")
            return {'releases':[{'role':'Main','title':'Stale title'}]}
        with patch('core.metadata_adapters.request_json',side_effect=replace_id):
            stale=client.post(route,json={})
        self.assertEqual(stale.status_code,409)
        self.assertNotIn('Stale title',stale.text)

    def test_discography_filters_and_limits(self):
        from core.metadata_adapters import musicbrainz,discogs
        key=uid()
        records=[{'artist-credit':[{'artist':{'id':key}}],'title':str(i)} for i in range(120)]
        records.insert(0,{'title':'Other artist','artist-credit':[{'artist':{'id':uid()}}]})
        with patch('core.providers.request',return_value={'release-groups':records}):
            result=musicbrainz('discography',dict(external_id=key))
        self.assertEqual(result.value['discography'].splitlines(),[str(i) for i in range(100)])
        with patch('core.metadata_adapters.request_json',return_value={'releases':[
                {'role':'Main','year':2004,'title':'Album'},{'role':'Appearance','title':'Guest'}]}):
            self.assertEqual(discogs('test')('discography',dict(external_id='123')).value['discography'],'2004 · Album')

    def test_provider_switch_and_field_coverage(self):
        from core.metadata_adapters import configured_manager
        client=self.app()
        root='/api/v1/discovery/'
        route=root+'providers/iTunes/enabled'
        self.assertEqual(client.put(route,json={'enabled':'false'}).status_code,422)
        self.assertEqual(client.put(route,json={'enabled':True,'token':'sample'}).status_code,422)
        self.assertEqual(client.put(root+'providers/MusicBrainz/enabled',json={'enabled':False}).status_code,200)
        self.assertEqual(client.put(route,json={'enabled':False}).status_code,200)
        with patch('core.metadata_adapters.request_json') as send:
            self.assertEqual(client.post(root+'providers/iTunes/test',json={}).json()['state'],'disabled')
            self.assertNotIn('iTunes',configured_manager(self.store).adapters)
            send.assert_not_called()
        self.assertEqual(client.put(route,json={'enabled':True}).status_code,200)
        self.assertIn('iTunes',configured_manager(self.store).adapters)
        self.store.execute("INSERT INTO external_links VALUES('album','private-entity','iTunes','123','manual',1)")
        self.store.execute("INSERT INTO external_fields VALUES('album','private-entity','iTunes','name','und','ready','private-data',1,2)")
        summary=client.get(root+'coverage')
        self.assertNotIn('private',summary.text)
        self.assertEqual(summary.json()['fields'][0]['stale'],1)
        self.assertEqual(summary.json()['links'][0]['manual'],1)

    def test_server_secret_file_and_auth_recovery(self):
        from core.metadata_adapters import discogs_token
        from core.metadata_manager import Result
        path=self.music/'sample.key'
        with patch.dict('os.environ',{'RESONETH_DISCOGS_TOKEN_FILE':str(path),'RESONETH_DISCOGS_TOKEN':'fallback'}):
            self.assertEqual(discogs_token(),'')
            path.write_text('broken\nheader')
            self.assertEqual(discogs_token(),'')
            path.write_text('test-only\n')
            client=self.app()
            manager=client.app.state.metadata_manager
            route='/api/v1/discovery/providers/Discogs/test'
            with patch('core.metadata_adapters.request_json',side_effect=[Result('auth'),{'id':1}]) as send:
                self.assertEqual(client.post(route,json={}).json()['state'],'auth')
                self.assertEqual(manager.attempt('Discogs','detail',{}).state,'disabled')
                manager.next.clear()
                response=client.post(route,json={})
                self.assertEqual(response.json()['state'],'ready')
                self.assertNotIn('Discogs',manager.disabled)
                self.assertEqual(send.call_count,2)
                self.assertNotIn('test-only',response.text)
                self.assertNotIn('test-only',client.get('/api/v1/discovery/providers').text)

    def test_select_provider_fields_with_expiry_and_conflicts(self):
        from core.metadata_manager import Result
        with patch.dict('os.environ',{'RESONETH_DISCOGS_TOKEN':'fixture'}):
            client,url,_=self.discovery_fixture()
            entity=self.store.one('SELECT album_id FROM identities LIMIT 1')['album_id']
            self.store.execute("INSERT INTO external_links VALUES('album',?,'Discogs','123','manual',1)",(entity,))
            endpoint=url+'album/external'
            def preview():
                with patch('core.metadata_manager.MetadataManager.independent',return_value=[
                        ('Discogs',Result('ready',dict(date='2004',name='Record',genres='Rock',styles='Folk',biography='Private')))]):
                    return client.post(endpoint,json={}).json()['sources'][0]
            a,b=preview(),preview()
            self.assertEqual(a['eligible'],['date','genres','name','styles'])
            self.assertFalse(client.get(url+'album').json()['cached_fields'])
            def select(row,field):
                return client.post(endpoint+'/select',json={'token':row['token'],'fields':[field]}).status_code
            self.assertEqual(select(preview(),'biography'),422)
            self.assertEqual(select(a,'date'),200)
            self.assertEqual(select(a,'date'),409)
            self.assertEqual(select(b,'name'),409)
            rows=client.get(url+'album').json()['selected_fields']
            self.assertEqual([(r['field'],r['value']) for r in rows],[('date','2004')])
            self.assertEqual(rows[0]['external_id'],'123')
            self.assertEqual(select(preview(),'genres'),200)
            self.assertEqual(select(preview(),'styles'),200)
            with patch('time.time',return_value=time.time()+86400):
                self.assertEqual([x['value'] for x in client.get(url+'album').json()['selected_fields']],['2004','Rock','Folk'])
            stale=preview()
            self.store.execute("DELETE FROM external_links WHERE provider='Discogs'")
            self.assertEqual(select(stale,'date'),409)

    def test_selected_edition_titles_are_explicit_and_atomic(self):
        from core.metadata_manager import Result
        from core.edition_evidence import discogs_positions
        with patch.dict('os.environ',{'RESONETH_DISCOGS_TOKEN':'fixture'}):
            client,url,_=self.discovery_fixture()
            release=self.store.one('SELECT release_id FROM identities LIMIT 1')['release_id']
            self.store.execute("INSERT INTO external_links VALUES('release',?,'Discogs','123','manual',1)",(release,))
            endpoint=url+'release/external'
            def preview():
                positions=discogs_positions([dict(title='Song 01',position='1-1',duration='2:01'),
                    dict(title='Other',position='2'),dict(title='Hidden',position='A1')])
                with patch('core.metadata_manager.MetadataManager.independent',return_value=[
                        ('Discogs',Result('ready',dict(_positions=positions,name='Record')))]):
                    return client.post(endpoint,json={}).json()['sources'][0]
            p=preview()
            one,two=p['tracks']
            self.assertTrue(one['strong'])
            self.assertFalse(two['strong'])
            def select(p,ids):
                return client.post(endpoint+'/select',json={'token':p['token'],'fields':[],'titles':ids}).status_code
            self.store.execute("UPDATE tracks SET title='New' WHERE id=?",(two['id'],))
            self.assertEqual(select(p,[one['id'],two['id']]),409)
            self.assertEqual(self.store.one("SELECT title FROM tracks WHERE id=?",(one['id'],))['title'],'Song 1')
            self.assertEqual(select(preview(),[one['id']]),200)
            self.assertEqual(self.store.one("SELECT title FROM tracks WHERE id=?",(one['id'],))['title'],'Song 01')

    def test_search_override_does_not_change_candidate_evidence(self):
        from core.metadata_manager import Result
        client,_,_=self.discovery_fixture()
        release=self.store.one('SELECT release_id FROM identities LIMIT 1')['release_id']
        url='/api/v1/discovery/candidates/'+release+'/album'
        hit=dict(external_id='1',name='Record',credit='Band',year='2004')
        with patch('core.metadata_manager.MetadataManager.search',return_value=[('iTunes',Result('review',[hit]))]) as search:
            r=client.get(url,params={'q':'Record alternate','provider':'iTunes'})
        self.assertEqual(search.call_args.args[0],['iTunes'])
        self.assertEqual(search.call_args.args[2]['album'],'Record alternate')
        self.assertIn('název',r.json()['sources'][0]['candidates'][0]['matches'])
        self.assertEqual(client.get(url,params={'q':'a'*201}).status_code,422)

    def test_provider_order_is_persisted_and_used_for_candidates(self):
        client,_url,_=self.discovery_fixture()
        default=['Discogs','MusicBrainz','iTunes']
        path='/api/v1/discovery/providers/order/release'
        self.assertEqual(client.get(path).json()['order'],default)
        order=['MusicBrainz','iTunes','Discogs']
        self.assertEqual(client.put(path,json={'order':order}).json()['order'],order)
        self.assertEqual(client.get(path).json()['order'],order)
        self.assertEqual(client.put(path,json={'order':['MusicBrainz']}).status_code,422)
        release=self.store.one('SELECT release_id FROM identities LIMIT 1')['release_id']
        with patch('core.metadata_manager.MetadataManager.search',autospec=True,return_value=[]) as search:
            response=client.get('/api/v1/discovery/candidates/'+release+'/release')
        self.assertEqual(response.status_code,200)
        self.assertEqual(search.call_args.args[1],order)

    def test_candidate_results_are_scored_and_sorted_with_coverage(self):
        from core.metadata_manager import Result
        client,_url,_=self.discovery_fixture()
        release=self.store.one('SELECT release_id FROM identities LIMIT 1')['release_id']
        hits=[
            {'provider':'iTunes','external_id':'1','name':'Other','credit':'Other Band','year':'1990','count':3},
            {'provider':'iTunes','external_id':'2','name':'Record','credit':'Band','year':'2004','count':2},
        ]
        with patch('core.metadata_manager.MetadataManager.search',return_value=[('iTunes',Result('review',hits))]):
            response=client.get('/api/v1/discovery/candidates/'+release+'/release')
        candidates=response.json()['sources'][0]['candidates']
        self.assertEqual(candidates[0]['external_id'],'2')
        self.assertEqual(candidates[0]['score'],100)
        self.assertEqual(candidates[0]['coverage'],55)
        self.assertIn('název',candidates[1]['conflicts'])

    def test_itunes_candidate_can_be_confirmed(self):
        with patch.dict('os.environ',{'RESONETH_DISCOGS_TOKEN':'','RESONETH_AUDIODB_ENABLED':'0'}):
            client,_url,_=self.discovery_fixture()
            release=self.store.one('SELECT release_id FROM identities LIMIT 1')['release_id']
            response={'resultCount':1,'results':[{'wrapperType':'collection','collectionId':99123,
                'collectionName':'Record','artistName':'Band','releaseDate':'2004-01-03T00:00:00Z','trackCount':2}]}
            with patch('core.providers.search',return_value=([],False)), patch('core.metadata_adapters.request_json',return_value=response):
                candidates=client.get('/api/v1/discovery/candidates/'+release+'/release').json()
            source=next(x for x in candidates['sources'] if x['provider']=='iTunes')
            self.assertEqual(source['state'],'review')
            self.assertEqual(source['candidates'][0]['external_id'],'99123')
            client.get('/api/v1/discovery/candidates/'+release+'/release?provider=Discogs')
            confirmed=client.post('/api/v1/discovery/confirm/'+release+'/release/iTunes/99123',json={})
            self.assertEqual(confirmed.status_code,200)
            link=self.store.one("SELECT state FROM external_links WHERE kind='release' AND entity=? AND provider='iTunes'",(release,))
            self.assertEqual(link['state'],'manual')

    def test_itunes_confirmed_id_is_verified_by_batch_endpoint(self):
        with patch.dict('os.environ',{'RESONETH_DISCOGS_TOKEN':'','RESONETH_AUDIODB_ENABLED':'0'}):
            client,_url,_=self.discovery_fixture()
            release=self.store.one('SELECT release_id FROM identities LIMIT 1')['release_id']
            self.store.execute("INSERT INTO external_links VALUES(?,?,?,?,?,?)",
                ('release',release,'iTunes','99123','manual',1))
            payload={'resultCount':1,'results':[{'wrapperType':'collection','collectionId':99123}]}
            with patch('core.metadata_adapters.request_json',return_value=payload) as request:
                response=client.post('/api/v1/discovery/verify-links/'+release+'/release',json={})
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json()['sources'],[{'provider':'iTunes','state':'ready','retry':0}])
            self.assertEqual(request.call_count,1)
            evidence=self.store.one("SELECT state FROM external_fields WHERE kind='release' AND entity=? AND provider='iTunes' AND field='verification'",(release,))
            self.assertEqual(evidence['state'],'ready')

    def test_confirmed_external_details_are_temporary_and_attributed(self):
        from core.metadata_manager import Result
        with patch.dict('os.environ',{'RESONETH_DISCOGS_TOKEN':'test-token','RESONETH_AUDIODB_ENABLED':'1'}):
            c,url,_=self.discovery_fixture()
            artist=self.store.one('SELECT artist_id FROM identities LIMIT 1')['artist_id']
            empty=c.post(url+'artist/external',json={})
            self.assertEqual(empty.status_code,200)
            self.assertEqual(empty.json()['sources'],[])
            self.store.execute("INSERT INTO external_links VALUES(?,?,?,?,?,?)",
                ('artist',artist,'Discogs','123','manual',1))
            self.store.execute("INSERT INTO external_links VALUES(?,?,?,?,?,?)",
                ('artist',artist,'TheAudioDB','456','manual',1))
            self.store.execute("INSERT INTO external_links VALUES(?,?,?,?,?,?)",
                ('artist',artist,'iTunes','789','manual',1))
            bodies=[
                {'id':123,'name':'Band','profile':'Provider biography','images':[{'uri':'https://example.invalid/art.jpg'}]},
                {'artists':[{'idArtist':'456','strArtist':'Band','strCountry':'CZ',
                    'strBiographyEN':'Provider artist text','strGenre':'Rock',
                    'strArtistThumb':'https://example.invalid/thumb.jpg'}]},
                {'resultCount':1,'results':[{'wrapperType':'artist','artistId':789,'artistName':'Band',
                    'primaryGenreName':'Rock','artistLinkUrl':'https://music.apple.com/artist/789'}]}
            ]
            from threading import Barrier
            barrier=Barrier(3,timeout=4)
            def parallel(service,*args,**kwargs):
                barrier.wait()
                return bodies[['Discogs','TheAudioDB','iTunes'].index(service)]
            with patch('core.metadata_adapters.request_json',side_effect=parallel) as request:
                response=c.post(url+'artist/external',json={})
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.headers['cache-control'],'no-store')
            sources=response.json()['sources']
            self.assertEqual([x['state'] for x in sources],['ready','ready','ready'])
            self.assertEqual(sources[0]['data']['biography'],'Provider biography')
            self.assertEqual(sources[1]['data']['biography'],'Provider artist text')
            self.assertEqual(sources[0]['url'],'https://www.discogs.com/artist/123')
            self.assertEqual(sources[1]['url'],'https://www.theaudiodb.com/artist/456')
            self.assertEqual(sources[2]['provider'],'iTunes')
            self.assertEqual(sources[2]['url'],'https://itunes.apple.com/lookup?id=789')
            self.assertEqual(sources[2]['data']['name'],'Band')
            self.assertNotIn('images',response.text)
            self.assertNotIn('strArtistThumb',response.text)
            self.assertEqual(request.call_count,3)
            self.assertEqual(self.store.one('SELECT count(*) n FROM articles')['n'],0)
            self.assertEqual(self.store.one('SELECT count(*) n FROM external_fields')['n'],0)
            self.assertFalse(c.get(url+'artist').json()['selected_fields'])
            self.assertEqual(c.post(url+'artist/external/select',json={
                'token':sources[0]['token'],'fields':['biography']}).status_code,200)
            self.assertEqual(c.get(url+'artist').json()['selected_fields'][0]['value'],'Provider biography')
            ids=c.get(url+'artist').json()['external_ids']
            self.assertEqual(len(ids),3)

    def test_discovery_ambiguous_mismatch_and_review(self):
        c,url,remote=self.discovery_fixture()
        with patch('core.providers.request',return_value={'count':12,'releases':[remote]}) as fetch:
            self.assertEqual(self.batch(c,'start')['total'],1)
            fetch.assert_called_once()
        self.assertEqual(c.get(url+'release').json()['candidates'][0]['mbid'],remote['id'])
        remote['media'][0]['tracks'][1]['length']=150000
        with patch('core.providers.request',side_effect=[{'count':1,'releases':[remote]},remote]):
            self.assertEqual(self.batch(c,'start')['review'],1)
        self.assertFalse(self.store.one('SELECT * FROM articles'))
        with patch('core.providers.request',return_value={'count':1,'releases':[remote]}):
            self.assertEqual(self.batch(c,'suggest')['linked'],0)
            self.assertEqual(c.post(url+'release/search',json={}).json()[0]['name'],'Record')

    def test_discovery_lyrics_never_persist(self):
        c,url,_=self.discovery_fixture()
        title=self.store.one('SELECT title FROM tracks WHERE id=?',(url.split('/')[-2],))['title']
        data=dict(trackName=title,artistName='Band',albumName='Record',duration=120,
                  syncedLyrics='[00:04]Synthetic',plainLyrics='Plain')
        with patch('core.providers.get',return_value=data) as get:
            r=c.post(url+'track/lyrics',json={})
            self.assertEqual(r.headers['cache-control'],'no-store')
            self.assertEqual(r.json()['text'],data['syncedLyrics'])
            self.assertNotIn('path',get.call_args.kwargs)
            data['duration']=124
            self.assertEqual(c.post(url+'track/lyrics',json={}).status_code,409)
        self.assertIsNone(c.get(url+'track').json()['lyrics'])
        self.assertFalse(self.store.one('SELECT * FROM articles'))

    def test_discovery_providers(self):
        from core import providers as p
        item={'id':'Q1','sitelinks':{'cswiki':{'title':'A'},'enwiki':{'title':'B'}}}
        def page(q):
            return {'query':{'pages':[{'extract':'Text','lastrevid':2,'pageprops':{'wikibase_item':q}}]}}
        with patch('core.providers.get',side_effect=[page('Q2'),page('Q1')]):
            self.assertEqual(p.biography(item),('en','Text','https://en.wikipedia.org/w/index.php?oldid=2'))
        with self.assertRaises(ValueError):
            p.fetch('https://archive.org.example/file',archive=True)
        with self.assertRaises(ValueError):
            p.fetch('http://upload.wikimedia.org/file')
        item['claims']={'P18':[{'rank':'normal','mainsnak':{'datavalue':{'value':'a.jpg'}}}]}
        info={'thumburl':'https://upload.wikimedia.org/img','extmetadata':{'LicenseShortName':{'value':'CC BY 4.0'}}}
        with patch('core.providers.get',return_value={'query':{'pages':[{'imageinfo':[info],'pageid':7}]}}):
            self.assertIsNone(p.portrait(item))
            info['extmetadata'].update(Artist={'value':'<b>Author</b>'},LicenseUrl={'value':'https://creativecommons.org/licenses/by/4.0/'})
            import io
            from PIL import Image
            out=io.BytesIO()
            Image.new('RGB',(16,16)).save(out,'PNG')
            with patch('core.providers.fetch',return_value=out.getvalue()):
                image,credit=p.portrait(item)
            self.assertEqual(credit['author'],'Author')
            self.assertTrue(image.startswith(b'\xff\xd8'))

    def test_discovery_provider_urls_and_manual_conflict(self):
        from core import providers as p
        with patch('core.providers.fetch',return_value=b'{}') as fetch:
            p.request('release/example',inc='recordings+artist-credits')
            self.assertIn('inc=recordings+artist-credits',fetch.call_args.args[0])
        c,url,remote=self.discovery_fixture()
        mbid=uid()
        with patch('core.encyclopedia.request',return_value={'id':mbid,'name':'Other'}):
            choice=c.post(url+'artist/match',json={'mbid':mbid}).json()
        c.post(url+'artist/match',json={'mbid':mbid,'confirm':choice['confirm']})
        with patch('core.providers.request',side_effect=[{'count':1,'releases':[remote]},remote]):
            self.assertEqual(self.batch(c,'start')['review'],1)
        self.assertEqual(self.store.one('SELECT count(*) n FROM articles')['n'],1)
        self.assertEqual(c.get(url+'artist').json()['rows'][0]['data']['mbid'],mbid)

    def test_external_log_redaction_retry_and_clear(self):
        from core import providers as p
        from core.communication import events, note, Temporary, delay_for
        from urllib.error import HTTPError
        c=self.app()
        url='/api/v1/system/communication'
        self.addCleanup(events,True)
        events(True)
        endpoint='https://musicbrainz.org/ws/2/release?query=PrivateSong'
        error=HTTPError(endpoint,429,'PrivateSong',{'Retry-After':'42'},None)
        with patch.dict(p._cooldown,{},clear=True),patch.dict(p._next,{},clear=True),patch('core.providers.build_opener') as build:
            build.return_value.open.side_effect=error
            for _ in range(2):
                with self.assertRaises(Temporary):
                    p.fetch(endpoint)
            build.return_value.open.assert_called_once()
        response=c.get(url)
        self.assertNotIn('PrivateSong',response.text)
        self.assertNotIn('https',response.text)
        wait,failed=response.json()
        self.assertEqual(wait['outcome'],'Čekání v Core')
        self.assertIsNone(wait['status'])
        self.assertEqual((failed['status'],failed['retry']),(429,42))
        with patch('core.communication.time.time',return_value=0):
            self.assertEqual(delay_for('Thu, 01 Jan 1970 00:01:00 GMT'),61)
        for _ in range(251):
            note('Core','Test','OK')
        self.assertEqual(len(c.get(url).json()),250)
        self.assertEqual(TestClient(c.app).request('DELETE',url,json={}).status_code,403)
        self.assertEqual(c.request('DELETE',url,json={}).json(),[])
        self.assertEqual(c.get(url).json(),[])

    def test_calendar_boundary_and_device_names(self):
        self.legacy()
        c=self.app()
        self.store.execute("UPDATE history SET started=1704065400")
        path='/api/v1/system/statistics?group=month&zone='
        self.assertEqual(c.get(path+'Europe/Prague').json()[0]['label'],'2024-01')
        self.assertEqual(c.get(path+'UTC').json()[0]['label'],'2023-12')
        self.assertEqual(c.get(path+'No/Such').status_code,422)
        self.assertNotIn('name',c.get('/api/v1/system/overview').json()['devices'][0])
        self.assertEqual(c.get('/api/v1/system/overview?named=true').json()['devices'][0]['name'],'Test')

    def test_retry_same_item_and_review(self):
        from core.communication import Temporary
        c,url,remote=self.discovery_fixture()
        with patch('core.discovery.wait_for_retry',return_value=False) as wait,patch('core.providers.request',
                side_effect=[Temporary('MusicBrainz','DNS',30),{'count':1,'releases':[remote]}]):
            report=self.batch(c,'suggest')
        self.assertEqual(wait.call_args.args[1],30)
        self.assertEqual((report['state'],report['review'],report['planned']),('done',1,1))
        release=report['items'][0]['id']
        for kind,value in [('release',release),('artist','Band'),('album',self.store.one('SELECT album_id FROM identities')['album_id'])]:
            track=c.get('/api/v1/info/resolve',params=dict(kind=kind,value=value)).json()['track']
            self.assertEqual(c.get('/api/v1/info/'+track+'/'+kind).status_code,200)
        self.assertEqual(len(c.get(url+'release').json()['local']),2)
        self.assertEqual(c.post('/api/v1/discovery/defer/'+release,json={}).status_code,200)
        self.assertEqual(c.get('/api/v1/discovery').json()['total'],0)
        with patch('core.discovery.wait_for_retry',return_value=False) as wait,patch('core.providers.request',
                side_effect=Temporary('MusicBrainz','DNS',10)):
            self.assertEqual(self.batch(c,'suggest')['state'],'paused')
        self.assertEqual([x.args[1] for x in wait.call_args_list],[15,30,120,300,900,900])

    def test_shorter_title_is_never_an_automatic_match(self):
        from core import providers as p
        row=dict(artist='Band',album_artist='Band',album='Record (Deluxe Edition)')
        with patch('core.providers.request',side_effect=[{'count':0,'releases':[]},
                {'count':1,'releases':[{'title':'Record','id':uid()}]}]) as req:
            hits,unique=p.search('release',row)
        self.assertIn('release:"Record"',req.call_args.kwargs['query'])
        self.assertFalse(unique)
        self.assertTrue(hits[0]['alternative'])

    def test_discard_only_current_preview(self):
        c,url,remote=self.discovery_fixture()
        with patch('core.encyclopedia.request',return_value=remote):
            first,second=[c.post(url+'release/match',json={'mbid':remote['id']}).json() for _ in range(2)]
        self.assertIn('Song 2',second['data']['listing'])
        for preview in (first,second):
            data=dict(mbid=remote['id'],confirm=preview['confirm'])
            self.assertEqual(c.request('DELETE',url+'release/match',json=data).status_code,200)
            self.assertEqual(self.store.one("SELECT count(*) n FROM articles WHERE source='pending'")['n'],0)
            self.assertEqual(c.post(url+'release/match',json=data).status_code,409)
        with patch('core.encyclopedia.request',return_value=remote):
            third=c.post(url+'release/match',json={'mbid':remote['id']}).json()
        c.request('DELETE',url+'release/match',json=data)
        self.assertEqual(c.post(url+'release/match',json=dict(mbid=remote['id'],confirm=third['confirm'])).status_code,200)

    def test_partial_article_survives_temporary_image_failure(self):
        from core.communication import Temporary
        from core.discovery import enrich
        c,url,remote=self.discovery_fixture()
        with patch('core.providers.request',side_effect=[{'count':1,'releases':[remote]},remote]):
            self.batch(c,'start')
        entity=self.store.one("SELECT entity FROM articles WHERE kind='artist'")['entity']
        with patch('core.providers.wikidata',return_value={'id':'Q1'}), patch(
                'core.providers.biography',return_value=('cs','Text','https://cs.wikipedia.org/')) as article, patch(
                'core.providers.portrait',side_effect=[Temporary('Commons','DNS',30),(b'photo',{})]):
            with self.assertRaises(Temporary):
                enrich(self.store,'artist',entity,True)
            self.assertTrue(any(x['source']=='Wikipedia' for x in c.get(url+'artist').json()['rows']))
            self.assertEqual(enrich(self.store,'artist',entity,True),'linked')
            article.assert_called_once()

    def test_external_confirmation_requires_fresh_evidence_and_preserves_links(self):
        from core.metadata_manager import Result
        c = self.app()
        (self.music/'A.flac').touch()
        self.index()
        release = self.store.one('SELECT release_id FROM identities')['release_id']
        base = '/api/v1/discovery/'
        confirm = base+'confirm/'+release+'/release/Discogs/'
        self.assertEqual(c.post(confirm+'123',json={}).status_code,409)
        with patch('core.metadata_manager.MetadataManager.search',return_value=[
            ('Discogs',Result('review',[dict(external_id='123',name='OST'),dict(external_id='456',name='Other')]))]):
            response = c.get(base+'candidates/'+release+'/release')
        self.assertEqual(response.status_code,200)
        self.assertEqual(c.post(confirm+'999',json={}).status_code,409)
        self.assertEqual(c.post(confirm+'123',json={}).status_code,200)
        self.assertEqual(c.post(confirm+'456',json={}).status_code,409)
        links = self.store.all('SELECT external_id,state FROM external_links')
        self.assertEqual([dict(x) for x in links],[dict(external_id='123',state='manual')])


    def test_optional_musicbrainz_starts_disabled_and_preserves_links(self):
        from core.metadata_adapters import configured_manager
        client=self.app(musicbrainz=False)
        endpoint='/api/v1/discovery/providers/MusicBrainz'
        self.assertNotIn('MusicBrainz',configured_manager(self.store).adapters)
        self.store.execute("INSERT INTO external_links VALUES('album','local','MusicBrainz','123','manual',1)")
        with patch('core.metadata_adapters.request_json') as send:
            self.assertEqual(client.post(endpoint+'/test',json={}).json()['state'],'disabled')
            self.assertEqual(client.post('/api/v1/info/t/album/search',json={}).status_code,409)
            self.assertEqual(client.post('/api/v1/discovery/recheck',json={}).status_code,409)
            send.assert_not_called()
        for enabled in (True,False):
            self.assertEqual(client.put(endpoint+'/enabled',json={'enabled':enabled}).status_code,200)
            self.assertEqual('MusicBrainz' in configured_manager(self.store).adapters,enabled)
        self.assertTrue(self.store.one("SELECT 1 FROM external_links WHERE provider='MusicBrainz'"))

    def test_suggest_without_mb_does_not_wait_on_no_matches(self):
        from core.discovery import identify
        from core.metadata_manager import MetadataManager,Result
        client,_,_=self.discovery_fixture()
        release=self.store.one('SELECT id FROM albums')['id']
        manager=MetadataManager({'iTunes':lambda *_:Result('missing')},{'iTunes':20})
        with patch('core.providers.search') as mb:
            self.assertEqual(identify(self.store,release,False,manager),'skipped')
            mb.assert_not_called()

    def test_album_scope_is_complete_and_preserves_identity(self):
        client,_,_=self.discovery_fixture()
        original=self.store.all('SELECT * FROM identities ORDER BY track_id')
        ids=[r['track_id'] for r in original]
        body=dict(album_scope=original[0]['album_id'],ids=ids,changes={'album':'New record','genre':'Jazz'})
        endpoint='/api/v1/manage/edit'
        self.assertEqual(client.post(endpoint,json=dict(body,ids=ids[:1])).status_code,409)
        token=client.post(endpoint,json=body).json()['token']
        self.assertEqual(client.post(endpoint,json=dict(body,confirm=token)).status_code,200)
        self.assertEqual(self.store.all('SELECT * FROM identities ORDER BY track_id'),original)
        self.assertEqual(self.store.one("SELECT count(*) n FROM tracks WHERE album='New record' AND genre='Jazz'")['n'],2)
        self.assertEqual(client.post(endpoint,json=dict(body,confirm=token)).status_code,409)
