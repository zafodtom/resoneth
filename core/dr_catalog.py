"""One persistent read-only library analysis at a time, using the existing worker IPC."""
import json
from fastapi import HTTPException
from .db import uid
from .dr import METHOD,album
from .identity import fingerprint
from .ingest_shared import signature,safe_path,stat_info,reserved_path

KEY='ingest:dr:current'

def status(engine):
    row=engine.store.one('SELECT value FROM settings WHERE key=?',(KEY,))
    return json.loads(row['value']) if row else dict(state='idle')

def save(engine,job):
    now=engine.clock()
    job.setdefault('started',now)
    job.update(updated=now,elapsed=max(0,now-job['started']),success=job.get('index',0)-job.get('errors',0),
               album_id=None if job.get('release')=='all' else job.get('release'))
    engine.store.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(KEY,json.dumps(job)))

def tracks(engine,release):
    return engine.store.all("""SELECT t.id,t.path source,t.title,t.size,t.mtime_ns,t.dr,t.album_dr,s.digest
        FROM tracks t JOIN catalog c ON c.track_id=t.id LEFT JOIN sources s ON s.track_id=t.id
        WHERE c.release_id=? ORDER BY t.disc,t.track,t.id""",(release,))

def results(engine,release):
    rows=tracks(engine,release)
    hits=engine.store.all("""SELECT a.audio_identity,a.result,a.measured FROM import_analysis a
        JOIN sources s ON s.digest=a.audio_identity JOIN catalog c ON c.track_id=s.track_id
        WHERE c.release_id=? AND a.method=? ORDER BY a.measured""",(release,METHOD))
    cached={r['audio_identity']:r for r in hits}
    for row in rows:
        hit=cached.get(row['digest'])
        if hit:row.update(dynamic_range=json.loads(hit['result']),measured=hit['measured'])
        row['dr_source']=METHOD if row.get('dynamic_range',{}).get('value') is not None else 'tag' if row.get('dr') else None
    return dict(tracks=rows,album=album(rows))

def record(engine,result):
    dr=result.get('dynamic_range')
    if not dr or dr.get('value') is None or dr.get('method')!=METHOD or not result.get('payload'):return
    engine.store.execute('INSERT OR REPLACE INTO import_analysis VALUES(?,?,?,?,?,?)',
        (result['payload'],METHOD,result['decoder'],result.get('pcm_method','native PCM'),
         json.dumps(dr),engine.clock()))

def missing_global(engine,after='',count=False,force=False):
    select='COUNT(*) AS n' if count else 't.id,t.path source,t.title,t.size,t.mtime_ns,t.dr,t.album_dr,s.digest,x.album_id'
    sql=f"""SELECT {select} FROM tracks t JOIN sources s ON s.track_id=t.id JOIN catalog x ON x.track_id=t.id
        WHERE t.id>? AND s.digest IS NOT NULL AND s.digest<>''
        AND t.id NOT IN (SELECT track_id FROM unavailable)
        AND (lower(t.path) LIKE '%.flac' OR lower(t.path) LIKE '%.dsf')"""
    args=[after]
    if not force:
        sql+=""" AND coalesce(t.dr,'')='' AND NOT EXISTS
            (SELECT 1 FROM import_analysis a WHERE a.audio_identity=s.digest
             AND a.method=? AND json_extract(a.result,'$.value') IS NOT NULL)"""
        args.append(METHOD)
    return engine.store.one(sql+('' if count else ' ORDER BY t.id LIMIT 1'),args) if not count else engine.store.one(sql,args)['n']


def control(engine,release,action):
    job=status(engine)
    if action=='resume' and engine.store.one("SELECT 1 FROM import_jobs WHERE state NOT IN ('completed','cancelled','failed','rolled_back')"):
        raise HTTPException(409,'Počkejte na dokončení importu.')
    if action in ('start','start_missing','remeasure'):
        if job['state']=='running' and job.get('release')==release and job.get('action')==action:
            return job
        if job['state']=='running' and job.get('release')!=release:
            if release!='all' and not engine.store.one('SELECT 1 FROM albums WHERE id=?',(release,)):
                raise HTTPException(404,'Neznámé album.')
            pending=job.setdefault('pending',[])
            request=[release,action]
            if request not in pending:pending.append(request)
            save(engine,job)
            return job
        if job['state'] in ('running','paused') or not engine.online() or engine.store.one("SELECT 1 FROM import_jobs WHERE state NOT IN ('completed','cancelled','failed','rolled_back')"):
            raise HTTPException(409,'Probíhá měření nebo Worker není dostupný.')
        if release=='all':
            total=missing_global(engine,count=True,force=action!='start_missing')
            job=dict(release='all',action=action,method=METHOD,state='running' if total else 'completed',index=0,total=total,
                last_id='',errors=0)
            save(engine,job)
            return job
        rows=tracks(engine,release)
        if not rows or len(rows)>2000 or any(not t['digest'] or reserved_path(t['source']) or
            not t['source'].lower().endswith(('.flac','.dsf')) for t in rows):
            raise HTTPException(409,'Vyberte indexované album FLAC nebo DSF s audio otisky.')
        if action=='start_missing':
            display=results(engine,release)['tracks']
            targets={r['id'] for r in display if not r.get('dr') and r.get('dynamic_range',{}).get('value') is None}
            rows=[r for r in rows if r['id'] in targets]
        job=dict(release=release,action=action,method=METHOD,state='running' if rows else 'completed',index=0,total=len(rows),revision=signature(rows),errors=0)
        if action=='start_missing':job['targets']=[r['id'] for r in rows]
    else:
        if job.get('release')!=release or (job['state'],action) not in (
                ('running','pause'),('paused','resume'),('running','cancel'),('paused','cancel')):
            raise HTTPException(409,'Stav měření se změnil.')
        if action=='cancel':job.pop('pending',None)
        job['state']={'pause':'paused','resume':'running','cancel':'cancelled'}[action]
    save(engine,job)
    return job

