"""Outbound requests for the opt-in encyclopedia. Never accept client URLs."""
import base64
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


def fetch(url, limit=1024*1024, archive=False):
    for _ in range(5):
        parts = urlsplit(url)
        host = parts.netloc
        if archive:
            allowed = re.fullmatch(r'coverartarchive\.org|(?:[a-z0-9-]+\.)*archive\.org', host)
        else:
            allowed = host in ('musicbrainz.org','lrclib.net','www.wikidata.org','cs.wikipedia.org',
                               'en.wikipedia.org','commons.wikimedia.org','upload.wikimedia.org')
        if parts.scheme != 'https' or not allowed:
            raise ValueError('Unexpected host')
        with _gate:
            now = time.monotonic()
            delay = _next.get(host,0)-now
            if delay > 3:
                raise HTTPException(429,'Zdroj omezil požadavky. Zkuste to později.')
            if delay > 0:
                time.sleep(delay)
            _next[host] = time.monotonic()+1.15
        try:
            req = Request(url,headers={'User-Agent':UA})
            with build_opener(NoRedirect()).open(req,timeout=8) as response:
                raw = response.read(limit+1)
                if len(raw)>limit:
                    raise ValueError('Response too large')
                return raw
        except HTTPError as exc:
            with exc:
                if archive and exc.code in (301,302,303,307,308) and exc.headers.get('Location'):
                    url = urljoin(url,exc.headers['Location'])
                    continue
                if exc.code in (429,503):
                    retry = exc.headers.get('Retry-After','')
                    with _gate:
                        _next[host] = time.monotonic()+max(60,int(retry) if retry.isdigit() else 60)
                raise
    raise ValueError('Redirect limit')


def get(url, **params):
    data = json.loads(fetch(url+'?'+urlencode(params)))
    if not isinstance(data,dict) or 'error' in data:
        raise ValueError('Invalid data')
    return data


def request(path, **params):
    if 'inc' in params:
        params['inc'] = params['inc'].replace('+',' ')
    return get('https://musicbrainz.org/ws/2/'+path,fmt='json',**params)


def same(a,b):
    return bool(a and b and ' '.join(a.casefold().split())==' '.join(b.casefold().split()))


def search(kind, row):
    field = {'artist':'artist','album':'releasegroup','release':'release','track':'recording'}[kind]
    title = row[{'artist':'artist','track':'title'}.get(kind,'album')]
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
    hits = []
    for item in result[endpoint+'s']:
        name = item.get('name') or item.get('title')
        credit = ', '.join(a.get('name') or a['artist']['name'] for a in item.get('artist-credit',[]))
        details = [credit,item.get('country'),item.get('date') or item.get('first-release-date'),
                   item.get('disambiguation'),item.get('barcode')]
        if item.get('track-count'):
            details.append(str(item['track-count'])+' skl.')
        hits.append(dict(mbid=str(UUID(item['id'])),name=name,detail=' · '.join(filter(None,details))))
    return hits, result.get('count')==1 and len(hits)==1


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
        return {}
    qid = ids.pop()
    return get('https://www.wikidata.org/w/api.php',action='wbgetentities',ids=qid,
               props='claims|sitelinks',sitefilter='cswiki|enwiki',format='json')['entities'][qid]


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
    for claim in entity.get('claims',{}).get('P18',[])[:5]:
        file = claim['mainsnak'].get('datavalue',{}).get('value')
        if claim['rank']=='deprecated' or not file or '|' in file:
            continue
        result = get('https://commons.wikimedia.org/w/api.php',action='query',format='json',
                     formatversion=2,titles='File:'+file,prop='imageinfo',iiprop='url|extmetadata',
                     iiurlwidth=960,iiextmetadatafilter='LicenseShortName|LicenseUrl|Artist')
        page = result['query']['pages'][0]
        if not page.get('imageinfo'):
            return None
        info = page['imageinfo'][0]
        meta = info['extmetadata']
        license = meta.get('LicenseShortName',{}).get('value','')
        link = meta.get('LicenseUrl',{}).get('value','')
        author = html.unescape(re.sub('<[^>]+>','',meta.get('Artist',{}).get('value',''))).strip()
        if not re.fullmatch(r'Public domain|CC0|CC BY(?:-SA)? (?:[1-4]\.0|2\.5)',license):
            return None
        if not link.startswith('https://creativecommons.org/'):
            link = ''
        if license.startswith('CC BY') and (not link or not author or len(author)>500):
            return None
        url = info.get('thumburl','')
        if urlsplit(url).netloc!='upload.wikimedia.org':
            return None
        image = normalize(base64.b64encode(fetch(url,4194304)))
        return image,dict(author=author[:500],license=license,link=link,
                          source='https://commons.wikimedia.org/?curid='+str(int(page['pageid'])))
    return None


def cover(mbid):
    url = 'https://coverartarchive.org/release/'+str(UUID(mbid))+'/front-500'
    image = normalize(base64.b64encode(fetch(url,4194304,archive=True)))
    return image,dict(source='https://musicbrainz.org/release/'+mbid+'/cover-art',
                      license='Cover Art Archive · práva vlastní příslušní autoři')
