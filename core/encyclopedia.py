"""Private articles, local lyrics and opt-in MusicBrainz core data."""
import json
import threading
import time
from pathlib import PurePosixPath
from typing import Literal
from urllib.parse import urlencode
from urllib.request import build_opener, Request
from uuid import UUID

from fastapi import BackgroundTasks, APIRouter, HTTPException, Response
from pydantic import Field
from protocol.messages import media_path
from .ambient import NoRedirect
from .models import Model

KINDS={'artist':'artist','album':'release-group','release':'release','track':'recording'}
Kind=Literal['artist','album','release','track']
FIELDS={
    'artist':('biography','origin','members','activity','discography'),
    'album':('history','date','credits'),
    'release':('history','date','label','producer','credits'),
    'track':('authors','performers','versions','lyrics')
}
lock=threading.Lock()
next_request=0.


def request(path, **params):
    global next_request
    url='https://musicbrainz.org/ws/2/'+path+'?'+urlencode(dict(params,fmt='json'))
    with lock:
        if time.monotonic()<next_request:
            raise HTTPException(429,'Opakujte za chvíli')
        try:
            req=Request(url,headers={'User-Agent':'Resoneth/0.9 ( https://github.com/zafodtom/resoneth )'})
            with build_opener(NoRedirect()).open(req,timeout=6) as res:
                raw=res.read(1024*1024+1)
                if len(raw)>1024*1024:
                    raise ValueError()
                return json.loads(raw)
        finally:
            next_request=time.monotonic()+1.1


def lookup(kind,mbid):
    endpoint=KINDS[kind]
    inc={'artist':'release-groups','release':'labels','album':'artist-credits','track':'artist-credits'}
    try:
        row=request(endpoint+'/'+mbid,inc=inc[kind])
        if row['id']!=mbid:
            raise ValueError()
        data={'mbid':mbid,'name':row.get('name') or row['title']}
        if kind=='artist':
            life=row.get('life-span') or {}
            data.update(origin=row.get('country'),activity=' – '.join(life.get(k) or '' for k in ('begin','end')),
                        discography='\n'.join(x['title'] for x in row.get('release-groups',[])[:25]))
        else:
            data['date']=row.get('date') or row.get('first-release-date')
            data['credits']=', '.join(x['name'] for x in row.get('artist-credit',[]))
            data['label']=', '.join(x['label']['name'] for x in row.get('label-info',[]) if x.get('label'))
        if not isinstance(data['name'],str) or not data['name'].strip():
            raise ValueError()
        return {k:v for k,v in data.items() if isinstance(v,str) and v.strip()}
    except (OSError,ValueError,TypeError,KeyError,AttributeError,IndexError):
        raise HTTPException(502,'MusicBrainz nedostupný nebo neplatné ID') from None


def local_lyrics(root,path):
    for suffix in ('.lrc','.txt'):
        try:
            side=media_path(root,str(PurePosixPath(path).with_suffix(suffix)))
            with side.open('rb') as src:
                raw=src.read(131073)
            if 0<len(raw)<=131072:
                return {'source':suffix,'text':raw.decode('utf-8-sig')}
        except (ValueError,OSError):
            pass
    try:
        import mutagen
        audio=mutagen.File(media_path(root,path))
        for k,v in (audio.tags or {}).items():
            if k.lower() in ('lyrics','syncedlyrics','unsyncedlyrics','©lyr') or k.startswith('USLT'):
                value=getattr(v,'text',v)
                return {'source':'tag','text':str(value[0] if isinstance(value,list) else value)[:131072]}
    except Exception:
        pass
    return None


class Article(Model):
    language:Literal['cs','en']='cs'
    data:dict[str,str]
    revision:float=0


class Refresh(Model):
    enabled:bool


class Match(Model):
    mbid:UUID
    confirm:float=0


