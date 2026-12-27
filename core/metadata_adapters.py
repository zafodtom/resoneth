"""Adapters return candidates, never confirm identities or write catalog data."""
from urllib.error import HTTPError
from fastapi import HTTPException
from .communication import Temporary
from .metadata_manager import Result
from . import providers, edition_evidence as evidence
from uuid import UUID

def discography(items,title,year):
    """Bounded, transient source preview. Never create owned album records."""
    lines=[]
    for item in items:
        name=item.get(title)
        if not isinstance(name,str) or not name.strip():
            continue
        stamp=str(item.get(year) or '')[:4]
        prefix=stamp+' · ' if stamp.isdigit() and len(stamp)==4 else ''
        line=prefix+name.strip()[:240]
        if line not in lines:
            lines.append(line)
        if len(lines)==100:
            break
    return Result('ready',{'discography':'\n'.join(lines)}) if lines else Result('missing')


def musicbrainz(operation, query):
    if operation=='test':
        data=request_json('MusicBrainz','https://musicbrainz.org/ws/2/artist',{'query':'artist:Coldplay','fmt':'json'},operation='Test připojení')
        if isinstance(data,Result): return data
        return Result('ready') if isinstance(data.get('artists'),list) else Result('invalid')
    try:
        if operation=='discography':
            key=str(UUID(query['external_id']))
            data=providers.request('release-group',artist=key,type='album',limit=100,inc='artist-credits')
            return discography([r for r in data['release-groups'] if any(
                credit.get('artist',{}).get('id')==key for credit in r.get('artist-credit',[]))],
                'title','first-release-date')
        if operation=='compare':
            key=str(UUID(query['external_id']))
            try:
                data=providers.request('release/'+key,inc='recordings+artist-credits+labels+isrcs+recording-level-rels+work-rels+work-level-rels+artist-rels')
            except HTTPException as exc:
                if exc.status_code!=422:raise
                # Relationship expansion can be unsupported or exceed response limits;
                # the ordinary release comparison must still work.
                data=providers.request('release/'+key,inc='recordings+artist-credits+labels')
            if data.get('id')!=key:
                return Result('invalid')
            return Result('ready',evidence.brainz_record(data))
        hits, unique = providers.search(operation, query)
        return Result('review', [dict(hit, unique=unique) for hit in hits]) if hits else Result('missing')
    except Temporary as exc:
        return Result('waiting' if exc.deferred else 'temporary', retry=exc.retry)
    except HTTPError as exc:
        if exc.code == 404:
            return Result('missing')
        if exc.code in (401, 403):
            return Result('auth')
        return Result('temporary')
    except HTTPException as exc:
        return Result('temporary' if exc.status_code >= 500 else 'invalid')
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return Result('invalid')

import json
from http.client import HTTPException as HTTPProtocolError
import time
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from .ambient import NoRedirect
from .communication import note, delay_for, error_name

def request_json(service, url, params, headers=None, operation='Hledání'):
    try:
        providers.reserve(service,operation)
    except Temporary as exc:
        return Result('waiting',retry=exc.retry)
    start = time.monotonic()
    try:
        req = Request(url+'?'+urlencode(params), headers={
            'User-Agent': providers.UA, 'Accept':'application/json', **(headers or {})})
        with build_opener(NoRedirect()).open(req, timeout=12) as response:
            raw = response.read(1048577)
            if len(raw)>1048576:
                raise ValueError('Response too large')
            data = json.loads(raw)
            if not isinstance(data,dict):
                raise ValueError('Invalid response')
            providers.recovered(service)
            note(service,operation,'OK',start,response.status,headers=getattr(response,'headers',None),agent=providers.UA)
            return data
    except HTTPError as exc:
        status = exc.code
        transient=status in (408,425,429) or status>=500
        value=(exc.headers or {}).get('Retry-After')
        retry=providers.failed(service,delay_for(value) if value else 0) if transient else 0
        if status==404:
            providers.recovered(service)
        exc.close()
        state = 'auth' if status in (401,403) else 'missing' if status==404 else 'temporary' if transient else 'invalid'
        note(service,operation,state,start,status,retry,headers=getattr(exc,'headers',None),agent=providers.UA)
        return Result(state,retry=retry)
    except (OSError,ValueError,HTTPProtocolError) as exc:
        retry=providers.failed(service)
        note(service,operation,error_name(exc),start,retry=retry,agent=providers.UA)
        return Result('temporary',retry=retry)
    finally:
        providers.release_slot(service)

