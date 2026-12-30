"""E10 ephemeral Compose smoke. All binds are newly created within TemporaryDirectory."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

from mutagen.flac import FLAC
from core.db import Store
from core.ingest import Ingest,Revision,Confirm,Preview,Edit
from core.ingest_shared import file_hash

def smoke(root):
    music,data,requests,results=[root/name for name in ('music','data','requests','results')]
    for directory in (music,data,requests,results):directory.mkdir(mode=0o770)
    incoming=music/'_nove'/'fixture';incoming.mkdir(parents=True)
    file=incoming/'test.flac'
    subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i','sine=frequency=997:duration=0.15','-c:a','flac',str(file)],check=True)
    track=FLAC(file)
    for k,v in dict(albumartist='Fixture',artist='Fixture',album='Container',title='Original',
                    date='2000',tracknumber='1',discnumber='1').items():track[k]=[v]
    track.save();original=file_hash(file)
    # Dedicated non-root UID, shared group for IPC only in this temporary fixture.
    gid=os.getgid()
    assert gid and os.getuid() and os.getuid()!=19013
    for directory in (music,requests,results):directory.chmod(0o2770)
    os.umask(0o007)
    env=dict(os.environ,RESONETH_MUSIC_DIR=str(music),RESONETH_DATA_DIR=str(data),
             RESONETH_IMPORT_REQUEST_DIR=str(requests),RESONETH_IMPORT_RESULT_DIR=str(results),
             RESONETH_IMPORT_UID='19013',RESONETH_IMPORT_GID=str(gid),RESONETH_UID=str(os.getuid()),RESONETH_GID=str(gid))
    def compose(*args):
        return subprocess.check_output(['docker','compose','--env-file','/dev/null','-p','ingest-fixture',
            '-f','compose.yaml',*args],env=env,text=True)
    services=json.loads(compose('config','--format','json'))['services']
    worker=services['import-worker']
    assert worker['network_mode']=='none' and worker['read_only'] and not worker.get('ports')
    assert set(worker['environment'])=={'RESONETH_MUSIC','RESONETH_IMPORT_REQUESTS','RESONETH_IMPORT_RESULTS'}
    mounts={v['target']:v for v in worker['volumes']}
    assert set(mounts)=={'/music','/import-requests','/import-results'}
    assert mounts['/import-requests']['read_only']
    assert next(v for v in services['core']['volumes'] if v['target']=='/music')['read_only']
    for v in mounts.values():assert Path(v['source']).resolve().parent==root
    assert set(services)=={'core','import-worker'}
    assert not worker.get('profiles')
    compose('up','-d','--build')
    try:
        assert set(compose('ps','--services','--status','running').split())=={'core','import-worker'}
    finally:
        compose('down')
    compose('build','import-worker')
    def step():
        compose('run','--rm','--no-deps','-T','import-worker','python','-c',
            "from pathlib import Path; import os; from worker.ingest import run_once; os.umask(0o007); "
            "assert os.getuid()==19013 and not Path('/data').exists(); "
            "run_once(Path('/music'),Path('/import-requests'),Path('/import-results'))")
    db=Store(data/'fixture.sqlite')
    manager=Ingest(db,music,requests,results,clock=lambda:time.time()-65)
    manager.discover();manager.clock=time.time;manager.discover()
    draft=manager.list()[0];key=draft['id']
    d=manager.edit(key,Edit(revision=draft['revision'],files={'_nove/fixture/test.flac':{'tags':{'title':'Published'}}}))
    step();manager.analyze(key,Revision(revision=d['revision']));step();manager.tick()
    plan=manager.preview(key,Preview(revision=manager.draft(key)['revision']))
    assert not plan['blockers'],plan['blockers']
    manager.confirm(key,Confirm(revision=plan['revision'],hash=plan['hash'],confirm=True))
    manager.tick();step();manager.tick();step()
    assert not db.all('SELECT id FROM tracks')
    Ingest(db,music,requests,results).tick()
    assert db.one('SELECT state FROM import_jobs')['state']=='completed'
    assert db.one('SELECT title FROM tracks')['title']=='Published'
    assert file_hash(file)==original and db.all('PRAGMA foreign_key_check')==[]
    # Reopen the persisted v8 fixture in the freshly built Core image, not just
    # a host Store instance. The synthetic mount is the only persistent data.
    health=compose('run','--rm','--no-deps','-T','-e','RESONETH_DB=/data/fixture.sqlite','core','python','-c',
        "import os,sqlite3; from pathlib import Path; from core.main import create_app,APP_VERSION; "
        "assert os.geteuid()!=0 and not os.access('/music',os.W_OK); "
        "app=create_app(); "
        "assert app.state.store.one('SELECT title FROM tracks')['title']=='Published'; "
        "assert app.state.store.all('PRAGMA foreign_key_check')==[]; "
        "assert sqlite3.connect('/data/fixture.sqlite').execute('PRAGMA user_version').fetchone()==(8,); "
        "assert Path('/app/control/dist/index.html').is_file(); print('Core v8 reopen OK',APP_VERSION)")
    assert 'Core v8 reopen OK' in health,health
    print(health.strip())
    print('Isolated Compose worker, staged FLAC change and restart recovery passed')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:smoke(Path(tmp).resolve())
