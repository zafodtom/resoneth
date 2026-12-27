"""CI only. Start a unique disposable Compose project and exercise its loopback API."""
from pathlib import Path
import json
import subprocess
import time
from urllib.request import Request,urlopen
from urllib.error import URLError
from uuid import uuid4

project='labci'+uuid4().hex[:12]
base='http://127.0.0.1:18013'
def compose(*args):
    return subprocess.check_output(['docker','compose','--env-file','/dev/null','-p',project,'-f','compose.lab.yaml',*args],text=True)
def api(path,body=None):
    req=Request(base+'/api/v1/'+path,data=json.dumps(body).encode() if body is not None else None,
        headers={'Origin':base,'Content-Type':'application/json','X-Resoneth':'1'})
    with urlopen(req,timeout=10) as response:return json.load(response)
def until(fn,seconds=210):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        try:
            result=fn()
            if result:return result
        except (URLError,ConnectionError) as error:
            if hasattr(error,'code'):raise
        time.sleep(2)
    raise RuntimeError('Lab timeout: '+str(fn))
def run():
    config=json.loads(compose('config','--format','json'))
    assert set(config['services'])=={'core','import-worker'}
    assert len(config['volumes'])==4 and all(v['name'].startswith(project+'_') and not v.get('external') for v in config['volumes'].values())
    for service in config['services'].values():
        assert all(m['type']=='volume' for m in service['volumes'])
    compose('up','--build','-d')
    info=until(lambda:api('health'))
    assert info['version']==(Path(__file__).resolve().parents[1]/'VERSION').read_text().strip() and info['schema']==7
    assert b'<html' in urlopen(base+'/',timeout=10).read().lower()
    for name in ('core','import-worker'):
        container=json.loads(subprocess.check_output(['docker','inspect',compose('ps','-q',name).strip()]))[0]
        mounts={m['Destination']:m['RW'] for m in container['Mounts']}
        assert mounts['/music']==(name=='import-worker')
        assert mounts['/import-requests']==(name=='core') and mounts['/import-results']==(name=='import-worker')
        if name=='import-worker':
            assert '/data' not in mounts and container['HostConfig']['NetworkMode']=='none'
    until(lambda:api('import/status')['online'])
    d=until(lambda:next((r for r in api('import/drafts') if r['state']=='draft'),None))
    assert d['files']==4
    path='import/drafts/'+d['id']
    api(path+'/analyze',{'revision':d['revision']})
    def ready():
        r=api(path)
        return r if r['state']=='draft' else None
    draft=until(ready)
    plan=api(path+'/preview',{'revision':draft['revision']})
    assert not plan['blockers'],plan['blockers']
    assert [r['analysis']['dynamic_range']['value'] for r in plan['files']]==[0,10,11,14]
    assert plan['dynamic_range']['value']==9
    print('Lab HTTP, mounts, worker, 4 tracks and DR 9 preview OK')
if __name__=='__main__':
    try:run()
    except Exception:
        print(compose('logs','--tail','50'));raise
    finally:
        compose('down','--volumes')
