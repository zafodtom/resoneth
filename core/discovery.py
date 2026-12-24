"""One resumable, user-started worker per Core. No network inside transactions."""
import json
from collections import deque
import threading
import time
from urllib.error import HTTPError
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from . import providers as p
from .communication import Temporary, note
from .metadata_adapters import configured_manager
from .matching import score_candidate
from .edition_evidence import local_record, brainz_record



def available_fields(c,kind,entity,language,data):
    """An automatic refresh cannot undo an intentional blank or a selected field."""
    args=(kind,entity,language)
    protected={row[0] for row in c.execute("SELECT field FROM suppressed_fields WHERE kind=? AND entity=? AND language=?",args)}
    for row in c.execute("SELECT data FROM articles WHERE kind=? AND entity=? AND language=? AND source IN ('manual','selected')",args):
        protected.update(json.loads(row[0]))
    if language=='und':
        protected.update(r[0] for r in c.execute("SELECT field FROM selected_facts WHERE kind=? AND entity=?",args[:2]))
    return {k:v for k,v in data.items() if k not in protected}

JOB = 'info-batch'
REVIEW = 'info-review:'
FIELDS = """SELECT t.id,t.title,t.artist,t.album,t.album_artist,t.duration,t.disc,t.track,
    i.release_id,i.artist_id,i.album_id,c.year,c.compilation,c.soundtrack,c.raw_tags
    FROM tracks t JOIN identities i ON i.track_id=t.id JOIN catalog c ON c.track_id=t.id """
AVAILABLE = " AND t.id NOT IN (SELECT track_id FROM unavailable)"


def external(call,*args,**kwargs):
    try:
        return call(*args,**kwargs)
    except HTTPError as exc:
        if exc.code==404:
            raise HTTPException(404,'Zdroj nemá odpovídající záznam.') from None
        raise HTTPException(502,'Zdroj je dočasně nedostupný.') from None
    except (OSError,ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError):
        raise HTTPException(502,'Zdroj je nedostupný nebo vrátil neplatná data.') from None


def image_key(kind,entity):
    return 'info-image:'+kind+':'+entity


def clear_extra(c,kind,entity):
    c.execute("DELETE FROM articles WHERE kind=? AND entity=? AND source='Wikipedia'",(kind,entity))
    c.execute('DELETE FROM external_fields WHERE kind=? AND entity=?',(kind,entity))
    key = image_key(kind,entity)
    c.execute('DELETE FROM settings WHERE key IN (?,?)',(key,key+':credit'))


def enrichment_filter(mode):
    """Match only fields served by the MusicBrainz enrichment path."""
    if mode=='refresh':
        return '1'

    def wanted(provider,field,absent):
        ref=f"""SELECT 1 FROM external_fields f WHERE f.kind=a.kind AND f.entity=a.entity
            AND f.provider='{provider}' AND f.field='{field}' AND f.language='und'"""
        due=ref+" AND f.expires<=CAST(strftime('%s','now') AS REAL)"
        if mode=='retry':
            return "EXISTS("+due+" AND f.state IN ('failed','pending','missing'))"
        if mode=='expired':
            return 'EXISTS('+due+')'
        new='('+absent+' AND NOT EXISTS('+ref+'))'
        if mode=='missing':
            return '('+new+' OR ('+absent+' AND EXISTS('+due+')))'
        return '('+new+' OR EXISTS('+due+'))'

    no_article="NOT EXISTS(SELECT 1 FROM articles w WHERE w.kind=a.kind AND w.entity=a.entity AND w.source='Wikipedia')"
    no_image="NOT EXISTS(SELECT 1 FROM settings WHERE key='info-image:'||a.kind||':'||a.entity)"
    article=wanted('Wikipedia','article',no_article)
    portrait=wanted('Commons','portrait',no_image)
    cover=wanted('Cover Art Archive','cover',no_image)
    # A missing Wikidata mapping suppresses both dependent requests until it is due.
    blocked="""EXISTS(SELECT 1 FROM external_fields f WHERE f.kind=a.kind AND f.entity=a.entity
        AND f.provider='Wikidata' AND f.field='identity' AND f.state!='ready'
        AND f.expires>CAST(strftime('%s','now') AS REAL))"""
    identity_retry="""EXISTS(SELECT 1 FROM external_fields f WHERE f.kind=a.kind AND f.entity=a.entity
        AND f.provider='Wikidata' AND f.field='identity' AND f.state!='ready'
        AND f.expires<=CAST(strftime('%s','now') AS REAL))"""
    return f"""((a.kind='release' AND {cover}) OR (a.kind IN ('artist','album') AND NOT {blocked}
        AND ({identity_retry} OR {article} OR (a.kind='artist' AND {portrait}))))"""


def primary_entities(mode):
    return """SELECT a.kind,a.entity FROM articles a WHERE a.source='MusicBrainz'
        AND a.kind IN ('artist','album','release') AND NOT EXISTS(
        SELECT 1 FROM external_links l WHERE l.kind=a.kind AND l.entity=a.entity
        AND l.provider='Wikidata' AND l.state='manual') AND ("""+enrichment_filter(mode)+")"


def enrichment_entities(mode,providers,scope='all'):
    # Include alternative-only identities; do not require a MusicBrainz article.
    names=','.join("'"+name+"'" for name in ('Discogs','TheAudioDB','iTunes') if name in providers) or "''"
    alternatives="""SELECT l.kind,l.entity FROM external_links l WHERE l.state IN ('manual','automatic') AND l.provider IN ("""+names+""") AND l.kind IN ('artist','album','release')"""
    due="1" if mode=='refresh' else """NOT EXISTS(SELECT 1 FROM external_fields f WHERE f.kind=l.kind AND f.entity=l.entity AND f.provider=l.provider AND f.field='detail' AND f.expires>CAST(strftime('%s','now') AS REAL))"""
    if mode in ('retry','expired'):
        due+=" AND EXISTS(SELECT 1 FROM external_fields f WHERE f.kind=l.kind AND f.entity=l.entity AND f.provider=l.provider AND f.field='detail'"+(" AND f.state IN ('failed','missing','pending')" if mode=='retry' else "")+")"
    wiki="SELECT l.kind,l.entity FROM external_links l WHERE l.provider='Wikidata' AND l.state='manual' AND l.kind IN ('artist','album')"
    wiki_due=due.replace("f.provider=l.provider AND f.field='detail'","f.provider='Wikipedia' AND f.field='independent_article'")
    if mode!='refresh':
        due+=" AND NOT EXISTS(SELECT 1 FROM settings s WHERE s.key='external-exhausted:'||l.kind||':'||l.entity||':'||l.provider||':'||l.external_id)"
    primary = primary_entities(mode) if 'MusicBrainz' in providers else "SELECT kind,entity FROM articles WHERE 0"
    sql = primary+" UNION "+alternatives+" AND ("+due+") UNION "+wiki+" AND ("+wiki_due+")"

    if scope=='all':
        return sql
    if scope not in ('album','release','artist'):
        raise ValueError('scope')
    return "SELECT kind,entity FROM ("+sql+") WHERE kind='"+scope+"'"


