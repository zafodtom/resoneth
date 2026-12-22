"""Transactional internal edits. Raw tags and audio remain independent."""
import hashlib
import json
import time
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from .catalog import index_track, identity, key

FIELDS = ('title','artist','album','album_artist','genre','disc','track')


def project(c, t):
    for field,value in c.execute('SELECT field,value FROM edits WHERE track_id=?',(t['id'],)):
        t[field] = json.loads(value)
    c.execute("UPDATE tracks SET title=?,artist=?,album=?,album_artist=?,genre=?,disc=?,track=? WHERE id=?",
              (*[t[k] for k in FIELDS], t['id']))
    index_track(c,t)
    album,release = c.execute("""SELECT r.album_id,r.id FROM catalog x JOIN releases r
        ON x.release_id=r.id WHERE x.track_id=?""",(t['id'],)).fetchone()
    name = key(t['artist'])
    c.execute('INSERT OR IGNORE INTO artist_names VALUES(?,?)',(name,identity('artist',name)))
    artist = c.execute('SELECT artist_id FROM artist_names WHERE name=?',(name,)).fetchone()[0]
    c.execute('INSERT OR REPLACE INTO identities VALUES(?,?,?,?)',(t['id'],artist,album,release))


class Patch(BaseModel):
    ids: list[str] = Field(min_length=1,max_length=200)
    changes: dict[str,str|None]
    confirm: str = ''


class Genre(BaseModel):
    main: str = Field(min_length=1,max_length=100)
    target: str = Field(min_length=1,max_length=100)


def router(store):
    api = APIRouter(prefix='/api/v1/manage')

    @api.post('/edit')
    def edit(body:Patch):
        if not body.changes or len(set(body.ids))!=len(body.ids):
            raise HTTPException(422,'Neplatný výběr')
        changes = {}
        for field,value in body.changes.items():
            if field not in FIELDS or (value is not None and (not value.strip() or len(value)>300)):
                raise HTTPException(422,'Neplatné pole nebo hodnota')
            if value is not None:
                value = value.strip()
                if field in ('disc','track'):
                    if not value.isascii() or not value.isdigit() or not 1<=int(value)<=9999:
                        raise HTTPException(422,'Zadejte celé číslo 1–9999')
                    value=int(value)
            changes[field]=value
        rows=[]
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE' if body.confirm else 'BEGIN')
            for track in body.ids:
                row=c.execute("""SELECT t.*,s.original,x.raw_tags FROM tracks t JOIN sources s ON t.id=s.track_id
                        JOIN catalog x ON t.id=x.track_id WHERE t.id=?""",(track,)).fetchone()
                if not row:
                    raise HTTPException(409,'Spusťte indexaci knihovny')
                original=json.loads(row['original'])
                before={k:row[k] for k in changes}
                after={k:original[k] if v is None else v for k,v in changes.items()}
                previous=dict(c.execute('SELECT field,updated FROM edits WHERE track_id=?',(track,)))
                rows.append(dict(id=track,title=row['title'],before=before,after=after,manual=previous))
                if body.confirm:
                    for k,v in changes.items():
                        if v is None:
                            c.execute('DELETE FROM edits WHERE track_id=? AND field=?',(track,k))
                        else:
                            c.execute('INSERT OR REPLACE INTO edits VALUES(?,?,?,?)',(track,k,json.dumps(v),time.time()))
                    project(c,dict(dict(row),**original,raw_tags=json.loads(row['raw_tags'] or 'null')))
            token=hashlib.sha256(json.dumps([changes,rows],sort_keys=True).encode()).hexdigest()
            if body.confirm and body.confirm!=token:
                raise HTTPException(409,'Změna dat. Obnovte náhled.')
        return dict(rows=rows,token=token)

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
            SELECT digest,t.title,t.artist,t.path,u.since FROM d JOIN sources s USING(digest)
            JOIN tracks t ON t.id=s.track_id LEFT JOIN unavailable u ON u.track_id=t.id
            ORDER BY digest,path LIMIT 500""")

    @api.put('/edition/{track}')
    def edition(track:str,action:str):
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute("""SELECT album_id,release_id FROM catalog JOIN releases ON releases.id=release_id
                           WHERE track_id=?""",(track,)).fetchone()
            if not row:
                raise HTTPException(404)
            album,release=row
            if action=='prefer':
                c.execute('INSERT OR REPLACE INTO choices VALUES(?,?)',(album,release))
            elif action=='cover':
                c.execute('INSERT OR REPLACE INTO illustrations VALUES(?,?)',(release,track))
            elif action=='reset':
                c.execute('DELETE FROM illustrations WHERE release_id=?',(release,))
            else:
                raise HTTPException(422)
        return {'ok':True}
    return api
