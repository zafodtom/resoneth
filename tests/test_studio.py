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
        self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],2)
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
        c.execute('PRAGMA user_version=3')
        with self.assertRaises(RuntimeError):
            Store(self.path)

    def app(self):
        app = create_app(self.path,self.music)
        self.store = app.state.store
        client = TestClient(app,headers=HEADERS)
        self.addCleanup(client.close)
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
        album = page(view='albums',q='pisen')['items'][0]
        self.assertEqual((album['editions'],album['compilation'],album['soundtrack']),(2,1,1))
        releases = page(view='releases',album=album['id'])
        disc = next(r for r in releases['items'] if r['discs']==2)
        self.assertTrue(disc['dr_conflict'])
        self.assertIsNone(disc['album_dr'])
        track = page(release=disc['id'],sort='disc',limit=1,offset=1)['items'][0]
        self.assertEqual(track['disc'],2)
        self.assertEqual(page(status='issues')['total'],3)
        self.assertEqual(c.put(API+'genres',json={'alias':'Art Rock','main':'Rock','sub':'Art'}).status_code,200)
        self.assertEqual(page(genre='Rock')['total'],3)
        self.assertEqual(self.index(full=True),'completed')
        detail = c.get(API+'tracks/'+track['id']).json()
        self.assertEqual(detail['raw_tags']['genre'],'Art Rock; Pop')
        self.assertIn({'main':'Rock','sub':'Art'},detail['genres'])
        self.assertEqual(c.get(API+'overview').json()['albums'],1)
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

    def test_tag_sources(self):
        from types import SimpleNamespace
        audio = SimpleNamespace(tags={'TXXX:DYNAMIC RANGE':['DR12'],'TXXX:ALBUM DYNAMIC RANGE':['11'],
            'TPE1':['Artist'],'TRCK':['2/10'],'TCON':['Metal','Rock']},info=SimpleNamespace(length=123))
        with patch.dict('sys.modules',mutagen=SimpleNamespace(File=lambda file:audio)):
            data=read_tags(Path('Song.dsf'),'Band/Album/Song.dsf')
        self.assertEqual((data['dr'],data['album_dr'],data['track']),('DR12','11',2))
        self.assertEqual(data['raw_tags']['title'],'')
        self.assertEqual(data['title'],'Song')
