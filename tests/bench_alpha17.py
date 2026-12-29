"""PYTHONPATH=. python tests/bench_alpha17.py (isolated, no live services)."""
import os
import sqlite3
import time
import statistics
import shutil
import contextlib
from unittest.mock import patch
from core.main import create_app
from concurrent.futures import ThreadPoolExecutor
import threading
from fastapi.testclient import TestClient
from core.ingest import Preview
from test_ingest import ImportFixture


def seed(store):
    with store.connect() as c:
        c.executescript("""
        CREATE TEMP TABLE dataset AS WITH RECURSIVE n(i) AS (VALUES(0) UNION ALL SELECT i+1 FROM n WHERE i<24999)
        SELECT i,i/25 r,i/25-(i+25)/250 a,i/250 artist FROM n;
        INSERT INTO albums(id,title,artist,folder) SELECT DISTINCT r,'Album '||a,'Artist '||artist,'Media/'||r FROM dataset;
        INSERT INTO tracks SELECT i,'Media/'||r||'/'||i||'.flac','Píseň '||i,'Artist '||artist,
          'Album '||a,'Artist '||artist,iif(i%91,'Pop',''),1+(i%25)/13,1+i%25%13,
          iif(i%113,180,NULL),44100,16,2,iif(i%73,'FLAC','DSF'),iif(i%5,'10',NULL),
          NULL,iif(i%3,NULL,'cover.jpg'),0,100 FROM dataset;
        INSERT INTO catalog SELECT i,r,NULL,'','2001','Edition '||r,0,0 FROM dataset;
        INSERT INTO sources SELECT id,printf('%064x',id%24900) FROM tracks;
        INSERT INTO media_info SELECT id,2,0 FROM tracks;
        INSERT INTO devices VALUES('dev','player','Test','none',0);
        INSERT INTO queues(device_id) VALUES('dev');
        INSERT INTO history SELECT id,'dev',id,id,1,1,2,1,180,'stop' FROM tracks LIMIT 1000;
        INSERT INTO playlists(id,name) VALUES('test','Test');
        INSERT INTO playlist_items SELECT id,'test',id,track+rowid*100 FROM tracks LIMIT 100;
        """)
        print('SQLite',sqlite3.sqlite_version,'plan', [r[3] for r in c.execute(
            "EXPLAIN QUERY PLAN SELECT count(*) FROM playlist_items WHERE track_id='100'")])


        print('title page', [r[3] for r in c.execute("""EXPLAIN QUERY PLAN SELECT t.id FROM track_order t
            WHERE EXISTS(SELECT 1 FROM catalog WHERE track_id=t.id) ORDER BY title,t.id LIMIT 50""")])


def run():
    case=ImportFixture()
    case.setUp()
    try:
        store=case.store
        seed(store)
        case.tone()
        for i in range(17):
            shutil.copyfile(case.source,case.incoming/f'{i}.flac')
        draft=case.discover()
        for i,f in enumerate(draft['payload']['files']):
            f['effective']['tracknumber']=str(i+1)
        case.ingest.save(draft,draft['payload'],'draft')
        store.execute("INSERT INTO queue_entries VALUES('entry','dev',0,'1')")
        app=create_app(case.root/'db',case.music)
        app.state.store.connect=store.connect
        queries=[]
        connect=store.connect
        @contextlib.contextmanager
        def trace(*a,**kw):
            with connect(*a,**kw) as c:
                c.set_trace_callback(queries.append)
                yield c
        store.connect=app.state.store.connect=trace
        def measure(key,fn):
            timings=[]
            for _ in range(4):
                queries.clear()
                start=time.perf_counter()
                fn()
                timings.append(1000*(time.perf_counter()-start))
            print(key,'median ms',round(statistics.median(timings[1:]),2),'statements',len(queries),'cold+3 ms',[round(v,2) for v in timings],flush=True)
        client=TestClient(app)
        for key in ['studio/catalog?view=tracks','studio/catalog?view=albums','studio/catalog?view=artists',
                    'studio/catalog?view=tracks&codec=FLAC','studio/find?q=pisen+17','studio/album-tip?next_tip=true',
                    'players/dev/now-playing','players/dev/queue','manage/coverage','manage/review','manage/groups','manage/groups?q=pisen']:
            measure(key,lambda:client.get('/api/v1/'+key).raise_for_status())
        files=[dict(analysis=dict(payload=str(i))) for i in range(18)]
        measure('candidates',lambda:case.ingest.candidates('None','None',files))
        def preview():
            with patch('os.scandir',wraps=os.scandir) as scans, patch('pathlib.Path.open',autospec=True,
                   side_effect=__import__('pathlib').Path.open) as opened:
                plan=case.ingest.preview(draft['id'],Preview(revision=draft['revision']))
                assert bool(plan["blockers"])==blocked
                preview.io=scans.call_count,sum(str(x.args[0]).endswith('.flac') for x in opened.call_args_list)
        blocked=True
        measure('blocked preview',preview)
        print('scandir, FLAC opens',preview.io)
        from worker.ingest import run_once
        from core.ingest import Analyze
        case.ingest.analyze(draft['id'],Analyze(revision=draft['revision']))
        for i in range(18):
            run_once(case.music,case.requests,case.results)
            case.ingest.tick()
        draft=case.ingest.draft(draft['id'])
        blocked=False
        measure('prepared preview',preview)
        print('scandir, FLAC opens',preview.io)
        from worker.ingest import analyze_request, stat_info
        request=dict(files=[dict(source=p.relative_to(case.music).as_posix(),mode='inspect',**stat_info(p))
                            for p in sorted(case.incoming.glob('*.flac'))])
        stop=threading.Event()
        started=threading.Event()
        def worker():
            count=0
            while not stop.is_set():
                analyze_request(case.music,request)
                started.set()
                count+=1
            return count
        with ThreadPoolExecutor(max_workers=1) as pool:
            active=pool.submit(worker)
            try:
                assert started.wait(10)
                for key in ['studio/catalog?view=tracks','studio/find?q=pisen+17','players/dev/now-playing','players/dev/queue']:
                    measure('active '+key,lambda:client.get('/api/v1/'+key).raise_for_status())
            finally:
                stop.set()
                print('worker batches',active.result())
        client.close()
    finally:
        case.doCleanups()


def stage_reads():
    """Count complete content verification passes on a tagged staging copy."""
    from worker import ingest
    from core.ingest import Edit
    from contextlib import ExitStack
    case=ImportFixture()
    case.setUp()
    try:
        draft,_=case.ready()
        entry=draft['payload']['files'][0]
        draft=case.ingest.edit(draft['id'],Edit(revision=draft['revision'],
            files={entry['path']:{'tags':{'title':'Edited'}}}))
        plan=case.ingest.preview(draft['id'],Preview(revision=draft['revision']))
        assert plan['files'][0]['changes'] and not plan['blockers']
        job=case.confirm(draft,plan)
        case.ingest.tick()
        with ExitStack() as stack:
            counters={name:stack.enter_context(patch.object(ingest,name,wraps=getattr(ingest,name)))
                      for name in ('file_hash','fingerprint','inspect_flac','analyze') if hasattr(ingest,name)}
            ingest.run_once(case.music,case.requests,case.results)
        from core.ingest_shared import read_json
        assert read_json(case.results/(job['id']+'.journal.json'))['phase']=='verified'
        print('staging checks', {name:counter.call_count for name,counter in counters.items()})
    finally:
        case.doCleanups()


if __name__=='__main__':
    run()
    stage_reads()
