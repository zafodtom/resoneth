"""Read-only, incremental metadata scan. Never deletes catalog entries on outage."""
import os
import sqlite3
import re
import time
from pathlib import Path
from .db import uid
from .albums import series
from .catalog import disc_folder, disc_agrees, DISC_MARK
import json
from collections import Counter, defaultdict
from .identity import fingerprint
from .ingest_shared import reserved_path
from .management import project, CREDITS
from protocol.messages import media_path, relative_path

EXTENSIONS = {".flac",".mp3",".dsf",".dff",".wav",".aiff",".aif",".m4a",".ogg",".opus",".wv",".ape",".aac"}
COVER_NAMES = ("cover.jpg","folder.jpg","front.jpg","cover.png","folder.png","front.png","cover.jpeg","folder.jpeg")
FIELDS = ("id","path","title","artist","album","album_artist","genre","disc","track","duration",
          "sample_rate","bits","channels","codec","dr","album_dr","artwork","mtime_ns","size")

def number(value):
    match = re.match(r"\s*(\d+)", str(value or ""))
    return int(match[1]) if match else 0

def embedded_covers(audio):
    """Use the same bounded front-cover selection in the scanner and the artwork endpoint."""
    tags=getattr(audio,'tags',None) or {}
    pictures=getattr(audio,'pictures',[]) or [v for k,v in tags.items() if str(k).startswith('APIC')]
    for pic in sorted(pictures,key=lambda p:getattr(p,'type',3)!=3):
        if getattr(pic,'type',3) in (0,3) and getattr(pic,'mime','') in ('image/jpeg','image/png','image/webp') and 0<len(pic.data)<=16*1024*1024:
            yield pic.data,pic.mime
    for pic in tags.get('covr',[]) or []:
        if isinstance(pic,bytes) and 0<len(pic)<=16*1024*1024:
            if pic.startswith(b'\xff\xd8\xff'):
                yield bytes(pic),'image/jpeg'
            elif pic.startswith(b'\x89PNG\r\n\x1a\n'):
                yield bytes(pic),'image/png'


def read_tags(file, relative):
    import mutagen
    audio = mutagen.File(file)
    if audio is None:
        raise ValueError("Unsupported audio")
    tags = audio.tags or {}
    aliases={
        "releasetype":("musicbrainz_albumtype",),"disctotal":("totaldiscs","TXXX:TOTALDISCS"),"orchestra":("TXXX:ORCHESTRA",),
        "soloist":("TXXX:SOLOIST",),"producer":("TXXX:PRODUCER",),"composer":("TCOM","©wrt"),"lyricist":("TEXT",),"conductor":("TPE3",),
        "originaldate":("TDOR","TORY"),"tracktotal":("totaltracks","TXXX:TRACKTOTAL"),"date":("TDRC","TYER","©day"),"compilation":("TCMP","cpil"),
        "label":("LABEL","TPUB","publisher"),"catalognumber":("CATALOGNUMBER","catalogno","TXXX:CATALOGNUMBER"),"media":("MEDIA","TMED"),
        "isrc":("TSRC",),"edition":("TXXX:EDITION","TXXX:Edition"),"title":("TIT2","©nam"),"artist":("TPE1","©ART"),"album":("TALB","©alb"),
        "albumartist":("TPE2","aART"),"genre":("TCON","©gen"),"discnumber":("TPOS","disk"),
        "tracknumber":("TRCK","trkn"),"DYNAMIC RANGE":("TXXX:DYNAMIC RANGE",),
        "ALBUM DYNAMIC RANGE":("TXXX:ALBUM DYNAMIC RANGE",)}
    for role in ('artist','albumartist',*CREDITS):
        aliases['musicbrainz_'+role+'id']=('TXXX:MusicBrainz '+('Album Artist' if role=='albumartist' else role.title())+' Id',)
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
                            return "/".join(map(str,value[0]))
                        return "; ".join(str(x) for x in value)
                    return str(value)
        return default
    parts = Path(relative).parts
    artist = tag("artist",default=parts[0] if len(parts)>2 else "")
    # A guest credit is not a new cover artist. Only use the directory when
    # a performer credit explicitly starts with that same name.
    album_credit=tag("albumartist")
    if not album_credit and len(parts)>2:
        first=re.split(r"(?i)\s+(?:feat\.?|featuring|ft\.?)\s+|;",artist,1)[0].strip()
        if first.casefold()==parts[0].casefold():
            album_credit=parts[0]
    info = audio.info
    raw={k:tag(k) for k in aliases}
    embedded=next(embedded_covers(audio),None) is not None
    discs=number(tag("disctotal")) or number(tag("discnumber").partition("/")[2])
    return dict(raw_tags=raw,embedded=embedded,discs=discs,title=tag("title",default=file.stem),artist=artist,
        album=tag("album",default=parts[1] if len(parts)>2 else file.parent.name),
        album_artist=album_credit or artist,genre=tag("genre"),
        disc=number(tag("discnumber")),track=number(tag("tracknumber",default=file.stem)),
        duration=getattr(info,"length",None),sample_rate=getattr(info,"sample_rate",None),
        bits=getattr(info,"bits_per_sample",None),channels=getattr(info,"channels",None),
        codec=file.suffix[1:].upper(),dr=tag("DYNAMIC RANGE",default=None),
        album_dr=tag("ALBUM DYNAMIC RANGE",default=None))