def discogs(token):
    def search(kind, row):
        if not token:
            return Result('auth')
        if kind=='test':
            data=request_json('Discogs','https://api.discogs.com/oauth/identity',{}, {'Authorization':'Discogs token='+token},operation='Test připojení')
            if isinstance(data,Result): return data
            return Result('ready') if data.get('id') else Result('invalid')
        if kind=='discography':
            key=str(row['external_id'])
            if not key.isascii() or not key.isdigit():
                return Result('invalid')
            data=request_json('Discogs','https://api.discogs.com/artists/'+key+'/releases',
                              {'per_page':100,'sort':'year','sort_order':'asc'},
                              {'Authorization':'Discogs token='+token},operation='Diskografie')
            if isinstance(data,Result): return data
            return discography([x for x in data['releases'] if x.get('role')=='Main'],'title','year')
        if kind in ('detail','compare'):
            entity=row['kind']; key=str(row['external_id'])
            if entity not in ('artist','album','release') or not key.isascii() or not key.isdigit():
                return Result('invalid')
            endpoint={'artist':'artists','album':'masters','release':'releases'}[entity]
            data=request_json('Discogs','https://api.discogs.com/'+endpoint+'/'+key,{}, {'Authorization':'Discogs token='+token},operation='Načtení potvrzeného ID' if kind=='detail' else 'Porovnání skladeb')
            if isinstance(data,Result): return data
            if str(data.get('id'))!=key: return Result('invalid')
            if kind=='compare':
                return Result('ready',evidence.discogs_record(data))
            values={}
            def add(name,value,limit=6000):
                if isinstance(value,(str,int,float)) and str(value).strip(): values[name]=str(value).strip()[:limit]
            add('name',data.get('name') or data.get('title'))
            if entity=='artist':
                add('biography',data.get('profile'))
                add('members',', '.join(str(x.get('name','')).strip() for x in data.get('members',[]) if x.get('name')))
                add('realname',data.get('realname'))
            else:
                add('date',str(data.get('year') or ''))
                add('credits',', '.join(str(x.get('name','')).strip() for x in data.get('artists',[]) if x.get('name')))
                add('label',', '.join(str(x.get('name','')).strip() for x in data.get('labels',[]) if x.get('name')))
                if entity=='release':
                    values['_positions']=evidence.discogs_positions(data.get('tracklist') or [])
                add('genres',', '.join(str(x) for x in data.get('genres',[]) if x))
                add('styles',', '.join(str(x) for x in data.get('styles',[]) if x))
                add('listing','\n'.join(str(i+1)+'. '+str(x.get('title','')).strip()
                    for i,x in enumerate(data.get('tracklist',[])[:100]) if x.get('title')),12000)
            return Result('ready',values)
        if kind=='verify':
            entity=row['kind']; key=str(row['external_id'])
            if entity not in ('artist','album','release') or not key.isascii() or not key.isdigit():
                return Result('invalid')
            endpoint={'artist':'artists','album':'masters','release':'releases'}[entity]
            data=request_json('Discogs','https://api.discogs.com/'+endpoint+'/'+key,{}, {'Authorization':'Discogs token='+token})
            if isinstance(data,Result): return data
            return Result('ready') if str(data.get('id'))==key else Result('invalid')
        if kind not in ('artist','album','release'):
            return Result('missing')
        params = {'type':{'artist':'artist','album':'master','release':'release'}[kind], 'per_page':10}
        if kind=='artist':
            params['q']=row['artist']
        else:
            params.update(artist=row['album_artist'] or row['artist'],release_title=row['album'])
        data = request_json('Discogs','https://api.discogs.com/database/search',params,
                            {'Authorization':'Discogs token='+token})
        if isinstance(data,Result):
            return data
        try:
            hits=[]
            for x in data['results'][:10]:
                title=x['title']
                credit,separator,name=title.partition(' - ') if kind!='artist' else ('','',title)
                hits.append(dict(provider='Discogs',external_id=str(int(x['id'])),
                    name=name if separator else title,credit=credit if separator else '',
                    year=str(x.get('year') or ''),detail=" · ".join(str(v) for v in x.get('format') or [] if v) if isinstance(x.get('format'),list) else str(x.get('format') or ''),
                    catalog_number=str(x.get('catno') or '') if kind=='release' else ''))
        except (KeyError,TypeError,ValueError):
            return Result('invalid')
        return Result('review',hits) if hits else Result('missing')
    return search

