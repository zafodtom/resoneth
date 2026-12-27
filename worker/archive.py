"""Offline Import Worker operations. Verified copies only, never replace a live release."""
import argparse
import json
import os
import shutil
from pathlib import Path
from uuid import uuid4

from core.ingest_shared import (safe_path,enumerate_files,file_hash,signature,atomic_json,
    read_json,relparts,reserved_path,uuid_text,directory,rename_noreplace,canon)
from .ingest import copy_exclusive

def inventory(root,folder):
    base=safe_path(root,folder)
    if not base.is_dir():raise ValueError('Missing source directory')
    rows=enumerate_files(root,folder)
    if not rows:raise ValueError('Empty release')
    result=[]
    for row in rows:
        source=safe_path(root,row['path'],file=True)
        rel=str(source.relative_to(base))
        if reserved_path(rel):raise ValueError('Nested working directory')
        result.append(dict(name=rel,size=row['size'],sha256=file_hash(source)))
    if len({canon(r['name']) for r in result})!=len(result):raise ValueError('Ambiguous paths')
    if rows!=enumerate_files(root,folder):raise ValueError('Source changed')
    return result

def preview(root,folder):
    if len(relparts(folder))<2 or reserved_path(folder):
        raise ValueError('Select an active release folder')
    rows=inventory(root,folder)
    if not any(Path(r['name']).suffix.lower() in ('.flac','.dsf','.dff') for r in rows):
        raise ValueError('Missing album audio')
    return dict(version=1,folder=folder,files=rows)

def copy_tree(root,source,dest,rows):
    if shutil.disk_usage(root).free<sum(r['size'] for r in rows)+1048576:
        raise ValueError('Insufficient free space')
    if safe_path(root,dest,missing=True).exists():raise ValueError('Occupied working directory')
    directory(root,dest)
    for row in rows:
        name=row['name']
        src=safe_path(root,source+'/'+name,file=True)
        path=dest+'/'+name
        directory(root,'/'.join(relparts(path)[:-1]))
        copy_exclusive(src,safe_path(root,path,missing=True))
    if inventory(root,dest)!=rows or inventory(root,source)!=rows:
        raise ValueError('Archive verification failed')

def backup(root,folder,confirmed):
    plan=preview(root,folder)
    if signature(plan)!=confirmed:raise ValueError('Stale archive preview')
    key=str(uuid4())
    work='_import/'+key
    target='_nahrazene/'+key
    directory(root,'_nahrazene')
    copy_tree(root,folder,work+'/media',plan['files'])
    atomic_json(safe_path(root,work)/'manifest.json',dict(plan=plan,hash=confirmed,id=key))
    rename_noreplace(safe_path(root,work),safe_path(root,target,missing=True))
    verify(root,key,confirmed)
    return key

def verify(root,key,confirmed):
    folder='_nahrazene/'+uuid_text(key)
    manifest=read_json(safe_path(root,folder+'/manifest.json',file=True))
    plan=manifest['plan']
    if (manifest['id']!=key or plan['version']!=1 or signature(plan)!=confirmed or
            manifest['hash']!=confirmed or inventory(root,folder+'/media')!=plan['files']):
        raise ValueError('Archive mismatch')
    return plan

def restore(root,key,confirmed):
    plan=verify(root,key,confirmed)
    dest='_import/'+str(uuid4())+'/restored'
    copy_tree(root,'_nahrazene/'+key+'/media',dest,plan['files'])
    return dest

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['preview','backup','verify','restore'])
    parser.add_argument('release_or_id')
    parser.add_argument('--confirm')
    args=parser.parse_args()
    root=Path(os.environ['RESONETH_MUSIC'])
    os.umask(0o007)
    if args.action=='preview':
        plan=preview(root,args.release_or_id)
        print(json.dumps(dict(plan=plan,hash=signature(plan)),ensure_ascii=False))
        return
    if not args.confirm:parser.error('Provide the reviewed manifest hash')
    result={'backup':backup,'verify':verify,'restore':restore}[args.action](root,args.release_or_id,args.confirm)
    print('Verified' if args.action=='verify' else result)

if __name__=='__main__':main()
