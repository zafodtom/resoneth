"""Pure, bounded import path and journal helpers. No DB or network access."""
import ctypes
import errno
import hashlib
import json
import os
import re
import stat
import unicodedata
from pathlib import Path, PurePosixPath
from uuid import UUID

RESERVED = frozenset(('_nove','_import','_nahrazene','_data'))
AUDIO = frozenset(('.flac','.dsf','.dff'))
IMAGES = frozenset(('.jpg','.jpeg','.png','.tiff','.tif','.bmp','.webp'))
ART = IMAGES | {'.pdf'}
MATERIAL = ART | {'.txt','.nfo','.log','.lrc','.cue','.m3u','.m3u8'}
MAX_FILES=2000
MAX_JSON=16*1024*1024

def reserved_path(value):
    return any(p.casefold() in RESERVED for p in PurePosixPath(value).parts)

def canon(value):
    return unicodedata.normalize('NFC',str(value)).casefold()

def component(value):
    value=unicodedata.normalize('NFC',str(value)).strip()
    value=re.sub(r'[<>:"/\\|?*\x00-\x1f]', '-', value).rstrip('. ')
    if not value or value in ('.','..') or value.startswith('.') or canon(value) in RESERVED:
        raise ValueError('Neplatný název složky nebo souboru')
    if re.fullmatch(r'(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?',value):
        value='_'+value
    if len(value.encode('utf-8'))>220:
        raise ValueError('Příliš dlouhý název')
    return value

def relparts(value):
    if not isinstance(value,str) or not value or len(value.encode())>1600 or '\\' in value or any(ord(x)<32 for x in value):
        raise ValueError('Neplatná cesta')
    parts=value.split('/')
    if any(x in ('','.','..') for x in parts):
        raise ValueError('Neplatná cesta')
    return parts

def safe_path(root, relative, *, missing=False, file=False, listing=None):
    """Reject symlinks, case ambiguity and hardlinked files; recheck every operation."""
    parts=relparts(relative)
    root=Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Zdroj není dostupný')
    current=root
    for i,part in enumerate(parts):
        if not current.is_dir() or current.is_symlink():
            raise ValueError('Neplatná nadřazená složka')
        # Only a single read-only preview may share a directory listing.
        # Bind it to the directory inode and change time. All file checks
        # and every confirmation, write and deletion still run independently.
        if listing is None:
            folded=canon(part)
            matches=[e.name for e in os.scandir(current) if canon(e.name)==folded]
        else:
            st=current.lstat()
            key=(current,st.st_dev,st.st_ino,st.st_ctime_ns,st.st_mtime_ns)
            if key not in listing:
                names={}
                with os.scandir(current) as entries:
                    for e in entries:names.setdefault(canon(e.name),[]).append(e.name)
                listing[key]=names
            matches=listing[key].get(canon(part),[])
        if matches and matches!=[part]:
            raise ValueError('Kolize názvu')
        current=current/part
        try:
            st=current.lstat()
        except FileNotFoundError:
            if missing:
                return current.joinpath(*parts[i+1:])
            raise
        if stat.S_ISLNK(st.st_mode) or not (stat.S_ISDIR(st.st_mode) or stat.S_ISREG(st.st_mode)):
            raise ValueError('Odkaz nebo speciální soubor')
        if stat.S_ISREG(st.st_mode) and st.st_nlink!=1:
            raise ValueError('Vícenásobný hardlink')
        if i<len(parts)-1 and not stat.S_ISDIR(st.st_mode):
            raise ValueError('Kolize souboru a složky')
    if file and not current.is_file():
        raise ValueError('Soubor není dostupný')
    return current

def directory(root, relative):
    for i in range(1,len(relparts(relative))+1):
        p=safe_path(root,'/'.join(relparts(relative)[:i]),missing=True)
        try:
            p.mkdir()
            fsync_dir(p.parent)
        except FileExistsError:
            if not p.is_dir() or p.is_symlink(): raise
    return safe_path(root,relative)

def stat_info(file):
    s=file.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1:
        raise ValueError('Neplatný vstupní soubor')
    return dict(size=s.st_size,mtime_ns=s.st_mtime_ns)

