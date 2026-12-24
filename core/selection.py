"""Explicit, versioned selections. Provider payloads never enter the database."""
import base64
import hashlib
import json
import secrets
import re
import sqlite3
import threading
import time
from contextlib import closing
from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from fastapi.responses import JSONResponse
from pydantic import Field

from . import providers
from .discovery import external, image_key
from .models import Model

Kind = Literal['artist','album','release','track']


class Preview(Model):
    provider: Literal['Wikidata','MusicBrainz']
    external_id: str = Field(max_length=40)


class Selection(Model):
    token: str
    fields: list[str] = Field(min_length=1,max_length=32)


def references(db):
    with closing(sqlite3.connect(db)) as c:
        if not c.execute("SELECT 1 FROM sqlite_master WHERE name='settings'").fetchone():
            return set()
        return {r[0] for r in c.execute("SELECT value FROM settings WHERE key LIKE 'selected-media:%'")}


def media_file(db, name):
    if not re.fullmatch('[a-f0-9]{64}\\.jpg',name):
        raise ValueError('Invalid media reference')
    path=db.parent/'encyclopedia'/name
    if path.parent.is_symlink() or path.is_symlink():
        raise ValueError('Invalid media path')
    return path


def structured_facts(item,kind):
    """Use literal facts only. Never infer relationships from matching names."""
    properties={'artist':{'P856':'website','P569':'dates','P570':'dates','P571':'activity','P576':'activity'},
                'album':{'P577':'date'},'track':{'P577':'date'}}
    result={}
    for prop,field in properties.get(kind,{}).items():
        for claim in item.get('claims',{}).get(prop,[]):
            if claim.get('rank')=='deprecated':
                continue
            raw=claim.get('mainsnak',{}).get('datavalue',{}).get('value')
            if prop=='P856':
                if not isinstance(raw,str) or not raw.startswith(('https://','http://')) or len(raw)>1024:
                    continue
                value=raw
            elif isinstance(raw,dict) and raw.get('precision') in (9,10,11):
                date=raw.get('time','')
                if not re.fullmatch(r'\+[0-9]{4}-[0-9]{2}-[0-9]{2}T00:00:00Z',date):
                    continue
                value=date[1:{9:5,10:8,11:11}[raw['precision']]]
                if prop in ('P570','P576') and field not in result:
                    value='– '+value
            else:
                continue
            result[field]=result[field]+' – '+value if field in result else value
            break
    return result


def clear_field(c,kind,entity,lang,field,modified=False):
    """Retire only the replaced value. Retain source credits for modified text."""
    c.execute('DELETE FROM suppressed_fields WHERE kind=? AND entity=? AND language=? AND field=?',(kind,entity,lang,field))
    key=f'provenance:{kind}:{entity}:{lang}:{field}'
    if not modified:
        c.execute('DELETE FROM settings WHERE key=?',(key,))
    elif lang=='und':
        prior=c.execute('SELECT provider,external_id,updated FROM selected_facts WHERE kind=? AND entity=? AND field=?',(kind,entity,field)).fetchone()
        if prior:
            source,external_id,fetched=prior
            page={'artist':'artist','album':'master'}.get(kind,'release')
            url={'iTunes':'https://itunes.apple.com/lookup?id=',
                 'TheAudioDB':'https://www.theaudiodb.com/'+('artist' if kind=='artist' else 'album')+'/',
                 'Discogs':'https://www.discogs.com/'+page+'/'}.get(source)
            if url:
                meta=dict(provider=source,source=source,external_id=external_id,fetched=fetched,
                          url=url+external_id,license='',origin='modified')
                c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(key,json.dumps(meta)))
    if lang=='und':
        c.execute('DELETE FROM selected_facts WHERE kind=? AND entity=? AND field=?',(kind,entity,field))
    rows=c.execute("SELECT source,data FROM articles WHERE kind=? AND entity=? AND language=? AND source!='pending'",(kind,entity,lang)).fetchall()
    for source,encoded in rows:
        data=json.loads(encoded)
        if field in data:
            del data[field]
            c.execute("UPDATE articles SET updated=?,data=? WHERE kind=? AND entity=? AND language=? AND source=?",
                      (time.time(),json.dumps(data),kind,entity,lang,source))


