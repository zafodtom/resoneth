"""One local, non-network worker; immutable IPC requests and durable receipts."""
import os
import shutil
import time
from pathlib import Path
from core.ingest_shared import (safe_path,directory,relparts,reserved_path,stat_info,file_hash,
    classify,signature,uuid_text,read_json,atomic_json,rename_noreplace,fsync_dir,canonical,MAX_FILES,canon)
from .analysis import analyze

def checked_source(root,row):
    if relparts(row['source'])[0]!='_nove' or len(relparts(row['source']))<2:
        raise ValueError('Source outside incoming')
    path=safe_path(root,row['source'],file=True)
    if stat_info(path)!={k:row[k] for k in ('size','mtime_ns')} or (
            'sha256' in row and file_hash(path)!=row['sha256']):
        raise ValueError('Source changed')
    return path

TAG_FIELDS=frozenset(('albumartist','artist','album','title','date','originaldate','tracknumber',
    'tracktotal','discnumber','disctotal','genre','label','catalognumber','edition'))

def write_tags(path,changes):
    if not changes:return
    if path.suffix.lower()!='.flac' or not set(changes)<=TAG_FIELDS:
        raise ValueError('Writer not validated')
    from mutagen.flac import FLAC
    audio=FLAC(path)
    for field,value in changes.items():
        if not isinstance(value,str) or len(value)>1000:raise ValueError('Invalid tag')
        if value:audio[field]=[value]
        elif field in audio:del audio[field]
    audio.save()
    with path.open('rb') as f:os.fsync(f.fileno())