def enrichment_page(store,job,providers):
    """Bound memory and release the SQLite connection before doing any network work."""
    sql=enrichment_entities(job.get('mode','missing'),providers,job.get('scope','all'))
    kind,_,entity=job['cursor'].partition(':')
    return store.all("SELECT kind,entity,kind||':'||entity id FROM ("+sql+
                     ") WHERE (kind,entity)>(?,?) ORDER BY kind,entity LIMIT 128",(kind,entity))


def field_due(store,kind,entity,provider,field):
    row=store.one("SELECT state,expires FROM external_fields WHERE kind=? AND entity=? AND provider=? AND field=? AND language='und'",(kind,entity,provider,field))
    return not row or row['expires'] is None or row['expires']<=time.time()


def record_field(c,kind,entity,provider,field,state):
    now=time.time()
    days=90 if field=='discography' else 365 if field=='history' or kind=='release' else 180
    if field=='identity' and state=='missing':
        days=7
    elif state=='missing':
        days=30
    elif state!='ready':
        days=0
    ttl=days*86400
    c.execute("""INSERT INTO external_fields(kind,entity,provider,field,language,state,updated,expires)
        VALUES(?,?,?,?,'und',?,?,?) ON CONFLICT(kind,entity,provider,field,language)
        DO UPDATE SET state=excluded.state,updated=excluded.updated,expires=excluded.expires""",
        (kind,entity,provider,field,state,now,now+ttl))


def verify_alternatives(store,manager,kind,entity,mode='incremental'):
    results=[]
    for link in store.all("SELECT provider,external_id FROM external_links WHERE kind=? AND entity=? AND state IN ('manual','automatic') AND provider IN ('Discogs','TheAudioDB','iTunes')",(kind,entity)):
        provider=link['provider']
        if provider not in manager.adapters:
            continue
        if mode!='refresh':
            previous=store.one("SELECT state FROM external_fields WHERE kind=? AND entity=? AND provider=? AND field='verification' AND language='und'",(kind,entity,provider))
            if mode=='retry' and (not previous or previous['state'] not in ('failed','missing','pending')):
                continue
            if mode=='expired' and not previous:
                continue
            if not field_due(store,kind,entity,provider,'verification'):
                continue
        result=manager.attempt(provider,'verify',dict(kind=kind,external_id=link['external_id']))
        if result.state not in ('waiting','disabled'):
            with store.connect() as c:
                c.execute('BEGIN IMMEDIATE')
                if c.execute("SELECT 1 FROM external_links WHERE kind=? AND entity=? AND provider=? AND external_id=? AND state IN ('manual','automatic')",(kind,entity,provider,link['external_id'])).fetchone():
                    record_field(c,kind,entity,provider,'verification',result.state if result.state in ('ready','missing') else 'failed')
        results.append(dict(provider=provider,state=result.state,retry=result.retry))
    return results


# Only Discogs CC0 factual fields may be cached, for at most six hours.
CACHEABLE_DISCOGS = frozenset(('name','date','credits','label','listing'))
DETAIL_FIELDS = {
    'artist': ('name','biography','origin','activity','genre','style','members','realname'),
    'album': ('name','date','credits','label','history','genre','style','genres','styles','listing','track_count'),
    'release': ('name','date','credits','label','genre','genres','styles','listing','track_count'),
}


def purge_expired_external_values(store):
    store.execute("UPDATE external_fields SET value=NULL WHERE provider='Discogs' AND value IS NOT NULL AND (expires IS NULL OR expires<=? OR NOT EXISTS(SELECT 1 FROM external_links l WHERE l.kind=external_fields.kind AND l.entity=external_fields.entity AND l.provider=external_fields.provider AND l.state IN ('manual','automatic')))",(time.time(),))


