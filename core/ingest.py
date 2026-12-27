"""Persistent import proposals and Core-owned publication receipt.
First write-capable path is additive only. Replacement is fail-closed.
"""
import json
import os
import shutil
import sqlite3
import time
import threading
import unicodedata
from pathlib import Path, PurePosixPath
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
from .db import uid
from . import dr, dr_catalog
from .ingest_metadata import infer
from .library import read_tags,FIELDS
from .management import project
from .ingest_shared import (safe_path,enumerate_files,classify,default_selected,canon,component,
    signature,read_json,atomic_json,file_hash,stat_info,relparts,reserved_path,MAX_FILES,generated_cover)

FIELDS_EDIT=('albumartist','artist','album','title','date','originaldate','tracknumber',
             'tracktotal','discnumber','disctotal','genre','label','catalognumber','edition',
             'composer','lyricist','conductor','orchestra','soloist','producer','isrc')
TERMINAL=('completed','cancelled','failed','rolled_back')
def interval(key,default):
    try:return max(5,min(86400,int(os.getenv(key,str(default)))))
    except ValueError:return default

STABILITY_SECONDS=interval('RESONETH_IMPORT_STABILITY_SECONDS',60)
SCAN_SECONDS=interval('RESONETH_IMPORT_SCAN_SECONDS',15)

def decode(row):
    return dict(row,**{'payload':json.loads(row['payload'])})

def read_metadata(file,relative):
    value=read_tags(file,relative)
    tags=value.get('raw_tags') or {}
    # Do not use the incoming folder as the artist/album identity.
    effective={k:tags.get(k) or '' for k in FIELDS_EDIT}
    return dict(effective=effective,original=effective.copy(),
                technical=dict({k:value.get(k) for k in ('duration','sample_rate','bits','channels','codec','dr','album_dr','embedded')},compilation=tags.get('compilation')))

def number(value):
    text=str(value).split('/')[0]
    return int(text) if text.isdecimal() and len(text)<=4 and 0<int(text)<=9999 else 0

def year(value):
    import re
    return value[:4] if re.match(r'^\d{4}(?:$|[-/])',value) and value[:4]!='0000' else ''

