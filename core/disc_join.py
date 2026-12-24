"""Owner-confirmed regrouping of complete discs. No media file operations."""
import hashlib
import json
import sqlite3
import time
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import Field

from .backup import copy_db
from .catalog import DISC_MARK, key, validate
from .models import Model


class Join(Model):
    source: str = Field(min_length=1,max_length=128)
    disc: int = Field(ge=1,le=9999)
    confirm: str = ''
    choices: dict[str,Literal['target','source']] = Field(default_factory=dict)


def album_key(title):
    return key(DISC_MARK.sub(' ',title).strip(' -_.')) or key(title)


def candidates(c,target):
    row=c.execute("""SELECT a.id,a.artist,a.title FROM releases r JOIN albums a ON a.id=r.album_id
        WHERE r.id=?""",(target,)).fetchone()
    if not row:
        raise HTTPException(404,'Vydání již není dostupné.')
    editions=c.execute("""SELECT r.id,r.album_id,a.title,r.folder,min(x.edition) edition,count(*) n,
        min(t.disc) first_disc,max(t.disc) last_disc,min(x.year) year
        FROM albums a JOIN releases r ON a.id=r.album_id JOIN catalog x ON r.id=x.release_id
        JOIN tracks t ON x.track_id=t.id WHERE a.artist=?
        GROUP BY r.id ORDER BY a.title,r.folder,r.id""",(row[1],))
    return [dict(e) for e in editions if e['album_id']==row[0] or album_key(e['title'])==album_key(row[2])]


def collect(c,kind,entity):
    # Store values with their source. A blank is a real choice, not a missing value.
    result={}
    prefix=f'provenance:{kind}:{entity}:'
    for source,lang,payload in c.execute("SELECT source,language,data FROM articles WHERE kind=? AND entity=? AND source!='pending'",(kind,entity)):
        for field,value in json.loads(payload).items():
            k=f'{lang}:{field}'
            if k in result:
                raise HTTPException(409,'Před sloučením sjednoťte překrývající se údaje v článku.')
            result[k]=('article',value,source)
    for provider,ext,field,value,updated in c.execute("SELECT provider,external_id,field,value,updated FROM selected_facts WHERE kind=? AND entity=?",(kind,entity)):
        if 'und:'+field in result:
            raise HTTPException(409,'Nejprve sjednoťte uložené údaje bez určení jazyka.')
        result['und:'+field]=('fact',value,provider,ext,updated)
    for lang,field in c.execute("SELECT language,field FROM suppressed_fields WHERE kind=? AND entity=?",(kind,entity)):
        result.setdefault(f'{lang}:{field}',('blank','Vymazáno'))
    for k in list(result):
        meta=c.execute('SELECT value FROM settings WHERE key=?',(prefix+k,)).fetchone()
        result[k]+=((meta[0] if meta else None),)
    for provider,ext,state in c.execute("SELECT provider,external_id,state FROM external_links WHERE kind=? AND entity=? ORDER BY provider,external_id",(kind,entity)):
        result.setdefault('ID:'+provider,('links',[]))[1].append((ext,state))
    image='info-image:'+kind+':'+entity
    for label,name in [('Obrázek',image),('Obal','cover:'+entity)]:
        data=c.execute('SELECT value FROM settings WHERE key=?',(name,)).fetchone()
        if data:
            credit=c.execute('SELECT value FROM settings WHERE key=?',(name+':credit',)).fetchone()
            result[label]=('image',hashlib.sha256(data[0]).hexdigest()[:16],data[0],credit[0] if credit else None)
    if kind=='release':
        chosen=c.execute('SELECT track_id FROM illustrations WHERE release_id=?',(entity,)).fetchone()
        if chosen:
            result['Obal']=('illustration',chosen[0])
    return dict(sorted(result.items()))


def apply_fields(c,kind,ids,merged):
    dst,src=ids
    now=time.time()
    for table in ('articles','external_links','external_fields','selected_facts','suppressed_fields'):
        c.execute(f'DELETE FROM {table} WHERE kind=? AND entity IN (?,?)',(kind,dst,src))
    for entity in ids:
        image=f'info-image:{kind}:{entity}'
        c.execute("DELETE FROM settings WHERE key IN (?,?,?,?,?) OR instr(key,?)=1",
                  (image,image+':credit','cover:'+entity,'info-review:'+entity,'cover:'+entity+':credit',f'provenance:{kind}:{entity}:'))
    if kind=='release':
        c.execute('DELETE FROM illustrations WHERE release_id IN (?,?)',ids)
    articles={}
    for k,entry in merged.items():
        typ,value,*extra=entry
        if typ=='links':
            c.executemany("INSERT INTO external_links VALUES(?,?,?,?,?,?)",
                          ((kind,dst,k[3:],ext,state,now) for ext,state in value))
        elif typ=='image':
            name='cover:'+dst if k=='Obal' else f'info-image:{kind}:{dst}'
            c.execute('INSERT INTO settings VALUES(?,?)',(name,extra[0]))
            if extra[1]:
                c.execute('INSERT INTO settings VALUES(?,?)',(name+':credit',extra[1]))
        elif typ=='illustration':
            c.execute('INSERT INTO illustrations VALUES(?,?)',(dst,value))
        else:
            lang,field=k.split(':',1)
            if typ=='article':
                articles.setdefault((extra[0],lang),{})[field]=value
            elif typ=='fact':
                c.execute('INSERT INTO selected_facts VALUES(?,?,?,?,?,?,?)',(kind,dst,extra[0],extra[1],field,value,extra[2]))
            elif typ=='blank':
                c.execute('INSERT INTO suppressed_fields VALUES(?,?,?,?)',(kind,dst,lang,field))
            if extra[-1]:
                c.execute('INSERT INTO settings VALUES(?,?)',(f'provenance:{kind}:{dst}:{k}',extra[-1]))
    for (source,lang),data in articles.items():
        c.execute('INSERT INTO articles VALUES(?,?,?,?,?,?)',(kind,dst,source,lang,now,json.dumps(data)))


