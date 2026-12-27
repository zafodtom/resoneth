"""Outbound requests for the opt-in encyclopedia. Never accept client URLs."""
import base64
import math
from http.client import HTTPException as HTTPProtocolError
from .communication import note, Temporary, delay_for, error_name
import html
import json
import re
import threading
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import build_opener, Request
from uuid import UUID

from fastapi import HTTPException
from .ambient import NoRedirect
from .management import normalize

UA = 'Resoneth/0.9 (https://github.com/zafodtom/resoneth)'
_gate = threading.Lock()
_next = {}
_cooldown = {}
_failures = {}
_active = set()
BACKOFF = (15, 30, 120, 300, 900)
INTERVALS = {'MusicBrainz':2.0, 'Discogs':2.0, 'TheAudioDB':2.0, 'iTunes':3.0}
LEGACY = ('MusicBrainz','Wikidata','Wikipedia','Commons','Cover Art Archive','LRCLIB')


def transport_status(rows):
    """Combine the logical operation and HTTP gates, without counting an error twice."""
    states={row['provider']:dict(row) for row in rows}
    with _gate:
        now=time.monotonic()
        for service in dict.fromkeys((*states,*LEGACY)):
            row=states.setdefault(service,dict(provider=service,disabled=False,active=False,failures=0,retry=0))
            row['active'] |= service in _active
            row['failures']=max(row['failures'],_failures.get(service,0))
            row['retry']=max(row['retry'],_next.get(service,0)-now,_cooldown.get(service,0)-now)
    return list(states.values())


def failed(service, minimum=0):
    with _gate:
        count=_failures.get(service,0)+1
        _failures[service]=count
        now=time.monotonic()
        delay=max(BACKOFF[min(count-1,len(BACKOFF)-1)],minimum,math.ceil(_cooldown.get(service,0)-now))
        _cooldown[service]=now+delay
        return delay


def recovered(service):
    with _gate:
        _failures.pop(service,None)
        _cooldown.pop(service,None)


def release_slot(service):
    with _gate:
        _active.discard(service)



def describe(parts):
    if parts.netloc=='musicbrainz.org':
        tokens=parts.path.strip('/').split('/')
        kind=tokens[2] if len(tokens)>2 else ''
        label={'release':'vydání','artist':'interpret','recording':'skladba','release-group':'album'}.get(kind,'údaje')
        return 'MusicBrainz',('Detail · ' if len(tokens)>3 else 'Hledání · ')+label
    return {'www.wikidata.org':('Wikidata','Propojení'),
            'cs.wikipedia.org':('Wikipedia','Článek CS'),'en.wikipedia.org':('Wikipedia','Článek EN'),
            'commons.wikimedia.org':('Commons','Licence fotografie'),
            'upload.wikimedia.org':('Commons','Fotografie'),
            'lrclib.net':('LRCLIB','Text skladby')}.get(parts.netloc,('Cover Art Archive','Obal'))


def reserve(service,operation):
    while True:
        with _gate:
            now=time.monotonic()
            delay=_cooldown.get(service,0)-now
            if delay>0:
                retry=math.ceil(delay)
                note(service,operation,'Čekání v Core',retry=retry)
                raise Temporary(service,'Čekání v Core',retry,deferred=True)
            if service in _active:
                raise Temporary(service,'Probíhá jiný požadavek',max(1,math.ceil(_next.get(service,0)-now)),deferred=True)
            delay=_next.get(service,0)-now
            if delay<=0:
                _next[service]=now+INTERVALS.get(service,1.15)
                _active.add(service)
                return
        time.sleep(delay)