class Revision(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision:int=Field(ge=1)

class Analyze(Revision):
    deep:bool=False

class Edit(Revision):
    files:dict[str,dict]=Field(max_length=MAX_FILES)
    kind:Literal['album','compilation','soundtrack','singles']='album'
    cover:str|None=None

class Group(Revision):
    paths:list[str]=Field(min_length=1,max_length=MAX_FILES)

class Merge(Revision):
    other:str=Field(max_length=80)
    other_revision:int=Field(ge=1)

class Preview(Revision):
    action:Literal['add','keep_both','replace','materials','defer']='add'
    allow_duplicate:bool=False
    release_id:str=Field(default="",max_length=80)

class ProviderSearch(Revision):
    artist:str=Field(default='',max_length=300)
    album:str=Field(default='',max_length=300)
    year:str=Field(default='',pattern=r'^(?:[0-9]{4})?['MusicBrainz','Discogs','iTunes','TheAudioDB']

class ProviderDetail(Revision):
    token:str=Field(max_length=64)
    external_id:str=Field(max_length=80)

class TrackChoice(BaseModel):
    model_config=ConfigDict(extra='forbid')
    index:int=Field(ge=0,lt=500)
    fields:list[Literal['title','artist','tracknumber','discnumber','composer','lyricist','conductor','orchestra','soloist','producer','isrc']]=Field(default_factory=list,max_length=11)
    confirm_id:bool=False

class ProviderSelect(ProviderDetail):
    fields:list[Literal["album","albumartist","date","label","catalognumber"]]=Field(default_factory=list,max_length=5)
    tracks:dict[str,TrackChoice]=Field(default_factory=dict,max_length=MAX_FILES)
    missing_only:bool=True
    confirm_id:bool=True

class CoverChoice(Revision):
    confirm:bool=False
    path:str=Field(default='',max_length=1600)

class LyricsRequest(Revision):
    path:str=Field(max_length=1600)
    online:bool=False

class Confirm(Revision):
    hash:str=Field(min_length=64,max_length=64)
    confirm:bool=False

class Ingest:
    def __init__(self,store,root,requests=None,results=None,clock=time.time,manager=None):
        self.store=store;self.root=Path(root);self.requests=Path(requests) if requests else None
        self.results=Path(results) if results else None;self.clock=clock
        self.scan_seconds=SCAN_SECONDS
        self.lock=threading.RLock();self.manager=manager;self.provider_previews={}

    @property
    def configured(self):
        return bool(self.requests and self.results and self.requests.is_dir() and self.results.is_dir())

    def online(self):
        if not self.configured:return False
        try:
            beat=read_json(self.results/'heartbeat.json')
            return beat['version']==1 and 0<=self.clock()-beat['at']<30
        except (OSError,ValueError,TypeError,KeyError):return False

    def draft(self,id):
        row=self.store.one('SELECT * FROM import_drafts WHERE id=?',(id,))
        if not row:raise HTTPException(404,'Návrh neexistuje.')
        return decode(row)

    def check(self,id,rev):
        row=self.draft(id)
        if row['revision']!=rev or row['state'] in ('completed','confirmed','cancelled'):
            raise HTTPException(409,'Návrh se změnil nebo již byl potvrzen.')
        return row

    def save(self,row,payload,state,revision=None):
        rev=row['revision'] if revision is None else revision
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute('UPDATE import_drafts SET revision=?,state=?,payload=?,updated=? WHERE id=? AND revision=?',
                (rev,state,json.dumps(payload,ensure_ascii=False),self.clock(),row['id'],row['revision'])).rowcount!=1:
                raise HTTPException(409,'Návrh se změnil.')
            if rev!=row['revision']:
                c.execute('DELETE FROM import_plans WHERE draft_id=? AND NOT EXISTS (SELECT 1 FROM import_jobs j WHERE j.draft_id=import_plans.draft_id AND j.revision=import_plans.revision)',(row['id'],))

    def discover(self):
        if not self.root.is_dir():raise HTTPException(503,'Hudební zdroj není dostupný.')
        incoming=safe_path(self.root,'_nove',missing=True)
        if not incoming.exists():return []
        if not incoming.is_dir():raise HTTPException(409,'_nove není adresář.')
        now=self.clock()
        for folder in sorted(incoming.iterdir()):
            if folder.name.startswith('.') or folder.is_symlink() or not folder.is_dir():continue
            source='_nove/'+folder.name
            try:
                rows=enumerate_files(self.root,source)
            except (OSError,ValueError):continue
            if not any(classify(r['path'])=='audio' for r in rows):continue
            stamp=signature(rows)
            existing=self.store.one('SELECT * FROM import_drafts WHERE source_key=? ORDER BY created DESC LIMIT 1',(source,))
            if existing and existing['signature']==stamp:
                if existing['state']!='stabilizing' or now-existing['stable_since']<STABILITY_SECONDS:continue
                payload=json.loads(existing['payload'])
                for item in payload['files']:
                    if item['role']=='audio':
                        try:item.update(read_metadata(safe_path(self.root,item['path'],file=True),item['path']))
                        except Exception:item['error']='Metadata nelze přečíst.'
                infer(payload,self.store,now)
                self.save(existing,payload,'draft',existing['revision']+1)
                continue
            if existing and existing['state'] in ('confirmed','analyzing','analysis_paused'):continue
            if existing and existing['state'] not in ('completed','cancelled'):
                # Invalidate the outdated draft, without touching incoming files.
                self.store.execute("UPDATE import_drafts SET state='cancelled',updated=? WHERE id=?",(now,existing['id']))
            payload=dict(kind='album',files=[dict(r,role=classify(r['path']),selected=default_selected(r['path'])) for r in rows])
            self.store.execute('INSERT INTO import_drafts VALUES(?,?,?,?,?,?,?,?,?)',
                (uid(),source,1,'stabilizing',stamp,now,json.dumps(payload,ensure_ascii=False),now,now))
        return self.list()

    def prepare_next(self):
        # Only the background loop schedules work. A user edit invalidates this revision.
        if not self.online() or self.store.one("SELECT 1 FROM import_drafts WHERE state='analyzing'"):return
        for brief in self.store.all("SELECT id FROM import_drafts WHERE state='draft' ORDER BY updated"):
            row=self.draft(brief['id'])
            data=row['payload']
            if data.get('analysis_error'):continue
            if any(f['selected'] and not f.get('analysis') for f in data['files']):
                try:self.analyze(row['id'],Analyze(revision=row['revision']))
                except (HTTPException,OSError,ValueError):
                    if self.draft(row['id'])['revision']==row['revision']:
                        data['analysis_error']='Zkontrolujte dostupnost zdroje a obnovte návrh.'
                        self.save(row,data,'draft',row['revision']+1)
                return

    def list(self):
        return self.store.all("""SELECT id,source_key AS source,revision,state,updated,
            json_array_length(payload,'$.files') AS files FROM import_drafts
            WHERE state NOT IN ('completed','cancelled') ORDER BY updated DESC LIMIT 200""")

    def current(self,row):
        for f in row['payload']['files']:
            source=safe_path(self.root,f['path'],file=True)
            if stat_info(source)!={k:f[k] for k in ('size','mtime_ns')}:
                raise HTTPException(409,'Vstup se změnil. Obnovte detekci.')

    def edit(self,id,body):
        row=self.check(id,body.revision)
        if row['state'] in ('stabilizing','analyzing','analysis_paused'):raise HTTPException(409,'Vyčkejte na přípravu.')
        self.current(row)
        payload=row['payload'];files={x['path']:x for x in payload['files']}
        if not set(body.files)<=set(files):raise HTTPException(422,'Neznámý soubor.')
        for path,fields in body.files.items():
            f=files[path]
            if not set(fields)<= {'selected','tags','artwork_name'}:raise HTTPException(422,'Neznámá změna.')
            if 'selected' in fields:
                if type(fields['selected']) is not bool or f['role']=='unknown' and fields['selected']:
                    raise HTTPException(422,'Neplatný výběr.')
                f['selected']=fields['selected']
            if 'artwork_name' in fields:
                name=fields['artwork_name']
                if f['role']!='artwork' or not isinstance(name,str) or len(name)>200:
                    raise HTTPException(422,'Neplatný název obrázku.')
                if name and (component(name)!=name or Path(name).suffix.lower()!=Path(path).suffix.lower()):
                    raise HTTPException(422,'Zachovejte příponu a bezpečný název.')
                f['artwork_name']=name
            if 'tags' in fields:
                tags=fields['tags']
                if f['role']!='audio' or not isinstance(tags,dict) or not set(tags)<=set(FIELDS_EDIT):
                    raise HTTPException(422,'Neplatný tag.')
                for k,v in tags.items():
                    if not isinstance(v,str) or len(v)>1000 or any(ord(x)<32 for x in v):
                        raise HTTPException(422,'Neplatná hodnota tagu.')
                    if k in ('date','originaldate'):
                        current=f.get('effective',{}).get(k,'')
                        if v==current or (v and year(current)==v):continue
                        if v and not (len(v)==4 and v.isascii() and year(v)):
                            raise HTTPException(422,'Zadejte čtyřmístný rok.')
                        if v and year(f.get('original',{}).get(k,''))==v:v=f['original'][k]
                    if f.get('effective',{}).get(k,'')!=v.strip():
                        f.setdefault('provenance',{})[k]=dict(source='manual',at=self.clock())
                    f.setdefault('effective',{})[k]=v.strip()
        if body.cover is not None:
            if body.cover not in ('','embedded','external','embedded_export') and (body.cover not in files or files[body.cover]['role']!='artwork' or
                    Path(body.cover).suffix.lower() not in ('.jpg','.jpeg','.png') or not files[body.cover]['selected']):
                raise HTTPException(422,'Hlavní obal musí být vybraný JPG nebo PNG.')
            if body.cover=='external' and not payload.get('external_cover'):raise HTTPException(422,'Nejprve vyberte externí obal.')
            if body.cover=='embedded_export' and not payload.get('embedded_cover'):raise HTTPException(422,'Nejprve vyberte vložený obal.')
            payload['cover']=body.cover
        payload['kind']=body.kind
        self.save(row,payload,'draft',row['revision']+1)
        return self.draft(id)

    def split(self,id,body):
        row=self.check(id,body.revision)
        if row['state']!='draft':raise HTTPException(409,'Rozdělit lze připravený návrh.')
        paths=set(body.paths)
        files=row['payload']['files']
        moved=[x for x in files if x['path'] in paths];kept=[x for x in files if x['path'] not in paths]
        if len(moved)!=len(paths) or not all(any(f['role']=='audio' for f in group) for group in (moved,kept)):
            raise HTTPException(422,'Obě skupiny musí obsahovat zvukové soubory.')
        self.current(row)
        new=uid();now=self.clock()
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute('UPDATE import_drafts SET payload=?,revision=revision+1,updated=? WHERE id=? AND revision=?',
                (json.dumps(dict(row['payload'],files=kept)),now,id,row['revision']))
            c.execute('DELETE FROM import_plans WHERE draft_id=? AND NOT EXISTS (SELECT 1 FROM import_jobs j WHERE j.draft_id=import_plans.draft_id AND j.revision=import_plans.revision)',(id,))
            c.execute('INSERT INTO import_drafts VALUES(?,?,?,?,?,?,?,?,?)',
                (new,row['source_key']+'#'+new,1,'draft',signature(moved),now,
                 json.dumps(dict(kind=row['payload']['kind'],files=moved)),now,now))
        return self.draft(new)

    def send(self,req):
        if not self.configured:raise OSError('Worker IPC unavailable')
        path=self.requests/(req['id']+'.'+req['action']+'.json')
        if path.exists():
            if read_json(path)!=req:raise ValueError('IPC conflict')
        else:atomic_json(path,req)

    def result(self,req):
        try:r=read_json(self.results/(req['id']+'.'+req['action']+'.json'))
        except FileNotFoundError:return None
        if any(r.get(k)!=req.get(k) for k in ('id','hash','epoch','action','version')):
            raise ValueError('IPC receipt mismatch')
        return r

    def analyze(self,id,body):
        row=self.check(id,body.revision)
        if row['state']!='draft' or not self.online():raise HTTPException(409,'Návrh nebo Worker není připraven.')
        self.current(row)
        # Bound each request to one decode. Persist the remaining work before sending.
        files=[dict(source=f['path'],size=f['size'],mtime_ns=f['mtime_ns']) for f in row['payload']['files'] if f['selected']]
        payload=row['payload']
        payload.pop('analysis_error',None)
        if not files:raise HTTPException(422,'Vyberte soubory.')
        previous={item['path']:item.pop('analysis',None) for item in payload['files'] if item['selected']}
        deep=getattr(body,'deep',False)
        selected_audio=[f for f in payload['files'] if f['role']=='audio' and f['selected']]
        need_album=any(dr.tag_number(f.get('technical',{}).get('album_dr')) is None for f in selected_audio)
        by_path={f['path']:f for f in payload['files']}
        for entry in files:
            item=by_path[entry['source']]
            if item['role']=='audio':
                entry['mode']='deep' if deep else 'measure' if (need_album or dr.tag_number(item.get('technical',{}).get('dr')) is None) else 'inspect'
        for entry in files:
            cached=previous.get(entry['source'])
            if cached and cached.get('integrity') in ('verified','encoded_only'):entry['cached']=cached
        payload['pending_audio']=[x for x in files if classify(x['source'])=='audio']
        payload['analysis_total']=len(payload['pending_audio'])
        materials=[x for x in files if classify(x['source'])!='audio']
        self.next_analysis(row,payload,materials)
        return self.draft(id)

    def next_analysis(self,row,payload,files):
        if payload['pending_audio']:files.append(payload['pending_audio'].pop(0))
        req=dict(version=1,id=uid(),epoch=uid(),action='analyze',files=files,hash=signature(files))
        payload['analysis_request']=req
        self.save(row,payload,'analyzing',row['revision']+1)
        self.send(req)

    def reconcile_analysis(self,row):
        data=row['payload'];req=data['analysis_request']
        self.send(req);r=self.result(req)
        if r is None:return
        data.pop('analysis_request',None)
        if r.get('ok'):
            found={f['source']:f for f in r['files']}
            if set(found)!={f['source'] for f in req['files']}:raise ValueError('Incomplete analysis')
            for item in data['files']:
                value=found.get(item['path'])
                if value:
                    reused=value.pop('reused_analysis',False)
                    item['analysis']=value
                    if reused:continue  # preserve original measurement timestamp
                    dr_catalog.record(self,value)
                    if value.get('payload') and value.get('integrity')=='verified':
                        self.store.execute('INSERT OR REPLACE INTO import_analysis VALUES(?,?,?,?,?,?)',
                            (value['payload'],value.get('method','unknown'),value.get('decoder','unknown'),
                             'native PCM',json.dumps(value),self.clock()))
            if data.get('pending_audio'):
                self.next_analysis(row,data,[])
                return
        else:data['analysis_error']=r.get('error','analysis_failed')
        data.pop('pending_audio',None)
        data.pop('analysis_total',None)
        self.save(row,data,'draft',row['revision']+1)

    def provider_search(self,id,body):
        row=self.check(id,body.revision)
        if row['state']!='draft' or self.manager is None:
            raise HTTPException(409,'Návrh není připraven.')
        audio=next((x for x in row['payload']['files'] if x['role']=='audio' and x['selected']),None)
        t=dict((audio or {}).get('effective',{}))
        if body.artist.strip():t['artist']=t['albumartist']=body.artist.strip()
        if body.album.strip():t['album']=body.album.strip()
        if not t.get('album') or not (t.get('albumartist') or t.get('artist')):
            raise HTTPException(422,'Doplňte album a interpreta.')
        result=self.manager.attempt(body.provider,'release',dict(album=t['album'],album_artist=t.get('albumartist',''),
            artist=t.get('artist',''),title=t.get('title','')))
        hits=[]
        if isinstance(result.value,list):
            for hit in result.value[:10]:
                if not isinstance(hit,dict):continue
                key=str(hit.get('external_id') or hit.get('mbid') or '')
                if body.provider=='MusicBrainz':
                    from uuid import UUID
                    try:
                        if str(UUID(key))!=key:continue
                    except ValueError:continue
                elif not key.isascii() or not key.isdigit():continue
                hits.append(dict(external_id=key,**{k:str(hit.get(k) or '')[:300] for k in ('name','year','credit','detail')}))
        if body.year:hits=[h for h in hits if not h['year'] or year(h['year'])==body.year]
        now=self.clock()
        self.provider_previews={k:v for k,v in self.provider_previews.items() if v[0]>now}
        while len(self.provider_previews)>=32:self.provider_previews.pop(next(iter(self.provider_previews)))
        token=uid()
        self.provider_previews[token]=(now+300,id,body.revision,body.provider,{h['external_id']:h for h in hits})
        return dict(token=token,hits=hits,state=result.state,retry=result.retry)

    def provider_detail(self,id,body):
        from . import ingest_external as ext
        row=self.check(id,body.revision)
        preview=self.provider_previews.get(body.token)
        if not preview or preview[0]<=self.clock() or preview[1:3]!=(id,body.revision) or body.external_id not in preview[4]:
            raise HTTPException(409,'Obnovte externí náhled.')
        if row['state']!='draft' or preview[3] not in self.manager.adapters:
            raise HTTPException(409,'Zdroj nebo návrh není připraven.')
        hit=preview[4][body.external_id]
        if 'comparison' not in hit:
            result=self.manager.attempt(preview[3],'compare',dict(kind='release',external_id=body.external_id))
            if result.state!='ready' or not isinstance(result.value,dict):
                return dict(state=result.state,retry=result.retry)
            raw=result.value
            record={k:ext.clean(raw.get(k)) for k in ('name','credit','year','label','country','catalog_number','release_type')}
            positions=[]
            for r in (raw.get('positions') or [])[:500]:
                if not isinstance(r,dict):continue
                d,n=number(r.get('disc')),number(r.get('track'))
                title=ext.clean(r.get('title'))
                if not d or not n or not title:continue
                key=ext.clean(r.get('external_id'))
                if preview[3]=='MusicBrainz' and key:
                    from uuid import UUID
                    try:
                        if str(UUID(key))!=key:key=''
                    except ValueError:key=''
                else:key='' # Only MusicBrainz recording identities are supported by Studio.
                positions.append(dict(disc=d,track=n,title=title,artist=ext.clean(r.get('artist')),
                    external_id=key,seconds=ext.positive(r.get('seconds')),
                    **{k:ext.clean(r.get(k)) for k in ('composer','lyricist','conductor','orchestra','soloist','producer','isrc')}))
            record.update(count=number(raw.get('count')) or len(positions),url=ext.link(preview[3],body.external_id),
                          tracks=positions,local=ext.compare(row['payload']['files'],positions))
            hit['comparison']=record
        return dict(state='ready',retry=0,**hit['comparison'])

    def provider_select(self,id,body):
        row=self.check(id,body.revision);preview=self.provider_previews.get(body.token)
        if not preview or preview[0]<=self.clock() or preview[1:3]!=(id,body.revision) or body.external_id not in preview[4]:
            raise HTTPException(409,'Obnovte externí náhled.')
        if preview[3] not in self.manager.adapters:raise HTTPException(409,'Zdroj je vypnutý.')
        data=row['payload']
        if row['state']!='draft':raise HTTPException(409,'Návrh není připraven.')
        hit=preview[4][body.external_id]
        detail=hit.get('comparison',{})
        provider=preview[3]
        if (body.fields or body.tracks) and provider not in ('MusicBrainz','Discogs','iTunes'):
            raise HTTPException(422,'Zdroj povoluje pouze výběr ID.')
        if provider!='MusicBrainz' and (body.fields or body.tracks) and not detail:
            raise HTTPException(422,'Nejprve porovnejte vydání.')
        def apply(item,k,value,external_id=body.external_id):
            value=str(value or '').strip()
            if not value or len(value)>300 or any(ord(ch)<32 for ch in value):
                return
            if item.get('provenance',{}).get(k,{}).get('source')=='manual':return
            if body.missing_only and item.get('effective',{}).get(k) and item.get('provenance',{}).get(k,{}).get('source')!='inferred':return
            if k=='date' and year(item.get('effective',{}).get(k,''))==value:return
            item.setdefault('effective',{})[k]=value
            item.setdefault('provenance',{})[k]=dict(source=provider,external_id=external_id,at=self.clock())
        values=dict(album=detail.get('name') or hit['name'],albumartist=detail.get('credit') or hit['credit'],
                    date=year(detail.get('year') or hit['year']),label=detail.get('label'),catalognumber=detail.get('catalog_number'))
        audio={f['path']:f for f in data['files'] if f['role']=='audio' and f['selected']}
        remote=detail.get('tracks',[])
        if set(body.tracks)-set(audio) or len({t.index for t in body.tracks.values()})!=len(body.tracks):
            raise HTTPException(422,'Párování musí být jednoznačné.')
        if any(t.index>=len(remote) for t in body.tracks.values()):raise HTTPException(422,'Neznámá externí skladba.')
        for item in audio.values():
            for k in body.fields:apply(item,k,values[k])
        for path,choice in body.tracks.items():
            item=audio[path];r=remote[choice.index]
            fields=dict(title=r['title'],artist=r['artist'],tracknumber=r['track'],discnumber=r['disc'],
                **{k:r.get(k) for k in ('composer','lyricist','conductor','orchestra','soloist','producer','isrc')})
            for k in choice.fields:apply(item,k,fields[k],r['external_id'] or body.external_id)
            if choice.confirm_id and r['external_id'] and provider=='MusicBrainz':
                item['recording_id']=r['external_id']
        if body.confirm_id:
            links={x['provider']:x for x in data.get('links',[])}
            links[provider]=dict(provider=provider,external_id=body.external_id)
            data['links']=list(links.values())
        self.save(row,data,'draft',row['revision']+1)
        self.provider_previews.pop(body.token,None)
        return self.draft(id)

    def lyrics(self,id,body):
        from .encyclopedia import local_lyrics
        from . import providers
        from .discovery import external
        row=self.check(id,body.revision)
        audio=next((x for x in row['payload']['files'] if x['path']==body.path and x['role']=='audio'),None)
        if not audio or row['state']!='draft':raise HTTPException(404,'Skladba není v návrhu.')
        self.current(row)
        if body.online:
            t=audio.get('effective',{})
            value=external(providers.lyrics,dict(title=t.get('title'),artist=t.get('artist'),album=t.get('album'),duration=audio.get('technical',{}).get('duration')))
            return dict(value,source='LRCLIB')
        for suffix in ('.lrc','.txt'):
            path=str(PurePosixPath(body.path).with_suffix(suffix))
            if not any(x['path']==path and x['role']=='material' for x in row['payload']['files']):continue
            with safe_path(self.root,path,file=True).open('rb') as f:raw=f.read(131073)
            if 0<len(raw)<=131072:
                try:return dict(source=suffix,text=raw.decode('utf-8-sig'))
                except UnicodeDecodeError:pass
        return local_lyrics(self.root,body.path,sidecars=False) or dict(source='missing')

    def select_cover(self,id,body):
        from . import providers
        from .discovery import external
        from base64 import b64encode
        from hashlib import sha256
        row=self.check(id,body.revision)
        if row['state']!='draft' or not body.confirm or not self.manager or 'MusicBrainz' not in self.manager.adapters:
            raise HTTPException(409,'Výběr vyžaduje potvrzení, připravený návrh a povolený MusicBrainz.')
        mbid=next((x['external_id'] for x in row['payload'].get('links',[]) if x['provider']=='MusicBrainz'),'')
        if not mbid:raise HTTPException(422,'Nejprve potvrďte MusicBrainz ID vydání.')
        payload=row['payload']
        old=payload.get('external_cover')
        if old and old.get('mbid')==mbid:
            payload['cover']='external'
        else:
            image,credit=external(providers.cover,mbid)
            entry=dict(source='@external-cover',dest='cover.jpg',role='artwork',changes={},generated=True,
                size=len(image),mtime_ns=0,sha256=sha256(image).hexdigest(),image=b64encode(image).decode('ascii'),
                mbid=mbid,credit=credit)
            generated_cover(entry)
            payload['external_cover']=entry;payload['cover']='external'
        self.save(row,payload,'draft',row['revision']+1)
        return self.draft(id)

    def select_embedded(self,id,body):
        import mutagen
        from base64 import b64encode
        from hashlib import sha256
        from .library import embedded_covers
        from .management import normalize
        row=self.check(id,body.revision)
        audio=next((x for x in row['payload']['files'] if x['path']==body.path and x['role']=='audio' and x['selected']),None)
        if row['state']!='draft' or not body.confirm or not audio:raise HTTPException(409,'Vyberte zvukový soubor a potvrďte obal.')
        self.current(row)
        pic=next(embedded_covers(mutagen.File(safe_path(self.root,body.path,file=True))),None)
        if not pic:raise HTTPException(404,'Soubor nemá podporovaný vložený obal.')
        image=pic[0]
        def record(image):
            return dict(source='@embedded-cover',dest='cover.jpg',role='artwork',changes={},generated=True,
                size=len(image),mtime_ns=0,sha256=sha256(image).hexdigest(),image=b64encode(image).decode('ascii'),
                audio_source=body.path,credit=dict(source=body.path,license='Vložený obal uživatele'))
        entry=record(image)
        # Preserve already valid JPEG bytes. Only convert when canonical cover.jpg requires it.
        try:generated_cover(entry)
        except (OSError,ValueError):
            entry=record(normalize(b64encode(image)));generated_cover(entry)
        data=row['payload'];data['embedded_cover']=entry;data['cover']='embedded_export'
        self.save(row,data,'draft',row['revision']+1)
        return self.draft(id)

    def image(self,id,path):
        """Read only a member of the draft; render a bounded thumbnail in memory."""
        import io
        from PIL import Image,ImageOps
        row=self.draft(id)
        if path=='@external-cover' and row['payload'].get('external_cover'):
            return Response(generated_cover(row['payload']['external_cover']),media_type='image/jpeg',headers={'Cache-Control':'no-store'})
        if path=='@embedded-cover' and row['payload'].get('embedded_cover'):
            return Response(generated_cover(row['payload']['embedded_cover']),media_type='image/jpeg',headers={'Cache-Control':'no-store'})
        item=next((x for x in row['payload']['files'] if x['path']==path),None)
        if not item or item['role'] not in ('artwork','audio'):raise HTTPException(404,'Obrázek není součástí návrhu.')
        source=safe_path(self.root,path,file=True)
        if stat_info(source)!={k:item[k] for k in ('size','mtime_ns')}:raise HTTPException(409,'Vstup se změnil.')
        if item['role']=='audio':
            if not item.get('technical',{}).get('embedded'):raise HTTPException(404,'Bez vloženého obalu.')
            import mutagen
            from .library import embedded_covers
            pic=next(embedded_covers(mutagen.File(source)),None)
            if not pic:raise HTTPException(404,'Bez vloženého obalu.')
            data=io.BytesIO(pic[0])
        else:
            if source.suffix.lower()=='.pdf' or item['size']>32*1024*1024:raise HTTPException(422,'Náhled není dostupný.')
            data=source
        with Image.open(data,formats=['JPEG','PNG','WEBP','TIFF','BMP']) as image:
            if image.width*image.height>40_000_000:raise ValueError('Image too large')
            image=ImageOps.exif_transpose(image)
            image.thumbnail((360,360))
            out=io.BytesIO();image.convert('RGB').save(out,'JPEG',quality=84)
        return Response(out.getvalue(),media_type='image/jpeg',headers={'Cache-Control':'no-store'})

    def candidates(self,album,artist,files,links=()):
        rows=self.store.all("""SELECT r.id,r.folder,a.title,a.artist,count(t.id) tracks,
           min(t.bits) bits,max(t.sample_rate) sample_rate,min(t.dr) dr
           FROM releases r JOIN albums a ON r.album_id=a.id JOIN catalog x ON x.release_id=r.id
           JOIN tracks t ON t.id=x.track_id GROUP BY r.id""")
        def key(x):
            return ''.join(ch for ch in unicodedata.normalize('NFD',x.casefold()) if not unicodedata.combining(ch)).strip()
        names=lambda a:{key(a),key(' '.join(reversed(a.split())))}
        result=[]
        for r in rows:
            if key(r['title'])==key(album) and names(r['artist'])&names(artist):
                r['reason']='Shoda názvu a interpreta';result.append(r)
        for link in links:
            for r in self.store.all('''SELECT r.id,r.folder,a.title,a.artist FROM external_links l
                JOIN releases r ON r.id=l.entity JOIN albums a ON a.id=r.album_id
                WHERE l.kind='release' AND l.provider=? AND l.external_id=? AND l.state IN ('manual','automatic')''',
                (link['provider'],link['external_id'])):
                existing=next((x for x in result if x['id']==r['id']),None)
                if existing:existing['reason']+=' · '+link['provider']+' ID'
                else:
                    r['reason']='Shoda ID vydání '+link['provider']
                    result.insert(0,r)
        for f in files:
            digest=f.get('analysis',{}).get('payload')
            if not digest:continue
            for r in self.store.all("""SELECT r.id,r.folder,a.title,a.artist,t.title track,t.disc,t.track position,t.dr
                FROM sources s JOIN tracks t ON s.track_id=t.id JOIN catalog x ON x.track_id=t.id
                JOIN releases r ON x.release_id=r.id JOIN albums a ON r.album_id=a.id WHERE s.digest=?""",(digest,)):
                if not any(x['id']==r['id'] for x in result):
                    r['reason']='Shodný audio payload';result.append(r)
        for candidate in result[:20]:
            previous=self.store.all("""SELECT t.id,t.title,t.artist,t.disc,t.track,t.duration,t.sample_rate,t.bits,t.channels,t.dr,t.size,
                s.digest,(SELECT count(*) FROM queue_entries q WHERE q.track_id=t.id) queued,
                (SELECT count(*) FROM playlist_items p WHERE p.track_id=t.id) playlists,
                (SELECT count(*) FROM history h WHERE h.track_id=t.id) history,
                EXISTS(SELECT 1 FROM preferences p WHERE p.track_id=t.id) rated
                FROM tracks t JOIN catalog x ON t.id=x.track_id LEFT JOIN sources s ON t.id=s.track_id
                WHERE x.release_id=? ORDER BY t.disc,t.track,t.id LIMIT 500""",(candidate['id'],))
            comparison=[]
            for old in previous:
                options=[f for f in files if number(f.get('effective',{}).get('discnumber',''))==old['disc']
                    and number(f.get('effective',{}).get('tracknumber',''))==old['track']]
                f=options[0] if len(options)==1 else None
                compare=dict(old=old,new=None,match='unresolved')
                if f:
                    tech=f.get('technical',{});tags=f.get('effective',{})
                    identical=bool(old['digest'] and old['digest']==f.get('analysis',{}).get('payload'))
                    compare.update(new=dict(path=f['path'],title=tags.get('title'),artist=tags.get('artist'),
                        duration=tech.get('duration'),sample_rate=tech.get('sample_rate'),bits=tech.get('bits'),
                        channels=tech.get('channels'),dr=tech.get('dr'),size=f['size']),
                        match='payload' if identical else 'position_only')
                comparison.append(compare)
            candidate['comparison']=comparison
            matches=[x['new']['path'] for x in comparison if x['match']=='payload']
            if len(matches)==len(files)==len(previous)==len(set(matches)) and len(previous)<500:
                candidate['advice']='Všechny pozice mají shodný audio otisk. Zvažte pouze doplnění materiálů.'
            elif len(previous)!=len(files) or len(previous)>=500 or any(x['new'] is None for x in comparison):
                candidate['advice']='Neúplné párování skladeb. Zkontrolujte edici a počet disků.'
            else:
                candidate['advice']='Pozice samy nepotvrzují stejný mastering. Porovnejte vydání před zachováním obou.'
        return result[:20]

    def preview(self,id,body):
        row=self.check(id,body.revision)
        if row['state']!='draft':raise HTTPException(409,'Návrh není připraven.')
        self.current(row)
        data=row['payload'];files=[f for f in data['files'] if f['selected']];audio=[f for f in files if f['role']=='audio']
        blockers=[];warnings=[];planned=[];target='';candidates=[]
        revision=self.store.one("SELECT revision FROM overview_sections WHERE name='catalog'")['revision']
        materials=body.action=='materials'
        parent_id=None
        try:
            if not audio:raise ValueError('Vyberte zvukové soubory.')
            fields=[f.get('effective',{}) for f in audio]
            first=fields[0];artist=first.get('albumartist') or first.get('artist','');album=first.get('album','')
            if not artist or not album:raise ValueError('Doplňte interpreta alba a album.')
            candidates=self.candidates(album,artist,audio,data.get("links",[]))
            if materials:
                candidate=next((x for x in candidates if x['id']==body.release_id),None)
                if not candidate:raise ValueError('Vyberte odpovídající vydání.')
                parent=candidate['folder']
                if len(relparts(parent))<2 or reserved_path(parent) or parent.endswith('/_Singles'):
                    raise ValueError('Neplatné umístění vydání.')
                album_dir=safe_path(self.root,parent)
                st=album_dir.lstat()
                if not album_dir.is_dir():raise ValueError('Vydání není dostupné.')
                parent_id=[st.st_dev,st.st_ino]
                target=parent+'/Artwork'
                if safe_path(self.root,target,missing=True).exists():blockers.append('Artwork již existuje.')
                for f in files:
                    if f['role']!='artwork':continue
                    digest=f.get('analysis',{}).get('sha256')
                    if not digest:blockers.append('Ověřte materiály.')
                    planned.append(dict(source=f['path'],dest=component(PurePosixPath(f['path']).name),
                        size=f['size'],mtime_ns=f['mtime_ns'],sha256=digest,role='artwork',changes={}))
                if not planned:blockers.append('Vyberte obrázky nebo PDF.')
                warnings.append('Pouze nová složka Artwork. Audio, hlavní obal a metadata vydání zůstanou beze změny.')
            else:
                if any(not t.get('albumartist') or t.get('albumartist')!=artist or t.get('album')!=album or not t.get('title') or not t.get('artist') for t in fields):
                    raise ValueError('Doplňte povinná metadata a sjednoťte album / interpreta alba.')
                discs=[number(t.get('discnumber', '')) for t in fields];tracks=[number(t.get('tracknumber','')) for t in fields]
                if not all(discs) or not all(tracks) or len(set(zip(discs,tracks)))!=len(tracks):raise ValueError('Chybějící nebo kolidující čísla skladeb/disků.')
                original=year(first.get('originaldate','')) or year(first.get('date',''))
                if not original:warnings.append('Chybí původní rok; v názvu se nepoužije.')
                if not data.get('links'):warnings.append('Chybí potvrzená externí identita.')
                if len(files)<len(data['files']):warnings.append('Nezvolené soubory zůstanou ve vstupní složce.')
                if any(sorted(n for n,di in zip(tracks,discs) if di==d)!=list(range(1,1+discs.count(d))) for d in set(discs)):
                    warnings.append('Číslování skladeb není souvislé. Zkontrolujte úplnost.')
                for item in files:
                    report=item.get('analysis',{}).get('report',{})
                    if report.get('status')=='reported_only':
                        if len(report['tracks'])!=len(audio):warnings.append('Počet skladeb v DR reportu se liší od výběru.')
                        if any(str(f.get('technical',{}).get('album_dr') or '').upper().removeprefix('DR').lstrip('0') not in ('',str(report['album'])) for f in audio):
                            warnings.append('Album DR v reportu se liší od tagů.')
                if any(not t.get('genre') for t in fields):warnings.append('Chybí žánr.')
                formats={'DSD' if Path(f['path']).suffix.lower()!='.flac' else 'Hi-Res' if ((f.get('technical',{}).get('bits') or 0)>16 or (f.get('technical',{}).get('sample_rate') or 0)>44100) else 'FLAC' for f in audio}
                if len(formats)!=1:raise ValueError('Smíšené formáty vyžadují rozdělení.')
                fmt=next(iter(formats))
                if fmt=='Hi-Res':warnings.append('Hi-Res popisuje parametry souboru. Původ masteringu není ověřen.')
                parent={'compilation':'VariousArtists','soundtrack':'OST'}.get(data['kind'],component(artist))
                folder=component(artist+' - '+album+(' ('+original+')' if original else '')+' ['+fmt+']'+(' '+first['edition'] if first.get('edition') else ''))
                if data['kind']=='singles':folder='_Singles'
                target=parent+'/'+folder
                if safe_path(self.root,target,missing=True).exists():blockers.append('Cílový adresář již existuje.')
                # Imported tracks are written only after verified PCM checks; keep DSD blocked.
                for f,t,d,n in zip(audio,fields,discs,tracks):
                    analysis=f.get('analysis',{})
                    if analysis.get('integrity') not in ('verified','encoded_only') or Path(f['path']).suffix.lower()!='.flac':
                        blockers.append('Chybí ověřená integrita nebo bezpečný zapisovač: '+PurePosixPath(f['path']).name)
                    elif analysis.get('integrity')=='encoded_only':
                        warnings.append('Pouze kontrola zakódovaných rámců, bez ověření dekódovatelnosti: '+PurePosixPath(f['path']).name)
                    digits=3 if max(x for x,di in zip(tracks,discs) if di==d)>99 else 2
                    dest=(f'CD{d}/' if max(discs)>1 and data['kind']!='singles' else '')+component(str(n).zfill(digits)+' - '+t['artist']+' - '+t['title'])+Path(f['path']).suffix.lower()
                    effective=dict(t,tracknumber=str(n),discnumber=str(d),disctotal=str(max(discs)))
                    if data['kind']!='singles':effective['tracktotal']=str(sum(di==d for di in discs))
                    changes={k:v for k,v in effective.items() if v!=f.get('original',{}).get(k,'')}
                    planned.append(dict(source=f['path'],dest=dest,size=f['size'],mtime_ns=f['mtime_ns'],
                        sha256=analysis.get('sha256',''),analysis=analysis,changes=changes,role='audio',recording_id=f.get('recording_id'),provenance=f.get('provenance',{})))
                cover=None
                for f in files:
                    if f['role']=='audio':continue
                    if data['kind']=='singles':warnings.append('Doprovodný soubor Singles nebude importován.');continue
                    name=f.get('artwork_name') or PurePosixPath(f['path']).name;ext=Path(name).suffix.lower()
                    if f['role']=='artwork':
                        if cover is None and ext in ('.jpg','.jpeg','.png') and (data.get('cover')==f['path'] or
                                not data.get('cover') and Path(name).stem.casefold() in ('cover','folder','front')):
                            from PIL import Image
                            try:
                                with Image.open(safe_path(self.root,f['path'],file=True),formats=['PNG' if ext=='.png' else 'JPEG']) as image:
                                    if image.width*image.height>40_000_000:raise ValueError('Obal je příliš velký.')
                                    image.verify()
                            except (OSError,ValueError):
                                blockers.append('Hlavní obal nelze ověřit.')
                            dest='cover.png' if ext=='.png' else 'cover.jpg';cover=f
                        else:dest='Artwork/'+component(name)
                    elif ext=='.lrc':
                        # Map sidecar only when original stem matches exactly one selected audio.
                        matches=[r for r in planned if r['role']=='audio' and canon(str(PurePosixPath(r['source']).with_suffix('')))==canon(str(PurePosixPath(f['path']).with_suffix('')))]
                        if len(matches)!=1:warnings.append('LRC bez jednoznačné skladby zůstane na vstupu.');continue
                        dest=str(PurePosixPath(matches[0]['dest']).with_suffix('.lrc'))
                    elif f['role']=='video':dest='Video/'+component(name)
                    elif ext=='.cue':
                        from .ingest_shared import cue_bytes
                        try:
                            if f['size']>1024*1024:raise ValueError()
                            raw=safe_path(self.root,f['path'],file=True).read_bytes()
                            cue_bytes(raw,f['path'],planned)
                        except (ValueError,OSError):
                            warnings.append('Nejednoznačné CUE zůstane ve vstupu: '+name)
                            continue
                        dest=component(name)
                    else:dest=component(name)
                    selected=f.get('analysis',{})
                    if not selected.get('sha256'):blockers.append('Doprovodný soubor nebyl ověřen: '+name)
                    planned.append(dict(source=f['path'],dest=dest,size=f['size'],mtime_ns=f['mtime_ns'],
                        sha256=selected.get('sha256',''),changes={},role=f['role'],rewrite_cue=ext=='.cue'))
                if data.get('cover')=='external' and data['kind']!='singles':
                    material=data.get('external_cover')
                    valid=material and any(x['provider']=='MusicBrainz' and x['external_id']==material.get('mbid') for x in data.get('links',[]))
                    if not valid:blockers.append('Externí obal neodpovídá potvrzenému vydání.')
                    else:
                        generated_cover(material);planned.append(material);cover=material
                if data.get('cover')=='embedded_export' and data['kind']!='singles':
                    material=data.get('embedded_cover')
                    if not material or material.get('audio_source') not in {f['path'] for f in audio}:blockers.append('Vyberte zdroj vloženého obalu.')
                    else:
                        generated_cover(material);planned.append(material);cover=material
                if data.get('cover') not in ('',None,'embedded','external','embedded_export') and not cover:blockers.append('Vybraný hlavní obal není zahrnut.')
                if not cover and not any(f.get('technical',{}).get('embedded') for f in audio):warnings.append('Chybí hlavní obal.')
            if len(planned)>MAX_FILES:blockers.append('Příliš mnoho souborů v plánu.')
            if len({canon(r['dest']) for r in planned})!=len(planned):blockers.append('Kolize názvů souborů.')
            if candidates and not materials and not (body.action=='keep_both' and body.allow_duplicate):blockers.append('Existuje možné vydání nebo duplicita. Rozhodněte výslovně.')
            if body.action not in ('add','keep_both','materials'):blockers.append('Tato operace není bezpečnostně uvolněna.')
            if shutil.disk_usage(self.root).free < sum(f['size'] for f in planned)+1024*1024:blockers.append('Nedostatek volného místa.')
        except (ValueError,OSError) as exc:
            blockers.append(str(exc) if isinstance(exc,ValueError) else 'Zdroj nebo cíl není dostupný.')
        plan=dict(action='materials' if materials else 'add',release_id=body.release_id if materials else '',parent_id=parent_id,decision=body.action,target=target,files=planned,candidates=candidates,
                  catalog_revision=revision,preferred_cover=bool(data.get('cover') and data.get('cover')!='embedded' and not materials and any(r['dest'] in ('cover.jpg','cover.png') for r in planned)),
                  links=[] if materials else data.get('links',[]),
                  warnings=list(dict.fromkeys(warnings)),blockers=list(dict.fromkeys(blockers)),
                  excluded=[f['path'] for f in data['files'] if f['path'] not in {r['source'] for r in planned}])
        if not materials:
            summary=dr.album([f.get('analysis',{}) for f in audio])
            plan['dynamic_range']=summary
            # Track readings use the current measured method only. Album tags require
            # complete selected membership, contiguous positions and matching declared totals.
            by_source={f['path']:f for f in audio}
            complete=(data['kind']!='singles' and len(audio)==sum(f['role']=='audio' for f in data['files']))
            positions={}
            for item in audio:
                t=item.get('effective',{})
                d=number(t.get('discnumber',''));n=number(t.get('tracknumber',''))
                positions.setdefault(d,[]).append(n)
            complete=bool(complete and positions and sorted(positions)==list(range(1,max(positions)+1))
                and all(sorted(ns)==list(range(1,len(ns)+1)) for ns in positions.values())
                and all(number(f.get('effective',{}).get('disctotal',''))==len(positions)
                    and number(f.get('effective',{}).get('tracktotal',''))==len(positions[number(f.get('effective',{}).get('discnumber',''))]) for f in audio))
            for row in planned:
                if row['role']!='audio' or not row['source'].lower().endswith('.flac'):continue
                item=by_source[row['source']]
                tech=item.get('technical',{})
                reading=item.get('analysis',{}).get('dynamic_range',{})
                if reading.get('method')==dr.METHOD and reading.get('value') is not None and not tech.get('dr'):
                    row['changes']['DYNAMIC RANGE']=str(reading['value'])
                if complete and summary['value'] is not None and not tech.get('album_dr'):
                    row['changes']['ALBUM DYNAMIC RANGE']=str(summary['value'])
            for item in audio:
                reading=item.get('analysis',{}).get('dynamic_range',{})
                if reading and reading.get('method')!=dr.METHOD:
                    note='Starší metoda DR. Pro aktuální výpočet znovu ověřte soubory.'
                    if note not in plan['warnings']:plan['warnings'].append(note)
                    continue
                actual=reading.get('value')
                if actual is None and not item.get('technical',{}).get('dr'):
                    plan['warnings'].append(f"{PurePosixPath(item['path']).name} · DR nebylo možné určit.")
                tagged=dr.tag_number(item.get('technical',{}).get('dr'))
                if actual is not None and tagged is not None and actual!=tagged:
                    plan['warnings'].append(f"{PurePosixPath(item['path']).name} · DR tag {tagged}, odhad {actual}.")
            tagged_albums={dr.tag_number(f.get('technical',{}).get('album_dr')) for f in audio}
            if summary['value'] is not None and tagged_albums-{None,summary['value']}:
                plan['warnings'].append('Odhad DR výběru se liší od album DR v souborech.')
            for item in files:
                reported=item.get('analysis',{}).get('report',{})
                if (reported.get('status')=='reported_only' and summary['value'] is not None
                    and len(reported['tracks'])==len(audio) and reported['album']!=summary['value']):
                    plan['warnings'].append(f"DR report {reported['album']}, odhad výběru {summary['value']}. Ověřte shodu vydání.")
        digest=signature(plan)
        self.store.execute('INSERT OR REPLACE INTO import_plans VALUES(?,?,?,?)',(id,body.revision,digest,json.dumps(plan,ensure_ascii=False)))
        return dict(plan,hash=digest,revision=body.revision)

    def confirm(self,id,body):
        existing=self.store.one('SELECT * FROM import_jobs WHERE draft_id=? AND revision=?',(id,body.revision))
        if existing and existing['plan_hash']==body.hash and body.confirm:return existing
        row=self.check(id,body.revision)
        if not body.confirm or not self.online():raise HTTPException(409,'Vyžaduje se potvrzení a dostupný Worker.')
        if dr_catalog.status(self).get('state')=='running':raise HTTPException(409,'Před importem pozastavte dávku DR.')
        self.current(row)
        saved=self.store.one('SELECT * FROM import_plans WHERE draft_id=? AND revision=?',(id,body.revision))
        if not saved or saved['hash']!=body.hash:raise HTTPException(409,'Neaktuální náhled.')
        plan=json.loads(saved['payload'])
        if row['state']!='draft' or signature(plan)!=body.hash:raise HTTPException(409,'Neaktuální náhled.')
        if plan['blockers'] or not plan['target']:raise HTTPException(409,'Náhled obsahuje blokátory.')
        self.revalidate(plan)
        job=uid();epoch=uid()
        try:
            with self.store.connect() as c:
                c.execute('BEGIN IMMEDIATE')
                c.execute('INSERT INTO import_jobs VALUES(?,?,?,?,?,?,?,NULL)',(job,id,body.revision,body.hash,epoch,'staging',self.clock()))
                if c.execute("UPDATE import_drafts SET state='confirmed',updated=? WHERE id=? AND revision=? AND state='draft' AND EXISTS (SELECT 1 FROM import_plans WHERE draft_id=? AND revision=? AND hash=?)",
                             (self.clock(),id,body.revision,id,body.revision,body.hash)).rowcount!=1:
                    raise HTTPException(409,'Neaktuální náhled.')
                c.execute('INSERT INTO import_events VALUES(?,?,?,?)',(job,1,'staging',self.clock()))
        except sqlite3.IntegrityError:raise HTTPException(409,'Jiný import již probíhá.')
        return self.store.one('SELECT * FROM import_jobs WHERE id=?',(job,))

    def revalidate(self,plan):
        if self.store.one("SELECT revision FROM overview_sections WHERE name='catalog'")['revision']!=plan['catalog_revision']:
            raise HTTPException(409,'Katalog se změnil. Obnovte náhled.')
        if safe_path(self.root,plan['target'],missing=True).exists():raise HTTPException(409,'Cíl již existuje.')
        if self.store.one("SELECT 1 FROM tracks WHERE substr(path,1,?)=? LIMIT 1",
                          (len(plan['target'])+1,plan['target']+'/')):
            raise HTTPException(409,'Cíl je již v katalogu.')
        for row in plan['files']:
            if row.get('generated'):
                generated_cover(row);continue
            source=safe_path(self.root,row['source'],file=True)
            if stat_info(source)!={k:row[k] for k in ('size','mtime_ns')} or file_hash(source)!=row['sha256']:
                raise HTTPException(409,'Vstup se změnil.')

    def job_state(self,id,state,error=None):
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute('UPDATE import_jobs SET state=?,updated=?,error=? WHERE id=?',(state,self.clock(),error,id))
            c.execute('INSERT INTO import_events SELECT ?,coalesce(max(seq),0)+1,?,? FROM import_events WHERE job_id=?',
                      (id,state,self.clock(),id))
            if state=='failed':
                c.execute("UPDATE import_drafts SET state='draft',revision=revision+1,updated=? WHERE id=(SELECT draft_id FROM import_jobs WHERE id=?) AND state='confirmed'",(self.clock(),id))

    def envelope(self,job,plan,action):
        return dict(version=1,id=job['id'],epoch=job['epoch'],hash=job['plan_hash'],action=action,plan=plan)

    def reserve(self,job,plan):
        self.revalidate(plan)
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute("SELECT 1 FROM jobs WHERE state IN ('running','cancelling')").fetchone():return False
            if c.execute("SELECT revision FROM overview_sections WHERE name='catalog'").fetchone()[0]!=plan['catalog_revision']:
                raise HTTPException(409,'Katalog se změnil.')
            if c.execute("SELECT 1 FROM tracks WHERE substr(path,1,?)=?",(len(plan['target'])+1,plan['target']+'/')).fetchone():
                raise HTTPException(409,'Cíl se změnil.')
            c.execute('INSERT INTO import_reservations VALUES(?,?)',(plan['target'],job['id']))
            c.execute("UPDATE import_jobs SET state='publishing',updated=? WHERE id=?",(self.clock(),job['id']))
            c.execute('INSERT INTO import_events SELECT ?,coalesce(max(seq),0)+1,?,? FROM import_events WHERE job_id=?',
                      (job['id'],'publishing',self.clock(),job['id']))
        return True

    def commit(self,job,plan,result):
        if result.get('target')!=plan['target']:raise ValueError('Invalid target receipt')
        st=safe_path(self.root,plan['target']).lstat()
        if result.get('directory_id')!=[st.st_dev,st.st_ino]:raise ValueError('Published directory changed')
        published={f['dest']:f for f in result['files']}
        if set(published)!={f['dest'] for f in plan['files']}:raise ValueError('Incomplete published tree')
        tree=enumerate_files(self.root,plan['target'])
        if {f['path'] for f in tree}!={plan['target']+'/'+r['dest'] for r in plan['files']}:raise ValueError('Unexpected published files')
        entries=[]
        cover=next((plan['target']+'/'+r['dest'] for r in plan['files'] if r['dest'] in ('cover.jpg','cover.png')),None)
        for row in plan['files']:
            rel=plan['target']+'/'+row['dest'];file=safe_path(self.root,rel,file=True)
            evidence=published[row['dest']]
            if file_hash(file)!=evidence['sha256']:raise ValueError('Published hash mismatch')
            if row['role']!='audio':continue
            if any(evidence['analysis'].get(k)!=row['analysis'].get(k) for k in ('integrity','pcm_sha256','payload','rate','channels','bits','samples','md5')):
                raise ValueError('Audio receipt mismatch')
            value=read_tags(file,rel)
            value.update(id=uid(),path=rel,digest=evidence['analysis']['payload'],artwork=cover,scanning=True,**stat_info(file))
            value['import_origin']=row.get('provenance',{})
            value['recording_id']=row.get('recording_id')
            entries.append(value)
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute('SELECT 1 FROM import_receipts WHERE job_id=?',(job['id'],)).fetchone():return
            if c.execute("SELECT revision FROM overview_sections WHERE name='catalog'").fetchone()[0]!=plan['catalog_revision']:
                raise ValueError('Catalogue changed after reservation')
            if not c.execute('SELECT 1 FROM import_reservations WHERE job_id=? AND path=?',(job['id'],plan['target'])).fetchone():
                raise ValueError('Missing reservation')
            for t in entries:
                c.execute("INSERT INTO tracks("+','.join(FIELDS)+") VALUES ("+','.join('?' for _ in FIELDS)+")",tuple(t.get(k) for k in FIELDS))
                c.execute('INSERT INTO sources VALUES(?,?)',(t['id'],t['digest']))
                c.execute('INSERT INTO media_info VALUES(?,?,?)',(t['id'],t.get('discs',0),int(t.get('embedded',False))))
                project(c,t)
                if t.get('recording_id'):
                    c.execute("INSERT OR IGNORE INTO external_links VALUES('track',?,'MusicBrainz',?,'manual',?)",
                              (t['id'],t['recording_id'],self.clock()))
                for field,origin in t.get('import_origin',{}).items():
                    c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',
                              (f'provenance:track:{t["id"]}:und:{field}',json.dumps(origin)))
            if plan['action']=='materials':
                release=c.execute('SELECT folder FROM releases WHERE id=?',(plan['release_id'],)).fetchone()
                if not release or release[0]+'/Artwork'!=plan['target'] or entries:
                    raise ValueError('Release changed')
            else:
                releases={c.execute('SELECT release_id FROM catalog WHERE track_id=?',(t['id'],)).fetchone()[0] for t in entries}
                if len(releases)!=1:raise ValueError('Imported release identity is ambiguous')
                release=next(iter(releases))
                for link in plan.get('links',[]):
                    if c.execute("SELECT 1 FROM external_links WHERE kind='release' AND entity=? AND provider=? AND external_id<>? AND state IN ('manual','automatic')",
                                 (release,link['provider'],link['external_id'])).fetchone():
                        raise ValueError('Confirmed external identity conflict')
                    c.execute("INSERT OR IGNORE INTO external_links VALUES('release',?,?,?,'manual',?)",
                              (release,link['provider'],link['external_id'],self.clock()))
            if cover and plan.get('preferred_cover'):
                c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',('import-cover:'+release,cover))
            for material in plan['files']:
                if material.get('source')=='@external-cover':
                    c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',('cover:'+release+':credit',json.dumps(material['credit'])))
            c.execute('INSERT INTO import_receipts VALUES(?,?,?,?)',(job['id'],job['plan_hash'],json.dumps(result),self.clock()))
            c.execute("UPDATE import_jobs SET state='completed',error=NULL,updated=? WHERE id=?",(self.clock(),job['id']))
            c.execute("UPDATE import_drafts SET state='completed',updated=? WHERE id=?",(self.clock(),job['draft_id']))
            c.execute('DELETE FROM import_reservations WHERE job_id=?',(job['id'],))
            c.execute('INSERT INTO import_events SELECT ?,coalesce(max(seq),0)+1,?,? FROM import_events WHERE job_id=?',
                      (job['id'],'completed',self.clock(),job['id']))

    def job_detail(self,id):
        job=self.store.one('SELECT * FROM import_jobs WHERE id=?',(id,))
        if not job:raise HTTPException(404,'Úloha neexistuje.')
        events=self.store.all('SELECT phase,at FROM import_events WHERE job_id=? ORDER BY seq',(id,))
        saved=self.store.one('SELECT payload FROM import_plans WHERE draft_id=? AND revision=?',(job['draft_id'],job['revision']))
        if not saved:return dict(job,events=events)
        plan=json.loads(saved['payload'])
        value=dict(job,events=events,target=plan['target'],total=len(plan['files']),excluded=len(plan['excluded']))
        if self.results and job['state']=='staging':
            try:
                progress=read_json(self.results/(id+'.progress.json'))
                if all(progress.get(k)==job[v] for k,v in (('id','id'),('epoch','epoch'),('hash','plan_hash'))):
                    value['progress']=progress
            except (OSError,ValueError,TypeError):pass
        committed=self.store.one('SELECT published,committed FROM import_receipts WHERE job_id=?',(id,))
        if committed:
            value['cover_credit']=next((r['credit'] for r in plan['files'] if r.get('generated')),None)
            receipt=json.loads(committed['published'])
            value['stage_seconds']=receipt.get('stage_seconds')
            value['elapsed']=max(0,committed['committed']-events[0]['at']) if events else None
            value['release_id']=plan['release_id'] if plan['action']=='materials' else None
            if not value['release_id']:
                row=self.store.one('SELECT id FROM releases WHERE folder=?',(plan['target'],))
                value['release_id']=row['id'] if row else None
            req=self.envelope(job,plan,'cleanup')
            if self.requests and self.results and (self.requests/(id+'.cleanup.json')).is_file():
                reply=self.result(req)
                value['cleanup']=dict(state='pending') if reply is None else dict(state='completed' if reply.get('ok') else 'failed',files=reply.get('files',[]))
            else:value['cleanup']=dict(state='retained')
        return value

    def cleanup(self,id,body):
        job=self.store.one('SELECT * FROM import_jobs WHERE id=?',(id,))
        if (not job or job['state']!='completed' or job['revision']!=body.revision
                or job['plan_hash']!=body.hash or not body.confirm):
            raise HTTPException(409,'Odstranění vyžaduje dokončený import, aktuální potvrzení a Worker.')
        if self.requests and self.results and (self.requests/(id+'.cleanup.json')).is_file():return self.job_detail(id)
        if not self.online():raise HTTPException(409,'Worker není dostupný.')
        receipt=self.store.one('SELECT plan_hash FROM import_receipts WHERE job_id=?',(id,))
        saved=self.store.one('SELECT payload FROM import_plans WHERE draft_id=? AND revision=?',(job['draft_id'],job['revision']))
        if not receipt or receipt['plan_hash']!=body.hash or not saved:raise HTTPException(409,'Chybí doklad úspěšné indexace.')
        plan=json.loads(saved['payload'])
        if signature(plan)!=body.hash:raise HTTPException(409,'Neplatný plán importu.')
        # Check that every imported audio file is still indexed and present.
        for r in plan['files']:
            if r['role']=='audio' and not self.store.one('SELECT id FROM tracks WHERE path=?',(plan['target']+'/'+r['dest'],)):
                raise HTTPException(409,'Importované audio již není v katalogu.')
        self.send(self.envelope(job,plan,'cleanup'))
        return self.job_detail(id)

    def diagnostics(self):
        def access(path,mode):
            return bool(path and path.is_dir() and not path.is_symlink() and os.access(path,mode))
        beat={}
        if self.results:
            try:beat=read_json(self.results/'heartbeat.json')
            except (OSError,ValueError,TypeError):pass
        return dict(configured=self.configured,online=self.online(),replacement=False,
            incoming_readable=access(self.root/'_nove',os.R_OK|os.X_OK),
            requests_writable=access(self.requests,os.W_OK|os.X_OK),
            results_readable=access(self.results,os.R_OK|os.X_OK),
            library_readable=access(self.root,os.R_OK|os.X_OK),
            worker_permissions=beat.get('permissions',{}))

    def tick(self):
        if not self.configured:return
        with self.lock:
            # Analysis writes advance the catalog revision held by a confirmed import.
            if not self.store.one("SELECT 1 FROM import_jobs WHERE state NOT IN ('completed','cancelled','failed','rolled_back')"):
                try:dr_catalog.tick(self)
                except (ValueError,OSError,sqlite3.Error):pass
                for d in self.store.all("SELECT * FROM import_drafts WHERE state='analyzing'"):
                    try:self.reconcile_analysis(decode(d))
                    except (ValueError,OSError,sqlite3.Error):continue
            for job in self.store.all("SELECT * FROM import_jobs WHERE state IN ('staging','waiting_safe','publishing','recovery_required','rolling_back')"):
                saved=self.store.one('SELECT payload FROM import_plans WHERE draft_id=? AND revision=?',(job['draft_id'],job['revision']))
                if not saved:continue
                plan=json.loads(saved['payload'])
                try:
                    if job['state']=='rolling_back':
                        req=self.envelope(job,plan,'rollback');self.send(req);r=self.result(req)
                        if r is None:continue
                        if not r.get('ok'):
                            self.job_state(job['id'],'recovery_required','rollback_unverified');continue
                        if safe_path(self.root,plan['target'],missing=True).exists():
                            raise ValueError('Rollback not verified')
                        with self.store.connect() as c:
                            c.execute('BEGIN IMMEDIATE')
                            c.execute("UPDATE import_jobs SET state='rolled_back',updated=?,error=NULL WHERE id=?",(self.clock(),job['id']))
                            c.execute("UPDATE import_drafts SET state='cancelled',updated=? WHERE id=?",(self.clock(),job['draft_id']))
                            c.execute('DELETE FROM import_reservations WHERE job_id=?',(job['id'],))
                        continue
                    if job['state']=='staging':
                        req=self.envelope(job,plan,'stage');self.send(req);r=self.result(req)
                        if r is None:continue
                        if not r.get('ok'):self.job_state(job['id'],'failed',r.get('error'));continue
                        self.job_state(job['id'],'waiting_safe');job['state']='waiting_safe'
                    if job['state']=='waiting_safe':
                        if not self.reserve(job,plan):continue
                        job['state']='publishing'
                    if job['state'] in ('publishing','recovery_required'):
                        if job.get('error')=='rollback_unverified':continue
                        req=self.envelope(job,plan,'publish');self.send(req);r=self.result(req)
                        if r is None:continue
                        if not r.get('ok'):
                            if job['state']!='recovery_required':self.job_state(job['id'],'recovery_required',r.get('error'))
                            continue
                        self.commit(job,plan,r)
                except Exception:
                    if job['state'] in ('publishing','recovery_required','rolling_back'):
                        if job['state']!='recovery_required':self.job_state(job['id'],'recovery_required','rollback_unverified' if job['state']=='rolling_back' else 'verification_failed')
                    elif job['state']=='waiting_safe':
                        self.job_state(job['id'],'failed','revalidation_failed')

    def cancel_job(self,id,body):
        job=self.store.one('SELECT * FROM import_jobs WHERE id=?',(id,))
        if not job or not body.confirm or job['plan_hash']!=body.hash or job['revision']!=body.revision or job['state'] not in ('staging','waiting_safe'):
            raise HTTPException(409,'Zrušení není bezpečné nebo potvrzení neplatí.')
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute("SELECT 1 FROM import_reservations WHERE job_id=?",(id,)).fetchone():
                raise HTTPException(409,'Publikace již začala.')
            c.execute("UPDATE import_jobs SET state='cancelled',updated=? WHERE id=?",(self.clock(),id))
            c.execute("UPDATE import_drafts SET state='cancelled',updated=? WHERE id=?",(self.clock(),job['draft_id']))
            c.execute('INSERT INTO import_events SELECT ?,coalesce(max(seq),0)+1,?,? FROM import_events WHERE job_id=?',
                      (id,'cancelled',self.clock(),id))
        return self.store.one('SELECT * FROM import_jobs WHERE id=?',(id,))

    def recover(self,id,body):
        job=self.store.one('SELECT * FROM import_jobs WHERE id=?',(id,))
        if not job or not body.confirm or job['plan_hash']!=body.hash or job['revision']!=body.revision or job['state']!='recovery_required':
            raise HTTPException(409,'Neplatný požadavek na obnovu.')
        plan=json.loads(self.store.one('SELECT payload FROM import_plans WHERE draft_id=? AND revision=?',(job['draft_id'],job['revision']))['payload'])
        if self.result(self.envelope(job,plan,'publish')) is None:
            raise HTTPException(409,'Publikace ještě nemá konečný výsledek.')
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute('SELECT 1 FROM import_receipts WHERE job_id=?',(id,)).fetchone():
                raise HTTPException(409,'Databázový commit již proběhl.')
            if c.execute("SELECT 1 FROM tracks WHERE substr(path,1,?)=? LIMIT 1",(len(plan['target'])+1,plan['target']+'/')).fetchone():
                raise HTTPException(409,'Cíl je již v katalogu.')
            if not c.execute('SELECT 1 FROM import_reservations WHERE job_id=?',(id,)).fetchone():
                raise HTTPException(409,'Chybí rezervace.')
            c.execute("UPDATE import_jobs SET state='rolling_back',updated=? WHERE id=?",(self.clock(),id))
        return self.store.one('SELECT * FROM import_jobs WHERE id=?',(id,))

    def pause(self,id,body):
        row=self.check(id,body.revision)
        if row['state']=='analyzing':
            self.save(row,row['payload'],'analysis_paused',row['revision']+1)
            return self.draft(id)
        if row['state']!='draft':raise HTTPException(409,'Pozastavit lze pouze rozpracovaný návrh před spuštěním úlohy.')
        self.save(row,row['payload'],'paused',row['revision']+1)
        return self.draft(id)

    def resume(self,id,body):
        row=self.check(id,body.revision)
        if row['state']=='analysis_paused':
            self.current(row)
            self.save(row,row['payload'],'analyzing',row['revision']+1)
            return self.draft(id)
        if row['state']!='paused':raise HTTPException(409,'Návrh není pozastaven.')
        self.current(row)
        self.save(row,row['payload'],'draft',row['revision']+1)
        return self.draft(id)

    def merge(self,id,body):
        left=self.check(id,body.revision)
        right=self.check(body.other,body.other_revision)
        if left['id']==right['id'] or any(r['state']!='draft' for r in (left,right)):
            raise HTTPException(409,'Sloučit lze dva různé rozpracované návrhy.')
        self.current(left);self.current(right)
        files=left['payload']['files']+right['payload']['files']
        if len(files)>MAX_FILES or len({f['path'] for f in files})!=len(files):raise HTTPException(409,'Skupiny se překrývají.')
        if left['payload'].get('links') or right['payload'].get('links'):
            raise HTTPException(409,'Nejprve vyřešte potvrzené externí identity.')
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute("UPDATE import_drafts SET payload=?,revision=revision+1,updated=? WHERE id=? AND revision=?",
                      (json.dumps(dict(left['payload'],files=files)),self.clock(),id,left['revision']))
            c.execute("UPDATE import_drafts SET state='cancelled',revision=revision+1,updated=? WHERE id=? AND revision=?",
                      (self.clock(),right['id'],right['revision']))
            c.execute('DELETE FROM import_plans WHERE draft_id IN (?,?) AND NOT EXISTS (SELECT 1 FROM import_jobs j WHERE j.draft_id=import_plans.draft_id AND j.revision=import_plans.revision)',(id,right['id']))
        return self.draft(id)

    def cancel(self,id,body):
        row=self.check(id,body.revision)
        self.save(row,row['payload'],'cancelled',row['revision']+1)
        return self.draft(id)

def router(ingest):
    api=APIRouter(prefix='/api/v1/import')
    def guarded(fn,*args):
        try:
            with ingest.lock:return fn(*args)
        except (OSError,ValueError):raise HTTPException(409,'Vstup, cíl nebo Worker nelze bezpečně ověřit.') from None
    @api.get('/dr')
    def dr_list(q:str='',offset:int=0):
        pattern='%'+q[:200]+'%'
        rows=ingest.store.all('''SELECT r.id,r.folder,a.title,a.artist FROM releases r JOIN albums a ON a.id=r.album_id
            WHERE (sort_text(a.title) LIKE sort_text(?) OR sort_text(a.artist) LIKE sort_text(?))
            AND EXISTS (SELECT 1 FROM catalog c WHERE c.release_id=r.id)
            ORDER BY sort_text(a.artist),sort_text(a.title),r.id LIMIT 31 OFFSET ?''',(pattern,pattern,max(0,offset)))
        return dict(items=rows[:30],more=len(rows)>30,job=dr_catalog.status(ingest),online=ingest.online())
    @api.get('/dr/{release}')
    def dr_results(release:str):return dr_catalog.results(ingest,release)
    @api.post('/dr/{release}/{action}')
    def dr_control(release:str,action:Literal['start','start_missing','pause','resume','cancel']):
        return guarded(dr_catalog.control,ingest,release,action)
    @api.get('/artists')
    def artists(q:str=''):
        query='%'+q[:200]+'%'
        return [r['artist'] for r in ingest.store.all('SELECT DISTINCT artist FROM albums WHERE sort_text(artist) LIKE sort_text(?) ORDER BY sort_text(artist) LIMIT 30',(query,))]
    @api.get('/status')
    def status():return ingest.diagnostics()
    @api.get('/drafts')
    def drafts():return ingest.list()
    @api.get('/drafts/{id}')
    def detail(id:str):return ingest.draft(id)
    @api.post('/discover')
    def discover():return guarded(ingest.discover)
    @api.patch('/drafts/{id}')
    def edit(id:str,body:Edit):return guarded(ingest.edit,id,body)
    @api.post('/drafts/{id}/lyrics')
    def lyrics(id:str,body:LyricsRequest):return JSONResponse(guarded(ingest.lyrics,id,body),headers={'Cache-Control':'no-store'})
    @api.post('/drafts/{id}/artwork/external')
    def external_cover(id:str,body:CoverChoice):return guarded(ingest.select_cover,id,body)
    @api.post('/drafts/{id}/artwork/embedded')
    def embedded_cover(id:str,body:CoverChoice):return guarded(ingest.select_embedded,id,body)
    @api.get('/drafts/{id}/artwork')
    def image(id:str,path:str):return guarded(ingest.image,id,path)
    @api.post('/drafts/{id}/group')
    def split(id:str,body:Group):return guarded(ingest.split,id,body)
    @api.post('/drafts/{id}/merge')
    def merge(id:str,body:Merge):return guarded(ingest.merge,id,body)
    @api.post('/drafts/{id}/pause')
    def pause(id:str,body:Revision):return guarded(ingest.pause,id,body)
    @api.post('/drafts/{id}/resume')
    def resume(id:str,body:Revision):return guarded(ingest.resume,id,body)
    @api.post('/drafts/{id}/analyze')
    def analyze(id:str,body:Analyze):return guarded(ingest.analyze,id,body)
    @api.post('/drafts/{id}/external')
    def external(id:str,body:ProviderSearch):
        return JSONResponse(guarded(ingest.provider_search,id,body),headers={'Cache-Control':'no-store'})
    @api.post('/drafts/{id}/external/detail')
    def external_detail(id:str,body:ProviderDetail):
        return JSONResponse(guarded(ingest.provider_detail,id,body),headers={'Cache-Control':'no-store'})
    @api.post('/drafts/{id}/external/select')
    def select(id:str,body:ProviderSelect):return guarded(ingest.provider_select,id,body)
    @api.post('/drafts/{id}/preview')
    def preview(id:str,body:Preview):return guarded(ingest.preview,id,body)
    @api.post('/drafts/{id}/confirm',status_code=202)
    def confirm(id:str,body:Confirm):return guarded(ingest.confirm,id,body)
    @api.post('/drafts/{id}/cancel')
    def cancel(id:str,body:Revision):return guarded(ingest.cancel,id,body)
    @api.get('/jobs')
    def jobs():return ingest.store.all('SELECT * FROM import_jobs ORDER BY updated DESC LIMIT 100')
    @api.post('/jobs/{id}/cancel')
    def cancel_job(id:str,body:Confirm):return guarded(ingest.cancel_job,id,body)
    @api.post('/jobs/{id}/recovery')
    def recover(id:str,body:Confirm):return guarded(ingest.recover,id,body)
    @api.post('/jobs/{id}/cleanup')
    def cleanup(id:str,body:Confirm):return guarded(ingest.cleanup,id,body)
    @api.get('/jobs/{id}')
    def job(id:str):return guarded(ingest.job_detail,id)
    return api
)
    provider:Literal['MusicBrainz','Discogs','iTunes','TheAudioDB']