def copy_exclusive(source,dest):
    fd=os.open(source,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as src, dest.open('xb') as dst:
        shutil.copyfileobj(src,dst,1024*1024)
        dst.flush();os.fsync(dst.fileno())
    fsync_dir(dest.parent)

def validate_plan(plan):
    if plan['action']!='add':
        raise ValueError('Replacement not enabled until player/backup proof')
    parts=relparts(plan['target'])
    if len(parts)!=2 or reserved_path(plan['target']):raise ValueError('Invalid target')
    rows=plan['files']
    if not isinstance(rows,list) or not 1<=len(rows)<=MAX_FILES:raise ValueError('Invalid files')
    seen=set()
    for row in rows:
        relparts(row['source']);relparts(row['dest'])
        if reserved_path(row['dest']) or canon(row['dest']) in seen:raise ValueError('Destination collision')
        seen.add(canon(row['dest']))
        if classify(row['source'])=='unknown':raise ValueError('Unknown file')
        if classify(row['source'])=='audio' and Path(row['source']).suffix.lower()!='.flac':
            raise ValueError('Unverified audio writer')

def matching_tree(root,relative,files):
    from core.ingest_shared import enumerate_files
    actual=enumerate_files(root,relative)
    expected={relative+'/'+r['dest']:r['sha256'] for r in files}
    return set(expected)=={r['path'] for r in actual} and all(
        file_hash(safe_path(root,r['path'],file=True))==expected[r['path']] for r in actual)

def analyze_request(root,req):
    rows=req['files']
    if not isinstance(rows,list) or not 1<=len(rows)<=MAX_FILES:raise ValueError('Invalid analysis')
    result=[]
    for row in rows:
        file=checked_source(root,row)
        if classify(row['source'])=='audio':
            value=analyze(file)
        else:value=dict(sha256=file_hash(file),integrity='not_audio')
        if stat_info(file)!={k:row[k] for k in ('size','mtime_ns')}:raise ValueError('Source changed')
        result.append(dict(source=row['source'],**value))
    return dict(files=result)

def stage(root,req,journal):
    plan=req['plan'];validate_plan(plan)
    job=uuid_text(req['id']);relative='_import/'+job
    target=safe_path(root,plan['target'],missing=True)
    if target.exists():raise ValueError('Target already exists')
    needed=sum(r['size'] for r in plan['files'])
    if shutil.disk_usage(root).free < needed+max(1024*1024,needed//20):raise ValueError('Insufficient staging space')
    staging=safe_path(root,relative,missing=True)
    if staging.exists():raise ValueError('Existing staging requires inspection')
    atomic_json(journal,dict(id=job,epoch=req['epoch'],hash=req['hash'],phase='staging'))
    directory(root,relative)
    result=[]
    for row in plan['files']:
        source=checked_source(root,row)
        where=relative+'/'+row['dest']
        directory(root,'/'.join(relparts(where)[:-1]))
        dest=safe_path(root,where,missing=True)
        copy_exclusive(source,dest)
        if file_hash(dest)!=row['sha256'] or file_hash(source)!=row['sha256']:
            raise ValueError('Copy verification failed')
        if classify(row['source'])=='audio':
            before=analyze(dest)
            if before['integrity']!='verified' or before['pcm_sha256']!=row['analysis']['pcm_sha256']:
                raise ValueError('Source audio verification failed')
            write_tags(dest,row.get('changes',{}))
            after=analyze(dest)
            if (after['integrity']!='verified' or any(before[k]!=after[k] for k in
                ('pcm_sha256','payload','rate','channels','bits','samples'))):
                raise ValueError('Audio changed during tag editing')
        else:after=dict(sha256=file_hash(dest),integrity='not_audio')
        result.append(dict(dest=row['dest'],sha256=after['sha256'],analysis=after))
    if not matching_tree(root,relative,result):raise ValueError('Staging tree mismatch')
    atomic_json(journal,dict(id=job,epoch=req['epoch'],hash=req['hash'],phase='verified',files=result))
    return dict(files=result)

def publish(root,req,journal):
    plan=req['plan'];validate_plan(plan)
    job=uuid_text(req['id']);relative='_import/'+job
    old=read_json(journal)
    if any(old[k]!=req[k] for k in ('id','hash','epoch')) or old['phase'] not in ('verified','publishing','published'):
        raise ValueError('Publication intent not verified')
    files=old['files']
    source=safe_path(root,relative,missing=True)
    target=safe_path(root,plan['target'],missing=True)
    if old['phase'] in ('publishing','published') and not source.exists() and target.exists():
        if not matching_tree(root,plan['target'],files):raise ValueError('Uncertain publication')
    else:
        if target.exists() or not source.exists() or not matching_tree(root,relative,files):
            raise ValueError('Target conflict or staging mismatch')
        # Revalidate original sources, even after the user confirmed.
        for row in plan['files']:checked_source(root,row)
        directory(root,relparts(plan['target'])[0])
        target=safe_path(root,plan['target'],missing=True)
        atomic_json(journal,dict(old,phase='publishing'))
        rename_noreplace(source,target)
        if not matching_tree(root,plan['target'],files):raise ValueError('Published tree mismatch')
    atomic_json(journal,dict(old,phase='published'))
    return dict(files=files,target=plan['target'])

def rollback(root,req,journal):
    plan=req['plan'];validate_plan(plan)
    job=uuid_text(req['id']);relative='_import/'+job
    old=read_json(journal)
    if any(old[k]!=req[k] for k in ('id','hash','epoch')) or old['phase'] not in ('verified','publishing','published','rolling_back','rolled_back'):
        raise ValueError('Unknown rollback intent')
    files=old['files']
    source=safe_path(root,relative,missing=True)
    target=safe_path(root,plan['target'],missing=True)
    if not target.exists() and source.exists():
        if not matching_tree(root,relative,files):raise ValueError('Staging mismatch')
    else:
        if source.exists() or not target.exists() or not matching_tree(root,plan['target'],files):
            raise ValueError('Uncertain rollback')
        atomic_json(journal,dict(old,phase='rolling_back'))
        rename_noreplace(target,source)
        if not matching_tree(root,relative,files):raise ValueError('Rollback verification failed')
    atomic_json(journal,dict(old,phase='rolled_back'))
    return dict(files=files)

def handle(root,requests,results,path):
    req=read_json(path)
    job=uuid_text(req['id']);uuid_text(req['epoch'])
    action=req['action']
    if req.get('version')!=1 or action not in ('analyze','stage','publish','rollback') or path.name!=job+'.'+action+'.json':
        raise ValueError('Invalid IPC envelope')
    dest=results/path.name
    if dest.exists():return
    if req['hash']!=signature(req['files'] if action=='analyze' else req['plan']):
        raise ValueError('Invalid manifest hash')
    journal=results/(job+'.journal.json')
    try:
        # Atomic stage/publish receipts mean repeated commands are safe.
        if action=='analyze':value=analyze_request(root,req)
        elif action=='stage':
            if journal.exists():
                old=read_json(journal)
                if old.get('phase')=='verified' and all(old.get(k)==req[k] for k in ('id','epoch','hash')) and matching_tree(root,'_import/'+job,old['files']):
                    value=dict(files=old['files'])
                else:raise ValueError('Uncertain staging; inspection required')
            else:value=stage(root,req,journal)
        elif action=='publish':value=publish(root,req,journal)
        else:value=rollback(root,req,journal)
        envelope=dict(ok=True,**value)
    except Exception as exc:
        # No private paths or raw metadata in diagnostic errors.
        envelope=dict(ok=False,error=type(exc).__name__)
    atomic_json(dest,dict(envelope,id=job,epoch=req['epoch'],hash=req['hash'],action=action,version=1))

def run_once(root,requests,results):
    atomic_json(results/'heartbeat.json',dict(version=1,at=time.time()))
    for path in sorted(requests.glob('*.json')):
        try:
            if not (results/path.name).exists():handle(root,requests,results,path)
        except (ValueError,OSError,KeyError,TypeError):
            continue

def main():
    import fcntl
    root=Path(os.environ['RESONETH_MUSIC'])
    requests=Path(os.environ['RESONETH_IMPORT_REQUESTS'])
    results=Path(os.environ['RESONETH_IMPORT_RESULTS'])
    os.umask(0o007)
    try:os.nice(10)
    except OSError:pass
    with (results/'.worker.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        while True:
            run_once(root,requests,results)
            time.sleep(2)

if __name__=='__main__':main()