def fetch(url, limit=1024*1024, archive=False):
    for _ in range(5):
        parts=urlsplit(url)
        host=parts.netloc
        if archive:
            allowed=re.fullmatch(r'coverartarchive\.org|(?:[a-z0-9-]+\.)*archive\.org',host)
        else:
            allowed=host in ('musicbrainz.org','lrclib.net','www.wikidata.org','cs.wikipedia.org',
                             'en.wikipedia.org','commons.wikimedia.org','upload.wikimedia.org')
        service,op=describe(parts)
        if parts.scheme!='https' or not allowed:
            note(service,op,'Nepovolený cíl')
            raise ValueError('Unexpected host')
        reserve(service,op)
        start=time.monotonic()
        try:
            req=Request(url,headers={'User-Agent':UA})
            with build_opener(NoRedirect()).open(req,timeout=12) as response:
                raw=response.read(limit+1)
                if len(raw)>limit:
                    raise ValueError()
                recovered(service)
                note(service,op,'OK',start,response.status,headers=getattr(response,'headers',None),agent=UA)
                return raw
        except (OSError,ValueError,HTTPProtocolError) as exc:
            status=getattr(exc,'code',None)
            retry=0
            if isinstance(exc,HTTPError):
                exc.close()
                if archive and status in (301,302,303,307,308) and exc.headers.get('Location'):
                    note(service,op,'Přesměrování',start,status)
                    url=urljoin(url,exc.headers['Location'])
                    continue
                if status in (408,425,429) or status>=500:
                    value=(exc.headers or {}).get('Retry-After')
                    retry=failed(service,delay_for(value) if value else 0)
                elif status==404:
                    recovered(service)
            elif not isinstance(exc,ValueError):
                retry=failed(service)
            reason=error_name(exc)
            note(service,op,reason,start,status,retry,headers=getattr(exc,'headers',None),agent=UA)
            if retry:
                raise Temporary(service,reason,retry) from None
            if status in (401,403):
                raise HTTPException(502,f'{service} · {reason} {status}') from None
            if status==404:
                raise
            raise HTTPException(422,f'{service} · {reason} {status or ""}') from None
        finally:
            release_slot(service)
    raise HTTPException(422,'Příliš mnoho přesměrování')


def get(url, **params):
    service,op=describe(urlsplit(url))
    try:
        data=json.loads(fetch(url+'?'+urlencode(params)))
    except ValueError:
        note(service,op,'Neplatný JSON')
        raise HTTPException(422,service+' · Neplatný JSON') from None
    if not isinstance(data,dict) or 'error' in data:
        code=data.get('error') if isinstance(data,dict) else None
        code=code.get('code') if isinstance(code,dict) else None
        label=code if code in ('ratelimited','maxlag','readonly','badvalue','invalidtitle') else 'Chyba API'
        if label in ('ratelimited','maxlag','readonly'):
            with _gate:
                _cooldown[service]=max(_cooldown.get(service,0),time.monotonic()+60)
            note(service,op,label,retry=60)
            raise Temporary(service,label,60)
        note(service,op,label)
        raise HTTPException(422,service+' · '+label)
    return data


def request(path, **params):
    if 'inc' in params:
        params['inc'] = params['inc'].replace('+',' ')
    return get('https://musicbrainz.org/ws/2/'+path,fmt='json',**params)


def same(a,b):
    return bool(a and b and ' '.join(a.casefold().split())==' '.join(b.casefold().split()))


def search(kind, row, alternative=False):
    field = {'artist':'artist','album':'releasegroup','release':'release','track':'recording'}[kind]
    title = row[{'artist':'artist','track':'title'}.get(kind,'album')]
    if alternative:
        title = re.sub(r"(?i)\s*[-–:(\[]?\s*(?:(?:\d+(?:th|st|nd|rd)?\s+)?anniversary|deluxe|special|expanded|limited|remaster(?:ed)?)(?:\s+edition)?(?:\s+\d{4})?\s*[])]?\s*$","",title).strip()
        title = re.sub("^"+re.escape(row['album_artist'] or row['artist'])+r"\s+","",title,flags=re.I)
        if not title or title==row['album']:
            return [],False
    artist = row['artist'] if kind=='track' else row['album_artist'] or row['artist']
    def clause(key,value):
        if not value.strip() or len(value)>300:
            raise HTTPException(422,'Zkontrolujte názvy v knihovně.')
        return key+':"'+value.replace('\\','\\\\').replace('"','\\"')+'"'
    query = clause(field,title)
    if kind!='artist' and artist:
        query += ' AND '+clause('artist',artist)
    endpoint = {'artist':'artist','album':'release-group','release':'release','track':'recording'}[kind]
    result = request(endpoint,query=query,limit=10)
    if not result[endpoint+'s']:
        note('MusicBrainz','Hledání','Bez shody')
        if not alternative and kind in ('album','release'):
            return search(kind,row,True)
    hits = []
    for item in result[endpoint+'s']:
        name = item.get('name') or item.get('title')
        credit = ', '.join(a.get('name') or a['artist']['name'] for a in item.get('artist-credit',[]))
        details = [credit,item.get('country'),item.get('date') or item.get('first-release-date'),
                   item.get('disambiguation'),item.get('barcode')]
        if item.get('track-count'):
            details.append(str(item['track-count'])+' skl.')
        hits.append(dict(mbid=str(UUID(item['id'])),name=name,detail=' · '.join(filter(None,details)),credit=credit,
                         year=(item.get('date') or item.get('first-release-date') or '')[:4],
                         count=item.get('track-count'),alternative=alternative))
    return hits, not alternative and result.get('count')==1 and len(hits)==1


