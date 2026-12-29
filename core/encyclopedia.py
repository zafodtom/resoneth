"""Private articles, local lyrics and opt-in MusicBrainz core data."""
import json
import hashlib
import re
import secrets
import threading
from .discovery import CACHEABLE_DISCOGS, available_fields
import time
from pathlib import PurePosixPath
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import JSONResponse
from protocol.messages import media_path
from .providers import request, search, lyrics
from .discovery import record_field, external, image_key, clear_extra, enrich, enrich_wikidata, REVIEW
from .metadata_adapters import configured_manager
from .models import Model
from . import selection
from pydantic import Field
from .catalog import identity, key as name_key

KINDS={'artist':'artist','album':'release-group','release':'release','track':'recording'}
Kind=Literal['artist','album','release','track']
FIELDS={
    'artist':('biography','origin','members','activity','discography','dates','genres','relationships','website','facts'),
    'album':('history','date','credits','description','genres','producer','label','awards'),
    'release':('history','date','label','producer','credits','country','catalogue','barcode','edition','remaster','mastering'),
    'track':('authors','performers','versions','lyrics','translation','line_map','history','meaning','date','genres','credits')
}


def lookup(kind,mbid):
    endpoint=KINDS[kind]
    inc={'artist':'release-groups+artist-rels','release':'labels+artist-credits+artist-rels+recordings+release-groups','album':'artist-credits','track':'artist-credits+artist-rels+work-rels+work-level-rels'}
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
        relations=row.get('relations',[])
        def names(rels,types):
            return ', '.join(dict.fromkeys(r['artist']['name'] for r in rels if r.get('artist') and r.get('type') in types))
        if kind=='artist':
            data['members']=names([r for r in relations if r.get('direction')=='backward'],{'member of band'})
        if kind=='release':
            data['barcode']=row.get('barcode')
            data['country']=row.get('country')
            data['catalogue']=', '.join(x['catalog-number'] for x in row.get('label-info',[]) if x.get('catalog-number'))
            data['listing']='\n'.join(str(m.get('position',1))+'.'+str(t['position'])+' '+t['title']
                                     for m in row.get('media',[]) for t in m.get('tracks',[]))
            data['producer']=names(relations,{'producer','executive producer'})
        if kind=='track':
            data['performers']=names(relations,{'instrument','vocal','performer','conductor'}) or data['credits']
            data['authors']=names([w for r in relations for w in r.get('work',{}).get('relations',[])],
                                  {'writer','composer','lyricist'})
        if not isinstance(data['name'],str) or not data['name'].strip():
            raise ValueError()
        return {k:v for k,v in data.items() if isinstance(v,str) and v.strip()}
    except (OSError,ValueError,TypeError,KeyError,AttributeError,IndexError):
        raise HTTPException(502,'MusicBrainz nedostupný nebo neplatné ID') from None


def local_lyrics(root,path,sidecars=True):
    for suffix in ('.lrc','.txt') if sidecars else ():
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
    language:str=Field(default='cs',pattern=r'^[a-z]{2,3}(-[A-Za-z0-9]{2,8})?$')
    data:dict[str,str]
    revision:float=0
    stamp:str|None=None


class Refresh(Model):
    enabled:bool


class Match(Model):
    mbid:UUID
    confirm:float=0


class CacheSelection(Model):
    titles: list[str] = Field(default_factory=list,max_length=200)
    token: str
    fields: list[str]


