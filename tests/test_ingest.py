"""Isolated alpha.13 fixtures. No real library, provider or player needed."""
import json
import shutil
import sqlite3
import subprocess
import struct
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi import HTTPException
from fastapi.testclient import TestClient
from core.db import Store,uid
from core.ingest import Ingest,Revision,Analyze,Edit,Preview,Confirm,Group,ProviderSearch,ProviderDetail,ProviderSelect,CoverChoice,LyricsRequest,read_metadata
from core.ingest_shared import reserved_path,safe_path,file_hash,rename_noreplace
from core.library import scan
from core.main import create_app
from core.backup import snapshot,restore
from core.metadata_manager import MetadataManager,Result
from worker import ingest as worker
from worker.analysis import analyze

def tags(file,rel):
    raw=dict(albumartist='Fixture artist',artist='Fixture artist',album='Fixture album',title='Tone',
        date='2001',originaldate='2001',tracknumber='1',tracktotal='1',discnumber='1',disctotal='1',genre='Test')
    return dict(raw_tags=raw,title=raw['title'],artist=raw['artist'],album=raw['album'],
        album_artist=raw['albumartist'],genre=raw['genre'],disc=1,track=1,duration=0.1,
        sample_rate=44100,bits=16,channels=1,codec='FLAC',dr='07',album_dr='08',discs=1,embedded=False)