def register(api,store,context,lookup,kinds,manager):
    pending={}
    lock=threading.Lock()

    def version(c,kind,entity):
        return [tuple(r) for r in c.execute("""SELECT source,language,updated FROM articles
            WHERE kind=? AND entity=? UNION ALL SELECT provider,external_id,updated
            FROM external_links WHERE kind=? AND entity=? UNION ALL SELECT provider,field,updated FROM selected_facts WHERE kind=? AND entity=? ORDER BY 1,2,3""",(kind,entity)*3)]

    @api.post('/{track}/{kind}/preview')
    def preview(track:str,kind:Kind,body:Preview):
        entity,_=context(track,kind)
        key=body.external_id
        provider=body.provider
        with store.connect() as c:
            stamp=version(c,kind,entity)
            links=c.execute("""SELECT external_id,state FROM external_links
                WHERE kind=? AND entity=? AND provider=?""",(kind,entity,provider)).fetchall()
        if any((state=='rejected' and old==key) or (state in ('manual','automatic') and old!=key)
               for old,state in links):
            raise HTTPException(409,'Zkontrolujte potvrzenou identitu.')
        values={}
        image=None
        warnings=[]
        if provider=='MusicBrainz':
            if provider not in manager.adapters:
                raise HTTPException(409,'MusicBrainz je vypnutý.')
            try:
                if str(UUID(key))!=key:
                    raise ValueError()
            except ValueError:
                raise HTTPException(422,'Neplatné ID.')
            url='https://musicbrainz.org/'+kinds[kind]+'/'+key
            for field,value in lookup(kind,key).items():
                if field not in ('mbid','matched') and len(value)<=65536:
                    values[field]=dict(value=value,language='und',source=provider,url=url,license='CC0')
        else:
            item=external(providers.wikidata_entity,key)
            types={x.get('mainsnak',{}).get('datavalue',{}).get('value',{}).get('id')
                   for x in item.get('claims',{}).get('P31',[]) if x.get('rank')!='deprecated'}
            valid={'artist':{'Q5','Q215380','Q5741069','Q2088357','Q42998'},
                   'album':{'Q482994','Q208569','Q169930','Q209939','Q222910'},
                   'track':{'Q7366','Q134556','Q2188189'},'release':set()}
            if not types & valid[kind]:
                raise HTTPException(422,'Nelze doložit typ položky Wikidata.')
            for field,value in structured_facts(item,kind).items():
                values[field]=dict(value=value,language='und',source='Wikidata',
                    url='https://www.wikidata.org/wiki/'+key,license='CC0')
            try:
                article=external(providers.biography,item)
                if article:
                    lang,text,url=article
                    field='biography' if kind=='artist' else 'history'
                    values[field]=dict(value=text,language=lang,source='Wikipedia',url=url,license='CC BY-SA 4.0')
            except HTTPException as exc:
                warnings.append(exc.detail)
            if kind=='artist':
                try:
                    photo=external(providers.portrait,item)
                    if photo:
                        image,credit=photo
                        values['photo']=dict(value=credit['author'] or credit['license'],language='und',
                            source='Commons',url=credit['source'],license=credit['license'],credit=credit)
                except HTTPException as exc:
                    warnings.append(exc.detail)
        token=secrets.token_urlsafe(24)
        now=time.time()
        with lock:
            for k in list(pending):
                if pending[k][0]+300<=now:
                    del pending[k]
            while len(pending)>=16:
                pending.pop(next(iter(pending)))
            pending[token]=(now,track,kind,entity,provider,key,stamp,values,image)
        return JSONResponse(dict(token=token,values=values,warnings=warnings,
            image=base64.b64encode(image).decode() if image else None),headers={'Cache-Control':'no-store'})

    @api.post('/{track}/{kind}/select')
    def select(track:str,kind:Kind,body:Selection):
        with lock:
            snapshot=pending.pop(body.token,None)
        if not snapshot or snapshot[0]+300<=time.time() or snapshot[1:3]!=(track,kind):
            raise HTTPException(409,'Obnovte náhled.')
        fetched,_,_,entity,provider,key,stamp,values,image=snapshot
        if not body.fields or not set(body.fields)<=values.keys():
            raise HTTPException(422,'Neplatný výběr.')
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if provider=='MusicBrainz' and provider not in manager.adapters:
                raise HTTPException(409,'MusicBrainz je vypnutý.')
            if context(track,kind)[0]!=entity or version(c,kind,entity)!=stamp:
                raise HTTPException(409,'Záznam se změnil. Obnovte náhled.')
            now=time.time()
            c.execute("INSERT OR REPLACE INTO external_links VALUES(?,?,?,?,'manual',?)",
                      (kind,entity,provider,key,now))
            for field in set(body.fields):
                entry=values[field]
                lang=entry['language']
                if field=='photo':
                    name=hashlib.sha256(image).hexdigest()+'.jpg'
                    path=media_file(store.path,name)
                    path.parent.mkdir(mode=0o700,exist_ok=True)
                    if not path.exists():
                        tmp=path.with_suffix('.'+secrets.token_hex(8)+'.tmp')
                        with tmp.open('xb') as f:
                            f.write(image)
                        tmp.replace(path)
                    c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',('selected-media:'+entity,name))
                    c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',
                              (image_key(kind,entity)+':credit',json.dumps(dict(entry['credit'],updated=now))))
                else:
                    clear_field(c,kind,entity,lang,field)
                    args=(kind,entity,'selected',lang)
                    old=c.execute('SELECT data FROM articles WHERE kind=? AND entity=? AND source=? AND language=?',args).fetchone()
                    data=json.loads(old[0]) if old else {}
                    data[field]=entry['value']
                    if entry['source']=='Wikipedia':
                        data['wiki']=entry['url']
                    c.execute('INSERT OR REPLACE INTO articles VALUES(?,?,?,?,?,?)',(*args,now,json.dumps(data)))
                meta={k:v for k,v in entry.items() if k!='value'}
                meta.update(external_id=key,provider=provider,fetched=fetched,origin='external')
                c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',
                          (f'provenance:{kind}:{entity}:{lang}:{field}',json.dumps(meta)))
        return {'ok':True}