def router(store,music,manager=None):
    api=APIRouter(prefix='/api/v1/info')
    manager=manager or configured_manager(store)

    def require_mb():
        if 'MusicBrainz' not in manager.adapters:
            raise HTTPException(409,'MusicBrainz je vypnutý.')

    @api.get('/resolve')
    def resolve(kind:Literal['artist','album','release'],value:str):
        if kind=='artist' and value.startswith('person:'):
            person=value[7:]
            row=store.one("""SELECT 'person-'||person track,i.album_id release_id FROM roles r
                JOIN identities i ON i.track_id=r.track_id WHERE person=? AND role IN ('artist','album_artist')
                ORDER BY r.track_id LIMIT 1""",(person,))
        elif kind=='artist':
            variants=store.one("""SELECT count(DISTINCT r.person) n FROM roles r JOIN tracks t ON t.id=r.track_id
                WHERE (r.role='artist' AND t.artist=? OR r.role='album_artist' AND t.album_artist=?) AND r.position=0""",(value,value))
            if variants['n']>1:
                raise HTTPException(409,'Více identit stejného jména. Otevřete profil u konkrétní skladby.')
            row=store.one("""SELECT CASE WHEN t.artist=? THEN id ELSE 'credit-'||id END track,i.release_id
                FROM tracks t JOIN identities i ON i.track_id=t.id
                WHERE t.artist=? OR t.album_artist=? ORDER BY t.artist=? DESC,t.id LIMIT 1""",(value,)*4)
        else:
            row=store.one("SELECT track_id track,release_id FROM identities WHERE album_id=? ORDER BY track_id LIMIT 1",(value,))
            if not row:
                ids=store.all('''SELECT DISTINCT m.album_id FROM album_migration m JOIN albums a ON a.id=m.album_id
                    WHERE m.old_album=? OR m.old_release=? LIMIT 2''',(value,value))
                if len(ids)>1:raise HTTPException(409,'Původní odkaz zahrnuje více alb. Vyberte konkrétní složku.')
                if ids:row=store.one('SELECT track_id track,release_id FROM identities WHERE album_id=? ORDER BY track_id LIMIT 1',(ids[0]['album_id'],))
        if not row:
            raise HTTPException(409,'Pro tento záznam je potřeba dokončit indexaci.')
        return row

    def context(track,kind):
        if track.startswith('person-') and kind=='artist':
            person=track[7:]
            if not store.one("SELECT 1 FROM contributors WHERE id=?",(person,)):
                raise HTTPException(404)
            return person,None
        if track.startswith('credit-') and kind=='artist':
            role=store.one("SELECT person FROM roles WHERE track_id=? AND role='album_artist' AND position=0",(track[7:],))
            if role and not store.one("SELECT 1 FROM roles WHERE track_id=? AND role='album_artist' AND position=1",(track[7:],)):
                return role['person'],None
            row=store.one('SELECT album_artist FROM tracks WHERE id=?',(track[7:],))
            if not row or not row['album_artist']:
                raise HTTPException(404)
            name=name_key(row['album_artist'])
            saved=store.one('SELECT artist_id FROM artist_names WHERE name=?',(name,))
            return saved['artist_id'] if saved else identity('artist',name),None
        row=store.one("""SELECT t.path,t.id,i.artist_id,i.album_id,i.release_id,t.artist,t.album
            FROM tracks t JOIN identities i ON i.track_id=t.id WHERE t.id=?""",(track,))
        if not row:
            raise HTTPException(409,'Spusťte indexaci knihovny')
        if (kind=='artist' and not row['artist'].strip()) or (kind=='album' and not row['album'].strip()):
            raise HTTPException(409,'Nejdříve doplňte metadata')
        return row['id' if kind=='track' else kind+'_id'],row['path']

    selection.register(api,store,context,lookup,KINDS,manager)

    def allowed(kind,entity,hits):
        rejected={x['external_id'] for x in store.all("SELECT external_id FROM external_links WHERE kind=? AND entity=? AND provider='MusicBrainz' AND state='rejected'",(kind,entity))}
        return [h for h in hits if h.get('mbid') not in rejected]

    @api.post('/{track}/{kind}/search')
    def find(track:str,kind:Kind,q:str=""):
        require_mb()
        context(track,kind)
        row=store.one('SELECT title,artist,album,album_artist FROM tracks WHERE id=?',(track.removeprefix('credit-'),))
        if track.startswith('credit-'):
            row['artist']=row['album_artist']
        if q.strip():
            row[{"artist":"artist","track":"title"}.get(kind,"album")]=q.strip()[:200]
        return allowed(kind,context(track,kind)[0],external(search,kind,row)[0])

    @api.post('/{track}/{kind}/wikidata-search')
    def find_wikidata(track:str,kind:Literal['artist','album','track'],q:str=''):
        context(track,kind)
        from .providers import wikidata_candidates
        row=store.one('SELECT artist,album,album_artist,title FROM tracks WHERE id=?',(track.removeprefix('credit-'),))
        name=(row['album_artist'] if track.startswith('credit-') else row['artist']) if kind=='artist' else row['album']
        return JSONResponse(external(wikidata_candidates,q.strip()[:200] or (row['title'] if kind=='track' else name),kind),headers={'Cache-Control':'no-store'})

    @api.post('/{track}/{kind}/wikidata-confirm/{qid}')
    def confirm_wikidata(track:str,kind:Literal['artist','album'],qid:str):
        entity,_=context(track,kind)
        from .providers import wikidata_entity
        external(wikidata_entity,qid)
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            old=c.execute("SELECT external_id FROM external_links WHERE kind=? AND entity=? AND provider='Wikidata' AND state='manual'",(kind,entity)).fetchone()
            if old and old[0]!=qid:
                raise HTTPException(409,'Již potvrzená identita se nesmí automaticky přepsat.')
            c.execute("INSERT OR REPLACE INTO external_links VALUES(?,?,'Wikidata',?,'manual',?)",(kind,entity,qid,time.time()))
        return {'message':enrich_wikidata(store,kind,entity)}

    @api.post('/{track}/track/lyrics')
    def online(track:str):
        context(track,'track')
        row=store.one('SELECT title,artist,album,duration FROM tracks WHERE id=?',(track,))
        return JSONResponse(external(lyrics,row),headers={'Cache-Control':'no-store'})

    @api.post('/{track}/{kind}/enrich')
    def download(track:str,kind:Literal['artist','album','release']):
        entity,_=context(track,kind)
        if kind!='release' and not store.one("SELECT 1 FROM external_links WHERE kind=? AND entity=? AND provider='Wikidata' AND state='manual'",(kind,entity)):
            require_mb()
        return {'message':enrich(store,kind,entity)}

    @api.post('/{track}/artist/discography')
    def artist_discography(track:str):
        entity,_=context(track,'artist')
        def identities(c):
            ids={r['provider']:r['external_id'] for r in c.execute("""SELECT provider,external_id
                FROM external_links WHERE kind='artist' AND entity=? AND state IN ('manual','automatic')
                AND provider IN ('Discogs','TheAudioDB')""",(entity,))}
            row=c.execute("SELECT data FROM articles WHERE kind='artist' AND entity=? AND source='MusicBrainz'",(entity,)).fetchone()
            if row:
                ids['MusicBrainz']=json.loads(row[0])['mbid']
            return ids
        with store.connect() as c:
            ids=identities(c)
        bases={'Discogs':'https://www.discogs.com/artist/','MusicBrainz':'https://musicbrainz.org/artist/',
               'TheAudioDB':'https://www.theaudiodb.com/artist/'}
        sources=[]
        for provider,base in bases.items():
            key=ids.get(provider)
            if not key or provider not in manager.adapters:
                continue
            if provider=='MusicBrainz':
                try:
                    if str(UUID(key))!=key:
                        continue
                except (ValueError,TypeError,AttributeError):
                    continue
            elif not key.isascii() or not key.isdigit():
                continue
            result=manager.attempt(provider,'discography',dict(kind='artist',external_id=key))
            if context(track,'artist')[0]!=entity:
                raise HTTPException(409,'Výběr se změnil.')
            with store.connect() as c:
                c.execute('BEGIN IMMEDIATE')
                if identities(c)!=ids:
                    raise HTTPException(409,'Propojení se změnilo. Obnovte detail.')
                if result.state in ('ready','missing'):
                    record_field(c,'artist',entity,provider,'discography',result.state)
            entry=dict(provider=provider,external_id=key,state=result.state,url=base+key,retry=result.retry)
            sources.append(entry)
            if result.state=='ready':
                entry['data']=result.value
                break
        return JSONResponse({'sources':sources},headers={'Cache-Control':'no-store'})

    # Keep only a bounded set of short-lived, eligible facts inside this Core process.
    previews={}
    preview_lock=threading.Lock()

    version=selection.version

    def stamp_for(c,kind,entity):
        data=json.dumps([entity,version(c,kind,entity)])
        return hashlib.sha256(data.encode()).hexdigest()

    @api.post('/{track}/{kind}/external/select')
    def select_fields(track:str,kind:Literal['artist','album','release'],body:CacheSelection):
        with preview_lock:
            preview=previews.pop(body.token,None)
        if not preview or preview[0]<=time.time() or preview[1:3]!=(track,kind):
            raise HTTPException(409,'Obnovte náhled.')
        expires,_,_,entity,link,stamp,facts,pairs,provider=preview
        if (not body.fields and not body.titles) or not set(body.fields)<=facts.keys() or not set(body.titles)<=pairs.keys():
            raise HTTPException(422,'Neplatný výběr polí.')
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            current=context(track,kind)[0]
            linked=c.execute("""SELECT 1 FROM external_links WHERE kind=? AND entity=? AND provider=?
                AND external_id=? AND state IN ('manual','automatic')""",(kind,entity,provider,link)).fetchone()
            if current!=entity or not linked or version(c,kind,entity)!=stamp or provider not in manager.adapters:
                raise HTTPException(409,'Údaje se změnily. Obnovte náhled.')
            for track_id in set(body.titles):
                pair=pairs[track_id]
                row=c.execute("""SELECT t.title,t.disc,t.track,
                    (SELECT updated FROM edits WHERE track_id=t.id AND field='title')
                    FROM tracks t JOIN catalog x ON x.track_id=t.id WHERE t.id=? AND x.release_id=?""",
                    (track_id,entity)).fetchone()
                if not row or (row[0],row[1] or 1,row[2],row[3])!=(pair['before'],pair['disc'],pair['track'],pair['edited']):
                    raise HTTPException(409,'Skladba se změnila. Obnovte náhled.')
                c.execute("INSERT OR REPLACE INTO edits VALUES(?, 'title', ?)",
                          (track_id,time.time()))
                c.execute("UPDATE tracks SET title=? WHERE id=?",(pair['after'],track_id))
                selection.clear_field(c,'track',track_id,'und','name')
                c.execute("""INSERT OR REPLACE INTO selected_facts VALUES('track',?,'Discogs',?,'name',?,?)""",
                          (track_id,link,pair['after'],time.time()))
            for field in set(body.fields):
                selection.clear_field(c,kind,entity,'und',field)
                c.execute("""INSERT INTO selected_facts VALUES(?,?,?,?,?,?,?)
                    ON CONFLICT(kind,entity,provider,field) DO UPDATE SET
                    external_id=excluded.external_id,value=excluded.value,updated=excluded.updated""",
                    (kind,entity,provider,link,field,facts[field],time.time()))
        return {'ok':True}

    @api.post('/{track}/{kind}/external')
    def external_details(track:str,kind:Literal['artist','album','release'],body:dict|None=None):
        entity,_=context(track,kind)
        links=store.all("""SELECT provider,external_id FROM external_links
            WHERE kind=? AND entity=? AND state IN ('manual','automatic')
            AND provider IN ('Discogs','TheAudioDB','iTunes') ORDER BY provider""",(kind,entity))
        if body and 'providers' in body:
            names=body['providers']
            if not isinstance(names,list) or any(x not in ('Discogs','TheAudioDB','iTunes') for x in names):
                raise HTTPException(422,'Neplatný výběr zdrojů.')
            links=[link for link in links if link['provider'] in names]
        sources=[]
        endpoints={
            ('Discogs','artist'):'artist',('Discogs','album'):'master',('Discogs','release'):'release',
            ('TheAudioDB','artist'):'artist',('TheAudioDB','album'):'album',('TheAudioDB','release'):'album',
            ('iTunes','artist'):'lookup',('iTunes','album'):'lookup',('iTunes','release'):'lookup'
        }
        requests=[(link['provider'],'detail',dict(kind=kind,external_id=link['external_id']))
                  for link in links if link['provider'] in manager.adapters
                  and link['external_id'].isascii() and link['external_id'].isdigit()]
        with store.connect() as c:
            stamp=version(c,kind,entity)
        responses=iter(manager.independent(requests))
        requested={(name,query['external_id']) for name,_,query in requests}
        if context(track,kind)[0]!=entity:
            raise HTTPException(409,'Výběr se změnil. Obnovte detail.')
        for link in links:
            provider=link['provider']; external_id=link['external_id']
            if not external_id.isascii() or not external_id.isdigit():
                sources.append(dict(provider=provider,external_id=external_id,state='invalid'))
                continue
            url=('https://www.discogs.com/'+endpoints[(provider,kind)]+'/'+external_id if provider=='Discogs' else 'https://www.theaudiodb.com/'+endpoints[(provider,kind)]+'/'+external_id if provider=='TheAudioDB' else 'https://itunes.apple.com/lookup?id='+external_id)
            if (provider,external_id) not in requested:
                sources.append(dict(provider=provider,external_id=external_id,state='disabled',url=url))
                continue
            _,result=next(responses)
            if not store.one("SELECT 1 FROM external_links WHERE kind=? AND entity=? AND provider=? AND external_id=? AND state IN ('manual','automatic')",(kind,entity,provider,external_id)):
                continue
            entry=dict(provider=provider,external_id=external_id,state=result.state,url=url,retry=result.retry)
            if result.state=='ready' and isinstance(result.value,dict):
                entry['data']={k:v for k,v in result.value.items() if k!='_positions'}
                if provider in ('Discogs','iTunes','TheAudioDB'):
                    artist_fields={'Discogs':{'name','realname','members','biography'},
                        'TheAudioDB':{'name','genres','styles','origin','activity','biography'},'iTunes':{'name','genres'}}
                    album_fields={'Discogs':(CACHEABLE_DISCOGS-{'listing'}) | {'genres','styles'},
                        'TheAudioDB':{'name','date','genres','styles','history','credits','label'},
                        'iTunes':{'name','genres','date','credits'}}
                    fields=artist_fields if kind=='artist' else album_fields
                    eligible=fields[provider]
                    entry['unsupported']=sorted(set.union(*(set(v) for v in fields.values()))-eligible)
                    entry['data']={{'genre':'genres','style':'styles'}.get(k,k):v for k,v in entry['data'].items()}
                    entry['missing']=sorted(eligible-entry['data'].keys())
                    facts={k:v[:12000] for k,v in entry['data'].items()
                           if k in eligible and isinstance(v,str) and v.strip()}
                    pairs={}
                    if kind=='release' and result.value.get('_positions'):
                        from .edition_evidence import compare_titles
                        with store.connect() as c:
                            entry['tracks']=compare_titles(c,entity,result.value['_positions'])
                        pairs={p['id']:p for p in entry['tracks'] if p['after']!=p['before']}
                    if facts or pairs:
                        now=time.time()
                        token=secrets.token_urlsafe(24)
                        with preview_lock:
                            while previews and (len(previews)>=64 or next(iter(previews.values()))[0]<=now):
                                previews.pop(next(iter(previews)))
                            previews[token]=(now+300,track,kind,entity,external_id,stamp,facts,pairs,provider)
                        entry.update(token=token,eligible=sorted(facts))
            sources.append(entry)
        return JSONResponse({'sources':sources},headers={'Cache-Control':'no-store'})

    @api.get('/{track}/photo/local')
    def photo(track:str):
        entity,path=context(track,'artist')
        ref=store.one('SELECT value FROM settings WHERE key=?',('selected-media:'+entity,))
        if ref:
            try:
                raw=selection.media_file(store.path,ref['value']).read_bytes()
                return Response(raw,media_type='image/jpeg',headers={'Cache-Control':'private, no-cache'})
            except (OSError,ValueError):
                pass
        try:
            if not path:
                raise ValueError()
            file=media_path(music,str(PurePosixPath(path).with_name('artist.jpg')))
            with file.open('rb') as src:
                raw=src.read(4194305)
            if raw.startswith(b'\xff\xd8\xff') and len(raw)<=4194304:
                return Response(raw,media_type='image/jpeg',headers={'X-Content-Type-Options':'nosniff'})
        except (OSError,ValueError):
            pass
        entity,_=context(track,'artist')
        saved=store.one('SELECT value FROM settings WHERE key=?',(image_key('artist',entity),))
        if saved:
            return Response(saved['value'],media_type='image/jpeg',headers={'Cache-Control':'private, no-cache'})
        raise HTTPException(404)

    def auto_key(kind,entity):
        return f'info-refresh:{kind}:{entity}'

    @api.put('/{track}/{kind}/refresh')
    def configure(track:str,kind:Kind,body:Refresh):
        entity,_=context(track,kind)
        key=auto_key(kind,entity)
        if body.enabled:
            raise HTTPException(409,'Použijte ruční aktualizaci.')
        store.execute('DELETE FROM settings WHERE key=?',(key,))
        return {'enabled':False}

    @api.get('/{track}/{kind}')
    def article(track:str,kind:Kind):
        entity,path=context(track,kind)
        with store.connect() as c:
            stamp=stamp_for(c,kind,entity)
        rows=store.all("""SELECT source,language,updated,data FROM articles WHERE kind=? AND entity=?
            AND source!='pending' ORDER BY source='manual' DESC,source='selected' DESC,language='cs' DESC,updated DESC""",(kind,entity))
        prefix=f'provenance:{kind}:{entity}:'
        provenance={r['key'][len(prefix):]:json.loads(r['value']) for r in store.all(
            'SELECT key,value FROM settings WHERE key GLOB ?', (prefix+'*',))}
        for r in rows:
            r['data']=json.loads(r['data'])
            for field in r['data']:
                if field not in ('mbid','matched','wiki','notes','external'):
                    provenance.setdefault(r['language']+':'+field,selection.legacy_origin(r['source'],r['data'],field,r['updated']))
        credit=store.one('SELECT value FROM settings WHERE key=?',(image_key(kind,entity)+':credit',))
        if 'und:photo' in provenance:
            meta=provenance['und:photo']
            credit={'value':json.dumps(dict(meta['credit'],updated=meta['fetched']))}
        candidates=store.one('SELECT value FROM settings WHERE key=?',(REVIEW+entity,)) if kind=='release' else None
        local=store.all("""SELECT t.title,t.track,t.disc,t.duration,t.album,t.album_artist,c.year
            FROM tracks t JOIN catalog c ON t.id=c.track_id WHERE c.release_id=?
            ORDER BY t.disc,t.track,t.id""",(entity,)) if kind=='release' else []
        external_ids=store.all("""SELECT provider,external_id,state FROM external_links
            WHERE kind=? AND entity=? AND state IN ('manual','automatic') AND provider IN ('Discogs','TheAudioDB','iTunes','Wikidata','MusicBrainz')
            ORDER BY provider""",(kind,entity))
        selected=store.all("""SELECT provider,external_id,field,value,updated FROM selected_facts
            WHERE kind=? AND entity=? ORDER BY field""",(kind,entity))
        for fact in selected:
            provenance.setdefault('und:'+fact['field'],dict(source=fact['provider'],external_id=fact['external_id'],
                                                          updated=fact['updated'],origin='external'))
        # A temporary provider response is never a fallback for a cleared catalogue field.
        cached_fields=store.all("SELECT provider,field,value,updated,expires FROM external_fields WHERE kind=? AND entity=? AND provider='Discogs' AND state='ready' AND value IS NOT NULL AND expires>? AND NOT EXISTS (SELECT 1 FROM suppressed_fields b WHERE b.kind=external_fields.kind AND b.entity=external_fields.entity AND b.field=external_fields.field) ORDER BY field",(kind,entity,time.time()))
        identity_row=store.one('SELECT release_id FROM identities WHERE track_id=?',(track.removeprefix('credit-'),))
        with store.connect() as c:
            if stamp_for(c,kind,entity)!=stamp:
                raise HTTPException(409,'Záznam se během načítání změnil. Obnovte detail.')
        return dict(stamp=stamp,release_id=identity_row['release_id'] if identity_row else None,musicbrainz='MusicBrainz' in manager.adapters,selected_fields=selected,cached_fields=cached_fields,rows=rows,local=local,candidates=allowed(kind,entity,json.loads(candidates['value'])) if candidates else [],automatic=False,provenance=provenance,credit=json.loads(credit['value']) if credit else None,
                    external_ids=external_ids,lyrics=local_lyrics(music,path) if kind=='track' else None)

    @api.put('/{track}/{kind}')
    def save(track:str,kind:Kind,body:Article):
        entity,_=context(track,kind)
        if {'translation','line_map'} & body.data.keys() and (kind!='track' or body.language!='cs'):
            raise HTTPException(422,'Překlad patří do české varianty skladby.')
        mapping=body.data.get('line_map','').strip()
        if mapping:
            numbers=re.split(r'[,\s]+',mapping)
            if len(numbers)!=len(body.data.get('translation','').split('\n')) or not all(
                    re.fullmatch('[0-9]{1,5}',n) for n in numbers):
                raise HTTPException(422,'Zadejte jedno číslo pro každý řádek překladu.')
        if any(k not in (*FIELDS[kind],'notes','external','name','realname','styles','genres','listing') or len(v)>65536 for k,v in body.data.items()):
            raise HTTPException(422,'Neplatný obsah')
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if context(track,kind)[0]!=entity:
                raise HTTPException(409,'Identita se změnila.')
            args=(kind,entity,'manual',body.language)
            old=c.execute('SELECT updated FROM articles WHERE kind=? AND entity=? AND source=? AND language=?',args).fetchone()
            if body.stamp is not None:
                if body.stamp!=stamp_for(c,kind,entity):
                    raise HTTPException(409,'Novější zápis. Znovu otevřete detail.')
            else:
                if (old[0] if old else 0)!=body.revision:
                    raise HTTPException(409,'Novější zápis. Znovu otevřete detail.')
                protected={r[0] for r in c.execute("SELECT field FROM suppressed_fields WHERE kind=? AND entity=? AND language=?",(kind,entity,body.language))}
                if body.language=='und':
                    protected.update(r[0] for r in c.execute("SELECT field FROM selected_facts WHERE kind=? AND entity=?",(kind,entity)))
                for row in c.execute("SELECT data FROM articles WHERE kind=? AND entity=? AND language=? AND source NOT IN ('manual','pending')",(kind,entity,body.language)):
                    protected.update(json.loads(row[0]))
                if protected.intersection(body.data):
                    raise HTTPException(409,'Změna importovaných údajů vyžaduje aktuální náhled.')
            prior=c.execute("SELECT data FROM articles WHERE kind=? AND entity=? AND source=? AND language=?",args).fetchone()
            data=json.loads(prior[0]) if prior else {}
            for field,value in body.data.items():
                selection.clear_field(c,kind,entity,body.language,field,modified=bool(value.strip()))
                if not value.strip():
                    data.pop(field,None)
                    c.execute('INSERT OR IGNORE INTO suppressed_fields VALUES(?,?,?,?)',(kind,entity,body.language,field))
                else:
                    data[field]=value.strip()
            if body.data:
                c.execute("INSERT OR REPLACE INTO articles VALUES(?,?,?,?,?,?)",(*args,time.time(),json.dumps(data)))
        return {'ok':True}

    matches={}

    @api.delete('/{track}/{kind}/match')
    def discard(track:str,kind:Kind,body:Match):
        entity,_=context(track,kind)
        with preview_lock:
            old=matches.get((kind,entity))
            if old and old[:2]==(body.confirm,str(body.mbid)):
                del matches[kind,entity]
        return {'ok':True}

    @api.post('/{track}/{kind}/match')
    def match(track:str,kind:Kind,body:Match):
        require_mb()
        entity,_=context(track,kind)
        mbid=str(body.mbid)
        if not body.confirm:
            with store.connect() as c:
                prior=version(c,kind,entity)
            data=lookup(kind,mbid)
            stamp=time.time()
            with preview_lock:
                if len(matches)>=64:
                    matches.pop(next(iter(matches)))
                matches[kind,entity]=(stamp,mbid,prior,data)
            return dict(data=data,confirm=stamp)
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            with preview_lock:
                old=matches.get((kind,entity))
                if not old or old[:2]!=(body.confirm,mbid) or time.time()-old[0]>300 or old[2]!=version(c,kind,entity):
                    raise HTTPException(409,'Obnovte náhled')
                del matches[kind,entity]
            if c.execute("SELECT 1 FROM external_links WHERE kind=? AND entity=? AND provider='MusicBrainz' AND external_id=? AND state='rejected'",(kind,entity,mbid)).fetchone():
                raise HTTPException(409,'Nejprve obnovte odmítnuté kandidáty.')
            c.execute("DELETE FROM external_fields WHERE kind=? AND entity=? AND provider='MusicBrainz' AND field='automatic_check'",(kind,entity))
            c.execute("DELETE FROM external_links WHERE kind=? AND entity=? AND provider='MusicBrainz' AND state!='rejected'",(kind,entity))
            c.execute("INSERT INTO external_links VALUES(?,?,'MusicBrainz',?,'manual',?)",(kind,entity,mbid,time.time()))
            previous=c.execute("SELECT data FROM articles WHERE kind=? AND entity=? AND source='MusicBrainz'",(kind,entity)).fetchone()
            if previous and json.loads(previous[0])['mbid']!=mbid:
                clear_extra(c,kind,entity)
            if kind=='release':
                c.execute('DELETE FROM settings WHERE key=?',(REVIEW+entity,))
            c.execute("DELETE FROM settings WHERE key=?",(auto_key(kind,entity),))
            c.execute("DELETE FROM articles WHERE kind=? AND entity=? AND source='pending'",(kind,entity))
            c.execute("INSERT OR REPLACE INTO articles VALUES(?,?,'MusicBrainz','und',?,?)",
                      (kind,entity,body.confirm,json.dumps(available_fields(c,kind,entity,'und',old[3]))))
        return {'ok':True}
    return api
