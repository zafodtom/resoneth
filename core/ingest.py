"""Persistent import proposals and Core-owned publication receipt.
First write-capable path is additive only. Replacement is fail-closed.
"""
import json
from concurrent.futures import Future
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
from . import dr, dr_catalog, artist_match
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
                credits={k:tags.get('musicbrainz_'+k+'id','') for k in ('artist','albumartist','composer','lyricist','conductor','producer','orchestra','soloist')},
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

class ArtistChoice(BaseModel):
    id:str=Field(max_length=100)
    alias:bool=False

class Edit(Revision):
    people:dict[str,ArtistChoice]|None=Field(default=None,max_length=2000)
    files:dict[str,dict]=Field(max_length=MAX_FILES)
    kind:Literal['album','compilation','soundtrack','various','singles']='album'
    cover:str|None=None
    embedded:Literal['keep','missing','replace','remove']='keep'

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
    linked:bool=False
    artist:str=Field(default='',max_length=300)
    album:str=Field(default='',max_length=300)
    year:str=Field(default='',pattern=r'^(?:[0-9]{4})?$')

    provider:Literal['MusicBrainz','Discogs','iTunes','TheAudioDB']

class ProviderDetail(Revision):
    draft_values:dict[str,dict[str,str]]=Field(default_factory=dict,max_length=2000)
    token:str=Field(max_length=64)
    external_id:str=Field(max_length=80)

class TrackChoice(BaseModel):
    model_config=ConfigDict(extra='forbid')
    index:int=Field(ge=0,lt=500)
    fields:list[Literal['title','artist','tracknumber','discnumber','composer','lyricist','conductor','orchestra','soloist','producer','isrc']]=Field(default_factory=list,max_length=11)
    confirm_id:bool=False

class ProviderSelect(ProviderDetail):
    # Fine-grained choices are validated against the server preview.
    per_file:dict[str,list[str]]=Field(default_factory=dict,max_length=MAX_FILES)
    manual:dict[str,dict[str,str]]=Field(default_factory=dict,max_length=MAX_FILES)
    replace_link:bool=False
    fields:list[Literal["album","albumartist","date","label","catalognumber","genre"]]=Field(default_factory=list,max_length=6)
    replace_manual:bool=False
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

class ProfileQuery(Revision):
    kind:Literal['artist','album','track']
    path:str=Field(max_length=1600)
    query:str=Field(default='',max_length=300)
    qid:str=Field(default='',pattern=r'^(?:Q[1-9][0-9]{0,16})?$')
    token:str=Field(default='',max_length=80)
    fields:list[str]=Field(default_factory=list,max_length=12)
    confirm:bool=False
    clear:bool=False

def portrait_options(payload):
    """Anchor a credit to the same file, role and position used by catalog.roles."""
    options={}
    for f in payload['files']:
        if f['role']!='audio' or not f.get('selected'):continue
        for role in ('artist','albumartist','composer'):
            if role=='composer' and payload.get('kind')!='soundtrack':continue
            ids=f.get('credits',{}).get(role,'').split(';')
            for pos,name in enumerate((f.get('effective',{}).get(role) or '').split(';')):
                name=name.strip()
                if not name or name.casefold() in ('various artists','various','va'):continue
                external=ids[pos].strip().lower() if pos<len(ids) else ''
                key=('id',external) if external else ('name',name)
                options.setdefault(key,dict(path=f['path'],role='album_artist' if role=='albumartist' else role,
                    position=pos,name=name,external=external))
    return list(options.values())


def profile_subject(kind,tags):
    if kind=='artist':return [tags.get('artist','')]
    if kind=='album':return [tags.get('albumartist',''),tags.get('album','')]
    return [tags.get('artist',''),tags.get('title','')]

def publish_profiles(c,entries,links):
    """Fill explicitly selected facts on newly created subjects only, in the catalog transaction."""
    imported={t['id'] for t in entries}
    skipped=[]
    for link in links:
        t=next((x for x in entries if x['import_source']==link['path']),None)
        kind=link['kind']
        if not t:continue
        column={'artist':'artist_id','album':'album_id','track':'track_id'}[kind]
        identity=c.execute(f'SELECT {column} FROM identities WHERE track_id=?',(t['id'],)).fetchone()
        entity=identity[0] if identity else None
        if (not entity or any(r[0] not in imported for r in c.execute(f'SELECT track_id FROM identities WHERE {column}=?',(entity,)))
                or c.execute('SELECT 1 FROM articles WHERE kind=? AND entity=?',(kind,entity)).fetchone()
                or c.execute('SELECT 1 FROM suppressed_fields WHERE kind=? AND entity=?',(kind,entity)).fetchone()
                or c.execute("SELECT 1 FROM external_links WHERE kind=? AND provider='Wikidata' AND (entity=? OR external_id=?)",(kind,entity,link['qid'])).fetchone()):
            skipped.append(link['qid'])
            continue
        c.execute("INSERT INTO external_links VALUES(?,?,'Wikidata',?,'manual',?)",(kind,entity,link['qid'],time.time()))
        languages={}
        for field,fact in link['values'].items():
            lang=fact['language']
            article=languages.setdefault(lang,{})
            article[field]=fact['value']
            if fact['source']=='Wikipedia':article['wiki']=fact['url']
            meta={k:v for k,v in fact.items() if k!='value'}
            meta.update(external_id=link['qid'],provider='Wikidata',fetched=link['fetched'],origin='external')
            c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(f'provenance:{kind}:{entity}:{lang}:{field}',json.dumps(meta)))
        for lang,facts in languages.items():
            c.execute("INSERT INTO articles VALUES(?,?,'selected',?,?,?)",(kind,entity,lang,time.time(),json.dumps(facts)))
    return skipped

class Discard(Revision):
    hash:str=Field(default='',max_length=64)
    confirm:bool=False

class SourceAction(BaseModel):
    model_config=ConfigDict(extra='forbid')
    folder:str=Field(max_length=1600)
    mode:Literal['standard','force','folder','keep','inspect']
    recheck:bool=False
    digest:str=Field(default='',max_length=64)
    confirm:bool=False