def register(api,store):
    @api.get('/discs/{target}')
    def options(target:str):
        with store.connect() as c:
            return candidates(c,target)

    @api.post('/discs/{target}')
    def join(target:str,body:Join):
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE' if body.confirm else 'BEGIN')
            if c.execute("SELECT 1 FROM jobs WHERE state IN ('running','cancelling')").fetchone():
                raise HTTPException(409,'Počkejte na dokončení indexace.')
            if c.execute("SELECT 1 FROM external_jobs WHERE state='running'").fetchone():
                raise HTTPException(409,'Počkejte na dokončení doplňování údajů.')
            src=body.source
            rows={e['id']:e for e in candidates(c,target)}
            if src==target or src not in rows or target not in rows:
                raise HTTPException(409,'Vyberte dvě vydání stejného alba.')
            a,b=rows[target],rows[src]
            if b['first_disc']!=b['last_disc']:
                raise HTTPException(409,'Připojovat lze vždy jedno celé CD.')
            if c.execute('SELECT 1 FROM tracks t JOIN catalog x ON x.track_id=t.id WHERE release_id=? AND max(1,t.disc)=?',(target,body.disc)).fetchone():
                raise HTTPException(409,'Tento disk už v cílovém vydání existuje.')
            dest_album,old_album=a['album_id'],b['album_id']
            entities=[('release',(target,src))]
            if dest_album!=old_album:
                if c.execute('SELECT 1 FROM releases WHERE album_id=? AND id<>?',(old_album,src)).fetchone():
                    raise HTTPException(409,'Zdrojové album má další vydání. Jeho profil musí zůstat samostatný.')
                entities.append(('album',(dest_album,old_album)))
            tracks=[tuple(r) for r in c.execute("""SELECT x.release_id,t.id,t.title,t.disc,t.track,t.album,t.path,x.edition,
                (SELECT max(updated) FROM edits WHERE track_id=t.id) FROM catalog x JOIN tracks t ON t.id=x.track_id
                WHERE x.release_id IN (?,?) ORDER BY x.release_id,t.id""",(target,src))]
            conflict=[]
            changes=[]
            preferred=[tuple(r) for r in c.execute("SELECT * FROM choices WHERE album_id IN (?,?) ORDER BY album_id",(dest_album,old_album))]
            digest=hashlib.sha256(repr((a,b,body.disc,tracks,preferred)).encode())
            for kind,ids in entities:
                left,right=[collect(c,kind,i) for i in ids]
                digest.update(repr((left,right)).encode())
                merged=left.copy()
                for k,v in right.items():
                    if k in left and v!=left[k]:
                        name=kind+' · '+k
                        conflict.append(dict(name=name,target=str(left[k][1]),source=str(v[1])))
                        if body.choices.get(name)!='source':
                            continue
                    merged[k]=v
                changes.append((kind,ids,merged))
            token=digest.hexdigest()
            if not body.confirm:
                return dict(token=token,conflicts=conflict,source=b,target=a,disc=body.disc)
            if token!=body.confirm or set(body.choices)!={x['name'] for x in conflict}:
                raise HTTPException(409,'Zkontrolujte všechny konflikty a obnovte náhled.')
            # The write lock excludes other writers. The read connection backs up the committed state.
            backup=store.path.with_name(store.path.name+'.pre-join-'+uuid4().hex+'.sqlite')
            try:
                copy_db(store.path,backup)
            except (OSError,sqlite3.Error,ValueError,RuntimeError) as exc:
                raise HTTPException(503,'Zálohu se nepodařilo ověřit. Sloučení bylo zrušeno.') from exc
            for args in changes:
                apply_fields(c,*args)
            c.execute("DELETE FROM choices WHERE release_id=?",(src,))
            if any(r[1]==src for r in preferred):
                c.execute('INSERT OR IGNORE INTO choices VALUES(?,?)',(dest_album,target))
            c.execute('UPDATE edition_keys SET joined=1 WHERE release_id=?',(target,))
            for release,track,_,disc,*_ in tracks:
                if release!=src:
                    if disc<1:
                        c.execute('UPDATE tracks SET disc=1 WHERE id=?',(track,))
                        c.execute("INSERT OR REPLACE INTO edits VALUES(?,'disc',?)",(track,time.time()))
                    continue
                c.execute('UPDATE tracks SET disc=?,album=? WHERE id=?',(body.disc,a['title'],track))
                for field in (('disc','album') if old_album!=dest_album else ('disc',)):
                    c.execute("INSERT OR REPLACE INTO edits VALUES(?,?,?)",(track,field,time.time()))
            c.execute('UPDATE catalog SET release_id=? WHERE release_id=?',(target,src))
            c.execute('UPDATE identities SET release_id=?,album_id=? WHERE release_id=?',(target,dest_album,src))
            c.execute('DELETE FROM releases WHERE id=?',(src,))
            if old_album!=dest_album:
                c.execute('DELETE FROM albums WHERE id=?',(old_album,))
            validate(c)
            return dict(ok=True,backup=backup.name)