class ProviderDetail(Revision):
    token:str=Field(max_length=64)
    external_id:str=Field(max_length=80)

class TrackChoice(BaseModel):
    model_config=ConfigDict(extra='forbid')
    index:int=Field(ge=0,lt=500)
    fields:list[Literal['title','artist','tracknumber','discnumber','composer','lyricist','conductor','orchestra','soloist','producer','isrc']]=Field(default_factory=list,max_length=11)
    confirm_id:bool=False

class ProviderSelect(ProviderDetail):
    fields:list[Literal["album","albumartist","date","label","catalognumber"]]=Field(default_factory=list,max_length=5)
    tracks:dict[str,TrackChoice]=Field(default_factory=dict,max_length=MAX_FILES)
    missing_only:bool=True
    confirm_id:bool=True

class CoverChoice(Revision):
    confirm:bool=False
    path:str=Field(default='',max_length=1600)

class LyricsRequest(Revision):
    path:str=Field(max_length=1600)
    online:bool=False

class Confirm(Revision):
    hash:str=Field(min_length=64,max_length=64)
    confirm:bool=False

class Ingest:
    def __init__(self,store,root,requests=None,results=None,clock=time.time,manager=None):
        self.store=store;self.root=Path(root);self.requests=Path(requests) if requests else None
        self.results=Path(results) if results else None;self.clock=clock
        self.scan_seconds=SCAN_SECONDS
        self.lock=threading.RLock();self.manager=manager;self.provider_previews={}

    @property
    def configured(self):
        return bool(self.requests and self.results and self.requests.is_dir() and self.results.is_dir())

    def online(self):
        if not self.configured:return False
        try:
            beat=read_json(self.results/'heartbeat.json')
            return beat['version']==1 and 0<=self.clock()-beat['at']<30
        except (OSError,ValueError,TypeError,KeyError):return False

    def draft(self,id):
        row=self.store.one('SELECT * FROM import_drafts WHERE id=?',(id,))
        if not row:raise HTTPException(404,'Návrh neexistuje.')
        return decode(row)

    def check(self,id,rev):
        row=self.draft(id)
        if row['revision']!=rev or row['state'] in ('completed','confirmed','cancelled'):
            raise HTTPException(409,'Návrh se změnil nebo již byl potvrzen.')
        return row

    def save(self,row,payload,state,revision=None):
        rev=row['revision'] if revision is None else revision
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute('UPDATE import_drafts SET revision=?,state=?,payload=?,updated=? WHERE id=? AND revision=?',
                (rev,state,json.dumps(payload,ensure_ascii=False),self.clock(),row['id'],row['revision'])).rowcount!=1:
                raise HTTPException(409,'Návrh se změnil.')
            if rev!=row['revision']:
                c.execute('DELETE FROM import_plans WHERE draft_id=? AND NOT EXISTS (SELECT 1 FROM import_jobs j WHERE j.draft_id=import_plans.draft_id AND j.revision=import_plans.revision)',(row['id'],))

    def discover(self):
        if not self.root.is_dir():raise HTTPException(503,'Hudební zdroj není dostupný.')
        incoming=safe_path(self.root,'_nove',missing=True)
        if not incoming.exists():return []
        if not incoming.is_dir():raise HTTPException(409,'_nove není adresář.')
        now=self.clock()
        for folder in sorted(incoming.iterdir()):
            if folder.name.startswith('.') or folder.is_symlink() or not folder.is_dir():continue
            source='_nove/'+folder.name
            try:
                rows=enumerate_files(self.root,source)
            except (OSError,ValueError):continue
            if not any(classify(r['path'])=='audio' for r in rows):continue
            stamp=signature(rows)
            existing=self.store.one('SELECT * FROM import_drafts WHERE source_key=? ORDER BY created DESC LIMIT 1',(source,))
            if existing and existing['signature']==stamp:
                if existing['state']!='stabilizing' or now-existing['stable_since']<STABILITY_SECONDS:continue
                payload=json.loads(existing['payload'])
                for item in payload['files']:
                    if item['role']=='audio':
                        try:item.update(read_metadata(safe_path(self.root,item['path'],file=True),item['path']))
                        except Exception:item['error']='Metadata nelze přečíst.'
                infer(payload,self.store,now)
                self.save(existing,payload,'draft',existing['revision']+1)
                continue
            if existing and existing['state'] in ('confirmed','analyzing','analysis_paused'):continue
            if existing and existing['state'] not in ('completed','cancelled'):
                # Invalidate the outdated draft, without touching incoming files.
                self.store.execute("UPDATE import_drafts SET state='cancelled',updated=? WHERE id=?",(now,existing['id']))
            payload=dict(kind='album',files=[dict(r,role=classify(r['path']),selected=default_selected(r['path'])) for r in rows])
            self.store.execute('INSERT INTO import_drafts VALUES(?,?,?,?,?,?,?,?,?)',
                (uid(),source,1,'stabilizing',stamp,now,json.dumps(payload,ensure_ascii=False),now,now))
        return self.list()

    def prepare_next(self):
        # Only the background loop schedules work. A user edit invalidates this revision.
        if not self.online() or self.store.one("SELECT 1 FROM import_drafts WHERE state='analyzing'"):return
        for brief in self.store.all("SELECT id FROM import_drafts WHERE state='draft' ORDER BY updated"):
            row=self.draft(brief['id'])
            data=row['payload']
            if data.get('analysis_error'):continue
            if any(f['selected'] and not f.get('analysis') for f in data['files']):
                try:self.analyze(row['id'],Analyze(revision=row['revision']))
                except (HTTPException,OSError,ValueError):
                    if self.draft(row['id'])['revision']==row['revision']:
                        data['analysis_error']='Zkontrolujte dostupnost zdroje a obnovte návrh.'
                        self.save(row,data,'draft',row['revision']+1)
                return

    def list(self):
        return self.store.all("""SELECT id,source_key AS source,revision,state,updated,
            json_array_length(payload,'$.files') AS files FROM import_drafts
            WHERE state NOT IN ('completed','cancelled') ORDER BY updated DESC LIMIT 200""")

    def current(self,row):
        for f in row['payload']['files']:
            source=safe_path(self.root,f['path'],file=True)
            if stat_info(source)!={k:f[k] for k in ('size','mtime_ns')}:
                raise HTTPException(409,'Vstup se změnil. Obnovte detekci.')

    def edit(self,id,body):
        row=self.check(id,body.revision)
        if row['state'] in ('stabilizing','analyzing','analysis_paused'):raise HTTPException(409,'Vyčkejte na přípravu.')
        self.current(row)
        payload=row['payload'];files={x['path']:x for x in payload['files']}
        if not set(body.files)<=set(files):raise HTTPException(422,'Neznámý soubor.')
        for path,fields in body.files.items():
            f=files[path]
            if not set(fields)<= {'selected','tags','artwork_name'}:raise HTTPException(422,'Neznámá změna.')
            if 'selected' in fields:
                if type(fields['selected']) is not bool or f['role']=='unknown' and fields['selected']:
                    raise HTTPException(422,'Neplatný výběr.')
                f['selected']=fields['selected']
            if 'artwork_name' in fields:
                name=fields['artwork_name']
                if f['role']!='artwork' or not isinstance(name,str) or len(name)>200:
                    raise HTTPException(422,'Neplatný název obrázku.')
                if name and (component(name)!=name or Path(name).suffix.lower()!=Path(path).suffix.lower()):
                    raise HTTPException(422,'Zachovejte příponu a bezpečný název.')
                f['artwork_name']=name
            if 'tags' in fields:
                tags=fields['tags']
                if f['role']!='audio' or not isinstance(tags,dict) or not set(tags)<=set(FIELDS_EDIT):
                    raise HTTPException(422,'Neplatný tag.')
                for k,v in tags.items():
                    if not isinstance(v,str) or len(v)>1000 or any(ord(x)<32 for x in v):
                        raise HTTPException(422,'Neplatná hodnota tagu.')
                    if k in ('date','originaldate'):
                        current=f.get('effective',{}).get(k,'')
                        if v==current or (v and year(current)==v):continue
                        if v and not (len(v)==4 and v.isascii() and year(v)):
                            raise HTTPException(422,'Zadejte čtyřmístný rok.')
                        if v and year(f.get('original',{}).get(k,''))==v:v=f['original'][k]
                    if f.get('effective',{}).get(k,'')!=v.strip():
                        f.setdefault('provenance',{})[k]=dict(source='manual',at=self.clock())
                    f.setdefault('effective',{})[k]=v.strip()
        if body.cover is not None:
            if body.cover not in ('','embedded','external','embedded_export') and (body.cover not in files or files[body.cover]['role']!='artwork' or
                    Path(body.cover).suffix.lower() not in ('.jpg','.jpeg','.png') or not files[body.cover]['selected']):
                raise HTTPException(422,'Hlavní obal musí být vybraný JPG.')
            if body.cover=='external' and not payload.get('external_cover'):raise HTTPException(422,'Nejprve vyberte externí obal.')
            if body.cover=='embedded_export' and not payload.get('embedded_cover'):raise HTTPException(422,'Nejprve vyberte vložený obal.')
            payload['cover']=body.cover
        payload['kind']=body.kind
        self.save(row,payload,'draft',row['revision']+1)
        return self.draft(id)

    def split(self,id,body):
        row=self.check(id,body.revision)
        if row['state']!='draft':raise HTTPException(409,'Rozdělit lze připravený návrh.')
        paths=set(body.paths)
        files=row['payload']['files']
        moved=[x for x in files if x['path'] in paths];kept=[x for x in files if x['path'] not in paths]
        if len(moved)!=len(paths) or not all(any(f['role']=='audio' for f in group) for group in (moved,kept)):
            raise HTTPException(422,'Obě skupiny musí obsahovat zvukové soubory.')
        self.current(row)
        new=uid();now=self.clock()
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute('UPDATE import_drafts SET payload=?,revision=revision+1,updated=? WHERE id=? AND revision=?',
                (json.dumps(dict(row['payload'],files=kept)),now,id,row['revision']))
            c.execute('DELETE FROM import_plans WHERE draft_id=? AND NOT EXISTS (SELECT 1 FROM import_jobs j WHERE j.draft_id=import_plans.draft_id AND j.revision=import_plans.revision)',(id,))
            c.execute('INSERT INTO import_drafts VALUES(?,?,?,?,?,?,?,?,?)',
                (new,row['source_key']+'#'+new,1,'draft',signature(moved),now,
                 json.dumps(dict(kind=row['payload']['kind'],files=moved)),now,now))
        return self.draft(new)

    def send(self,req):
        if not self.configured:raise OSError('Worker IPC unavailable')
        path=self.requests/(req['id']+'.'+req['action']+'.json')
        if path.exists():
            if read_json(path)!=req:raise ValueError('IPC conflict')
        else:atomic_json(path,req)

    def result(self,req):
        try:r=read_json(self.results/(req['id']+'.'+req['action']+'.json'))
        except FileNotFoundError:return None
        if any(r.get(k)!=req.get(k) for k in ('id','hash','epoch','action','version')):
            raise ValueError('IPC receipt mismatch')
        return r

    def analyze(self,id,body):
        row=self.check(id,body.revision)
        if row['state']!='draft' or not self.online():raise HTTPException(409,'Návrh nebo Worker není připraven.')
        self.current(row)
        # Bound each request to one decode. Persist the remaining work before sending.
        files=[dict(source=f['path'],size=f['size'],mtime_ns=f['mtime_ns']) for f in row['payload']['files'] if f['selected']]
        payload=row['payload']
        payload.pop('analysis_error',None)
        if not files:raise HTTPException(422,'Vyberte soubory.')
        previous={item['path']:item.pop('analysis',None) for item in payload['files'] if item['selected']}
        deep=getattr(body,'deep',False)
        selected_audio=[f for f in payload['files'] if f['role']=='audio' and f['selected']]
        need_album=any(dr.tag_number(f.get('technical',{}).get('album_dr')) is None for f in selected_audio)
        by_path={f['path']:f for f in payload['files']}
        for entry in files:
            item=by_path[entry['source']]
            if item['role']=='audio':
                entry['mode']='deep' if deep else 'measure' if (need_album or dr.tag_number(item.get('technical',{}).get('dr')) is None) else 'inspect'
        for entry in files:
            cached=previous.get(entry['source'])
            if cached and cached.get('integrity') in ('verified','encoded_only'):entry['cached']=cached
        payload['pending_audio']=[x for x in files if classify(x['source'])=='audio']
        payload['analysis_total']=len(payload['pending_audio'])
        materials=[x for x in files if classify(x['source'])!='audio']
        self.next_analysis(row,payload,materials)
        return self.draft(id)

    def next_analysis(self,row,payload,files):
        if payload['pending_audio']:files.append(payload['pending_audio'].pop(0))
        req=dict(version=1,id=uid(),epoch=uid(),action='analyze',files=files,hash=signature(files))
        payload['analysis_request']=req
        self.save(row,payload,'analyzing',row['revision']+1)
        self.send(req)

    def reconcile_analysis(self,row):
        data=row['payload'];req=data['analysis_request']
        self.send(req);r=self.result(req)
        if r is None:return
        data.pop('analysis_request',None)
        if r.get('ok'):
            found={f['source']:f for f in r['files']}
            if set(found)!={f['source'] for f in req['files']}:raise ValueError('Incomplete analysis')
            for item in data['files']:
                value=found.get(item['path'])
                if value:
                    reused=value.pop('reused_analysis',False)
                    item['analysis']=value
                    if reused:continue  # preserve original measurement timestamp
                    dr_catalog.record(self,value)
                    if value.get('payload') and value.get('integrity')=='verified':
                        self.store.execute('INSERT OR REPLACE INTO import_analysis VALUES(?,?,?,?,?,?)',
                            (value['payload'],value.get('method','unknown'),value.get('decoder','unknown'),
                             'native PCM',json.dumps(value),self.clock()))
            if data.get('pending_audio'):
                self.next_analysis(row,data,[])
                return
        else:data['analysis_error']=r.get('error','analysis_failed')
        data.pop('pending_audio',None)
        data.pop('analysis_total',None)
        self.save(row,data,'draft',row['revision']+1)

    def provider_search(self,id,body):
        row=self.check(id,body.revision)
        if row['state']!='draft' or self.manager is None:
            raise HTTPException(409,'Návrh není připraven.')
        audio=next((x for x in row['payload']['files'] if x['role']=='audio' and x['selected']),None)
        t=(audio or {}).get('effective',{})
        if not t.get('album') or not (t.get('albumartist') or t.get('artist')):
            raise HTTPException(422,'Doplňte album a interpreta.')
        result=self.manager.attempt(body.provider,'release',dict(album=t['album'],album_artist=t.get('albumartist',''),
            artist=t.get('artist',''),title=t.get('title','')))
        hits=[]
        if isinstance(result.value,list):
            for hit in result.value[:10]:
                if not isinstance(hit,dict):continue
                key=str(hit.get('external_id') or hit.get('mbid') or '')
                if body.provider=='MusicBrainz':
                    from uuid import UUID
                    try:
                        if str(UUID(key))!=key:continue
                    except ValueError:continue
                elif not key.isascii() or not key.isdigit():continue
                hits.append(dict(external_id=key,**{k:str(hit.get(k) or '')[:300] for k in ('name','year','credit','detail')}))
        now=self.clock()
        self.provider_previews={k:v for k,v in self.provider_previews.items() if v[0]>now}
        while len(self.provider_previews)>=32:self.provider_previews.pop(next(iter(self.provider_previews)))
        token=uid()
        self.provider_previews[token]=(now+300,id,body.revision,body.provider,{h['external_id']:h for h in hits})
        return dict(token=token,hits=hits,state=result.state,retry=result.retry)

    def provider_detail(self,id,body):
        from . import ingest_external as ext
        row=self.check(id,body.revision)
        preview=self.provider_previews.get(body.token)
        if not preview or preview[0]<=self.clock() or preview[1:3]!=(id,body.revision) or body.external_id not in preview[4]:
            raise HTTPException(409,'Obnovte externí náhled.')
        if row['state']!='draft' or preview[3] not in self.manager.adapters:
            raise HTTPException(409,'Zdroj nebo návrh není připraven.')
        hit=preview[4][body.external_id]
        if 'comparison' not in hit:
            result=self.manager.attempt(preview[3],'compare',dict(kind='release',external_id=body.external_id))
            if result.state!='ready' or not isinstance(result.value,dict):
                return dict(state=result.state,retry=result.retry)
            raw=result.value
            record={k:ext.clean(raw.get(k)) for k in ('name','credit','year','label','country','catalog_number','release_type')}
            positions=[]
            for r in (raw.get('positions') or [])[:500]:
                if not isinstance(r,dict):continue
                d,n=number(r.get('disc')),number(r.get('track'))
                title=ext.clean(r.get('title'))
                if not d or not n or not title:continue
                key=ext.clean(r.get('external_id'))
                if preview[3]=='MusicBrainz' and key:
                    from uuid import UUID
                    try:
                        if str(UUID(key))!=key:key=''
                    except ValueError:key=''
                else:key='' # Only MusicBrainz recording identities are supported by Studio.
                positions.append(dict(disc=d,track=n,title=title,artist=ext.clean(r.get('artist')),
                    external_id=key,seconds=ext.positive(r.get('seconds')),
                    **{k:ext.clean(r.get(k)) for k in ('composer','lyricist','conductor','orchestra','soloist','producer','isrc')}))
            record.update(count=number(raw.get('count')) or len(positions),url=ext.link(preview[3],body.external_id),
                          tracks=positions,local=ext.compare(row['payload']['files'],positions))
            hit['comparison']=record
        return dict(state='ready',retry=0,**hit['comparison'])

    def provider_select(self,id,body):
        row=self.check(id,body.revision);preview=self.provider_previews.get(body.token)
        if not preview or preview[0]<=self.clock() or preview[1:3]!=(id,body.revision) or body.external_id not in preview[4]:
            raise HTTPException(409,'Obnovte externí náhled.')
        if preview[3] not in self.manager.adapters:raise HTTPException(409,'Zdroj je vypnutý.')
        data=row['payload']
        if row['state']!='draft':raise HTTPException(409,'Návrh není připraven.')
        hit=preview[4][body.external_id]
        detail=hit.get('comparison',{})
        provider=preview[3]
        if (body.fields or body.tracks) and provider not in ('MusicBrainz','Discogs','iTunes'):
            raise HTTPException(422,'Zdroj povoluje pouze výběr ID.')
        if provider!='MusicBrainz' and (body.fields or body.tracks) and not detail:
            raise HTTPException(422,'Nejprve porovnejte vydání.')
        def apply(item,k,value,external_id=body.external_id):
            value=str(value or '').strip()
            if not value or len(value)>300 or any(ord(ch)<32 for ch in value):
                return
            if item.get('provenance',{}).get(k,{}).get('source')=='manual':return
            if body.missing_only and item.get('effective',{}).get(k) and item.get('provenance',{}).get(k,{}).get('source')!='inferred':return
            item.setdefault('effective',{})[k]=value
            item.setdefault('provenance',{})[k]=dict(source=provider,external_id=external_id,at=self.clock())
        values=dict(album=detail.get('name') or hit['name'],albumartist=detail.get('credit') or hit['credit'],
                    date=year(detail.get('year') or hit['year']),label=detail.get('label'),catalognumber=detail.get('catalog_number'))
        audio={f['path']:f for f in data['files'] if f['role']=='audio' and f['selected']}
        remote=detail.get('tracks',[])
        if set(body.tracks)-set(audio) or len({t.index for t in body.tracks.values()})!=len(body.tracks):
            raise HTTPException(422,'Párování musí být jednoznačné.')
        if any(t.index>=len(remote) for t in body.tracks.values()):raise HTTPException(422,'Neznámá externí skladba.')
        for item in audio.values():
            for k in body.fields:apply(item,k,values[k])
        for path,choice in body.tracks.items():
            item=audio[path];r=remote[choice.index]
            fields=dict(title=r['title'],artist=r['artist'],tracknumber=r['track'],discnumber=r['disc'],
                **{k:r.get(k) for k in ('composer','lyricist','conductor','orchestra','soloist','producer','isrc')})
            for k in choice.fields:apply(item,k,fields[k],r['external_id'] or body.external_id)
            if choice.confirm_id and r['external_id'] and provider=='MusicBrainz':
                item['recording_id']=r['external_id']
        if body.confirm_id:
            links={x['provider']:x for x in data.get('links',[])}
            links[provider]=dict(provider=provider,external_id=body.external_id)
            data['links']=list(links.values())
        self.save(row,data,'draft',row['revision']+1)
        self.provider_previews.pop(body.token,None)
        return self.draft(id)

    def lyrics(self,id,body):
        from .encyclopedia import local_lyrics
        from . import providers
        from .discovery import external
        row=self.check(id,body.revision)
        audio=next((x for x in row['payload']['files'] if x['path']==body.path and x['role']=='audio'),None)
        if not audio or row['state']!='draft':raise HTTPException(404,'Skladba není v návrhu.')
        self.current(row)
        if body.online:
            t=audio.get('effective',{})
            value=external(providers.lyrics,dict(title=t.get('title'),artist=t.get('artist'),album=t.get('album'),duration=audio.get('technical',{}).get('duration')))
            return dict(value,source='LRCLIB')
        for suffix in ('.lrc','.txt'):
            path=str(PurePosixPath(body.path).with_suffix(suffix))
            if not any(x['path']==path and x['role']=='material' for x in row['payload']['files']):continue
            with safe_path(self.root,path,file=True).open('rb') as f:raw=f.read(131073)
            if 0<len(raw)<=131072:
                try:return dict(source=suffix,text=raw.decode('utf-8-sig'))
                except UnicodeDecodeError:pass
        return local_lyrics(self.root,body.path,sidecars=False) or dict(source='missing')

    def select_cover(self,id,body):
        from . import providers
        from .discovery import external
        from base64 import b64encode
        from hashlib import sha256
        row=self.check(id,body.revision)
        if row['state']!='draft' or not body.confirm or not self.manager or 'MusicBrainz' not in self.manager.adapters:
            raise HTTPException(409,'Výběr vyžaduje potvrzení, připravený návrh a povolený MusicBrainz.')
        mbid=next((x['external_id'] for x in row['payload'].get('links',[]) if x['provider']=='MusicBrainz'),'')
        if not mbid:raise HTTPException(422,'Nejprve potvrďte MusicBrainz ID vydání.')
        payload=row['payload']
        old=payload.get('external_cover')
        if old and old.get('mbid')==mbid:
            payload['cover']='external'
        else:
            image,credit=external(providers.cover,mbid)
            entry=dict(source='@external-cover',dest='cover.jpg',role='artwork',changes={},generated=True,
                size=len(image),mtime_ns=0,sha256=sha256(image).hexdigest(),image=b64encode(image).decode('ascii'),
                mbid=mbid,credit=credit)
            generated_cover(entry)
            payload['external_cover']=entry;payload['cover']='external'
        self.save(row,payload,'draft',row['revision']+1)
        return self.draft(id)

    def select_embedded(self,id,body):
        import mutagen
        from base64 import b64encode
        from hashlib import sha256
        from .library import embedded_covers
        from .management import normalize
        row=self.check(id,body.revision)
        audio=next((x for x in row['payload']['files'] if x['path']==body.path and x['role']=='audio' and x['selected']),None)
        if row['state']!='draft' or not body.confirm or not audio:raise HTTPException(409,'Vyberte zvukový soubor a potvrďte obal.')
        self.current(row)
        pic=next(embedded_covers(mutagen.File(safe_path(self.root,body.path,file=True))),None)
        if not pic:raise HTTPException(404,'Soubor nemá podporovaný vložený obal.')
        image=pic[0]
        def record(image):
            return dict(source='@embedded-cover',dest='cover.jpg',role='artwork',changes={},generated=True,
                size=len(image),mtime_ns=0,sha256=sha256(image).hexdigest(),image=b64encode(image).decode('ascii'),
                audio_source=body.path,credit=dict(source=body.path,license='Vložený obal uživatele'))
        entry=record(image)
        # Preserve already valid JPEG bytes. Only convert when canonical cover.jpg requires it.
        try:generated_cover(entry)
        except (OSError,ValueError):
            entry=record(normalize(b64encode(image)));generated_cover(entry)
        data=row['payload'];data['embedded_cover']=entry;data['cover']='embedded_export'
        self.save(row,data,'draft',row['revision']+1)
        return self.draft(id)

    def image(self,id,path):
        """Read only a member of the draft; render a bounded thumbnail in memory."""
        import io
        from PIL import Image,ImageOps
        row=self.draft(id)
        if path=='@external-cover' and row['payload'].get('external_cover'):
            return Response(generated_cover(row['payload']['external_cover']),media_type='image/jpeg',headers={'Cache-Control':'no-store'})
        if path=='@embedded-cover' and row['payload'].get('embedded_cover'):
            return Response(generated_cover(row['payload']['embedded_cover']),media_type='image/jpeg',headers={'Cache-Control':'no-store'})
        item=next((x for x in row['payload']['files'] if x['path']==path),None)
        if not item or item['role'] not in ('artwork','audio'):raise HTTPException(404,'Obrázek není součástí návrhu.')
        source=safe_path(self.root,path,file=True)
        if stat_info(source)!={k:item[k] for k in ('size','mtime_ns')}:raise HTTPException(409,'Vstup se změnil.')
        if item['role']=='audio':
            if not item.get('technical',{}).get('embedded'):raise HTTPException(404,'Bez vloženého obalu.')
            import mutagen
            from .library import embedded_covers
            pic=next(embedded_covers(mutagen.File(source)),None)
            if not pic:raise HTTPException(404,'Bez vloženého obalu.')
            data=io.BytesIO(pic[0])
        else:
            if source.suffix.lower()=='.pdf' or item['size']>32*1024*1024:raise HTTPException(422,'Náhled není dostupný.')
            data=source
        with Image.open(data,formats=['JPEG','PNG','WEBP','TIFF','BMP']) as image:
            if image.width*image.height>40_000_000:raise ValueError('Image too large')
            image=ImageOps.exif_transpose(image)
            image.thumbnail((360,360))
            out=io.BytesIO();image.convert('RGB').save(out,'JPEG',quality=84)
        return Response(out.getvalue(),media_type='image/jpeg',headers={'Cache-Control':'no-store'})

    def candidates(self,album,artist,files,links=()):
        rows=self.store.all("""SELECT r.id,r.folder,a.title,a.artist,count(t.id) tracks,
           min(t.bits) bits,max(t.sample_rate) sample_rate,min(t.dr) dr
           FROM releases r JOIN albums a ON r.album_id=a.id JOIN catalog x ON x.release_id=r.id
           JOIN tracks t ON t.id=x.track_id GROUP BY r.id""")
        def key(x):
            return ''.join(ch for ch in unicodedata.normalize('NFD',x.casefold()) if not unicodedata.combining(ch)).strip()
        names=lambda a:{key(a),key(' '.join(reversed(a.split())))}
        result=[]
        for r in rows:
            if key(r['title'])==key(album) and names(r['artist'])&names(artist):
                r['reason']='Shoda názvu a interpreta';result.append(r)
        for link in links:
            for r in self.store.all('''SELECT r.id,r.folder,a.title,a.artist FROM external_links l
                JOIN releases r ON r.id=l.entity JOIN albums a ON a.id=r.album_id
                WHERE l.kind='release' AND l.provider=? AND l.external_id=? AND l.state IN ('manual','automatic')''',
                (link['provider'],link['external_id'])):
                existing=next((x for x in result if x['id']==r['id']),None)
                if existing:existing['reason']+=' · '+link['provider']+' ID'
                else:
                    r['reason']='Shoda ID vydání '+link['provider']
                    result.insert(0,r)
        for f in files:
            digest=f.get('analysis',{}).get('payload')
            if not digest:continue
            for r in self.store.all("""SELECT r.id,r.folder,a.title,a.artist,t.title track,t.disc,t.track position,t.dr
                FROM sources s JOIN tracks t ON s.track_id=t.id JOIN catalog x ON x.track_id=t.id
                JOIN releases r ON x.release_id=r.id JOIN albums a ON r.album_id=a.id WHERE s.digest=?""",(digest,)):
                if not any(x['id']==r['id'] for x in result):
                    r['reason']='Shodný audio payload';result.append(r)
        for candidate in result[:20]:
            previous=self.store.all("""SELECT t.id,t.title,t.artist,t.disc,t.track,t.duration,t.sample_rate,t.bits,t.channels,t.dr,t.size,
                s.digest,(SELECT count(*) FROM queue_entries q WHERE q.track_id=t.id) queued,
                (SELECT count(*) FROM playlist_items p WHERE p.track_id=t.id) playlists,
                (SELECT count(*) FROM history h WHERE h.track_id=t.id) history,
                EXISTS(SELECT 1 FROM preferences p WHERE p.track_id=t.id) rated
                FROM tracks t JOIN catalog x ON t.id=x.track_id LEFT JOIN sources s ON t.id=s.track_id
                WHERE x.release_id=? ORDER BY t.disc,t.track,t.id LIMIT 500""",(candidate['id'],))
            comparison=[]
            for old in previous:
                options=[f for f in files if number(f.get('effective',{}).get('discnumber',''))==old['disc']
                    and number(f.get('effective',{}).get('tracknumber',''))==old['track']]
                f=options[0] if len(options)==1 else None
                compare=dict(old=old,new=None,match='unresolved')
                if f:
                    tech=f.get('technical',{});tags=f.get('effective',{})
                    identical=bool(old['digest'] and old['digest']==f.get('analysis',{}).get('payload'))
                    compare.update(new=dict(path=f['path'],title=tags.get('title'),artist=tags.get('artist'),
                        duration=tech.get('duration'),sample_rate=tech.get('sample_rate'),bits=tech.get('bits'),
                        channels=tech.get('channels'),dr=tech.get('dr'),size=f['size']),
                        match='payload' if identical else 'position_only')
                comparison.append(compare)
            candidate['comparison']=comparison
            matches=[x['new']['path'] for x in comparison if x['match']=='payload']
            if len(matches)==len(files)==len(previous)==len(set(matches)) and len(previous)<500:
                candidate['advice']='Všechny pozice mají shodný audio otisk. Zvažte pouze doplnění materiálů.'
            elif len(previous)!=len(files) or len(previous)>=500 or any(x['new'] is None for x in comparison):
                candidate['advice']='Neúplné párování skladeb. Zkontrolujte edici a počet disků.'
            else:
                candidate['advice']='Pozice samy nepotvrzují stejný mastering. Porovnejte vydání před zachováním obou.'
        return result[:20]

    def preview(self,id,body):
        row=self.check(id,body.revision)
        if row['state']!='draft':raise HTTPException(409,'Návrh není připraven.')
        self.current(row)
        data=row['payload'];files=[f for f in data['files'] if f['selected']];audio=[f for f in files if f['role']=='audio']
        blockers=[];warnings=[];planned=[];target='';candidates=[]
        revision=self.store.one("SELECT revision FROM overview_sections WHERE name='catalog'")['revision']
        materials=body.action=='materials'
        parent_id=None
        try:
            if not audio:raise ValueError('Vyberte zvukové soubory.')
            fields=[f.get('effective',{}) for f in audio]
            first=fields[0];artist=first.get('albumartist') or first.get('artist','');album=first.get('album','')
            if not artist or not album:raise ValueError('Doplňte interpreta alba a album.')
            candidates=self.candidates(album,artist,audio,data.get("links",[]))
            if materials:
                candidate=next((x for x in candidates if x['id']==body.release_id),None)
                if not candidate:raise ValueError('Vyberte odpovídající vydání.')
                parent=candidate['folder']
                if len(relparts(parent))<2 or reserved_path(parent) or parent.endswith('/_Singles'):
                    raise ValueError('Neplatné umístění vydání.')
                album_dir=safe_path(self.root,parent)
                st=album_dir.lstat()
                if not album_dir.is_dir():raise ValueError('Vydání není dostupné.')
                parent_id=[st.st_dev,st.st_ino]
                target=parent+'/Artwork'
                if safe_path(self.root,target,missing=True).exists():blockers.append('Artwork již existuje.')
                for f in files:
                    if f['role']!='artwork':continue
                    digest=f.get('analysis',{}).get('sha256')
                    if not digest:blockers.append('Ověřte materiály.')
                    planned.append(dict(source=f['path'],dest=component(PurePosixPath(f['path']).name),
                        size=f['size'],mtime_ns=f['mtime_ns'],sha256=digest,role='artwork',changes={}))
                if not planned:blockers.append('Vyberte obrázky nebo PDF.')
                warnings.append('Pouze nová složka Artwork. Audio, hlavní obal a metadata vydání zůstanou beze změny.')
            else:
                if any(not t.get('albumartist') or t.get('albumartist')!=artist or t.get('album')!=album or not t.get('title') or not t.get('artist') for t in fields):
                    raise ValueError('Doplňte povinná metadata a sjednoťte album / interpreta alba.')
                discs=[number(t.get('discnumber', '')) for t in fields];tracks=[number(t.get('tracknumber','')) for t in fields]
                if not all(discs) or not all(tracks) or len(set(zip(discs,tracks)))!=len(tracks):raise ValueError('Chybějící nebo kolidující čísla skladeb/disků.')
                original=year(first.get('originaldate','')) or year(first.get('date',''))
                if not original:warnings.append('Chybí původní rok; v názvu se nepoužije.')
                if not data.get('links'):warnings.append('Chybí potvrzená externí identita.')
                if len(files)<len(data['files']):warnings.append('Nezvolené soubory zůstanou ve vstupní složce.')
                if any(sorted(n for n,di in zip(tracks,discs) if di==d)!=list(range(1,1+discs.count(d))) for d in set(discs)):
                    warnings.append('Číslování skladeb není souvislé. Zkontrolujte úplnost.')
                for item in files:
                    report=item.get('analysis',{}).get('report',{})
                    if report.get('status')=='reported_only':
                        if len(report['tracks'])!=len(audio):warnings.append('Počet skladeb v DR reportu se liší od výběru.')
                        if any(str(f.get('technical',{}).get('album_dr') or '').upper().removeprefix('DR').lstrip('0') not in ('',str(report['album'])) for f in audio):
                            warnings.append('Album DR v reportu se liší od tagů.')
                if any(not t.get('genre') for t in fields):warnings.append('Chybí žánr.')
                formats={'DSD' if Path(f['path']).suffix.lower()!='.flac' else 'Hi-Res' if ((f.get('technical',{}).get('bits') or 0)>16 or (f.get('technical',{}).get('sample_rate') or 0)>44100) else 'FLAC' for f in audio}
                if len(formats)!=1:raise ValueError('Smíšené formáty vyžadují rozdělení.')
                fmt=next(iter(formats))
                if fmt=='Hi-Res':warnings.append('Hi-Res popisuje parametry souboru. Původ masteringu není ověřen.')
                parent={'compilation':'VariousArtists','soundtrack':'OST'}.get(data['kind'],component(artist))
                folder=component(artist+' - '+album+(' ('+original+')' if original else '')+' ['+fmt+']'+(' '+first['edition'] if first.get('edition') else ''))
                if data['kind']=='singles':folder='_Singles'
                target=parent+'/'+folder
                if safe_path(self.root,target,missing=True).exists():blockers.append('Cílový adresář již existuje.')
                # Imported tracks are written only after verified PCM checks; keep DSD blocked.
                for f,t,d,n in zip(audio,fields,discs,tracks):
                    analysis=f.get('analysis',{})
                    if analysis.get('integrity') not in ('verified','encoded_only') or Path(f['path']).suffix.lower()!='.flac':
                        blockers.append('Chybí ověřená integrita nebo bezpečný zapisovač: '+PurePosixPath(f['path']).name)
                    elif analysis.get('integrity')=='encoded_only':
                        warnings.append('Pouze kontrola zakódovaných rámců, bez ověření dekódovatelnosti: '+PurePosixPath(f['path']).name)
                    digits=3 if max(x for x,di in zip(tracks,discs) if di==d)>99 else 2
                    dest=(f'CD{d}/' if max(discs)>1 and data['kind']!='singles' else '')+component(str(n).zfill(digits)+' - '+t['artist']+' - '+t['title'])+Path(f['path']).suffix.lower()
                    effective=dict(t,tracknumber=str(n),discnumber=str(d),disctotal=str(max(discs)))
                    if data['kind']!='singles':effective['tracktotal']=str(sum(di==d for di in discs))
                    changes={k:v for k,v in effective.items() if v!=f.get('original',{}).get(k,'')}
                    planned.append(dict(source=f['path'],dest=dest,size=f['size'],mtime_ns=f['mtime_ns'],
                        sha256=analysis.get('sha256',''),analysis=analysis,changes=changes,role='audio',recording_id=f.get('recording_id'),provenance=f.get('provenance',{})))
                cover=None
                for f in files:
                    if f['role']=='audio':continue
                    if data['kind']=='singles':warnings.append('Doprovodný soubor Singles nebude importován.');continue
                    name=f.get('artwork_name') or PurePosixPath(f['path']).name;ext=Path(name).suffix.lower()
                    if f['role']=='artwork':
                        if cover is None and ext in ('.jpg','.jpeg','.png') and (data.get('cover')==f['path'] or
                                not data.get('cover') and Path(name).stem.casefold() in ('cover','folder','front')):
                            from PIL import Image
                            try:
                                with Image.open(safe_path(self.root,f['path'],file=True),formats=['JPEG']) as image:
                                    if image.width*image.height>40_000_000:raise ValueError('Obal je příliš velký.')
                                    image.verify()
                            except (OSError,ValueError):
                                blockers.append('Hlavní obal nelze ověřit.')
                            dest='cover.jpg';cover=f
                        else:dest='Artwork/'+component(name)
                    elif ext=='.lrc':
                        # Map sidecar only when original stem matches exactly one selected audio.
                        matches=[r for r in planned if Path(r['source']).stem==Path(name).stem]
                        if len(matches)!=1:warnings.append('LRC bez jednoznačné skladby zůstane na vstupu.');continue
                        dest=str(PurePosixPath(matches[0]['dest']).with_suffix('.lrc'))
                    else:dest=component(name)
                    selected=f.get('analysis',{})
                    if not selected.get('sha256'):blockers.append('Doprovodný soubor nebyl ověřen: '+name)
                    planned.append(dict(source=f['path'],dest=dest,size=f['size'],mtime_ns=f['mtime_ns'],
                        sha256=selected.get('sha256',''),changes={},role=f['role']))
                if data.get('cover')=='external' and data['kind']!='singles':
                    material=data.get('external_cover')
                    valid=material and any(x['provider']=='MusicBrainz' and x['external_id']==material.get('mbid') for x in data.get('links',[]))
                    if not valid:blockers.append('Externí obal neodpovídá potvrzenému vydání.')
                    else:
                        generated_cover(material);planned.append(material);cover=material
                if data.get('cover')=='embedded_export' and data['kind']!='singles':
                    material=data.get('embedded_cover')
                    if not material or material.get('audio_source') not in {f['path'] for f in audio}:blockers.append('Vyberte zdroj vloženého obalu.')
                    else:
                        generated_cover(material);planned.append(material);cover=material
                if data.get('cover') not in ('',None,'embedded','external','embedded_export') and not cover:blockers.append('Vybraný hlavní obal není zahrnut.')
                if not cover and not any(f.get('technical',{}).get('embedded') for f in audio):warnings.append('Chybí hlavní obal.')
            if len(planned)>MAX_FILES:blockers.append('Příliš mnoho souborů v plánu.')
            if len({canon(r['dest']) for r in planned})!=len(planned):blockers.append('Kolize názvů souborů.')
            if candidates and not materials and not (body.action=='keep_both' and body.allow_duplicate):blockers.append('Existuje možné vydání nebo duplicita. Rozhodněte výslovně.')
            if body.action not in ('add','keep_both','materials'):blockers.append('Tato operace není bezpečnostně uvolněna.')
            if shutil.disk_usage(self.root).free < sum(f['size'] for f in planned)+1024*1024:blockers.append('Nedostatek volného místa.')
        except (ValueError,OSError) as exc:
            blockers.append(str(exc) if isinstance(exc,ValueError) else 'Zdroj nebo cíl není dostupný.')
        plan=dict(action='materials' if materials else 'add',release_id=body.release_id if materials else '',parent_id=parent_id,decision=body.action,target=target,files=planned,candidates=candidates,
                  catalog_revision=revision,preferred_cover=bool(data.get('cover') and data.get('cover')!='embedded' and not materials and any(r['dest'] in ('cover.jpg','cover.png') for r in planned)),
                  links=[] if materials else data.get('links',[]),
                  warnings=list(dict.fromkeys(warnings)),blockers=list(dict.fromkeys(blockers)),
                  excluded=[f['path'] for f in data['files'] if f['path'] not in {r['source'] for r in planned}])
        if not materials:
            summary=dr.album([f.get('analysis',{}) for f in audio])
            plan['dynamic_range']=summary
            # Track readings use the current measured method only. Album tags require
            # complete selected membership, contiguous positions and matching declared totals.
            by_source={f['path']:f for f in audio}
            complete=(data['kind']!='singles' and len(audio)==sum(f['role']=='audio' for f in data['files']))
            positions={}
            for item in audio:
                t=item.get('effective',{})
                d=number(t.get('discnumber',''));n=number(t.get('tracknumber',''))
                positions.setdefault(d,[]).append(n)
            complete=bool(complete and positions and sorted(positions)==list(range(1,max(positions)+1))
                and all(sorted(ns)==list(range(1,len(ns)+1)) for ns in positions.values())
                and all(number(f.get('effective',{}).get('disctotal',''))==len(positions)
                    and number(f.get('effective',{}).get('tracktotal',''))==len(positions[number(f.get('effective',{}).get('discnumber',''))]) for f in audio))
            for row in planned:
                if row['role']!='audio' or not row['source'].lower().endswith('.flac'):continue
                item=by_source[row['source']]
                tech=item.get('technical',{})
                reading=item.get('analysis',{}).get('dynamic_range',{})
                if reading.get('method')==dr.METHOD and reading.get('value') is not None and not tech.get('dr'):
                    row['changes']['DYNAMIC RANGE']=str(reading['value'])
                if complete and summary['value'] is not None and not tech.get('album_dr'):
                    row['changes']['ALBUM DYNAMIC RANGE']=str(summary['value'])
            for item in audio:
                reading=item.get('analysis',{}).get('dynamic_range',{})
                if reading and reading.get('method')!=dr.METHOD:
                    note='Starší metoda DR. Pro aktuální výpočet znovu ověřte soubory.'
                    if note not in plan['warnings']:plan['warnings'].append(note)
                    continue
                actual=reading.get('value')
                if actual is None and not item.get('technical',{}).get('dr'):
                    plan['warnings'].append(f"{PurePosixPath(item['path']).name} · DR nebylo možné určit.")
                tagged=dr.tag_number(item.get('technical',{}).get('dr'))
                if actual is not None and tagged is not None and actual!=tagged:
                    plan['warnings'].append(f"{PurePosixPath(item['path']).name} · DR tag {tagged}, odhad {actual}.")
            tagged_albums={dr.tag_number(f.get('technical',{}).get('album_dr')) for f in audio}
            if summary['value'] is not None and tagged_albums-{None,summary['value']}:
                plan['warnings'].append('Odhad DR výběru se liší od album DR v souborech.')
            for item in files:
                reported=item.get('analysis',{}).get('report',{})
                if (reported.get('status')=='reported_only' and summary['value'] is not None
                    and len(reported['tracks'])==len(audio) and reported['album']!=summary['value']):
                    plan['warnings'].append(f"DR report {reported['album']}, odhad výběru {summary['value']}. Ověřte shodu vydání.")
        digest=signature(plan)
        self.store.execute('INSERT OR REPLACE INTO import_plans VALUES(?,?,?,?)',(id,body.revision,digest,json.dumps(plan,ensure_ascii=False)))
        return dict(plan,hash=digest,revision=body.revision)

    def confirm(self,id,body):
        existing=self.store.one('SELECT * FROM import_jobs WHERE draft_id=? AND revision=?',(id,body.revision))
        if existing and existing['plan_hash']==body.hash and body.confirm:return existing
        row=self.check(id,body.revision)
        if not body.confirm or not self.online():raise HTTPException(409,'Vyžaduje se potvrzení a dostupný Worker.')
        if dr_catalog.status(self).get('state')=='running':raise HTTPException(409,'Před importem pozastavte dávku DR.')
        self.current(row)
        saved=self.store.one('SELECT * FROM import_plans WHERE draft_id=? AND revision=?',(id,body.revision))
        if not saved or saved['hash']!=body.hash:raise HTTPException(409,'Neaktuální náhled.')
        plan=json.loads(saved['payload'])
        if row['state']!='draft' or signature(plan)!=body.hash:raise HTTPException(409,'Neaktuální náhled.')
        if plan['blockers'] or not plan['target']:raise HTTPException(409,'Náhled obsahuje blokátory.')
        self.revalidate(plan)
        job=uid();epoch=uid()
        try:
            with self.store.connect() as c:
                c.execute('BEGIN IMMEDIATE')
                c.execute('INSERT INTO import_jobs VALUES(?,?,?,?,?,?,?,NULL)',(job,id,body.revision,body.hash,epoch,'staging',self.clock()))
                if c.execute("UPDATE import_drafts SET state='confirmed',updated=? WHERE id=? AND revision=? AND state='draft' AND EXISTS (SELECT 1 FROM import_plans WHERE draft_id=? AND revision=? AND hash=?)",
                             (self.clock(),id,body.revision,id,body.revision,body.hash)).rowcount!=1:
                    raise HTTPException(409,'Neaktuální náhled.')
                c.execute('INSERT INTO import_events VALUES(?,?,?,?)',(job,1,'staging',self.clock()))
        except sqlite3.IntegrityError:raise HTTPException(409,'Jiný import již probíhá.')
        return self.store.one('SELECT * FROM import_jobs WHERE id=?',(job,))

    def revalidate(self,plan):
        if self.store.one("SELECT revision FROM overview_sections WHERE name='catalog'")['revision']!=plan['catalog_revision']:
            raise HTTPException(409,'Katalog se změnil. Obnovte náhled.')
        if safe_path(self.root,plan['target'],missing=True).exists():raise HTTPException(409,'Cíl již existuje.')
        if self.store.one("SELECT 1 FROM tracks WHERE substr(path,1,?)=? LIMIT 1",
                          (len(plan['target'])+1,plan['target']+'/')):
            raise HTTPException(409,'Cíl je již v katalogu.')
        for row in plan['files']:
            if row.get('generated'):
                generated_cover(row);continue
            source=safe_path(self.root,row['source'],file=True)
            if stat_info(source)!={k:row[k] for k in ('size','mtime_ns')} or file_hash(source)!=row['sha256']:
                raise HTTPException(409,'Vstup se změnil.')

    def job_state(self,id,state,error=None):
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute('UPDATE import_jobs SET state=?,updated=?,error=? WHERE id=?',(state,self.clock(),error,id))
            c.execute('INSERT INTO import_events SELECT ?,coalesce(max(seq),0)+1,?,? FROM import_events WHERE job_id=?',
                      (id,state,self.clock(),id))
            if state=='failed':
                c.execute("UPDATE import_drafts SET state='draft',revision=revision+1,updated=? WHERE id=(SELECT draft_id FROM import_jobs WHERE id=?) AND state='confirmed'",(self.clock(),id))

    def envelope(self,job,plan,action):
        return dict(version=1,id=job['id'],epoch=job['epoch'],hash=job['plan_hash'],action=action,plan=plan)

    def reserve(self,job,plan):
        self.revalidate(plan)
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute("SELECT 1 FROM jobs WHERE state IN ('running','cancelling')").fetchone():return False
            if c.execute("SELECT revision FROM overview_sections WHERE name='catalog'").fetchone()[0]!=plan['catalog_revision']:
                raise HTTPException(409,'Katalog se změnil.')
            if c.execute("SELECT 1 FROM tracks WHERE substr(path,1,?)=?",(len(plan['target'])+1,plan['target']+'/')).fetchone():
                raise HTTPException(409,'Cíl se změnil.')
            c.execute('INSERT INTO import_reservations VALUES(?,?)',(plan['target'],job['id']))
            c.execute("UPDATE import_jobs SET state='publishing',updated=? WHERE id=?",(self.clock(),job['id']))
            c.execute('INSERT INTO import_events SELECT ?,coalesce(max(seq),0)+1,?,? FROM import_events WHERE job_id=?',
                      (job['id'],'publishing',self.clock(),job['id']))
        return True

    def commit(self,job,plan,result):
        if result.get('target')!=plan['target']:raise ValueError('Invalid target receipt')
        st=safe_path(self.root,plan['target']).lstat()
        if result.get('directory_id')!=[st.st_dev,st.st_ino]:raise ValueError('Published directory changed')
        published={f['dest']:f for f in result['files']}
        if set(published)!={f['dest'] for f in plan['files']}:raise ValueError('Incomplete published tree')
        tree=enumerate_files(self.root,plan['target'])
        if {f['path'] for f in tree}!={plan['target']+'/'+r['dest'] for r in plan['files']}:raise ValueError('Unexpected published files')
        entries=[]
        cover=next((plan['target']+'/'+r['dest'] for r in plan['files'] if r['dest'] in ('cover.jpg','cover.png')),None)
        for row in plan['files']:
            rel=plan['target']+'/'+row['dest'];file=safe_path(self.root,rel,file=True)
            evidence=published[row['dest']]
            if file_hash(file)!=evidence['sha256']:raise ValueError('Published hash mismatch')
            if row['role']!='audio':continue
            if any(evidence['analysis'].get(k)!=row['analysis'].get(k) for k in ('integrity','pcm_sha256','payload','rate','channels','bits','samples','md5')):
                raise ValueError('Audio receipt mismatch')
            value=read_tags(file,rel)
            value.update(id=uid(),path=rel,digest=evidence['analysis']['payload'],artwork=cover,scanning=True,**stat_info(file))
            value['import_origin']=row.get('provenance',{})
            value['recording_id']=row.get('recording_id')
            entries.append(value)
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute('SELECT 1 FROM import_receipts WHERE job_id=?',(job['id'],)).fetchone():return
            if c.execute("SELECT revision FROM overview_sections WHERE name='catalog'").fetchone()[0]!=plan['catalog_revision']:
                raise ValueError('Catalogue changed after reservation')
            if not c.execute('SELECT 1 FROM import_reservations WHERE job_id=? AND path=?',(job['id'],plan['target'])).fetchone():
                raise ValueError('Missing reservation')
            for t in entries:
                c.execute("INSERT INTO tracks("+','.join(FIELDS)+") VALUES ("+','.join('?' for _ in FIELDS)+")",tuple(t.get(k) for k in FIELDS))
                c.execute('INSERT INTO sources VALUES(?,?)',(t['id'],t['digest']))
                c.execute('INSERT INTO media_info VALUES(?,?,?)',(t['id'],t.get('discs',0),int(t.get('embedded',False))))
                project(c,t)
                if t.get('recording_id'):
                    c.execute("INSERT OR IGNORE INTO external_links VALUES('track',?,'MusicBrainz',?,'manual',?)",
                              (t['id'],t['recording_id'],self.clock()))
                for field,origin in t.get('import_origin',{}).items():
                    c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',
                              (f'provenance:track:{t["id"]}:und:{field}',json.dumps(origin)))
            if plan['action']=='materials':
                release=c.execute('SELECT folder FROM releases WHERE id=?',(plan['release_id'],)).fetchone()
                if not release or release[0]+'/Artwork'!=plan['target'] or entries:
                    raise ValueError('Release changed')
            else:
                releases={c.execute('SELECT release_id FROM catalog WHERE track_id=?',(t['id'],)).fetchone()[0] for t in entries}
                if len(releases)!=1:raise ValueError('Imported release identity is ambiguous')
                release=next(iter(releases))
                for link in plan.get('links',[]):
                    if c.execute("SELECT 1 FROM external_links WHERE kind='release' AND entity=? AND provider=? AND external_id<>? AND state IN ('manual','automatic')",
                                 (release,link['provider'],link['external_id'])).fetchone():
                        raise ValueError('Confirmed external identity conflict')
                    c.execute("INSERT OR IGNORE INTO external_links VALUES('release',?,?,?,'manual',?)",
                              (release,link['provider'],link['external_id'],self.clock()))
            if cover and plan.get('preferred_cover'):
                c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',('import-cover:'+release,cover))
            for material in plan['files']:
                if material.get('source')=='@external-cover':
                    c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',('cover:'+release+':credit',json.dumps(material['credit'])))
            c.execute('INSERT INTO import_receipts VALUES(?,?,?,?)',(job['id'],job['plan_hash'],json.dumps(result),self.clock()))
            c.execute("UPDATE import_jobs SET state='completed',error=NULL,updated=? WHERE id=?",(self.clock(),job['id']))
            c.execute("UPDATE import_drafts SET state='completed',updated=? WHERE id=?",(self.clock(),job['draft_id']))
            c.execute('DELETE FROM import_reservations WHERE job_id=?',(job['id'],))
            c.execute('INSERT INTO import_events SELECT ?,coalesce(max(seq),0)+1,?,? FROM import_events WHERE job_id=?',
                      (job['id'],'completed',self.clock(),job['id']))

    def job_detail(self,id):
        job=self.store.one('SELECT * FROM import_jobs WHERE id=?',(id,))
        if not job:raise HTTPException(404,'Úloha neexistuje.')
        events=self.store.all('SELECT phase,at FROM import_events WHERE job_id=? ORDER BY seq',(id,))
        saved=self.store.one('SELECT payload FROM import_plans WHERE draft_id=? AND revision=?',(job['draft_id'],job['revision']))
        if not saved:return dict(job,events=events)
        plan=json.loads(saved['payload'])
        value=dict(job,events=events,target=plan['target'],total=len(plan['files']),excluded=len(plan['excluded']))
        if self.results and job['state']=='staging':
            try:
                progress=read_json(self.results/(id+'.progress.json'))
                if all(progress.get(k)==job[v] for k,v in (('id','id'),('epoch','epoch'),('hash','plan_hash'))):
                    value['progress']=progress
            except (OSError,ValueError,TypeError):pass
        committed=self.store.one('SELECT published,committed FROM import_receipts WHERE job_id=?',(id,))
        if committed:
            value['cover_credit']=next((r['credit'] for r in plan['files'] if r.get('generated')),None)
            receipt=json.loads(committed['published'])
            value['stage_seconds']=receipt.get('stage_seconds')
            value['elapsed']=max(0,committed['committed']-events[0]['at']) if events else None
            value['release_id']=plan['release_id'] if plan['action']=='materials' else None
            if not value['release_id']:
                row=self.store.one('SELECT id FROM releases WHERE folder=?',(plan['target'],))
                value['release_id']=row['id'] if row else None
            req=self.envelope(job,plan,'cleanup')
            if self.requests and self.results and (self.requests/(id+'.cleanup.json')).is_file():
                reply=self.result(req)
                value['cleanup']=dict(state='pending') if reply is None else dict(state='completed' if reply.get('ok') else 'failed',files=reply.get('files',[]))
            else:value['cleanup']=dict(state='retained')
        return value

    def cleanup(self,id,body):
        job=self.store.one('SELECT * FROM import_jobs WHERE id=?',(id,))
        if (not job or job['state']!='completed' or job['revision']!=body.revision
                or job['plan_hash']!=body.hash or not body.confirm):
            raise HTTPException(409,'Odstranění vyžaduje dokončený import, aktuální potvrzení a Worker.')
        if self.requests and self.results and (self.requests/(id+'.cleanup.json')).is_file():return self.job_detail(id)
        if not self.online():raise HTTPException(409,'Worker není dostupný.')
        receipt=self.store.one('SELECT plan_hash FROM import_receipts WHERE job_id=?',(id,))
        saved=self.store.one('SELECT payload FROM import_plans WHERE draft_id=? AND revision=?',(job['draft_id'],job['revision']))
        if not receipt or receipt['plan_hash']!=body.hash or not saved:raise HTTPException(409,'Chybí doklad úspěšné indexace.')
        plan=json.loads(saved['payload'])
        if signature(plan)!=body.hash:raise HTTPException(409,'Neplatný plán importu.')
        # Check that every imported audio file is still indexed and present.
        for r in plan['files']:
            if r['role']=='audio' and not self.store.one('SELECT id FROM tracks WHERE path=?',(plan['target']+'/'+r['dest'],)):
                raise HTTPException(409,'Importované audio již není v katalogu.')
        self.send(self.envelope(job,plan,'cleanup'))
        return self.job_detail(id)

    def diagnostics(self):
        def access(path,mode):
            return bool(path and path.is_dir() and not path.is_symlink() and os.access(path,mode))
        beat={}
        if self.results:
            try:beat=read_json(self.results/'heartbeat.json')
            except (OSError,ValueError,TypeError):pass
        return dict(configured=self.configured,online=self.online(),replacement=False,
            incoming_readable=access(self.root/'_nove',os.R_OK|os.X_OK),
            requests_writable=access(self.requests,os.W_OK|os.X_OK),
            results_readable=access(self.results,os.R_OK|os.X_OK),
            library_readable=access(self.root,os.R_OK|os.X_OK),
            worker_permissions=beat.get('permissions',{}))

    def tick(self):
        if not self.configured:return
        with self.lock:
            # Analysis writes advance the catalog revision held by a confirmed import.
            if not self.store.one("SELECT 1 FROM import_jobs WHERE state NOT IN ('completed','cancelled','failed','rolled_back')"):
                try:dr_catalog.tick(self)
                except (ValueError,OSError,sqlite3.Error):pass
                for d in self.store.all("SELECT * FROM import_drafts WHERE state='analyzing'"):
                    try:self.reconcile_analysis(decode(d))
                    except (ValueError,OSError,sqlite3.Error):continue
            for job in self.store.all("SELECT * FROM import_jobs WHERE state IN ('staging','waiting_safe','publishing','recovery_required','rolling_back')"):
                saved=self.store.one('SELECT payload FROM import_plans WHERE draft_id=? AND revision=?',(job['draft_id'],job['revision']))
                if not saved:continue
                plan=json.loads(saved['payload'])
                try:
                    if job['state']=='rolling_back':
                        req=self.envelope(job,plan,'rollback');self.send(req);r=self.result(req)
                        if r is None:continue
                        if not r.get('ok'):
                            self.job_state(job['id'],'recovery_required','rollback_unverified');continue
                        if safe_path(self.root,plan['target'],missing=True).exists():
                            raise ValueError('Rollback not verified')
                        with self.store.connect() as c:
                            c.execute('BEGIN IMMEDIATE')
                            c.execute("UPDATE import_jobs SET state='rolled_back',updated=?,error=NULL WHERE id=?",(self.clock(),job['id']))
                            c.execute("UPDATE import_drafts SET state='cancelled',updated=? WHERE id=?",(self.clock(),job['draft_id']))
                            c.execute('DELETE FROM import_reservations WHERE job_id=?',(job['id'],))
                        continue
                    if job['state']=='staging':
                        req=self.envelope(job,plan,'stage');self.send(req);r=self.result(req)
                        if r is None:continue
                        if not r.get('ok'):self.job_state(job['id'],'failed',r.get('error'));continue
                        self.job_state(job['id'],'waiting_safe');job['state']='waiting_safe'
                    if job['state']=='waiting_safe':
                        if not self.reserve(job,plan):continue
                        job['state']='publishing'
                    if job['state'] in ('publishing','recovery_required'):
                        if job.get('error')=='rollback_unverified':continue
                        req=self.envelope(job,plan,'publish');self.send(req);r=self.result(req)
                        if r is None:continue
                        if not r.get('ok'):
                            if job['state']!='recovery_required':self.job_state(job['id'],'recovery_required',r.get('error'))
                            continue
                        self.commit(job,plan,r)
                except Exception:
                    if job['state'] in ('publishing','recovery_required','rolling_back'):
                        if job['state']!='recovery_required':self.job_state(job['id'],'recovery_required','rollback_unverified' if job['state']=='rolling_back' else 'verification_failed')
                    elif job['state']=='waiting_safe':
                        self.job_state(job['id'],'failed','revalidation_failed')

    def cancel_job(self,id,body):
        job=self.store.one('SELECT * FROM import_jobs WHERE id=?',(id,))
        if not job or not body.confirm or job['plan_hash']!=body.hash or job['revision']!=body.revision or job['state'] not in ('staging','waiting_safe'):
            raise HTTPException(409,'Zrušení není bezpečné nebo potvrzení neplatí.')
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute("SELECT 1 FROM import_reservations WHERE job_id=?",(id,)).fetchone():
                raise HTTPException(409,'Publikace již začala.')
            c.execute("UPDATE import_jobs SET state='cancelled',updated=? WHERE id=?",(self.clock(),id))
            c.execute("UPDATE import_drafts SET state='cancelled',updated=? WHERE id=?",(self.clock(),job['draft_id']))
            c.execute('INSERT INTO import_events SELECT ?,coalesce(max(seq),0)+1,?,? FROM import_events WHERE job_id=?',
                      (id,'cancelled',self.clock(),id))
        return self.store.one('SELECT * FROM import_jobs WHERE id=?',(id,))

    def recover(self,id,body):
        job=self.store.one('SELECT * FROM import_jobs WHERE id=?',(id,))
        if not job or not body.confirm or job['plan_hash']!=body.hash or job['revision']!=body.revision or job['state']!='recovery_required':
            raise HTTPException(409,'Neplatný požadavek na obnovu.')
        plan=json.loads(self.store.one('SELECT payload FROM import_plans WHERE draft_id=? AND revision=?',(job['draft_id'],job['revision']))['payload'])
        if self.result(self.envelope(job,plan,'publish')) is None:
            raise HTTPException(409,'Publikace ještě nemá konečný výsledek.')
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute('SELECT 1 FROM import_receipts WHERE job_id=?',(id,)).fetchone():
                raise HTTPException(409,'Databázový commit již proběhl.')
            if c.execute("SELECT 1 FROM tracks WHERE substr(path,1,?)=? LIMIT 1",(len(plan['target'])+1,plan['target']+'/')).fetchone():
                raise HTTPException(409,'Cíl je již v katalogu.')
            if not c.execute('SELECT 1 FROM import_reservations WHERE job_id=?',(id,)).fetchone():
                raise HTTPException(409,'Chybí rezervace.')
            c.execute("UPDATE import_jobs SET state='rolling_back',updated=? WHERE id=?",(self.clock(),id))
        return self.store.one('SELECT * FROM import_jobs WHERE id=?',(id,))

    def pause(self,id,body):
        row=self.check(id,body.revision)
        if row['state']=='analyzing':
            self.save(row,row['payload'],'analysis_paused',row['revision']+1)
            return self.draft(id)
        if row['state']!='draft':raise HTTPException(409,'Pozastavit lze pouze rozpracovaný návrh před spuštěním úlohy.')
        self.save(row,row['payload'],'paused',row['revision']+1)
        return self.draft(id)

    def resume(self,id,body):
        row=self.check(id,body.revision)
        if row['state']=='analysis_paused':
            self.current(row)
            self.save(row,row['payload'],'analyzing',row['revision']+1)
            return self.draft(id)
        if row['state']!='paused':raise HTTPException(409,'Návrh není pozastaven.')
        self.current(row)
        self.save(row,row['payload'],'draft',row['revision']+1)
        return self.draft(id)

    def merge(self,id,body):
        left=self.check(id,body.revision)
        right=self.check(body.other,body.other_revision)
        if left['id']==right['id'] or any(r['state']!='draft' for r in (left,right)):
            raise HTTPException(409,'Sloučit lze dva různé rozpracované návrhy.')
        self.current(left);self.current(right)
        files=left['payload']['files']+right['payload']['files']
        if len(files)>MAX_FILES or len({f['path'] for f in files})!=len(files):raise HTTPException(409,'Skupiny se překrývají.')
        if left['payload'].get('links') or right['payload'].get('links'):
            raise HTTPException(409,'Nejprve vyřešte potvrzené externí identity.')
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute("UPDATE import_drafts SET payload=?,revision=revision+1,updated=? WHERE id=? AND revision=?",
                      (json.dumps(dict(left['payload'],files=files)),self.clock(),id,left['revision']))
            c.execute("UPDATE import_drafts SET state='cancelled',revision=revision+1,updated=? WHERE id=? AND revision=?",
                      (self.clock(),right['id'],right['revision']))
            c.execute('DELETE FROM import_plans WHERE draft_id IN (?,?) AND NOT EXISTS (SELECT 1 FROM import_jobs j WHERE j.draft_id=import_plans.draft_id AND j.revision=import_plans.revision)',(id,right['id']))
        return self.draft(id)

    def cancel(self,id,body):
        row=self.check(id,body.revision)
        self.save(row,row['payload'],'cancelled',row['revision']+1)
        return self.draft(id)