def inspect_alternative_fields(store,manager,kind,entity,mode='incremental',only_provider=None):
    started=time.time()
    results=[]
    pending=[]
    for link in store.all("SELECT provider,external_id FROM external_links WHERE kind=? AND entity=? AND state IN ('manual','automatic') AND provider IN ('Discogs','TheAudioDB','iTunes')",(kind,entity)):
        provider=link['provider']
        if provider not in manager.adapters or (only_provider and provider!=only_provider):
            continue
        if mode!='refresh':
            previous=store.one("SELECT state FROM external_fields WHERE kind=? AND entity=? AND provider=? AND field='detail' AND language='und'",(kind,entity,provider))
            if mode=='retry' and (not previous or previous['state'] not in ('failed','missing','pending')):
                continue
            if mode=='expired' and not previous:
                continue
            if not field_due(store,kind,entity,provider,'detail'):
                continue
        if mode!='refresh' and store.one("SELECT 1 FROM settings WHERE key=?",('external-exhausted:'+kind+':'+entity+':'+provider+':'+link['external_id'],)):
            continue
        pending.append(link)
    requests=[(link['provider'],'detail',dict(kind=kind,external_id=link['external_id'])) for link in pending]
    # Keep compatibility with simple test adapters.
    outcomes=manager.independent(requests,background=True) if callable(getattr(type(manager),'independent',None)) else [(name,manager.attempt(name,op,query)) for name,op,query in requests]
    for link,(provider,result) in zip(pending,outcomes):
        retry_key='external-attempts:'+kind+':'+entity+':'+provider+':'+link['external_id']
        exhausted_key=retry_key.replace('external-attempts:','external-exhausted:',1)
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute("SELECT 1 FROM external_links WHERE kind=? AND entity=? AND provider=? AND external_id=? AND state IN ('manual','automatic')",(kind,entity,provider,link['external_id'])).fetchone():
                continue
            if c.execute("SELECT 1 FROM external_fields WHERE kind=? AND entity=? AND provider=? AND field='detail' AND updated>?",(kind,entity,provider,started)).fetchone():
                continue
            if result.state=='disabled' and provider not in manager.adapters:
                continue
            if result.state in ('waiting','disabled'):
                waiting=result.state=='waiting'
                state='pending' if waiting else 'failed'
                record_field(c,kind,entity,provider,'detail',state)
                delay=max(1,result.retry) if waiting else 86400
                c.execute("UPDATE external_fields SET expires=? WHERE kind=? AND entity=? AND provider=? AND field='detail'",(time.time()+delay,kind,entity,provider))
                results.append(dict(provider=provider,state=state))
                continue
            status=result.state if result.state in ('ready','missing') else 'failed'
            if status=='ready' and not isinstance(result.value,dict):
                status='failed'
            record_field(c,kind,entity,provider,'detail',status)
            if status=='failed':
                previous_attempts=c.execute("SELECT value FROM settings WHERE key=?",(retry_key,)).fetchone()
                attempts=(int(previous_attempts[0]) if previous_attempts and mode!='refresh' else 0)+1
                c.execute("INSERT OR REPLACE INTO settings VALUES(?,?)",(retry_key,str(attempts)))
                if attempts>=6 or result.state=='auth':
                    c.execute("INSERT OR REPLACE INTO settings VALUES(?,'1')",(exhausted_key,))
                c.execute("UPDATE external_fields SET expires=? WHERE kind=? AND entity=? AND provider=? AND field='detail'",(time.time()+max(60,result.retry),kind,entity,provider))
            if status in ('ready','missing'):
                c.execute("DELETE FROM settings WHERE key IN (?,?)",(retry_key,exhausted_key))
            if status=='missing':
                c.execute("DELETE FROM external_fields WHERE kind=? AND entity=? AND provider=? AND field NOT IN ('detail','verification')",(kind,entity,provider))
            if status=='ready':
                for field in DETAIL_FIELDS[kind]:
                    record_field(c,kind,entity,provider,field,'ready' if result.value.get(field) else 'missing')
                    value=result.value.get(field)
                    if provider=='Discogs' and kind!='artist' and field in CACHEABLE_DISCOGS and isinstance(value,str) and value.strip():
                        c.execute("UPDATE external_fields SET value=?,expires=? WHERE kind=? AND entity=? AND provider=? AND field=? AND language='und'",(value[:12000],time.time()+21600,kind,entity,provider,field))
                    else:
                        c.execute("UPDATE external_fields SET value=NULL WHERE kind=? AND entity=? AND provider=? AND field=? AND language='und'",(kind,entity,provider,field))
                if provider=='Discogs':
                    c.execute("UPDATE external_fields SET expires=? WHERE kind=? AND entity=? AND provider=? AND field='detail'",(time.time()+21600,kind,entity,provider))
        results.append(dict(provider=provider,state=status))
    return results


def retry_deferred_details(store,manager,limit=20):
    """Retry due durable work only; bounded pass, no tight retry loop."""
    from concurrent.futures import ThreadPoolExecutor
    providers=sorted(set(manager.adapters).intersection(('Discogs','TheAudioDB','iTunes')))
    if not providers or limit<=0:
        return 0
    def drain(provider):
        rows=store.all("""SELECT DISTINCT f.kind,f.entity FROM external_fields f
            JOIN external_links l ON l.kind=f.kind AND l.entity=f.entity AND l.provider=f.provider
            WHERE f.field='detail' AND f.state IN ('pending','failed') AND f.expires<=?
            AND l.state IN ('manual','automatic') AND l.provider=?
            AND NOT EXISTS(SELECT 1 FROM settings s WHERE s.key='external-exhausted:'||l.kind||':'||l.entity||':'||l.provider||':'||l.external_id)
            ORDER BY f.expires LIMIT ?""",(time.time(),provider,limit))
        for row in rows:
            try:
                inspect_alternative_fields(store,manager,row['kind'],row['entity'],'retry',provider)
            except (HTTPException,OSError,ValueError):
                continue
        return {(r['kind'],r['entity']) for r in rows}
    with ThreadPoolExecutor(max_workers=len(providers)) as pool:
        return len(set().union(*pool.map(drain,providers)))


def enrich_wikidata(store,kind,entity,mode='incremental',batch=False):
    link=store.one("SELECT external_id FROM external_links WHERE kind=? AND entity=? AND provider='Wikidata' AND state='manual'",(kind,entity))
    if not link:
        return None
    if batch and mode in ('expired','retry'):
        prior=store.one("SELECT state FROM external_fields WHERE kind=? AND entity=? AND provider='Wikipedia' AND field='independent_article'",(kind,entity))
        if not prior or (mode=='retry' and prior['state'] not in ('failed','pending','missing')):
            return 'skipped'
    if mode!='refresh' and not field_due(store,kind,entity,'Wikipedia','independent_article'):
        return 'skipped' if batch else 'Článek je aktuální.'
    qid=link['external_id']
    try:
        item=external(p.wikidata_entity,qid)
        article=external(p.biography,item)
    except HTTPException as exc:
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute("SELECT 1 FROM external_links WHERE kind=? AND entity=? AND provider='Wikidata' AND external_id=? AND state='manual'",(kind,entity,qid)).fetchone():
                record_field(c,kind,entity,'Wikipedia','independent_article','failed')
                if isinstance(exc,Temporary):
                    c.execute("UPDATE external_fields SET expires=? WHERE kind=? AND entity=? AND provider='Wikipedia' AND field='independent_article'",(time.time()+exc.retry,kind,entity))
        raise
    with store.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        if not c.execute("SELECT 1 FROM external_links WHERE kind=? AND entity=? AND provider='Wikidata' AND external_id=? AND state='manual'",(kind,entity,qid)).fetchone():
            raise HTTPException(409,'Identita se změnila.')
        record_field(c,kind,entity,'Wikipedia','independent_article','ready' if article else 'missing')
        if article:
            lang,text,url=article
            data={'biography' if kind=='artist' else 'history':text,'wiki':url}
            data=available_fields(c,kind,entity,lang,data)
            c.execute("DELETE FROM articles WHERE kind=? AND entity=? AND source='Wikipedia' AND language=?",(kind,entity,lang))
            c.execute("INSERT INTO articles VALUES(?,?,'Wikipedia',?,?,?)",(kind,entity,lang,time.time(),json.dumps(data)))
    if batch:
        return 'linked' if article else 'skipped'
    return 'Článek uložen.' if article else 'Článek nenalezen.'