def audiodb(kind,row):
    if kind=='discography':
        key=str(row['external_id'])
        if not key.isascii() or not key.isdigit():
            return Result('invalid')
        data=request_json('TheAudioDB','https://www.theaudiodb.com/api/v1/json/123/album.php',
                          {'i':key},operation='Diskografie')
        if isinstance(data,Result): return data
        return discography([x for x in data['album'] or [] if str(x.get('idArtist'))==key],
                           'strAlbum','intYearReleased')
    if kind=='test':
        data=request_json('TheAudioDB','https://www.theaudiodb.com/api/v1/json/123/search.php',{'s':'Coldplay'},operation='Test připojení')
        if isinstance(data,Result): return data
        return Result('ready') if isinstance(data.get('artists'),list) else Result('invalid')
    if kind=='detail':
        entity=row['kind']; key=str(row['external_id'])
        if entity not in ('artist','album','release') or not key.isascii() or not key.isdigit():
            return Result('invalid')
        is_artist=entity=='artist'
        endpoint='artist.php' if is_artist else 'album.php'
        data=request_json('TheAudioDB','https://www.theaudiodb.com/api/v1/json/123/'+endpoint,{'i' if is_artist else 'm':key},operation='Načtení potvrzeného ID')
        if isinstance(data,Result): return data
        items=data.get('artists' if is_artist else 'album') or []
        if isinstance(items,dict): items=[items]
        item=next((x for x in items if str(x.get('idArtist' if is_artist else 'idAlbum'))==key),None)
        if not isinstance(item,dict): return Result('missing')
        values={}
        def add(name,value,limit=6000):
            if isinstance(value,(str,int,float)) and str(value).strip(): values[name]=str(value).strip()[:limit]
        add('name',item.get('strArtist' if is_artist else 'strAlbum'))
        add('genre',item.get('strGenre'))
        add('style',item.get('strStyle'))
        if is_artist:
            add('biography',item.get('strBiographyEN') or item.get('strBiography'))
            add('origin',item.get('strCountry'))
            add('activity',item.get('strDisbanded') or item.get('intFormedYear'))
        else:
            add('date',item.get('intYearReleased'))
            add('credits',item.get('strArtist'))
            add('label',item.get('strLabel'))
            add('history',item.get('strDescriptionEN') or item.get('strDescription'))
        return Result('ready',values)
    if kind=='verify':
        entity=row['kind']; key=str(row['external_id'])
        if entity not in ('artist','album','release') or not key.isascii() or not key.isdigit():
            return Result('invalid')
        endpoint='artist.php' if entity=='artist' else 'album.php'
        data=request_json('TheAudioDB','https://www.theaudiodb.com/api/v1/json/123/'+endpoint,{'i' if entity=='artist' else 'm':key},operation='Ověření ID')
        if isinstance(data,Result): return data
        items=data.get('artists' if entity=='artist' else 'album') or []
        return Result('ready') if any(str(x.get('idArtist' if entity=='artist' else 'idAlbum'))==key for x in items) else Result('missing')
    if kind not in ('artist','album'):
        return Result('missing')
    endpoint = 'search.php' if kind=='artist' else 'searchalbum.php'
    params={'s':row['artist'] if kind=='artist' else row['album_artist'] or row['artist']}
    if kind=='album':
        params['a']=row['album']
    data=request_json('TheAudioDB','https://www.theaudiodb.com/api/v1/json/123/'+endpoint,params)
    if isinstance(data,Result):
        return data
    try:
        items=data['artists' if kind=='artist' else 'album'] or []
        hits=[dict(provider='TheAudioDB',external_id=str(int(x['idArtist' if kind=='artist' else 'idAlbum'])),
                   name=x['strArtist' if kind=='artist' else 'strAlbum'],
                   credit=x.get('strArtist') or '',year=str(x.get('intYearReleased') or ''))
              for x in items[:10]]
    except (KeyError,TypeError,ValueError):
        return Result('invalid')
    return Result('review',hits) if hits else Result('missing')



