import asyncio
import csv
import io
import ipaddress
import os
import random
import sqlite3
import time
from pathlib import Path
from PIL import Image, ImageOps
from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from .db import Store, uid
from . import touch, ambient
from .library import scan, search, embedded_covers
from .models import Pair, QueueChange, Transport, Transfer, Preference, AnalyticsSetting, ActionEvent
from .players import Players
from .proxy import TrustedProxyMiddleware, origin_allowed, trusted_proxy_ips, public_origins
from .transfer import handoff
from .studio import studio_router, full_scan
from protocol.messages import media_path, MAX_QUEUE, VERSION

APP_VERSION="0.9.0-alpha.18"
def studio_selection(store,body):
    """Expand a Studio shortcut using one read snapshot, retaining playlist duplicates."""
    play_list = body.scope=='playlist' and body.operation=='replace' and body.start
    if (body.operation not in ('append','insert','replace')
            or ((body.start or body.mode!='sequential') and not play_list)
            or (not body.value and body.scope!='random_sample')):
        raise HTTPException(422,'Neplatná operace fronty z katalogu')
    with store.connect() as c:
        c.execute('BEGIN')
        if body.scope=='random_sample':
            return [r[0] for r in c.execute('SELECT id FROM tracks WHERE id NOT IN (SELECT track_id FROM unavailable) AND id NOT IN (SELECT track_id FROM preferences WHERE value=-1) ORDER BY random() LIMIT 100')]
        if body.scope=='playlist':
            from .playlists import header,selection
            if body.playlist_revision!=header(c,body.value)['revision']:
                raise HTTPException(409,'Playlist se změnil. Obnovte seznam.')
            sql,args,order=selection(body.value,getattr(body,'playlist_sort','position'),getattr(body,'playlist_desc',False),
                                     getattr(body,'playlist_query',''),True,body.mode=='random', **{f:getattr(body,'playlist_'+f) for f in ('codec','bits','rate','dr','genre','sub')})
            if body.values:
                c.execute('CREATE TEMP TABLE picked_items(id TEXT PRIMARY KEY)')
                c.executemany('INSERT OR IGNORE INTO picked_items VALUES(?)',((i,) for i in body.values))
                sql+=' AND i.id IN (SELECT id FROM picked_items)'
            rows=c.execute('SELECT t.id'+sql+order+' LIMIT ?',(*args,MAX_QUEUE+1))
        else:
            if body.values and body.scope not in ('catalog_artist','release'):
                raise HTTPException(422,'Neplatný hromadný výběr')
            values=body.values or [body.value]
            c.execute('CREATE TEMP TABLE selected_values(value TEXT PRIMARY KEY)')
            c.executemany('INSERT OR IGNORE INTO selected_values VALUES (?)',((v,) for v in values))
            args=[]
            if body.scope=='catalog_artist':
                clause="""(t.artist IN (SELECT value FROM selected_values WHERE value NOT LIKE 'person:%')
                         OR a.artist IN (SELECT value FROM selected_values WHERE value NOT LIKE 'person:%')
                         OR t.id IN (SELECT track_id FROM roles WHERE role IN ('artist','album_artist')
                            AND person IN (SELECT substr(value,8) FROM selected_values WHERE value LIKE 'person:%')))"""
            elif body.scope=='person':
                clause='t.id IN (SELECT track_id FROM roles WHERE person=?)'
                args.append(body.value)
            elif body.scope=='release':
                clause='a.id IN (SELECT value FROM selected_values)'
            else:
                clause="""t.id IN (SELECT track_id FROM track_genres JOIN genre_map USING(alias)
                    WHERE main=? AND (?='' OR sub=?))"""
                args.extend([body.value,body.sub,body.sub])
            if body.genre_main:
                clause += """ AND t.id IN (SELECT track_id FROM track_genres JOIN genre_map USING(alias)
                    WHERE main=? AND (?=\'\' OR sub=?))"""
                args.extend([body.genre_main,body.genre_sub,body.genre_sub])
            rows=c.execute("""SELECT t.id FROM tracks t JOIN catalog c ON t.id=c.track_id
                JOIN albums a ON a.id=c.album_id
                WHERE t.id NOT IN (SELECT track_id FROM unavailable) AND """+clause+
                " ORDER BY a.artist,a.title,a.folder,t.disc,t.track,t.path LIMIT ?",(*args,MAX_QUEUE+1))
        return [r[0] for r in rows]