def retain_editions(c, known, moved):
    # Reuse an edition UUID only for an exact, complete membership match.
    if not moved:
        return
    old=defaultdict(set)
    for t in known.values():
        old[t['release_id']].add(t['id'])
    for release in {known[p]['release_id'] for p in moved}:
        if not release:
            continue
        row=c.execute('SELECT release_id FROM catalog WHERE track_id=?',(next(iter(old[release])),)).fetchone()
        if not row or row[0]==release:
            continue
        new=row[0]
        if new in old or old[release]!={r[0] for r in c.execute('SELECT track_id FROM catalog WHERE release_id=?',(new,))}:
            continue
        target=c.execute('SELECT folder,series FROM albums WHERE id=?',(new,)).fetchone()
        if target:
            c.execute('UPDATE albums SET folder=?,series=? WHERE id=?',(target[0],target[1],release))
            c.execute('UPDATE catalog SET album_id=? WHERE album_id=?',(release,new))
            c.execute('UPDATE identities SET album_id=? WHERE album_id=?',(release,new))


def scan(store, root, job_id, read=read_tags, full=False):
    root = Path(root)
    scanned=changed=errors=0
    batch=[]
    seen=set()
    cover_cache={}
    related=defaultdict(list)
    sql = "INSERT INTO tracks("+",".join(FIELDS)+") VALUES ("+",".join("?" for _ in FIELDS)+") ON CONFLICT(id) DO UPDATE SET "+",".join(f"{f}=excluded.{f}" for f in FIELDS[1:])
    class Cancelled(Exception):
        pass
    def flush():
        with store.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT 1 FROM import_reservations LIMIT 1").fetchone():
                raise Cancelled
            if c.execute("SELECT 1 FROM jobs WHERE id=? AND state='cancelling'",(job_id,)).fetchone():
                raise Cancelled
            # Resolve locks against the latest committed values inside this batch.
            for t in batch:
                locked=[r[0] for r in c.execute('SELECT field FROM edits WHERE track_id=?',(t['id'],))]
                if locked:
                    row=c.execute('SELECT t.*,x.year,x.edition,x.raw_tags FROM tracks t JOIN catalog x ON t.id=x.track_id WHERE t.id=?',(t['id'],)).fetchone()
                    extra=json.loads(row['raw_tags'] or '{}')
                    tags=t.get('raw_tags')
                    for k in locked:
                        if tags is not None:
                            tags.pop('musicbrainz_'+k.replace('_','')+'id',None)
                        if k in (*CREDITS,'label','catalognumber','originaldate','isrc'):
                            if tags is None:
                                t['raw_tags']=tags={}
                            tags[k]=extra.get(k,'')
                        else:
                            t[k]=row[k]
                            if tags is not None:
                                field={'album_artist':'albumartist','track':'tracknumber','year':'date'}.get(k,k)
                                tags[field]=str(row[k] or '')
            c.executemany(sql,(tuple(t.get(f) for f in FIELDS) for t in batch))
            for t in batch:
                c.execute("INSERT OR REPLACE INTO sources VALUES(?,?)",(t['id'],t['digest']))
                c.execute("INSERT OR REPLACE INTO media_info VALUES(?,?,?)",(t['id'],t.get('discs',0),int(t.get('embedded',False))))
                project(c,t)
                if t['path'] not in known:
                    c.execute("DELETE FROM unavailable WHERE track_id=?",(t['id'],))
            c.execute("UPDATE jobs SET scanned=?,changed=?,errors=? WHERE id=?",(scanned,changed,errors,job_id))
        batch.clear()
    checked = 0
    def check_cancel():
        nonlocal checked
        now = time.monotonic()
        if now-checked >= .5:
            checked = now
            if store.one("SELECT 1 FROM jobs WHERE id=? AND state='cancelling'",(job_id,)):
                raise Cancelled

    def walk_error(exc):
        raise exc
    try:
        if not root.is_dir():
            raise OSError("Music root is unavailable")
        if store.one("SELECT 1 FROM import_reservations LIMIT 1"):
            raise OSError("Import publication reserved")
        known={r["path"]:r for r in store.all("SELECT id,path,size,mtime_ns,digest,artwork,release_id FROM tracks LEFT JOIN sources s ON id=s.track_id LEFT JOIN catalog x ON id=x.track_id")}
        # Previously indexed work files must never be selectable or reattached.
        excluded={p:r for p,r in known.items() if reserved_path(p)}
        if excluded:
            with store.connect() as c:
                c.executemany("INSERT OR IGNORE INTO unavailable VALUES(?,?)",
                              ((r['id'],time.time()) for r in excluded.values()))
        known={p:r for p,r in known.items() if p not in excluded}
        original_releases={r['release_id'] for r in known.values()}
        files=[]
        # Enumerate before matching so duplicates never depend on traversal order.
        for directory, dirs, names in os.walk(root,followlinks=False,onerror=walk_error):
            check_cancel()
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not reserved_path(d))
            candidates = {n.lower():n for n in names}
            cover = next((candidates[x] for x in COVER_NAMES if x in candidates),None)
            if not cover:
                images=[n for n in sorted(names) if Path(n).suffix.lower() in ('.jpg','.jpeg','.png','.webp')
                        and not re.search(r'back|rear|booklet|tray|inside|inlay|scan|disc\d',n,re.I)]
                shortlist=[n for n in images if re.search(r'front|cover|folder',n,re.I) or ' - ' in n or ' – ' in n or Path(n).stem.casefold()==Path(directory).name.casefold()]
                cover=min(shortlist,key=lambda n:('front' not in n.lower(),len(n)),default=None)
            if cover:
                parent=Path(directory)
                if parent.name.casefold() in ('covers','artwork'):
                    related[parent.parent].append(str((parent/cover).relative_to(root)))
                else:
                    edition,disc=disc_folder(parent)
                    if disc:
                        related[(edition,series(parent/"track"))].append(str((parent/cover).relative_to(root)))
                cover_cache[directory]=str((Path(directory)/cover).relative_to(root))
            for name in sorted(names):
                file=Path(directory)/name
                if file.suffix.lower() not in EXTENSIONS or file.is_symlink():
                    continue
                files.append(file)
        store.execute("UPDATE jobs SET total=? WHERE id=?",(len(files),job_id))
        pending=[]
        needs_matching=bool(known.keys()-{str(f.relative_to(root)) for f in files})
        old=Counter(t['digest'] for t in known.values())
        current=Counter()
        for file in files:
            check_cancel()
            rel=str(file.relative_to(root))
            seen.add(rel)
            existing=known.get(rel)
            folder=file.parent
            edition,disc=disc_folder(folder)
            artwork=(cover_cache.get(str(folder)) or
                     (cover_cache.get(str(folder.parent)) if disc or len(Path(rel).parts)>3 else None) or
                     next(iter(related[(edition,series(file))]),None) or next(iter(related[folder]),None) or
                     (next(iter(related[folder.parent]),None) if disc else None))
            try:
                relative_path(rel)
                stat=file.stat()
                if not full and existing and existing['digest'] and not existing['digest'].startswith('.mp3:') and existing['artwork']==artwork and (
                        existing['size'],existing['mtime_ns'])==(stat.st_size,stat.st_mtime_ns):
                    current[existing['digest']]+=1
                    scanned+=1
                else:
                    digest=fingerprint(file,check_cancel) if needs_matching else None
                    current[digest]+=1
                    pending.append((file,rel,stat,digest,artwork))
            except (ValueError,OSError):
                errors+=1
                scanned+=1
            if (len(pending)+scanned)%100==0:
                store.execute("UPDATE jobs SET scanned=?,message=? WHERE id=?",(scanned,
                    f"Ověřuji otisky · {len(pending)}" if needs_matching else "",job_id))
        missing={t['digest']:t for p,t in known.items() if p not in seen}
        detached=original_releases-{known[p]['release_id'] for p in seen.intersection(known)}
        moved=set()
        complete=not errors
        for file,rel,stat,digest,artwork in pending:
            check_cancel()
            if len(batch)>=50:
                flush()
            scanned+=1
            try:
                if not needs_matching:
                    digest=fingerprint(file,check_cancel)
                existing=known.get(rel)
                if (existing and existing['digest'] and existing['digest']!=digest
                        and existing['digest'].startswith(('.flac:', '.mp3v2:', '.dsf:'))):
                    # Do not silently attach a different recording to the same history.
                    store.execute("INSERT OR IGNORE INTO unavailable VALUES(?,?)",(existing['id'],time.time()))
                    errors+=1
                    continue
                if not existing and complete and digest and old[digest]==current[digest]==1:
                    existing=missing.get(digest)
                data=read(file,rel)
                _,disc=disc_folder(file.parent)
                if disc and disc_agrees(data,disc):
                    data['disc']=data.get('disc') or disc
                    data['album']=' '.join(DISC_MARK.sub(' ',data['album']).strip(' -_.').split()) or data['album']
                data['scanning']=True
                data['detached_albums']=detached
                data['original_releases']=original_releases
                latest=file.stat()
                if (latest.st_size,latest.st_mtime_ns)!=(stat.st_size,stat.st_mtime_ns):
                    raise ValueError('File changed during scan')
                if existing and existing['path']!=rel:
                    moved.add(existing['path'])
                    data['moved']=True
                data.update(id=existing["id"] if existing else uid(),path=rel,digest=digest,
                    artwork=artwork,size=stat.st_size,mtime_ns=stat.st_mtime_ns)
                batch.append(data)
                changed+=1
            except (Cancelled,sqlite3.Error):
                raise
            except (OSError,ValueError,TypeError,KeyError,AttributeError):
                errors+=1
            except Exception:
                # A malformed tag must not abort the library. Don't publish private paths.
                errors+=1
        flush()
        state="completed" if scanned and not errors else "partial" if scanned else "empty"
        with store.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT 1 FROM import_reservations LIMIT 1").fetchone():
                raise Cancelled
            if c.execute("SELECT 1 FROM jobs WHERE id=? AND state='cancelling'",(job_id,)).fetchone():
                raise Cancelled
            if not root.is_dir():
                state="failed"
            if state=="completed":
                # Do not infer removals from an empty, failed, partial or disjoint mount.
                if known and not moved and not seen.intersection(known):
                    state="partial"
                else:
                    # A complete retag of one edition is a rename, just like a folder move.
                    current_ids=dict(c.execute("SELECT track_id,release_id FROM catalog"))
                    changed_keys={p for p,t in known.items() if current_ids.get(t['id'])!=t['release_id']}
                    retain_editions(c,known,moved|changed_keys)
                    c.executemany("INSERT OR IGNORE INTO unavailable VALUES(?,?)",
                        ((known[p]["id"],time.time()) for p in known.keys()-seen-moved))
                    c.executemany("DELETE FROM unavailable WHERE track_id=?",
                        ((known[p]["id"],) for p in seen.intersection(known)))
            if state=="completed" and changed:
                # Reflect an unambiguous full retag without changing the album ID.
                c.execute("""WITH uniform AS MATERIALIZED (
                    SELECT x.album_id, min(t.album) title,min(t.album_artist) artist
                    FROM catalog x JOIN tracks t ON t.id=x.track_id
                    WHERE t.id NOT IN (SELECT track_id FROM unavailable)
                    GROUP BY x.album_id HAVING min(t.album)=max(t.album) AND min(t.album)<>''
                        AND min(t.album_artist)=max(t.album_artist) AND min(t.album_artist)<>'')
                    UPDATE albums SET title=u.title,artist=u.artist FROM uniform u
                    WHERE albums.id=u.album_id AND NOT albums.joined AND NOT albums.review
                    AND (albums.title<>u.title OR albums.artist<>u.artist)""")
            c.execute("DELETE FROM albums WHERE id NOT IN (SELECT album_id FROM catalog)")
            c.execute("UPDATE jobs SET state=?,ended=?,message=? WHERE id=?",
                      (state,time.time(),{"failed":"Zdroj hudby přestal být dostupný.","empty":"Nenalezeny žádné zvukové soubory.",
                       "partial":"Některé soubory nelze přečíst nebo se změnil zdroj. Dostupnost zachována."}.get(state,""),job_id))
    except Cancelled:
        store.execute("UPDATE jobs SET state='cancelled',ended=? WHERE id=?",(time.time(),job_id))
    except sqlite3.Error:
        raise
    except Exception:
        store.execute("UPDATE jobs SET state='failed',ended=?,message=? WHERE id=?",
                      (time.time(),"Indexace přerušena. Zkontrolujte dostupnost a práva složky s hudbou.",job_id))

def search(store,q,offset,limit,artist=None,album=None,genre=None,edition_track=None):
    conditions=["t.id NOT IN (SELECT track_id FROM unavailable)"]; args=[]
    if edition_track:
        conditions.append("t.id IN (SELECT track_id FROM catalog WHERE release_id=(SELECT release_id FROM catalog WHERE track_id=?))")
        args.append(edition_track)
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
    items=store.all("SELECT t.*,COALESCE(p.value,0) AS preference,x.year,x.edition FROM "+source+
        " LEFT JOIN preferences p ON p.track_id=t.id LEFT JOIN catalog x ON x.track_id=t.id"+where+
        " ORDER BY t.album_artist COLLATE NOCASE,t.album COLLATE NOCASE,t.disc,t.track,t.path LIMIT ? OFFSET ?",[*args,limit,offset])
    from .dr import apply_catalog_display
    with store.connect() as c:apply_catalog_display(c,items)
    return {"total":total,"items":items}