def itunes(operation,row):
    """Apple catalog mapping only; never request or return promotional artwork/audio."""
    base='https://itunes.apple.com'
    if operation=='test':
        data=request_json('iTunes',base+'/search',dict(term='Coldplay',media='music',entity='album',country='CZ',limit=1),operation='Test připojení')
        if isinstance(data,Result): return data
        return Result('ready') if isinstance(data.get('results'),list) else Result('invalid')
    if operation not in ('artist','album','release','verify','detail','compare'):
        return Result('missing')
    if operation in ('verify','detail','compare'):
        entity=row.get('kind')
        key=str(row.get('external_id',''))
        if entity not in ('artist','album','release') or not key.isascii() or not key.isdigit():
            return Result('invalid')
        is_artist=entity=='artist'
        params={'id':key,'country':'CZ'}
        if not is_artist:
            params.update(entity='song',limit=100)
        else:
            params.update(entity='album',limit=25)
        data=request_json('iTunes',base+'/lookup',params,operation='Ověření ID' if operation=='verify' else 'Porovnání skladeb' if operation=='compare' else 'Načtení potvrzeného ID')
        if isinstance(data,Result): return data
        items=data.get('results')
        if not isinstance(items,list): return Result('invalid')
        if is_artist:
            match=next((x for x in items if str(x.get('artistId'))==key and x.get('wrapperType')=='artist'),None)
        else:
            match=next((x for x in items if str(x.get('collectionId'))==key and x.get('wrapperType')=='collection'),None)
        if not isinstance(match,dict): return Result('missing')
        if operation=='verify': return Result('ready')
        if operation=='compare':
            return Result('ready',evidence.apple_record(match,items))
        values={}
        def add(name,value,limit=6000):
            if isinstance(value,(str,int,float)) and str(value).strip(): values[name]=str(value).strip()[:limit]
        if is_artist:
            add('name',match.get('artistName'))
            add('genre',match.get('primaryGenreName'))
        else:
            add('name',match.get('collectionName'))
            add('date',match.get('releaseDate','')[:10] if isinstance(match.get('releaseDate'),str) else '')
            add('credits',match.get('artistName'))
            add('genre',match.get('primaryGenreName'))
            add('track_count',match.get('trackCount'))
            tracks=[x for x in items if x.get('wrapperType')=='track' and x.get('collectionId')==match.get('collectionId')]
            if tracks:
                add('listing','\n'.join(str(x.get('discNumber') or 1)+'.'+str(x.get('trackNumber') or i+1)+' '+str(x.get('trackName','')).strip()
                    for i,x in enumerate(tracks) if x.get('trackName')),12000)
        return Result('ready',values)
    is_artist=operation=='artist'
    artist=str((row.get('artist') if is_artist else row.get('album_artist') or row.get('artist')) or '')
    album=str(row.get('album') or '')
    term=artist if is_artist else ' '.join(x for x in (artist,album) if x)
    params={'term':term,'media':'music','entity':'musicArtist' if is_artist else 'album','country':'CZ','limit':10}
    data=request_json('iTunes',base+'/search',params)
    if isinstance(data,Result): return data
    items=data.get('results')
    if not isinstance(items,list): return Result('invalid')
    hits=[]
    for item in items[:10]:
        if not isinstance(item,dict): continue
        if is_artist:
            if item.get('wrapperType')!='artist' or item.get('artistId') is None: continue
            hits.append(dict(provider='iTunes',external_id=str(item['artistId']),name=str(item.get('artistName') or ''),
                             detail=str(item.get('primaryGenreName') or ''),credit=str(item.get('artistName') or '')))
        else:
            if item.get('wrapperType')!='collection' or item.get('collectionId') is None: continue
            hits.append(dict(provider='iTunes',external_id=str(item['collectionId']),name=str(item.get('collectionName') or ''),
                             year=str(item.get('releaseDate',''))[:4],detail='Digitální vydání',
                             credit=str(item.get('artistName') or ''),count=item.get('trackCount')))
    return Result('review',hits) if hits else Result('missing')


def discogs_token():
    import os
    path=os.environ.get('RESONETH_DISCOGS_TOKEN_FILE','').strip()
    if path:
        try:
            with open(path,'rb') as handle:
                raw=handle.read(1025)
            if len(raw)>1024:
                return ''
            token=raw.decode('ascii').strip()
        except (OSError,ValueError):
            return ''
    else:
        token=os.environ.get('RESONETH_DISCOGS_TOKEN','').strip()
    return token if len(token)<=1024 and all(33<=ord(ch)<=126 for ch in token) else ''


def configured_manager(store=None):
    """Secrets supplied by Core environment, never by browser or catalog."""
    import os
    from .metadata_manager import MetadataManager
    adapters = {'MusicBrainz':musicbrainz,'iTunes':itunes}
    token = discogs_token()
    if token:
        adapters['Discogs'] = discogs(token)
    if os.environ.get('RESONETH_AUDIODB_ENABLED') == '1':
        adapters['TheAudioDB'] = audiodb
    rates={name:30 for name in adapters}
    rates['iTunes']=20
    manager=MetadataManager(adapters,rates,parallel_search=True)
    # Absence of an explicit preference means opt-out, including upgraded stores.
    if store is None or not store.one("SELECT 1 FROM settings WHERE key='provider-disabled:MusicBrainz' AND value='0'"):
        manager.adapters.pop('MusicBrainz',None)
    if store is not None:
        for name in ('Discogs','TheAudioDB','iTunes'):
            if store.one("SELECT 1 FROM settings WHERE key=? AND value='1'",('provider-disabled:'+name,)):
                manager.adapters.pop(name,None)
    return manager
