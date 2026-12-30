"""One local, non-network worker; immutable IPC requests and durable receipts."""
import os
import shutil
import time
import subprocess
from pathlib import Path
from core.ingest_shared import (safe_path,directory,relparts,reserved_path,stat_info,file_hash,
    classify,signature,uuid_text,read_json,atomic_json,rename_noreplace,fsync_dir,canonical,MAX_FILES,canon,generated_cover)
from .analysis import analyze,read_dr_report,inspect_flac
from core.ingest_shared import source_snapshot,folder_identity,file_identity
from core.dr import METHOD

def checked_source(root,row,verify_hash=True):
    if relparts(row['source'])[0]!='_nove' or len(relparts(row['source']))<2:
        raise ValueError('Source outside incoming')
    path=safe_path(root,row['source'],file=True)
    if stat_info(path)!={k:row[k] for k in ('size','mtime_ns')} or (
            verify_hash and 'sha256' in row and file_hash(path)!=row['sha256']):
        raise ValueError('Source changed')
    return path

TAG_FIELDS=frozenset(('albumartist','artist','album','title','date','originaldate','tracknumber',
    'tracktotal','discnumber','disctotal','genre','label','catalognumber','edition','composer','lyricist','conductor','orchestra','soloist','producer','isrc','DYNAMIC RANGE','ALBUM DYNAMIC RANGE'))

def write_tags(path,changes,policy='keep',picture=None):
    if not changes and policy=='keep':return
    if path.suffix.lower()!='.flac' or not set(changes)<=TAG_FIELDS:
        raise ValueError('Writer not validated')
    from mutagen.flac import FLAC
    audio=FLAC(path)
    for field,value in changes.items():
        if not isinstance(value,str) or len(value)>1000:raise ValueError('Invalid tag')
        if field in ('DYNAMIC RANGE','ALBUM DYNAMIC RANGE'):
            # Independent protection, even for an old or malformed Core plan.
            if audio.get(field) or audio.get('TXXX:'+field):continue
            if not value.isascii() or not value.isdecimal() or not 0<=int(value)<=999:raise ValueError('Invalid DR tag')
        if value:audio[field]=[value]
        elif field in audio:del audio[field]
    if policy!='keep':
        old=audio.pictures
        if policy=='remove':audio.clear_pictures()
        elif policy in ('replace','missing') and picture is not None:
            if policy=='replace' or not any(p.type==3 for p in old):
                audio.clear_pictures()
                audio.add_picture(picture)
                for p in old:
                    if p.type!=3:audio.add_picture(p)
        else:raise ValueError('Missing front cover')
    audio.save()
    with path.open('rb') as f:os.fsync(f.fileno())

