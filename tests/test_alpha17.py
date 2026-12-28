"""Non-production regression checks for the alpha.17 contracts."""
import json
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from fastapi import HTTPException
from core.ingest import Preview, SourceAction, portrait_options
from core.ingest_shared import source_snapshot
from worker import ingest as worker
import test_ingest


class RefinementTests(unittest.TestCase):
    def setUp(self):
        self.fx=test_ingest.ImportFixture()
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.engine=self.fx.ingest

    def test_global_progress_never_returns_private_payload(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from core.ingest import router
        from core import dr_catalog
        app=FastAPI()
        app.include_router(router(self.engine))
        with TestClient(app) as client:
            url='/api/v1/import/progress'
            self.assertEqual(client.get(url).json(),{})
            self.fx.store.execute("INSERT INTO jobs(id,state,started,scanned) VALUES('j','running',1,12)")
            dr_catalog.save(self.engine,dict(state='running',index=3,total=7,request='private'))
            self.assertEqual(client.get(url).json(),dict(scan=dict(state='running',done=12,total=None),
                dr=dict(state='running',done=3,total=7)))

    def test_out_of_order_preview_and_retry(self):
        f=self.fx
        f.tone()
        draft=f.discover()
        entered=threading.Event()
        resume=threading.Event()
        build=self.engine.build_preview
        def delayed(id,body,active):
            if body.action=='add':
                entered.set()
                if not resume.wait(10):raise TimeoutError()
            return build(id,body,active)
        with patch.object(self.engine,'build_preview',side_effect=delayed), ThreadPoolExecutor(2) as pool:
            args=(draft['id'],Preview(revision=draft['revision']))
            stale=pool.submit(self.engine.preview,*args)
            self.assertTrue(entered.wait(5))
            try:
                # The Worker can make progress during a long preview.
                pool.submit(self.engine.tick).result(timeout=3)
                current=self.engine.preview(draft['id'],Preview(revision=draft['revision'],action='keep_both'))
            finally:resume.set()
            with self.assertRaises(HTTPException):stale.result()
            self.assertEqual(f.store.one('SELECT hash FROM import_plans')['hash'],current['hash'])
            self.assertTrue(current['blockers'])

    def test_identical_retries_share_work(self):
        f=self.fx
        f.tone()
        d=f.discover()
        joined=threading.Event()
        build=self.engine.build_preview
        def delayed(id,body,active):
            result=active[1].result
            def join():
                joined.set()
                return result(timeout=5)
            active[1].result=join
            ready.set()
            self.assertTrue(joined.wait(5))
            return build(id,body,active)
        ready=threading.Event()
        with patch.object(self.engine,'build_preview',side_effect=delayed) as work, ThreadPoolExecutor(2) as pool:
            args=(d['id'],Preview(revision=d['revision']))
            first=pool.submit(self.engine.preview,*args)
            self.assertTrue(ready.wait(5))
            second=pool.submit(self.engine.preview,*args)
            self.assertEqual(first.result(),second.result())
            self.assertEqual(work.call_count,1)

    def legacy(self,mode):
        f=self.fx
        _,plan,job=f.completed_fixture()
        self.engine.finish_imports()
        item=self.engine.pending_sources()[0]
        item['identities']={}
        self.engine.save_source(item)
        log=f.results/(job['id']+'.journal.json')
        record=json.loads(log.read_text())
        record.pop('folders')
        log.write_text(json.dumps(record))
        return job['id'],SourceAction(folder='_nove/fixture',mode=mode,recheck=True),f.music/plan['target']/plan['files'][0]['dest']

    def test_legacy_requires_two_fresh_steps_and_matching_target(self):
        id,body,target=self.legacy('standard')
        with self.assertRaises(HTTPException):
            self.engine.source_action(id,body.model_copy(update=dict(recheck=False)))
        preview=self.engine.source_action(id,body)
        self.assertFalse(list(self.fx.requests.glob('*.sources.json')))
        self.engine.source_action(id,body.model_copy(update=dict(confirm=True,digest=preview['digest'])))
        worker.run_once(self.fx.music,self.fx.requests,self.fx.results)
        self.engine.finish_imports()
        self.assertTrue(target.is_file())
        self.assertFalse(self.fx.source.exists())
        self.assertFalse(self.engine.pending_sources())

    def test_legacy_force_never_bypasses_ownership(self):
        id,body,target=self.legacy('force')
        preview=self.engine.source_action(id,body)
        self.fx.source.rename(self.fx.incoming/'original.flac')
        self.fx.source.write_bytes((self.fx.incoming/'original.flac').read_bytes())
        with self.assertRaises(HTTPException):
            self.engine.source_action(id,body.model_copy(update=dict(confirm=True,digest=preview['digest'])))
        self.assertTrue(target.exists())
        self.assertFalse(list(self.fx.requests.glob('*.sources.json')))

    def test_legacy_worker_rejects_replaced_folder_after_confirmation(self):
        id,body,target=self.legacy('folder')
        f=self.fx
        preview=self.engine.source_action(id,body)
        self.engine.source_action(id,body.model_copy(update=dict(confirm=True,digest=preview['digest'])))
        f.incoming.rename(f.incoming.with_name('replaced'))
        f.incoming.mkdir()
        f.source.write_bytes(b'other')
        worker.run_once(f.music,f.requests,f.results)
        self.engine.finish_imports()
        self.assertEqual(f.source.read_bytes(),b'other')
        self.assertTrue(target.exists())
        self.assertEqual(self.engine.pending_sources()[0]['cleanup']['state'],'failed')

    def test_read_only_source_inventory_cannot_confirm_cleanup(self):
        id,body,target=self.legacy('inspect')
        (self.fx.incoming/'note.txt').write_text('Keep me')
        self.assertEqual(self.engine.source_action(id,body),dict(extra=['_nove/fixture/note.txt'],missing=[]))
        with self.assertRaises(HTTPException):
            self.engine.source_action(id,body.model_copy(update=dict(confirm=True)))
        self.assertTrue(target.exists() and self.fx.source.exists())
        self.assertFalse(list(self.fx.requests.glob('*.sources.json')))

    def test_portrait_distinct_credits(self):
        files=[dict(path=str(i),role='audio',selected=True,effective=dict(artist='Eva',albumartist='Eva',composer='Petr')) for i in range(18)]
        data=dict(kind='album',files=files)
        self.assertEqual(len(portrait_options(data)),1)
        files[-1]['effective']['artist']='Eva; Ewa'
        files[-2]['credits']={'artist':'other-id'}
        self.assertEqual(len(portrait_options(data)),3)
        data['kind']='soundtrack'
        self.assertEqual(len(portrait_options(data)),4)
        self.assertEqual(portrait_options(data)[-1]['position'],1)
