"""Read-only, incremental metadata scan. Never deletes catalog entries on outage."""
import os
import re
import time
from pathlib import Path
from .db import uid
from protocol.messages import media_path, relative_path

EXTENSIONS = {".flac",".mp3",".dsf",".dff",".wav",".aiff",".aif",".m4a",".ogg",".opus",".wv",".ape",".aac"}
COVER_NAMES = ("cover.jpg","folder.jpg","front.jpg","cover.png","folder.png","front.png","cover.jpeg","folder.jpeg")
FIELDS = ("id","path","title","artist","album","album_artist","genre","disc","track","duration",
          "sample_rate","bits","channels","codec","dr","album_dr","artwork","mtime_ns","size")

def number(value):
    match = re.match(r"\s*(\d+)", str(value or ""))
    return int(match[1]) if match else 0

def read_tags(file, relative):
    import mutagen
    audio = mutagen.File(file)
    if audio is None:
        raise ValueError("Unsupported audio")
    tags = audio.tags or {}
    aliases={
        "title":("TIT2","©nam"),"artist":("TPE1","©ART"),"album":("TALB","©alb"),
        "albumartist":("TPE2","aART"),"genre":("TCON","©gen"),"discnumber":("TPOS","disk"),
        "tracknumber":("TRCK","trkn"),"DYNAMIC RANGE":("TXXX:DYNAMIC RANGE",),
        "ALBUM DYNAMIC RANGE":("TXXX:ALBUM DYNAMIC RANGE",)}
    def tag(*keys, default=""):
        for key in keys:
            for candidate in (key,*aliases.get(key,())):
                try:
                    value=tags.get(candidate)
                except (KeyError,ValueError):
                    continue
                if value:
                    value=getattr(value,"text",value)
                    if isinstance(value,list):
                        if isinstance(value[0],tuple):
                            return str(value[0][0])
                        return "; ".join(str(x) for x in value)
                    return str(value)
        return default
    parts = Path(relative).parts
    artist = tag("artist",default=parts[0] if len(parts)>2 else "")
    info = audio.info
    return dict(title=tag("title",default=file.stem),artist=artist,
        album=tag("album",default=parts[1] if len(parts)>2 else file.parent.name),
        album_artist=tag("albumartist",default=artist),genre=tag("genre"),
        disc=number(tag("discnumber")),track=number(tag("tracknumber",default=file.stem)),
        duration=getattr(info,"length",None),sample_rate=getattr(info,"sample_rate",None),
        bits=getattr(info,"bits_per_sample",None),channels=getattr(info,"channels",None),
        codec=file.suffix[1:].upper(),dr=tag("DYNAMIC RANGE",default=None),
        album_dr=tag("ALBUM DYNAMIC RANGE",default=None))

def scan(store, root, job_id, read=read_tags):
    root = Path(root)
    scanned=changed=errors=0
    batch=[]
    cover_cache={}
    known={r["path"]:r for r in store.all("SELECT id,path,size,mtime_ns FROM tracks")}
    sql = "INSERT INTO tracks("+",".join(FIELDS)+") VALUES ("+",".join("?" for _ in FIELDS)+") ON CONFLICT(path) DO UPDATE SET "+",".join(f"{f}=excluded.{f}" for f in FIELDS[2:])
    def flush():
        with store.connect() as c:
            c.executemany(sql,batch)
            c.execute("UPDATE jobs SET scanned=?,changed=?,errors=? WHERE id=?",(scanned,changed,errors,job_id))
        batch.clear()
    def walk_error(exc):
        raise exc
    try:
        if not root.is_dir():
            raise OSError("Music root is unavailable")
        # No symlink traversal, no file hashing/audio decoding on first index.
        for directory, dirs, names in os.walk(root,followlinks=False,onerror=walk_error):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            candidates = {n.lower():n for n in names}
            cover = next((candidates[x] for x in COVER_NAMES if x in candidates),None)
            if cover:
                cover_cache[directory]=str((Path(directory)/cover).relative_to(root))
            for name in sorted(names):
                file=Path(directory)/name
                if file.suffix.lower() not in EXTENSIONS or file.is_symlink():
                    continue
                scanned+=1
                try:
                    rel=str(file.relative_to(root))
                    relative_path(rel)
                    stat=file.stat()
                    existing=known.get(rel)
                    if existing and existing["size"]==stat.st_size and existing["mtime_ns"]==stat.st_mtime_ns:
                        if scanned%100==0: flush()
                        continue
                    data=read(file,rel)
                    data.update(id=existing["id"] if existing else uid(),path=rel,
                        artwork=cover_cache.get(directory) or cover_cache.get(str(file.parent.parent)),
                        size=stat.st_size,mtime_ns=stat.st_mtime_ns)
                    batch.append(tuple(data.get(f) for f in FIELDS))
                    changed+=1
                except (OSError,ValueError,TypeError,KeyError,AttributeError):
                    errors+=1
                except Exception:
                    # A malformed tag must not abort the library. Don't publish private paths.
                    errors+=1
                if len(batch)>=100 or scanned%100==0:
                    flush()
        flush()
        state="completed" if scanned and not errors else "partial" if scanned else "empty"
        store.execute("UPDATE jobs SET state=?,ended=?,message=? WHERE id=?",
                      (state,time.time(),"Catalog entries retained; no files modified",job_id))
    except Exception:
        flush()
        store.execute("UPDATE jobs SET state='failed',ended=?,message=? WHERE id=?",
                      (time.time(),"Scan interrupted or music root unavailable; existing catalog retained",job_id))

def search(store,q,offset,limit,artist=None,album=None,genre=None):
    conditions=[]; args=[]
    source="tracks t"
    terms=re.findall(r"[^\W_]+",q,flags=re.UNICODE)
    if terms:
        source="tracks_fts JOIN tracks t ON t.rowid=tracks_fts.rowid"
        conditions.append("tracks_fts MATCH ?")
        args.append(" AND ".join('"'+term+'"*' for term in terms[:12]))
    for col,value in (("album_artist",artist),("album",album),("genre",genre)):
        if value is not None:
            conditions.append(f"t.{col}=?"); args.append(value)
    where=" WHERE "+" AND ".join(conditions) if conditions else ""
    total=store.one("SELECT count(*) AS n FROM "+source+where,args)["n"]
    items=store.all("SELECT t.*,COALESCE(p.value,0) AS preference FROM "+source+
        " LEFT JOIN preferences p ON p.track_id=t.id"+where+
        " ORDER BY t.album_artist COLLATE NOCASE,t.album COLLATE NOCASE,t.disc,t.track,t.path LIMIT ? OFFSET ?",[*args,limit,offset])
    return {"total":total,"items":items}
