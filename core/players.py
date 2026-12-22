"""The Core owns the master queue. The player owns observed transport state."""
import re
import asyncio
import hashlib
import hmac
import secrets
import sqlite3
import time
from dataclasses import dataclass, field
from contextlib import AsyncExitStack, asynccontextmanager
from fastapi import HTTPException, WebSocket
from .db import uid
from .transfer import pending, restore
from .models import PlayerState,ListeningEvent
from protocol.messages import VERSION, WINDOW, REFILL_AT

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

@dataclass
class Connection:
    socket: WebSocket
    device_id: str
    pending: dict = field(default_factory=dict)
    state: dict = field(default_factory=dict)
    last_seen: float = field(default_factory=time.monotonic)
    send_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    repair: asyncio.Task | None = None
    select_local: bool = False
    paused_transfer: bool = False
    gpio_button: bool = False
    button_guard_pending: bool = False
    build: str | None = None

    async def send(self,data):
        async with self.send_lock:
            await self.socket.send_json(data)

    async def request(self,action,**args):
        command_id=uid()
        future=asyncio.get_running_loop().create_future()
        self.pending[command_id]=future
        try:
            async with asyncio.timeout(25):
                await self.send({"type":"command","version":VERSION,"id":command_id,"action":action,**args})
                ack=await future
            if ack.get("ok") is not True:
                raise HTTPException(503,str(ack.get("error","Player rejected command"))[:200])
            result=ack.get("result") or {}
            if isinstance(result,dict) and "mpd" in result:
                try: self.state=PlayerState.model_validate(result).model_dump()
                except ValueError: raise HTTPException(502,"Invalid player state")
            return result
        except (TimeoutError,ConnectionError,RuntimeError,OSError) as exc:
            raise HTTPException(503,"Player response unavailable; command may have been applied. Refresh status.") from exc
        finally:
            self.pending.pop(command_id,None)

    def close_pending(self):
        for f in self.pending.values():
            if not f.done():
                f.set_exception(ConnectionError("Disconnected"))

