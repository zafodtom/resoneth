"""Studio endpoints share the Core's database and LAN middleware."""
import json
import re
import sqlite3
from typing import Literal
from fastapi import APIRouter, HTTPException, Query
from pydantic import Field
from .db import uid
from .catalog import key
from .models import Model

class ScanSettings(Model):
    full: bool

class Mapping(Model):
    alias: str = Field(max_length=500)
    main: str = Field(max_length=100)
    sub: str = Field(default='',max_length=100)

class Name(Model):
    name: str = Field(min_length=1,max_length=100)

class Edit(Model):
    revision: int = Field(ge=0)
    action: Literal['append','remove','up','down','rename','delete']
    value: str = Field(default='',max_length=100)

def full_scan(store):
    return bool(store.one("SELECT 1 FROM settings WHERE key='full_scan' AND value='1'"))

def studio_router(store):
    router = APIRouter(prefix='/api/v1/studio')

    @router.get('/overview')
    def overview():
        return {
            **store.one("""SELECT count(*) tracks,coalesce(sum(duration),0) seconds,
                count(dr) dr,count(DISTINCT release_id) releases,count(DISTINCT r.album_id) albums,
                count(nullif(issues,'')) problems FROM tracks t JOIN catalog c ON t.id=c.track_id
                JOIN releases r ON r.id=c.release_id"""),
            **store.one("""SELECT count(*) artists FROM (SELECT artist FROM tracks UNION
                SELECT artist FROM albums) WHERE artist<>''"""),
            **store.one("SELECT count(*) missing FROM unavailable"),
            **store.one("SELECT count(*) events,coalesce(sum(elapsed),0) listened FROM history"),
            **store.one("SELECT count(*) favorites FROM preferences WHERE value=1"),
            'listening':store.all("""SELECT d.name,h.reason,count(*) n,sum(h.elapsed) seconds
                FROM history h JOIN devices d ON d.id=h.device_id GROUP BY d.id,h.reason
                ORDER BY d.name,h.reason"""),
            'formats':store.all('SELECT codec,count(*) n FROM tracks GROUP BY codec ORDER BY n DESC'),
            'full':full_scan(store)
        }

    @router.get('/jobs')
    def jobs():
        return store.all('SELECT * FROM jobs ORDER BY started DESC LIMIT 20')

    @router.post('/jobs/{id}/cancel')
    def cancel(id:str):
        if not store.execute("UPDATE jobs SET state='cancelling' WHERE state='running' AND id=?",(id,)):
            raise HTTPException(409,'Úloha již neběží')
        return {'id':id}

    @router.put('/settings')
    def settings(body:ScanSettings):
        store.execute("""INSERT INTO settings VALUES('full_scan',?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value""",(str(int(body.full)),))
        return body

    @router.get('/genres')
    def genres():
        return store.all("""SELECT g.*,count(*) n FROM genre_map g JOIN track_genres USING(alias)
            GROUP BY alias ORDER BY main COLLATE NOCASE,sub,alias""")

    @router.put('/genres')
    def map_genre(body:Mapping):
        if not body.main.strip():
            raise HTTPException(422,'Vyplňte hlavní žánr')
        if not store.execute('UPDATE genre_map SET main=?,sub=? WHERE alias=?',
                             (body.main.strip(),body.sub.strip(),key(body.alias))):
            raise HTTPException(404,'Neznámý alias')
        return body

    @router.get('/catalog')
    def catalog(view:Literal['artists','albums','releases','tracks','history']='tracks',
                q:str=Query('',max_length=200),artist:str|None=None,album:str|None=None,
                release:str|None=None,genre:str|None=None,codec:str|None=None,
                status:Literal['all','available','missing','issues','no_dr','liked','disliked']='all',
                sort:Literal['name','count','duration','artist','disc','recent']='name',
                desc:bool=False,offset:int=Query(0,ge=0),limit:int=Query(40,ge=1,le=100)):
        source = """tracks t JOIN catalog c ON c.track_id=t.id JOIN releases r ON r.id=c.release_id
            JOIN albums a ON a.id=r.album_id LEFT JOIN unavailable u ON u.track_id=t.id
            LEFT JOIN preferences p ON p.track_id=t.id"""
        conditions = []
        args = []
        terms = re.findall(r'[^\W_]+',q)[:12]
        if terms:
            source += ' JOIN tracks_fts ON tracks_fts.rowid=t.rowid'
            conditions.append('tracks_fts MATCH ?')
            args.append(' AND '.join('"'+term+'"*' for term in terms))
        if artist is not None:
            conditions.append('(t.artist=? OR a.artist=?)')
            args.extend([artist,artist])
        for column,value in [('a.id',album),('r.id',release),('t.codec',codec)]:
            if value is not None:
                conditions.append(column+'=?')
                args.append(value)
        if genre is not None:
            conditions.append('''t.id IN (SELECT track_id FROM track_genres JOIN genre_map USING(alias)
                               WHERE main=? OR sub=?)''')
            args.extend([genre,genre])
        if status!='all':
            conditions.append(dict(available='u.track_id IS NULL',missing='u.track_id IS NOT NULL',
                issues="c.issues<>''",no_dr="coalesce(t.dr,'')=''",liked='p.value=1',disliked='p.value=-1')[status])
        where = ' WHERE '+' AND '.join(conditions) if conditions else ''
        base = ' FROM '+source+where
        if view=='artists':
            sql = """WITH selected AS (SELECT t.id,t.artist,a.artist album_credit,t.duration"""+base+"""),
                credits AS (SELECT id,artist,duration FROM selected UNION
                    SELECT id,album_credit,duration FROM selected)
                SELECT artist id,artist name,artist,count(*) n,sum(duration) duration
                FROM credits WHERE artist<>'' GROUP BY artist"""
        elif view in ('albums','releases'):
            group = 'a.id' if view=='albums' else 'r.id'
            extra = '' if view=='albums' else """,r.folder,
                CASE WHEN count(DISTINCT nullif(c.year,''))=1 THEN max(c.year) END year,
                CASE WHEN count(DISTINCT nullif(c.edition,''))=1 THEN max(c.edition) END edition,
                count(DISTINCT nullif(c.year,''))>1 OR count(DISTINCT nullif(c.edition,''))>1 tag_conflict,
                CASE WHEN count(DISTINCT nullif(t.album_dr,''))=1 THEN max(t.album_dr) END album_dr,
                count(DISTINCT nullif(t.album_dr,''))>1 dr_conflict"""
            sql = f"""SELECT {group} id,a.title name,a.artist,min(t.id) cover,count(*) n,
                sum(t.duration) duration,count(DISTINCT r.id) editions,max(c.compilation) compilation,
                max(c.soundtrack) soundtrack,count(DISTINCT t.disc) discs{extra}"""+base+' GROUP BY '+group
        else:
            extra = ''
            if view=='history':
                extra = ',h.ended,h.elapsed,h.reason,d.name player,h.id event_id'
                base = ' FROM '+source+' JOIN history h ON h.track_id=t.id JOIN devices d ON d.id=h.device_id'+where
            sql = """SELECT t.id,t.title name,t.artist,t.album,t.album_artist,t.disc,t.track,t.duration,
                t.codec,t.bits,t.sample_rate,t.dr,t.album_dr,t.genre,coalesce(p.value,0) preference,
                c.issues,u.since,c.release_id,a.id album_id"""+extra+base
        order = {'name':'name COLLATE NOCASE','artist':'artist COLLATE NOCASE','duration':'duration'}
        if view in ('tracks','history'):
            order['disc']='disc DESC,track' if desc else 'disc,track'
        else:
            order['count']='n'
        if view=='history':
            order['recent']='ended'
        by = order.get(sort,order['name'])+(' DESC' if desc else '')
        tie = 'event_id' if view=='history' else 'id'
        with store.connect() as c:
            c.execute('BEGIN')
            total = c.execute('SELECT count(*) FROM ('+sql+')',args).fetchone()[0]
            rows = c.execute('SELECT * FROM ('+sql+') ORDER BY '+by+','+tie+' LIMIT ? OFFSET ?',(*args,limit,offset))
            return {'total':total,'items':[dict(row) for row in rows]}

    @router.get('/tracks/{id}')
    def detail(id:str):
        row = store.one("""SELECT t.*,c.raw_tags,c.issues,c.release_id,r.album_id,c.year,c.edition,
            u.since,coalesce(p.value,0) preference FROM tracks t JOIN catalog c ON c.track_id=t.id
            JOIN releases r ON r.id=c.release_id LEFT JOIN unavailable u ON u.track_id=t.id
            LEFT JOIN preferences p ON p.track_id=t.id WHERE t.id=?""",(id,))
        if not row:
            raise HTTPException(404,'Neznámá skladba')
        row['raw_tags'] = json.loads(row['raw_tags'] or 'null')
        row['genres'] = store.all('SELECT main,sub FROM genre_map JOIN track_genres USING(alias) WHERE track_id=?',(id,))
        row.update(store.one('SELECT count(*) events,max(ended) last,sum(elapsed) listened FROM history WHERE track_id=?',(id,)))
        return row

    @router.get('/playlists')
    def playlists():
        return store.all("""SELECT p.*,count(i.id) n FROM playlists p LEFT JOIN playlist_items i
            ON p.id=i.playlist_id GROUP BY p.id ORDER BY p.name COLLATE NOCASE""")

    @router.post('/playlists',status_code=201)
    def create(body:Name):
        id = uid()
        if not body.name.strip():
            raise HTTPException(422,'Vyplňte název')
        if not store.execute('INSERT OR IGNORE INTO playlists(id,name) VALUES(?,?)',(id,body.name.strip())):
            raise HTTPException(409,'Název již existuje')
        return {'id':id}

    @router.get('/playlists/{id}')
    def playlist(id:str,offset:int=Query(0,ge=0),limit:int=Query(40,ge=1,le=100)):
        with store.connect() as c:
            c.execute('BEGIN')
            row = c.execute('SELECT * FROM playlists WHERE id=?',(id,)).fetchone()
            if not row:
                raise HTTPException(404,'Neznámý playlist')
            items = c.execute("""SELECT i.id item_id,i.position,t.id,t.title name,t.artist,t.album,t.duration,u.since
                FROM playlist_items i JOIN tracks t ON t.id=i.track_id LEFT JOIN unavailable u ON u.track_id=t.id
                WHERE playlist_id=? ORDER BY position LIMIT ? OFFSET ?""",(id,limit,offset))
            total = c.execute('SELECT count(*) FROM playlist_items WHERE playlist_id=?',(id,)).fetchone()[0]
            return {**dict(row),'items':[dict(r) for r in items],'total':total}

    @router.put('/playlists/{id}')
    def edit(id:str,body:Edit):
        action,value = body.action,body.value
        with store.connect() as c:
            if not c.execute('UPDATE playlists SET revision=revision+1 WHERE id=? AND revision=?',(id,body.revision)).rowcount:
                raise HTTPException(409,'Playlist byl změněn. Obnovte seznam.')
            if action=='delete':
                c.execute('DELETE FROM playlists WHERE id=?',(id,))
            elif action=='rename':
                if not value.strip() or not c.execute('UPDATE OR IGNORE playlists SET name=? WHERE id=?',(value.strip(),id)).rowcount:
                    raise HTTPException(409,'Ověřte název playlistu')
            elif action=='append':
                if not c.execute('SELECT 1 FROM tracks WHERE id=?',(value,)).fetchone():
                    raise HTTPException(404,'Neznámá skladba')
                c.execute("""INSERT INTO playlist_items SELECT ?,?,?,coalesce(max(position),-1)+1
                             FROM playlist_items WHERE playlist_id=?""",(uid(),id,value,id))
            else:
                item = c.execute('SELECT position FROM playlist_items WHERE playlist_id=? AND id=?',(id,value)).fetchone()
                if not item:
                    raise HTTPException(404,'Neznámá položka')
                pos = item[0]
                if action=='remove':
                    c.execute('DELETE FROM playlist_items WHERE id=?',(value,))
                    c.execute('UPDATE playlist_items SET position=-position WHERE playlist_id=? AND position>?',(id,pos))
                    c.execute('UPDATE playlist_items SET position=-position-1 WHERE playlist_id=? AND position<0',(id,))
                else:
                    other = pos+(1 if action=='down' else -1)
                    if other<0:
                        raise HTTPException(422,'Mimo playlist')
                    c.execute('UPDATE playlist_items SET position=-1 WHERE id=?',(value,))
                    if not c.execute('UPDATE playlist_items SET position=? WHERE playlist_id=? AND position=?',(pos,id,other)).rowcount:
                        raise HTTPException(422,'Mimo playlist')
                    c.execute('UPDATE playlist_items SET position=? WHERE id=?',(other,value))
        return {'id':id,'revision':body.revision+1}
    return router
