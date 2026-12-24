"""Transactional internal edits. Raw tags and audio remain independent."""
import base64
import io
import hashlib
from PIL import Image, ImageOps
import json
import time
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from .catalog import index_track, identity, key, CREDITS, roles
FIELDS = ('title','artist','album','album_artist','genre','disc','track')


def project(c, t):
    c.execute("UPDATE tracks SET title=?,artist=?,album=?,album_artist=?,genre=?,disc=?,track=? WHERE id=?",
              (*[t[k] for k in FIELDS], t['id']))
    index_track(c,t)
    if 'year' in t:
        c.execute('UPDATE catalog SET year=? WHERE track_id=?',(t['year'],t['id']))
    album,release = c.execute("""SELECT r.album_id,r.id FROM catalog x JOIN releases r
        ON x.release_id=r.id WHERE x.track_id=?""",(t['id'],)).fetchone()
    name = key(t['artist'])
    reserved=c.execute('SELECT value FROM settings WHERE key=?',('artist-key:'+name,)).fetchone()
    c.execute('INSERT OR IGNORE INTO artist_names VALUES(?,?)',(name,reserved[0] if reserved else identity('artist',name)))
    artist = c.execute('SELECT artist_id FROM artist_names WHERE name=?',(name,)).fetchone()[0]
    roles(c,t,t.get('raw_tags') or {})
    if ';' not in t['artist']:
        linked=c.execute("SELECT person FROM roles WHERE role='artist' AND track_id=?",(t['id'],)).fetchone()
        if linked:
            artist=linked[0]
    c.execute('INSERT OR REPLACE INTO identities VALUES(?,?,?,?)',(t['id'],artist,album,release))


class Patch(BaseModel):
    ids: list[str] = Field(min_length=1,max_length=200)
    changes: dict[str,str|None]
    confirm: str = ''
    album_scope: str | None = None


class Artwork(BaseModel):
    image:str=Field(max_length=5_592_408)


def normalize(image):
    try:
        raw=base64.b64decode(image,validate=True)
        if len(raw)>4194304:
            raise ValueError()
        with Image.open(io.BytesIO(raw),formats=['JPEG','PNG','WEBP']) as picture:
            if picture.width*picture.height>12_000_000:
                raise ValueError()
            picture.thumbnail((1400,1400))
            output=io.BytesIO()
            ImageOps.exif_transpose(picture).convert('RGB').save(output,'JPEG',quality=90)
            return output.getvalue()
    except (OSError,ValueError,Image.DecompressionBombError):
        raise HTTPException(422,'Použijte JPG, PNG nebo WebP do 4 MiB a 12 Mpx') from None


class Genre(BaseModel):
    main: str = Field(min_length=1,max_length=100)
    target: str = Field(min_length=1,max_length=100)


def retain_group(c, ids, changes):
    """Keep the original group when a whole selection is renamed to an unused name."""
    if not {'artist','album','album_artist'}.intersection(changes):
        return
    selected=set(ids)
    if 'artist' in changes:
        rows=c.execute("""SELECT i.track_id,i.artist_id,t.artist
            FROM identities i JOIN tracks t ON t.id=i.track_id JOIN sources s ON s.track_id=t.id
            WHERE i.artist_id=(SELECT artist_id FROM identities WHERE track_id=?)""",(ids[0],)).fetchall()
        if rows and {r[0] for r in rows}==selected:
            names={key(changes['artist'] or r[2]) for r in rows}
            if len(names)==1 and '' not in names:
                name=names.pop()
                old=key(rows[0][2])
                if old and not c.execute('SELECT 1 FROM artist_names WHERE name=?',(name,)).fetchone():
                    c.execute('UPDATE artist_names SET name=? WHERE name=?',(name,old))
                    c.execute("INSERT OR REPLACE INTO settings VALUES(?,?)",('artist-key:'+old,identity('vacated',old,rows[0][1])))
    if not {'album','album_artist'}.intersection(changes):
        return
    rows=c.execute("""SELECT x.track_id,a.id,a.artist,a.title,s.track_id,x.compilation
        FROM catalog x JOIN releases r ON r.id=x.release_id JOIN albums a ON a.id=r.album_id
        LEFT JOIN sources s ON s.track_id=x.track_id
        WHERE a.id=(SELECT album_id FROM identities WHERE track_id=?)""",(ids[0],)).fetchall()
    if not rows or {r[0] for r in rows}!=selected or any(r[5] or not r[4] for r in rows):
        return
    _,album,artist,title,_,_=rows[0]
    def target(field,current):
        if field not in changes:
            return current
        values={changes[field] or current for r in rows}
        return values.pop().strip() if len(values)==1 else ''
    new_artist=target('album_artist',artist)
    new_title=target('album',title)
    if not all((artist,title,new_artist,new_title)):
        return
    old_key=identity('album',key(artist),key(title),'')
    new_key=identity('album',key(new_artist),key(new_title),'')
    mapping=c.execute("SELECT value FROM settings WHERE key=?",('album-key:'+new_key,)).fetchone()
    candidate=mapping[0] if mapping else new_key
    if candidate!=album and c.execute('SELECT 1 FROM albums WHERE id=?',(candidate,)).fetchone():
        return
    if old_key!=new_key:
        c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',('album-key:'+old_key,identity('vacated',old_key,album)))
        c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',('album-key:'+new_key,album))
    c.execute('UPDATE albums SET artist=?,title=? WHERE id=?',(new_artist,new_title,album))


