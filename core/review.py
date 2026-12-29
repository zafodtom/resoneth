"""Read-only signal checks and explicit, reversible duplicate acknowledgements."""
import hashlib
import json
import time
from typing import Literal
from fastapi import HTTPException, Query
from pydantic import BaseModel, Field
from protocol.messages import media_path
from .identity import fingerprint
from .db import sort_text

# Fixed expressions, no user-controlled SQL identifiers.
RULES={
    'duration':(1,'Chybí délka. Znovu načtěte technické údaje.','coalesce(duration,0)<=0'),
    'track':(2,'Doplňte číslo skladby.','track<1'),
    'collision':(1,'Stejné číslo na disku. Porovnejte skladby.','track>0 AND copies>1'),
    'gap':(2,'Mezera v číslování. Zkontrolujte pořadí.','track>previous+1'),
    'disc':(2,'Nesouhlasí počet disků. Ověřte album.',"instr(issues,'disc_conflict')>0 OR pos=0 AND (expected>1 OR last_disc>1) AND (coalesce(expected,0)>0 AND expected<>last_disc OR distinct_discs<>last_disc)"),
    'genre':(3,'Doplňte žánr.',"trim(genre)=''"),
    'title':(2,'Doplňte název.',"trim(title)='' OR instr(','||issues||',',',title,')>0"),
    'artist':(2,'Doplňte interpreta.',"trim(artist)=''"),
    'album':(2,'Doplňte album.',"trim(album)=''"),
    'cover':(3,'Chybí obal alba. Vyberte obrázek.',"has_art=0 AND pos=0")
}
SOURCE="""WITH sets AS (
 SELECT x.album_id release_id,count(DISTINCT t.disc) FILTER(WHERE t.disc>0) distinct_discs,
 max(t.disc) last_disc,max(m.discs) expected,
 (max(t.artwork IS NOT NULL OR coalesce(m.embedded,0)) OR EXISTS
 (SELECT 1 FROM settings WHERE key IN ('cover:'||x.release_id,'info-image:release:'||x.release_id,'info-image:album:'||x.album_id))
 OR EXISTS (SELECT 1 FROM illustrations WHERE release_id=x.release_id)) has_art
 FROM catalog x JOIN tracks t ON t.id=x.track_id
 LEFT JOIN media_info m ON m.track_id=t.id
 WHERE t.id NOT IN (SELECT track_id FROM unavailable) GROUP BY x.album_id
), ordered AS (
 SELECT t.id,t.title,t.artist,t.album,t.path,t.duration,t.disc,t.track,t.genre,x.issues,sets.*,
 row_number() OVER w - 1 pos,lag(t.disc) OVER w prev_disc,lag(t.track) OVER w prev_track,
 count(*) OVER (PARTITION BY x.album_id,t.disc,t.track) copies
 FROM catalog x JOIN tracks t ON t.id=x.track_id JOIN sets ON sets.release_id=x.album_id
 WHERE t.id NOT IN (SELECT track_id FROM unavailable)
 WINDOW w AS (PARTITION BY x.album_id ORDER BY t.disc,t.track,t.id)
), items AS MATERIALIZED (
 SELECT id,title,artist,album,path,duration,disc,track,genre,issues,release_id,distinct_discs,last_disc,expected,has_art,pos,
 CASE WHEN prev_disc=disc THEN prev_track ELSE 0 END previous,
 copies
 FROM ordered
), findings AS ("""+" UNION ALL ".join(
    f"SELECT *,{level} severity,'{key}' field FROM items WHERE {expr}"
    for key,(level,_,expr) in RULES.items())+")"

def signature(rows):
    return hashlib.sha256(json.dumps(sorted((r['id'],r['release_id'],r['since']) for r in rows)).encode()).hexdigest()

DUPES="""SELECT s.digest,t.id,t.title,t.artist,t.album,t.path,t.codec,t.dr,t.bits,t.sample_rate,t.duration,
 t.size,t.disc,t.track,x.year,x.edition,x.compilation,x.release_id,u.since,d.membership
 FROM sources s JOIN tracks t ON t.id=s.track_id JOIN catalog x ON x.track_id=t.id
 LEFT JOIN duplicate_reviews d USING(digest) LEFT JOIN unavailable u ON u.track_id=t.id """

class Decision(BaseModel):
    accept:bool
    groups:dict[str,str]=Field(min_length=1,max_length=100)