def copy_exclusive(source,dest):
    fd=os.open(source,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as src, dest.open('xb') as dst:
        shutil.copyfileobj(src,dst,1024*1024)
        dst.flush();os.fsync(dst.fileno())
    fsync_dir(dest.parent)

def validate_plan(plan):
    if plan['action'] not in ('add','materials') or plan.get('blockers'):
        raise ValueError('Replacement not enabled until player/backup proof')
    parts=relparts(plan['target'])
    if reserved_path(plan['target']):raise ValueError('Invalid target')
    if plan['action']=='materials':
        if len(parts)<3 or parts[-1]!='Artwork' or not plan.get('release_id'):
            raise ValueError('Invalid artwork target')
    elif len(parts)!=2:raise ValueError('Invalid album target')
    rows=plan['files']
    if not isinstance(rows,list) or not 1<=len(rows)<=MAX_FILES:raise ValueError('Invalid files')
    if plan.get('append_singles') and (plan.get('album_type')!='singles' or plan['action']!='add'
            or parts[-1]!='_Singles' or not plan.get('parent_id') or any(r.get('generated') or
            r['role']!='audio' or len(relparts(r['dest']))!=1 or not r['dest'].lower().endswith('.flac') for r in rows)):
        raise ValueError('Invalid Singles plan')
    seen=set()
    for row in rows:
        relparts(row['source']);relparts(row['dest'])
        if reserved_path(row['dest']) or canon(row['dest']) in seen:raise ValueError('Destination collision')
        seen.add(canon(row['dest']))
        if row.get('generated'):
            if plan['action']!='add':raise ValueError('Generated cover only for new album')
            generated_cover(row);continue
        kind=classify(row['source'])
        if kind=='unknown' or kind!=row.get('role') or classify(row['dest'])!=kind:
            raise ValueError('Invalid media role')
        if Path(row['source']).suffix.lower()!=Path(row['dest']).suffix.lower() and not (kind=='artwork' and Path(row['source']).suffix.lower()=='.jpeg' and row['dest']=='cover.jpg'):
            raise ValueError('Unexpected extension')
        if plan['action']=='materials' and (kind!='artwork' or '/' in row['dest'] or row.get('changes')):
            raise ValueError('Artwork only')
        if classify(row['source'])=='audio' and Path(row['source']).suffix.lower()!='.flac':
            raise ValueError('Unverified audio writer')

def directory_id(path):
    stat=path.lstat()
    if not path.is_dir() or path.is_symlink():raise ValueError('Unsafe directory')
    return [stat.st_dev,stat.st_ino]

def matching_tree(root,relative,files):
    expected_dirs={str(p) for row in files for p in Path(row['dest']).parents if str(p)!='.'}
    base=safe_path(root,relative)
    if {str(p.relative_to(base)) for p in base.rglob('*') if p.is_dir()}!=expected_dirs:return False
    from core.ingest_shared import enumerate_files
    actual=enumerate_files(root,relative)
    expected={relative+'/'+r['dest']:r['sha256'] for r in files}
    return set(expected)=={r['path'] for r in actual} and all(
        file_hash(safe_path(root,r['path'],file=True))==expected[r['path']] for r in actual)

def picture_sample(pic):
    """Small visual comparison only. Exact grouping always uses the byte digest."""
    from PIL import Image
    if pic.width*pic.height>12_000_000:return None
    pic.thumbnail((64,64),Image.Resampling.BILINEAR)
    return pic.convert('RGB').resize((6,6),Image.Resampling.BOX).tobytes().hex()

def analyze_request(root,req):
    rows=req['files']
    if not isinstance(rows,list) or not 1<=len(rows)<=MAX_FILES:raise ValueError('Invalid analysis')
    result=[]
    for row in rows:
        file=checked_source(root,row)
        if classify(row['source'])=='audio':
            cached=row.get('cached') or {}
            mode=row.get('mode','deep')
            if mode not in ('deep','measure','inspect'):raise ValueError('Invalid analysis mode')
            usable=(cached.get('integrity')=='verified' and cached.get('dynamic_range',{}).get('method')==METHOD and (mode!='deep' or cached.get('deep_checked',True))
                    or mode=='inspect' and cached.get('integrity')=='encoded_only')
            if usable and cached.get('sha256') and file_hash(file)==cached['sha256']:
                value={k:v for k,v in cached.items() if k!='source'}
                value['reused_analysis']=True
            elif mode=='inspect' and file.suffix.lower()=='.flac':
                value=inspect_flac(file)
            else:
                try:value=analyze(file,deep=mode=='deep')
                except subprocess.TimeoutExpired:
                    if mode=='deep' or file.suffix.lower()!='.flac':raise
                    value=inspect_flac(file)
                if mode!='deep' and file.suffix.lower()=='.flac' and value.get('integrity')=='unsupported':
                    value=inspect_flac(file)
        else:value=dict(sha256=file_hash(file),integrity='not_audio')
        if 'picture' not in value and (classify(row['source'])=='artwork' or file.suffix.lower()=='.flac'):
            try:
                from PIL import Image
                import hashlib,io,mutagen
                from core.library import embedded_covers
                if file.suffix.lower()=='.flac':
                    raw=next(embedded_covers(mutagen.File(file)))[0]
                    handle=io.BytesIO(raw);digest=hashlib.sha256(raw).hexdigest();size=len(raw)
                else:
                    handle=file;digest=value['sha256'];size=row['size']
                with Image.open(handle,formats=['JPEG','PNG','WEBP','TIFF','BMP']) as pic:
                    info=dict(width=pic.width,height=pic.height,format=pic.format,size=size,digest=digest)
                    value['picture']=info
                    try:info['sample']=picture_sample(pic)
                    except (OSError,ValueError,SyntaxError):pass
            except (StopIteration,OSError,ValueError,TypeError,Image.DecompressionBombError):pass
        if file.name.casefold()=='foo_dr.txt':
            value['report']=read_dr_report(file)
            if file_hash(file)!=value['sha256']:raise ValueError('Report changed')
        if stat_info(file)!={k:row[k] for k in ('size','mtime_ns')}:raise ValueError('Source changed')
        result.append(dict(source=row['source'],**value))
    return dict(files=result)

def front_picture(root,plan):
    from PIL import Image
    from mutagen.flac import Picture
    import io,hashlib
    cover=next(r for r in plan['files'] if r['dest'] in ('cover.jpg','cover.png'))
    if cover['size']>16*1024*1024:raise ValueError('Cover too large')
    data=generated_cover(cover) if cover.get('generated') else checked_source(root,cover,False).read_bytes()
    if hashlib.sha256(data).hexdigest()!=cover['sha256']:raise ValueError('Cover changed')
    pic=Picture()
    with Image.open(io.BytesIO(data),formats=['JPEG','PNG']) as image:
        if image.width*image.height>40_000_000:raise ValueError('Cover too large')
        pic.mime=Image.MIME[image.format];pic.width=image.width;pic.height=image.height
        image.verify()
    pic.type=3;pic.data=data
    return pic

def stage(root,req,journal):
    plan=req['plan'];validate_plan(plan)
    job=uuid_text(req['id']);relative='_import/'+job
    target=safe_path(root,plan['target'],missing=True)
    if plan.get('append_singles'):
        if directory_id(target)!=plan['parent_id']:raise ValueError('Changed target')
        if any(safe_path(root,plan['target']+'/'+r['dest'],missing=True).exists() for r in plan['files']):
            raise ValueError('Singles collision')
    elif target.exists():raise ValueError('Target already exists')
    policy=plan.get('embedded_policy','keep')
    picture=front_picture(root,plan) if policy in ('replace','missing') else None
    needed=sum(r['size'] for r in plan['files'])
    if picture:needed+=len(picture.data)*sum(r['role']=='audio' for r in plan['files'])
    if shutil.disk_usage(root).free < needed+max(1024*1024,needed//20):raise ValueError('Insufficient staging space')
    staging=safe_path(root,relative,missing=True)
    if staging.exists():raise ValueError('Existing staging requires inspection')
    atomic_json(journal,dict(id=job,epoch=req['epoch'],hash=req['hash'],phase='staging'))
    directory(root,relative)
    result=[]
    started=time.monotonic()
    for index,row in enumerate(plan['files']):
        timings={}
        step=time.monotonic()
        source=None if row.get('generated') else checked_source(root,row,verify_hash=False)
        where=relative+'/'+row['dest']
        directory(root,'/'.join(relparts(where)[:-1]))
        dest=safe_path(root,where,missing=True)
        if row.get('generated'):
            with dest.open('xb') as f:
                f.write(generated_cover(row));f.flush();os.fsync(f.fileno())
            fsync_dir(dest.parent)
        else:copy_exclusive(source,dest)
        copied_hash=file_hash(dest)
        if copied_hash!=row['sha256'] or source is not None and stat_info(source)!={k:row[k] for k in ('size','mtime_ns')}:
            raise ValueError('Copy verification failed')
        timings['copy_verify_seconds']=round(time.monotonic()-step,3)
        if classify(row['source'])=='audio':
            # The exact copied bytes were already verified by analysis. A tag-only
            # edit cannot change decoded samples if STREAMINFO and frames are identical.
            before=row['analysis']
            if (before.get('integrity') not in ('verified','encoded_only') or before.get('sha256')!=copied_hash
                    or (before.get('integrity')=='verified' and not before.get('pcm_sha256')) or not before.get('payload')):
                raise ValueError('Source audio verification failed')
            changes=row.get('changes',{})
            step=time.monotonic()
            if policy=='keep':write_tags(dest,changes)
            else:write_tags(dest,changes,policy,picture)
            timings['tag_seconds']=round(time.monotonic()-step,3)
            step=time.monotonic()
            if changes or policy!='keep':
                # Verify STREAMINFO, frame identity and final file digest in one pass.
                verified=inspect_flac(dest)
                meta={k:verified[k] for k in ('rate','channels','bits','samples','md5')}
                if (any(before.get(k)!=v for k,v in meta.items()) or
                        verified['payload']!=before['payload']):
                    raise ValueError('Audio changed during tag editing')
                final_hash=verified['sha256']
            else:final_hash=copied_hash
            after=dict(before,sha256=final_hash,verification='prior_pcm_identical_frames' if before['integrity']=='verified' else 'identical_encoded_frames')
            timings['audio_verify_seconds']=round(time.monotonic()-step,3)
        else:
            if row.get('rewrite_cue'):
                from core.ingest_shared import cue_bytes
                if dest.suffix.lower()!='.cue' or row['size']>1024*1024:raise ValueError('Invalid CUE')
                content=cue_bytes(dest.read_bytes(),row['source'],plan['files'])
                with dest.open('r+b') as out:
                    out.write(content);out.truncate();out.flush();os.fsync(out.fileno())
                copied_hash=file_hash(dest)
            timings['materials_seconds']=round(time.monotonic()-step,3)
            after=dict(sha256=copied_hash,integrity='not_audio')
        result.append(dict(dest=row['dest'],sha256=after['sha256'],analysis=after,timings=timings))
        atomic_json(journal.with_name(job+'.progress.json'),dict(id=job,epoch=req['epoch'],hash=req['hash'],phase='staging',done=index+1,total=len(plan['files']),file=row['dest']))
    if not matching_tree(root,relative,result):raise ValueError('Staging tree mismatch')
    atomic_json(journal,dict(id=job,epoch=req['epoch'],hash=req['hash'],phase='verified',files=result,directory_id=directory_id(staging),stage_seconds=round(time.monotonic()-started,3)))
    return dict(files=result)

def singles_files(root,relative,files):
    return all(file_hash(safe_path(root,relative+'/'+f['dest'],file=True))==f['sha256'] for f in files)


def move_singles(root,req,journal,old,reverse=False):
    """Pin both directories, journal staged inodes before the first move.
    Reconcile a crash only when the exact inode is on one side of the move.
    Never rename the existing album, replace an entry or roll back unrelated files.
    """
    import ctypes
    from contextlib import ExitStack
    plan=req['plan']
    target=plan['target']
    stage_dir='_import/'+uuid_text(req['id'])
    if old['phase']=='verified':
        if not matching_tree(root,stage_dir,old['files']):raise ValueError('Staging mismatch')
        if not reverse:
            old['source_ids']={}
            for row in plan['files']:
                st=checked_source(root,row).lstat()
                old['source_ids'][row['source']]=[st.st_dev,st.st_ino,st.st_ctime_ns]
            old['folders']={'/'.join(relparts(p)[:2]):folder_identity(root,'/'.join(relparts(p)[:2])) for p in old['source_ids']}
        old['staging_id']=old['directory_id']
        old['directory_id']=plan['parent_id']
        old['singles']={}
        for f in old['files']:
            st=safe_path(root,stage_dir+'/'+f['dest'],file=True).lstat()
            old['singles'][f['dest']]=[st.st_dev,st.st_ino]
    if set(old['singles'])!={x['dest'] for x in plan['files']}:raise ValueError('Invalid manifest')
    if not reverse:
        for row in plan['files']:
            st=checked_source(root,row).lstat()
            if old['source_ids'][row['source']]!=[st.st_dev,st.st_ino,st.st_ctime_ns]:
                raise ValueError('Input changed')
    with ExitStack() as stack:
        def pin(path,identity):
            fd=os.open(safe_path(root,path),os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            stack.callback(os.close,fd)
            st=os.fstat(fd)
            if [st.st_dev,st.st_ino]!=identity:raise ValueError('Directory replaced')
            return fd
        src=pin(stage_dir,old['staging_id'])
        dst=pin(target,plan['parent_id'])
        if reverse:src,dst=dst,src
        def matches(fd,name,digest):
            try:st=os.stat(name,dir_fd=fd,follow_symlinks=False)
            except FileNotFoundError:return False
            if [st.st_dev,st.st_ino]!=old['singles'][name] or st.st_nlink!=1:raise ValueError('Singles collision')
            import hashlib
            with os.fdopen(os.open(name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=fd),'rb') as data:
                if hashlib.file_digest(data,'sha256').hexdigest()!=digest:raise ValueError('Singles content changed')
            return True
        pending=[]
        for f in old['files']:
            name=f['dest']
            if matches(src,name,f['sha256']):
                if any(canon(x)==canon(name) for x in os.listdir(dst)):raise ValueError('Singles collision')
                pending.append(f)
            elif not matches(dst,name,f['sha256']):raise ValueError('Missing staged file')
        atomic_json(journal,dict(old,phase='rolling_back' if reverse else 'publishing'))
        rename=ctypes.CDLL(None,use_errno=True).renameat2
        for f in pending:
            name=f['dest']
            if not matches(src,name,f['sha256']):raise ValueError('File replaced')
            if rename(src,os.fsencode(name),dst,os.fsencode(name),1):raise OSError(ctypes.get_errno(),'No-clobber move failed')
            os.fsync(src)
            os.fsync(dst)
        if directory_id(safe_path(root,target))!=plan['parent_id']:raise ValueError('Singles replaced')
        for f in old['files']:
            if not matches(dst,f['dest'],f['sha256']):raise ValueError('Publication mismatch')
            safe_path(root,(stage_dir if reverse else target)+'/'+f['dest'],file=True)
        atomic_json(journal,dict(old,phase='rolled_back' if reverse else 'published'))
    return dict(files=old['files'],target=target,directory_id=plan['parent_id'],
                stage_seconds=old.get('stage_seconds'),folders=old.get('folders',{}))


def publish(root,req,journal):
    started=time.monotonic()
    plan=req['plan'];validate_plan(plan)
    job=uuid_text(req['id']);relative='_import/'+job
    old=read_json(journal)
    if any(old[k]!=req[k] for k in ('id','hash','epoch')) or old['phase'] not in ('verified','publishing','published'):
        raise ValueError('Publication intent not verified')
    if plan.get('append_singles'):
        return move_singles(root,req,journal,old,req['action']=='rollback')
    files=old['files']
    source=safe_path(root,relative,missing=True)
    target=safe_path(root,plan['target'],missing=True)
    if directory_id(source if source.exists() else target)!=old.get('directory_id'):
        raise ValueError('Directory identity changed')
    if old['phase'] in ('publishing','published') and not source.exists() and target.exists():
        if not matching_tree(root,plan['target'],files):raise ValueError('Uncertain publication')
    else:
        if target.exists() or not source.exists() or not matching_tree(root,relative,files):
            raise ValueError('Target conflict or staging mismatch')
        # Revalidate original sources, even after the user confirmed.
        identities={}
        for row in plan['files']:
            if row.get('generated'):continue
            st=checked_source(root,row).stat(follow_symlinks=False)
            identities[row['source']]=[st.st_dev,st.st_ino,st.st_ctime_ns]
        old.setdefault('source_ids',identities)
        old.setdefault('folders',{'/'.join(relparts(p)[:2]):folder_identity(root,'/'.join(relparts(p)[:2])) for p in identities})
        if plan['action']=='materials':
            if directory_id(target.parent)!=plan['parent_id']:raise ValueError('Album directory changed')
        else:directory(root,relparts(plan['target'])[0])
        target=safe_path(root,plan['target'],missing=True)
        atomic_json(journal,dict(old,phase='publishing'))
        rename_noreplace(source,target)
        if not matching_tree(root,plan['target'],files):raise ValueError('Published tree mismatch')
    atomic_json(journal,dict(old,phase='published'))
    return dict(files=files,publish_seconds=round(time.monotonic()-started,3),target=plan['target'],directory_id=old['directory_id'],stage_seconds=old.get('stage_seconds'),folders=old.get('folders',{}))

def rollback(root,req,journal):
    plan=req['plan'];validate_plan(plan)
    job=uuid_text(req['id']);relative='_import/'+job
    old=read_json(journal)
    if any(old[k]!=req[k] for k in ('id','hash','epoch')) or old['phase'] not in ('verified','publishing','published','rolling_back','rolled_back'):
        raise ValueError('Unknown rollback intent')
    if plan.get('append_singles'):
        return move_singles(root,req,journal,old,req['action']=='rollback')
    files=old['files']
    source=safe_path(root,relative,missing=True)
    target=safe_path(root,plan['target'],missing=True)
    if directory_id(source if source.exists() else target)!=old.get('directory_id'):
        raise ValueError('Rollback directory identity mismatch')
    if not target.exists() and source.exists():
        if not matching_tree(root,relative,files):raise ValueError('Staging mismatch')
    else:
        if old["phase"] not in ("publishing","published","rolling_back") or source.exists() or not target.exists() or not matching_tree(root,plan['target'],files):
            raise ValueError('Uncertain rollback')
        atomic_json(journal,dict(old,phase='rolling_back'))
        rename_noreplace(target,source)
        if not matching_tree(root,relative,files):raise ValueError('Rollback verification failed')
    atomic_json(journal,dict(old,phase='rolled_back'))
    return dict(files=files)

def cleanup(root,req,journal):
    """Separate, explicitly authorized cleanup. No recursive deletion, no catalog writes."""
    import stat,hashlib
    plan=req['plan'];validate_plan(plan)
    old=read_json(journal)
    if old.get('phase')!='published' or any(old.get(k)!=req[k] for k in ('id','hash','epoch')):
        raise ValueError('Missing published journal')
    target=safe_path(root,plan['target'])
    if directory_id(target)!=old.get('directory_id') or not (singles_files if plan.get('append_singles') else matching_tree)(root,plan['target'],old['files']):
        raise ValueError('Published copy changed')
    if {r['dest'] for r in old['files']}!={r['dest'] for r in plan['files']}:
        raise ValueError('Receipt mismatch')
    # A missing receipt after a crash must never authorize a second deletion pass.
    marker=journal.with_name(req['id']+'.cleanup-started')
    with marker.open('xb') as f:
        os.fsync(f.fileno())
    fsync_dir(marker.parent)
    # Revalidate each original from an opened directory and file descriptor.
    # Never traverse an alias, delete a folder, or remove an unplanned file.
    outcome=[]
    for row in plan['files']:
        if row.get('generated'):continue
        name=row['source'];parts=relparts(name)
        if parts[0]!='_nove' or len(parts)<3:raise ValueError('Not incoming')
        try:
            src=safe_path(root,name,file=True)
            directory=os.open(src.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            try:
                fd=os.open(src.name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=directory)
                with os.fdopen(fd,'rb') as f:
                    before=os.fstat(f.fileno())
                    if old.get('source_ids',{}).get(name)!=[before.st_dev,before.st_ino,before.st_ctime_ns]:
                        raise ValueError('Original identity changed or unknown')
                    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size!=row['size'] or before.st_mtime_ns!=row['mtime_ns']:
                        raise ValueError('Changed original')
                    if hashlib.file_digest(f,'sha256').hexdigest()!=row['sha256']:raise ValueError('Changed original')
                    after=os.fstat(f.fileno())
                    linked=os.stat(src.name,dir_fd=directory,follow_symlinks=False)
                    key=lambda st:(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_nlink)
                    if key(before)!=key(after) or key(after)!=key(linked):raise ValueError('Changed original')
                    os.unlink(src.name,dir_fd=directory)
                    os.fsync(directory)
                outcome.append(dict(source=name,state='removed'))
            finally:os.close(directory)
        except FileNotFoundError:outcome.append(dict(source=name,state='absent'))
        except (ValueError,OSError):outcome.append(dict(source=name,state='retained'))
    return dict(files=outcome)

def pinned_parent(root,name,dirs):
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        parts=relparts(name)
        for i,part in enumerate(parts[:-1],1):
            child=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
            os.close(fd);fd=child
            st=os.fstat(fd)
            if dirs['/'.join(parts[:i])]!=[st.st_dev,st.st_ino]:raise ValueError('Directory replaced')
        return fd
    except BaseException:
        os.close(fd)
        raise

def interrupted_sources(root,plan,operation,results,request_id):
    """Reconcile a stopped attempt. Never resume unlink or overwrite a new file."""
    import ctypes,stat
    snap=plan['snapshot']
    folder=relparts(snap['folder'])
    if len(folder)!=2 or folder[0]!='_nove' or folder[1].startswith('.') or reserved_path(folder[1]):
        raise ValueError('Unsafe source folder')
    previous={}
    try:
        previous={r['source']:r['state'] for r in read_json(results/(request_id+'.progress.json'))['files']}
    except (OSError,ValueError,TypeError,KeyError):pass
    rows=[]
    for name,expected in snap['files'].items():
        parts=relparts(name)
        if len(parts)<3 or parts[:2]!=folder:raise ValueError('Invalid source')
        row=dict(source=name,state='retained')
        rows.append(row)
        try:
            parent=pinned_parent(root,name,snap['dirs'])
            try:
                token=os.fsencode('.resoneth-'+signature([operation,name])[:32])
                leaf=os.fsencode(parts[-1])
                try:st=os.stat(token,dir_fd=parent,follow_symlinks=False)
                except FileNotFoundError:
                    try:os.stat(leaf,dir_fd=parent,follow_symlinks=False)
                    except FileNotFoundError:
                        row['state']='removed' if previous.get(name)=='removed' else 'absent'
                    continue
                row['recovery']='conflict'
                identity=file_identity(st)
                if (not expected or not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or
                        identity[:2]!=expected[:2] or identity[3:]!=expected[3:]):continue
                if ctypes.CDLL(None,use_errno=True).renameat2(parent,token,parent,leaf,1):continue
                os.fsync(parent)
                row['recovery']='restored'
            finally:os.close(parent)
        except (OSError,ValueError):row['recovery']='conflict'
    return dict(files=rows,interrupted=True)

def remove_sources(root,req,results):
    import hashlib,stat
    plan=req['plan'];mode=plan['mode'];snap=plan['snapshot'];folder=snap['folder']
    marker=results/(req['id']+'.sources-started')
    if marker.exists():
        operation=uuid_text(plan['draft'] if mode=='discard' else plan['job'])
        if marker.read_bytes() not in (b'',req['hash'].encode()):raise ValueError('Changed request')
        return interrupted_sources(root,plan,operation,results,req['id'])
    if mode=='discard':
        operation=uuid_text(plan['draft'])
        if plan['folder_id']!=snap['dirs'][folder] or source_snapshot(root,folder)!=snap:
            raise ValueError('Draft folder changed')
    else:
        operation=uuid_text(plan['job'])
        if mode not in ('standard','force','folder'):raise ValueError('Invalid operation')
        published=read_json(results/(uuid_text(plan['job'])+'.journal.json'))
        if 'recheck' in plan:
            from core.ingest_shared import legacy_evidence
            proof=legacy_evidence(root,published,plan['job'],req['epoch'],plan['hash'],plan['target'],plan['originals'],folder)
            if plan['recheck']!=proof or proof['dirs'][folder]!=snap['dirs'][folder]:
                raise ValueError('Legacy evidence changed')
        if (published.get('phase')!='published' or published['id']!=plan['job'] or published['hash']!=plan['hash']
                or published['epoch']!=req['epoch'] or ('recheck' not in plan and published.get('folders',{}).get(folder)!=snap['dirs'][folder])):
            raise ValueError('Missing source proof')
        target=plan['target']
        if reserved_path(target) or directory_id(safe_path(root,target))!=published['directory_id']:
            raise ValueError('Target changed')
        if mode=='standard' and not (singles_files if published.get('singles') or target.endswith('/_Singles') else matching_tree)(root,target,published['files']):raise ValueError('Destination changed')
        originals=plan['originals']
        if not originals or not set(originals)<=set(published['source_ids']):raise ValueError('Unknown originals')
        if source_snapshot(root,folder,None if mode=='folder' else originals)!=snap:raise ValueError('Refresh source preview')
    with marker.open('xb') as f:
        f.write(req['hash'].encode());f.flush();os.fsync(f.fileno())
    fsync_dir(results)
    outcome=[]
    for name,expected in snap['files'].items():
        state='retained'
        try:
            if expected is None:
                marker_name='/'.join(relparts(name)[:-1])+ '/.resoneth-'+signature([operation,name])[:32]
                if not safe_path(root,marker_name,missing=True).exists():state='absent'
                continue
            parent=pinned_parent(root,name,snap['dirs'])
            try:
                leaf=relparts(name)[-1]
                fd=os.open(leaf,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=parent)
                with os.fdopen(fd,'rb') as stream:
                    before=os.fstat(fd)
                    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or file_identity(before)!=expected:continue
                    if mode=='standard' and (published['source_ids'][name]!=expected[:3] or
                            hashlib.file_digest(stream,'sha256').hexdigest()!=originals[name]['sha256']):continue
                    linked=os.stat(leaf,dir_fd=parent,follow_symlinks=False)
                    if linked.st_nlink!=1 or file_identity(linked)!=expected:continue
                    # Pin a private name before unlink. If a replacement wins the rename,
                    # restore it without overwriting anything and stop this entry.
                    import ctypes
                    token=os.fsencode('.resoneth-'+signature([operation,name])[:32])
                    rename=ctypes.CDLL(None,use_errno=True).renameat2
                    if rename(parent,os.fsencode(leaf),parent,token,1):continue
                    moved=os.stat(token,dir_fd=parent,follow_symlinks=False)
                    if moved.st_nlink!=1 or not os.path.samestat(moved,before) or moved.st_size!=before.st_size or moved.st_mtime_ns!=before.st_mtime_ns:
                        rename(parent,token,parent,os.fsencode(leaf),1)
                        continue
                    try:os.unlink(token,dir_fd=parent)
                    except OSError:
                        rename(parent,token,parent,os.fsencode(leaf),1)
                        raise
                    state='removed';os.fsync(parent)
            finally:os.close(parent)
        except FileNotFoundError:state='retained'
        except (OSError,ValueError):pass
        finally:
            outcome.append(dict(source=name,state=state))
            atomic_json(results/(req['id']+'.progress.json'),dict(files=outcome))
    if mode in ('folder','discard') and all(x['state']!='retained' for x in outcome):
        for name in sorted(snap['dirs'],key=lambda n:-n.count('/')):
            if name=='_nove':continue
            try:
                parent=pinned_parent(root,name,snap['dirs'])
                try:
                    leaf=relparts(name)[-1]
                    st=os.stat(leaf,dir_fd=parent,follow_symlinks=False)
                    if [st.st_dev,st.st_ino]!=snap['dirs'][name]:raise ValueError('Directory replaced')
                    os.rmdir(leaf,dir_fd=parent);os.fsync(parent)
                finally:os.close(parent)
            except (OSError,ValueError):outcome.append(dict(source=name,state='retained'))
    return dict(files=outcome)

def handle(root,requests,results,path):
    req=read_json(path)
    job=uuid_text(req['id']);uuid_text(req['epoch'])
    action=req['action']
    if req.get('version')!=1 or action not in ('catalog_dr','analyze','stage','publish','rollback','cleanup','sources') or path.name!=job+'.'+action+'.json':
        raise ValueError('Invalid IPC envelope')
    dest=results/path.name
    if dest.exists():return
    if req['hash']!=signature(req['files'] if action in ('analyze','catalog_dr') else req['plan']):
        raise ValueError('Invalid manifest hash')
    journal=results/(job+'.journal.json')
    try:
        # Atomic stage/publish receipts mean repeated commands are safe.
        if action=='catalog_dr':
            if len(req['files'])!=1:raise ValueError('Expected one track')
            row=req['files'][0]
            if reserved_path(row['source']) or Path(row['source']).suffix.lower() not in ('.flac','.dsf'):
                raise ValueError('Unsupported catalog source')
            file=safe_path(root,row['source'],file=True)
            if stat_info(file)!={k:row[k] for k in ('size','mtime_ns')}:raise ValueError('Stale source')
            result=analyze(file)
            if result.get('payload')!=row['digest']:raise ValueError('Source identity changed')
            value=dict(files=[result])
        elif action=='analyze':value=analyze_request(root,req)
        elif action=='stage':
            if journal.exists():
                old=read_json(journal)
                if old.get('phase')=='verified' and all(old.get(k)==req[k] for k in ('id','epoch','hash')) and matching_tree(root,'_import/'+job,old['files']):
                    value=dict(files=old['files'])
                else:raise ValueError('Uncertain staging; inspection required')
            else:value=stage(root,req,journal)
        elif action=='publish':value=publish(root,req,journal)
        elif action=='sources':value=remove_sources(root,req,results)
        elif action=='cleanup':value=cleanup(root,req,journal)
        else:value=rollback(root,req,journal)
        if action=='sources' and value.get('interrupted'):
            envelope=dict(ok=False,error='InterruptedCleanup',**value)
        else:envelope=dict(ok=True,**value)
    except Exception as exc:
        # No private paths or raw metadata in diagnostic errors.
        envelope=dict(ok=False,error=type(exc).__name__)
    atomic_json(dest,dict(envelope,id=job,epoch=req['epoch'],hash=req['hash'],action=action,version=1))

def heartbeat_state(root,requests,results):
    return dict(version=1,at=time.time(),permissions={
        'library_writable':os.access(root,os.W_OK|os.X_OK),
        'incoming_readable':os.access(root/'_nove',os.R_OK|os.X_OK),
        'incoming_writable':os.access(root/'_nove',os.W_OK|os.X_OK),
        'requests_readable':os.access(requests,os.R_OK|os.X_OK),
        'results_writable':os.access(results,os.W_OK|os.X_OK)})

def retire_singles_stage(root,key,journal):
    """Only after Core retires the published transaction; never remove a file."""
    if not journal.exists():return
    old=read_json(journal)
    if old.get('phase')!='published' or not old.get('singles'):return
    if old.get('id')!=key or not old.get('staging_id'):raise ValueError('Missing staging identity')
    path=safe_path(root,'_import/'+key,missing=True)
    if not path.exists():return
    parent=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        # Keep the original journal when the directory is nonempty or has
        # changed identity. rmdir cannot delete anything inside it.
        fd=os.open(key,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=parent)
        try:
            st=os.fstat(fd)
            if [st.st_dev,st.st_ino]!=old['staging_id'] or os.listdir(fd):
                raise ValueError('Singles staging requires inspection')
            final=os.stat(key,dir_fd=parent,follow_symlinks=False)
            if (final.st_dev,final.st_ino)!=(st.st_dev,st.st_ino):raise ValueError('Staging replaced')
            os.rmdir(key,dir_fd=parent)
            os.fsync(parent)
        finally:os.close(fd)
    finally:os.close(parent)


def run_once(root,requests,results):
    atomic_json(results/'heartbeat.json',heartbeat_state(root,requests,results))
    for marker in requests.glob('*.retire'):
        try:
            key=uuid_text(marker.stem)
            data=read_json(marker)
            if data['id']!=key or any(requests.glob(key+'.*.json')):continue
            retire_singles_stage(root,key,results/(key+'.journal.json'))
            for suffix in ('analyze.json','stage.json','publish.json','cleanup.json','sources.json',
                           'progress.json','journal.json','cleanup-started','sources-started'):
                (results/(key+'.'+suffix)).unlink(missing_ok=True)
            fsync_dir(results)
        except (ValueError,OSError,KeyError,TypeError):continue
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
        import threading
        def heartbeat():
            while True:
                time.sleep(8)
                try:atomic_json(results/'heartbeat.json',heartbeat_state(root,requests,results))
                except OSError:continue
        threading.Thread(target=heartbeat,daemon=True).start()
        while True:
            run_once(root,requests,results)
            time.sleep(2)

if __name__=='__main__':main()
