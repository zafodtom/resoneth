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
        row['dr_source']='tag' if row.get('dr') else METHOD if row.get('dynamic_range',{}).get('value') is not None else None
    return dict(tracks=rows,album=album(rows))

def record(engine,result):
    dr=result.get('dynamic_range')
    if not dr or dr.get('method')!=METHOD or not result.get('payload'):return
    engine.store.execute('INSERT OR REPLACE INTO import_analysis VALUES(?,?,?,?,?,?)',
        (result['payload'],METHOD,result['decoder'],result.get('pcm_method','native PCM'),
         json.dumps(dr),engine.clock()))

def missing_global(engine,after='',count=False):
    # Keyset iteration; no huge in-memory list or per-album decoder pass.
    select='COUNT(*) AS n' if count else 't.id,t.path source,t.title,t.size,t.mtime_ns,t.dr,t.album_dr,s.digest'
    rows=engine.store.all(f'''SELECT {select} FROM tracks t JOIN sources s ON s.track_id=t.id
        WHERE t.id>? AND (t.dr IS NULL OR t.dr='') AND s.digest IS NOT NULL AND s.digest<>''
        AND (lower(t.path) LIKE '%.flac' OR lower(t.path) LIKE '%.dsf')
        AND NOT EXISTS (SELECT 1 FROM import_analysis a WHERE a.audio_identity=s.digest
          AND a.method=? AND json_extract(a.result,'$.value') IS NOT NULL)
        '''+('' if count else ' ORDER BY t.id LIMIT 1'),(after,METHOD))
    return rows[0]['n'] if count else rows[0] if rows else None

def control(engine,release,action):
    job=status(engine)
    if action=='resume' and engine.store.one("SELECT 1 FROM import_jobs WHERE state NOT IN ('completed','cancelled','failed','rolled_back')"):
        raise HTTPException(409,'Počkejte na dokončení importu.')
    if action in ('start','start_missing'):
        if job['state'] in ('running','paused') or not engine.online() or engine.store.one("SELECT 1 FROM import_jobs WHERE state NOT IN ('completed','cancelled','failed','rolled_back')"):
            raise HTTPException(409,'Probíhá měření nebo Worker není dostupný.')
        if release=='all':
            if action!='start_missing':raise HTTPException(422,'Globálně lze měřit jen chybějící DR.')
            total=missing_global(engine,count=True)
            job=dict(release='all',method=METHOD,state='running' if total else 'completed',index=0,total=total,
                last_id='',errors=0)
            save(engine,job)
            return job
        rows=tracks(engine,release)
        if not rows or len(rows)>2000 or any(not t['digest'] or reserved_path(t['source']) or
            not t['source'].lower().endswith(('.flac','.dsf')) for t in rows):
            raise HTTPException(409,'Vyberte indexované vydání FLAC nebo DSF s audio otisky.')
        if action=='start_missing':
            display=results(engine,release)['tracks']
            targets={r['id'] for r in display if not r.get('dr') and r.get('dynamic_range',{}).get('value') is None}
            rows=[r for r in rows if r['id'] in targets]
        job=dict(release=release,method=METHOD,state='running' if rows else 'completed',index=0,total=len(rows),revision=signature(rows),errors=0)
        if action=='start_missing':job['targets']=[r['id'] for r in rows]
    else:
        if job.get('release')!=release or (job['state'],action) not in (
                ('running','pause'),('paused','resume'),('running','cancel'),('paused','cancel')):
            raise HTTPException(409,'Stav měření se změnil.')
        job['state']={'pause':'paused','resume':'running','cancel':'cancelled'}[action]
    save(engine,job)
    return job

def tick(engine):
    job=status(engine)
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
            cached=engine.store.one("SELECT result FROM import_analysis WHERE audio_identity=? AND method=? ORDER BY measured DESC,version DESC,parameters DESC LIMIT 1",(row['digest'],METHOD))
            if cached and json.loads(cached['result']).get('value') is not None:
                file=safe_path(engine.root,row['source'],file=True)
                if (stat_info(file)!={k:row[k] for k in ('size','mtime_ns')} or
                    fingerprint(file,lambda:None)!=row['digest']):raise ValueError('Stale source')
                job['reused']=job.get('reused',0)+1
                advance(engine,job,rows)
                return
            files=[{k:row[k] for k in ('source','size','mtime_ns','digest')}]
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
    row=job.get('row') or missing_global(engine,job['last_id'])
    if not row:
        job['state']='partial' if job['errors'] else 'completed'
        job['total']=job['index']
        save(engine,job);return
    try:
        current=engine.store.one('SELECT t.path source,t.size,t.mtime_ns,s.digest FROM tracks t JOIN sources s ON s.track_id=t.id WHERE t.id=?',(row['id'],))
        if current!={k:row[k] for k in ('source','size','mtime_ns','digest')} or reserved_path(row['source']):raise ValueError('Stale track')
        if 'request' not in job:
            files=[{k:row[k] for k in ('source','size','mtime_ns','digest')}]
            job['row']=row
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
    job.pop('request',None);job.pop('row',None)
    job['last_id']=row['id'];job['index']+=1;job['total']=max(job['index'],job['total'])
    save(engine,job)