class Ingest:
    def __init__(self,store,root,requests=None,results=None,clock=time.time,manager=None):
        self.store=store;self.root=Path(root);self.requests=Path(requests) if requests else None
        self.results=Path(results) if results else None;self.clock=clock
        self.scan_seconds=SCAN_SECONDS
        self.planning={}
        self.lock=threading.RLock();self.manager=manager;self.provider_previews={};self.profile_previews={}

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
        draft=decode(row)
        draft['portraits']=portrait_options(draft['payload'])
        return draft

    def check(self,id,rev):
        row=self.draft(id)
        if row['revision']!=rev or row['state'] in ('completed','confirmed','cancelled','discarding'):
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
        pending={folder for item in self.pending_sources() for folder in item['folders']}
        for folder in sorted(incoming.iterdir()):
            if folder.name.startswith('.') or folder.is_symlink() or not folder.is_dir():continue
            source='_nove/'+folder.name
            if source in pending:continue
            try:
                rows=enumerate_files(self.root,source)
            except (OSError,ValueError):continue
            if not any(classify(r['path'])=='audio' for r in rows):continue
            stamp=signature(rows)
            key='incoming-seen:'+signature(source)
            seen=self.store.one('SELECT value FROM settings WHERE key=?',(key,))
            if seen and seen['value']==stamp:continue
            if seen:self.store.execute('DELETE FROM settings WHERE key=?',(key,))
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
            if existing and existing['state'] in ('confirmed','analyzing','analysis_paused','discarding','discard_failed'):continue
            if existing and existing['state'] not in ('completed','cancelled'):
                # Invalidate the outdated draft, without touching incoming files.
                self.store.execute("UPDATE import_drafts SET state='cancelled',updated=? WHERE id=?",(now,existing['id']))
            from .ingest_shared import folder_identity
            payload=dict(kind='album',folder_id=folder_identity(self.root,source),files=[dict(r,role=classify(r['path']),selected=default_selected(r['path'])) for r in rows])
            if existing and existing['state'] in ('draft','paused'):
                # Stat values only nominate a candidate. Worker must verify the complete
                # file hash before reusing a prior result, even after a rename.
                prior={}
                for item in json.loads(existing['payload'])['files']:
                    if item['role']=='audio' and item.get('analysis',{}).get('sha256'):
                        prior.setdefault((item['size'],item['mtime_ns']),[]).append(item['analysis'])
                for item in payload['files']:
                    matches=prior.get((item['size'],item['mtime_ns']),[])
                    if item['role']=='audio' and len(matches)==1:item['analysis_hint']=matches[0]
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
        return self.store.all("""WITH recent AS MATERIALIZED (
            SELECT * FROM import_drafts WHERE state NOT IN ('completed','cancelled')
            ORDER BY updated DESC LIMIT 200)
            SELECT d.id,d.source_key AS source,d.revision,d.state,d.updated,
                json_array_length(d.payload,'$.files') AS files,json_extract(d.payload,'$.started') started,
                min(nullif(json_extract(f.value,'$.effective.album'),'')) album,
                min(nullif(json_extract(f.value,'$.effective.albumartist'),'')) artist,
                min(substr(json_extract(f.value,'$.effective.date'),1,4)) year,
                group_concat(DISTINCT json_extract(f.value,'$.technical.codec')) codec,
                max(coalesce(json_extract(f.value,'$.technical.embedded'),0) OR
                    (json_extract(f.value,'$.role')='artwork' AND lower(json_extract(f.value,'$.path')) NOT LIKE '%.pdf')) cover,
                count(*) FILTER(WHERE json_extract(f.value,'$.role')='audio') tracks,
                count(DISTINCT json_extract(f.value,'$.effective.discnumber')) discs
            FROM recent d LEFT JOIN json_each(d.payload,'$.files') f GROUP BY d.id ORDER BY d.updated DESC""")

    def current(self,row,listing=None):
        for f in row['payload']['files']:
            source=safe_path(self.root,f['path'],file=True,listing=listing)
            if stat_info(source)!={k:f[k] for k in ('size','mtime_ns')}:
                raise HTTPException(409,'Vstup se změnil. Obnovte detekci.')

    def edit(self,id,body):
        row=self.check(id,body.revision)
        if row['state'] in ('stabilizing','analyzing','analysis_paused','discard_failed'):raise HTTPException(409,'Vyčkejte na přípravu.')
        self.current(row)
        payload=row['payload'];files={x['path']:x for x in payload['files']}
        if not set(body.files)<=set(files):raise HTTPException(422,'Neznámý soubor.')
        for path,fields in body.files.items():
            f=files[path]
            if not set(fields)<= {'selected','tags','artwork_name','location','portrait','credit'}:raise HTTPException(422,'Neznámá změna.')
            if 'selected' in fields:
                if type(fields['selected']) is not bool or f['role']=='unknown' and fields['selected']:
                    raise HTTPException(422,'Neplatný výběr.')
                f['selected']=fields['selected']
            if 'portrait' in fields:
                anchor=fields['portrait']
                if (f['role']!='artwork' or Path(path).suffix.lower() not in ('.jpg','.jpeg')
                        or not isinstance(anchor,str) or anchor and files.get(anchor,{}).get('role')!='audio'):
                    raise HTTPException(422,'Neplatná vazba portrétu.')
                f['portrait']=anchor
                if fields.get('credit'):
                    if fields['credit'] not in row['portraits'] or fields['credit']['path']!=anchor:
                        raise HTTPException(409,'Vazba portrétu se změnila.')
                    f['credit']=fields['credit']
                else:f.pop('credit',None)
            if 'location' in fields:
                if f['role'] not in ('material','artwork') or Path(path).suffix.lower() in ('.cue','.lrc') or fields['location'] not in ('','root','Artwork'):
                    raise HTTPException(422,'Neplatné umístění přílohy.')
                f['location']=fields['location']
            if 'artwork_name' in fields:
                name=fields['artwork_name']
                if f['role'] not in ('artwork','material','video') or Path(path).suffix.lower() in ('.cue','.lrc') or not isinstance(name,str) or len(name)>200:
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
        payload['embedded_policy']=body.embedded
        payload['started']=True
        payload['kind']=body.kind
        if body.people is not None:
            payload['people']={k:v.model_dump() for k,v in body.people.items()}
        self.save(row,payload,'draft',row['revision']+1)
        return self.draft(id)

    def split(self,id,body):
        row=self.check(id,body.revision)
        if row['state']!='draft':raise HTTPException(409,'Rozdělit lze připravený návrh.')
        if row['payload'].get('profiles'):raise HTTPException(409,'Před rozdělením zrušte výběr profilů.')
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
        previous={item['path']:item.get('analysis') for item in payload['files'] if item['selected']}
        deep=getattr(body,'deep',False)
        selected_audio=[f for f in payload['files'] if f['role']=='audio' and f['selected']]
        need_album=any(dr.tag_number(f.get('technical',{}).get('album_dr')) is None for f in selected_audio)
        by_path={f['path']:f for f in payload['files']}
        for entry in files:
            item=by_path[entry['source']]
            if item['role']=='audio':
                entry['mode']='deep' if deep else 'measure' if (need_album or dr.tag_number(item.get('technical',{}).get('dr')) is None) else 'inspect'
        for entry in files:
            cached=previous.get(entry['source']) or by_path[entry['source']].pop('analysis_hint',None)
            if not deep and cached and cached.get('integrity') in ('verified','encoded_only'):entry['cached']=cached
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
                    prior=item.get('analysis',{})
                    if (value.get('payload') and value['payload']==prior.get('payload') and
                            value.get('dynamic_range',{}).get('value') is None and prior.get('dynamic_range',{}).get('value') is not None):
                        value['dynamic_range']=prior['dynamic_range']
                        value['measurement_error']=True
                    item['analysis']=value
                    if reused:continue  # preserve original measurement timestamp
                    dr_catalog.record(self,value)
                    if value.get('payload') and value.get('integrity')=='verified':
                        self.store.execute('INSERT OR REPLACE INTO import_analysis VALUES(?,?,?,?,?,?)',
                            (value['payload'],value.get('method','unknown'),value.get('decoder','unknown'),
                             'native PCM',json.dumps(value),self.clock()))
            if data.get('pending_audio'):
                self.next_analysis(row,data,[])
                self.store.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',('retire-ipc:'+req['id'],json.dumps(['analyze'])))
                return
        else:data['analysis_error']=r.get('error','analysis_failed')
        data.pop('pending_audio',None)
        data.pop('analysis_total',None)
        self.save(row,data,'draft',row['revision']+1)
        self.store.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',('retire-ipc:'+req['id'],json.dumps(['analyze'])))

    def profile_query(self,id,body):
        from . import selection,providers
        from .discovery import external
        row=self.check(id,body.revision)
        if row['state']!='draft':raise HTTPException(409,'Návrh není připraven.')
        data=row['payload']
        if body.clear:
            data.pop('profiles',None)
            self.save(row,data,'draft',row['revision']+1)
            return self.draft(id)
        item=next((f for f in data['files'] if f['path']==body.path and f['selected'] and f['role']=='audio'),None)
        if not item:raise HTTPException(422,'Vyberte skladbu.')
        subject=profile_subject(body.kind,item.get('effective',{}))
        if not all(subject):raise HTTPException(422,'Doplňte jméno a název.')
        context=(id,body.revision,body.kind,body.path,body.qid)
        if body.confirm:
            with self.lock:
                snapshot=self.profile_previews.pop(body.token,None)
                if not snapshot or snapshot[0]+300<=self.clock() or snapshot[1]!=context:
                    raise HTTPException(409,'Obnovte náhled profilu.')
                if not body.fields or not set(body.fields)<=snapshot[2].keys():raise HTTPException(422,'Vyberte dostupné údaje.')
                profiles=[p for p in data.get('profiles',[]) if (p['kind'],p['path'])!=(body.kind,body.path)]
                if len(profiles)>=100:raise HTTPException(422,'Příliš mnoho profilů.')
                profiles.append(dict(kind=body.kind,path=body.path,subject=subject,qid=body.qid,fetched=snapshot[0],
                                     values={k:snapshot[2][k] for k in body.fields}))
                data['profiles']=profiles
                self.save(row,data,'draft',row['revision']+1)
                return self.draft(id)
        if not body.qid:return external(providers.wikidata_candidates,body.query.strip() or subject[-1],body.kind)
        _,values,warnings=selection.wikidata_text(body.kind,body.qid)
        token=uid()
        with self.lock:
            while len(self.profile_previews)>=16:self.profile_previews.pop(next(iter(self.profile_previews)))
            self.profile_previews[token]=(self.clock(),context,values)
        return dict(token=token,values=values,warnings=warnings)

    def profiles(self,id):
        row=self.draft(id)
        f=next((x for x in row['payload']['files'] if x['selected'] and x['role']=='audio'),{})
        tags=f.get('effective',{})
        artist=tags.get('albumartist','')
        album=tags.get('album','')
        if not artist:return []
        return self.store.all("""SELECT t.id track,t.artist,t.album_artist,t.album,t.title,t.disc,t.track position,
            i.album_id,i.release_id,substr(c.year,1,4) year
            FROM tracks t JOIN identities i ON i.track_id=t.id JOIN catalog c ON c.track_id=t.id
            WHERE t.album_artist=? OR t.artist=?
            ORDER BY t.album=? DESC,t.album,t.disc,t.track LIMIT 200""",(artist,artist,album))

    def comparison_row(self,id,revision):
        if not isinstance(id,tuple):return self.check(id,revision)
        from .album_editor import snapshot
        with self.store.connect() as c:
            c.execute('BEGIN')
            row=snapshot(c,id[1])[0]
        if row['revision']!=revision:raise HTTPException(409,'Album se změnilo.')
        return row

    def provider_search(self,id,body):
        row=self.comparison_row(id,body.revision)
        if row['state']!='draft' or self.manager is None:
            raise HTTPException(409,'Návrh není připraven.')
        audio=next((x for x in row['payload']['files'] if x['role']=='audio' and x['selected']),None)
        t=dict((audio or {}).get('effective',{}))
        if body.artist.strip():t['artist']=t['albumartist']=body.artist.strip()
        if body.album.strip():t['album']=body.album.strip()
        if body.linked:
            # Resolve only the saved identity in the current revision, never a caller-supplied ID.
            from .metadata_manager import Result
            links=[l['external_id'] for l in row['payload'].get('links',[]) if l['provider']==body.provider]
            if len(links)!=1 or body.provider not in self.manager.adapters:
                raise HTTPException(409,'Vazba již není jednoznačná nebo zdroj není dostupný.')
            key=links[0]
            if body.provider=='MusicBrainz':
                from uuid import UUID
                try:valid=str(UUID(key))==key
                except ValueError:valid=False
            else:valid=key.isascii() and key.isdigit()
            if not valid:raise HTTPException(409,'Ověřte identitu zdroje.')
            hit=dict(external_id=key,name=t.get('album',''),credit=t.get('albumartist',''),year='',detail='Uložená vazba')
            with self.lock:
                self.comparison_row(id,body.revision)
                return self.remember_hits(id,body,[hit],Result('ready'))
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
                hits.append(dict(external_id=key,**{k:str(hit.get(k) or '')[:300] for k in ('name','year','credit','detail','country','label','catalog_number','count','format')}))
        if body.year:hits=[h for h in hits if not h['year'] or year(h['year'])==body.year]
        with self.lock:
            self.comparison_row(id,body.revision)
            return self.remember_hits(id,body,hits,result)

    def remember_hits(self,id,body,hits,result):
        now=self.clock()
        self.provider_previews={k:v for k,v in self.provider_previews.items() if v[0]>now}
        while len(self.provider_previews)>=32:self.provider_previews.pop(next(iter(self.provider_previews)))
        token=uid()
        self.provider_previews[token]=(now+300,id,body.revision,body.provider,{h['external_id']:h for h in hits})
        return dict(token=token,hits=hits,state=result.state,retry=result.retry)

    def provider_detail(self,id,body):
        from . import ingest_external as ext
        row=self.comparison_row(id,body.revision)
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
            record={k:ext.clean(raw.get(k)) for k in ('name','credit','year','label','country','catalog_number','release_type','locale')}
            genres=raw.get('genres') or raw.get('genre') or ''
            record['genre']=ext.clean('; '.join(map(str,genres)) if isinstance(genres,list) else genres)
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
            with self.lock:
                self.comparison_row(id,body.revision)
                if self.provider_previews.get(body.token) is not preview:
                    raise HTTPException(409,'Obnovte externí náhled.')
                hit['comparison']=record
        result=dict(state='ready',retry=0,**hit['comparison'])
        if isinstance(id,tuple) and body.draft_values:
            # Suggestions use the current Studio draft. Never persist these hints or
            # replace the immutable provider evidence in the shared preview cache.
            local=row['payload']['files']
            if set(body.draft_values)-{f['path'] for f in local}:raise HTTPException(409,'Cizí skladba.')
            for f in local:
                for k,v in body.draft_values.get(f['path'],{}).items():
                    if k in ('discnumber','tracknumber','title','artist'):f['effective'][k]=v[:300]
            result['local']=ext.compare(local,result['tracks'])
        return result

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
            if item.get('provenance',{}).get(k,{}).get('source')=='manual' and not body.replace_manual:return
            if body.missing_only and item.get('effective',{}).get(k) and item.get('provenance',{}).get(k,{}).get('source')!='inferred':return
            if k=='date' and year(item.get('effective',{}).get(k,''))==value:return
            item.setdefault('effective',{})[k]=value
            item.setdefault('provenance',{})[k]=dict(source=provider,external_id=external_id,locale=detail.get('locale') or 'und',at=self.clock())
        values=dict(album=detail.get('name') or hit['name'],albumartist=detail.get('credit') or hit['credit'],
                    date=year(detail.get('year') or hit['year']),label=detail.get('label'),catalognumber=detail.get('catalog_number'),genre=detail.get('genre'))
        audio={f['path']:f for f in data['files'] if f['role']=='audio' and f['selected']}
        remote=detail.get('tracks',[])
        if set(body.tracks)-set(audio) or len({t.index for t in body.tracks.values()})!=len(body.tracks):
            raise HTTPException(422,'Párování musí být jednoznačné.')
        if any(t.index>=len(remote) for t in body.tracks.values()):raise HTTPException(422,'Neznámá externí skladba.')
        if (set(body.manual)|set(body.per_file))-set(audio):raise HTTPException(422,'Neznámá skladba.')
        if body.per_file and (not detail or provider not in ('MusicBrainz','Discogs','iTunes')):
            raise HTTPException(422,'Zdroj povoluje pouze identitu.')
        for path,item in audio.items():
            for k in body.fields+body.per_file.get(path,[]):
                if k not in values:raise HTTPException(422,'Neplatný výběr údajů.')
                apply(item,k,values[k])
        for path,choice in body.tracks.items():
            item=audio[path];r=remote[choice.index]
            fields=dict(title=r['title'],artist=r['artist'],tracknumber=r['track'],discnumber=r['disc'],
                **{k:r.get(k) for k in ('composer','lyricist','conductor','orchestra','soloist','producer','isrc')})
            for k in choice.fields:apply(item,k,fields[k],r['external_id'] or body.external_id)
            if choice.confirm_id and r['external_id'] and provider=='MusicBrainz':
                item['recording_id']=r['external_id']
        for path,patch in body.manual.items():
            from .album_editor import clean
            for field,value in patch.items():
                if field not in FIELDS_EDIT:raise HTTPException(422,'Nepodporovaný údaj.')
                item=audio[path]
                value=str(clean(field,value))
                if value!=item['effective'].get(field,''):
                    item['effective'][field]=value
                    item.setdefault('provenance',{})[field]=dict(source='manual',at=self.clock())
        if body.confirm_id:
            links={x['provider']:x for x in data.get('links',[])}
            if provider in links and links[provider]['external_id']!=body.external_id and not body.replace_link:
                raise HTTPException(409,'Potvrďte změnu propojení.')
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
        rows=self.store.all("""SELECT r.id,r.folder,r.title,r.artist,count(t.id) tracks,
           min(t.bits) bits,max(t.sample_rate) sample_rate,min(t.dr) dr
           FROM albums r JOIN catalog x ON x.release_id=r.id
           JOIN tracks t ON t.id=x.track_id WHERE title_key(r.title)=title_key(?) GROUP BY r.id""",
           (album,))
        def key(x):
            return ''.join(ch for ch in unicodedata.normalize('NFD',x.casefold()) if not unicodedata.combining(ch)).strip()
        names=lambda a:{key(a),key(' '.join(reversed(a.split())))}
        result=[]
        for r in rows:
            if key(r['title'])==key(album) and names(r['artist'])&names(artist):
                r['reason']='Shoda názvu a interpreta';result.append(r)
        for link in links:
            for r in self.store.all('''SELECT r.id,r.folder,r.title,r.artist FROM external_links l
                JOIN albums r ON r.id=l.entity
                WHERE l.kind='release' AND l.provider=? AND l.external_id=? AND l.state IN ('manual','automatic')''',
                (link['provider'],link['external_id'])):
                existing=next((x for x in result if x['id']==r['id']),None)
                if existing:existing['reason']+=' · '+link['provider']+' ID'
                else:
                    r['reason']='Shoda externího ID alba '+link['provider']
                    result.insert(0,r)
        digests=list(dict.fromkeys(f['analysis']['payload'] for f in files if f.get('analysis',{}).get('payload')))
        for start in range(0,len(digests),400):
            part=digests[start:start+400]
            marks=','.join('?'*len(part))
            matches=self.store.all(f'''SELECT s.digest,r.id,r.folder,r.title,r.artist,t.title track,t.disc,t.track position,t.dr
                FROM sources s JOIN tracks t ON s.track_id=t.id JOIN catalog x ON x.track_id=t.id
                JOIN albums r ON x.release_id=r.id  WHERE s.digest IN ({marks})''',part)
            order={v:i for i,v in enumerate(part)}
            for r in sorted(matches,key=lambda r:order[r['digest']]):
                if not any(x['id']==r['id'] for x in result):
                    r.pop('digest')
                    r['reason']='Shodný audio payload';result.append(r)
        for candidate in result[:20]:
            folder=candidate['folder']
            try:
                candidate['can_artwork']=(len(relparts(folder))>=2 and not reserved_path(folder)
                    and not folder.endswith('/_Singles') and safe_path(self.root,folder).is_dir()
                    and not safe_path(self.root,folder+'/Artwork',missing=True).exists())
            except (OSError,ValueError):
                candidate['can_artwork']=False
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
        # Concurrent retries share the same in-flight work. A different choice
        # supersedes it, even when both requests refer to the same draft revision.
        key=body.model_dump_json()
        with self.lock:
            self.check(id,body.revision)
            active=self.planning.get(id)
            owner=not active or active[0]!=key
            if owner:
                active=(key,Future())
                self.planning[id]=active
        if not owner:return active[1].result()
        try:
            result=self.build_preview(id,body,active)
            active[1].set_result(result)
            return result
        except Exception as exc:
            active[1].set_exception(exc)
            raise
        finally:
            with self.lock:
                if self.planning.get(id) is active:del self.planning[id]

    def build_preview(self,id,body,active):
        row=self.check(id,body.revision)
        if row['state']!='draft':raise HTTPException(409,'Návrh není připraven.')
        self.current(row,listing={})
        data=row['payload'];files=[f for f in data['files'] if f['selected']];audio=[f for f in files if f['role']=='audio']
        blockers=[];warnings=[];planned=[];target='';candidates=[]
        revision=self.store.one("SELECT revision FROM overview_sections WHERE name='catalog'")['revision']
        materials=body.action=='materials'
        parent_id=None
        decisions={}
        try:
            if not materials:
                with self.store.connect() as c:
                    c.execute('BEGIN')
                    decisions=artist_match.bindings(c,dict(data,draft_key=id))
            if not audio:raise ValueError('Vyberte zvukové soubory.')
            for profile in data.get('profiles',[]):
                source=next((f for f in audio if f['path']==profile['path']),None)
                if materials or not source or profile_subject(profile['kind'],source.get('effective',{}))!=profile['subject']:
                    blockers.append('Změněná identita profilu. Zrušte výběr v Externích zdrojích.')
                else:warnings.append('Nový profil '+profile['qid']+' · '+', '.join(profile['values'])+' (existující údaje se nepřepisují)')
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
                warnings.append('Pouze nová složka Artwork. Audio, hlavní obal a metadata alba zůstanou beze změny.')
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
                parent={'various':'VariousArtists','soundtrack':'OST'}.get(data['kind'],component(artist))
                folder=component(artist+' - '+album+(' ('+original+')' if original else '')+' ['+fmt+']'+(' '+first['edition'] if first.get('edition') else ''))
                if data['kind']=='singles':folder='_Singles'
                target=parent+'/'+folder
                if safe_path(self.root,target,missing=True).exists():
                    if data['kind']=='singles':
                        from .ingest_shared import folder_identity
                        parent_id=folder_identity(self.root,target)
                        if len(self.store.all("SELECT id FROM albums WHERE folder=? LIMIT 2",(target,)))>1:
                            blockers.append('Nejednoznačná složka Singles.')
                    else:blockers.append('Cílový adresář již existuje.')
                # Imported tracks are written only after verified PCM checks; keep DSD blocked.
                for f,t,d,n in zip(audio,fields,discs,tracks):
                    analysis=f.get('analysis',{})
                    if analysis.get('integrity') not in ('verified','encoded_only') or Path(f['path']).suffix.lower()!='.flac':
                        blockers.append('Chybí ověřená integrita nebo bezpečný zapisovač: '+PurePosixPath(f['path']).name)
                    elif analysis.get('integrity')=='encoded_only':
                        warnings.append('Pouze kontrola zakódovaných rámců, bez ověření dekódovatelnosti: '+PurePosixPath(f['path']).name)
                    digits=3 if max(x for x,di in zip(tracks,discs) if di==d)>99 else 2
                    dest=(f'CD{d}/' if max(discs)>1 and data['kind']!='singles' else '')+component(str(n).zfill(digits)+' - '+t['artist']+' - '+t['title'])+Path(f['path']).suffix.lower()
                    if data['kind']=='singles' and parent_id and safe_path(self.root,target+'/'+dest,missing=True).exists():
                        blockers.append('Kolize Singles: '+dest)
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
                        else:dest=('' if f.get('location')=='root' else 'Artwork/')+component(name)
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
                    else:dest=('Artwork/' if f.get('location')=='Artwork' else '')+component(name)
                    if canon(dest) in ('cover.jpg','cover.png','cover.jpeg') and cover is not f:
                        blockers.append('Název hlavního obalu je vyhrazen.')
                    if f.get('portrait'):
                        if f.get('credit') and f['credit'] not in row['portraits']:
                            blockers.append('Znovu vyberte interpreta pro portrét '+name)
                        if f['portrait'] not in {x['path'] for x in audio} or f['size']>4*1024*1024:
                            blockers.append('Portrét vyžaduje vybranou skladbu a JPEG do 4 MiB.')
                        else:
                            from PIL import Image
                            with Image.open(safe_path(self.root,f['path'],file=True),formats=['JPEG']) as pic:
                                if pic.width*pic.height>12000000:raise ValueError('Příliš velký portrét.')
                                pic.verify()
                            warnings.append('Doplnit chybějící portrét interpreta podle skladby '+f['portrait'])
                    selected=f.get('analysis',{})
                    if not selected.get('sha256'):blockers.append('Doprovodný soubor nebyl ověřen: '+name)
                    planned.append(dict(source=f['path'],dest=dest,size=f['size'],mtime_ns=f['mtime_ns'],
                        sha256=selected.get('sha256',''),changes={},role=f['role'],portrait=f.get('portrait'),credit=f.get('credit'),rewrite_cue=ext=='.cue'))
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
                if data['kind']!='singles' and data.get('cover') not in ('',None,'embedded','external','embedded_export') and not cover:blockers.append('Vybraný hlavní obal není zahrnut.')
                if data['kind']!='singles' and not cover and not any(f.get('technical',{}).get('embedded') for f in audio):warnings.append('Chybí hlavní obal.')
            policy=data.get('embedded_policy','keep') if not materials and data['kind']!='singles' else 'keep'
            if policy in ('replace','missing') and not cover:blockers.append('Vyberte hlavní obal pro vložení.')
            if policy!='keep':warnings.append('Změna vložených obalů: '+{'replace':'sjednotit přední','missing':'doplnit chybějící','remove':'odstranit všechny'}[policy])
            if len(planned)>MAX_FILES:blockers.append('Příliš mnoho souborů v plánu.')
            if len({canon(r['dest']) for r in planned})!=len(planned):blockers.append('Kolize názvů souborů.')
            if candidates and not materials and not (body.action=='keep_both' and body.allow_duplicate):blockers.append('Možná duplicita. Zkontrolujte shodu a potvrďte samostatné album.')
            if body.action not in ('add','keep_both','materials'):blockers.append('Tato operace není bezpečnostně uvolněna.')
            if shutil.disk_usage(self.root).free < sum(f['size'] for f in planned)+1024*1024:blockers.append('Nedostatek volného místa.')
        except (ValueError,OSError) as exc:
            blockers.append(str(exc) if isinstance(exc,ValueError) else 'Zdroj nebo cíl není dostupný.')
        plan=dict(people=decisions,album_type=data['kind'],embedded_policy=data.get('embedded_policy','keep') if not materials else 'keep',action='materials' if materials else 'add',release_id=body.release_id if materials else '',parent_id=parent_id,decision=body.action,target=target,files=planned,candidates=candidates,
                  catalog_revision=revision,preferred_cover=bool(data.get('cover') and data.get('cover')!='embedded' and not materials and any(r['dest'] in ('cover.jpg','cover.png') for r in planned)),
                  links=[] if materials else data.get('links',[]),
                  warnings=list(dict.fromkeys(warnings)),blockers=list(dict.fromkeys(blockers)),
                  excluded=[f['path'] for f in data['files'] if f['path'] not in {r['source'] for r in planned}])
        if not materials and data['kind']=='singles':
            plan.update(append_singles=parent_id is not None,embedded_policy='keep',links=[])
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
        encoded=json.dumps(plan,ensure_ascii=False)
        with self.lock,self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if self.planning.get(id) is not active or not c.execute(
                '''SELECT 1 FROM import_drafts d,overview_sections s WHERE d.id=? AND d.state='draft'
                   AND d.revision=? AND s.name='catalog' AND s.revision=?''',(id,body.revision,revision)).fetchone():
                raise HTTPException(409,'Návrh nebo katalog se změnil. Obnovte náhled.')
            c.execute('INSERT OR REPLACE INTO import_plans VALUES(?,?,?,?)',(id,body.revision,digest,encoded))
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
        if 'people' not in plan or row['state']!='draft' or signature(plan)!=body.hash:raise HTTPException(409,'Neaktuální náhled.')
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

    def check_singles(self,plan,c=None):
        from .ingest_shared import folder_identity
        target=plan['target']
        if (plan['album_type']!='singles' or plan['action']!='add' or len(relparts(target))!=2
                or not target.endswith('/_Singles') or reserved_path(target)
                or folder_identity(self.root,target)!=plan['parent_id']):
            raise HTTPException(409,'Cílová složka Singles se změnila.')
        for row in plan['files']:
            path=target+'/'+row['dest']
            if (row['role']!='audio' or len(relparts(row['dest']))!=1
                    or c is None and safe_path(self.root,path,missing=True).exists()
                    or c is not None and c.execute('SELECT 1 FROM tracks WHERE path=?',(path,)).fetchone()):
                raise HTTPException(409,'Kolize v cíli Singles.')

    def revalidate(self,plan):
        if self.store.one("SELECT revision FROM overview_sections WHERE name='catalog'")['revision']!=plan['catalog_revision']:
            raise HTTPException(409,'Katalog se změnil. Obnovte náhled.')
        if plan.get('append_singles'):
            self.check_singles(plan)
        elif safe_path(self.root,plan['target'],missing=True).exists():raise HTTPException(409,'Cíl již existuje.')
        if not plan.get("append_singles") and self.store.one("SELECT 1 FROM tracks WHERE substr(path,1,?)=? LIMIT 1",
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
            if plan.get("append_singles"):
                self.check_singles(plan,c)
            elif c.execute("SELECT 1 FROM tracks WHERE substr(path,1,?)=?",(len(plan['target'])+1,plan['target']+'/')).fetchone():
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
        if plan.get('append_singles'):
            if result.get('directory_id')!=plan['parent_id']:raise ValueError('Singles target replaced')
        elif {f['path'] for f in enumerate_files(self.root,plan['target'])}!={plan['target']+'/'+r['dest'] for r in plan['files']}:raise ValueError('Unexpected published files')
        started=time.monotonic()
        entries=[];portraits=[]
        cover=next((plan['target']+'/'+r['dest'] for r in plan['files'] if r['dest'] in ('cover.jpg','cover.png')),None)
        for row in plan['files']:
            rel=plan['target']+'/'+row['dest'];file=safe_path(self.root,rel,file=True)
            evidence=published[row['dest']]
            if file_hash(file)!=evidence['sha256']:raise ValueError('Published hash mismatch')
            if row.get('portrait'):
                import hashlib
                with file.open('rb') as picture:raw=picture.read(4194305)
                if len(raw)>4194304 or not raw.startswith(b'\xff\xd8\xff') or hashlib.sha256(raw).hexdigest()!=row['sha256']:
                    raise ValueError('Portrait changed')
                portraits.append((row['portrait'],row.get('credit'),raw))
            if row['role']!='audio':continue
            if any(evidence['analysis'].get(k)!=row['analysis'].get(k) for k in ('integrity','pcm_sha256','payload','rate','channels','bits','samples','md5')):
                raise ValueError('Audio receipt mismatch')
            value=read_tags(file,rel)
            value.update(id=uid(),path=rel,digest=evidence['analysis']['payload'],artwork=cover,scanning=True,**stat_info(file))
            value['credit_bindings']=plan.get('people',{}).get(row['source'],{})
            value['import_source']=row['source']
            value['import_origin']=row.get('provenance',{})
            value['recording_id']=row.get('recording_id')
            entries.append(value)
        indexed=time.monotonic()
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
                release=c.execute('SELECT folder FROM albums WHERE id=?',(plan['release_id'],)).fetchone()
                if not release or release[0]+'/Artwork'!=plan['target'] or entries:
                    raise ValueError('Release changed')
            else:
                releases={c.execute('SELECT release_id FROM catalog WHERE track_id=?',(t['id'],)).fetchone()[0] for t in entries}
                if len(releases)!=1:raise ValueError('Imported release identity is ambiguous')
                release=next(iter(releases))
                kind=plan.get('album_type')
                if kind in ('album','compilation','various','soundtrack'):
                    c.execute('UPDATE albums SET kind=?,manual=1 WHERE id=?',(kind,release))
                    c.execute('UPDATE catalog SET compilation=?,soundtrack=? WHERE album_id=?',(kind=='compilation',kind=='soundtrack',release))
                for link in plan.get('links',[]):
                    if c.execute("SELECT 1 FROM external_links WHERE kind='release' AND entity=? AND provider=? AND external_id<>? AND state IN ('manual','automatic')",
                                 (release,link['provider'],link['external_id'])).fetchone():
                        raise ValueError('Confirmed external identity conflict')
                    c.execute("INSERT OR IGNORE INTO external_links VALUES('release',?,?,?,'manual',?)",
                              (release,link['provider'],link['external_id'],self.clock()))
            draft=json.loads(c.execute('SELECT payload FROM import_drafts WHERE id=?',(job['draft_id'],)).fetchone()[0])
            result=dict(result,skipped_profiles=publish_profiles(c,entries,draft.get('profiles',[])))
            for anchor,credit,raw in portraits:
                entry=next((x for x in entries if x['import_source']==anchor),None)
                if entry:
                    from .discovery import image_key
                    if credit:
                        match=c.execute('''SELECT r.person FROM roles r JOIN aliases a ON a.person=r.person
                            WHERE r.track_id=? AND r.role=? AND r.position=? AND a.name=?''',
                            (entry['id'],credit['role'],credit['position'],credit['name'])).fetchone()
                        person=match[0] if match else None
                    else:
                        person=c.execute('SELECT artist_id FROM identities WHERE track_id=?',(entry['id'],)).fetchone()[0]
                    if person and not c.execute('SELECT 1 FROM settings WHERE key IN (?,?)',('selected-media:'+person,image_key('artist',person))).fetchone():
                        c.execute('INSERT INTO settings VALUES(?,?)',(image_key('artist',person),raw))
                        c.execute('INSERT OR IGNORE INTO settings VALUES(?,?)',(f'provenance:artist:{person}:und:photo',json.dumps(dict(source='manual',origin='local',updated=self.clock()))))
            if cover and plan.get('preferred_cover'):
                c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',('import-cover:'+release,cover))
            for material in plan['files']:
                if material.get('source')=='@external-cover':
                    c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',('cover:'+release+':credit',json.dumps(material['credit'])))
            result=dict(result,verification_seconds=round(indexed-started,3),index_seconds=round(time.monotonic()-indexed,3))
            c.execute('INSERT INTO import_receipts VALUES(?,?,?,?)',(job['id'],job['plan_hash'],json.dumps(result),self.clock()))
            c.execute("UPDATE import_jobs SET state='completed',error=NULL,updated=? WHERE id=?",(self.clock(),job['id']))
            c.execute("UPDATE import_drafts SET state='completed',updated=? WHERE id=?",(self.clock(),job['draft_id']))
            c.execute('DELETE FROM import_reservations WHERE job_id=?',(job['id'],))
            c.execute('INSERT INTO import_events SELECT ?,coalesce(max(seq),0)+1,?,? FROM import_events WHERE job_id=?',
                      (job['id'],'completed',self.clock(),job['id']))

    def retire_ipc(self):
        # Only Core can remove requests, only Worker can unlink result files.
        from .ingest_shared import uuid_text,fsync_dir
        for row in self.store.all("SELECT key,value FROM settings WHERE key GLOB 'retire-ipc:*' LIMIT 100"):
            key=uuid_text(row['key'].split(':')[1])
            actions=json.loads(row['value'])
            marker=self.requests/(key+'.retire')
            if not marker.exists():
                for action in actions:
                    if action not in ('analyze','stage','publish','sources','cleanup'):raise ValueError('Bad IPC action')
                    (self.requests/(key+'.'+action+'.json')).unlink(missing_ok=True)
                fsync_dir(self.requests)
                atomic_json(marker,dict(id=key,actions=actions))
            if not any(self.results.glob(key+'.*')):
                self.store.execute('DELETE FROM settings WHERE key=?',(row['key'],))
                marker.unlink(missing_ok=True)

    def pending_sources(self):
        return [json.loads(r['value']) for r in self.store.all("SELECT value FROM settings WHERE key GLOB 'pending-source:*'")]

    def finish_imports(self):
        """Background maintenance. Keep only the proof needed for a separate source decision."""
        with self.lock:
            self.retire_ipc()
            for raw in self.store.all("SELECT * FROM import_drafts WHERE state='discarding'"):
                draft=decode(raw)
                req=draft['payload']['discard']
                self.send(req)
                result=self.result(req)
                if result is None:continue
                draft['payload'].pop('discard')
                if result.get('ok') and not any(f['state']=='retained' for f in result['files']):
                    self.drop_draft(draft)
                else:
                    draft['payload']['discard_result']=result.get('files',[])
                    self.save(draft,draft['payload'],'discard_failed',draft['revision']+1)
                self.store.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',('retire-ipc:'+req['id'],json.dumps(['sources'])))
            for job in self.store.all("SELECT * FROM import_jobs WHERE state='completed'"):
                key=job['id']
                if (self.requests/(key+'.cleanup.json')).exists() and not (self.results/(key+'.cleanup.json')).exists():continue
                detail=self.job_detail(key)
                saved=self.store.one('SELECT payload FROM import_plans WHERE draft_id=? AND revision=?',(job['draft_id'],job['revision']))
                receipt=self.store.one('SELECT * FROM import_receipts WHERE job_id=?',(key,))
                if not saved or not receipt or receipt['plan_hash']!=job['plan_hash']:continue
                plan=json.loads(saved['payload'])
                if signature(plan)!=job['plan_hash']:continue
                evidence=json.loads(receipt['published'])
                folders={}
                for row in plan['files']:
                    if row.get('generated'):continue
                    folder='/'.join(relparts(row['source'])[:2])
                    folders.setdefault(folder,{})[row['source']]={k:row[k] for k in ('sha256','dest','role')}
                totals={k:evidence[k] for k in ('verification_seconds','index_seconds','publish_seconds') if k in evidence}
                for f in evidence['files']:
                    for k,v in f.get('timings',{}).items():totals[k]=round(totals.get(k,0)+v,3)
                track=self.store.one('SELECT track_id FROM catalog WHERE release_id=? LIMIT 1',(detail.get('release_id'),))
                pending=dict(job,skipped_profiles=evidence.get('skipped_profiles',[]),track=track['track_id'] if track else None,folders=folders,identities=evidence.get('folders',{}),target=plan['target'],
                             release_id=detail.get('release_id'),timings=totals,elapsed=detail.get('elapsed'),
                             stage_seconds=detail.get('stage_seconds'),total=detail['total'],excluded=detail['excluded'])
                prior=detail.get('cleanup',{})
                if prior.get('state')=='failed' or any(f['state']=='retained' for f in prior.get('files',[])):
                    pending['cleanup']=dict(state='failed',files=prior.get('files',[]),error='legacy_cleanup')
                with self.store.connect() as c:
                    c.execute('BEGIN IMMEDIATE')
                    c.execute('INSERT INTO settings VALUES(?,?)',('pending-source:'+key,json.dumps(pending)))
                    c.execute('DELETE FROM import_events WHERE job_id=?',(key,))
                    c.execute('DELETE FROM import_receipts WHERE job_id=?',(key,))
                    c.execute('DELETE FROM import_jobs WHERE id=?',(key,))
                    c.execute('DELETE FROM import_plans WHERE draft_id=? AND revision=?',(job['draft_id'],job['revision']))
                    c.execute('DELETE FROM import_drafts WHERE id=? AND NOT EXISTS(SELECT 1 FROM import_jobs WHERE draft_id=?)',(job['draft_id'],job['draft_id']))
            for item in self.pending_sources():
                req=item.get('request')
                if not req:continue
                self.send(req)
                result=self.result(req)
                if result is None:continue
                folder=req['plan']['snapshot']['folder']
                item.setdefault('attempts',[]).append(req['id'])
                item.pop('request')
                remaining=[r for r in result.get('files',[]) if r['state']=='retained']
                if result.get('ok') and not remaining:
                    self.close_source(item,folder)
                else:
                    item['cleanup']=dict(state='failed',files=result.get('files',[]),error=result.get('error'))
                    self.save_source(item)

    def save_source(self,item):
        self.store.execute('UPDATE settings SET value=? WHERE key=?',(json.dumps(item),'pending-source:'+item['id']))

    def close_source(self,item,folder):
        item['folders'].pop(folder)
        item.pop('cleanup',None)
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if item['folders']:
                c.execute('UPDATE settings SET value=? WHERE key=?',(json.dumps(item),'pending-source:'+item['id']))
            else:
                c.execute('DELETE FROM settings WHERE key=?',('pending-source:'+item['id'],))
                c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',('retire-ipc:'+item['id'],json.dumps(['stage','publish','cleanup'])))
            for attempt in item.get('attempts',[]):
                c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',('retire-ipc:'+attempt,json.dumps(['sources'])))

    def source_action(self,id,body):
        from .ingest_shared import source_snapshot
        item=next((x for x in self.pending_sources() if x['id']==id),None)
        folder=body.folder
        if not item or folder not in item['folders'] or item.get('request'):
            raise HTTPException(409,'Rozhodnutí už není aktuální.')
        originals=item['folders'][folder]
        if body.mode=='inspect':
            if body.confirm:raise HTTPException(422,'Kontrola nic neodstraňuje.')
            current=source_snapshot(self.root,folder)
            return dict(extra=sorted(current['files'].keys()-originals.keys()),
                        missing=sorted(originals.keys()-current['files'].keys()))
        if body.mode=='keep':
            if not body.confirm:raise HTTPException(409,'Potvrďte ponechání.')
            try:
                rows=enumerate_files(self.root,folder)
                self.store.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',('incoming-seen:'+signature(folder),signature(rows)))
            except FileNotFoundError:pass
            self.close_source(item,folder)
            return dict(closed=True)
        if not self.online():raise HTTPException(409,'Worker není dostupný.')
        legacy=folder not in item.get('identities',{})
        if legacy and not body.recheck:
            raise HTTPException(409,'Nejprve znovu ověřte přesnou vstupní složku.')
        if body.mode=='folder' or legacy:
            for draft in self.store.all("SELECT payload FROM import_drafts WHERE state NOT IN ('completed','cancelled')"):
                if any(f['path'].startswith(folder+'/') for f in json.loads(draft['payload'])['files']):
                    raise HTTPException(409,'Složku používá jiný návrh.')
            if any(x['id']!=id and folder in x['folders'] for x in self.pending_sources()):
                raise HTTPException(409,'Dokončete ostatní rozhodnutí pro tuto složku.')
        if body.mode=='standard':
            for original in originals.values():
                if original['role']=='audio' and not self.store.one('SELECT 1 FROM tracks WHERE path=?',(item['target']+'/'+original['dest'],)):
                    raise HTTPException(409,'Cílová skladba není v katalogu.')
        snapshot=source_snapshot(self.root,folder,None if body.mode=='folder' else originals)
        plan=dict(mode=body.mode,job=id,hash=item['plan_hash'],target=item['target'],originals=originals,snapshot=snapshot)
        if legacy:
            from .ingest_shared import legacy_evidence,uuid_text
            try:
                journal=read_json(self.results/(uuid_text(id)+'.journal.json'))
                audio=[x for x in originals.values() if x['role']=='audio']
                if not audio or not all(self.store.one('''SELECT 1 FROM tracks t JOIN catalog c ON t.id=c.track_id
                    WHERE t.path=? AND c.release_id=? AND t.id NOT IN (SELECT track_id FROM unavailable)''',
                    (item['target']+'/'+x['dest'],item['release_id'])) for x in audio):
                    raise ValueError('Missing catalog proof')
                proof=legacy_evidence(self.root,journal,id,item['epoch'],item['plan_hash'],item['target'],originals,folder)
                if snapshot!=source_snapshot(self.root,folder,None if body.mode=='folder' else originals):
                    raise ValueError('Changed snapshot')
                plan['recheck']=proof
            except (OSError,ValueError,TypeError,KeyError):
                raise HTTPException(409,'Nepodařilo se doložit původ souborů a jejich vazbu na vydání. Originály zůstávají na místě.') from None
        elif item['identities'][folder]!=snapshot['dirs'][folder]:
            raise HTTPException(409,'Složka byla nahrazena.')
        digest=signature(plan)
        if not body.confirm:return dict(digest=digest,files=list(snapshot['files']),directories=len(snapshot['dirs'])-1)
        if body.digest!=digest:raise HTTPException(409,'Obsah se změnil. Zopakujte kontrolu.')
        item['request']=dict(version=1,id=uid(),epoch=item['epoch'],hash=digest,action='sources',plan=plan)
        item['cleanup']=dict(state='pending')
        self.save_source(item)
        self.send(item['request'])
        return dict(pending=True)

    def job_detail(self,id):
        job=self.store.one('SELECT * FROM import_jobs WHERE id=?',(id,))
        if not job:
            item=next((x for x in self.pending_sources() if x['id']==id),None)
            if not item:return dict(id=id,state='closed')
            return dict({k:item[k] for k in ('id','track','state','revision','target','release_id','elapsed','total','excluded','stage_seconds','timings')},
                        folders=list(item['folders']),originals={k:list(v) for k,v in item['folders'].items()},
                        missing_identity=[f for f in item['folders'] if f not in item.get('identities',{})],
                        skipped_profiles=item.get('skipped_profiles',[]),legacy=not bool(item.get('identities')),cleanup=item.get('cleanup',dict(state='retained')))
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
                row=self.store.one('SELECT id FROM albums WHERE folder=?',(plan['target'],))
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
                try:
                    if not self.store.one("SELECT 1 FROM import_drafts WHERE state='analyzing'"):
                        dr_catalog.tick(self)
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
                        if plan.get('append_singles'):
                            self.check_singles(plan)
                        elif safe_path(self.root,plan['target'],missing=True).exists():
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
            if plan.get("append_singles"):
                self.check_singles(plan,c)
            elif c.execute("SELECT 1 FROM tracks WHERE substr(path,1,?)=? LIMIT 1",(len(plan['target'])+1,plan['target']+'/')).fetchone():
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
        if any(r['payload'].get('links') or r['payload'].get('profiles') for r in (left,right)):
            raise HTTPException(409,'Nejprve vyřešte potvrzené externí identity.')
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute("UPDATE import_drafts SET payload=?,revision=revision+1,updated=? WHERE id=? AND revision=?",
                      (json.dumps(dict(left['payload'],files=files)),self.clock(),id,left['revision']))
            c.execute("UPDATE import_drafts SET state='cancelled',revision=revision+1,updated=? WHERE id=? AND revision=?",
                      (self.clock(),right['id'],right['revision']))
            c.execute('DELETE FROM import_plans WHERE draft_id IN (?,?) AND NOT EXISTS (SELECT 1 FROM import_jobs j WHERE j.draft_id=import_plans.draft_id AND j.revision=import_plans.revision)',(id,right['id']))
        return self.draft(id)

    def drop_draft(self,row):
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute('SELECT 1 FROM import_jobs WHERE draft_id=?',(row['id'],)).fetchone():
                raise HTTPException(409,'Návrh má navázanou úlohu.')
            c.execute('DELETE FROM import_plans WHERE draft_id=?',(row['id'],))
            c.execute('DELETE FROM import_drafts WHERE id=? AND revision=?',(row['id'],row['revision']))

    def discard(self,id,body):
        from .ingest_shared import source_snapshot
        row=self.check(id,body.revision)
        if row['state'] not in ('draft','discard_failed') or not self.online():
            raise HTTPException(409,'Vyčkejte na přípravu a dostupný Worker.')
        folder=row['source_key']
        if self.store.one('SELECT 1 FROM import_jobs WHERE draft_id=?',(id,)) or any(folder in x['folders'] for x in self.pending_sources()):
            raise HTTPException(409,'Složka je vázaná na import.')
        for other in self.store.all("SELECT payload FROM import_drafts WHERE id<>? AND state NOT IN ('completed','cancelled')",(id,)):
            if any(f['path'].startswith(folder+'/') for f in json.loads(other['payload'])['files']):
                raise HTTPException(409,'Složku používá jiný návrh.')
        snap=source_snapshot(self.root,folder)
        paths={f['path'] for f in row['payload']['files']}
        if (row['payload'].get('folder_id')!=snap['dirs'][folder] or not set(snap['files'])<=paths or
                not all(p.startswith(folder+'/') for p in paths)):
            raise HTTPException(409,'Nelze ověřit původní složku a výběr.')
        plan=dict(mode='discard',draft=id,folder_id=row['payload']['folder_id'],snapshot=snap)
        digest=signature(plan)
        if not body.confirm:return dict(digest=digest,folder=folder,files=list(snap['files']))
        if body.hash!=digest:raise HTTPException(409,'Obsah se změnil.')
        req=dict(version=1,id=uid(),epoch=uid(),hash=digest,action='sources',plan=plan)
        row['payload']['discard']=req
        self.save(row,row['payload'],'discarding',row['revision']+1)
        self.send(req)
        return self.draft(id)

    def reload(self,id,body):
        row=self.check(id,body.revision)
        if row['state'] not in ('draft','paused'):raise HTTPException(409,'Dokončete přípravu.')
        folder=row['source_key']
        if any(not f['path'].startswith(folder+'/') for f in row['payload']['files']):
            raise HTTPException(409,'Rozdělené nebo sloučené návrhy obnovte samostatně.')
        rows=enumerate_files(self.root,folder)
        if {r['path'] for r in rows}!={f['path'] for f in row['payload']['files']}:
            raise HTTPException(409,'Složka obsahuje jiný výběr. Obnovte detekci.')
        old={f['path']:f for f in row['payload']['files']}
        files=[]
        for r in rows:
            item=dict(r,role=classify(r['path']),selected=default_selected(r['path']))
            previous=old[r['path']]
            if all(previous[k]==v for k,v in r.items()) and previous.get('analysis'):
                item['analysis']=previous['analysis']
            files.append(item)
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute("UPDATE import_drafts SET revision=revision+1,state='stabilizing',signature=?,stable_since=?,updated=?,payload=? WHERE id=? AND revision=?",
                      (signature(rows),self.clock(),self.clock(),json.dumps(dict(files=files,kind='album',folder_id=row['payload'].get('folder_id'))),id,body.revision))
            c.execute('DELETE FROM import_plans WHERE draft_id=? AND revision=?',(id,body.revision))
        return self.draft(id)

    def cancel(self,id,body):
        row=self.check(id,body.revision)
        self.save(row,row['payload'],'cancelled',row['revision']+1)
        return self.draft(id)

def router(ingest):
    api=APIRouter(prefix='/api/v1/import')
    def guarded(fn,*args):
        try:
            if fn in (ingest.preview,ingest.provider_search,ingest.provider_detail,ingest.lyrics):
                return fn(*args)
            with ingest.lock:return fn(*args)
        except (OSError,ValueError):raise HTTPException(409,'Vstup, cíl nebo Worker nelze bezpečně ověřit.') from None
    @api.get('/dr')
    def dr_list(q:str='',offset:int=0):
        pattern='%'+q[:200]+'%'
        rows=ingest.store.all('''SELECT r.id,r.folder,r.title,r.artist FROM albums r
            WHERE (sort_text(r.title) LIKE sort_text(?) OR sort_text(r.artist) LIKE sort_text(?))
            AND EXISTS (SELECT 1 FROM catalog c WHERE c.release_id=r.id)
            ORDER BY sort_text(r.artist),sort_text(r.title),r.id LIMIT 31 OFFSET ?''',(pattern,pattern,max(0,offset)))
        return dict(items=rows[:30],more=len(rows)>30,job=dr_catalog.status(ingest),online=ingest.online())
    @api.get('/dr/status')
    def dr_status(include_coverage:bool=True):
        coverage=None if not include_coverage else ingest.store.one('''SELECT count(*) total,count(*) FILTER (WHERE coalesce(t.dr,'')<>'' OR EXISTS
            (SELECT 1 FROM import_analysis a WHERE a.audio_identity=s.digest AND a.method='resoneth-dr-v2'
            AND json_extract(a.result,'$.value') IS NOT NULL)) measured FROM tracks t LEFT JOIN sources s ON s.track_id=t.id''')
        return dict(coverage=coverage,job=dr_catalog.status(ingest),online=ingest.online())

    @api.get('/dr/{release}')
    def dr_results(release:str):return dr_catalog.results(ingest,release)
    @api.post('/dr/{release}/{action}')
    def dr_control(release:str,action:Literal['start','start_missing','remeasure','pause','resume','cancel']):
        return guarded(dr_catalog.control,ingest,release,action)
    @api.get('/artists')
    def artists(q:str=''):
        query='%'+q[:200]+'%'
        return [r['artist'] for r in ingest.store.all('SELECT DISTINCT artist FROM albums WHERE sort_text(artist) LIKE sort_text(?) ORDER BY sort_text(artist) LIMIT 30',(query,))]
    @api.get('/workspace')
    def workspace():
        return dict(sources=sources(),drafts=drafts(),jobs=jobs(),worker=ingest.diagnostics())

    @api.get('/status')
    def status():return ingest.diagnostics()
    @api.get('/drafts')
    def drafts():return ingest.list()
    @api.post('/drafts/{id}/profiles')
    def profile_query(id:str,body:ProfileQuery):
        return JSONResponse(ingest.profile_query(id,body),headers={'Cache-Control':'no-store'})
    @api.get('/drafts/{id}/profiles')
    def profiles(id:str):return guarded(ingest.profiles,id)
    @api.get('/drafts/{id}/artists')
    def artist_choices(id:str,revision:int):
        data=ingest.check(id,revision)['payload']
        with ingest.store.connect() as c:
            c.execute('BEGIN')
            rows=artist_match.suggestions(c,data)
            for row in rows:
                if len(row['options'])<2:continue
                for option in row['options']:
                    info=c.execute('''SELECT count(DISTINCT x.album_id),count(DISTINCT t.id),min(t.album)
                        FROM roles r JOIN tracks t ON t.id=r.track_id JOIN catalog x ON t.id=x.track_id
                        WHERE r.person=?''',(option['id'],)).fetchone()
                    option['hint']=f"Alba {info[0]} · skladby {info[1]} · {info[2] or 'bez alba'}"
            return rows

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
    @api.post('/drafts/{id}/discard')
    def discard(id:str,body:Discard):return guarded(ingest.discard,id,body)
    @api.post('/drafts/{id}/reload')
    def reload(id:str,body:Revision):return guarded(ingest.reload,id,body)
    @api.get('/genres')
    def genres():return ingest.store.all("SELECT DISTINCT main,sub FROM genre_map WHERE assigned=1 ORDER BY main,sub LIMIT 2000")
    @api.get('/progress')
    def progress():
        # One snapshot for global indicators. Never transfer draft, DR or IPC payloads.
        result={}
        rows=ingest.store.all("""SELECT 'scan' kind,id,state,scanned done,total,NULL file FROM jobs
            WHERE state IN ('running','cancelling')
            UNION ALL SELECT 'dr',NULL,json_extract(value,'$.state'),json_extract(value,'$.index'),json_extract(value,'$.total'),NULL
            FROM settings WHERE key=? AND json_extract(value,'$.state') IN ('running','paused')
            UNION ALL SELECT 'job',id,state,NULL,NULL,NULL FROM import_jobs
            WHERE state NOT IN ('completed','cancelled','rolled_back','failed')
            UNION ALL SELECT 'draft',id,state,json_array_length(payload,'$.pending_audio'),
            json_extract(payload,'$.analysis_total'),json_extract(payload,'$.analysis_request.files[#-1].source')
            FROM import_drafts WHERE state='analyzing'""",(dr_catalog.KEY,))
        for row in rows:
            kind=row['kind']
            if kind in ('scan','dr'):
                result[kind]=dict(done=row['done'],total=row['total'],state=row['state'])
            elif 'state' not in result:
                if kind=='job':
                    detail=ingest.job_detail(row['id'])
                    result.update(state=row['state'],job=row['id'],progress=detail.get('progress'),target=detail.get('target'))
                else:
                    total=row['total'] or 0
                    result.update(state='analyzing',draft=row['id'],progress=dict(
                        done=max(0,total-(row['done'] or 0)-1),total=total,file=row['file']) if total else None)
        return result

    @api.post('/drafts/{id}/cancel')
    def cancel(id:str,body:Revision):return guarded(ingest.cancel,id,body)
    @api.get('/jobs')
    def jobs():return ingest.store.all("SELECT * FROM import_jobs WHERE state NOT IN ('completed','cancelled','rolled_back') ORDER BY updated DESC LIMIT 100")
    @api.get('/sources')
    def sources():return [dict(id=x['id'],folders=list(x['folders']),state=x.get('cleanup',{}).get('state')) for x in ingest.pending_sources()]
    @api.post('/sources/{id}')
    def source_action(id:str,body:SourceAction):return guarded(ingest.source_action,id,body)
    @api.post('/jobs/{id}/cancel')
    def cancel_job(id:str,body:Confirm):return guarded(ingest.cancel_job,id,body)
    @api.post('/jobs/{id}/recovery')
    def recover(id:str,body:Confirm):return guarded(ingest.recover,id,body)
    @api.post('/jobs/{id}/cleanup')
    def cleanup(id:str,body:Confirm):raise HTTPException(409,'Použijte samostatnou kontrolu originálů.')
    @api.get('/jobs/{id}')
    def job(id:str):return guarded(ingest.job_detail,id)
    return api