def lyrics(row):
    if not all(row[k] for k in ('artist','album','title','duration')) or row['duration']<=0:
        raise HTTPException(422,'Doplňte interpreta, album, název a délku.')
    data = get('https://lrclib.net/api/get',artist_name=row['artist'],album_name=row['album'],
               track_name=row['title'],duration=round(row['duration']))
    if (not same(data['artistName'],row['artist']) or not same(data['trackName'],row['title'])
            or not same(data['albumName'],row['album']) or not abs(float(data['duration'])-row['duration'])<=2):
        raise HTTPException(409,'Text neodpovídá této nahrávce.')
    if data.get('instrumental'):
        return {'instrumental':True}
    text = data.get('syncedLyrics') or data.get('plainLyrics')
    if not isinstance(text,str) or not text.strip() or len(text)>131072:
        raise HTTPException(404,'Text není k dispozici.')
    return {'text':text}


def wikidata(kind,mbid):
    endpoint = 'artist' if kind=='artist' else 'release-group'
    obj = request(endpoint+'/'+str(UUID(mbid)),inc='url-rels')
    if obj['id']!=mbid:
        raise ValueError()
    ids = {rel['url']['resource'].rsplit('/',1)[-1] for rel in obj.get('relations',[])
           if rel['type']=='wikidata'}
    if len(ids)!=1 or not re.fullmatch('Q[1-9][0-9]*',next(iter(ids))):
        note('MusicBrainz','Vazba na Wikidata','Nejednoznačná nebo chybějící vazba')
        return {}
    qid = ids.pop()
    return get('https://www.wikidata.org/w/api.php',action='wbgetentities',ids=qid,
               props='claims|sitelinks',sitefilter='cswiki|enwiki',format='json')['entities'][qid]


WIKIDATA_TYPES={'artist':{'Q5','Q215380','Q5741069','Q2088357','Q42998'},
                'album':{'Q482994','Q208569','Q169930','Q209939','Q222910'},
                'track':{'Q7366','Q134556','Q2188189'},'release':set()}


def wikidata_type_matches(item,kind):
    types={x.get('mainsnak',{}).get('datavalue',{}).get('value',{}).get('id')
           for x in item.get('claims',{}).get('P31',[]) if x.get('rank')!='deprecated'}
    return bool(types & WIKIDATA_TYPES.get(kind,set()))


def wikidata_candidates(name,kind=None):
    """Independent search; candidates require human confirmation, never auto-link."""
    name=str(name).strip()[:200]
    if not name:
        return []
    found={}
    for lang in ('cs','en'):
        data=get('https://www.wikidata.org/w/api.php',action='wbsearchentities',
                 search=name,language=lang,uselang=lang,type='item',limit=10,format='json')
        for item in data.get('search',[]):
            qid=item.get('id','')
            if re.fullmatch('Q[1-9][0-9]*',qid) and qid not in found:
                found[qid]=dict(id=qid,name=str(item.get('label',''))[:300],
                                description=str(item.get('description',''))[:500],language=lang)
    if kind and found:
        data=get('https://www.wikidata.org/w/api.php',action='wbgetentities',
                 ids='|'.join(found),props='claims',format='json')
        entities=data.get('entities',{})
        return [hit for qid,hit in found.items() if wikidata_type_matches(entities.get(qid,{}),kind)]
    return list(found.values())[:20]


