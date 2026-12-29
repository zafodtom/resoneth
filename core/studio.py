"""Studio endpoints share the Core's database and LAN middleware."""
import time
import json
import re
import sqlite3
from typing import Literal
from fastapi import APIRouter, HTTPException, Query, Response
from .management import normalize, CREDITS
from pydantic import Field
from .db import uid
from .catalog import key
from .dr import apply_catalog_display, apply_release_display, DISPLAY_DR_SQL, DR_NUMBER_SQL
from .models import Model
from . import playlists as lists

class ScanSettings(Model):
    full: bool

class Aliases(Model):
    aliases: list[str] = Field(min_length=1,max_length=900)

class Batch(Aliases):
    main: str = Field(default='',max_length=100)
    sub: str = Field(default='',max_length=100)
    reset: bool = False

class Node(Model):
    main: str = Field(max_length=100)
    sub: str = Field(default='',max_length=100)

class Mapping(Node):
    alias: str = Field(max_length=500)

class Name(Model):
    name: str = Field(min_length=1,max_length=100)

class PlaylistDetails(Name):
    description: str = Field(default='',max_length=500)
    cover: str | None = Field(default=None,max_length=5600000)

class PlaylistBatch(Model):
    sort:str='position'
    desc:bool=False
    q:str=Field(default='',max_length=200)
    codec:str=Field(default='',max_length=40)
    bits:int=Field(default=0,ge=0)
    rate:int=Field(default=0,ge=0)
    dr:str=Field(default='',max_length=32)
    genre:str=Field(default='',max_length=500)
    sub:str=Field(default='',max_length=500)
    revision: int = Field(ge=0)
    action: Literal['order','remove','add','queue','copy','details']
    ids: list[str] = Field(default_factory=list,max_length=100000)
    name: str = Field(default='',max_length=100)
    description: str = Field(default='',max_length=500)
    cover: str | None = Field(default=None,max_length=5600000)
    device_id: str = ''
    queue_revision: int | None = Field(default=None,ge=0)
    duplicates: bool = False

class QueuePlaylist(Name):
    duplicates: bool = True
    device_id: str
    revision: int = Field(ge=0)

class Edit(Model):
    revision: int = Field(ge=0)
    action: Literal['append','remove','up','down','rename','delete']
    value: str = Field(default='',max_length=100)

def full_scan(store):
    return bool(store.one("SELECT 1 FROM settings WHERE key='full_scan' AND value='1'"))

