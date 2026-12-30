"""One physical album, one optimistic catalog transaction. No media writes."""
import hashlib
import json
import time
from collections import Counter
from pathlib import PurePosixPath
from typing import Literal
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from .catalog import CREDITS, disc_folder
from .management import project, retain_group

KEYS = dict(albumartist='album_artist',date='year',discnumber='disc',tracknumber='track')
EXTRA = (*CREDITS,'label','catalognumber','originaldate','isrc')
ALLOWED = {'title','artist','album','genre','edition',*KEYS,*EXTRA}


class Link(BaseModel):
    token:str=Field(max_length=64)
    external_id:str=Field(max_length=80)
    replace:bool=False


class Originals(BaseModel):
    revision:int
    ids:list[str]=Field(min_length=1,max_length=2000)


class Change(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision:int
    changes:dict[str,dict[str,str]]=Field(max_length=2000)
    links:list[Link]=Field(default_factory=list,max_length=4)
    kind:Literal['album','compilation','soundtrack','various']|None=None


def snapshot(c,album):
    meta=c.execute('SELECT * FROM albums WHERE id=?',(album,)).fetchone()
    if not meta:raise HTTPException(404,'Album již není dostupné.')
    rows=c.execute("""SELECT t.*,x.raw_tags,x.year,x.edition,x.issues,
        (EXISTS(SELECT 1 FROM sources s WHERE s.track_id=t.id)
         AND NOT EXISTS(SELECT 1 FROM unavailable u WHERE u.track_id=t.id)) present
        FROM tracks t JOIN catalog x ON x.track_id=t.id WHERE x.album_id=?
        ORDER BY t.disc,t.track,t.id LIMIT 2001""",(album,)).fetchall()
    if not rows or len(rows)>2000:raise HTTPException(409,'Zkontrolujte rozsah alba.')
    edits={}
    for tid,field,at in c.execute("""SELECT e.* FROM edits e JOIN catalog x ON x.track_id=e.track_id
            WHERE x.album_id=?""",(album,)):
        edits.setdefault(tid,{})[field]=at
    links=[dict(r) for r in c.execute("""SELECT provider,external_id,state,updated FROM external_links
        WHERE kind='release' AND entity=? ORDER BY provider,external_id""",(album,))]
    recordings={tid:external for tid,external in c.execute("""SELECT l.entity,min(l.external_id)
        FROM external_links l JOIN catalog x ON x.track_id=l.entity WHERE x.album_id=?
        AND l.kind='track' AND l.provider='MusicBrainz' AND l.state IN ('manual','automatic')
        GROUP BY l.entity HAVING count(DISTINCT l.external_id)=1""",(album,))}
    files=[]
    for row in rows:
        t=dict(row)
        tags=json.loads(t['raw_tags'] or '{}') or {}
        values={}
        provenance={}
        for field in sorted(ALLOWED):
            k=KEYS.get(field,field)
            value=tags.get(k) if k in EXTRA else t[k]
            values[field]=str(value or '')[:4] if field in ('date','originaldate') else str(value or '')
            if k in edits.get(t['id'],{}):provenance[field]=dict(source='manual')
            elif values[field]:provenance[field]=dict(source='catalog')
        files.append(dict(path=t['id'],recording_id=recordings.get(t['id']),role='audio',selected=True,effective=values,provenance=provenance,
            technical={k:t.get(k) for k in ('duration','dr','codec','bits','sample_rate','size','channels','path')}))
    stamp=json.dumps([dict(meta),[dict(r) for r in rows],edits,links,recordings],sort_keys=True)
    revision=int(hashlib.sha256(stamp.encode()).hexdigest()[:13],16)+1
    return dict(revision=revision,state='draft',payload=dict(files=files,kind=meta['kind'],
        links=[x for x in links if x['state'] in ('manual','automatic')])),rows


def clean(field,value):
    if field not in ALLOWED or len(value)>300 or any(ord(x)<32 for x in value):
        raise HTTPException(422,'Neplatný údaj skladby.')
    value=value.strip()
    if field in ('artist','albumartist','album','title') and not value:
        raise HTTPException(422,'Doplňte název a interpreta.')
    if field in ('date','originaldate') and value and not (len(value)==4 and value.isascii() and value.isdigit() and value[0]!='0'):
        raise HTTPException(422,'Zadejte čtyřmístný rok.')
    if field in ('discnumber','tracknumber'):
        if not (value.isascii() and value.isdigit() and 1<=int(value)<=9999):
            raise HTTPException(422,'Číslo musí být v rozsahu 1–9999.')
        return int(value)
    return value


def update(c,album,body,engine):
    current,rows=snapshot(c,album)
    ids={r['id'] for r in rows}
    if current['revision']!=body.revision or not set(body.changes)<=ids:
        raise HTTPException(409,'Album se změnilo. Obnovte náhled.')
    changes={tid:{KEYS.get(k,k):clean(k,v) for k,v in patch.items()} for tid,patch in body.changes.items()}
    for field in ('album','album_artist'):
        values={patch[field] for patch in changes.values() if field in patch}
        if values:
            if len(values)!=1 or any(changes.get(r['id'],{}).get(field,r[field]) not in values for r in rows):
                raise HTTPException(422,'Název a interpret alba musí být společné.')
            retain_group(c,sorted(ids),{field:values.pop()})
    if body.kind:
        c.execute('UPDATE albums SET kind=?,manual=1 WHERE id=?',(body.kind,album))
        c.execute('UPDATE catalog SET compilation=?,soundtrack=? WHERE album_id=?',
                  (body.kind=='compilation',body.kind=='soundtrack',album))
    seen=set()
    for link in body.links:
        preview=engine.provider_previews.get(link.token)
        if (not preview or preview[0]<=engine.clock() or preview[1:3]!=(('studio',album),body.revision)
                or link.external_id not in preview[4] or not engine.manager or preview[3] not in engine.manager.adapters):
            raise HTTPException(409,'Obnovte ověření identity.')
        provider=preview[3]
        if provider in seen:raise HTTPException(422,'Zvolte jednu vazbu pro každý zdroj.')
        seen.add(provider)
        other=[x for x in current['payload']['links'] if x['provider']==provider and x['external_id']!=link.external_id]
        if other and not link.replace:raise HTTPException(409,'Potvrďte změnu propojení.')
        c.execute("""UPDATE external_links SET state='legacy' WHERE kind='release' AND entity=? AND provider=?
                     AND state IN ('manual','automatic')""",(album,provider))
        c.execute("INSERT OR REPLACE INTO external_links VALUES('release',?,?,?,'manual',?)",
                  (album,provider,link.external_id,time.time()))
    old=Counter((r['disc'] or 1,r['track']) for r in rows)
    for r in rows:
        tid=r['id']
        patch=changes.get(tid)
        if not patch:continue
        if not r['present']:raise HTTPException(409,'Skladba není dostupná.')
        if 'disc' in patch and patch['disc']!=r['disc']:
            _,folder_disc=disc_folder(PurePosixPath(r['path']).parent)
            if folder_disc and folder_disc!=patch['disc']:
                raise HTTPException(409,'Disk je v rozporu s fyzickou strukturou.')
        t=dict(r)
        tags=json.loads(t['raw_tags'] or '{}') or {}
        for k,v in patch.items():
            c.execute('INSERT OR REPLACE INTO edits VALUES(?,?,?)',(tid,k,time.time()))
            tags.pop('musicbrainz_'+k.replace('_','')+'id',None)
            if k in EXTRA:tags[k]=v
            else:t[k]=v
        for key in ('title','artist','album','genre','track'):
            if key in patch or key not in r['issues'].split(','):
                tags['tracknumber' if key=='track' else key]=str(t[key] or '')
        tags.update(edition=t['edition'],albumartist=t['album_artist'],date=t['year'],discnumber=str(t['disc'] or ''))
        project(c,dict(t,raw_tags=tags))
        if 'disc' in patch and c.execute('SELECT disc FROM tracks WHERE id=?',(tid,)).fetchone()[0]!=patch['disc']:
            raise HTTPException(409,'Disk je v rozporu s fyzickou strukturou.')
    after=c.execute("""SELECT t.id,t.disc,t.track FROM tracks t JOIN catalog x ON t.id=x.track_id
                       WHERE x.album_id=?""",(album,)).fetchall()
    counts=Counter((r[1] or 1,r[2]) for r in after)
    if {r[0] for r in after}!=ids or any(k[1] and n>max(1,old[k]) for k,n in counts.items()):
        raise HTTPException(409,'Změna členství nebo kolize čísel skladeb. Nic nebylo uloženo.')
    return snapshot(c,album)[0]


def router(engine):
    from .ingest import ProviderSearch,ProviderDetail
    api=APIRouter(prefix='/api/v1/studio/editor')
    @api.get('/{album}')
    def read(album:str,response:Response):
        response.headers['Cache-Control']='no-store'
        with engine.store.connect() as c:
            c.execute('BEGIN')
            return snapshot(c,album)[0]

    @api.post('/{album}/originals')
    def originals(album:str,body:Originals,response:Response):
        from .library import read_tags
        from .ingest_shared import safe_path
        response.headers['Cache-Control']='no-store'
        with engine.store.connect() as c:
            c.execute('BEGIN')
            current,rows=snapshot(c,album)
        by_id={r['id']:r for r in rows}
        if current['revision']!=body.revision or not set(body.ids)<=by_id.keys():
            raise HTTPException(409,'Změnila se identita nebo obsah alba.')
        result={}
        for tid in dict.fromkeys(body.ids):
            r=by_id[tid]
            try:
                file=safe_path(engine.root,r['path'],file=True)
                st=file.stat()
                if not r['present'] or (st.st_size,st.st_mtime_ns)!=(r['size'],r['mtime_ns']):
                    raise ValueError()
                raw=read_tags(file,r['path']).get('raw_tags') or {}
                after=file.stat()
                if (st.st_dev,st.st_ino,st.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_ctime_ns):raise ValueError()
            except Exception:
                raise HTTPException(409,'Nelze ověřit soubor. Obnovte indexaci.') from None
            result[tid]={k:str(raw[k])[:300] for k in ALLOWED if raw.get(k)}
        engine.comparison_row(('studio',album),body.revision)
        return result

    @api.post('/{album}/external')
    def search(album:str,body:ProviderSearch):
        return engine.provider_search(('studio',album),body)

    @api.post('/{album}/external/detail')
    def detail(album:str,body:ProviderDetail):
        return engine.provider_detail(('studio',album),body)

    @api.put('/{album}')
    def save(album:str,body:Change):
        with engine.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            return update(c,album,body,engine)
    return api