def wikidata_entity(qid):
    if not re.fullmatch(r'Q[1-9][0-9]{0,15}',qid):
        raise ValueError('Invalid Wikidata ID')
    entity=get('https://www.wikidata.org/w/api.php',action='wbgetentities',ids=qid,
               props='claims|sitelinks|labels',sitefilter='cswiki|enwiki',languages='cs|en',format='json')['entities'][qid]
    if entity.get('id')!=qid or 'missing' in entity:
        raise ValueError('Unknown Wikidata ID')
    return entity


def biography(entity):
    for lang in ('cs','en'):
        title = entity.get('sitelinks',{}).get(lang+'wiki',{}).get('title')
        if not title:
            continue
        base = 'https://'+lang+'.wikipedia.org'
        result = get(base+'/w/api.php',action='query',format='json',formatversion=2,
                     titles=title,prop='extracts|pageprops|info',exintro=1,explaintext=1,redirects=1)
        page = result['query']['pages'][0]
        props = page.get('pageprops',{})
        text = page.get('extract','').strip()
        if text and 'disambiguation' not in props and props.get('wikibase_item')==entity['id']:
            return lang,text[:8000],base+'/w/index.php?oldid='+str(int(page['lastrevid']))
    return None


def portrait(entity):
    for claim in sorted(entity.get('claims',{}).get('P18',[]),key=lambda c:c.get('rank')!='preferred')[:5]:
        file = claim['mainsnak'].get('datavalue',{}).get('value')
        if claim['rank']=='deprecated' or not file or '|' in file:
            continue
        result = get('https://commons.wikimedia.org/w/api.php',action='query',format='json',
                     formatversion=2,titles='File:'+file,prop='imageinfo',iiprop='url|extmetadata',
                     iiurlwidth=960,iiextmetadatafilter='LicenseShortName|LicenseUrl|Artist')
        page = result['query']['pages'][0]
        if not page.get('imageinfo'):
            continue
        info = page['imageinfo'][0]
        meta = info['extmetadata']
        license = meta.get('LicenseShortName',{}).get('value','')
        link = meta.get('LicenseUrl',{}).get('value','')
        author = html.unescape(re.sub('<[^>]+>','',meta.get('Artist',{}).get('value',''))).strip()
        if not re.fullmatch(r'Public domain|CC0|CC BY(?:-SA)? (?:[1-4]\.0|2\.5)',license):
            note("Commons","Licence fotografie","Nepodporovaná licence")
            continue
        if link.startswith('http://creativecommons.org/'):
            link='https:'+link[5:]
        if link.startswith('//'):
            link='https:'+link
        if not link.startswith('https://creativecommons.org/'):
            link = ''
        if license.startswith('CC BY') and (not link or not author or len(author)>500):
            note("Commons","Licence fotografie","Neúplné údaje autora nebo licence")
            continue
        url = info.get('thumburl','')
        if urlsplit(url).netloc!='upload.wikimedia.org':
            continue
        try:
            image = normalize(base64.b64encode(fetch(url,4194304)))
        except HTTPError as exc:
            if exc.code!=404:
                raise
            continue
        return image,dict(author=author[:500],license=license,link=link,
                          source='https://commons.wikimedia.org/?curid='+str(int(page['pageid'])))
    note('Commons','Výběr fotografie','Bez použitelného obrázku' if entity.get('claims',{}).get('P18') else 'Chybí fotografie P18')
    return None


def cover(mbid):
    url = 'https://coverartarchive.org/release/'+str(UUID(mbid))+'/front-500'
    image = normalize(base64.b64encode(fetch(url,4194304,archive=True)))
    return image,dict(source='https://musicbrainz.org/release/'+mbid+'/cover-art',
                      license='Cover Art Archive · práva vlastní příslušní autoři')