def studio_router(store):
    router = APIRouter(prefix='/api/v1/studio')
    from .search import register
    register(router,store)

    from .overview import Overview
    snapshot=Overview(store)
    @router.on_event("startup")
    async def start():
        import asyncio
        snapshot.task=asyncio.create_task(snapshot.run())

    @router.on_event("shutdown")
    async def stop():
        import asyncio
        snapshot.task.cancel()
        await asyncio.gather(snapshot.task,return_exceptions=True)

    @router.get('/overview')
    def overview():
        # Scan policy is live configuration and must survive an immediate reload.
        return {**snapshot.read(), 'full':full_scan(store)}

    @router.post('/overview/refresh')
    def refresh_overview():
        snapshot.invalidate()
        return {'queued': True}

    @router.get('/overview/status')
    def overview_status():
        return {**snapshot.status,'sections_state':store.all('SELECT name,revision,built,updated FROM overview_sections')}

    @router.get('/tips/{kind}')
    def tip(kind:Literal['artist','album','track'],exclude:str=''):
        with store.connect() as c:
            c.execute('BEGIN')
            available=""" FROM tracks t JOIN catalog x ON x.track_id=t.id JOIN albums a ON a.id=x.album_id
                WHERE t.id NOT IN (SELECT track_id FROM unavailable)
                  AND t.id NOT IN (SELECT track_id FROM preferences WHERE value=-1) """
            if kind=='album':
                sql="""SELECT a.id,a.title name,a.artist,min(x.year) year,count(*) n,
                    coalesce(min(t.id) FILTER(WHERE t.artwork IS NOT NULL),min(t.id)) cover"""+available+" GROUP BY a.id"
            elif kind=='artist':
                sql="""WITH available AS (SELECT t.id,x.album_id"""+available+""")
                    SELECT p.id,p.name,p.name artist,count(DISTINCT b.album_id) albums,count(DISTINCT b.id) n,
                    'person-'||p.id cover,EXISTS(SELECT 1 FROM settings WHERE key IN ('info-image:artist:'||p.id,'selected-media:'||p.id)) portrait
                    FROM available b JOIN roles r ON r.track_id=b.id JOIN contributors p ON p.id=r.person
                    WHERE r.role IN ('artist','album_artist') GROUP BY p.id"""
            else:
                sql="SELECT t.id,t.id cover,t.title name,t.artist,t.album,t.dr,x.album_id"+available
            row=c.execute('SELECT * FROM ('+sql+') ORDER BY id=?,random() LIMIT 1',(exclude,)).fetchone()
            if row:
                item=dict(row)
                if kind=='track':apply_catalog_display(c,[item])
                return item

    @router.get('/album-tip')
    def album_tip(next_tip:bool=False):
        day=int(time.time()//86400)
        old=store.one("SELECT value FROM settings WHERE key='overview_tip'")
        previous=json.loads(old['value']) if old else {}
        item=previous.get('row',{})
        if not next_tip and previous.get('day')==day and store.one("""SELECT 1 FROM catalog
                WHERE track_id=? AND album_id=? AND track_id NOT IN (SELECT track_id FROM unavailable)
                AND track_id NOT IN (SELECT track_id FROM preferences WHERE value=-1)""",(item.get('cover'),item.get('id'))):
            return item
        row=tip('album',item.get('id',''))
        if row:
            row['default_release']=row['id']
            store.execute("INSERT OR REPLACE INTO settings VALUES('overview_tip',?)",(json.dumps(dict(day=day,row=row)),))
        return row

    @router.put('/albums/{ident}/type')
    def set_type(ident:str,kind:Literal['album','compilation','various','soundtrack']):
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute('UPDATE albums SET kind=?,manual=1 WHERE id=?',(kind,ident)).rowcount:
                raise HTTPException(404,'Album nebylo nalezeno.')
            c.execute('UPDATE catalog SET compilation=?,soundtrack=? WHERE album_id=?',(kind=='compilation',kind=='soundtrack',ident))
        return dict(id=ident,kind=kind)

    @router.get('/jobs')
    def jobs():
        return store.all("SELECT *,max(0,coalesce(ended,?)-started) elapsed FROM jobs ORDER BY started DESC LIMIT 20",(time.time(),))

    @router.post('/jobs/{id}/cancel')
    def cancel(id:str):
        if not store.execute("UPDATE jobs SET state='cancelling' WHERE state='running' AND id=?",(id,)):
            raise HTTPException(409,'Úloha již neběží')
        return {'id':id}

    @router.put('/settings')
    def settings(body:ScanSettings):
        store.execute("""INSERT INTO settings VALUES('full_scan',?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value""",(str(int(body.full)),))
        return body

    @router.get('/genres')
    def genres():
        return store.all("""SELECT g.*,count(*) n FROM genre_map g JOIN track_genres USING(alias)
            GROUP BY alias ORDER BY sort_text(main),sort_text(sub),sort_text(alias),alias""")

    @router.get('/genre-summary')
    def genre_summary():
        return store.one("""SELECT count(DISTINCT CASE WHEN g.assigned=1 THEN track_id END) mapped,
            count(DISTINCT CASE WHEN g.assigned=0 THEN track_id END) pending
            FROM track_genres JOIN genre_map g USING(alias)""")

    @router.get('/years')
    def years():
        return store.all("""SELECT DISTINCT coalesce(nullif(substr(year,1,4),''),'?') AS year
            FROM catalog ORDER BY year DESC""")

    @router.get('/genre-tree')
    def tree():
        return store.all("""WITH nodes AS (
            SELECT main,sub FROM genre_tree UNION SELECT main,'' FROM genre_map
            UNION SELECT main,sub FROM genre_map)
            SELECT n.main,n.sub,count(DISTINCT t.track_id) n,
              EXISTS(SELECT 1 FROM genre_tree x WHERE x.main=n.main AND x.sub=n.sub)
                OR max(coalesce(g.assigned,0)) managed FROM nodes n
            LEFT JOIN genre_map g ON g.main=n.main AND (n.sub='' OR g.sub=n.sub)
            LEFT JOIN track_genres t ON t.alias=g.alias
            GROUP BY n.main,n.sub ORDER BY sort_text(n.main),sort_text(n.sub),n.main,n.sub""")

    def add_node(c,main,sub):
        if not main:
            raise HTTPException(422,'Vyplňte hlavní žánr')
        c.executemany('INSERT OR IGNORE INTO genre_tree VALUES(?,?)',[(main,''),(main,sub)])

    @router.post('/genre-tree')
    def create_node(body:Node):
        with store.connect() as c:
            add_node(c,body.main.strip(),body.sub.strip())
        return body

    @router.post('/genres/preview')
    def preview(body:Aliases):
        aliases = {key(a) for a in body.aliases}
        return store.one('SELECT count(DISTINCT track_id) n FROM track_genres WHERE alias IN ('+
                         ','.join('?'*len(aliases))+')',tuple(aliases))

    @router.put('/genres/batch')
    def batch(body:Batch):
        with store.connect() as c:
            if not body.reset:
                add_node(c,body.main.strip(),body.sub.strip())
            for alias in {key(a) for a in body.aliases}:
                main,sub=body.main.strip(),body.sub.strip()
                if body.reset:
                    original=c.execute("""SELECT genre FROM track_genres JOIN tracks ON id=track_id
                        WHERE alias=? ORDER BY track_id LIMIT 1""",(alias,)).fetchone()
                    main=next((v.strip() for v in original[0].split(';') if key(v)==alias),alias) if original else alias
                    sub=''
                if not c.execute('UPDATE genre_map SET main=?,sub=?,assigned=? WHERE alias=?',
                                 (main,sub,not body.reset,alias)).rowcount:
                    raise HTTPException(404,'Neznámý původní žánr')
        return {'updated':len(set(body.aliases))}

    @router.put('/genres')
    def map_genre(body:Mapping):
        batch(Batch(aliases=[body.alias],main=body.main,sub=body.sub))
        return body

    @router.get('/catalog')
    def catalog(view:Literal['artists','albums','releases','tracks','history']='tracks',
                device:str='',reason:str='',after:float|None=None,before:float|None=None,
                person:str='',role:str='',year:str|None=None,q:str=Query('',max_length=200),artist:str|None=None,album:str|None=None,
                release:str|None=None,genre:str|None=None,codec:str|None=None,
                album_type:str='',bits:int=0,rate:int=0,dr:str='',compilation:bool=False,letter:str=Query('',pattern='^[A-Z#]?$'),sub:str|None=None,
                status:Literal['all','available','missing','issues','no_dr','liked','disliked']='all',
                sort:Literal['year','name','albums','count','duration','artist','disc','recent','album','codec','dr']='name',
                desc:bool=False,offset:int=Query(0,ge=0),limit:int=Query(40,ge=1,le=100)):
        source = """tracks t JOIN catalog c ON c.track_id=t.id JOIN albums a ON a.id=c.album_id LEFT JOIN unavailable u ON u.track_id=t.id
            LEFT JOIN preferences p ON p.track_id=t.id"""
        conditions = []
        args = []
        terms = re.findall(r'[^\W_]+',q)[:12]
        if terms:
            source += ' JOIN tracks_fts ON tracks_fts.rowid=t.rowid'
            conditions.append('tracks_fts MATCH ?')
            args.append(' AND '.join('"'+term+'"*' for term in terms))
        if view=='history':
            for expression,value in [('h.device_id=?',device),('h.reason=?',reason),('h.ended>=?',after),('h.ended<?',before)]:
                if value not in (None,''):
                    conditions.append(expression)
                    args.append(value)
        if person or role:
            conditions.append("t.id IN (SELECT track_id FROM roles WHERE (?='' OR person=?) AND (?='' OR role=?))")
            args.extend((person,person,role,role))
        if year is not None:
            conditions.append("coalesce(nullif(substr(c.year,1,4),''),'?')=?")
            args.append(year)
        if compilation:album_type='compilation'
        for expr,val in [('a.kind',album_type),('t.bits',bits),('t.sample_rate',rate)]:
            if val:
                conditions.append(expr+'=?')
                args.append(val)
        if dr:
            if not dr.isdecimal() or len(dr)>3:raise HTTPException(422,'Neplatný DR filtr')
            conditions.append(DR_NUMBER_SQL+'=?')
            args.append(int(dr))
        if artist is not None:
            if artist.startswith('person:'):
                conditions.append("t.id IN (SELECT track_id FROM roles WHERE person=? AND role IN ('artist','album_artist'))")
                args.append(artist[7:])
            else:
                conditions.append('(t.artist=? OR a.artist=?)')
                args.extend([artist,artist])
        # Old links may refer to a removed carrier or work. A specific carrier
        # takes precedence over the old encompassing work; ambiguous work IDs
        # are not silently redirected to a different physical album.
        chosen=release if release is not None else album
        if chosen is not None and not store.one('SELECT 1 FROM albums WHERE id=?',(chosen,)):
            mapped=store.all("""SELECT DISTINCT m.album_id FROM album_migration m JOIN albums a ON a.id=m.album_id
                WHERE m.old_album=? OR m.old_release=? LIMIT 2""",(chosen,chosen))
            if len(mapped)>1:
                raise HTTPException(409,'Původní odkaz zahrnuje více alb. Vyberte konkrétní album v knihovně.')
            if mapped:chosen=mapped[0]['album_id']
        for column,value in [('a.id',chosen),('t.codec',codec)]:
            if value is not None:
                conditions.append(column+'=?')
                args.append(value)
        if genre is not None:
            conditions.append('''t.id IN (SELECT track_id FROM track_genres JOIN genre_map USING(alias)
                               WHERE main=? AND (?='' OR sub=?))''')
            args.extend([genre,sub or '',sub or ''])
        if status!='all':
            conditions.append(dict(available='u.track_id IS NULL',missing='u.track_id IS NOT NULL',
                issues="c.issues<>''",no_dr="coalesce("+DISPLAY_DR_SQL+",'')=''",liked='p.value=1',disliked='p.value=-1')[status])
        where = ' WHERE '+' AND '.join(conditions) if conditions else ''
        base = ' FROM '+source+where
        if view=='artists':
            sql = """WITH selected AS (SELECT t.id,t.artist,a.artist album_credit,t.duration,a.id aid,
                CASE WHEN t.artwork IS NOT NULL OR EXISTS(SELECT 1 FROM media_info WHERE track_id=t.id AND embedded)
                     OR EXISTS(SELECT 1 FROM settings WHERE key IN ('cover:'||a.id,'info-image:release:'||a.id))
                     OR EXISTS(SELECT 1 FROM illustrations WHERE release_id=a.id) THEN 1 END artwork,u.since"""+base+"""),
                credits AS (
                  SELECT DISTINCT s.id,'person:'||p.id artist_id,p.name artist,s.duration,s.aid,s.artwork,s.since
                  FROM selected s JOIN roles r ON r.track_id=s.id AND r.role IN ('artist','album_artist')
                  JOIN contributors p ON p.id=r.person
                  UNION
                  SELECT id,artist,artist,duration,aid,artwork,since FROM selected s WHERE NOT EXISTS
                      (SELECT 1 FROM roles WHERE track_id=s.id AND role='artist')
                  UNION
                  SELECT id,album_credit,album_credit,duration,aid,artwork,since FROM selected s WHERE NOT EXISTS
                      (SELECT 1 FROM roles WHERE track_id=s.id AND role='album_artist')
                      AND (album_credit<>artist OR NOT EXISTS(SELECT 1 FROM roles WHERE track_id=s.id AND role='artist'))),
                by_album AS (SELECT artist_id,artist,aid,count(*) n,sum(duration) duration,max(artwork) FILTER(WHERE since IS NULL) real_cover,
                    coalesce(min(id) FILTER (WHERE since IS NULL AND artwork IS NOT NULL),
                             min(id) FILTER (WHERE since IS NULL)) cover FROM credits GROUP BY artist_id,aid),
                ranked AS (SELECT *,row_number() OVER (PARTITION BY artist_id ORDER BY real_cover IS NULL,cover IS NULL,aid) rank
                    FROM by_album)
                SELECT artist_id id,artist name,artist,count(*) albums,sum(n) n,sum(duration) duration,
                    group_concat(cover) FILTER (WHERE rank<=4) covers,
                    CASE WHEN artist_id LIKE 'person:%' AND
                      (SELECT count(*) FROM contributors WHERE name=ranked.artist)>1 THEN
                        coalesce((SELECT title FROM albums WHERE id=ranked.aid), '')||' · Profil '||substr(artist_id,8,8)
                    ELSE '' END identity_hint
                FROM ranked WHERE artist<>'' GROUP BY artist_id"""
        elif view in ('albums','releases'):
            group = 'a.id'
            extra = """,a.folder,a.kind album_type,a.review,
                (SELECT 'person:'||r.person FROM roles r WHERE r.track_id=(SELECT track_id FROM catalog WHERE album_id=a.id ORDER BY track_id LIMIT 1) AND r.role='album_artist' AND r.position=0) artist_key,
                CASE WHEN count(DISTINCT json_extract(c.raw_tags,'$.label'))=1 THEN max(json_extract(c.raw_tags,'$.label')) END label,
                CASE WHEN count(DISTINCT json_extract(c.raw_tags,'$.catalognumber'))=1 THEN max(json_extract(c.raw_tags,'$.catalognumber')) END catalog_number,
                CASE WHEN count(DISTINCT json_extract(c.raw_tags,'$.media'))=1 THEN max(json_extract(c.raw_tags,'$.media')) END medium,
                CASE WHEN count(DISTINCT t.codec)=1 THEN max(t.codec) END codec,
                CASE WHEN count(DISTINCT t.bits)=1 THEN max(t.bits) END bits,
                CASE WHEN count(DISTINCT t.sample_rate)=1 THEN max(t.sample_rate) END sample_rate,
                CASE WHEN count(DISTINCT nullif(t.genre,''))=1 THEN max(t.genre) END genre,
                CASE WHEN count(DISTINCT nullif(c.year,''))=1 THEN max(c.year) END year,
                CASE WHEN count(DISTINCT nullif(c.edition,''))=1 THEN max(c.edition) END edition,
                count(DISTINCT nullif(c.year,''))>1 OR count(DISTINCT nullif(c.edition,''))>1 tag_conflict,
                CASE WHEN count(DISTINCT nullif(t.album_dr,''))=1 THEN max(t.album_dr) END album_dr,
                count(DISTINCT nullif(t.album_dr,''))>1 dr_conflict"""
            sql = f"""SELECT {group} id,a.title name,a.artist,
                coalesce(min(t.id) FILTER (WHERE u.since IS NULL AND t.artwork IS NOT NULL),
                         min(t.id) FILTER (WHERE u.since IS NULL),min(t.id)) cover,
                a.id default_release,count(*) n,sum(t.duration) duration,1 editions,
                a.kind='compilation' compilation,a.kind='soundtrack' soundtrack,count(DISTINCT nullif(t.disc,0)) discs,max(t.disc=0) unknown_disc{extra}"""+base+' GROUP BY '+group
        else:
            extra = ''
            if view=='history':
                extra = ',h.ended,h.elapsed,h.reason,d.name player,h.id event_id'
                base = ' FROM '+source+' JOIN history h ON h.track_id=t.id JOIN devices d ON d.id=h.device_id'+where
            sql = """SELECT t.id,t.title name,t.artist,t.album,t.album_artist,t.disc,t.track,t.duration,
                t.codec,t.bits,t.sample_rate,t.dr,t.album_dr,t.genre,coalesce(p.value,0) preference,
                c.issues,u.since,c.release_id,a.id album_id,"""+(DR_NUMBER_SQL if sort=="dr" else "NULL")+" dr_sort"+extra+base
        if letter:
            sql = 'SELECT * FROM ('+sql+') WHERE initial(name)=?'
            args.append(letter)
        order = {'name':'sort_text(name)','artist':'sort_text(artist)','duration':'duration'}
        if view in ('albums','releases'):
            order['year']='CAST(year AS INTEGER)'
        if view in ('tracks','history'):
            order['disc']='disc DESC,track' if desc else 'disc,track'
            order.update(album='sort_text(album)',codec='sort_text(codec)',dr='CAST(dr_sort AS REAL)')
        else:
            order['count']='n'
        if view=='artists':order['albums']='albums'
        if view=='history':
            order['recent']='ended'
        by = order.get(sort,order['name'])+(' DESC' if desc else '')
        tie = 'event_id' if view=='history' else 'id'
        with store.connect() as c:
            c.execute('BEGIN')
            # Count grouped results once. For flat pages avoid materializing the
            # entire catalogue (and computing DR for rows outside the page).
            grouped=view in ('artists','albums','releases')
            projection='*,count(*) OVER () AS page_total' if grouped else '*'
            if view=='tracks' and sort in ('name','artist','duration') and not letter and (not conditions or conditions==['t.codec=?']):
                # Limit before fetching album, preference, DR and availability data.
                rank=by.replace('name','title')
                page='SELECT t.id FROM tracks t WHERE EXISTS(SELECT 1 FROM catalog WHERE track_id=t.id)'
                if sort=='name':
                    page=page.replace('FROM tracks t','FROM track_order t')
                    rank=rank.replace('sort_text(title)','title')
                if codec is not None:page+=' AND t.codec=?'
                page+=' ORDER BY '+rank+',t.id LIMIT ? OFFSET ?'
                rows=c.execute('WITH page AS MATERIALIZED ('+page+') SELECT * FROM ('+
                    sql.removesuffix(base)+' FROM '+source+
                    ' JOIN page ON page.id=t.id) ORDER BY '+by+',id',(*args,limit,offset))
            else:
                rows=c.execute('SELECT '+projection+' FROM ('+sql+') ORDER BY '+by+','+tie+' LIMIT ? OFFSET ?',(*args,limit,offset))
            items=[dict(row) for row in rows]
            if grouped and items:
                total=items[0]['page_total']
                for item in items:del item['page_total']
            elif grouped and offset==0:
                total=0
            elif view=='tracks' and not letter and conditions==['t.codec=?']:
                total=c.execute('SELECT count(*) FROM tracks t JOIN catalog c ON t.id=c.track_id WHERE t.codec=?',args).fetchone()[0]
            elif view=='tracks' and not letter and not conditions:
                total=c.execute('SELECT count(*) FROM catalog').fetchone()[0]
            else:
                total=c.execute('SELECT count(*) FROM ('+sql+')',args).fetchone()[0]
            if view in ('tracks','history'):
                apply_catalog_display(c,items)
                for item in items:item.pop('dr_sort',None)
            elif view in ('albums','releases'):apply_release_display(c,items)
            return {'total':total,'items':items}

    @router.get('/discs/{release}')
    def discs(release:str):
        return store.all('''SELECT t.disc,count(*) n,sum(t.duration) seconds,max(m.discs) expected
            FROM tracks t JOIN catalog c ON t.id=c.track_id LEFT JOIN media_info m ON m.track_id=t.id
            WHERE c.release_id=? GROUP BY t.disc ORDER BY t.disc''',(release,))

    @router.get('/tracks/{id}')
    def detail(id:str):
        row = store.one("""SELECT t.*,c.raw_tags,c.issues,c.release_id,c.album_id,r.kind album_type,r.folder,c.year,c.edition,
            u.since,coalesce(p.value,0) preference FROM tracks t JOIN catalog c ON c.track_id=t.id
            JOIN albums r ON r.id=c.release_id LEFT JOIN unavailable u ON u.track_id=t.id
            LEFT JOIN preferences p ON p.track_id=t.id WHERE t.id=?""",(id,))
        if not row:
            raise HTTPException(404,'Neznámá skladba')
        with store.connect() as c:apply_catalog_display(c,[row])
        row['raw_tags'] = json.loads(row['raw_tags'] or 'null')
        row.update({k:(row['raw_tags'] or {}).get(k,'') for k in CREDITS})
        row['raw_tags']=dict(row['raw_tags'] or {},**{k:row[k] for k in ('title','artist','album','album_artist','genre','disc','track','year')})
        row['cover_source']=store.one("""SELECT CASE
            WHEN EXISTS(SELECT 1 FROM settings WHERE key='cover:'||x.release_id) THEN 'vlastní obrázek'
            WHEN EXISTS(SELECT 1 FROM illustrations WHERE release_id=x.release_id) THEN 'vybraná skladba'
            WHEN m.embedded THEN 'vložený obrázek'
            WHEN t.artwork IS NOT NULL THEN t.artwork
            WHEN EXISTS(SELECT 1 FROM media_info other JOIN catalog a USING(track_id) WHERE a.release_id=x.release_id AND other.embedded) THEN 'jiná skladba vydání'
            WHEN EXISTS(SELECT 1 FROM settings WHERE key='info-image:release:'||x.release_id) THEN 'encyklopedie'
            ELSE 'nezjištěn' END source FROM tracks t JOIN catalog x ON t.id=x.track_id
            LEFT JOIN media_info m ON m.track_id=t.id WHERE t.id=?""",(id,))['source']
        row['roles']=store.all('SELECT role,person,name FROM roles JOIN contributors ON person=id WHERE track_id=? ORDER BY role,position',(id,))
        credit=next((r for r in row['roles'] if r['role']=='album_artist'),None)
        if not credit and (not row['album_artist'] or row['album_artist']==row['artist']):
            credit=next((r for r in row['roles'] if r['role']=='artist'),None)
        row['artist_key']='person:'+credit['person'] if credit else row['album_artist'] or row['artist']
        row['artist_name']=credit['name'] if credit else row['album_artist'] or row['artist']
        row['genres'] = store.all('SELECT main,sub FROM genre_map JOIN track_genres USING(alias) WHERE track_id=?',(id,))
        row.update(store.one('SELECT count(*) events,max(ended) last,sum(elapsed) listened FROM history WHERE track_id=?',(id,)))
        return row

    @router.get('/playlists')
    def playlists():
        return store.all("""SELECT p.*,count(i.id) n,coalesce(s.value,'') description,
            EXISTS(SELECT 1 FROM settings WHERE key='playlist-cover:'||p.id) custom_cover,
            (SELECT group_concat(track_id) FROM (
             SELECT coalesce(min(x.track_id) FILTER (WHERE t.artwork IS NOT NULL OR m.embedded),min(x.track_id)) track_id
             FROM playlist_items x JOIN catalog g ON g.track_id=x.track_id
             JOIN tracks t ON t.id=x.track_id LEFT JOIN media_info m ON m.track_id=t.id
             JOIN albums r ON r.id=g.release_id WHERE x.playlist_id=p.id
             GROUP BY r.id ORDER BY max(t.artwork IS NOT NULL OR coalesce(m.embedded,0)
                OR EXISTS (SELECT 1 FROM settings WHERE key IN ('cover:'||r.id,'info-image:release:'||r.id))
                OR EXISTS (SELECT 1 FROM illustrations WHERE release_id=r.id)) DESC,min(x.position) LIMIT 4)) covers
            FROM playlists p LEFT JOIN settings s ON s.key='playlist-description:'||p.id LEFT JOIN playlist_items i
            ON p.id=i.playlist_id GROUP BY p.id ORDER BY sort_text(p.name),p.id""")

    @router.get('/playlists/{id}/cover')
    def cover(id:str):
        row=store.one('SELECT value FROM settings WHERE key=?',('playlist-cover:'+id,))
        if not row:
            raise HTTPException(404,'Chybí vlastní obal.')
        return Response(row['value'],media_type='image/jpeg',headers={'Cache-Control':'private, no-cache'})

    def set_cover(c,id,image):
        if image is not None:
            c.execute('DELETE FROM settings WHERE key=?',('playlist-cover:'+id,))
            if image:
                c.execute('INSERT INTO settings VALUES(?,?)',('playlist-cover:'+id,image))

    @router.post('/playlists',status_code=201)
    def create(body:PlaylistDetails):
        image=normalize(body.cover) if body.cover else None
        id = uid()
        if not body.name.strip():
            raise HTTPException(422,'Vyplňte název')
        with store.connect() as c:
            if not c.execute('INSERT OR IGNORE INTO playlists(id,name) VALUES(?,?)',(id,body.name.strip())).rowcount:
                raise HTTPException(409,'Název již existuje')
            set_cover(c,id,image)
            if body.description:
                c.execute('INSERT INTO settings VALUES(?,?)',('playlist-description:'+id,body.description))
        return {'id':id}

    @router.put('/playlists/{id}/batch')
    def playlist_batch(id:str,body:PlaylistBatch):
        image=normalize(body.cover) if body.cover else body.cover
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if id in lists.RATINGS and body.action!='copy':
                raise HTTPException(409,'Členství určuje hodnocení.')
            if lists.header(c,id)['revision']!=body.revision:
                raise HTTPException(409,'Playlist se změnil. Obnovte seznam.')
            sql,args,order=lists.selection(id,body.sort,body.desc,body.q,**{f:getattr(body,f) for f in ('codec','bits','rate','dr','genre','sub')}) if body.action=='copy' else lists.selection(id)
            items=dict(c.execute('SELECT i.id,t.id'+sql+order,args))
            ids=body.ids
            if body.action in ('copy','details'):
                name=body.name.strip()
                if not name:
                    raise HTTPException(422,'Vyplňte název')
                if body.action=='copy':
                    if ids:
                        chosen=set(ids)
                        if len(chosen)!=len(ids) or not chosen<=items.keys():
                            raise HTTPException(422,'Neplatný výběr položek')
                        items={key:item for key,item in items.items() if key in chosen}
                    new=uid()
                    if not c.execute('INSERT OR IGNORE INTO playlists(id,name) VALUES(?,?)',(new,name)).rowcount:
                        raise HTTPException(409,'Název již existuje')
                    c.executemany('INSERT INTO playlist_items VALUES(?,?,?,?)',
                                  ((uid(),new,t,i) for i,t in enumerate(items.values())))
                    c.execute("INSERT INTO settings SELECT ?,value FROM settings WHERE key=?",('playlist-cover:'+new,'playlist-cover:'+id))
                    id=new
                elif not c.execute('UPDATE OR IGNORE playlists SET name=? WHERE id=?',(name,id)).rowcount:
                    raise HTTPException(409,'Název již existuje')
                set_cover(c,id,image)
                c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',('playlist-description:'+id,body.description))
            elif body.action in ('remove','order'):
                chosen=set(ids)
                if not ids or len(chosen)!=len(ids) or not chosen<=items.keys():
                    raise HTTPException(422,'Neplatný výběr položek')
                if body.action=='remove':
                    c.executemany('DELETE FROM playlist_items WHERE playlist_id=? AND id=?',((id,k) for k in ids))
                    ids=[k for k in items if k not in chosen]
                elif len(ids)!=len(items):
                    raise HTTPException(422,'Neúplné pořadí')
                c.execute('UPDATE playlist_items SET position=-position-1 WHERE playlist_id=?',(id,))
                c.executemany('UPDATE playlist_items SET position=? WHERE playlist_id=? AND id=?',
                              ((i,id,k) for i,k in enumerate(ids)))
            else:
                if body.action=='queue':
                    q=c.execute('SELECT revision FROM queues WHERE device_id=?',(body.device_id,)).fetchone()
                    if not q or q[0]!=body.queue_revision:
                        raise HTTPException(409,'Fronta se změnila.')
                    ids=[r[0] for r in c.execute('SELECT track_id FROM queue_entries WHERE device_id=? ORDER BY position',(body.device_id,))]
                if not body.duplicates:
                    seen=set(items.values())
                    ids=[t for t in dict.fromkeys(ids) if t not in seen]
                if not ids:
                    raise HTTPException(422,'Žádné nové skladby')
                try:
                    c.executemany('INSERT INTO playlist_items VALUES(?,?,?,?)',
                                  ((uid(),id,t,i) for i,t in enumerate(ids,len(items))))
                except sqlite3.IntegrityError:
                    raise HTTPException(422,'Neplatná skladba')
            if body.action!='copy':
                c.execute('UPDATE playlists SET revision=revision+1 WHERE id=?',(id,))
        return {'id':id}

    @router.post('/playlists/from-queue',status_code=201)
    def from_queue(body:QueuePlaylist):
        name=body.name.strip()
        if not name:
            raise HTTPException(422,'Vyplňte název')
        id=uid()
        with store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            q=c.execute('SELECT revision FROM queues WHERE device_id=?',(body.device_id,)).fetchone()
            if not q:
                raise HTTPException(404,'Neznámý přehrávač')
            if q[0]!=body.revision:
                raise HTTPException(409,'Fronta se změnila. Otevřete dialog znovu.')
            rows=c.execute('SELECT track_id FROM queue_entries WHERE device_id=? ORDER BY position',(body.device_id,)).fetchall()
            if not body.duplicates:
                rows=list(dict.fromkeys(tuple(r) for r in rows))
            if not rows:
                raise HTTPException(422,'Fronta je prázdná')
            if not c.execute('INSERT OR IGNORE INTO playlists(id,name) VALUES(?,?)',(id,name)).rowcount:
                raise HTTPException(409,'Název již existuje')
            c.executemany('INSERT INTO playlist_items(id,playlist_id,track_id,position) VALUES(?,?,?,?)',((uid(),id,row[0],i) for i,row in enumerate(rows)))
        return {'id':id,'total':len(rows)}

    @router.get('/rating-playlists')
    def systems():
        with store.connect() as c:
            c.execute('BEGIN')
            return [lists.header(c,i) for i in lists.RATINGS]

    @router.get('/playlists/{id}')
    def playlist(id:str,offset:int=Query(0,ge=0),limit:int=Query(40,ge=1,le=100),
                 sort:str='position',desc:bool=False,q:str=Query('',max_length=200),
                 codec:str='',bits:int=0,rate:int=0,dr:str='',genre:str='',sub:str=''):
        with store.connect() as c:
            c.execute('BEGIN')
            row=lists.header(c,id)
            sql,args,order=lists.selection(id,sort,desc,q,codec=codec,bits=bits,rate=rate,dr=dr,genre=genre,sub=sub)
            items=c.execute("""SELECT i.id item_id,i.position,t.id,t.title name,t.artist,t.album,t.duration,
                    t.codec,t.dr,t.bits,t.sample_rate,u.since"""+sql+order+' LIMIT ? OFFSET ?',(*args,limit,offset))
            data=[dict(r) for r in items]
            apply_catalog_display(c,data)
            total=c.execute('SELECT count(*)'+sql,args).fetchone()[0]
            return {**row,'items':data,'total':total}

    @router.put('/playlists/{id}')
    def edit(id:str,body:Edit):
        action,value = body.action,body.value
        with store.connect() as c:
            if not c.execute('UPDATE playlists SET revision=revision+1 WHERE id=? AND revision=?',(id,body.revision)).rowcount:
                raise HTTPException(409,'Playlist byl změněn. Obnovte seznam.')
            if action=='delete':
                c.execute('DELETE FROM playlists WHERE id=?',(id,))
                c.execute('DELETE FROM settings WHERE key IN (?,?)',('playlist-description:'+id,'playlist-cover:'+id))
            elif action=='rename':
                if not value.strip() or not c.execute('UPDATE OR IGNORE playlists SET name=? WHERE id=?',(value.strip(),id)).rowcount:
                    raise HTTPException(409,'Ověřte název playlistu')
            elif action=='append':
                if not c.execute('SELECT 1 FROM tracks WHERE id=?',(value,)).fetchone():
                    raise HTTPException(404,'Neznámá skladba')
                c.execute("""INSERT INTO playlist_items SELECT ?,?,?,coalesce(max(position),-1)+1
                             FROM playlist_items WHERE playlist_id=?""",(uid(),id,value,id))
            else:
                item = c.execute('SELECT position FROM playlist_items WHERE playlist_id=? AND id=?',(id,value)).fetchone()
                if not item:
                    raise HTTPException(404,'Neznámá položka')
                pos = item[0]
                if action=='remove':
                    c.execute('DELETE FROM playlist_items WHERE id=?',(value,))
                    c.execute('UPDATE playlist_items SET position=-position WHERE playlist_id=? AND position>?',(id,pos))
                    c.execute('UPDATE playlist_items SET position=-position-1 WHERE playlist_id=? AND position<0',(id,))
                else:
                    other = pos+(1 if action=='down' else -1)
                    if other<0:
                        raise HTTPException(422,'Mimo playlist')
                    c.execute('UPDATE playlist_items SET position=-1 WHERE id=?',(value,))
                    if not c.execute('UPDATE playlist_items SET position=? WHERE playlist_id=? AND position=?',(pos,id,other)).rowcount:
                        raise HTTPException(422,'Mimo playlist')
                    c.execute('UPDATE playlist_items SET position=? WHERE id=?',(other,value))
        return {'id':id,'revision':body.revision+1}
    return router