def enrich(store,kind,entity,batch=False,mode='missing'):
    if kind in ('artist','album') and store.one("SELECT 1 FROM external_links WHERE kind=? AND entity=? AND provider='Wikidata' AND state='manual'",(kind,entity)):
        return enrich_wikidata(store,kind,entity,mode,batch)
    args = (kind,entity)
    sql = "SELECT data,updated FROM articles WHERE kind=? AND entity=? AND source='MusicBrainz'"
    current = store.one(sql,args)
    if not current:
        raise HTTPException(409,'Nejprve potvrďte propojení.')
    mbid = json.loads(current['data'])['mbid']
    article = image = None
    notices = []
    failures = []
    field_results = []
    def attempt(label,fn,*params):
        provider,field = {'Obal':('Cover Art Archive','cover'),'Wikidata':('Wikidata','identity'),'Článek':('Wikipedia','article'),'Fotografie':('Commons','portrait')}[label]
        if batch and mode!='refresh' and not field_due(store,kind,entity,provider,field) and field!='identity':
            return None
        try:
            result = external(fn,*params)
            field_results.append((provider,field,'ready' if result else 'missing'))
            if not result:
                notices.append(label+' nenalezeno')
            return result
        except HTTPException as exc:
            field_results.append((provider,field,'missing' if exc.status_code==404 else 'failed'))
            if batch and exc.status_code in (429,502,503):
                failures.append(exc)
            notices.append(label+' · '+str(exc.detail))
    if kind=='release':
        image = attempt('Obal',p.cover,mbid)
    else:
        item = attempt('Wikidata',p.wikidata,kind,mbid)
        if item:
            if not batch or mode in ('expired','refresh','incremental','retry') or not store.one("SELECT 1 FROM articles WHERE kind=? AND entity=? AND source='Wikipedia'",args):
                article = attempt('Článek',p.biography,item)
            if kind=='artist' and (not batch or mode in ('expired','refresh','incremental') or not store.one('SELECT 1 FROM settings WHERE key=?',(image_key(*args),))):
                image = attempt('Fotografie',p.portrait,item)
    with store.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        check = c.execute(sql,args).fetchone()
        if not check or dict(check)!=current or c.execute(
                "SELECT 1 FROM external_links WHERE kind=? AND entity=? AND provider='Wikidata' AND state='manual'",args).fetchone():
            raise HTTPException(409,'Propojení se změnilo. Opakujte načtení.')
        for provider,field,status in field_results:
            record_field(c,kind,entity,provider,field,status)
        if article:
            lang,text,url = article
            data = {'biography' if kind=='artist' else 'history':text,'wiki':url}
            data=available_fields(c,kind,entity,lang,data)
            c.execute("DELETE FROM articles WHERE kind=? AND entity=? AND source='Wikipedia' AND language=?",(*args,lang))
            c.execute("INSERT INTO articles VALUES(?,?,'Wikipedia',?,?,?)",
                      (*args,lang,time.time(),json.dumps(data)))
            notices.append('Článek uložen')
        if image:
            raw,credit = image
            key = image_key(*args)
            c.executemany('INSERT OR REPLACE INTO settings VALUES(?,?)',
                          [(key,raw),(key+':credit',json.dumps(dict(credit,updated=time.time())))])
            notices.append('Obrázek uložen')
    if failures:
        raise failures[0]
    if batch:
        return 'linked' if article or image else 'skipped'
    return ' · '.join(notices)


def exact_release(rows,remote):
    first = rows[0]
    artist = first['album_artist'] or first['artist']
    year = (remote.get('date') or '')[:4]
    if (len(rows)<2 or len({r['artist_id'] for r in rows})!=1 or not p.same(first['album'],remote['title'])
            or len(remote['artist-credit'])!=1 or not p.same(artist,remote['artist-credit'][0]['name'])
            or not year.isdigit() or len(year)!=4):
        return False
    tracks = [(int(m['position']),int(t['position']),t) for m in remote['media'] for t in m['tracks']]
    if len(tracks)!=len(rows):
        return False
    for row,(disc,num,track) in zip(rows,tracks):
        if (row['compilation'] or row['soundtrack'] or (row['year'] or '')[:4]!=year
                or not p.same(artist,row['artist']) or not p.same(row['album'],first['album'])
                or (row['disc'] or 1,row['track'])!=(disc,num) or not p.same(row['title'],track['title'])
                or not row['duration'] or not track.get('length')
                or abs(row['duration']-track['length']/1000)>2):
            return False
    local=local_record(rows)
    candidate=brainz_record(remote)
    return score_candidate('release',local,candidate)['confidence']=='strong'


def edition(c,release):
    return [dict(r) for r in c.execute(FIELDS+'WHERE c.release_id=?'+AVAILABLE+
                                        ' ORDER BY t.disc,t.track,t.id',(release,))]