def register(api,store,music):
    @api.get('/review')
    def review(q:str=Query('',max_length=200),severity:int=Query(0,ge=0,le=3),field:str='',
               offset:int=Query(0,ge=0),track:str='',limit:int=Query(30,ge=1,le=100),
               step:int=Query(0,ge=-1,le=1),pivot:str=Query('',max_length=2000)):
        if step:
            try:
                key=json.loads(pivot)
                if not (isinstance(key,list) and len(key)==5 and type(key[0]) is int and
                        all(isinstance(s,str) for s in key[1:4]) and type(key[4]) is int):
                    raise ValueError()
                # Anchor the next live page to the old sort key, even after resolving the finding.
                op='<' if step<0 else '<='
                row=store.one(SOURCE+f''' SELECT count(*) n FROM findings
                    WHERE (?=0 OR severity=?) AND (?='' OR field=?) AND (?='' OR id=?) AND (?='' OR instr(sort_text(title||' '||artist||' '||album||' '||path),sort_text(?)))
                    AND (severity,field,album,release_id,pos) {op} (?,?,?,?,?)''',(severity,severity,field,field,track,track,q,q,*key))
                target=row['n']-int(step<0)
                offset=max(0,target//limit*limit)
            except (ValueError,OverflowError):
                raise HTTPException(422,'Neplatná pozice nálezu.') from None
        sql=SOURCE+""" SELECT *,count(*) OVER () total FROM findings
            WHERE (?=0 OR severity=?) AND (?='' OR field=?) AND (?='' OR id=?)
            AND (?='' OR instr(sort_text(title||' '||artist||' '||album||' '||path),sort_text(?)))
            ORDER BY severity,field,album,release_id,pos LIMIT ? OFFSET ?"""
        items=store.all(sql,(severity,severity,field,field,track,track,q,q,limit,offset))
        for item in items:
            item['reason']=RULES[item['field']][1]
        return dict(total=items[0]['total'] if items else 0,items=items,offset=offset,index=target-offset if step else 0)

    @api.get('/coverage')
    def coverage():
        return store.one("""WITH editions AS (SELECT x.release_id,count(DISTINCT max(1,t.disc)) discs,
            (max(t.artwork IS NOT NULL OR coalesce(m.embedded,0)) OR EXISTS
             (SELECT 1 FROM settings WHERE key IN ('cover:'||x.release_id,'info-image:release:'||x.release_id,'info-image:album:'||x.album_id))
             OR EXISTS (SELECT 1 FROM illustrations WHERE release_id=x.release_id)) art
            FROM tracks t JOIN catalog x ON t.id=x.track_id LEFT JOIN media_info m ON m.track_id=t.id
            WHERE t.id NOT IN (SELECT track_id FROM unavailable) GROUP BY x.release_id)
            SELECT count(*) editions,count(*) FILTER(WHERE discs>1) multi,count(*) FILTER(WHERE NOT art) missing FROM editions""")

    @api.post('/technical/{track}')
    def technical(track:str):
        from .library import read_tags
        row=store.one("SELECT t.path,t.mtime_ns,t.size,s.digest FROM tracks t JOIN sources s ON t.id=s.track_id WHERE t.id=?",(track,))
        if not row or not row['digest']:
            raise HTTPException(409,'Nejdříve ověřte otisk indexací.')
        try:
            file=media_path(music,row['path'])
            if fingerprint(file,lambda:None)!=row['digest']:
                raise ValueError()
            data=read_tags(file,row['path'])
            stat=file.stat()
            if (stat.st_mtime_ns,stat.st_size)!=(row['mtime_ns'],row['size']) or not (data.get('duration') or 0)>0:
                raise ValueError()
        except Exception:
            raise HTTPException(409,'Soubor se změnil nebo délka není dostupná. Ověřte indexaci.') from None
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute("""UPDATE tracks SET duration=?,sample_rate=?,bits=?,channels=?
                WHERE id=? AND path=? AND mtime_ns=? AND size=? AND EXISTS
                (SELECT 1 FROM sources WHERE track_id=? AND digest=?)""",
                (*(data.get(k) for k in ('duration','sample_rate','bits','channels')),track,row['path'],row['mtime_ns'],row['size'],track,row['digest'])).rowcount:
                raise HTTPException(409,'Obnovte kontrolu.')
            c.execute("UPDATE catalog SET issues=trim(replace(','||issues||',',',duration,',','),',') WHERE track_id=?",(track,))
        return {'ok':True}

    @api.get('/groups')
    def groups(q:str=Query('',max_length=200),status:Literal['pending','accepted','changed','all']='pending',
               offset:int=Query(0,ge=0),limit:int=Query(20,ge=1,le=50)):
        from itertools import groupby
        result=[]
        total=0
        with store.connect() as c:
            rows=c.execute(DUPES+"""WHERE s.digest IN (SELECT digest FROM sources WHERE digest IS NOT NULL
                GROUP BY digest HAVING count(*)>1) ORDER BY s.digest,t.path""")
            needle=sort_text(q)
            for digest,members in groupby(rows,lambda r:r['digest']):
                items=[dict(r) for r in members]
                stamp=signature(items)
                old=items[0]['membership']
                state='accepted' if old==stamp else 'changed' if old else 'pending'
                if status not in ('all',state) and not (status=='pending' and state=='changed'):
                    continue
                if needle and not any(needle in sort_text(r['path']+' '+r['artist']+' '+r['title']+' '+r['album']) for r in items):
                    continue
                total+=1
                if offset<total<=offset+limit:
                    reason='Různá vydání' if len({r['release_id'] for r in items})>1 else 'Shoda uvnitř vydání'
                    if any(r['compilation'] for r in items):
                        reason='Možná kompilace'
                    if len({(r['release_id'],r['disc'],r['track']) for r in items if r['track']})<sum(bool(r['track']) for r in items):
                        reason='Kolize čísel uvnitř vydání'
                    elif len({(r['bits'],r['sample_rate'],r['duration']) for r in items})>1:
                        reason='Shodný otisk s odlišnými technickými údaji'
                    if any(r['since'] for r in items):
                        reason='Prověřit nedostupnou kopii'
                    result.append(dict(digest=digest,stamp=stamp,status=state,items=items,reason=reason))
        return dict(total=total,items=result)

    @api.put('/groups')
    def decide(body:Decision):
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            for digest,stamp in body.groups.items():
                rows=c.execute(DUPES+'WHERE s.digest=?',(digest,)).fetchall()
                if len(rows)<2 or signature(rows)!=stamp:
                    raise HTTPException(409,'Skupina se změnila. Obnovte seznam.')
                if body.accept:
                    c.execute('INSERT OR REPLACE INTO duplicate_reviews VALUES(?,?,?)',(digest,stamp,time.time()))
                else:
                    c.execute('DELETE FROM duplicate_reviews WHERE digest=?',(digest,))
        return {'ok':True}
