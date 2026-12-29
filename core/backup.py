"""Private, operator-only snapshot and isolated restore. Never replace a live DB."""
import argparse
import hashlib
import json
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from .catalog import validate
from .selection import references, media_file


def copy_db(source, target):
    target.touch(mode=0o600,exist_ok=False)
    with closing(sqlite3.connect(source.absolute().as_uri()+'?mode=ro',uri=True)) as src, \
         closing(sqlite3.connect(target)) as dst:
        # A committed snapshot must not lose the filesystem recovery journal.
        if src.execute('PRAGMA user_version').fetchone()[0] in (7,8):
            src.execute('BEGIN')
            if src.execute("SELECT 1 FROM import_jobs WHERE state NOT IN ('completed','cancelled','failed','rolled_back') LIMIT 1").fetchone():
                raise ValueError('Finish or recover import before creating a DB-only backup')
        src.backup(dst,pages=256)
        if dst.execute('PRAGMA user_version').fetchone()[0] in (5,6,7,8):
            dst.execute('PRAGMA secure_delete=ON')
            dst.execute("UPDATE external_fields SET value=NULL,expires=0 WHERE provider='Discogs' AND (value IS NOT NULL OR field='detail')")
            dst.commit()
        validate(dst)
        if dst.execute('PRAGMA user_version').fetchone()[0] not in (1,2,3,4,5,6,7,8):
            raise ValueError('Unsupported schema')
        dst.execute('SELECT id FROM tracks LIMIT 1')
        dst.execute('SELECT id FROM devices LIMIT 1')
        dst.execute('PRAGMA journal_mode=DELETE')


def digest(file):
    with file.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def snapshot(db, destination, config=None):
    destination.mkdir(mode=0o700,exist_ok=False)
    files=['resoneth.sqlite']
    copy_db(db,destination/files[0])
    for name in references(destination/files[0]):
        target=media_file(destination/files[0],name)
        target.parent.mkdir(mode=0o700,exist_ok=True)
        shutil.copyfile(media_file(db,name),target)
        if digest(target)!=target.stem:
            raise ValueError('Media mismatch')
        files.append('encyclopedia/'+name)
    if config:
        files.append('.env')
        shutil.copyfile(config,destination/'.env')
        (destination/'.env').chmod(0o600)
    (destination/'manifest.json').write_text(json.dumps({f:digest(destination/f) for f in files}))


def restore(source,destination):
    manifest=json.loads((source/'manifest.json').read_text())
    if not isinstance(manifest,dict) or 'resoneth.sqlite' not in manifest:
        raise ValueError('Invalid snapshot')
    destination.mkdir(mode=0o700,exist_ok=False)
    for name,value in manifest.items():
        file=source/name
        if name not in ('resoneth.sqlite','.env'):
            if name!='encyclopedia/'+file.name or media_file(source/'resoneth.sqlite',file.name)!=file or value!=file.stem:
                raise ValueError('Invalid media')
        if file.is_symlink() or digest(file)!=value:
            raise ValueError('Snapshot mismatch')
    copy_db(source/'resoneth.sqlite',destination/'resoneth.sqlite')
    for name in references(destination/'resoneth.sqlite'):
        if 'encyclopedia/'+name not in manifest:
            raise ValueError('Missing media')
        target=media_file(destination/'resoneth.sqlite',name)
        target.parent.mkdir(mode=0o700,exist_ok=True)
        shutil.copyfile(media_file(source/'resoneth.sqlite',name),target)
    if '.env' in manifest:
        shutil.copyfile(source/'.env',destination/'.env')
        (destination/'.env').chmod(0o600)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['snapshot','restore'])
    parser.add_argument('source',type=Path)
    parser.add_argument('destination',type=Path)
    parser.add_argument('--config',type=Path)
    args=parser.parse_args()
    if args.action=='snapshot':
        snapshot(args.source,args.destination,args.config)
    else:
        restore(args.source,args.destination)
    print('SQLite and foreign keys verified')