def file_hash(file):
    before=stat_info(file)
    fd=os.open(file,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as f:
        opened=os.fstat(f.fileno())
        if opened.st_nlink!=1 or not stat.S_ISREG(opened.st_mode):
            raise ValueError('Neplatný vstup')
        result=hashlib.file_digest(f,'sha256').hexdigest()
    if stat_info(file)!=before:
        raise ValueError('Soubor se změnil')
    return result

def canonical(data):
    return json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)

def signature(data):
    return hashlib.sha256(canonical(data).encode()).hexdigest()

def uuid_text(value):
    if str(UUID(value))!=value:
        raise ValueError('Neplatný identifikátor')
    return value

def fsync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)

def atomic_json(path, data):
    raw=canonical(data).encode()
    if len(raw)>MAX_JSON:
        raise ValueError('Příliš velký manifest')
    import secrets
    tmp=path.with_name('.'+path.name+'.'+secrets.token_hex(8))
    fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o660)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path); fsync_dir(path.parent)
    finally:
        if tmp.exists(): tmp.unlink()

def read_json(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as f:
        data=f.read(MAX_JSON+1)
    if len(data)>MAX_JSON: raise ValueError('Příliš velký manifest')
    return json.loads(data)

def rename_noreplace(source,target):
    """Linux atomic no-clobber; fail closed on unsupported filesystem/kernel."""
    if source.stat().st_dev!=target.parent.stat().st_dev:
        raise OSError(errno.EXDEV,'Different filesystems')
    libc=ctypes.CDLL(None,use_errno=True)
    fn=getattr(libc,'renameat2',None)
    if fn is None: raise OSError(errno.ENOSYS,'renameat2 unavailable')
    fn.argtypes=[ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint]
    fn.restype=ctypes.c_int
    if fn(-100,os.fsencode(source),-100,os.fsencode(target),1):
        code=ctypes.get_errno()
        raise OSError(code,os.strerror(code))
    fsync_dir(source.parent)
    if source.parent!=target.parent: fsync_dir(target.parent)

def classify(path):
    suffix=PurePosixPath(path).suffix.lower()
    if suffix in ('.mp4','.mkv','.mov','.avi','.webm'):return 'video'
    if suffix in AUDIO:return 'audio'
    if suffix in ART:return 'artwork'
    if suffix in MATERIAL:return 'material'
    return 'unknown'

def default_selected(path):
    if classify(path)=='audio':return PurePosixPath(path).suffix.lower()=='.flac'
    return classify(path) not in ('unknown','video') and PurePosixPath(path).suffix.lower() not in ('.cue','.m3u','.m3u8')

def enumerate_files(root,relative):
    start=safe_path(root,relative)
    rows=[]
    def failed(exc): raise exc
    for base,dirs,files in os.walk(start,followlinks=False,onerror=failed):
        for d in dirs:
            safe_path(root,str((Path(base)/d).relative_to(root)))
        for name in sorted(files):
            path=str((Path(base)/name).relative_to(root))
            f=safe_path(root,path,file=True)
            rows.append(dict(path=path,**stat_info(f)))
            if len(rows)>MAX_FILES: raise ValueError('Příliš mnoho souborů')
    return sorted(rows,key=lambda x:x['path'])

def cue_bytes(raw,source,rows):
    """Only local UTF-8 FILE references with unambiguous selected destinations."""
    if len(raw)>1024*1024 or b'\0' in raw:raise ValueError('Unsafe CUE')
    text=raw.decode('utf-8-sig')
    parent=PurePosixPath(source).parent
    output=[];found=False
    for line in text.splitlines(keepends=True):
        if re.match(r'(?i)^\s*FILE\b',line):
            m=re.fullmatch(r'(?i)([ \t]*FILE[ \t]+)(?:"([^"]+)"|(\S+))([ \t]+(?:WAVE|FLAC|AIFF|MP3|BINARY)[ \t]*\r?\n?)',line)
            if not m:raise ValueError('Unsupported FILE')
            ref=(m[2] or m[3]).replace('\\','/')
            relparts(ref)
            matches=[r['dest'] for r in rows if r['role']=='audio' and canon(r['source'])==canon(str(parent/ref))]
            if len(matches)!=1 or '"' in matches[0]:raise ValueError('Unresolved CUE')
            line=m[1]+'"'+matches[0]+'"'+m[4]
            found=True
        output.append(line)
    if not found:raise ValueError('Missing FILE')
    return ''.join(output).encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8')

def file_identity(st):
    return [st.st_dev,st.st_ino,st.st_ctime_ns,st.st_size,st.st_mtime_ns]

def folder_identity(root,path):
    folder=safe_path(root,path)
    st=folder.lstat()
    if not stat.S_ISDIR(st.st_mode):raise ValueError('Not a directory')
    return [st.st_dev,st.st_ino]

def source_snapshot(root,folder,names=None):
    """Bound a confirmation to one incoming directory and its exact observed entries."""
    parts=relparts(folder)
    if len(parts)!=2 or parts[0]!='_nove' or parts[1].startswith('.') or reserved_path(parts[1]):
        raise ValueError('Invalid source directory')
    base=safe_path(root,folder)
    dirs={'_nove':folder_identity(root,'_nove'),folder:folder_identity(root,folder)}
    if dirs[folder][0]!=dirs['_nove'][0]:raise ValueError('Nested mount')
    files={}
    if names is None:
        names=[row['path'] for row in enumerate_files(root,folder)]
        def fail(exc):raise exc
        for parent,children,_ in os.walk(base,onerror=fail):
            for child in children:
                path=(Path(parent)/child).relative_to(root).as_posix()
                dirs[path]=folder_identity(root,path)
                if len(dirs)>MAX_FILES:raise ValueError('Too many directories')
    for name in sorted(names):
        tokens=relparts(name)
        if tokens[:2]!=parts or len(tokens)<3:raise ValueError('Outside source')
        try:
            path=safe_path(root,name,file=True)
            for i in range(3,len(tokens)):
                directory='/'.join(tokens[:i])
                dirs[directory]=folder_identity(root,directory)
            files[name]=file_identity(path.lstat())
        except FileNotFoundError:files[name]=None
    if any(v[0]!=dirs[folder][0] for v in [*dirs.values(),*files.values()] if v):
        raise ValueError('Nested mount')
    return dict(folder=folder,dirs=dirs,files=files)

def legacy_evidence(root, journal, job, epoch, digest, target, originals, folder):
    """Prove continuity when a published journal lacks the parent inode.

    Require the original file identities as well as a fresh, complete source
    snapshot. Never infer ownership from a name, a digest or a legacy job alone.
    """
    snapshot=source_snapshot(root,folder)
    if (journal.get('phase')!='published' or journal.get('id')!=job or
            journal.get('hash')!=digest or journal.get('epoch')!=epoch or
            reserved_path(target) or folder_identity(root,target)!=journal.get('directory_id') or
            folder_identity(root,target)==snapshot['dirs'][folder] or not originals or
            journal.get('folders',{}).get(folder,snapshot['dirs'][folder])!=snapshot['dirs'][folder]):
        raise ValueError('Missing publication proof')
    published={f['dest']:f['sha256'] for f in journal['files']}
    for path,entry in originals.items():
        current=snapshot['files'].get(path)
        if (not current or current[:3]!=journal.get('source_ids',{}).get(path) or
                file_hash(safe_path(root,path,file=True))!=entry['sha256'] or
                file_hash(safe_path(root,target+'/'+entry['dest'],file=True))!=published.get(entry['dest'])):
            raise ValueError('Unverified original or target')
    if source_snapshot(root,folder)!=snapshot:raise ValueError('Source changed')
    return snapshot


def generated_cover(row):
    """The only synthetic plan entry. Bounded JPEG bytes, hash-bound to immutable plan."""
    import base64
    import io
    from PIL import Image
    if row.get('source') not in ('@external-cover','@embedded-cover') or row.get('dest')!='cover.jpg' or row.get('role')!='artwork' or row.get('changes'):
        raise ValueError('Invalid generated cover')
    raw=base64.b64decode(row['image'],validate=True)
    if not 0<len(raw)<=4*1024*1024 or len(raw)!=row['size'] or hashlib.sha256(raw).hexdigest()!=row['sha256']:
        raise ValueError('Cover hash mismatch')
    with Image.open(io.BytesIO(raw),formats=['JPEG']) as image:
        if image.width*image.height>12_000_000:raise ValueError('Cover too large')
        image.verify()
    return raw