def identify(store,release,automatic,manager=None,order=None):
    with store.connect() as c:
        rows = edition(c,release)
    if not rows or not rows[0]['album'].strip():
        return 'skipped'
    if manager is None or set(manager.adapters) in ({'MusicBrainz'},{'MusicBrainz','iTunes'}):
        hits,unique = p.search('release',rows[0])
    else:
        outcomes = manager.search(order or ('Discogs','MusicBrainz','iTunes'),'release',rows[0],background=True)
        mb = next((result for name,result in outcomes if name=='MusicBrainz'),None)
        if mb is None or mb.state not in ('review','missing'):
            # Other providers' candidates are transient until their retention rules
            # and confirmation workflow are implemented. Never persist as MBIDs.
            if any(result.state=='review' for _,result in outcomes):
                store.execute('INSERT OR IGNORE INTO settings VALUES(?,?)',(REVIEW+release,'[]'))
                return 'review'
            # No enabled source needs a retry. A missing MB adapter is not a failure.
            if not any(r.state in ('waiting','temporary') for name,r in outcomes if name!='MusicBrainz' or len(outcomes)==1):
                return 'skipped'
            raise Temporary('Metadata Manager','Čekání na zdroj',
                            max(1,min((r.retry for _,r in outcomes if r.retry>0),default=60)))
        hits = mb.value if mb.state=='review' else []
        if not hits and any(result.state=='review' for name,result in outcomes if name!='MusicBrainz'):
            store.execute('INSERT OR IGNORE INTO settings VALUES(?,?)',(REVIEW+release,'[]'))
            return 'review'
        # Preserve conservative confirmation: adapter search does not prove uniqueness.
        unique = len(hits)==1 and hits[0].get('unique') is True
    rejected={x['external_id'] for x in store.all("SELECT external_id FROM external_links WHERE kind='release' AND entity=? AND provider='MusicBrainz' AND state='rejected'",(release,))}
    hits=[h for h in hits if h.get('mbid') not in rejected]
    store.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(REVIEW+release,json.dumps(hits)))
    if len(hits)!=1 or not unique or not automatic:
        return 'review'
    mbid = hits[0]['mbid']
    remote = p.request('release/'+mbid,inc='recordings+artist-credits+release-groups+labels')
    if remote['id']!=mbid or not exact_release(rows,remote):
        return 'review'
    artist = remote['artist-credit'][0]['artist']
    group = remote['release-group']
    first = rows[0]
    links = [('release',release,mbid,remote['title']),('album',first['album_id'],group['id'],group['title']),
             ('artist',first['artist_id'],artist['id'],artist['name'])]
    recordings = [t['recording'] for m in remote['media'] for t in m['tracks']]
    links.extend(('track',r['id'],rec['id'],rec['title']) for r,rec in zip(rows,recordings))
    with store.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        count = c.execute('SELECT count(*) FROM catalog WHERE release_id=?',(release,)).fetchone()[0]
        if len(rows)!=count or edition(c,release)!=rows:
            return 'review'
        for kind,entity,key,name in links:
            if c.execute("SELECT 1 FROM external_links WHERE kind=? AND entity=? AND provider='MusicBrainz' AND external_id=? AND state='rejected'",(kind,entity,key)).fetchone():
                return 'review'
            old = c.execute("""SELECT source,data FROM articles WHERE kind=? AND entity=?
                AND source IN ('MusicBrainz','pending')""",(kind,entity)).fetchall()
            if any(r['source']=='pending' or json.loads(r['data'])['mbid']!=key for r in old):
                return 'review'
        for kind,entity,key,name in links:
            data = dict(mbid=str(UUID(key)),name=name,matched='Automaticky podle vydání')
            if kind=='release':
                data.update(date=remote.get('date'),credits=artist['name'],
                            label=', '.join(x['label']['name'] for x in remote.get('label-info',[]) if x.get('label')))
            data=available_fields(c,kind,entity,'und',data)
            inserted=c.execute("INSERT OR IGNORE INTO articles VALUES(?,?,'MusicBrainz','und',?,?)",
                               (kind,entity,time.time(),json.dumps(data)))
            if inserted.rowcount:
                c.execute("INSERT OR REPLACE INTO external_links VALUES(?,?,'MusicBrainz',?,'automatic',?)",
                          (kind,entity,data['mbid'],time.time()))
        c.execute('DELETE FROM settings WHERE key=?',(REVIEW+release,))
    return 'linked'


AUTO_RELEASES = """ FROM articles a JOIN releases r ON r.id=a.entity
    WHERE a.kind='release' AND a.source='MusicBrainz'
    AND (json_extract(a.data,'$.matched')='Automaticky podle vydání'
         OR EXISTS(SELECT 1 FROM external_links l WHERE l.kind='release' AND l.entity=r.id
                   AND l.provider='MusicBrainz' AND l.state='automatic' AND l.external_id=json_extract(a.data,'$.mbid')))"""


def recheck(store, release):
    """Report changed automatic links without replacing identities."""
    with store.connect() as c:
        rows=edition(c,release)
        current=c.execute("SELECT a.data"+AUTO_RELEASES+" AND r.id=?",(release,)).fetchone()
    if not current or not rows:
        return 'skipped'
    mbid=str(UUID(json.loads(current[0])['mbid']))
    try:
        remote=external(p.request,'release/'+mbid,inc='recordings+artist-credits+release-groups+labels')
    except HTTPException as exc:
        if exc.status_code!=404:
            raise
        remote={}
    good=remote.get('id')==mbid and exact_release(rows,remote)
    with store.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        if not c.execute("SELECT 1"+AUTO_RELEASES+" AND r.id=? AND a.data=?",(release,current[0])).fetchone() or edition(c,release)!=rows:
            return 'skipped'
        record_field(c,'release',release,'MusicBrainz','automatic_check','ready' if good else 'review')
    return 'linked' if good else 'review'


def wait_for_retry(interrupted,delay):
    return interrupted.wait(delay)