def router(ingest):
    api=APIRouter(prefix='/api/v1/import')
    def guarded(fn,*args):
        try:
            with ingest.lock:return fn(*args)
        except (OSError,ValueError):raise HTTPException(409,'Vstup, cíl nebo Worker nelze bezpečně ověřit.') from None
    @api.get('/dr')
    def dr_list(q:str='',offset:int=0):
        pattern='%'+q[:200]+'%'
        rows=ingest.store.all('''SELECT r.id,r.folder,a.title,a.artist FROM releases r JOIN albums a ON a.id=r.album_id
            WHERE (sort_text(a.title) LIKE sort_text(?) OR sort_text(a.artist) LIKE sort_text(?))
            AND EXISTS (SELECT 1 FROM catalog c WHERE c.release_id=r.id)
            ORDER BY sort_text(a.artist),sort_text(a.title),r.id LIMIT 31 OFFSET ?''',(pattern,pattern,max(0,offset)))
        return dict(items=rows[:30],more=len(rows)>30,job=dr_catalog.status(ingest),online=ingest.online())
    @api.get('/dr/{release}')
    def dr_results(release:str):return dr_catalog.results(ingest,release)
    @api.post('/dr/{release}/{action}')
    def dr_control(release:str,action:Literal['start','start_missing','pause','resume','cancel']):
        return guarded(dr_catalog.control,ingest,release,action)
    @api.get('/artists')
    def artists(q:str=''):
        query='%'+q[:200]+'%'
        return [r['artist'] for r in ingest.store.all('SELECT DISTINCT artist FROM albums WHERE sort_text(artist) LIKE sort_text(?) ORDER BY sort_text(artist) LIMIT 30',(query,))]
    @api.get('/status')
    def status():return ingest.diagnostics()
    @api.get('/drafts')
    def drafts():return ingest.list()
    @api.get('/drafts/{id}')
    def detail(id:str):return ingest.draft(id)
    @api.post('/discover')
    def discover():return guarded(ingest.discover)
    @api.patch('/drafts/{id}')
    def edit(id:str,body:Edit):return guarded(ingest.edit,id,body)
    @api.post('/drafts/{id}/lyrics')
    def lyrics(id:str,body:LyricsRequest):return JSONResponse(guarded(ingest.lyrics,id,body),headers={'Cache-Control':'no-store'})
    @api.post('/drafts/{id}/artwork/external')
    def external_cover(id:str,body:CoverChoice):return guarded(ingest.select_cover,id,body)
    @api.post('/drafts/{id}/artwork/embedded')
    def embedded_cover(id:str,body:CoverChoice):return guarded(ingest.select_embedded,id,body)
    @api.get('/drafts/{id}/artwork')
    def image(id:str,path:str):return guarded(ingest.image,id,path)
    @api.post('/drafts/{id}/group')
    def split(id:str,body:Group):return guarded(ingest.split,id,body)
    @api.post('/drafts/{id}/merge')
    def merge(id:str,body:Merge):return guarded(ingest.merge,id,body)
    @api.post('/drafts/{id}/pause')
    def pause(id:str,body:Revision):return guarded(ingest.pause,id,body)
    @api.post('/drafts/{id}/resume')
    def resume(id:str,body:Revision):return guarded(ingest.resume,id,body)
    @api.post('/drafts/{id}/analyze')
    def analyze(id:str,body:Analyze):return guarded(ingest.analyze,id,body)
    @api.post('/drafts/{id}/external')
    def external(id:str,body:ProviderSearch):
        return JSONResponse(guarded(ingest.provider_search,id,body),headers={'Cache-Control':'no-store'})
    @api.post('/drafts/{id}/external/detail')
    def external_detail(id:str,body:ProviderDetail):
        return JSONResponse(guarded(ingest.provider_detail,id,body),headers={'Cache-Control':'no-store'})
    @api.post('/drafts/{id}/external/select')
    def select(id:str,body:ProviderSelect):return guarded(ingest.provider_select,id,body)
    @api.post('/drafts/{id}/preview')
    def preview(id:str,body:Preview):return guarded(ingest.preview,id,body)
    @api.post('/drafts/{id}/confirm',status_code=202)
    def confirm(id:str,body:Confirm):return guarded(ingest.confirm,id,body)
    @api.post('/drafts/{id}/cancel')
    def cancel(id:str,body:Revision):return guarded(ingest.cancel,id,body)
    @api.get('/jobs')
    def jobs():return ingest.store.all('SELECT * FROM import_jobs ORDER BY updated DESC LIMIT 100')
    @api.post('/jobs/{id}/cancel')
    def cancel_job(id:str,body:Confirm):return guarded(ingest.cancel_job,id,body)
    @api.post('/jobs/{id}/recovery')
    def recover(id:str,body:Confirm):return guarded(ingest.recover,id,body)
    @api.post('/jobs/{id}/cleanup')
    def cleanup(id:str,body:Confirm):return guarded(ingest.cleanup,id,body)
    @api.get('/jobs/{id}')
    def job(id:str):return guarded(ingest.job_detail,id)
    return api