def router(store,music):
    api=APIRouter(prefix='/api/v1/info')

    def context(track,kind):
        row=store.one("""SELECT t.path,t.id,i.artist_id,i.album_id,i.release_id,t.artist,t.album
            FROM tracks t JOIN identities i ON i.track_id=t.id WHERE t.id=?""",(track,))
        if not row:
            raise HTTPException(409,'Spusťte indexaci knihovny')
        if (kind=='artist' and not row['artist'].strip()) or (kind=='album' and not row['album'].strip()):
            raise HTTPException(409,'Nejdříve doplňte metadata')
        return row['id' if kind=='track' else kind+'_id'],row['path']

    @api.get('/{track}/photo/local')
    def photo(track:str):
        _,path=context(track,'artist')
        try:
            file=media_path(music,str(PurePosixPath(path).with_name('artist.jpg')))
            with file.open('rb') as src:
                raw=src.read(4194305)
            if raw.startswith(b'\xff\xd8\xff') and len(raw)<=4194304:
                return Response(raw,media_type='image/jpeg',headers={'X-Content-Type-Options':'nosniff'})
        except (OSError,ValueError):
            pass
        raise HTTPException(404)

    def auto_key(kind,entity):
        return f'info-refresh:{kind}:{entity}'

    def refresh(kind,entity,mbid,stamp):
        try:
            data=lookup(kind,mbid)
        except HTTPException:
            return
        store.execute('''UPDATE articles SET data=?,updated=? WHERE kind=? AND entity=?
            AND source='MusicBrainz' AND updated=? AND EXISTS(SELECT 1 FROM settings WHERE key=?)''',
            (json.dumps(data),time.time(),kind,entity,stamp,auto_key(kind,entity)))

    @api.put('/{track}/{kind}/refresh')
    def configure(track:str,kind:Kind,body:Refresh):
        entity,_=context(track,kind)
        key=auto_key(kind,entity)
        if body.enabled:
            store.execute("INSERT OR REPLACE INTO settings VALUES(?,'1')",(key,))
        else:
            store.execute('DELETE FROM settings WHERE key=?',(key,))
        return {'enabled':body.enabled}

    @api.get('/{track}/{kind}')
    def article(track:str,kind:Kind,background:BackgroundTasks):
        entity,path=context(track,kind)
        rows=store.all("""SELECT source,language,updated,data FROM articles WHERE kind=? AND entity=?
            AND source!='pending' ORDER BY source='manual' DESC,language='cs' DESC""",(kind,entity))
        enabled=bool(store.one('SELECT 1 FROM settings WHERE key=?',(auto_key(kind,entity),)))
        for r in rows:
            r['data']=json.loads(r['data'])
            if enabled and r['source']=='MusicBrainz' and time.time()-r['updated']>30*86400:
                background.add_task(refresh,kind,entity,r['data']['mbid'],r['updated'])
        return dict(rows=rows,automatic=enabled,lyrics=local_lyrics(music,path) if kind=='track' else None)

    @api.put('/{track}/{kind}')
    def save(track:str,kind:Kind,body:Article):
        entity,_=context(track,kind)
        if any(k not in (*FIELDS[kind],'notes','external') or len(v)>65536 for k,v in body.data.items()):
            raise HTTPException(422,'Neplatný obsah')
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            args=(kind,entity,'manual',body.language)
            old=c.execute('SELECT updated FROM articles WHERE kind=? AND entity=? AND source=? AND language=?',args).fetchone()
            if (old[0] if old else 0)!=body.revision:
                raise HTTPException(409,'Novější zápis. Znovu otevřete detail.')
            c.execute('INSERT OR REPLACE INTO articles VALUES(?,?,?,?,?,?)',
                      (*args,time.time(),json.dumps({k:v for k,v in body.data.items() if v.strip()})))
        return {'ok':True}

    @api.post('/{track}/{kind}/match')
    def match(track:str,kind:Kind,body:Match):
        entity,_=context(track,kind)
        mbid=str(body.mbid)
        if not body.confirm:
            data=lookup(kind,mbid)
            stamp=time.time()
            store.execute("INSERT OR REPLACE INTO articles VALUES(?,?,'pending','und',?,?)",
                          (kind,entity,stamp,json.dumps(data)))
            return dict(data=data,confirm=stamp)
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute("SELECT data FROM articles WHERE kind=? AND entity=? AND source='pending' AND updated=?",
                          (kind,entity,body.confirm)).fetchone()
            if not row or json.loads(row[0])['mbid']!=mbid:
                raise HTTPException(409,'Obnovte náhled')
            c.execute("DELETE FROM settings WHERE key=?",(auto_key(kind,entity),))
            c.execute("DELETE FROM articles WHERE kind=? AND entity=? AND source='pending'",(kind,entity))
            c.execute("INSERT OR REPLACE INTO articles VALUES(?,?,'MusicBrainz','und',?,?)",
                      (kind,entity,body.confirm,row[0]))
        return {'ok':True}
    return api