def create_app(db_path=None,music_root=None,web_root=None):
    proxy_ips=trusted_proxy_ips(os.environ.get("RESONETH_TRUSTED_PROXY_IPS", ""))
    allowed_origins=public_origins(os.environ.get("RESONETH_ALLOWED_ORIGINS", ""))
    if proxy_ips and allowed_origins:
        raise ValueError("Choose trusted proxy IPs or explicit public origins, not both")
    store=Store(db_path or os.environ.get("RESONETH_DB","/data/resoneth.sqlite"))
    music=Path(music_root or os.environ.get("RESONETH_MUSIC","/music"))
    players=Players(store)
    app=FastAPI(title="Resoneth Core",version=APP_VERSION)
    from .metadata_adapters import configured_manager
    metadata_manager=configured_manager(store)
    app.include_router(studio_router(store))
    from .management import router as management_router
    app.include_router(management_router(store,music))
    from .encyclopedia import router as info_router
    app.include_router(info_router(store,music,metadata_manager))
    from .discovery import batch_router, purge_expired_external_values
    purge_expired_external_values(store)

    async def expire_external_cache():
        while True:
            await asyncio.sleep(60)
            try:
                await asyncio.to_thread(purge_expired_external_values,store)
            except sqlite3.Error:
                continue

    @app.on_event("startup")
    async def start_external_cleanup():
        app.state.external_cleanup=asyncio.create_task(expire_external_cache())

    @app.on_event("shutdown")
    async def stop_external_cleanup():
        task=app.state.external_cleanup
        task.cancel()
        await asyncio.gather(task,return_exceptions=True)
    app.include_router(batch_router(store,metadata_manager))
    from .system import router as system_router
    app.include_router(system_router(store,music,players,APP_VERSION))
    app.state.store=store
    app.state.metadata_manager=metadata_manager
    app.state.players=players
    app.state.scan_task=None
    from .ingest import Ingest, router as ingest_router
    ingest=Ingest(store,music,os.environ.get("RESONETH_IMPORT_REQUESTS"),os.environ.get("RESONETH_IMPORT_RESULTS"),manager=metadata_manager)
    app.state.ingest=ingest
    app.include_router(ingest_router(ingest))
    from .album_editor import router as editor_router
    app.include_router(editor_router(ingest))
    async def import_loop():
        last=0.0
        while True:
            try:
                await asyncio.to_thread(ingest.tick)
                if ingest.configured:await asyncio.to_thread(ingest.finish_imports)
                if ingest.configured and time.monotonic()-last>=ingest.scan_seconds:
                    def detect():
                        with ingest.lock:
                            ingest.discover()
                            ingest.prepare_next()
                    await asyncio.to_thread(detect)
                    last=time.monotonic()
            except Exception:
                # The durable intent remains blocked; never abandon publication on transient failure.
                pass
            await asyncio.sleep(2)
    @app.on_event("startup")
    async def start_import():
        app.state.import_task=asyncio.create_task(import_loop())
    @app.on_event("shutdown")
    async def stop_import():
        task=app.state.import_task
        task.cancel()
        await asyncio.gather(task,return_exceptions=True)
    pair_attempts=[]

    def host_allowed(host):
        configured=os.environ.get("RESONETH_ALLOWED_HOSTS","")
        if configured:
            return host in [h.strip() for h in configured.split(",")]
        # Prevent browser DNS-rebinding to arbitrary Internet hostnames.
        from urllib.parse import urlsplit
        try:
            name=urlsplit("//"+host).hostname or ""
            try:
                addr=ipaddress.ip_address(name)
                return addr.is_private or addr.is_loopback or addr.is_link_local
            except ValueError:
                return bool(name and "." not in name and all(c.isalnum() or c=="-" for c in name))
        except ValueError:
            return False

    @app.middleware("http")
    async def lan_guard(request:Request,call_next):
        if not origin_allowed(request.scope, allowed_origins):
            return JSONResponse({"detail":"Cross-origin access denied"},403)
        if request.method not in ("GET","HEAD","OPTIONS"):
            if request.headers.get("x-resoneth")!="1":
                return JSONResponse({"detail":"Missing Resoneth request header"},403)
            if not request.headers.get("content-type","").startswith("application/json"):
                return JSONResponse({"detail":"JSON required"},415)
        if not host_allowed(request.headers.get("host","")):
            return JSONResponse({"detail":"Unrecognized host"},403)
        return await call_next(request)

    @app.exception_handler(sqlite3.Error)
    async def database_error(request,exc):
        return JSONResponse({"detail":"Databáze Core je nedostupná. Ověřte úložiště, volné místo a oprávnění."},503)

    def device(key):
        d=store.device(key)
        if not d: raise HTTPException(404,"Unknown player")
        return d

    ambient.register(app,store,device)

    def queue_response(id,offset=0,limit=100):
        return store.queue(id,offset,limit)

    @app.get("/api/v1/health")
    def health():
        with store.connect() as c:
            c.execute("SELECT id FROM jobs LIMIT 1").fetchone()
            schema=c.execute("PRAGMA user_version").fetchone()[0]
        if not os.access(store.path,os.W_OK) or not os.access(store.path.parent,os.W_OK|os.X_OK):
            raise HTTPException(503,"Databáze Core není zapisovatelná")
        return {"status":"ok","version":APP_VERSION,"protocol":VERSION,"schema":schema,"touch":1}

    @app.get("/api/v1/library")
    def library(q:str=Query("",max_length=200),offset:int=Query(0,ge=0),limit:int=Query(40,ge=1,le=200),
                artist:str|None=None,album:str|None=None,genre:str|None=None,edition_track:str|None=None):
        return search(store,q,offset,limit,artist,album,genre,edition_track)

    def artist_filter(artist,anchor=''):
        if anchor:
            role=store.one("""SELECT role FROM roles WHERE track_id=? AND role IN ('artist','album_artist')
                ORDER BY role='artist' DESC,position LIMIT 1""",(anchor,))
            if role:
                return """t.id IN (SELECT track_id FROM roles WHERE role IN ('artist','album_artist')
                    AND person IN (SELECT person FROM roles WHERE track_id=? AND role=?))""",(anchor,role['role'])
        return '(t.artist=? OR t.album_artist=?)',(artist,artist)

    @app.get("/api/v1/library/albums")
    def artist_albums(artist:str,offset:int=Query(0,ge=0),limit:int=Query(30,ge=1,le=200),
                      by_release:bool=False,artist_track:str=''):
        clause,args=artist_filter(artist,artist_track)
        if by_release:
            items=store.all("""SELECT album,album_artist,min(t.id) anchor,min(c.year) year,min(c.edition) edition,
                count(*) tracks,count(*) OVER () total FROM tracks t JOIN catalog c ON t.id=c.track_id
                WHERE """+clause+""" AND t.id NOT IN (SELECT track_id FROM unavailable)
                GROUP BY c.album_id ORDER BY album COLLATE NOCASE,album_artist COLLATE NOCASE,year,c.album_id LIMIT ? OFFSET ?""",
                (*args,limit,offset))
            return {"total":items[0]["total"] if items else 0,"items":items}
        total=store.one("SELECT count(*) n FROM (SELECT album,album_artist FROM tracks t WHERE "+clause+
                        " AND t.id NOT IN (SELECT track_id FROM unavailable) GROUP BY album,album_artist)",args)["n"]
        items=store.all("SELECT album,album_artist,count(*) tracks FROM tracks t WHERE "+clause+
                        " AND t.id NOT IN (SELECT track_id FROM unavailable) GROUP BY album,album_artist ORDER BY album COLLATE NOCASE,album_artist COLLATE NOCASE LIMIT ? OFFSET ?",(*args,limit,offset))
        return {"total":total,"items":items}

    @app.get("/api/v1/library/summary")
    def library_summary():
        return {**store.one("SELECT count(*) tracks,count(DISTINCT album_artist) artists FROM tracks"),
                "scan":store.one("SELECT * FROM jobs ORDER BY started DESC LIMIT 1")}

    async def supervise_scan(id,full):
        try:
            await asyncio.to_thread(scan,store,music,id,full=full)
        except Exception:
            # Keep ownership until the terminal state is durable, even across a storage outage.
            ended=time.time()
            delay=1
            while True:
                try:
                    await asyncio.to_thread(store.execute,
                        "UPDATE jobs SET state='failed',ended=?,message=? WHERE id=? AND state IN ('running','cancelling')",
                        (ended,"Indexace přerušena při práci s databází. Zkontrolujte úložiště a spusťte ji znovu.",id))
                    return
                except sqlite3.Error:
                    await asyncio.sleep(delay)
                    delay=min(15,delay*2)

    @app.post("/api/v1/library/scan",status_code=202)
    async def start_scan():
        if app.state.scan_task and not app.state.scan_task.done():
            raise HTTPException(409,"Indexace už běží nebo čeká na zápis výsledku.")
        id=uid()
        full=full_scan(store)
        with store.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT 1 FROM import_reservations LIMIT 1").fetchone():
                raise HTTPException(409,"Probíhá potvrzený import nebo jeho obnova.")
            c.execute("INSERT INTO jobs(id,state,started) VALUES(?,'running',?)",(id,time.time()))
        app.state.scan_task=asyncio.create_task(supervise_scan(id,full))
        return {"id":id}

    @app.get("/api/v1/tracks/{id}/artwork")
    def artwork(id:str):
        saved=store.one("SELECT value FROM settings JOIN catalog ON key='cover:'||release_id WHERE track_id=?",(id,))
        if saved:
            return Response(saved['value'],media_type='image/jpeg',headers={'Cache-Control':'private, no-cache'})
        preferred=store.one("""SELECT s.value,r.folder FROM catalog c JOIN albums r ON r.id=c.release_id
            JOIN settings s ON s.key='import-cover:'||r.id WHERE c.track_id=?""",(id,))
        if preferred and preferred['value'] in (preferred['folder']+'/cover.jpg',preferred['folder']+'/cover.png'):
            try:
                path=media_path(music,preferred['value'])
                if path.is_file():return FileResponse(path,headers={'Cache-Control':'private, no-cache'})
            except (OSError,ValueError):pass
        original_id=id
        chosen=store.one("SELECT i.track_id FROM catalog c JOIN illustrations i USING(release_id) WHERE c.track_id=?",(id,))
        if chosen:
            id=chosen["track_id"]
        row=store.one("SELECT artwork,path,mtime_ns FROM tracks WHERE id=?",(id,))
        if not row:
            raise HTTPException(404,"No artwork")
        # A stale artwork path must not prevent embedded or sibling artwork.
        siblings=store.all("""SELECT t.artwork,t.path FROM catalog a JOIN catalog b USING(release_id)
            JOIN tracks t ON t.id=b.track_id LEFT JOIN unavailable u ON u.track_id=t.id
            WHERE a.track_id=? AND t.id<>? AND u.track_id IS NULL
            ORDER BY coalesce((SELECT embedded FROM media_info WHERE track_id=t.id),0) DESC,t.artwork IS NULL,t.disc,t.track,t.id LIMIT 2""",(original_id,id))
        for candidate in [row,*siblings]:
            try:
                import mutagen
                audio=mutagen.File(media_path(music,candidate["path"]))
                for data,mime in embedded_covers(audio):
                    return Response(data,media_type=mime,headers={"Cache-Control":"private, no-cache"})
            except ImportError:
                pass
            except (ValueError,OSError,mutagen.MutagenError,AttributeError):
                pass
            if candidate["artwork"]:
                try:
                    path=media_path(music,candidate["artwork"])
                    if path.suffix.lower() in (".jpg",".jpeg",".png",".webp"):
                        return FileResponse(path,headers={"Cache-Control":"private, no-cache"})
                except (ValueError,OSError):
                    pass
        fallback=store.one("""SELECT value FROM catalog c JOIN albums r ON r.id=c.release_id
            JOIN settings ON key IN ('info-image:release:'||r.id,'info-image:album:'||r.id)
            WHERE c.track_id=? ORDER BY key LIKE 'info-image:release:%' DESC LIMIT 1""",(original_id,))
        if fallback:
            return Response(fallback['value'],media_type='image/jpeg',headers={'Cache-Control':'private, no-cache'})
        raise HTTPException(404,"No artwork")

    @app.get("/api/v1/tracks/{id}/touch-cover")
    def touch_cover(id:str):
        # Bound decoded memory on the Pi even for very large embedded covers.
        original=artwork(id)
        try:
            if isinstance(original,FileResponse):
                with open(original.path,"rb") as f:
                    data=f.read(16*1024*1024+1)
            else:
                data=original.body
            if len(data)>16*1024*1024:
                raise ValueError()
            with Image.open(io.BytesIO(data),formats=["JPEG","PNG","WEBP"]) as img:
                if img.width*img.height>24_000_000:
                    raise ValueError()
                img.thumbnail((400,400))
                out=io.BytesIO()
                ImageOps.exif_transpose(img).convert("RGB").save(out,"JPEG",quality=88)
                return Response(out.getvalue(),media_type="image/jpeg")
        except (OSError,ValueError,Image.DecompressionBombError):
            raise HTTPException(404,"No thumbnail")

    @app.put("/api/v1/tracks/{id}/preference")
    def preference(id:str,body:Preference):
        if not store.one("SELECT id FROM tracks WHERE id=?",(id,)):
            raise HTTPException(404,"Unknown track")
        if body.value==0:
            store.execute("DELETE FROM preferences WHERE track_id=?",(id,))
        else:
            store.execute("INSERT INTO preferences VALUES(?,?) ON CONFLICT(track_id) DO UPDATE SET value=excluded.value",(id,body.value))
        return {"value":body.value}

    @app.get("/api/v1/players")
    def list_players():
        touch_profiles={s.strip().casefold() for s in os.getenv("RESONETH_TOUCH_PLAYERS","sokar").split(",") if s.strip()}
        return [{**d,**players.status(d["id"]),"touch":d["slug"].casefold() in touch_profiles} for d in store.all("SELECT id,slug,name,created FROM devices ORDER BY name")]

    @app.post("/api/v1/players/pairing-code")
    async def code():
        return players.issue_code()

    @app.post("/api/v1/players/pair")
    async def pair(body:Pair):
        now=time.monotonic()
        pair_attempts[:]=[t for t in pair_attempts if t>now-60]
        if len(pair_attempts)>=20:
            raise HTTPException(429,"Pairing busy; try again in a minute")
        pair_attempts.append(now)
        return players.pair(body.code,body.name.strip() or "Player")

    @app.websocket("/ws/v1/players/{id}")
    async def player_ws(ws:WebSocket,id:str):
        if not host_allowed(ws.headers.get("host","")) or not origin_allowed(ws.scope, allowed_origins):
            await ws.close(code=1008)
            return
        try:
            await players.serve(ws,id)
        except sqlite3.Error:
            await ws.close(code=1011)
        except WebSocketDisconnect:
            pass

    @app.get("/api/v1/players/{key}/status")
    def status(key:str):
        d=device(key); s=players.status(d["id"])
        q=store.queue(d["id"],0,0)
        return {**d,**s,"queue_revision":q["revision"],"queue_total":q["total"],"cursor":q["cursor"],"mode":q["mode"]}

    @app.get("/api/v1/players/{key}/now-playing")
    def now_playing(key:str):
        d=device(key); s=players.status(d["id"])
        q=store.queue(d["id"],None,1)
        item=q["items"]
        track=item[0] if item else None
        if track:
            p=store.one("SELECT value FROM preferences WHERE track_id=?",(track["id"],))
            track["preference"]=p["value"] if p else 0
        return {**s,"track":track,"cursor":q["cursor"],"total":q["total"],"mode":q["mode"],"queue_unlocked":bool(q["context"].get("stopped_reset"))}

    @app.get("/api/v1/players/{key}/queue")
    def queue(key:str,offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=200)):
        return queue_response(device(key)["id"],offset,limit)

    @app.get("/api/v1/players/{key}/touch")
    def touch_state(key:str):
        id=device(key)["id"]
        return touch.view(store,id,players.status(id))

    @app.post("/api/v1/players/{key}/touch")
    async def touch_command(key:str,body:touch.TouchAction):
        id=device(key)["id"]
        ratings={"like":1,"dislike":-1,"neutral":0}
        if body.action in ratings:
            async with players.control(id) as (conn,):
                current=await touch.guard(store,conn,body)
                preference(current["track"]["id"],Preference(value=ratings[body.action]))
        elif body.action=="random":
            await apply_queue(id,QueueChange(revision=body.revision,scope="random_sample",
                                             operation="replace",start=False),body)
        elif body.action in ("shuffle","sequential"):
            mode="random" if body.action=="shuffle" else "sequential"
            await apply_queue(id,QueueChange(revision=body.revision,operation="mode",mode=mode),body)
        else:
            await apply_transport(id,Transport(action=body.action,position=body.position),body)
        return {"ok":True}

    @app.post("/api/v1/players/{key}/queue")
    async def change_queue(key:str,body:QueueChange):
        return await apply_queue(device(key)["id"],body)

    async def apply_queue(id,body,expected=None):
        async with players.control(id) as (conn,):
            if expected:
                await touch.guard(store,conn,expected)
            q=store.queue(id,0,0)
            if q["revision"]!=body.revision:
                raise HTTPException(409,"Queue changed; reload")
            entries=store.entries(id)
            context=dict(q["context"])
            unlocked=bool(context.get("stopped_reset"))
            cursor=-1 if unlocked else q["cursor"]
            baseline=context.get("shuffle_order")
            if body.operation=="clear":
                new=[];cursor=0
                context.pop("shuffle_order",None)
            elif body.operation=="mode":
                new=entries.copy()
                if body.mode=="random" and q["mode"]!="random":
                    context["shuffle_order"]=[e[0] for e in new]
                    upcoming=new[cursor+1:]
                    random.shuffle(upcoming)
                    new[cursor+1:]=upcoming
                elif body.mode=="sequential" and q["mode"]=="random":
                    order={eid:i for i,eid in enumerate(baseline or [])}
                    new[cursor+1:]=sorted(new[cursor+1:],key=lambda e:order.get(e[0],len(order)))
                    context.pop("shuffle_order",None)
            elif body.operation=="remove":
                index=next((i for i,e in enumerate(entries) if e[0]==body.move_id),-1)
                if index<0 or index<=cursor:
                    raise HTTPException(422,"Only upcoming entries can be removed")
                new=entries.copy()
                new.pop(index)
            elif body.operation=="move":
                index=next((i for i,e in enumerate(entries) if e[0]==body.move_id),-1)
                if body.move_to is None or index<0 or index<=cursor or not cursor<body.move_to<len(entries):
                    raise HTTPException(422,"Only upcoming entries can be moved")
                new=entries.copy()
                new.insert(body.move_to,new.pop(index))
            elif body.operation=="reorder":
                by_id=dict(entries)
                if len(body.entry_ids)!=len(entries) or set(body.entry_ids)!=set(by_id):
                    raise HTTPException(422,"Reorder must contain every existing entry exactly once")
                new=[(e,by_id[e]) for e in body.entry_ids]
                # Current and completed prefix immutable until next explicit replace.
                if new[:cursor+1]!=entries[:cursor+1]:
                    raise HTTPException(409,"Cannot move current or completed entries")
            else:
                ids=body.track_ids
                if body.scope in ("catalog_artist","release","mapped_genre","person","playlist","random_sample"):
                    ids=await asyncio.to_thread(studio_selection,store,body)
                elif body.scope!="selection":
                    where=["t.id NOT IN (SELECT track_id FROM unavailable)"]; args=[]
                    if body.scope=="artist":
                        clause,credit_args=artist_filter(body.value,body.artist_track)
                        where.append(clause);args.extend(credit_args)
                    elif body.scope=="album":
                        if body.edition_track:
                            where.append("t.id IN (SELECT track_id FROM catalog WHERE release_id=(SELECT release_id FROM catalog WHERE track_id=?))")
                            args.append(body.edition_track)
                        else:
                            where.extend(["album=?","album_artist=?"]);args.extend([body.value,body.album_artist])
                    elif body.scope=="genre":
                        where.append("genre=?");args.append(body.value)
                    if body.mode=="random": where.append("COALESCE(p.value,0)!=-1")
                    rows=store.all("SELECT t.id FROM tracks t LEFT JOIN preferences p ON p.track_id=t.id"+
                        (" WHERE "+" AND ".join(where) if where else "")+
                        " ORDER BY album_artist,album,disc,track,path LIMIT ?",[*args,MAX_QUEUE+1])
                    ids=[r["id"] for r in rows]
                else:
                    # Validate in batches rather than one query per track.
                    valid=set()
                    for i in range(0,len(ids),500):
                        chunk=ids[i:i+500]
                        valid.update(r["id"] for r in store.all(
                            "SELECT id FROM tracks WHERE id NOT IN (SELECT track_id FROM unavailable) AND id IN ("+",".join("?" for _ in chunk)+")",chunk))
                    if set(ids)!=valid: raise HTTPException(422,"Unknown track")
                    if body.mode=="random":
                        dislikes={r["track_id"] for r in store.all("SELECT track_id FROM preferences WHERE value=-1")}
                        ids=[t for t in ids if t not in dislikes]
                additions=[(uid(),t) for t in ids]
                original_additions=[e[0] for e in additions]
                if body.mode=="random": random.shuffle(additions)
                if not additions: raise HTTPException(422,"No eligible tracks")
                if body.operation=="replace": new=additions; cursor=0
                elif body.operation=="append": new=entries+additions
                else: new=entries[:cursor+1]+additions+entries[cursor+1:]
            if body.operation=="replace":
                context={"scope":body.scope,"value":body.value,"album_artist":body.album_artist}
                if body.mode=="random": context["shuffle_order"]=original_additions
            elif q["mode"]=="random" and body.operation not in ("mode","clear"):
                live={e[0] for e in new}
                order=[eid for eid in (baseline if baseline is not None else [e[0] for e in entries]) if eid in live]
                known=set(order)
                missing=[e[0] for e in new[cursor+1:] if e[0] not in known]
                if body.operation=="insert":
                    # Insert before the first baseline entry that is still upcoming.
                    # The next shuffled entry is unrelated to the sequential order.
                    upcoming_ids={e[0] for e in entries[cursor+1:]}
                    at=next((i for i,eid in enumerate(order) if eid in upcoming_ids),len(order))
                    order[at:at]=missing
                else: order.extend(missing)
                if body.operation=="move" and body.move_id in order:
                    order.remove(body.move_id)
                    pos=body.move_to
                    if pos+1<len(new): order.insert(order.index(new[pos+1][0]),body.move_id)
                    else: order.append(body.move_id)
                elif body.operation=="reorder": order=[e[0] for e in new]
                context["shuffle_order"]=order
            if len(new)>MAX_QUEUE:
                raise HTTPException(422,"Queue too large")
            try:
                revision=store.revise_queue(id,q["revision"],new,max(0,cursor),
                   body.mode if body.operation in ("replace","mode") else q["mode"],
                   context)
            except (ValueError,sqlite3.IntegrityError) as exc:
                raise HTTPException(409,"Queue changed; reload") from exc
            await players.sync(conn,preserve_current=not unlocked and body.operation in ("append","insert","move","reorder","mode","remove"))
            if body.start and new and body.operation in ("replace","append","insert"):
                if context.pop("stopped_reset",None):
                    store.revise_queue(id,revision,new,0,body.mode if body.operation=="replace" else q["mode"],context)
                    await players.sync(conn)
                await conn.request("play")
            return queue_response(id)

    @app.post("/api/v1/players/{key}/transport")
    async def transport(key:str,body:Transport):
        return await apply_transport(device(key)["id"],body)

    async def apply_transport(id,body,expected=None):
        started=time.monotonic()
        async with players.control(id, allow_stop=body.action=="stop") as (conn,):
            if expected:
                await touch.guard(store,conn,expected)
            if body.action=="stop":
                if players.recovery(id):
                    # Silence is always allowed, but do not change the reserved revision.
                    return await conn.request("stop")
                result=await conn.request("stop")
                q=store.queue(id,0,0)
                context={**q["context"],"stopped_reset":True}
                store.revise_cursor(id,q["revision"],0,context)
                await players.sync(conn)
                return conn.state
            if body.action=="select" or body.action in ("next","previous"):
                locked=time.monotonic()
                q=store.queue(id,0,0)
                actual=None
                if body.action=="select":
                    row=store.one("SELECT position FROM queue_entries WHERE device_id=? AND id=?",(id,body.entry_id))
                    if conn.select_local and not q["context"].get("stopped_reset"):
                        actual=await conn.request("snapshot")
                else:
                    actual=await conn.request("snapshot")
                    if expected and actual.get("entry_id")!=expected.entry_id:
                        raise HTTPException(409,"Player changed")
                    if actual.get("revision")!=q["revision"]:
                        raise HTTPException(409,"Queue is not synchronized")
                    q=store.queue(id,0,0)
                    current=store.one("SELECT position FROM queue_entries WHERE device_id=? AND id=?",(id,actual.get("entry_id")))
                    pos=(current["position"] if current else q["cursor"])+(1 if body.action=="next" else -1)
                    row={"position":pos} if 0<=pos<q["total"] else None
                    if not row: raise HTTPException(409,"End of queue" if body.action=="next" else "Beginning of queue")
                if not row: raise HTTPException(404,"Unknown queue entry")
                q=store.queue(id,0,0)
                resolved=time.monotonic()
                # Forward selection in the verified window retains the revision.
                if (conn.select_local and actual and actual.get("mpd")=="ok"
                    and actual.get("revision")==q["revision"] and actual.get("state") in ("play","pause")
                    and not q["context"].get("stopped_reset")):
                    current=store.one("SELECT position FROM queue_entries WHERE device_id=? AND id=?",(id,actual.get("entry_id")))
                    if current and current["position"]<row["position"]<current["position"]+actual.get("local_remaining",0):
                        target=store.one("SELECT id FROM queue_entries WHERE device_id=? AND position=?",(id,row["position"]))
                        if target:
                            # Never retry with sync/play after an ambiguous acknowledgement.
                            result=await conn.request("select_local",revision=q["revision"],entry_id=target["id"],
                                expected_entry_id=actual["entry_id"],reason="skip" if body.action in ("next","previous") else "change")
                            if result.get("mpd")!="ok" or result.get("revision")!=q["revision"] or result.get("entry_id")!=target["id"] or result.get("state")!="play":
                                raise HTTPException(503,"Selection outcome uncertain; refresh status")
                            store.set_cursor(id,q["revision"],target["id"])
                            print(f"UI-009 core action={body.action} path=local total_ms={(time.monotonic()-started)*1000:.1f}",flush=True)
                            return now_playing(id)
                # Select makes a new revision to permit moving backwards or outside the local window.
                context=dict(q["context"]);context.pop("stopped_reset",None)
                store.revise_cursor(id,q["revision"],row["position"],context)
                revised=time.monotonic()
                await players.sync(conn,reason="skip" if body.action in ("next","previous") else "change")
                synced=time.monotonic()
                result=await conn.request("play")
                ended=time.monotonic()
                print(f"UI-009 core action={body.action} lock_ms={(locked-started)*1000:.1f} resolve_ms={(resolved-locked)*1000:.1f} revision_ms={(revised-resolved)*1000:.1f} sync_ms={(synced-revised)*1000:.1f} play_ms={(ended-synced)*1000:.1f} total_ms={(ended-started)*1000:.1f}",flush=True)
                return now_playing(id)
            if body.action=="seek" and body.position is None:
                raise HTTPException(422,"Position required")
            if body.action=="play":
                q=store.queue(id,0,0)
                if not q["total"]: raise HTTPException(409,"Queue empty")
                if q["context"].get("stopped_reset"):
                    context=dict(q["context"]);context.pop("stopped_reset",None)
                    store.revise_cursor(id,q["revision"],0,context)
                    await players.sync(conn)
                elif conn.state.get("revision")!=q["revision"]:
                    await players.sync(conn)
            return await conn.request(body.action,position=body.position)

    @app.post("/api/v1/players/{key}/transfer")
    async def transfer(key:str,body:Transfer):
        source=device(key)["id"]; target=device(body.target_id)["id"]
        if source==target: raise HTTPException(422,"Choose a different player")
        async with players.control(source,target) as (src,dst):
            return await handoff(players, src, dst, body)

    @app.get("/api/v1/history")
    def history(limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0)):
        return store.all("""SELECT h.*,t.title,t.artist,t.album,d.name player FROM history h
            JOIN tracks t ON h.track_id=t.id JOIN devices d ON h.device_id=d.id
            ORDER BY ended DESC LIMIT ? OFFSET ?""",(limit,offset))

    def analytics_enabled():
        row=store.one("SELECT value FROM settings WHERE key='analytics'")
        return bool(row and row["value"]=="1")
    @app.get("/api/v1/analytics")
    def analytics(): return {"enabled":analytics_enabled()}
    @app.put("/api/v1/analytics")
    def analytics_toggle(body:AnalyticsSetting):
        store.execute("INSERT INTO settings VALUES('analytics',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                      ("1" if body.enabled else "0",))
        return {"enabled":body.enabled}
    @app.post("/api/v1/analytics/events")
    def analytics_events(body:list[ActionEvent]):
        if not analytics_enabled(): return {"stored":0}
        if len(body)>100: raise HTTPException(422,"Batch too large")
        with store.connect() as c:
            c.executemany("INSERT OR IGNORE INTO analytics VALUES(?,?,?,?,?,?,?,?)",
                ((e.id,e.timestamp,e.client_id,e.session_id,e.player_id,e.action,e.screen,e.ui_version) for e in body))
        return {"stored":len(body)}
    @app.get("/api/v1/analytics/export")
    def analytics_export():
        out=io.StringIO(); rows=store.all("SELECT * FROM analytics ORDER BY timestamp")
        w=csv.writer(out); w.writerow(["id","timestamp","client_id","session_id","player_id","action","screen","ui_version"])
        # Text columns are client supplied; avoid spreadsheet formula injection.
        w.writerows([[("'"+v if isinstance(v,str) and v.startswith(("=","+","-","@","\t","\r")) else v) for v in row.values()] for row in rows])
        return Response(out.getvalue(),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=resoneth-analytics.csv"})
    @app.delete("/api/v1/analytics")
    def analytics_delete():
        return {"deleted":store.execute("DELETE FROM analytics")}

    web=Path(web_root or os.environ.get("RESONETH_WEB","/app/control/dist"))
    if (web/"index.html").is_file():
        app.mount("/assets",StaticFiles(directory=web/"assets"),name="assets")
        @app.get("/")
        @app.get("/playback")
        @app.get("/library")
        @app.get("/overview")
        @app.get("/tools")
        @app.get("/playlists")
        @app.get("/history")
        @app.get("/system")
        @app.get("/studio")
        def ui(): return FileResponse(web/"index.html")
    # Outermost: resolve the trusted public scheme/authority before LAN checks and routing.
    app.add_middleware(TrustedProxyMiddleware, trusted_ips=proxy_ips)
    return app