def batch_router(store,manager=None):
    api = APIRouter(prefix='/api/v1/discovery')
    lock = threading.Lock()
    running = False
    interrupted = threading.Event()
    manager = manager or configured_manager(store)

    # Short-lived server-side evidence; never persist third-party search payloads.
    previews = {}

    @api.post('/confirm/{release}/{kind}/{provider}/{external_id}')
    def confirm(release:str,kind:str,provider:str,external_id:str):
        if provider not in ('Discogs','TheAudioDB','iTunes') or kind not in ('artist','album','release'):
            raise HTTPException(422,'Nepodporované propojení.')
        with lock:
            evidence = previews.get((release,kind,provider,external_id))
            if not evidence or evidence[0]<time.monotonic():
                raise HTTPException(409,'Nejprve obnovte kandidáty.')
            with store.connect() as c:
                c.execute('BEGIN IMMEDIATE')
                rows = edition(c,release)
                if not rows or rows!=evidence[1]:
                    raise HTTPException(409,'Knihovna se změnila.')
                entity = rows[0][kind+'_id']
                old = c.execute("SELECT external_id,state FROM external_links WHERE kind=? AND entity=? AND provider=?",
                                (kind,entity,provider)).fetchall()
                if any((x['external_id']==external_id if x['state']=='rejected' else x['external_id']!=external_id) for x in old):
                    raise HTTPException(409,'Existující propojení zůstává zachováno.')
                c.execute("""INSERT INTO external_links VALUES(?,?,?,?,?,?)
                    ON CONFLICT(kind,entity,provider,external_id) DO UPDATE SET state='manual',updated=excluded.updated""",
                    (kind,entity,provider,external_id,'manual',time.time()))
            previews.pop((release,kind,provider,external_id),None)
        return {'ok':True}

    @api.get('/candidates/{release}/{kind}')
    def candidates(release: str, kind: str, missing_only:bool=False, artist:str="", q:str=Query("",max_length=200), provider:str=""):
        from fastapi.responses import JSONResponse
        if kind not in ('artist','album','release'):
            raise HTTPException(422,'Neplatný typ entity.')
        with store.connect() as c:
            rows = edition(c,release)
        if not rows:
            raise HTTPException(404,'Vydání nenalezeno.')
        order = provider_order(kind)
        local=local_record(rows)
        rejected={(r['provider'],r['external_id']) for r in store.all(
            "SELECT provider,external_id FROM external_links WHERE kind=? AND entity=? AND state='rejected'",
            (kind,rows[0][kind+'_id']))}
        if kind=='artist' and artist and rows[0]['artist']!=artist:
            raise HTTPException(409,'Pro identifikaci vyberte vlastní album interpreta.')
        if missing_only:
            linked={x['provider'] for x in store.all("SELECT provider FROM external_links WHERE kind=? AND entity=? AND state IN ('manual','automatic')",(kind,rows[0][kind+'_id']))}
            order=[name for name in order if name not in linked]
        if provider:
            order=[name for name in order if name==provider]
        # An alternative search spelling must not change local scoring or the confirmation snapshot.
        query=local.copy()
        if q.strip():
            query['artist' if kind=='artist' else 'album']=q.strip()
        outcomes = manager.search(order,kind,query)
        with lock:
            now = time.monotonic()
            for key in list(previews):
                if previews[key][0]<now or (key[:2]==(release,kind) and (not provider or key[2]==provider)):
                    previews.pop(key,None)
            sources=[]
            for name,result in outcomes:
                hits=[]
                if name in manager.configured and name not in manager.adapters:
                    continue
                if result.state=='review':
                    for hit in result.value:
                        if not isinstance(hit,dict):
                            continue
                        key=str(hit.get('external_id') or hit.get('mbid') or '')
                        if not key or (name,key) in rejected:
                            continue
                        previews[(release,kind,name,key)]=(now+300,rows)
                        hits.append(dict(hit,**score_candidate(kind,local,hit)))
                priority={'strong':4,'review':3,'insufficient':2,'weak':1,'conflict':0}
                hits.sort(key=lambda hit:(priority.get(hit.get('confidence'),0),hit.get('score') or 0,hit.get('coverage') or 0),reverse=True)
                sources.append(dict(provider=name,state=result.state,retry=result.retry,candidates=hits))
            while len(previews)>500:
                previews.pop(next(iter(previews)))
        return JSONResponse({'sources':sources},headers={'Cache-Control':'no-store'})

    def snapshot(key):
        with lock:
            item=previews.get(key)
            if not item or item[0]<time.monotonic():
                raise HTTPException(409,'Obnovte výsledky hledání.')
            return item

    @api.post('/compare/{release}/{provider}/{external_id}')
    def compare(release:str,provider:str,external_id:str):
        from fastapi.responses import JSONResponse
        key=(release,'release',provider,external_id)
        before=snapshot(key)
        if provider not in ('MusicBrainz','Discogs','iTunes') or provider not in manager.adapters:
            raise HTTPException(422,'Nepodporovaný zdroj.')
        result=manager.attempt(provider,'compare',dict(kind='release',external_id=external_id))
        with store.connect() as c:
            rows=edition(c,release)
        if snapshot(key) is not before or before[1]!=rows:
            raise HTTPException(409,'Vydání se změnilo. Obnovte hledání.')
        payload=dict(state=result.state,retry=result.retry)
        if result.state=='ready' and isinstance(result.value,dict):
            hit={k:v for k,v in result.value.items() if k in
                 ('name','credit','year','release_type','catalog_number','count','duration','tracks','seconds') and v}
            payload['candidate']=dict(hit,**score_candidate('release',local_record(rows),hit))
        return JSONResponse(payload,headers={'Cache-Control':'no-store'})

    @api.post('/reject/{release}/{kind}/{provider}/{external_id}')
    def reject(release:str,kind:str,provider:str,external_id:str):
        key=(release,kind,provider,external_id)
        before=snapshot(key)
        with lock, store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            rows=edition(c,release)
            if previews.get(key) is not before or rows!=before[1]:
                raise HTTPException(409,'Obnovte hledání.')
            entity=rows[0][kind+'_id']
            if provider=='MusicBrainz':
                old=c.execute("SELECT data FROM articles WHERE kind=? AND entity=? AND source='MusicBrainz'",(kind,entity)).fetchone()
                if old and json.loads(old[0]).get('mbid')==external_id:
                    raise HTTPException(409,'Identita je již potvrzena.')
            if not c.execute("INSERT OR IGNORE INTO external_links VALUES(?,?,?,?,'rejected',?)",
                             (kind,entity,provider,external_id,time.time())).rowcount:
                raise HTTPException(409,'Identita je již evidována.')
            previews.pop(key,None)
        return {'ok':True}

    @api.post('/restore-rejected/{release}/{kind}')
    def restore_rejected(release:str,kind:str):
        if kind not in default_orders:
            raise HTTPException(422,'Neplatný typ entity.')
        with lock, store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            rows=edition(c,release)
            if not rows:
                raise HTTPException(404,'Vydání nenalezeno.')
            count=c.execute("DELETE FROM external_links WHERE kind=? AND entity=? AND state='rejected'",
                            (kind,rows[0][kind+'_id'])).rowcount
        return {'restored':count}

    @api.post('/verify-links/{release}/{kind}')
    def verify_links(release:str,kind:str):
        if kind not in ('artist','album','release'):
            raise HTTPException(422,'Neplatný typ entity.')
        with store.connect() as c:
            rows=edition(c,release)
        if not rows:
            raise HTTPException(404,'Vydání nenalezeno.')
        entity=rows[0][kind+'_id']
        return {'sources':verify_alternatives(store,manager,kind,entity,'refresh')}

    @api.get('/providers')
    def provider_status():
        return {'providers':[dict(name=name,enabled=name in manager.adapters,configured=name in manager.configured,
            configuration='environment' if name in ('Discogs','TheAudioDB') else 'built-in')
            for name in ('MusicBrainz','Discogs','TheAudioDB','iTunes')]}

    @api.put('/providers/{provider}/enabled')
    def set_enabled(provider:str,body:dict):
        if provider not in ('MusicBrainz','Discogs','TheAudioDB','iTunes') or set(body)!={'enabled'} or type(body['enabled']) is not bool:
            raise HTTPException(422,'Neplatná služba nebo hodnota.')
        with lock:
            if provider not in manager.configured:
                raise HTTPException(409,'Služba vyžaduje konfiguraci v Core.')
            if running or not manager.set_enabled(store,provider,body['enabled']):
                raise HTTPException(409,'Vyčkejte na dokončení požadavku nebo pozastavte dávku.')
            for key in list(previews):
                if key[2]==provider:
                    previews.pop(key,None)
            return provider_status()

    @api.get('/coverage')
    def coverage():
        # Return only counts. Do not send entity identifiers or field values.
        rows=store.all("""SELECT kind,provider,field,count(*) total,
            sum(state='ready') ready,sum(state='missing') missing,sum(state='failed') failed,
            sum(state='pending') pending,sum(state='review') review,
            sum(CASE WHEN expires<=? AND state='ready' THEN 1 ELSE 0 END) stale
            FROM external_fields GROUP BY kind,provider,field ORDER BY kind,provider,field""",(time.time(),))
        links=store.all("""SELECT kind,provider,sum(state='manual') manual,
            sum(state='automatic') automatic,sum(state='legacy') legacy,sum(state='rejected') rejected
            FROM external_links GROUP BY kind,provider ORDER BY kind,provider""")
        return dict(fields=rows,links=links)

    default_orders={
        'artist':['MusicBrainz','Discogs','TheAudioDB'],
        'album':['Discogs','MusicBrainz','TheAudioDB','iTunes'],
        'release':['Discogs','MusicBrainz','iTunes'],
    }

    def provider_order(kind):
        defaults=default_orders[kind]
        row=store.one('SELECT value FROM settings WHERE key=?',('provider-order:'+kind,))
        if not row:
            return defaults
        try:
            order=json.loads(row['value'])
            return order if isinstance(order,list) and len(order)==len(defaults) and set(order)==set(defaults) else defaults
        except (ValueError,TypeError):
            return defaults

    @api.get('/providers/order/{kind}')
    def get_provider_order(kind:str):
        if kind not in default_orders:
            raise HTTPException(422,'Neplatný typ entity.')
        return {'kind':kind,'order':provider_order(kind)}

    @api.put('/providers/order/{kind}')
    def set_provider_order(kind:str,body:dict):
        if kind not in default_orders:
            raise HTTPException(422,'Neplatný typ entity.')
        order=body.get('order')
        allowed=default_orders[kind]
        if not isinstance(order,list) or len(order)!=len(allowed) or any(not isinstance(x,str) for x in order) or set(order)!=set(allowed):
            raise HTTPException(422,'Pořadí musí obsahovat každého podporovaného poskytovatele právě jednou.')
        store.execute('INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                      ('provider-order:'+kind,json.dumps(order)))
        return {'kind':kind,'order':order}

    @api.get('/deferred-status')
    def deferred_status():
        return dict(pending=store.one("SELECT count(*) n FROM external_fields WHERE field='detail' AND state='pending'")['n'],
                    failed=store.one("SELECT count(*) n FROM external_fields WHERE field='detail' AND state='failed'")['n'],
                    exhausted=store.one("SELECT count(*) n FROM settings WHERE key GLOB 'external-exhausted:*'")['n'])

    @api.post('/deferred-reset')
    def deferred_reset():
        with lock:
            if running:
                raise HTTPException(409,'Nejprve pozastavte dávku.')
            with store.connect() as c:
                c.execute("DELETE FROM settings WHERE key GLOB 'external-exhausted:*' OR key GLOB 'external-attempts:*'")
                c.execute("UPDATE external_fields SET expires=0 WHERE field='detail' AND state IN ('pending','failed')")
        return {'ok':True}

    @api.get('/provider-status')
    def provider_status():
        return p.transport_status(manager.status())

    @api.get('/completeness')
    def provider_completeness():
        rows=store.all("""SELECT provider,count(*) total,
            sum(CASE WHEN state='ready' THEN 1 ELSE 0 END) ready,
            sum(CASE WHEN state='missing' THEN 1 ELSE 0 END) missing,
            sum(CASE WHEN state='failed' THEN 1 ELSE 0 END) failed
            FROM external_fields GROUP BY provider ORDER BY provider""")
        return {'providers':rows}

    @api.post('/providers/{provider}/test')
    def test_provider(provider:str):
        if provider not in ('MusicBrainz','Discogs','TheAudioDB','iTunes'):
            raise HTTPException(422,'Neznámý poskytovatel.')
        if provider not in manager.adapters:
            return dict(provider=provider,state='disabled',retry=0)
        result=manager.attempt(provider,'test',{})
        return dict(provider=provider,state=result.state,retry=result.retry)
    
    def state():
        row = store.one('SELECT value FROM settings WHERE key=?',(JOB,))
        return json.loads(row['value']) if row else {'state':'idle'}

    def save(job):
        with store.connect() as c:
            payload = json.dumps(job)
            c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(JOB,payload))
            c.execute("""INSERT INTO external_jobs(id,mode,state,scope,checkpoint,updated)
                VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET mode=excluded.mode,
                state=excluded.state,scope=excluded.scope,checkpoint=excluded.checkpoint,
                updated=excluded.updated""",
                (JOB,'recheck' if job.get('recheck') else 'enrich' if job.get('enrich') else 'identify',job['state'],
                 json.dumps({'automatic':job.get('automatic',False),'scope':job.get('scope','all'),'mode':job.get('mode','missing')}),payload,time.time()))

    def worker():
        nonlocal running
        page=deque()
        try:
            while True:
                job = state()
                if job['state']!='running':
                    return
                if job.get('recheck'):
                    row=store.one("SELECT r.id"+AUTO_RELEASES+" AND r.id>? ORDER BY r.id LIMIT 1",(job['cursor'],))
                elif job.get('enrich'):
                    if not page:
                        page.extend(enrichment_page(store,job,manager.adapters))
                    row=page[0] if page else None
                else:
                    row = store.one("""SELECT r.id FROM releases r WHERE r.id>?
                        AND NOT EXISTS(SELECT 1 FROM articles WHERE kind='release' AND entity=r.id
                        AND source='MusicBrainz') ORDER BY r.id LIMIT 1""",(job['cursor'],))
                if not row:
                    with lock:
                        save(dict(job,state='done',error='',retry_at=0))
                    return
                release = row['id']
                try:
                    if job.get('recheck'):
                        status=external(recheck,store,release)
                    elif job.get('enrich'):
                        mode=job.get('mode','missing')
                        results=inspect_alternative_fields(store,manager,row['kind'],row['entity'],mode)
                        if store.one("SELECT 1 FROM external_links WHERE kind=? AND entity=? AND provider='Wikidata' AND state='manual'",(row['kind'],row['entity'])):
                            try:
                                status=external(enrich_wikidata,store,row['kind'],row['entity'],mode,True) or 'skipped'
                            except HTTPException:
                                status='skipped'
                        elif 'MusicBrainz' in manager.adapters and store.one(primary_entities(mode)+" AND a.kind=? AND a.entity=?",(row['kind'],row['entity'])):
                            try:
                                status=external(enrich,store,row['kind'],row['entity'],True,mode)
                            except HTTPException:
                                status='skipped'
                        else:
                            status='skipped'
                        if any(x['state']=='ready' for x in results):
                            status='linked'
                    else:
                        status = external(identify,store,release,job['automatic'],manager,provider_order('release'))
                except Temporary as exc:
                    attempts=job.get('attempts',0)+1
                    delay=max(exc.retry,p.BACKOFF[min(attempts-1,len(p.BACKOFF)-1)])
                    with lock:
                        if state()['state']!='running':
                            return
                        if attempts>6:
                            save(dict(job,state='paused',error=exc.detail,retry_at=0))
                            return
                        save(dict(job,error=exc.detail,attempts=attempts,retry_at=time.time()+delay))
                    note('Core','Dávka','Čekám na opakování',retry=delay)
                    if wait_for_retry(interrupted,delay):
                        return
                    continue
                except HTTPException as exc:
                    if exc.status_code in (429,502):
                        with lock:
                            save(dict(job,state='paused',error=str(exc.detail)))
                        return
                    status = 'skipped' if job.get('enrich') else 'review'
                if status=='review' and not job.get('recheck'):
                    store.execute("INSERT OR IGNORE INTO settings VALUES(?,'[]')",(REVIEW+release,))
                with lock:
                    job[status]+=1
                    if status=='review' and not job.get('recheck'):
                        entry=store.one('SELECT value FROM settings WHERE key=?',(REVIEW+release,))
                        if entry and entry['value']=='[]':
                            job['unmatched']=job.get('unmatched',0)+1
                    save(dict(job,cursor=release,state=state()['state'],attempts=0,retry_at=0,error=''))
                    if page:
                        page.popleft()
        except Exception:
            with lock:
                save(dict(state(),state='paused',error='Úloha přerušena. Zkontrolujte data a pokračujte.'))
        finally:
            with lock:
                running = False

    @api.get('')
    def report(offset:int=0):
        with lock:
            job = state()
            active = running
            if job['state']=='running' and not running:
                job['state']='paused'
        sql = """ FROM settings s JOIN releases r ON r.id=substr(s.key,length('info-review:')+1)
            JOIN albums a ON a.id=r.album_id WHERE s.key GLOB 'info-review:*'
            AND EXISTS(SELECT 1 FROM catalog WHERE release_id=r.id)
            AND NOT EXISTS(SELECT 1 FROM articles WHERE kind='release' AND entity=r.id AND source='MusicBrainz')"""
        items = store.all("""SELECT a.artist,a.title,r.id,json_array_length(s.value) hits,(SELECT track_id FROM catalog
            WHERE release_id=r.id LIMIT 1) track"""+sql+' ORDER BY a.artist,a.title,r.id LIMIT 10 OFFSET ?',
                          (max(0,offset),))
        flagged=store.all("""SELECT a.artist,a.title,r.id,min(c.track_id) track FROM external_fields f
            JOIN releases r ON r.id=f.entity JOIN albums a ON a.id=r.album_id JOIN catalog c ON c.release_id=r.id
            WHERE f.kind='release' AND f.provider='MusicBrainz' AND f.field='automatic_check' AND f.state='review'
            GROUP BY r.id ORDER BY a.artist,a.title,r.id LIMIT 10 OFFSET ?""",(max(0,offset),))
        return dict(job,flagged=flagged,flagged_total=store.one("SELECT count(*) n FROM external_fields f JOIN releases r ON r.id=f.entity WHERE f.kind='release' AND f.provider='MusicBrainz' AND f.field='automatic_check' AND f.state='review'")['n'],active=active,items=items,total=store.one('SELECT count(*) n'+sql)['n'])

    @api.post('/defer/{release}')
    def defer(release:str):
        store.execute('DELETE FROM settings WHERE key=?',(REVIEW+release,))
        return {'ok':True}

    @api.post('/{action}')
    def change(action:str,mode:str='missing',scope:str='all'):
        nonlocal running
        with lock:
            job = state()
            if action=='pause' and running:
                save(dict(job,state='paused',retry_at=0))
                interrupted.set()
                return {'ok':True}
            if running:
                raise HTTPException(409,'Úloha ještě běží.')
            if 'MusicBrainz' not in manager.adapters and (action in ('start','recheck') or
                    (action=='resume' and (job.get('automatic') or job.get('recheck')))):
                raise HTTPException(409,'Pro automatickou identifikaci zapněte MusicBrainz nebo spusťte ruční výběr.')
            if action in ('start','suggest','enrich','recheck'):
                if mode not in ('missing','incremental','retry','expired','refresh'):
                    raise HTTPException(422,'Neplatný režim aktualizace.')
                if scope not in ('artist','album','release','all') or (action!='enrich' and scope!='all'):
                    raise HTTPException(422,'Neplatný rozsah.')
                job = dict(cursor='',mode=mode,scope=scope,recheck=action=='recheck',enrich=action=='enrich',automatic=action=='start',linked=0,review=0,skipped=0)
                if action=='recheck':
                    job['planned']=store.one('SELECT count(*) n'+AUTO_RELEASES)['n']
                elif action=='enrich':
                    job['planned']=store.one("SELECT count(*) n FROM ("+enrichment_entities(job['mode'],manager.adapters,job.get('scope','all'))+")")['n']
                else:
                    job['planned']=store.one("""SELECT count(*) n FROM releases r WHERE NOT EXISTS(
                        SELECT 1 FROM articles WHERE kind='release' AND entity=r.id AND source='MusicBrainz')""")['n']
            elif action!='resume' or 'cursor' not in job or job['state']=='done':
                raise HTTPException(409,'Spusťte novou úlohu.')
            interrupted.clear()
            save(dict(job,state='running',error='',attempts=0,retry_at=0))
            running = True
            threading.Thread(target=worker,daemon=True).start()
        return {'ok':True}
    return api