class ImportFixture(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.music=self.root/'music';self.music.mkdir()
        self.requests=self.root/'req';self.requests.mkdir()
        self.results=self.root/'res';self.results.mkdir()
        self.incoming=self.music/'_nove'/'fixture';self.incoming.mkdir(parents=True)
        self.source=self.incoming/'tone.flac'
        self.store=Store(self.root/'db')
        self.clock=time.time()
        self.ingest=Ingest(self.store,self.music,self.requests,self.results,clock=lambda:self.clock)
    def heartbeat(self):
        from core.ingest_shared import atomic_json
        atomic_json(self.results/'heartbeat.json',dict(version=1,at=self.clock))
    def discover(self):
        self.ingest.discover();self.clock+=62
        with patch('core.ingest.read_tags',tags):self.ingest.discover()
        self.heartbeat()
        return self.ingest.draft(self.ingest.list()[0]['id'])
    def tone(self):
        if not shutil.which('ffmpeg'):self.skipTest('ffmpeg unavailable')
        subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i','sine=frequency=997:sample_rate=44100:duration=0.1',
                        '-c:a','flac',str(self.source)],check=True)
    def ready(self):
        self.tone()
        d=self.discover()
        d=self.ingest.analyze(d['id'],Analyze(revision=d['revision'],deep=True))
        worker.run_once(self.music,self.requests,self.results)
        self.ingest.tick()
        d=self.ingest.draft(d['id']);self.heartbeat()
        p=self.ingest.preview(d['id'],Preview(revision=d['revision']))
        self.assertEqual(p['blockers'],[])
        return d,p
    def confirm(self,d,p):
        return self.ingest.confirm(d['id'],Confirm(revision=d['revision'],hash=p['hash'],confirm=True))
    def test_pre_v8_preview_requires_refresh_before_first_publication(self):
        from core.ingest_shared import signature
        from fastapi import HTTPException
        draft,plan=self.ready()
        store=self.ingest.store
        old=json.loads(store.one('SELECT payload FROM import_plans')['payload'])
        del old['people']
        digest=signature(old)
        store.execute('UPDATE import_plans SET hash=?,payload=?',(digest,json.dumps(old)))
        with self.assertRaises(HTTPException) as error:self.confirm(draft,dict(hash=digest))
        self.assertEqual(error.exception.status_code,409)
        self.assertFalse(store.one('SELECT 1 FROM import_jobs'))
        fresh=self.ingest.preview(draft['id'],Preview(revision=draft['revision']))
        job=self.confirm(draft,fresh)
        self.assertEqual(job['id'],self.confirm(draft,fresh)['id'])

    def step_publish(self):
        self.ingest.tick();worker.run_once(self.music,self.requests,self.results)
        self.ingest.tick()
    def test_automatic_once_and_precise_year(self):
        self.tone()
        d=self.discover()
        f=d['payload']['files'][0]
        f['effective']['date']=f['original']['date']='2001-02-03'
        self.ingest.save(d,d['payload'],'draft')
        d=self.ingest.edit(d['id'],Edit(revision=d['revision'],files={f['path']:{'tags':{'date':'2001'}}}))
        self.assertEqual(d['payload']['files'][0]['effective']['date'],'2001-02-03')
        with self.assertRaises(HTTPException):
            self.ingest.edit(d['id'],Edit(revision=d['revision'],files={f['path']:{'tags':{'date':'2024-06'}}}))
        self.ingest.prepare_next()
        with patch('worker.ingest.analyze',side_effect=AssertionError('unexpected decode')):
            worker.run_once(self.music,self.requests,self.results)
        self.ingest.tick()
        self.ingest.prepare_next()
        self.assertEqual(self.ingest.draft(d['id'])['state'],'draft')
        self.assertEqual(len(list(self.requests.glob('*.analyze.json'))),1)

    def test_cue_mapping_and_video_opt_in(self):
        from core.ingest_shared import cue_bytes,default_selected,classify
        self.assertFalse(default_selected('a.mkv'))
        self.assertEqual(classify('a.mkv'),'video')
        files=[dict(role='audio',source='_nove/A/CD1/song.flac',dest='CD1/01 - Song.flac')]
        cue='_nove/A/album.cue'
        self.assertEqual(cue_bytes(b'FILE "CD1/song.flac" WAVE\r\n',cue,files),
                         b'FILE "CD1/01 - Song.flac" WAVE\r\n')
        for ref in ('../song.flac','/song.flac','missing.flac'):
            with self.assertRaises(ValueError):cue_bytes(f'FILE "{ref}" WAVE'.encode(),cue,files)

    def test_reserved_and_path_no_clobber(self):
        self.assertTrue(reserved_path('Band/_IMPORT/1.flac'))
        self.assertFalse(reserved_path('Band/_Singles/1.flac'))
        self.source.write_bytes(b'fixture')
        for d in ('_import','_nahrazene','_Data','_Singles'):
            (self.music/d).mkdir();(self.music/d/'1.flac').write_bytes(d.encode())
        self.store.execute("INSERT INTO jobs(id,state,started) VALUES('scan','running',1)")
        scan(self.store,self.music,'scan',read=tags)
        self.assertEqual(self.store.all('SELECT path FROM tracks'),[dict(path='_Singles/1.flac')])
        target=self.music/'existing';target.mkdir();stage=self.music/'stage';stage.mkdir()
        with self.assertRaises(OSError):rename_noreplace(stage,target)
        self.assertTrue(stage.is_dir());self.assertTrue(target.is_dir())
        with self.assertRaises(ValueError):safe_path(self.music,'../outside')
        (self.music/'link').symlink_to(self.root,target_is_directory=True)
        with self.assertRaises(ValueError):safe_path(self.music,'link')
    def test_discovery_version_and_split(self):
        self.source.write_bytes(b'x')
        other=self.incoming/'two.flac';other.write_bytes(b'y')
        self.ingest.discover()
        d=self.ingest.list()[0];self.assertEqual(d['state'],'stabilizing')
        other.write_bytes(b'zmore')
        self.clock+=62
        self.ingest.discover()
        self.assertTrue(any(x['state']=='stabilizing' for x in self.ingest.list()))
        self.clock+=62
        with patch('core.ingest.read_tags',tags):self.ingest.discover()
        d=next(x for x in self.ingest.list() if x['state']=='draft')
        new=self.ingest.split(d['id'],Group(revision=d['revision'],paths=['_nove/fixture/two.flac']))
        self.assertEqual(len(new['payload']['files']),1)
        self.assertEqual(len(self.ingest.draft(d['id'])['payload']['files']),1)
        with self.assertRaises(HTTPException):self.ingest.edit(d['id'],Edit(revision=d['revision'],files={}))
        self.assertEqual(self.store.all('SELECT id FROM tracks'),[])
    def test_add_and_restart_preserves_existing_links(self):
        d,p=self.ready();orig=file_hash(self.source)
        self.assertEqual(p['dynamic_range']['measured'],1)
        self.assertEqual(p['dynamic_range']['value'],d['payload']['files'][0]['analysis']['dynamic_range']['value'])
        self.assertTrue(self.store.one("SELECT 1 FROM import_analysis WHERE method='resoneth-dr-v2'"))
        job=self.confirm(d,p)
        self.assertEqual(self.confirm(d,p)['id'],job['id'])
        self.step_publish()
        self.assertEqual(self.store.one('SELECT state FROM import_jobs')['state'],'publishing')
        # Successful publication, then a simulated Core restart before catalog commit.
        worker.run_once(self.music,self.requests,self.results)
        self.assertEqual(self.store.all('SELECT id FROM tracks'),[])
        restarted=Ingest(Store(self.root/'db'),self.music,self.requests,self.results,clock=lambda:self.clock)
        with patch('core.ingest.read_tags',tags):restarted.tick();restarted.tick()
        row=self.store.one('SELECT * FROM tracks')
        self.assertEqual(row['title'],'Tone')
        self.assertEqual(self.store.one('SELECT state FROM import_jobs')['state'],'completed')
        self.assertEqual(file_hash(self.source),orig)
        self.assertEqual(file_hash(self.music/row['path']),orig)
        self.assertEqual(self.store.all('PRAGMA foreign_key_check'),[])
        the_id=row['id']
        self.store.execute('INSERT INTO preferences VALUES(?,1)',(the_id,))
        self.store.execute("INSERT INTO jobs(id,state,started) VALUES('after','running',1)")
        scan(self.store,self.music,'after',read=tags,full=True)
        self.assertEqual(self.store.one('SELECT id FROM tracks')['id'],the_id)
        self.assertEqual(self.store.one('SELECT value FROM preferences WHERE track_id=?',(the_id,))['value'],1)
        self.assertEqual(self.store.one('SELECT count(*) n FROM import_receipts')['n'],1)
    def test_add_does_not_change_preexisting_user_links(self):
        old=self.music/'Existing'/'Existing album'/'1.flac'
        old.parent.mkdir(parents=True);old.write_bytes(b'old fixture')
        def old_tags(file,rel):
            t=tags(file,rel);t.update(album='Existing album',artist='Existing artist',album_artist='Existing artist')
            t['raw_tags'].update(album=t['album'],artist=t['artist'],albumartist=t['album_artist'])
            return t
        self.store.execute("INSERT INTO jobs(id,state,started) VALUES('before','running',1)")
        scan(self.store,self.music,'before',read=old_tags)
        t=self.store.one('SELECT id FROM tracks')['id']
        with self.store.connect() as c:
            c.execute("INSERT INTO devices VALUES('dev','fixture','Fixture','hash',1)")
            c.execute("INSERT INTO queues(device_id,revision,cursor) VALUES('dev',7,0)")
            c.execute("INSERT INTO queue_entries VALUES('entry','dev',0,?)",(t,))
            c.execute("INSERT INTO history VALUES('event','dev',?,'entry',7,1,2,1,10,'stop')",(t,))
            c.execute("INSERT INTO preferences VALUES(?,1)",(t,))
            c.execute("INSERT INTO playlists(id,name,revision) VALUES('list','Fixture',3)")
            c.execute("INSERT INTO playlist_items(id,playlist_id,position,track_id) VALUES('item','list',0,?)",(t,))
        tables=('devices','queues','queue_entries','history','preferences','playlists','playlist_items')
        snapshot={table:self.store.all('SELECT * FROM '+table) for table in tables}
        d,p=self.ready();self.confirm(d,p);self.step_publish();worker.run_once(self.music,self.requests,self.results)
        with patch('core.ingest.read_tags',tags):self.ingest.tick()
        self.assertEqual(self.store.one('SELECT state FROM import_jobs')['state'],'completed')
        self.assertEqual(self.store.one('SELECT count(*) n FROM tracks')['n'],2)
        self.assertEqual(snapshot,{table:self.store.all('SELECT * FROM '+table) for table in tables})
        self.assertEqual(old.read_bytes(),b'old fixture')
        self.assertEqual(self.store.all('PRAGMA foreign_key_check'),[])

    def test_dsf_structural_analysis_is_not_write_validation(self):
        # Canonical synthetic, one padded channel block, not a protected recording.
        payload=b'\x69'*4096
        fmt=b'fmt '+struct.pack('<QIIIIIIQII',52,1,0,1,1,2822400,1,80,4096,0)
        data=b'data'+struct.pack('<Q',12+len(payload))+payload
        size=28+len(fmt)+len(data)
        source=self.incoming/'tone.dsf'
        source.write_bytes(b'DSD '+struct.pack('<QQQ',28,size,0)+fmt+data)
        result=analyze(source)
        self.assertEqual(result['integrity'],'structural_only')
        self.assertEqual(result['samples'],80)
        self.assertEqual(result['dr_state'],'unverified')
        self.assertIn('dsd_data_sha256',result)
        source.write_bytes(source.read_bytes()[:-1])
        self.assertEqual(analyze(source)['integrity'],'structural_unverified')

    def test_changed_source_and_replacement_blocked(self):
        d,p=self.ready()
        r=self.ingest.preview(d['id'],Preview(revision=d['revision'],action='replace'))
        self.assertTrue(r['blockers'])
        with self.assertRaises(HTTPException):self.confirm(d,r)
        p=self.ingest.preview(d['id'],Preview(revision=d['revision']))
        self.source.write_bytes(b'changed')
        with self.assertRaises(HTTPException):self.confirm(d,p)
        self.assertEqual(self.store.all('SELECT id FROM import_jobs'),[])
    def test_scan_reservation_and_explicit_recovery(self):
        d,p=self.ready();job=self.confirm(d,p);self.step_publish()
        self.assertTrue(self.store.one('SELECT 1 FROM import_reservations'))
        with self.assertRaises(ValueError):snapshot(self.root/'db',self.root/'blocked')
        worker.run_once(self.music,self.requests,self.results)
        with patch('core.ingest.read_tags',side_effect=ValueError('forced failure')):self.ingest.tick()
        self.assertEqual(self.store.one('SELECT state FROM import_jobs')['state'],'recovery_required')
        self.assertTrue((self.music/p['target']).is_dir())
        self.ingest.recover(job['id'],Confirm(revision=d['revision'],hash=p['hash'],confirm=True))
        self.ingest.tick();worker.run_once(self.music,self.requests,self.results);self.ingest.tick()
        self.assertEqual(self.store.one('SELECT state FROM import_jobs')['state'],'rolled_back')
        self.assertFalse((self.music/p['target']).exists())
        self.assertTrue((self.music/'_import'/job['id']).is_dir())
        self.assertTrue(self.source.exists())
        self.assertEqual(self.store.all('SELECT * FROM tracks'),[])
        self.assertEqual(self.store.all('SELECT * FROM import_reservations'),[])
    def test_cancel_before_publication(self):
        d,p=self.ready();job=self.confirm(d,p)
        self.ingest.cancel_job(job['id'],Confirm(revision=d['revision'],hash=p['hash'],confirm=True))
        self.ingest.tick();worker.run_once(self.music,self.requests,self.results);self.ingest.tick()
        self.assertEqual(self.store.one('SELECT state FROM import_jobs')['state'],'cancelled')
        self.assertFalse((self.music/p['target']).exists())
    def test_provider_disabled_and_no_raw_persist(self):
        self.source.write_bytes(b'x');d=self.discover()
        self.ingest.manager=MetadataManager({'iTunes':lambda op,row:Result('review',[dict(external_id='123',name='Candidate',detail='Ephemeral evidence')])},{'iTunes':60})
        hits=self.ingest.provider_search(d['id'],ProviderSearch(revision=d['revision'],provider='iTunes'))
        self.assertEqual(hits['hits'][0]['external_id'],'123')
        selected=self.ingest.provider_select(d['id'],ProviderSelect(revision=d['revision'],token=hits['token'],external_id='123'))
        self.assertEqual(selected['payload']['links'],[dict(provider='iTunes',external_id='123')])
        self.assertNotIn('Ephemeral evidence',json.dumps(selected))
        self.assertEqual(self.store.all('SELECT * FROM external_links'),[])
    def test_v6_migration_and_backup(self):
        from core.catalog import V2,V3,V4,V5,V6
        from core.db import SCHEMA
        db=self.root/'legacy'
        with sqlite3.connect(db) as c:
            c.executescript(SCHEMA+V2+V3+V4+V5+V6+'ALTER TABLE sources DROP COLUMN original;ALTER TABLE edits DROP COLUMN value;PRAGMA user_version=6;')
        self.store=Store(db)
        self.assertEqual(self.store.one('PRAGMA user_version')['user_version'],8)
        self.assertTrue(list(self.root.glob('legacy.v6-*.sqlite')))
        snapshot(db,self.root/'snapshot');restore(self.root/'snapshot',self.root/'restored')
        self.assertEqual(Store(self.root/'restored'/'resoneth.sqlite').one('PRAGMA user_version')['user_version'],8)
    def test_flac_integrity_and_corruption(self):
        self.tone();r=analyze(self.source)
        self.assertEqual(r['integrity'],'verified')
        self.assertEqual(r['decoded_md5'],r['md5']);self.assertEqual(r['dr_state'],'unverified')
        data=self.source.read_bytes();self.source.write_bytes(data[:-20])
        self.assertNotEqual(analyze(self.source)['integrity'],'verified')
    def test_disabled_api_lan_guard(self):
        client=TestClient(create_app(self.root/'api',self.music),headers={'X-Resoneth':'1'})
        self.assertFalse(client.get('/api/v1/import/status').json()['configured'])
        self.assertEqual(client.get('/api/v1/health').json()['schema'],8)
        self.assertEqual(client.post('/api/v1/import/discover',json={},headers={'X-Resoneth':'0'}).status_code,403)

    def test_actual_tag_edit_through_full_additive_workflow(self):
        try:
            from mutagen.flac import FLAC
        except ImportError:self.skipTest('mutagen unavailable locally')
        self.tone()
        source=FLAC(self.source)
        for key,value in tags(self.source,'')['raw_tags'].items():source[key]=[value]
        source['custom-fixture-tag']=['preserve'];source.save()
        before=file_hash(self.source);pcm=analyze(self.source)['pcm_sha256']
        self.ingest.discover();self.clock+=62;self.ingest.discover();self.heartbeat()
        d=self.ingest.draft(self.ingest.list()[0]['id'])
        d=self.ingest.edit(d['id'],Edit(revision=d['revision'],files={'_nove/fixture/tone.flac':{'tags':{'title':'New fixture title'}}}))
        d=self.ingest.analyze(d['id'],Analyze(revision=d['revision'],deep=True))
        worker.run_once(self.music,self.requests,self.results);self.ingest.tick()
        d=self.ingest.draft(d['id']);self.heartbeat()
        plan=self.ingest.preview(d['id'],Preview(revision=d['revision']))
        self.assertEqual(plan['blockers'],[])
        self.confirm(d,plan)
        with patch('worker.ingest.analyze',side_effect=AssertionError('unexpected decode')):
            self.step_publish()
            worker.run_once(self.music,self.requests,self.results);self.ingest.tick()
        self.assertEqual(self.store.one('SELECT state FROM import_jobs')['state'],'completed')
        row=self.store.one('SELECT path,title FROM tracks')
        self.assertEqual(row['title'],'New fixture title')
        final=self.music/row['path']
        self.assertEqual(FLAC(final)['custom-fixture-tag'],['preserve'])
        self.assertEqual(FLAC(final)['DYNAMIC RANGE'],[str(plan['dynamic_range']['value'])])
        self.assertEqual(FLAC(final)['ALBUM DYNAMIC RANGE'],[str(plan['dynamic_range']['value'])])
        self.assertEqual(analyze(final)['pcm_sha256'],pcm)
        self.assertEqual(file_hash(self.source),before)
        self.assertEqual(FLAC(self.source)['title'],['Tone'])

    def test_quick_preparation_never_decodes_tagged_source(self):
        from worker.analysis import inspect_flac
        self.tone();d=self.discover()
        self.ingest.analyze(d['id'],Analyze(revision=d['revision']))
        with patch('worker.ingest.analyze',side_effect=AssertionError('unexpected decode')):
            worker.run_once(self.music,self.requests,self.results);self.ingest.tick()
            d=self.ingest.draft(d['id']);self.heartbeat()
            proof=d['payload']['files'][0]['analysis']
            self.assertEqual(proof['integrity'],'encoded_only')
            self.assertNotIn('pcm_sha256',proof)
            self.assertEqual(proof['payload'],inspect_flac(self.source)['payload'])
            p=self.ingest.preview(d['id'],Preview(revision=d['revision']))
            self.assertEqual(p['blockers'],[])
            self.assertTrue(any('bez ověření dekódovatelnosti' in w for w in p['warnings']))
            job=self.confirm(d,p);self.step_publish()
            worker.run_once(self.music,self.requests,self.results)
            with patch('core.ingest.read_tags',tags):self.ingest.tick()
        receipt=json.loads(self.store.one('SELECT published FROM import_receipts WHERE job_id=?',(job['id'],))['published'])
        self.assertEqual(receipt['files'][0]['analysis']['verification'],'identical_encoded_frames')

    def test_optional_deep_analysis_after_quick(self):
        self.tone();d=self.discover()
        self.ingest.analyze(d['id'],Analyze(revision=d['revision']))
        worker.run_once(self.music,self.requests,self.results);self.ingest.tick()
        d=self.ingest.draft(d['id']);self.heartbeat()
        self.ingest.analyze(d['id'],Analyze(revision=d['revision'],deep=True))
        worker.run_once(self.music,self.requests,self.results);self.ingest.tick()
        self.assertEqual(self.ingest.draft(d['id'])['payload']['files'][0]['analysis']['integrity'],'verified')

    def test_missing_dr_is_planned_without_overwriting_existing(self):
        d,p=self.ready()
        self.assertNotIn('DYNAMIC RANGE',p['files'][0]['changes'])
        self.assertNotIn('ALBUM DYNAMIC RANGE',p['files'][0]['changes'])
        data=d['payload'];data['files'][0]['technical']['dr']=None
        data['files'][0]['technical']['album_dr']=None
        self.ingest.save(d,data,'draft',d['revision']+1);d=self.ingest.draft(d['id'])
        p=self.ingest.preview(d['id'],Preview(revision=d['revision']))
        self.assertEqual(p['files'][0]['changes']['DYNAMIC RANGE'],str(p['dynamic_range']['value']))
        self.assertEqual(p['files'][0]['changes']['ALBUM DYNAMIC RANGE'],str(p['dynamic_range']['value']))
        d['payload']['files'][0]['effective']['tracktotal']='2'
        self.ingest.save(d,d['payload'],'draft',d['revision']+1);d=self.ingest.draft(d['id'])
        p=self.ingest.preview(d['id'],Preview(revision=d['revision']))
        self.assertIn('DYNAMIC RANGE',p['files'][0]['changes'])
        self.assertNotIn('ALBUM DYNAMIC RANGE',p['files'][0]['changes'])

    def test_confirmed_import_does_not_decode_again(self):
        d,p=self.ready()
        original=file_hash(self.source)
        job=self.confirm(d,p)
        with patch('worker.ingest.analyze',side_effect=AssertionError('unexpected decode')):
            self.step_publish()
            worker.run_once(self.music,self.requests,self.results)
            with patch('core.ingest.read_tags',tags):self.ingest.tick()
        self.assertEqual(self.store.one('SELECT state FROM import_jobs')['state'],'completed')
        receipt=json.loads(self.store.one('SELECT published FROM import_receipts WHERE job_id=?',(job['id'],))['published'])
        self.assertEqual(receipt['files'][0]['analysis']['verification'],'prior_pcm_identical_frames')
        self.assertGreaterEqual(receipt['stage_seconds'],0)
        self.assertEqual(file_hash(self.source),original)

    def test_repeat_analysis_reuses_verified_identical_source(self):
        d,p=self.ready()
        first=d['payload']['files'][0]['analysis']
        self.ingest.analyze(d['id'],Analyze(revision=d['revision'],deep=True))
        with patch('worker.ingest.analyze',side_effect=AssertionError('unexpected decode')):
            worker.run_once(self.music,self.requests,self.results)
            self.ingest.tick()
        fresh=self.ingest.draft(d['id'])
        self.assertEqual(fresh['payload']['files'][0]['analysis'],first)

    def test_changed_frames_during_tagging_are_rejected(self):
        d,p=self.ready()
        job=self.confirm(d,p)
        def corrupt(path,changes):
            raw=path.read_bytes()
            path.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        # Force the tag-only path on a valid analyzed file.
        plan=dict(p,files=[dict(p['files'][0],changes={'title':'Fixture'})])
        req=dict(id=job['id'],epoch=job['epoch'],hash=job['plan_hash'],plan=plan)
        with patch('worker.ingest.write_tags',side_effect=corrupt):
            with self.assertRaisesRegex(ValueError,'Audio changed'):
                worker.stage(self.music,req,self.results/'test.journal.json')
        self.assertFalse((self.music/p['target']).exists())

    def test_tag_edit_preserves_audio_and_unknown_metadata(self):
        try:
            from mutagen.flac import FLAC
        except ImportError:self.skipTest('mutagen unavailable locally')
        from worker.ingest import write_tags
        self.tone()
        f=FLAC(self.source);f['custom-field']=['one','two'];f['DYNAMIC RANGE']=['07'];f['replaygain_track_gain']=['-4.00 dB'];f.save()
        before=analyze(self.source)
        write_tags(self.source,{'title':'Edited fixture','originaldate':'2000','DYNAMIC RANGE':'12','ALBUM DYNAMIC RANGE':'09'})
        after=analyze(self.source);f=FLAC(self.source)
        self.assertEqual(before['pcm_sha256'],after['pcm_sha256'])
        self.assertEqual(before['payload'],after['payload'])
        self.assertEqual(f['custom-field'],['one','two'])
        self.assertEqual(f['DYNAMIC RANGE'],['07'])
        self.assertEqual(f['ALBUM DYNAMIC RANGE'],['09'])
        self.assertEqual(f['replaygain_track_gain'],['-4.00 dB'])
        self.assertEqual(f['title'],['Edited fixture'])

    def test_artwork_addition_without_replacing_album(self):
        old=self.music/'Existing'/'Album'/'1.flac'
        old.parent.mkdir(parents=True);old.write_bytes(b'old fixture')
        self.store.execute("INSERT INTO jobs(id,state,started) VALUES('before','running',1)")
        scan(self.store,self.music,'before',read=tags)
        existing=self.store.all('SELECT * FROM tracks')
        release=self.store.one('SELECT id FROM albums')['id']
        booklet=self.incoming/'booklet.pdf';booklet.write_bytes(b'%PDF-fixture')
        self.tone();d=self.discover()
        self.ingest.analyze(d['id'],Analyze(revision=d['revision'],deep=True))
        worker.run_once(self.music,self.requests,self.results);self.ingest.tick()
        d=self.ingest.draft(d['id']);self.heartbeat()
        body=Preview(revision=d['revision'],action='materials',release_id=release)
        plan=self.ingest.preview(d['id'],body)
        self.assertEqual(plan['blockers'],[])
        self.assertEqual(plan['target'],'Existing/Album/Artwork')
        self.confirm(d,plan)
        with patch('worker.ingest.analyze',side_effect=AssertionError('unexpected decode')):
            self.step_publish()
            worker.run_once(self.music,self.requests,self.results);self.ingest.tick()
        self.assertEqual(self.store.one('SELECT state FROM import_jobs')['state'],'completed')
        self.assertEqual(self.store.all('SELECT * FROM tracks'),existing)
        self.assertEqual((old.parent/'Artwork'/'booklet.pdf').read_bytes(),booklet.read_bytes())
        self.assertEqual(old.read_bytes(),b'old fixture')

    def test_identical_foreign_tree_must_not_be_rolled_back(self):
        d,p=self.ready();job=self.confirm(d,p);self.step_publish()
        worker.run_once(self.music,self.requests,self.results)
        target=self.music/p['target'];saved=self.music/'original'
        target.rename(saved);shutil.copytree(saved,target)
        with patch('core.ingest.read_tags',tags):self.ingest.tick()
        self.assertEqual(self.store.one('SELECT state FROM import_jobs')['state'],'recovery_required')
        self.ingest.recover(job['id'],Confirm(revision=d['revision'],hash=p['hash'],confirm=True))
        self.ingest.tick();worker.run_once(self.music,self.requests,self.results);self.ingest.tick()
        self.assertTrue(target.is_dir());self.assertTrue(saved.is_dir())
        self.assertEqual(self.store.one('SELECT error FROM import_jobs')['error'],'rollback_unverified')
        self.assertTrue(self.store.one('SELECT 1 FROM import_reservations'))

    def test_explicit_brainz_fields_with_provenance(self):
        self.source.write_bytes(b'x');d=self.discover();key=uid()
        self.ingest.manager=MetadataManager({'MusicBrainz':lambda op,row:Result('review',
            [dict(mbid=key,name='Other title',year='1998',credit='Other artist')])},{'MusicBrainz':30})
        hits=self.ingest.provider_search(d['id'],ProviderSearch(revision=d['revision'],provider='MusicBrainz'))
        result=self.ingest.provider_select(d['id'],ProviderSelect(revision=d['revision'],token=hits['token'],
            external_id=key,fields=['album','date'],missing_only=False))
        item=result['payload']['files'][0]
        self.assertEqual(item['effective']['date'],'1998')
        self.assertEqual(item['original']['date'],'2001')
        self.assertEqual(item['effective']['albumartist'],'Fixture artist')
        self.assertEqual(item['provenance']['album']['external_id'],key)
        self.assertEqual(self.source.read_bytes(),b'x')

    def test_external_track_selection_and_manual_protection(self):
        self.source.write_bytes(b'x');d=self.discover();release=uid();recording=uid()
        path=d['payload']['files'][0]['path']
        d=self.ingest.edit(d['id'],Edit(revision=d['revision'],files={path:{'tags':{'title':'Manual title','artist':''}}}))
        clock=[0];calls=[]
        def adapter(op,row):
            calls.append(op)
            if op=='release':return Result('review',[dict(external_id=release,name='Candidate')])
            return Result('ready',dict(name='Candidate',label='Label',positions=[
                dict(disc=1,track=1,title='External title',artist='External artist',seconds=.1,external_id=recording)]))
        self.ingest.manager=MetadataManager({'MusicBrainz':adapter},{'MusicBrainz':60},clock=lambda:clock[0])
        hits=self.ingest.provider_search(d['id'],ProviderSearch(revision=d['revision'],provider='MusicBrainz'))
        request=ProviderDetail(revision=d['revision'],token=hits['token'],external_id=release)
        self.assertEqual(self.ingest.provider_detail(d['id'],request)['state'],'waiting')
        clock[0]=1
        detail=self.ingest.provider_detail(d['id'],request)
        self.assertEqual(detail['local'][0]['index'],0)
        self.assertEqual(self.ingest.provider_detail(d['id'],request),detail)
        self.assertEqual(calls,['release','compare'])
        d=self.ingest.provider_select(d['id'],ProviderSelect(**request.model_dump(),fields=['album','label'],
            tracks={path:dict(index=0,fields=['title','artist'],confirm_id=True)},confirm_id=False))
        item=d['payload']['files'][0]
        self.assertEqual(item['effective']['title'],'Manual title')
        self.assertEqual(item['effective']['artist'],'') # explicit manual deletion
        self.assertEqual(item['effective']['album'],'Fixture album')
        self.assertEqual(item['effective']['label'],'Label')
        self.assertEqual(item['recording_id'],recording)
        self.assertFalse(d['payload'].get('links'))
        self.assertEqual(self.source.read_bytes(),b'x')
        with self.assertRaises(HTTPException):self.ingest.provider_detail(d['id'],request)

    def completed_fixture(self):
        d,p=self.ready();job=self.confirm(d,p);self.step_publish()
        worker.run_once(self.music,self.requests,self.results)
        with patch('core.ingest.read_tags',tags):self.ingest.tick()
        self.assertEqual(self.ingest.job_detail(job['id'])['state'],'completed')
        self.heartbeat()
        return d,p,job

    def decision(self,job,mode):
        from core.ingest import SourceAction
        body=SourceAction(folder='_nove/fixture',mode=mode)
        preview=self.ingest.source_action(job['id'],body)
        self.ingest.source_action(job['id'],body.model_copy(update=dict(confirm=True,digest=preview['digest'])))
        worker.run_once(self.music,self.requests,self.results)
        self.ingest.finish_imports()

    def test_standard_detaches_and_closes(self):
        extra=self.incoming/'untouched.bin';extra.write_bytes(b'other')
        d,p,job=self.completed_fixture()
        self.ingest.finish_imports()
        self.assertFalse(self.ingest.list())
        self.assertFalse(self.store.all('SELECT * FROM import_jobs'))
        self.decision(job,'standard')
        self.assertFalse(self.source.exists())
        self.assertTrue(extra.exists())
        self.assertFalse(self.ingest.pending_sources())
        self.assertTrue(self.store.one('SELECT id FROM tracks'))
        self.assertFalse(self.store.all('PRAGMA foreign_key_check'))

    def test_changed_original_needs_new_force_preview(self):
        from core.ingest import SourceAction
        d,p,job=self.completed_fixture()
        self.ingest.finish_imports()
        self.source.write_bytes(b'changed')
        self.decision(job,'standard')
        self.assertTrue(self.source.exists())
        self.heartbeat()
        body=SourceAction(folder='_nove/fixture',mode='force')
        old=self.ingest.source_action(job['id'],body)
        self.source.write_bytes(b'replaced again')
        with self.assertRaises(HTTPException):
            self.ingest.source_action(job['id'],body.model_copy(update=dict(confirm=True,digest=old['digest'])))
        self.decision(job,'force')
        self.assertFalse(self.source.exists())
        self.assertFalse(self.ingest.pending_sources())

    def test_renamed_source_verifies_cache_before_reuse(self):
        d,p=self.ready()
        renamed=self.source.with_name('renamed.flac')
        self.source.rename(renamed)
        fresh=self.discover()
        self.assertNotEqual(d['id'],fresh['id'])
        self.assertNotIn('analysis',fresh['payload']['files'][0])
        self.ingest.prepare_next()
        with patch('worker.ingest.analyze',side_effect=AssertionError('unexpected decode')),patch('worker.ingest.inspect_flac',side_effect=AssertionError('unexpected inspection')):
            worker.run_once(self.music,self.requests,self.results)
        self.ingest.tick()
        item=self.ingest.draft(fresh['id'])['payload']['files'][0]
        self.assertEqual(item['analysis']['sha256'],file_hash(renamed))

    def test_multidisc_compilation_cue_lrc(self):
        from mutagen.flac import FLAC
        self.tone()
        for disc in (1,2):
            sub=self.incoming/f'CD{disc}';sub.mkdir()
            audio=sub/'song.flac';shutil.copyfile(self.source,audio)
            t=FLAC(audio)
            for k,v in dict(albumartist='Various Artists',artist=f'Guest {disc}',album='Fixture',
                            tracknumber='1',discnumber=str(disc),date='2005-09-10',title=f'Take {disc}').items():
                t[k]=[v]
            t['DYNAMIC RANGE']=['08'];t['ALBUM DYNAMIC RANGE']=['08'];t.save()
            (sub/'song.lrc').write_text(f'local {disc}')
        self.source.unlink()
        cue=self.incoming/'album.cue'
        cue.write_text('FILE "CD1/song.flac" WAVE\nFILE "CD2/song.flac" WAVE\n')
        self.ingest.discover();self.clock+=62;self.ingest.discover();self.heartbeat()
        key=self.ingest.list()[0]['id'];d=self.ingest.draft(key)
        d=self.ingest.edit(key,Edit(kind='compilation',revision=d['revision'],files={'_nove/fixture/album.cue':{'selected':True}}))
        self.ingest.prepare_next()
        for _ in range(3):
            worker.run_once(self.music,self.requests,self.results);self.ingest.tick()
        d=self.ingest.draft(key);self.heartbeat()
        p=self.ingest.preview(key,Preview(revision=d['revision']))
        self.assertFalse(p['blockers'])
        self.confirm(d,p);self.step_publish()
        worker.run_once(self.music,self.requests,self.results);self.ingest.tick()
        dest=self.music/p['target']
        self.assertEqual(len(self.store.all('SELECT id FROM tracks')),2)
        for disc in (1,2):
            rel=f'CD{disc}/01 - Guest {disc} - Take {disc}.flac'
            self.assertEqual(FLAC(dest/rel)['date'],['2005-09-10'])
            self.assertEqual((dest/rel).with_suffix('.lrc').read_text(),f'local {disc}')
            self.assertIn('"'+rel+'"',(dest/'album.cue').read_text())
        self.assertIn('CD1/song.flac',cue.read_text())

    def test_profile_selection_published_only_with_album(self):
        from core.ingest import ProfileQuery
        from PIL import Image
        portrait=self.incoming/'portrait.jpg'
        Image.new('RGB',(16,16),'red').save(portrait)
        d,_=self.ready()
        audio=next(f['path'] for f in d['payload']['files'] if f['role']=='audio')
        d=self.ingest.edit(d['id'],Edit(revision=d['revision'],files={'_nove/fixture/portrait.jpg':{'portrait':audio}}))
        query=ProfileQuery(revision=d['revision'],kind='artist',path=audio,qid='Q101')
        facts={'biography':dict(value='Fixture bio',language='cs',source='Wikipedia',url='https://example.org/',license='CC BY-SA 4.0')}
        with patch('core.selection.wikidata_text',return_value=({},facts,[])):
            preview=self.ingest.profile_query(d['id'],query)
        chosen=query.model_copy(update=dict(confirm=True,token=preview['token'],fields=['biography']))
        d=self.ingest.profile_query(d['id'],chosen)
        self.assertFalse(self.store.one("SELECT 1 FROM articles WHERE source='selected'"))
        self.assertFalse(self.store.one("SELECT 1 FROM external_links WHERE provider='Wikidata'"))
        p=self.ingest.preview(d['id'],Preview(revision=d['revision']))
        self.assertFalse(p['blockers'])
        self.confirm(d,p);self.step_publish()
        worker.run_once(self.music,self.requests,self.results)
        with patch('core.ingest.read_tags',tags):self.ingest.tick()
        record=self.store.one("SELECT data,entity FROM articles WHERE kind='artist' AND source='selected'")
        self.assertEqual(json.loads(record['data'])['biography'],'Fixture bio')
        meta=self.store.one('SELECT value FROM settings WHERE key=?',('provenance:artist:'+record['entity']+':cs:biography',))
        self.assertEqual(json.loads(meta['value'])['external_id'],'Q101')
        saved=self.store.one('SELECT value FROM settings WHERE key=?',('info-image:artist:'+record['entity'],))
        self.assertEqual(saved['value'],portrait.read_bytes())

    def test_explicit_discard_is_bound_to_draft_folder(self):
        from core.ingest import Discard
        self.tone()
        d=self.discover()
        body=Discard(revision=d['revision'])
        preview=self.ingest.discard(d['id'],body)
        self.assertTrue(self.source.exists())
        self.source.write_bytes(b'changed')
        with self.assertRaises(HTTPException):
            self.ingest.discard(d['id'],Discard(revision=d['revision'],confirm=True,hash=preview['digest']))
        preview=self.ingest.discard(d['id'],body)
        self.ingest.discard(d['id'],Discard(revision=d['revision'],confirm=True,hash=preview['digest']))
        worker.run_once(self.music,self.requests,self.results)
        self.ingest.finish_imports()
        self.assertFalse(self.incoming.exists())
        self.assertTrue((self.music/'_nove').is_dir())
        self.assertFalse(self.ingest.list())

    def test_old_failed_cleanup_is_not_replayed(self):
        from core.ingest import SourceAction
        d,p,job=self.completed_fixture()
        receipt=json.loads(self.store.one('SELECT published FROM import_receipts')['published'])
        receipt.pop('folders')
        self.store.execute('UPDATE import_receipts SET published=?',(json.dumps(receipt),))
        (self.results/(job['id']+'.cleanup-started')).touch()
        self.ingest.cleanup(job['id'],Confirm(revision=d['revision'],hash=p['hash'],confirm=True))
        worker.run_once(self.music,self.requests,self.results)
        self.ingest.finish_imports()
        info=self.ingest.job_detail(job['id'])
        self.assertTrue(info['legacy'])
        self.assertEqual(info['cleanup']['state'],'failed')
        self.heartbeat()
        with self.assertRaises(HTTPException):
            self.ingest.source_action(job['id'],SourceAction(folder='_nove/fixture',mode='force'))
        self.assertFalse(list(self.requests.glob('*.sources.json')))
        self.assertTrue(self.source.exists())

    def test_alpha19_preflight_same_schema_and_cleanup_guard(self):
        script=Path('scripts/alpha19-preflight.sh')
        subprocess.run(['sh','-n',str(script)],check=True)
        code=script.read_text(encoding='utf-8')
        self.assertIn("h['schema']==8 and h['version']=='0.9.0-alpha.18'",code)
        scope={'json':json}
        exec(code[code.index('def check_import_idle'):code.index('\ncheck_import_idle(src)')],scope)
        with self.store.connect() as db:
            scope['check_import_idle'](db)
            db.execute("INSERT INTO settings VALUES('pending-source:test',?)",(json.dumps({'request':{'id':'active'}}),))
            with self.assertRaises(SystemExit):scope['check_import_idle'](db)
            db.execute("DELETE FROM settings WHERE key='pending-source:test'")
            db.execute("INSERT INTO settings VALUES('retire-ipc:test','[]')")
            with self.assertRaises(SystemExit):scope['check_import_idle'](db)

    def test_preflight_blocks_inflight_cleanup_and_checks_restored_snapshot(self):
        script=Path('scripts/alpha16-preflight.sh')
        subprocess.run(['sh','-n',str(script)],check=True)
        code=script.read_text(encoding='utf-8')
        function=code[code.index('def check_import_idle'):code.index('\ncheck_import_idle(src)')]
        scope={'json':json}
        exec(function,scope)
        check=scope['check_import_idle']
        with self.store.connect() as db:
            check(db)
            for item in ({'request':{'id':'active'}},{'cleanup':{'state':'pending'}},{'cleanup':{'state':'failed'}}):
                db.execute("INSERT OR REPLACE INTO settings VALUES('pending-source:test',?)",(json.dumps(item),))
                with self.assertRaises(SystemExit):check(db)
            db.execute("DELETE FROM settings WHERE key='pending-source:test'")
            check(db)
        self.tone()
        draft=self.discover()
        for state in ('discarding','discard_failed'):
            self.store.execute('UPDATE import_drafts SET state=? WHERE id=?',(state,draft['id']))
            with sqlite3.connect(':memory:') as restored,self.store.connect() as db:
                db.backup(restored)
                with self.assertRaises(SystemExit):check(restored)

    def test_artwork_sample_preserves_original_dimensions_and_bytes(self):
        from PIL import Image
        image=self.incoming/'variant.png'
        Image.new('RGB',(140,120),'blue').save(image)
        raw=image.read_bytes()
        d,_=self.ready()
        info=next(f for f in d['payload']['files'] if f['role']=='artwork')['analysis']['picture']
        self.assertEqual((info['width'],info['height']),(140,120))
        self.assertEqual(info['sample'],'0000ff'*36)
        self.assertEqual(image.read_bytes(),raw)

    def interrupt_cleanup(self):
        _,plan,job=self.completed_fixture()
        self.ingest.finish_imports()
        original=self.source.read_bytes()
        unlink=worker.os.unlink
        def crash_at_source(name,*args,**kwargs):
            if isinstance(name,bytes) and name.startswith(b'.resoneth-') and 'dir_fd' in kwargs:
                raise SystemExit
            return unlink(name,*args,**kwargs)
        with patch('worker.ingest.os.unlink',crash_at_source):
            with self.assertRaises(SystemExit):self.decision(job,'standard')
        self.assertFalse(self.source.exists())
        self.assertTrue((self.music/plan['target']/plan['files'][0]['dest']).exists())
        return job,original

    def test_restart_after_private_rename_restores_without_deleting(self):
        job,original=self.interrupt_cleanup()
        worker.run_once(self.music,self.requests,self.results)
        self.ingest.finish_imports()
        result=self.ingest.job_detail(job['id'])['cleanup']
        self.assertEqual(result['error'],'InterruptedCleanup')
        self.assertEqual(result['files'][0]['recovery'],'restored')
        self.assertEqual(self.source.read_bytes(),original)
        self.heartbeat()  # run_once uses wall time, this fixture advances the Core clock
        self.decision(job,'force')
        self.assertFalse(self.source.exists())
        self.assertTrue(self.store.one('SELECT id FROM tracks'))

    def test_restart_never_replaces_new_source(self):
        job,original=self.interrupt_cleanup()
        self.source.write_bytes(b'new')
        worker.run_once(self.music,self.requests,self.results)
        self.ingest.finish_imports()
        result=self.ingest.job_detail(job['id'])['cleanup']
        self.assertEqual(result['files'][0]['recovery'],'conflict')
        self.assertEqual(self.source.read_bytes(),b'new')
        self.assertEqual(next(self.incoming.glob('.resoneth-*')).read_bytes(),original)

    def test_partial_unlink_restart_and_ipc_retirement(self):
        import os
        extra=self.incoming/'booklet.txt';extra.write_bytes(b'notes')
        d,p,job=self.completed_fixture()
        self.ingest.finish_imports()
        unlink=os.unlink
        failed=[]
        def interrupted(name,*args,**kwargs):
            if isinstance(name,bytes) and name.startswith(b'.resoneth-') and not failed:
                failed.append(name)
                raise PermissionError()
            return unlink(name,*args,**kwargs)
        with patch('worker.ingest.os.unlink',interrupted):self.decision(job,'standard')
        files=self.ingest.job_detail(job['id'])['cleanup']['files']
        self.assertEqual(sorted(f['state'] for f in files),['removed','retained'])
        self.assertEqual(len(list(self.incoming.iterdir())),1)
        self.ingest=Ingest(self.store,self.music,self.requests,self.results,clock=lambda:self.clock)
        self.heartbeat()
        self.decision(job,'force')
        self.assertFalse(list(self.incoming.iterdir()))
        self.ingest.finish_imports()
        worker.run_once(self.music,self.requests,self.results)
        self.ingest.finish_imports()
        self.assertFalse(list(self.requests.iterdir()))
        self.assertEqual([x.name for x in self.results.iterdir()],['heartbeat.json'])
        self.assertTrue(self.store.one('SELECT id FROM tracks'))

    def test_folder_rejects_aliases_then_removes_only_preview(self):
        from core.ingest import SourceAction
        d,p,job=self.completed_fixture()
        self.ingest.finish_imports()
        other=self.music/'_nove'/'other';other.mkdir()
        foreign=other/'keep.bin';foreign.write_bytes(b'protected')
        alias=self.incoming/'link'
        for method in (alias.symlink_to,alias.hardlink_to):
            method(foreign)
            with self.assertRaises(ValueError):
                self.ingest.source_action(job['id'],SourceAction(folder='_nove/fixture',mode='folder'))
            alias.unlink()
        (self.incoming/'extras').mkdir()
        (self.incoming/'extras'/'other.bin').write_bytes(b'excluded')
        self.decision(job,'folder')
        self.assertFalse(self.incoming.exists())
        self.assertEqual(foreign.read_bytes(),b'protected')
        self.assertTrue((self.music/p['target']/p['files'][0]['dest']).exists())

    def test_cleanup_explicit_and_never_excluded(self):
        excluded=self.incoming/'unknown.bin';excluded.write_bytes(b'leave')
        d,p,job=self.completed_fixture()
        self.assertTrue(self.source.exists())
        with self.assertRaises(HTTPException):self.ingest.cleanup(job['id'],Confirm(revision=d['revision'],hash=p['hash'],confirm=False))
        self.assertFalse((self.requests/(job['id']+'.cleanup.json')).exists())
        body=Confirm(revision=d['revision'],hash=p['hash'],confirm=True)
        self.assertEqual(self.ingest.cleanup(job['id'],body)['cleanup']['state'],'pending')
        self.assertTrue(self.source.exists())
        worker.run_once(self.music,self.requests,self.results)
        self.assertFalse(self.source.exists())
        self.assertEqual(excluded.read_bytes(),b'leave')
        self.assertTrue((self.music/p['target']/p['files'][0]['dest']).exists())
        self.assertEqual(self.ingest.cleanup(job['id'],body)['cleanup']['files'][0]['state'],'removed')
        worker.run_once(self.music,self.requests,self.results)
        self.assertEqual(excluded.read_bytes(),b'leave')

    def test_cleanup_retains_identical_replacement(self):
        d,p,job=self.completed_fixture()
        copy=self.incoming/'replacement'
        shutil.copy2(self.source,copy)
        copy.replace(self.source)
        self.ingest.cleanup(job['id'],Confirm(revision=d['revision'],hash=p['hash'],confirm=True))
        worker.run_once(self.music,self.requests,self.results)
        self.assertTrue(self.source.exists())
        self.assertEqual(self.ingest.job_detail(job['id'])['cleanup']['files'][0]['state'],'retained')

    def test_interrupted_cleanup_never_replays(self):
        d,p,job=self.completed_fixture()
        self.ingest.cleanup(job['id'],Confirm(revision=d['revision'],hash=p['hash'],confirm=True))
        (self.results/(job['id']+'.cleanup-started')).touch()
        worker.run_once(self.music,self.requests,self.results)
        self.assertTrue(self.source.exists())
        self.assertFalse(json.loads((self.results/(job['id']+'.cleanup.json')).read_text())['ok'])

    def test_import_defers_background_measurements(self):
        d,p=self.ready()
        self.confirm(d,p)
        with patch('core.ingest.dr_catalog.tick') as measure:
            self.ingest.tick()
            measure.assert_not_called()

    def test_cleanup_retains_changed_original(self):
        d,p,job=self.completed_fixture()
        self.source.write_bytes(b'new contents')
        self.ingest.cleanup(job['id'],Confirm(revision=d['revision'],hash=p['hash'],confirm=True))
        worker.run_once(self.music,self.requests,self.results)
        self.assertEqual(self.source.read_bytes(),b'new contents')
        self.assertEqual(self.ingest.job_detail(job['id'])['cleanup']['files'][0]['state'],'retained')

    def test_cleanup_retains_original_if_destination_changed(self):
        d,p,job=self.completed_fixture()
        (self.music/p['target']/p['files'][0]['dest']).write_bytes(b'changed')
        self.ingest.cleanup(job['id'],Confirm(revision=d['revision'],hash=p['hash'],confirm=True))
        worker.run_once(self.music,self.requests,self.results)
        self.assertTrue(self.source.exists())
        self.assertEqual(self.ingest.job_detail(job['id'])['cleanup']['state'],'failed')

    def test_png_policy_preserves_frames_and_original(self):
        from PIL import Image
        from mutagen.flac import FLAC
        from core.identity import fingerprint
        cover=self.incoming/'cover.png'
        Image.new('RGB',(16,16),'blue').save(cover)
        d,_=self.ready()
        d=self.ingest.edit(d['id'],Edit(revision=d['revision'],embedded='replace',files={}))
        p=self.ingest.preview(d['id'],Preview(revision=d['revision']))
        self.assertFalse(p['blockers'])
        self.confirm(d,p)
        self.step_publish()
        worker.run_once(self.music,self.requests,self.results)
        with patch('core.ingest.read_tags',tags):self.ingest.tick()
        destination=self.music/p['target']/p['files'][0]['dest']
        self.assertEqual(FLAC(destination).pictures[0].data,cover.read_bytes())
        self.assertFalse(FLAC(self.source).pictures)
        self.assertEqual(fingerprint(destination,lambda:None),fingerprint(self.source,lambda:None))

    def test_explicit_cover_and_material_rename(self):
        from PIL import Image
        for name in ('cover.jpg','alternate.jpg'):
            Image.new('RGB',(16,16),'red').save(self.incoming/name)
        d,p=self.ready()
        alt='_nove/fixture/alternate.jpg'
        old='_nove/fixture/cover.jpg'
        preview=self.ingest.image(d['id'],alt)
        self.assertEqual(preview.media_type,'image/jpeg')
        d=self.ingest.edit(d['id'],Edit(revision=d['revision'],cover=alt,files={old:{'artwork_name':'old-cover.jpg'}}))
        p=self.ingest.preview(d['id'],Preview(revision=d['revision']))
        self.assertEqual(p['blockers'],[])
        dest={x['source']:x['dest'] for x in p['files']}
        self.assertEqual(dest[alt],'cover.jpg')
        self.assertEqual(dest[old],'Artwork/old-cover.jpg')
        with self.assertRaises(HTTPException):self.ingest.image(d['id'],'unrelated.jpg')
        with self.assertRaises((ValueError,HTTPException)):
            self.ingest.edit(d['id'],Edit(revision=d['revision'],files={old:{'artwork_name':'../escape.jpg'}}))

    def test_external_cover_bound_to_confirmed_edition(self):
        import io
        from PIL import Image
        d,p=self.ready();key=uid()
        self.ingest.manager=MetadataManager({'MusicBrainz':lambda op,row:Result('review',[dict(external_id=key,name='Fixture album')])},{'MusicBrainz':60})
        with self.assertRaises(HTTPException):self.ingest.select_cover(d['id'],CoverChoice(revision=d['revision'],confirm=True))
        hits=self.ingest.provider_search(d['id'],ProviderSearch(revision=d['revision'],provider='MusicBrainz'))
        d=self.ingest.provider_select(d['id'],ProviderSelect(revision=d['revision'],token=hits['token'],external_id=key))
        data=io.BytesIO();Image.new('RGB',(16,16),'blue').save(data,'JPEG');image=data.getvalue()
        with patch('core.providers.cover',return_value=(image,dict(source='https://musicbrainz.org/release/'+key+'/cover-art',license='Fixture'))) as fetch:
            d=self.ingest.select_cover(d['id'],CoverChoice(revision=d['revision'],confirm=True))
            d=self.ingest.select_cover(d['id'],CoverChoice(revision=d['revision'],confirm=True))
            self.assertEqual(fetch.call_count,1)
        p=self.ingest.preview(d['id'],Preview(revision=d['revision']))
        self.assertEqual(p['blockers'],[])
        self.assertEqual(self.ingest.image(d['id'],'@external-cover').body,image)
        job=self.confirm(d,p);self.step_publish();worker.run_once(self.music,self.requests,self.results)
        with patch('core.ingest.read_tags',tags):self.ingest.tick()
        self.assertEqual(self.ingest.job_detail(job['id'])['state'],'completed')
        self.assertEqual((self.music/p['target']/'cover.jpg').read_bytes(),image)
        self.assertTrue(self.store.one("SELECT 1 FROM settings WHERE key LIKE 'import-cover:%'"))
        self.heartbeat();self.ingest.cleanup(job['id'],Confirm(revision=d['revision'],hash=p['hash'],confirm=True))
        worker.run_once(self.music,self.requests,self.results)
        self.assertFalse(self.source.exists())
        self.assertTrue((self.music/p['target']/'cover.jpg').exists())

    def test_embedded_cover_preserves_valid_jpeg_bytes(self):
        import io
        from types import SimpleNamespace
        from PIL import Image
        d,p=self.ready()
        data=io.BytesIO();Image.new('RGB',(16,16),'green').save(data,'JPEG');image=data.getvalue()
        picture=SimpleNamespace(type=3,mime='image/jpeg',data=image)
        module=SimpleNamespace(File=lambda _:SimpleNamespace(pictures=[picture],tags={}))
        before=file_hash(self.source)
        with patch.dict('sys.modules',{'mutagen':module}):
            d=self.ingest.select_embedded(d['id'],CoverChoice(revision=d['revision'],confirm=True,path=d['payload']['files'][0]['path']))
        p=self.ingest.preview(d['id'],Preview(revision=d['revision']))
        self.assertEqual(p['blockers'],[])
        self.assertEqual(self.ingest.image(d['id'],'@embedded-cover').body,image)
        self.assertEqual(file_hash(self.source),before)
        job=self.confirm(d,p);self.step_publish();worker.run_once(self.music,self.requests,self.results)
        with patch('core.ingest.read_tags',tags):self.ingest.tick()
        self.assertEqual(self.ingest.job_detail(job['id'])['state'],'completed')
        self.assertEqual((self.music/p['target']/'cover.jpg').read_bytes(),image)

    def test_draft_lyrics_read_only_and_transient(self):
        self.source.write_bytes(b'fixture')
        self.source.with_suffix('.lrc').write_text('[00:01.00]Synthetic fixture line',encoding='utf-8')
        d=self.discover();path=d['payload']['files'][0]['path']
        path=next(f['path'] for f in d['payload']['files'] if f['role']=='audio')
        request=LyricsRequest(revision=d['revision'],path=path)
        self.assertIn('Synthetic fixture line',self.ingest.lyrics(d['id'],request)['text'])
        with patch('core.providers.lyrics',return_value={'text':'Fixture preview only'}) as remote:
            value=self.ingest.lyrics(d['id'],LyricsRequest(revision=d['revision'],path=path,online=True))
            self.assertEqual(value['source'],'LRCLIB');self.assertEqual(remote.call_count,1)
        self.assertNotIn('Fixture preview only',json.dumps(self.ingest.draft(d['id'])))
        self.assertEqual(self.source.read_bytes(),b'fixture')

    def test_existing_dr_report_is_evidence_only(self):
        from worker.analysis import read_dr_report
        f=self.incoming/'foo_dr.txt'
        f.write_text('DR11   -0.10 dB  -12.75 dB  3:21 01-Fixture\nOfficial DR value: DR11\n')
        self.assertEqual(read_dr_report(f),dict(status='reported_only',album=11,tracks=[11]))
        f.write_text('DR10\nOfficial DR value: DR08')
        self.assertEqual(read_dr_report(f)['status'],'unrecognized')

    def test_archive_roundtrip_and_tamper(self):
        from worker.archive import preview,backup,restore,verify
        from core.ingest_shared import signature
        folder='Fixture/Release'
        album=self.music/folder
        (album/'CD1').mkdir(parents=True)
        audio=album/'CD1'/'1.flac';audio.write_bytes(b'unchanged')
        (album/'cover.jpg').write_bytes(b'art')
        token=signature(preview(self.music,folder))
        audio.write_bytes(b'changed')
        with self.assertRaises(ValueError):backup(self.music,folder,token)
        audio.write_bytes(b'unchanged')
        key=backup(self.music,folder,token)
        self.assertEqual(verify(self.music,key,token),preview(self.music,folder))
        dest=restore(self.music,key,token)
        self.assertTrue(dest.startswith('_import/'))
        self.assertEqual((self.music/dest/'CD1'/'1.flac').read_bytes(),audio.read_bytes())
        self.assertEqual((self.music/dest/'cover.jpg').read_bytes(),b'art')
        (self.music/'_nahrazene'/key/'media'/'cover.jpg').write_bytes(b'changed')
        with self.assertRaises(ValueError):restore(self.music,key,token)
        self.assertEqual((album/'cover.jpg').read_bytes(),b'art')
        with self.assertRaises(ValueError):preview(self.music,'_nove/fixture')

    def test_analysis_stops_at_boundary_across_restart(self):
        self.tone()
        shutil.copyfile(self.source,self.incoming/'two.flac')
        d=self.discover();key=d['id']
        active=self.ingest.analyze(key,Analyze(revision=d['revision'],deep=True))
        paused=self.ingest.pause(key,Revision(revision=active['revision']))
        worker.run_once(self.music,self.requests,self.results)
        restarted=Ingest(self.store,self.music,self.requests,self.results)
        restarted.tick()
        self.assertEqual(len(list(self.requests.glob('*.analyze.json'))),1)
        self.assertEqual(restarted.draft(key)['state'],'analysis_paused')
        restarted.resume(key,Revision(revision=paused['revision']))
        restarted.tick()
        self.assertEqual(len(list(self.requests.glob('*.analyze.json'))),2)
        worker.run_once(self.music,self.requests,self.results);restarted.tick()
        result=restarted.draft(key)
        self.assertEqual(result['state'],'draft')
        self.assertTrue(all(f['analysis']['integrity']=='verified' for f in result['payload']['files']))

    def test_analysis_pcm_dsf_fixture_never_enables_write(self):
        if not shutil.which('ffmpeg'):self.skipTest('ffmpeg unavailable')
        payload=b'\x69'*40960
        fmt=b'fmt '+struct.pack('<QIIIIIIQII',52,1,0,1,1,2822400,1,len(payload)*8,4096,0)
        data=b'data'+struct.pack('<Q',12+len(payload))+payload
        file=self.incoming/'signal.dsf'
        file.write_bytes(b'DSD '+struct.pack('<QQQ',28,28+len(fmt)+len(data),0)+fmt+data)
        old=file_hash(file);result=analyze(file)
        self.assertEqual(result['pcm_state'],'analytical_only')
        self.assertEqual(result['integrity'],'structural_only')
        self.assertEqual(result['dr_state'],'unverified')
        self.assertEqual(file_hash(file),old)

    def test_explicit_release_link_finds_otherwise_unmatched_candidate(self):
        old=self.music/'Existing'/'Album'/'1.flac'
        old.parent.mkdir(parents=True);old.write_bytes(b'old fixture')
        self.store.execute("INSERT INTO jobs(id,state,started) VALUES('before','running',1)")
        scan(self.store,self.music,'before',read=tags)
        release=self.store.one('SELECT id FROM albums')['id']
        self.store.execute("INSERT INTO external_links VALUES('release',?,'Discogs','123','manual',1)",(release,))
        matches=self.ingest.candidates('Different title','Different artist',[],[dict(provider='Discogs',external_id='123')])
        self.assertEqual(matches[0]['id'],release)
        self.assertIn('Discogs',matches[0]['reason'])
        self.assertIn('Neúplné',matches[0]['advice'])
