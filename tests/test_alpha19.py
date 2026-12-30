"""Synthetic catalog contracts, including the 14/11 discrepancy and disc roots."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from fastapi.testclient import TestClient
from core.main import create_app
from core.ingest_external import compare
from core.albums import location
import test_alpha18


class CatalogEditor(unittest.TestCase):
    def setUp(self):
        fixture=test_alpha18.Alpha18()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.legacy(False)
        self.app=create_app(fixture.db,fixture.root)
        self.api=TestClient(self.app,headers={'X-Resoneth':'1'})
        self.store=self.app.state.ingest.store
        album=self.store.one("SELECT album_id FROM catalog WHERE track_id='0'")['album_id']
        self.store.execute("INSERT INTO external_links VALUES('release',?,'Discogs','42','manual',1)",(album,))
        self.url='/api/v1/studio/editor/'+album
        self.draft=self.api.get(self.url).json()
        self.rev=self.draft['revision']

    def save(self,changes,**kwargs):
        return self.api.put(self.url,json=dict(changes=changes,revision=self.rev,**kwargs))

    def test_original_metadata_only_for_verified_members(self):
        from pathlib import Path
        import test_ingest
        def read(id):
            return self.api.post(self.url+'/originals',json=dict(ids=[id],revision=self.rev))
        self.assertEqual(read('2').status_code,409)
        self.assertEqual(read('0').status_code,409)
        file=Path(self.app.state.ingest.root)/self.store.one("SELECT path FROM tracks WHERE id='0'")['path']
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_bytes(b'fixture')
        self.store.execute("UPDATE tracks SET size=?,mtime_ns=? WHERE id='0'",(file.stat().st_size,file.stat().st_mtime_ns))
        self.rev=self.api.get(self.url).json()['revision']
        with patch('core.library.read_tags',test_ingest.tags):
            self.assertEqual(read('0').json()['0']['title'],'Tone')
            file.write_bytes(b'changed size')
            self.assertEqual(read('0').status_code,409)
        self.assertEqual(self.store.one("SELECT title FROM tracks WHERE id='0'")['title'],'Z')

    def test_scoped_transaction_and_stale(self):
        before=[self.store.all('SELECT * FROM '+table) for table in ('history','preferences','playlist_items','queue_entries')]
        r=self.save({'0':{'title':'New','label':'Test'},'1':{'artist':'Guest'}})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.save({'1':{'title':'Stale'}}).status_code,409)
        self.assertEqual(self.store.all('SELECT id,title FROM tracks ORDER BY id'),
                         [dict(id='0',title='New'),dict(id='1',title='A'),dict(id='2',title='B')])
        self.assertEqual(before,[self.store.all('SELECT * FROM '+table) for table in ('history','preferences','playlist_items','queue_entries')])

    def test_availability_and_disc_folder_invalidate_unsafe_batch(self):
        # Disc 3 would be a free number, but the file is in a CD2 folder.
        self.assertEqual(self.save({'0':{'title':'Rollback'},'1':{'discnumber':'3'}}).status_code,409)
        self.assertEqual(self.api.get(self.url).json(),self.draft)
        self.store.execute("INSERT INTO unavailable VALUES('1',1)")
        self.assertEqual(self.save({'0':{'title':'Stale'}}).status_code,409)
        self.rev=self.api.get(self.url).json()['revision']
        self.assertEqual(self.save({'0':{'title':'Rollback'},'1':{'title':'Missing'}}).status_code,409)
        self.assertEqual(self.store.one("SELECT title FROM tracks WHERE id='0'")['title'],'Z')

    def test_failed_batch_rolls_back(self):
        for bad in [{'2':{'artist':'Out'}},{'0':{'album':'Split'}},{'1':{'discnumber':'1'}},
                    {'0':{'date':'20'}},{'1':{'dr':'1'}}]:
            self.assertIn(self.save(bad,kind='soundtrack').status_code,(409,422))
            self.assertEqual(self.api.get(self.url).json(),self.draft)

    def test_preview_identity_separate_from_changes(self):
        manager=SimpleNamespace(adapters={'Discogs':True},attempt=lambda p,a,q:SimpleNamespace(
            state='ready',retry=0,value=[dict(external_id='45',name='Record',country='US')] if a=='release'
            else dict(name='Record',positions=[dict(title='Z',disc=1,track=1,seconds=100)])))
        with patch.object(self.app.state.ingest,'manager',manager):
            linked=self.api.post(self.url+'/external',json=dict(revision=self.rev,provider='Discogs',linked=True)).json()
            self.assertEqual([x['external_id'] for x in linked['hits']],['42'])
            search=self.api.post(self.url+'/external',json=dict(revision=self.rev,provider='Discogs')).json()
            link=dict(token=search['token'],external_id='45')
            info=self.api.post(self.url+'/external/detail',json=dict(revision=self.rev,**link)).json()
            self.assertEqual(len(info['local']),2)
            self.assertTrue(info['local'][0]['strong'])
            draft=self.api.post(self.url+'/external/detail',json=dict(revision=self.rev,**link,
                draft_values={'0':{'title':'Other'}})).json()
            self.assertFalse(draft['local'][0]['strong'])
            self.assertEqual(self.api.post(self.url+'/external/detail',json=dict(revision=self.rev,**link)).json(),info)
            self.assertEqual(self.save({},links=[link]).status_code,409)
            self.assertEqual(self.save({},links=[dict(link,replace=True)]*2).status_code,422)
            self.assertEqual(self.api.get(self.url).json(),self.draft)
            self.assertEqual(self.save({},links=[dict(link,replace=True)]).status_code,200)
            self.assertEqual(self.store.one("SELECT title FROM tracks WHERE id='0'")['title'],'Z')

    def test_disc_roots(self):
        def root(p):return location(dict(path=p,disc=0))[0]
        self.assertEqual(root('X/Record/CD1/a.flac'),root('X/Record/CD2/b.flac'))
        self.assertNotEqual(root('X/Record/CD1/a.flac'),root('X/Other/CD2/b.flac'))

    def test_disc_evidence(self):
        for first,second in ((23,26),(12,10),(12,13)):
            for separate in (True,False):
                roots=[]
                for disc,n in enumerate((first,second),1):
                    prefix='Record '+str(disc) if separate else 'Record'
                    for i in range(n):
                        root,d,conflict=location(dict(path=f'X/{prefix}/CD{disc}/{i}.flac',disc=disc,discs=2))
                        self.assertEqual((d,conflict),(disc,False))
                        roots.append(root)
                self.assertEqual(len(set(roots)),2 if separate else 1)
        self.assertTrue(location(dict(path='X/Record/CD2/1.flac',disc=1,discs=2))[2])

    def test_bonus_titles_do_not_steal_a_position(self):
        def song(i):
            return dict(path=str(i),role='audio',selected=True,technical=dict(duration=180),
                        effective=dict(title='Píseň '+str(i),tracknumber=str(i+1)))
        local=[song(i) for i in range(14)]
        remote=[dict(disc=1,track=i+1,title='Píseň '+str(i),seconds=180) for i in range(11)]
        for bonus in ('Píseň 11','Píseň 1','Píseň 1a'):
            local[11]['effective']['title']=bonus
            for rows in (local,list(reversed(local))):
                result={r['path']:r for r in compare(rows,remote)}
                self.assertEqual([result[str(i)]['index'] for i in range(14)],list(range(11))+[None]*3)
                self.assertTrue(all(result[str(i)]['strong'] for i in range(11)))
        local[11]['effective']['title']='Píseň 11'
        self.assertIsNone(compare(local[11:],remote)[0]['index'])
        remote[1]['external_id']='confirmed'
        local[11]['recording_id']='confirmed'
        chosen=compare(local,remote)
        self.assertEqual(chosen[11]['index'],1)
        self.assertIsNone(chosen[1]['index'])
        local[12]['recording_id']='confirmed'
        self.assertTrue(all(compare(local,remote)[i]['index'] is None for i in (1,11,12)))

    def test_bonus_and_uncertain(self):
        local=[dict(path=str(i),role='audio',selected=True,effective=dict(title=str(i),tracknumber=str(i))) for i in range(1,15)]
        remote=[dict(disc=1,track=i,title=str(i)) for i in range(1,12)]
        remote[2]['title']='different'
        result=compare(local,remote)
        self.assertEqual([r['index'] for r in result],list(range(11))+[None]*3)
        self.assertFalse(result[2]['strong'])

class Singles(unittest.TestCase):
    def setUp(self):
        import test_ingest
        self.f=test_ingest.ImportFixture()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.d,_=self.f.ready()
        self.target=self.f.music/'Fixture artist'/'_Singles'
        self.target.mkdir(parents=True)
        self.other=self.target/'old.flac'
        self.other.write_bytes(b'preserve')

    def plan(self,kind='singles'):
        from core.ingest import Edit,Preview
        self.d=self.f.ingest.edit(self.d['id'],Edit(revision=self.d['revision'],kind=kind,files={}))
        return self.f.ingest.preview(self.d['id'],Preview(revision=self.d['revision']))

    def test_paths_and_collision(self):
        from fastapi import HTTPException
        self.assertTrue(self.plan('compilation')['target'].startswith('Fixture artist/'))
        self.assertTrue(self.plan('various')['target'].startswith('VariousArtists/'))
        self.assertTrue(self.plan('soundtrack')['target'].startswith('OST/'))
        p=self.plan()
        self.assertFalse(p['blockers'])
        dest=self.target/p['files'][0]['dest']
        dest.write_bytes(b'collision')
        with self.assertRaises((HTTPException,ValueError)):self.f.confirm(self.d,p)
        self.assertTrue(self.plan()['blockers'])
        self.assertEqual(dest.read_bytes(),b'collision')

    def test_append_and_replay(self):
        import test_ingest
        from worker import ingest
        from core.ingest_shared import read_json
        p=self.plan()
        f=self.f
        job=f.confirm(self.d,p)
        f.step_publish()
        ingest.run_once(f.music,f.requests,f.results)
        j=f.results/(job['id']+'.journal.json')
        self.assertEqual(read_json(j)['phase'],'published')
        req=read_json(f.requests/(job['id']+'.publish.json'))
        ingest.publish(f.music,req,j)
        with patch('core.ingest.read_tags',test_ingest.tags):f.ingest.tick()
        self.assertEqual(f.store.one('SELECT state FROM import_jobs')['state'],'completed')
        self.assertEqual(self.other.read_bytes(),b'preserve')
        self.assertTrue(f.source.exists())
        self.assertEqual(len(f.store.all('SELECT id FROM tracks')),1)
        later=self.target/'future.flac'
        later.write_bytes(b'later addition')
        f.ingest.finish_imports()
        f.heartbeat()
        f.decision(job,'standard')
        self.assertFalse(f.source.exists())
        self.assertEqual(later.read_bytes(),b'later addition')
        self.assertEqual(self.other.read_bytes(),b'preserve')
        stage=f.music/'_import'/job['id']
        # Receipt and source decision are closed; Core alone issues retire.
        f.ingest.retire_ipc()
        ingest.run_once(f.music,f.requests,f.results)
        self.assertFalse(stage.exists())
        self.assertFalse(j.exists())

    def test_retire_nonempty_singles_stage_preserves_evidence(self):
        from worker import ingest
        from core.ingest_shared import atomic_json
        f=self.f
        plan=self.plan()
        job=f.confirm(self.d,plan)
        f.step_publish()
        ingest.run_once(f.music,f.requests,f.results)
        journal=f.results/(job['id']+'.journal.json')
        stage=f.music/'_import'/job['id']
        extra=stage/'unknown.txt'
        extra.write_bytes(b'preserve')
        with self.assertRaises(ValueError):
            ingest.retire_singles_stage(f.music,job['id'],journal)
        self.assertEqual(extra.read_bytes(),b'preserve')
        self.assertTrue(journal.exists())

    def test_rollback_only_own_file(self):
        from worker import ingest
        from core.ingest import Confirm
        p=self.plan()
        f=self.f
        job=f.confirm(self.d,p)
        f.step_publish()
        ingest.run_once(f.music,f.requests,f.results)
        with patch('core.ingest.read_tags',side_effect=ValueError('forced')):f.ingest.tick()
        f.ingest.recover(job['id'],Confirm(revision=self.d['revision'],hash=p['hash'],confirm=True))
        f.step_publish()
        self.assertEqual(f.store.one('SELECT state FROM import_jobs')['state'],'rolled_back')
        self.assertEqual(list(self.target.iterdir()),[self.other])
        self.assertEqual(self.other.read_bytes(),b'preserve')
        self.assertTrue(f.source.exists())

    def test_interrupted_between_two_moves(self):
        import os,shutil
        from worker import ingest
        from core.ingest_shared import atomic_json,read_json
        f=self.f
        plan=self.plan()
        job=f.confirm(self.d,plan)
        f.step_publish()
        j=f.results/(job['id']+'.journal.json')
        req=read_json(f.requests/(job['id']+'.publish.json'))
        stage=f.music/'_import'/job['id']
        # Extend the verified fixture with a second independent staged inode.
        old=read_json(j)
        first=old['files'][0]['dest']
        second='02 - Fixture artist - Tone.flac'
        shutil.copyfile(stage/first,stage/second)
        old['files'].append(dict(old['files'][0],dest=second))
        req['plan']['files'].append(dict(req['plan']['files'][0],dest=second))
        atomic_json(j,old)
        sync=os.fsync
        def interrupt(fd):
            if (self.target/first).exists():raise InterruptedError()
            sync(fd)
        with patch.object(os,'fsync',interrupt),self.assertRaises(InterruptedError):
            ingest.move_singles(f.music,req,j,read_json(j))
        self.assertEqual(read_json(j)['phase'],'publishing')
        self.assertTrue((stage/second).exists())
        ingest.move_singles(f.music,req,j,read_json(j))
        self.assertEqual(read_json(j)['phase'],'published')
        self.assertEqual(len(list(self.target.iterdir())),3)
        ingest.move_singles(f.music,req,j,read_json(j),True)
        self.assertEqual(list(self.target.iterdir()),[self.other])
        self.assertEqual(self.other.read_bytes(),b'preserve')