class Players:
    def __init__(self,store):
        self.store=store
        self.connections={}
        self.locks={}
        self.codes={}

    def lock(self,id):
        return self.locks.setdefault(id,asyncio.Lock())

    def issue_code(self):
        now=time.monotonic()
        self.codes={c:expiry for c,expiry in self.codes.items() if expiry>now}
        if len(self.codes)>=20:
            raise HTTPException(429,"Too many active pairing codes")
        code=f"{secrets.randbelow(100_000_000):08d}"
        self.codes[code]=now+300
        return {"code":code,"expires_in":300}

    def pair(self,code,name):
        if self.codes.pop(code,0)<time.monotonic():
            raise HTTPException(403,"Invalid or expired pairing code")
        id=uid()
        import re
        slug=re.sub("[^a-z0-9]+","-",name.lower()).strip("-") or "player"
        slug=slug[:48]
        token=secrets.token_urlsafe(32)
        with self.store.connect() as c:
            if c.execute("SELECT id FROM devices WHERE slug=?",(slug,)).fetchone():
                slug+=f"-{id[:8]}"
            c.execute("INSERT INTO devices VALUES(?,?,?,?,?)",(id,slug,name,digest(token),time.time()))
            c.execute("INSERT INTO queues(device_id) VALUES(?)",(id,))
        return {"id":id,"slug":slug,"token":token,"version":VERSION}

    def authorized(self,id,header):
        row=self.store.one("SELECT token_hash FROM devices WHERE id=?",(id,))
        return bool(row and header.startswith("Bearer ") and
                    hmac.compare_digest(digest(header[7:]),row["token_hash"]))

    def status(self,device_id):
        conn=self.connections.get(device_id)
        online=bool(conn and time.monotonic()-conn.last_seen<20)
        return {"online":online,**(conn.state if online else {})}

    def get(self,id):
        conn=self.connections.get(id)
        if not conn or time.monotonic()-conn.last_seen>=20:
            raise HTTPException(409,"Player offline")
        return conn

    def snapshot(self,id):
        q=self.store.queue(id,0,0)
        q=self.store.queue(id,q["cursor"],WINDOW)
        if any(e.get("unavailable") for e in q["items"]):
            raise HTTPException(409,"Okno fronty obsahuje nedostupný soubor.")
        return {"revision":q["revision"],"cursor":q["cursor"],"total":q["total"],
                "items":[{"entry_id":e["entry_id"],"track_id":e["id"],"path":e["path"],
                          "position":e["position"]} for e in q["items"]]}

    async def sync(self,conn,**options):
        return await conn.request("sync",**self.snapshot(conn.device_id),**options)

    def observe_cursor(self, conn, state):
        if state.get("mpd") == "ok" and state.get("entry_id"):
            self.store.observe_cursor(conn.device_id, state["revision"], state["entry_id"],
                                      state["state"] in ("play", "pause"))

    def recovery(self, device_id):
        return next((job for job in pending(self.store)
                     if device_id in (job["source"], job["target"])), None)

    @asynccontextmanager
    async def guard_buttons(self, *connections):
        """Caller holds each player lock for the entire multi-command operation."""
        token = uid()
        attempted = []
        try:
            for conn in connections:
                if getattr(conn, "gpio_button", False) is True:
                    attempted.append(conn)
                    state = await conn.request("snapshot", button_guard="begin", guard_id=token)
                    self.observe_cursor(conn, state)
            yield
        finally:
            for conn in attempted:
                try:
                    if self.connections.get(conn.device_id) is conn and not self.recovery(conn.device_id):
                        await conn.request("snapshot", button_guard="end", guard_id=token)
                except (HTTPException, OSError):
                    # An uncertain release remains blocked until repair under the same lock.
                    conn.button_guard_pending = True

    @asynccontextmanager
    async def control(self, *ids, allow_stop=False):
        """Serialize Core commands and fence optional local input for the whole operation."""
        async with AsyncExitStack() as stack:
            for id in sorted(set(ids)):
                await stack.enter_async_context(self.lock(id))
            if any(self.recovery(id) for id in ids) and not allow_stop:
                raise HTTPException(409, "Probíhá obnova přesunu. Zkontrolujte dostupnost cíle.")
            connections = tuple(self.get(id) for id in ids)
            if len(ids) > 1 and any(not conn.state for conn in connections):
                raise HTTPException(409, "Vyčkejte na inicializaci přehrávačů.")
            await stack.enter_async_context(self.guard_buttons(*connections))
            yield connections

    async def repair_queue(self,conn):
        try:
            async with self.lock(conn.device_id):
                if self.connections.get(conn.device_id) is not conn:
                    return
                if conn.state.get("mpd") != "ok":
                    return
                job = self.recovery(conn.device_id)
                if job:
                    if job["target"] == conn.device_id:
                        await restore(self, conn, job)
                    return
                snap=self.snapshot(conn.device_id)
                state=conn.state
                local=state.get("local_remaining",0)
                if state.get("revision")!=snap["revision"] or (
                    local<=REFILL_AT and len(snap["items"])>local):
                    await conn.request("sync",**snap)
                if conn.gpio_button and conn.button_guard_pending:
                    await conn.request("snapshot", button_guard="reset")
        except (HTTPException,OSError,sqlite3.Error):
            # Retry reconciliation on a later observed state, never restart MPD.
            await asyncio.sleep(3)

    async def serve(self,ws,id):
        if not self.authorized(id,ws.headers.get("authorization","")):
            await ws.close(code=1008)
            return
        await ws.accept()
        conn=Connection(ws,id)
        old=self.connections.get(id)
        self.connections[id]=conn
        if old:
            old.close_pending()
            try:
                await old.socket.close(code=1012)
            except RuntimeError:
                pass
        try:
            await conn.send({"type":"hello","version":VERSION,"button_guard":True})
            while True:
                async with asyncio.timeout(35):
                    message=await ws.receive_json()
                if not isinstance(message,dict) or message.get("version")!=VERSION:
                    await ws.close(code=1002)
                    break
                conn.last_seen=time.monotonic()
                kind=message.get("type")
                if kind=="ack":
                    command_id=message.get("id")
                    f=conn.pending.get(command_id) if isinstance(command_id,str) else None
                    if f and not f.done():
                        f.set_result(message)
                elif kind=="state":
                    try:
                        state=PlayerState.model_validate(message.get("state")).model_dump()
                    except ValueError:
                        continue
                    conn.state=state
                    build=message.get("build")
                    if isinstance(build,str) and re.fullmatch(r"(linux|windows)/[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}(-alpha\.[0-9]{1,4})?",build):
                        conn.build=build
                    conn.select_local=message.get("select_local") is True
                    conn.paused_transfer=message.get("paused_transfer") is True
                    conn.gpio_button=message.get("gpio_button") is True
                    conn.button_guard_pending=message.get("button_guard_pending") is True
                    self.observe_cursor(conn, state)
                    if not conn.repair or conn.repair.done():
                        conn.repair=asyncio.create_task(self.repair_queue(conn))
                elif kind=="event":
                    e=message.get("event",{})
                    try:
                        event=ListeningEvent.model_validate(e).model_dump()
                        self.store.record_event(id,event)
                    except (ValueError,TypeError):
                        continue
                    await conn.send({"type":"event_ack","version":VERSION,"id":event["id"]})
        except (TimeoutError,ConnectionError,RuntimeError,ValueError,OSError):
            pass
        finally:
            if conn.repair:
                conn.repair.cancel()
            conn.close_pending()
            if self.connections.get(id) is conn:
                self.connections.pop(id,None)