def router(store,music=None):
    api = APIRouter(prefix='/api/v1/manage')
    from .review import register
    from .disc_join import register as register_discs
    register_discs(api,store)
    register(api,store,music)

    @api.post('/edit')
    def edit(body:Patch):
        if not body.changes or len(set(body.ids))!=len(body.ids):
            raise HTTPException(422,'Neplatný výběr')
        changes = {}
        for field,value in body.changes.items():
            if field not in (*FIELDS,*CREDITS,'year') or (value is not None and ((not value.strip() and field in ('title','artist','album','album_artist')) or len(value)>300)):
                raise HTTPException(422,'Neplatné pole nebo hodnota')
            if value is not None:
                value = value.strip()
                if field=='year' and value and (not value.isascii() or not value.isdigit() or len(value)!=4 or value[0]=='0'):
                    raise HTTPException(422,'Zadejte čtyřmístný rok')
                if field in ('disc','track'):
                    if value and (not value.isascii() or not value.isdigit() or not 1<=int(value)<=9999):
                        raise HTTPException(422,'Zadejte celé číslo 1–9999')
                    value=int(value or 0)
            changes[field]=value
        rows=[]
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE' if body.confirm else 'BEGIN')
            if body.album_scope is not None:
                members=c.execute("""SELECT x.track_id,x.release_id,x.compilation FROM catalog x
                    JOIN releases r ON r.id=x.release_id WHERE r.album_id=?""",(body.album_scope,)).fetchall()
                if {row[0] for row in members}!=set(body.ids) or len({row[1] for row in members})!=1:
                    raise HTTPException(409,'Rozsah alba se změnil. Znovu otevřete album.')
                if set(changes)-{'album','album_artist','genre','year'} or any(v is None for v in changes.values()):
                    raise HTTPException(422,'Neplatná úprava alba.')
                if any(row[2] for row in members) and set(changes)-{'genre'}:
                    raise HTTPException(409,'Přejmenování kompilace vyžaduje samostatnou kontrolu.')
            restore={}
            if None in changes.values():
                from .library import read_tags
                from protocol.messages import media_path
                for track in body.ids:
                    path=c.execute("SELECT path,mtime_ns,size FROM tracks WHERE id=?",(track,)).fetchone()
                    try:
                        file=media_path(music,path[0])
                        stat=file.stat()
                        if (stat.st_mtime_ns,stat.st_size)!=tuple(path)[1:]:
                            raise ValueError()
                        fresh=read_tags(file,path[0])
                    except Exception:
                        raise HTTPException(409,'Soubor nelze ověřit. Spusťte indexaci.') from None
                    raw=fresh.get('raw_tags') or {}
                    restore[track]=dict(fresh,year=raw.get('date',''),**{k:raw.get(k,'') for k in CREDITS})
            if body.confirm:
                resolved={k:(v if v is not None else restore[body.ids[0]][k]) for k,v in changes.items()}
                if all(all(v is not None or r[k]==resolved[k] for k,v in changes.items()) for r in restore.values()):
                    retain_group(c,body.ids,resolved)
            for track in body.ids:
                row=c.execute("""SELECT t.*,x.raw_tags,x.year,x.edition,x.issues,x.release_id FROM tracks t JOIN sources s ON t.id=s.track_id
                        JOIN catalog x ON t.id=x.track_id WHERE t.id=?""",(track,)).fetchone()
                if not row:
                    raise HTTPException(409,'Spusťte indexaci knihovny')
                tags=json.loads(row['raw_tags'] or '{}') or {}
                before={k:tags.get(k,'') if k in CREDITS else row[k] for k in changes}
                after={k:restore[track][k] if v is None else v for k,v in changes.items()}
                previous=dict(c.execute('SELECT field,updated FROM edits WHERE track_id=?',(track,)))
                rows.append(dict(id=track,title=row['title'],before=before,after=after,manual=previous))
                if body.confirm:
                    for k,v in changes.items():
                        if v is None:
                            c.execute('DELETE FROM edits WHERE track_id=? AND field=?',(track,k))
                        else:
                            c.execute('INSERT OR REPLACE INTO edits VALUES(?,?,?)',(track,k,time.time()))
                    for k in after:
                        tags.pop('musicbrainz_'+k.replace('_','')+'id',None)
                    tags.update({k:v for k,v in after.items() if k in CREDITS})
                    current=dict(row)
                    current.update(after)
                    tags.update(edition=row['edition'],albumartist=current['album_artist'])
                    for k in ('title','album','artist','genre','track'):
                        if k in after or k not in row['issues'].split(','):
                            tags['tracknumber' if k=='track' else k]=str(current[k])
                    project(c,dict(current,raw_tags=tags))
            if body.album_scope is not None and body.confirm:
                for track,release,_ in members:
                    current=c.execute("SELECT album_id,release_id FROM identities WHERE track_id=?",(track,)).fetchone()
                    if not current or tuple(current)!=(body.album_scope,release):
                        raise HTTPException(409,'Změna by rozdělila nebo sloučila album. Nic nebylo uloženo.')
            payload=[changes,rows]
            if body.album_scope is not None:
                payload.append(body.album_scope)
            token=hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
            if body.confirm and body.confirm!=token:
                raise HTTPException(409,'Změna dat. Obnovte náhled.')
            new_genres=[]
            for name in (changes.get('genre') or '').split(';'):
                if name.strip() and not c.execute('SELECT 1 FROM genre_map WHERE alias=?',(key(name),)).fetchone():
                    new_genres.append(name.strip())
        return dict(rows=rows,token=token,new_genres=new_genres)

    @api.post('/genres')
    def merge(body:Genre):
        old,new=body.main.strip(),body.target.strip()
        if not old or not new or old==new:
            raise HTTPException(422,'Zkontrolujte názvy')
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute('INSERT OR IGNORE INTO genre_tree SELECT ?,sub FROM genre_tree WHERE main=?',(new,old))
            c.execute('DELETE FROM genre_tree WHERE main=?',(old,))
            n=c.execute('UPDATE genre_map SET main=?,assigned=1 WHERE main=?',(new,old)).rowcount
        return {'aliases':n}

    @api.get('/duplicates')
    def duplicates():
        return store.all("""WITH d AS (SELECT digest FROM sources WHERE digest IS NOT NULL
            GROUP BY digest HAVING count(*)>1 ORDER BY digest LIMIT 100)
            SELECT digest,t.id,t.title,t.artist,t.album,t.codec,t.dr,c.year,c.edition,t.path,u.since FROM d JOIN sources s USING(digest)
            JOIN tracks t ON t.id=s.track_id LEFT JOIN catalog c ON c.track_id=t.id LEFT JOIN unavailable u ON u.track_id=t.id
            ORDER BY digest,path LIMIT 500""")

    @api.get('/quality')
    def quality():
        return store.all("""SELECT * FROM (SELECT t.id,t.album,t.disc,t.track,t.title,t.artist,t.path,
            trim(CASE WHEN trim(t.title)='' THEN 'název, ' ELSE '' END ||
                 CASE WHEN trim(t.artist)='' THEN 'interpret, ' ELSE '' END ||
                 CASE WHEN trim(t.album)='' THEN 'album, ' ELSE '' END ||
                 CASE WHEN trim(t.genre)='' THEN 'žánr, ' ELSE '' END ||
                 CASE WHEN t.track<1 THEN 'číslo, ' ELSE '' END ||
                 CASE WHEN coalesce(t.duration,0)<=0 THEN 'délka, ' ELSE '' END ||
                 CASE WHEN t.track>0 AND count(*) OVER (PARTITION BY c.release_id,t.disc,t.track)>1
                      THEN 'shodné číslo, ' ELSE '' END, ', ') AS problems
            FROM tracks t JOIN catalog c ON t.id=c.track_id
            WHERE t.id NOT IN (SELECT track_id FROM unavailable))
            WHERE problems!='' ORDER BY problems,path LIMIT 100""")

    @api.put('/image/{track}')
    def upload(track:str,body:Artwork):
        jpeg=normalize(body.image)
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute('SELECT release_id FROM catalog WHERE track_id=?',(track,)).fetchone()
            if not row:
                raise HTTPException(404)
            c.execute("INSERT OR REPLACE INTO settings VALUES(?,?)",('cover:'+row[0],jpeg))
            c.execute('DELETE FROM illustrations WHERE release_id=?',(row[0],))
        return {'ok':True}

    @api.put('/edition/{track}')
    def edition(track:str,action:str):
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute("""SELECT album_id,release_id FROM catalog JOIN releases ON releases.id=release_id
                           WHERE track_id=?""",(track,)).fetchone()
            if not row:
                raise HTTPException(404)
            album,release=row
            if action in ('cover','reset'):
                c.execute('DELETE FROM settings WHERE key=?',('cover:'+release,))
            if action=='unprefer':
                c.execute('DELETE FROM choices WHERE album_id=?',(album,))
            elif action=='prefer':
                c.execute('INSERT OR REPLACE INTO choices VALUES(?,?)',(album,release))
            elif action=='cover':
                c.execute('INSERT OR REPLACE INTO illustrations VALUES(?,?)',(release,track))
            elif action=='reset':
                c.execute('DELETE FROM illustrations WHERE release_id=?',(release,))
            else:
                raise HTTPException(422)
        return {'ok':True}
    return api