def reuse(engine,job,row):
    cached=engine.store.one("""SELECT result,measured FROM import_analysis WHERE audio_identity=? AND method=?
        ORDER BY measured DESC,version DESC,parameters DESC LIMIT 1""",(row['digest'],METHOD))
    if not cached or json.loads(cached['result']).get('value') is None:return False
    if job.get('action')=='remeasure' and cached['measured']<=job.get('cycle',job['started']):return False
    file=safe_path(engine.root,row['source'],file=True)
    if (stat_info(file)!={k:row[k] for k in ('size','mtime_ns')} or
        fingerprint(file,lambda:None)!=row['digest']):raise ValueError('Stale source')
    job['reused']=job.get('reused',0)+1
    return True


def tick(engine):
    job=status(engine)
    if job.get('pending') and job['state'] in ('completed','partial','stale') and engine.online():
        scope,action=job['pending'][0]
        try:
            following=control(engine,scope,action)
        except HTTPException:
            job['pending']=job['pending'][1:]
            job['queued_error']=scope
            save(engine,job)
            return
        # Overlapping scopes belong to one measurement cycle. Reuse only
        # successes produced during that cycle, even for an explicit remeasure.
        following['cycle']=job.get('cycle',job['started'])
        following['pending']=job['pending'][1:]
        save(engine,following)
        return
    if job['state']!='running':return
    if job.get('release')=='all':
        tick_global(engine,job)
        return
    rows=tracks(engine,job['release'])
    if 'targets' in job:
        targets=set(job['targets']);rows=[r for r in rows if r['id'] in targets]
    if job.get('method')!=METHOD or signature(rows)!=job['revision']:
        job['state']='stale';save(engine,job);return
    row=rows[job['index']]
    try:
        if 'request' not in job:
            if reuse(engine,job,row):
                advance(engine,job,rows)
                return
            files=[{k:row[k] for k in ('source','size','mtime_ns','digest')}]
            job['current']=row['source']
            job['request']=dict(version=1,id=uid(),epoch=uid(),action='catalog_dr',files=files,hash=signature(files))
            save(engine,job)
        req=job['request']
        engine.send(req)
        reply=engine.result(req)
        if reply is None:return
        if not reply['ok']:raise ValueError('Unreadable track')
        result=reply['files'][0]
        if result.get('payload')!=row['digest'] or result.get('dynamic_range',{}).get('method')!=METHOD:
            raise ValueError('Analysis unavailable')
        if stat_info(safe_path(engine.root,row['source'],file=True))!={k:row[k] for k in ('size','mtime_ns')}:
            raise ValueError('Stale track')
        record(engine,result)
        if result['dynamic_range']['value'] is None:job['errors']+=1
    except (OSError,ValueError,KeyError,IndexError,TypeError):
        job['errors']+=1
    advance(engine,job,rows)

def advance(engine,job,rows):
    job.pop('current',None)
    job.pop('request',None)
    job['index']+=1
    if job['index']==job['total']:
        job['state']='partial' if job['errors'] else 'completed'
        if not job['errors']:
            report=results(engine,job['release'])['album']
            if report['value'] is not None:
                engine.store.execute('INSERT OR REPLACE INTO import_analysis VALUES(?,?,?,?,?,?)',
                    ('album:'+signature([r['digest'] for r in rows]),METHOD,'v2','equal track weighting',
                     json.dumps(report),engine.clock()))
    save(engine,job)

def tick_global(engine,job):
    if job.get('method')!=METHOD:
        job['state']='stale';save(engine,job);return
    row=job.get('row') or missing_global(engine,job['last_id'],force=job.get('action','start_missing')!='start_missing')
    if not row:
        job['state']='partial' if job['errors'] else 'completed'
        job['total']=job['index']
        save(engine,job);return
    try:
        current=engine.store.one('SELECT t.path source,t.size,t.mtime_ns,s.digest FROM tracks t JOIN sources s ON s.track_id=t.id WHERE t.id=?',(row['id'],))
        if current!={k:row[k] for k in ('source','size','mtime_ns','digest')} or reserved_path(row['source']):raise ValueError('Stale track')
        if 'request' not in job and job.get('action')=='remeasure' and reuse(engine,job,row):
            job['last_id']=row['id']
            job['index']+=1
            save(engine,job)
            return
        if 'request' not in job:
            files=[{k:row[k] for k in ('source','size','mtime_ns','digest')}]
            job['row']=row
            job['current']=row['source']
            job['request']=dict(version=1,id=uid(),epoch=uid(),action='catalog_dr',files=files,hash=signature(files))
            save(engine,job)
        engine.send(job['request'])
        reply=engine.result(job['request'])
        if reply is None:return
        if not reply['ok']:raise ValueError('Unreadable track')
        result=reply['files'][0]
        if result.get('payload')!=row['digest'] or result.get('dynamic_range',{}).get('method')!=METHOD:
            raise ValueError('Analysis unavailable')
        if stat_info(safe_path(engine.root,row['source'],file=True))!={k:row[k] for k in ('size','mtime_ns')}:
            raise ValueError('Stale track')
        record(engine,result)
        if result['dynamic_range']['value'] is None:job['errors']+=1
    except (OSError,ValueError,KeyError,IndexError,TypeError):
        job['errors']+=1
    job.pop('current',None)
    job.pop('request',None);job.pop('row',None)
    job['last_id']=row['id'];job['index']+=1;job['total']=max(job['index'],job['total'])
    save(engine,job)
