"""Independent Linux player, persistent local window and deduplicated event outbox."""
import asyncio
import json
import os
import time
import uuid
from pathlib import Path
from protocol.messages import VERSION, WINDOW, media_path, relative_path
from .mpd import MPD, MPDError, fields

def uid(): return str(uuid.uuid4())

def atomic_json(path,data):
    temp=path.with_suffix(".tmp")
    fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,"w") as f:
        json.dump(data,f,ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp,path)

def number(value,default=0):
    try: return max(0,float(value))
    except (ValueError,TypeError): return default

class Agent:
    def __init__(self,config,state_dir,mpd=None):
        self.config=config
        self.root=Path(config.get("music_root","/mnt/resoneth/music"))
        self.alsa=Path(config.get("alsa_pcm","/proc/asound/BossDAC/pcm0p/sub0"))
        self.mpd=mpd or MPD(config.get("mpd_socket","/run/mpd/socket"))
        self.path=Path(state_dir)/"state.json"
        self.path.parent.mkdir(parents=True,exist_ok=True)
        self.data=json.loads(self.path.read_text()) if self.path.exists() else {}
        self.data.setdefault("revision",-1)
        self.data.setdefault("items",[])
        self.data.setdefault("anchor",None)
        self.data.setdefault("events",[])
        self.data.setdefault("commands",{})
        self.boot=Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        self.boot_pending=self.data.get("boot")!=self.boot
        self.last_state={}
        self.check_playlist=True
        self.session=self.data.get("session")
        self.lock=asyncio.Lock()
        self.validation=None
        self.error=None
        self.button_ready = self.data.get("button_ready") is True
        self.button_generation = 0
        self.button_changed_ns = time.monotonic_ns()

    def bump_button_generation(self):
        self.button_generation += 1
        self.button_changed_ns = time.monotonic_ns()

    def button_allowed(self):
        return (self.button_ready and not self.data.get("button_guard")
                and not self.boot_pending and not self.lock.locked())

    async def button_toggle(self, generation):
        # Discard a press during a command instead of executing it later.
        if generation != self.button_generation or not self.button_allowed():
            return
        async with self.lock:
            # acquire() can yield to already queued waiters even if locked() was false.
            if (generation != self.button_generation or not self.button_ready
                    or self.data.get("button_guard") or self.boot_pending):
                return
            try:
                async with asyncio.timeout(10):
                    status = await self.mpd.status()
                    await self.reconcile_playlist(status)
                    state = await self.observe()
                    if (state.get("mpd") != "ok" or self.data["revision"] < 0
                            or not self.data["items"]):
                        return
                    self.error = None
                    if state.get("state") == "play":
                        await self.execute({"action": "pause"})
                    elif state.get("state") in ("pause", "stop"):
                        await self.execute({"action": "play"})
            except (MPDError, OSError, ValueError, KeyError, TypeError, TimeoutError):
                self.check_playlist = True
                print("GPIO button command unavailable; no retry", flush=True)

    def update_button_guard(self, cmd):
        operation = cmd.get("button_guard")
        if operation is None:
            return
        token = cmd.get("guard_id")
        if operation == "begin" and isinstance(token, str) and token:
            self.data["button_guard"] = token
        elif operation == "end" and isinstance(token, str) and token and self.data.get("button_guard") == token:
            self.data.pop("button_guard", None)
        elif operation == "reset":
            self.data.pop("button_guard", None)
            self.button_ready = True
            self.data["button_ready"] = True
        else:
            raise ValueError("Invalid button guard")
        self.bump_button_generation()
        self.save()

    def save(self):
        self.data["session"]=self.session
        atomic_json(self.path,self.data)

    def match(self,mpd_id):
        return next((e for e in self.data["items"] if e.get("mpd_id")==str(mpd_id)),None)

    def audio(self):
        try:
            status=(self.alsa/"status").read_text()
            params=(self.alsa/"hw_params").read_text()
            actual=fields(params.splitlines())
            state=next((x.split(":",1)[1].strip() for x in status.splitlines() if x.startswith("state:")),"closed")
            return state,{k:actual[k] for k in ("format","rate","channels") if k in actual}
        except OSError:
            return "unknown",{}

    def storage(self):
        # Mount presence is not a reachability probe; never block playback on SMB stat.
        try:
            escaped=str(self.root).replace(" ","\\040")
            mounted=any(line.split()[4]==escaped and
                line.split(" - ",1)[1].split()[0] in ("cifs","smb3","nfs","nfs4")
                for line in Path("/proc/self/mountinfo").read_text().splitlines() if " - " in line)
            return "mounted" if mounted else "not_mounted"
        except (OSError,IndexError):
            return "unknown"

    async def boot_policy(self):
        if not self.boot_pending: return
        status=await self.mpd.status()
        # First player boot or host reboot: never start audio as a side effect.
        if self.data["revision"]>=0:
            actual=await self.mpd.playlist()
            items=self.data["items"]
            if len(actual)==len(items) and all(p.get("file") in (e.get("uri"),str(e.get("uri","")).removeprefix("file://"),str(self.root/e["path"])) for p,e in zip(actual,items)):
                for p,e in zip(actual,items):
                    e["mpd_id"]=p["Id"]
                current=self.match(status.get("songid"))
                if current: self.data["anchor"]=current["entry_id"]
            else:
                # Restore will be reconciled against Core, not a stale MPD id.
                self.data["revision"]=-1
                self.data["items"]=[]
                self.data["anchor"]=None
            self.data.pop("pending_seek",None)
            await self.mpd.call("stop")
            # MPD may persist a paused position. On next explicit Play, use playid + seek zero.
            self.data["restart_from_zero"]=True
            if self.session: self.finish("unknown",self.session.get("elapsed",0))
        self.data["boot"]=self.boot
        self.boot_pending=False
        self.save()

    def finish(self,reason,elapsed):
        if not self.session: return
        s=self.session
        event={k:s[k] for k in ("id","entry_id","track_id","revision","started","duration")}
        event.update(ended=time.time(),elapsed=elapsed,reason=reason)
        self.data["events"].append(event)
        # Bounded offline backlog; retain newest 5000 events.
        self.data["events"]=self.data["events"][-5000:]
        self.session=None
        self.save()

    async def reconcile_playlist(self,status):
        # Read-only verification after reconnect or Agent restart. Never stop audio
        # merely because a control request timed out.
        actual=await self.mpd.playlist()
        items=self.data["items"]
        matches=len(actual)==len(items) and all(
            p.get("Id") is not None and p.get("file") in
            (e.get("uri"),str(e.get("uri","")).removeprefix("file://"),str(self.root/e["path"]))
            for p,e in zip(actual,items))
        if matches:
            changed=any(e.get("mpd_id")!=p["Id"] for p,e in zip(actual,items))
            for p,e in zip(actual,items): e["mpd_id"]=p["Id"]
            if changed: self.save()
        else:
            if status.get("state")=="play":
                # Unknown active audio: defer destructive reconciliation until stopped.
                self.check_playlist=True
                raise MPDError("Active MPD queue cannot be verified")
            if self.session: self.finish("unknown",self.session.get("elapsed",0))
            self.data.update(revision=-1,items=[],anchor=None,restart_from_zero=True)
            self.data.pop("pending_seek",None)
            self.save()
        self.check_playlist=False

    async def observe(self,reason=None):
        audio,fmt=self.audio()
        try:
            await self.boot_policy()
            s=await self.mpd.status()
            if self.check_playlist: await self.reconcile_playlist(s)
            current=self.match(s.get("songid"))
            if self.data.get("restart_from_zero") and s.get("state") in ("stop","pause"):
                current=next((e for e in self.data["items"] if e["entry_id"]==self.data["anchor"]),None)
            state=s.get("state","stop")
            elapsed=0 if self.data.get("restart_from_zero") and state=="stop" else number(s.get("elapsed"))
            duration=number(s.get("duration"),None)
            if self.session and (not current or current["entry_id"]!=self.session["entry_id"] or state=="stop"):
                last=self.session.get("elapsed",0)
                total=self.session.get("duration")
                ended=reason or ("completed" if total and last>=max(0,total-4) else "unknown")
                self.finish(ended,last)
            if current:
                if self.data["anchor"]!=current["entry_id"]:
                    self.data["anchor"]=current["entry_id"];self.save()
                if state=="play" and self.session is None:
                    self.session={"id":uid(),"entry_id":current["entry_id"],"track_id":current["track_id"],
                        "revision":self.data["revision"],"started":time.time(),"duration":duration,"elapsed":elapsed}
                    self.save()
                if self.session:
                    self.session["elapsed"]=elapsed
            remaining=len(self.data["items"])
            if current:
                remaining=sum(e["position"]>=current["position"] for e in self.data["items"])
            # A paused handoff must never make sound before explicit Play.
            if state == "stop" and self.data.get("pending_seek") is not None and self.data["items"]:
                state, elapsed = "pause", self.data["pending_seek"]
            self.last_state={"revision":self.data["revision"],"entry_id":current["entry_id"] if current else self.data["anchor"],
                "track_id":current["track_id"] if current else None,"state":state,"elapsed":elapsed,
                "duration":duration,"local_remaining":remaining,"mpd":"ok","audio":audio,
                "format":fmt,"storage":self.storage(),"error":self.error,"boot_id":self.boot}
        except MPDError:
            self.check_playlist=True
            self.last_state={**self.last_state,"revision":self.data["revision"],"mpd":"unavailable",
                "audio":audio,"format":fmt,"storage":self.storage(),"error":"MPD control unavailable","boot_id":self.boot}
        return self.last_state

    async def validate(self,items):
        # One bounded worker at a time; if remote filesystem stalls, don't pile up blocked workers.
        if self.validation:
            if not self.validation.done():
                raise ValueError("Previous storage validation still pending")
            if not self.validation.cancelled():
                self.validation.exception()
        def check():
            if len(items)>WINDOW: raise ValueError("Oversized playback window")
            return ["file://"+str(media_path(self.root,e["path"])) for e in items]
        self.validation=asyncio.create_task(asyncio.to_thread(check))
        try:
            return await asyncio.wait_for(asyncio.shield(self.validation),5)
        except TimeoutError:
            raise ValueError("Library file validation timed out")
        except (OSError,ValueError):
            raise ValueError("Library file unavailable or invalid")

    async def sync(self,cmd):
        started=time.monotonic()
        rev=cmd["revision"]
        if type(rev)!=int or rev<self.data["revision"]:
            raise ValueError("Stale queue revision")
        desired=cmd["items"]
        if not isinstance(desired,list) or len(desired)>WINDOW or len({e["entry_id"] for e in desired})!=len(desired):
            raise ValueError("Invalid queue window")
        for e in desired: relative_path(e["path"])
        live=await self.mpd.status()
        playlist=await self.mpd.playlist()
        existing={e["mpd_id"]:e for e in self.data["items"] if "mpd_id" in e}
        actual=[existing.get(p.get("Id")) for p in playlist]
        # Verify MPD ids AND filenames: native queue could have been manipulated externally.
        for p,e in zip(playlist,actual):
            if e and p.get("file") not in (e.get("uri"),str(e.get("uri","")).removeprefix("file://"),str(self.root/e["path"])):
                raise ValueError("MPD queue changed outside Resoneth")
        current=self.match(live.get("songid"))
        # Same revision snapshot may have raced a natural track advance.
        if (rev==self.data["revision"] or cmd.get("preserve_current")) and current and desired and current["entry_id"]!=desired[0]["entry_id"] and any(e["entry_id"]==current["entry_id"] for e in desired):
            newpos=next(e["position"] for e in desired if e["entry_id"]==current["entry_id"])
            desired=[e for e in desired if e["position"]>=newpos]
            if not desired: return
        if self.data.get("restart_from_zero"):
            current=next((e for e in self.data["items"] if e["entry_id"]==self.data["anchor"]),None)
        preserve=bool(current and desired and current["entry_id"]==desired[0]["entry_id"] and
                      all(e is not None for e in actual) and any(e["entry_id"]==current["entry_id"] for e in actual))
        kept=[]
        if preserve:
            index=next(i for i,e in enumerate(actual) if e["entry_id"]==current["entry_id"])
            for old,new in zip(actual[index:],desired):
                if old["entry_id"]!=new["entry_id"] or old["path"]!=new["path"]: break
                kept.append({**new,"mpd_id":old["mpd_id"],"uri":old["uri"]})
        # Complete checks before destructive operations. Only validate files not already queued.
        additions=desired[len(kept):]
        checked=time.monotonic()
        uris=await self.validate(additions) if additions else []
        validated=time.monotonic()
        # Persist an invalid revision on incomplete mutation, so reconciliation can retry.
        # Existing revision retained until complete, but only mapped IDs we actually know.
        if preserve:
            latest=await self.mpd.status()
            if live.get("state")=="play" and live.get("songid")!=latest.get("songid"):
                raise ValueError("Track advanced during refill; retry")
        if not preserve:
            self.data.pop("pending_seek",None)
            if self.session: self.finish(cmd.get("reason","change"),number(live.get("elapsed")))
            await self.mpd.call("stop")
            await self.mpd.call("clear")
            self.data["items"]=[]
            self.data["anchor"]=None
            self.data["restart_from_zero"]=True
            self.save()
        else:
            keep_ids={e["mpd_id"] for e in kept}
            for p in playlist:
                if p.get("Id") not in keep_ids:
                    await self.mpd.call("deleteid",p["Id"])
            self.data["items"]=kept.copy()
            self.save()
        mutated=time.monotonic()
        for e,uri in zip(additions,uris):
            mpd_id=fields(await self.mpd.call("addid",uri)).get("Id")
            if mpd_id is None: raise MPDError("MPD addid did not return an ID")
            self.data["items"].append({**e,"mpd_id":mpd_id,"uri":uri})
            self.save()
        added=time.monotonic()
        for mode in ("repeat","random","single","consume"):
            await self.mpd.call(mode,0)
        self.data["revision"]=rev
        self.data["anchor"]=desired[0]["entry_id"] if desired else None
        self.error=None
        self.save()
        if cmd.get("reason") in ("skip","change"):
            ended=time.monotonic()
            print(f"UI-009 agent sync check_ms={(checked-started)*1000:.1f} validate_ms={(validated-checked)*1000:.1f} mutate_ms={(mutated-validated)*1000:.1f} add_ms={(added-mutated)*1000:.1f} finalize_ms={(ended-added)*1000:.1f} total_ms={(ended-started)*1000:.1f}",flush=True)

    async def play(self):
        if not self.data["items"]: raise ValueError("Local queue empty")
        s=await self.mpd.status()
        if self.data.get("restart_from_zero") or s.get("state")=="stop":
            selected=next((e for e in self.data["items"] if e["entry_id"]==self.data["anchor"]),self.data["items"][0])
            started=time.monotonic()
            await self.mpd.call("playid",selected["mpd_id"])
            print(f"UI-009 agent playid_ms={(time.monotonic()-started)*1000:.1f}",flush=True)
            self.data["restart_from_zero"]=False
            self.save()
        elif s.get("state")=="pause":
            await self.mpd.call("pause",0)

    async def select_local(self,cmd):
        """Explicit selection in a verified local window; never rebuild or retry here."""
        if type(cmd.get("revision")) is not int or cmd["revision"]!=self.data["revision"]:
            raise ValueError("Local queue revision mismatch")
        target=next((e for e in self.data["items"] if e["entry_id"]==cmd.get("entry_id")),None)
        if target is None: raise ValueError("Target not in local queue")
        reason=cmd.get("reason","change")
        if reason not in ("skip","change"): raise ValueError("Invalid selection reason")
        # Verify the live mapping even if MPD restarted between observations.
        before=await self.mpd.status()
        await self.reconcile_playlist(before)
        if self.data["revision"]!=cmd["revision"]:
            raise ValueError("Local queue revision mismatch")
        before=await self.mpd.status()
        current=self.match(before.get("songid"))
        if before.get("state") == "stop" and self.data.get("pending_seek") is not None:
            current = next((e for e in self.data["items"] if e["entry_id"] == self.data["anchor"]), None)
        if "expected_entry_id" in cmd and (current["entry_id"] if current else None)!=cmd["expected_entry_id"]:
            raise ValueError("Current track changed")
        # Observe any natural advance before attributing the explicit skip.
        state=await self.observe()
        if state["mpd"]!="ok": raise MPDError("MPD control unavailable")
        if state.get("state") not in ("play","pause") or state.get("entry_id")!=(current["entry_id"] if current else self.data["anchor"]):
            raise ValueError("Current track changed")
        started=time.monotonic()
        await self.mpd.call("playid",target["mpd_id"])
        confirmed=await self.mpd.status()
        if confirmed.get("state")!="play" or confirmed.get("songid")!=target["mpd_id"]:
            raise MPDError("Selection outcome uncertain")
        if self.session:
            self.finish(reason,self.session.get("elapsed",0))
        self.data.pop("pending_seek",None)
        self.data["restart_from_zero"]=False
        self.data["anchor"]=target["entry_id"]
        self.save()
        print(f"UI-009 agent select_local_ms={(time.monotonic()-started)*1000:.1f}",flush=True)
        result=await self.observe()
        if result.get("mpd")!="ok" or result.get("entry_id")!=target["entry_id"] or result.get("state")!="play":
            raise MPDError("Selection outcome uncertain")
        return result

    async def execute(self,cmd):
        action=cmd["action"]
        if action == "snapshot":
            self.update_button_guard(cmd)
        await self.boot_policy()
        if self.check_playlist:
            await self.reconcile_playlist(await self.mpd.status())
        reason=None
        if action=="select_local": return await self.select_local(cmd)
        if action=="sync": await self.sync(cmd)
        elif action=="play": await self.play()
        elif action=="pause": await self.mpd.call("pause",1)
        elif action=="stop":
            s=await self.mpd.status()
            if self.session: self.finish("stop",number(s.get("elapsed")))
            await self.mpd.call("stop")
            self.data.pop("pending_seek",None)
            self.data["restart_from_zero"]=True;self.save()
        elif action in ("next","previous"):
            s=await self.mpd.status()
            if self.session: self.finish("skip",number(s.get("elapsed")))
            await self.mpd.call(action);reason="skip"
        elif action=="seek":
            s=await self.mpd.status()
            if s.get("state") == "stop" and self.data.get("pending_seek") is not None:
                self.data["pending_seek"] = max(0, float(cmd["position"]))
                self.save()
                return await self.observe()
            if s.get("state") not in ("play","pause"): raise ValueError("No active track")
            await self.mpd.call("seekcur",max(0,float(cmd["position"])))
        elif action=="hold":
            s=await self.mpd.status()
            if s.get("state")=="play": await self.mpd.call("pause",1)
        elif action=="resume_at":
            if "expected_entry_id" in cmd:
                status = await self.mpd.status()
                await self.reconcile_playlist(status)
                if (self.data["revision"] != cmd["revision"] or not self.data["items"]
                        or self.data["anchor"] != cmd["expected_entry_id"] or status["state"] != "stop"):
                    raise ValueError("Transfer target changed")
            # A paused source transfers a pending resume position, without playing audibly.
            if cmd.get("playing"):
                await self.play()
                if cmd.get("position",0)>0: await self.mpd.call("seekcur",cmd["position"])
            else:
                self.data["pending_seek"]=max(0,float(cmd.get("position",0)));self.save()
        elif action!="snapshot": raise ValueError("Unknown command")
        if action=="play" and self.data.get("pending_seek") is not None:
            position=self.data.pop("pending_seek")
            await self.mpd.call("seekcur",position)
            self.save()
        return await self.observe(reason)

    async def command(self,cmd):
        async with self.lock:
            cid=cmd["id"]
            cached=self.data["commands"].get(cid)
            if cached: return cached
            if cmd["action"] != "snapshot":
                self.bump_button_generation()
            # At-most-once for non-idempotent commands across reconnect or process restart.
            self.data["commands"][cid]={"ok":False,"error":"Command outcome uncertain; refresh state"}
            while len(self.data["commands"])>128:
                del self.data["commands"][next(iter(self.data["commands"]))]
            self.save()
            try:
                async with asyncio.timeout(22):
                    result=await self.execute(cmd)
                ack={"ok":True,"result":result}
                self.error=None
            except (MPDError,ValueError,KeyError,TypeError,TimeoutError,OSError) as exc:
                if isinstance(exc,(MPDError,TimeoutError,OSError)): self.check_playlist=True
                self.error=str(exc) if isinstance(exc,(ValueError,MPDError)) else "Player command failed"
                ack={"ok":False,"error":self.error}
            self.data["commands"][cid]=ack
            self.save()
            return ack

    async def connect(self):
        from websockets.asyncio.client import connect
        url=self.config["core_url"].rstrip("/")
        wsurl=("wss://" if url.startswith("https://") else "ws://")+url.split("://",1)[1]+"/ws/v1/players/"+self.config["id"]
        async with connect(wsurl,additional_headers={"Authorization":"Bearer "+self.config["token"]},
                           open_timeout=10,proxy=None,ping_interval=15,ping_timeout=15,max_size=1024*1024) as ws:
            hello=json.loads(await asyncio.wait_for(ws.recv(),10))
            if hello.get("type")!="hello" or hello.get("version")!=VERSION:
                raise ValueError("Incompatible protocol")
            # Older Core versions cannot protect multi-step operations.
            async with self.lock:
                self.button_ready = False
                self.bump_button_generation()
                if hello.get("button_guard") is not True:
                    self.data["button_ready"] = False
                    self.save()
            send_lock=asyncio.Lock()
            async def send(message):
                async with send_lock: await ws.send(json.dumps({**message,"version":VERSION},ensure_ascii=False))
            def state_message(status):
                return {"type":"state", "build":"linux/0.9.0-alpha.1", "select_local":True, "paused_transfer":True, "state":status,
                        "gpio_button":bool(self.config.get("gpio_button") is not None
                                           and self.config.get("gpio_button") is not False),
                        "button_guard_pending":not self.button_ready or bool(self.data.get("button_guard"))}
            async def poll():
                while True:
                    async with self.lock:
                        status=await self.observe()
                        events=self.data["events"][:50]
                    await send(state_message(status))
                    for e in events: await send({"type":"event","event":e})
                    await asyncio.sleep(2)
            async def receive():
                async for raw in ws:
                    message=json.loads(raw)
                    if message.get("version")!=VERSION: raise ValueError("Incompatible protocol")
                    if message.get("type")=="command":
                        ack=await self.command(message)
                        await send({"type":"ack","id":message["id"],**ack})
                        if ack["ok"]: await send(state_message(ack["result"]))
                    elif message.get("type")=="event_ack":
                        async with self.lock:
                            self.data["events"]=[e for e in self.data["events"] if e["id"]!=message["id"]]
                            self.save()
            async with asyncio.TaskGroup() as tg:
                tasks=[tg.create_task(poll()),tg.create_task(receive())]
                done,_=await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
                for t in tasks:
                    if t not in done: t.cancel()

    async def run(self):
        from .gpio_button import run_button
        task = asyncio.create_task(run_button(self))
        try:
            await self.run_connection()
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def run_connection(self):
        # Observe even when Core is offline; playback remains independent.
        delay=1
        while True:
            try:
                await self.connect()
                delay=1
            except Exception:
                # Do not log paths, token or server response.
                print("Core connection unavailable; retrying",flush=True)
            until=time.monotonic()+delay
            while time.monotonic()<until:
                async with self.lock: await self.observe()
                await asyncio.sleep(min(2,max(0,until-time.monotonic())))
            delay=min(delay*2,15)
