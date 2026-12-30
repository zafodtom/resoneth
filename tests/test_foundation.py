import asyncio
import json
import socket
import tempfile
import time
import unittest
from unittest.mock import patch
from pathlib import Path

import httpx
import uvicorn
from fastapi.testclient import TestClient

from core.db import Store, uid
from core.library import FIELDS, scan, search
from core.main import create_app
from protocol.messages import media_path, relative_path, WINDOW
from resoneth_player.agent import Agent
from resoneth_player.mpd import quote, MPDError, MPD

HEADERS={"X-Resoneth":"1"}

def seed(store,root,count=15):
    ids=[]
    for i in range(count):
        id=uid();ids.append(id)
        file=Path(root)/f"file {i:03}.flac";file.write_bytes(b"fixture")
        data=dict(id=id,path=file.name,title=f"Track {i:03}",artist="Žluťoučký",album="Test",
            album_artist="Žluťoučký",genre="Rock",disc=1,track=i+1,duration=120,
            sample_rate=44100,bits=16,channels=2,codec="FLAC",mtime_ns=file.stat().st_mtime_ns,size=7)
        store.execute("INSERT INTO tracks("+",".join(FIELDS)+") VALUES ("+",".join("?" for _ in FIELDS)+")",
                      tuple(data.get(f) for f in FIELDS))
    return ids

class FakeMPD:
    def __init__(self):
        self.items=[]; self.current=None; self.state="stop"; self.elapsed=0; self.seq=0
        self.commands=[];self.fail=False
    async def status(self):
        if self.fail: raise MPDError("MPD unavailable")
        result={"state":self.state,"elapsed":str(self.elapsed),"duration":"120","playlistlength":str(len(self.items))}
        if self.current is not None: result["songid"]=self.current
        return result
    async def playlist(self): return [dict(e) for e in self.items]
    async def call(self,cmd,*args,**kwargs):
        if self.fail: raise MPDError("MPD unavailable")
        self.commands.append((cmd,args))
        if cmd=="addid":
            self.seq+=1
            id=str(self.seq);self.items.append({"Id":id,"file":args[0]})
            return ["Id: "+id]
        if cmd=="deleteid": self.items=[e for e in self.items if e["Id"]!=args[0]]
        elif cmd=="clear": self.items=[];self.current=None
        elif cmd=="stop": self.state="stop";self.elapsed=0
        elif cmd=="playid": self.current=str(args[0]);self.state="play";self.elapsed=0
        elif cmd=="pause": self.state="pause" if args[0]==1 else "play"
        elif cmd=="seekcur": self.elapsed=float(args[0])
        return []
    def advance(self):
        pos=next(i for i,e in enumerate(self.items) if e["Id"]==self.current)
        if pos+1<len(self.items):
            self.current=self.items[pos+1]["Id"];self.elapsed=0
        else:self.state="stop";self.elapsed=120

class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.store=Store(self.root/"db.sqlite")
    def tearDown(self): self.temp.cleanup()
    def test_unicode_fts_and_incremental_scan_retains_catalog(self):
        music=self.root/"music";music.mkdir()
        (music/"test.flac").write_bytes(b"test")
        def tags(file,path):
            return dict(title="Příliš žluťoučký kůň",artist="Čech",album="Album",album_artist="Čech",genre="Rock",
                        disc=1,track=1,duration=2,sample_rate=48000,bits=24,channels=2,codec="FLAC",dr="12")
        job=uid();self.store.execute("INSERT INTO jobs(id,state,started) VALUES(?,'running',?)",(job,time.time()))
        scan(self.store,music,job,tags)
        found=search(self.store,"prilis zlutoucky",0,10)
        self.assertEqual(found["total"],1)
        id=found["items"][0]["id"]
        (music/"test.flac").write_bytes(b"changed")
        scan(self.store,music,job,tags)
        self.assertEqual(search(self.store,"",0,10)["items"][0]["id"],id)
        scan(self.store,music,job,lambda *_: self.fail("unchanged file reread"))
        self.assertEqual(self.store.one("SELECT changed FROM jobs WHERE id=?",(job,))["changed"],0)
        scan(self.store,music/"unavailable",job,tags)
        self.assertEqual(search(self.store,"",0,10)["total"],1)
    def test_path_guard(self):
        for value in ("../file","/tmp/file","a/../b","a//b","a\\b","a\nfile",""):
            with self.assertRaises(ValueError): relative_path(value)
        (self.root/"music").mkdir()
        (self.root/"outside").write_text("x")
        (self.root/"music"/"escape").symlink_to(self.root/"outside")
        with self.assertRaises(ValueError): media_path(self.root/"music","escape")
        self.assertEqual(quote('a"b\\c'),'"a\\"b\\\\c"')
    def test_queue_revision_pagination_and_history_dedup(self):
        ids=seed(self.store,self.root,120)
        id=uid()
        self.store.execute("INSERT INTO devices VALUES(?,?,?,?,?)",(id,"test","Test","hash",time.time()))
        self.store.execute("INSERT INTO queues(device_id) VALUES(?)",(id,))
        entries=[(uid(),t) for t in ids]
        self.assertEqual(self.store.revise_queue(id,0,entries),1)
        self.assertEqual(self.store.queue(id,100,10)["total"],120)
        self.assertEqual(len(self.store.queue(id,100,10)["items"]),10)
        with self.assertRaises(ValueError): self.store.revise_queue(id,0,[])
        self.store.set_cursor(id,0,entries[3][0])
        self.assertEqual(self.store.queue(id,0,0)["cursor"],0)
        self.store.set_cursor(id,1,entries[3][0])
        self.assertEqual(self.store.queue(id,0,0)["cursor"],3)
        event=dict(id=uid(),entry_id=entries[3][0],track_id=ids[3],revision=1,started=10,ended=20,elapsed=10,duration=120,reason="skip")
        self.store.record_event(id,event);self.store.record_event(id,event)
        self.assertEqual(len(self.store.all("SELECT * FROM history")),1)

    def test_cursor_revision_preserves_entries_and_mode(self):
        ids=seed(self.store,self.root,4)
        id=uid()
        self.store.execute("INSERT INTO devices VALUES(?,?,?,?,?)",(id,"test","Test","hash",time.time()))
        self.store.execute("INSERT INTO queues(device_id) VALUES(?)",(id,))
        entries=[(uid(),t) for t in ids]
        context={"baseline":[e for e,_ in entries],"stopped_reset":True}
        self.store.revise_queue(id,0,entries,0,"random",context)
        # Triggers detect even a delete/reinsert of identical values.
        self.store.execute("CREATE TRIGGER forbid_delete BEFORE DELETE ON queue_entries BEGIN SELECT RAISE(ABORT,'queue rewrite'); END")
        self.store.execute("CREATE TRIGGER forbid_insert BEFORE INSERT ON queue_entries BEGIN SELECT RAISE(ABORT,'queue rewrite'); END")
        self.store.execute("CREATE TRIGGER forbid_update BEFORE UPDATE ON queue_entries BEGIN SELECT RAISE(ABORT,'queue rewrite'); END")
        context.pop("stopped_reset")
        self.assertEqual(self.store.revise_cursor(id,1,2,context),2)
        q=self.store.queue(id,0,0)
        self.assertEqual((q["revision"],q["cursor"],q["mode"],q["context"]),(2,2,"random",context))
        self.assertEqual(self.store.entries(id),entries)
        self.store.set_cursor(id,1,entries[0][0])
        self.assertEqual(self.store.queue(id,0,0)["cursor"],2)
        with self.assertRaises(ValueError): self.store.revise_cursor(id,1,0,{})
        self.assertEqual(self.store.queue(id,0,0)["context"],context)
        self.assertEqual(self.store.revise_cursor(id,2,0,{**context,"stopped_reset":True}),3)
        self.assertTrue(self.store.queue(id,0,0)["context"]["stopped_reset"])
        self.assertEqual(self.store.entries(id),entries)

class APITests(unittest.TestCase):
    def test_artist_albums_group_compilations_and_paginate(self):
        with tempfile.TemporaryDirectory() as t:
            app=create_app(Path(t)/"db.sqlite",t)
            ids=seed(app.state.store,t,4)
            app.state.store.execute("UPDATE tracks SET album='Collection',album_artist='Various' WHERE id=?",(ids[0],))
            app.state.store.execute("UPDATE tracks SET artist='Other',album_artist='Other' WHERE id=?",(ids[1],))
            with TestClient(app) as c:
                result=c.get("/api/v1/library/albums",params={"artist":"Žluťoučký","limit":1}).json()
                self.assertEqual(result["total"],2)
                self.assertEqual(result["items"],[{"album":"Collection","album_artist":"Various","tracks":1}])
                second=c.get("/api/v1/library/albums",params={"artist":"Žluťoučký","limit":1,"offset":1}).json()
                self.assertEqual(second["items"],[{"album":"Test","album_artist":"Žluťoučký","tracks":2}])

    def test_pairing_write_guard_and_analytics(self):
        with tempfile.TemporaryDirectory() as t:
            app=create_app(Path(t)/"db.sqlite",t)
            with TestClient(app) as c:
                self.assertEqual(c.post("/api/v1/players/pairing-code",json={}).status_code,403)
                self.assertEqual(c.post("/api/v1/players/pairing-code",json={},headers={**HEADERS,"Origin":"http://other.invalid"}).status_code,403)
                self.assertEqual(c.get("/api/v1/health",headers={"Host":"rebind.example.com"}).status_code,403)
                code=c.post("/api/v1/players/pairing-code",json={},headers=HEADERS).json()["code"]
                p=c.post("/api/v1/players/pair",json={"code":code,"name":"Zone"},headers=HEADERS).json()
                self.assertEqual(c.post("/api/v1/players/pair",json={"code":code,"name":"Again"},headers=HEADERS).status_code,403)
                self.assertNotIn("token",c.get("/api/v1/players").json()[0])
                self.assertNotEqual(app.state.store.one("SELECT token_hash FROM devices")["token_hash"],p["token"])
                self.assertFalse(c.get("/api/v1/analytics").json()["enabled"])
                self.assertEqual(c.post("/api/v1/analytics/events",json=[],headers=HEADERS).json()["stored"],0)
                self.assertEqual(c.post("/api/v1/players/"+p["id"]+"/transport",json={"action":"play"},headers=HEADERS).status_code,409)

class AgentTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.mpd=FakeMPD();self.agent=Agent({"music_root":str(self.root)},self.root/"state",self.mpd)
        self.entries=[]
        for i in range(20):
            filename=f"{i}.flac";(self.root/filename).write_bytes(b"music")
            self.entries.append({"entry_id":uid(),"track_id":uid(),"path":filename,"position":i})
    async def asyncTearDown(self):self.temp.cleanup()
    async def command(self,action,**kw):
        ack=await self.agent.command({"id":uid(),"action":action,**kw})
        self.assertTrue(ack["ok"],ack)
        return ack["result"]
    async def test_select_local_preserves_window_and_history(self):
        await self.command("sync",revision=1,items=self.entries[:WINDOW])
        await self.command("play")
        self.mpd.elapsed=37
        before=list(self.mpd.commands)
        self.agent.data["pending_seek"]=70
        cmd={"id":uid(),"action":"select_local","revision":1,"entry_id":self.entries[2]["entry_id"],"expected_entry_id":self.entries[0]["entry_id"],"reason":"skip"}
        ack=await self.agent.command(cmd)
        self.assertTrue(ack["ok"],ack)
        self.assertEqual(ack["result"]["entry_id"],self.entries[2]["entry_id"])
        self.assertEqual(ack["result"]["elapsed"],0)
        self.assertEqual(self.mpd.commands[len(before):],[("playid",(self.mpd.items[2]["Id"],))])
        self.assertEqual(len(self.agent.data["events"]),1)
        self.assertEqual(self.agent.data["events"][0]["reason"],"skip")
        self.assertEqual(self.agent.data["events"][0]["elapsed"],37)
        self.assertNotIn("pending_seek",self.agent.data)
        self.assertEqual(await self.agent.command(cmd),ack)
        self.assertEqual(len(self.agent.data["events"]),1)
        other=Agent(self.agent.config,self.root/"state",self.mpd)
        self.assertEqual((await other.observe())["entry_id"],self.entries[2]["entry_id"])

    async def test_select_local_rejects_stale_missing_and_changed_mapping(self):
        await self.command("sync",revision=1,items=self.entries[:WINDOW])
        await self.command("play")
        before=list(self.mpd.commands)
        for args in ({"revision":0,"entry_id":self.entries[1]["entry_id"]},
                     {"revision":1,"entry_id":self.entries[-1]["entry_id"]},
                     {"revision":1,"entry_id":self.entries[1]["entry_id"],"expected_entry_id":self.entries[3]["entry_id"]}):
            ack=await self.agent.command({"id":uid(),"action":"select_local",**args})
            self.assertFalse(ack["ok"])
        self.mpd.items[1]["file"]="unmanaged.flac"
        ack=await self.agent.command({"id":uid(),"action":"select_local","revision":1,"entry_id":self.entries[1]["entry_id"]})
        self.assertFalse(ack["ok"])
        self.assertEqual(self.mpd.commands,before)
        self.assertEqual(self.agent.data["events"],[])

    async def test_select_local_failed_play_does_not_finish_session(self):
        await self.command("sync",revision=1,items=self.entries[:WINDOW])
        await self.command("play")
        original=self.mpd.call
        async def fail_play(action,*args):
            if action=="playid": raise MPDError("Test failure")
            return await original(action,*args)
        with patch.object(self.mpd,"call",side_effect=fail_play):
            ack=await self.agent.command({"id":uid(),"action":"select_local","revision":1,"entry_id":self.entries[1]["entry_id"]})
        self.assertFalse(ack["ok"])
        self.assertEqual(self.agent.data["events"],[])
        self.assertEqual(self.agent.session["entry_id"],self.entries[0]["entry_id"])
        self.assertTrue(self.agent.check_playlist)

    async def test_window_refill_reconnect_no_clear_and_outage(self):
        await self.command("sync",revision=1,items=self.entries[:WINDOW])
        await self.command("play")
        for _ in range(6):
            self.mpd.elapsed=119;await self.agent.observe();self.mpd.advance();await self.agent.observe()
        active=self.mpd.current;clears=self.mpd.commands.count(("clear",()))
        await self.command("sync",revision=1,items=self.entries[6:17])
        self.assertEqual(self.mpd.current,active)
        self.assertEqual(self.mpd.state,"play")
        self.assertEqual(len(self.mpd.items),WINDOW)
        self.assertEqual(self.mpd.commands.count(("clear",())),clears)
        self.assertEqual(len(self.agent.data["events"]),6)
        await self.command("sync",revision=1,items=self.entries[6:17])
        self.assertEqual(self.mpd.commands.count(("clear",())),clears)
        # Agent process restart on same host boot does not interrupt playback.
        other=Agent(self.agent.config,self.root/"state",self.mpd)
        self.assertEqual((await other.observe())["state"],"play")
        self.mpd.fail=True
        state=await other.observe()
        self.assertEqual(state["mpd"],"unavailable")
        self.assertEqual(self.mpd.state,"play")
        self.mpd.fail=False
        # Core outage: no more refills, only remaining local entries play.
        for _ in range(11): self.mpd.advance() if self.mpd.state=="play" else None
        self.assertEqual(self.mpd.state,"stop")
    async def test_mpd_recovery_remaps_ids_without_interrupting_audio(self):
        await self.command("sync",revision=1,items=self.entries[:WINDOW])
        await self.command("play")
        self.mpd.fail=True
        self.assertEqual((await self.agent.observe())["mpd"],"unavailable")
        self.mpd.fail=False
        for item in self.mpd.items: item["Id"]=str(int(item["Id"])+100)
        self.mpd.current=self.mpd.items[0]["Id"]
        before=list(self.mpd.commands)
        state=await self.agent.observe()
        self.assertEqual(state["revision"],1)
        self.assertEqual(state["entry_id"],self.entries[0]["entry_id"])
        self.assertEqual(state["state"],"play")
        self.assertEqual(self.mpd.commands,before)

    async def test_mpd_recovery_empty_queue_requires_core_sync_without_autoplay(self):
        await self.command("sync",revision=1,items=self.entries[:WINDOW])
        await self.command("play")
        self.mpd.fail=True
        await self.agent.observe()
        self.mpd.fail=False
        self.mpd.items=[];self.mpd.current=None;self.mpd.state="stop"
        state=await self.agent.observe()
        self.assertEqual(state["revision"],-1)
        self.assertEqual(state["local_remaining"],0)
        self.assertIsNone(state["entry_id"])
        await self.command("sync",revision=1,items=self.entries[:WINDOW])
        self.assertEqual(self.mpd.state,"stop")
        await self.command("play")
        self.assertEqual(self.mpd.state,"play")

    async def test_mpd_recovery_unknown_active_queue_defers_repair(self):
        await self.command("sync",revision=1,items=self.entries[:WINDOW])
        await self.command("play")
        self.mpd.fail=True
        await self.agent.observe()
        self.mpd.fail=False
        self.mpd.items[0]["file"]="unmanaged.flac"
        before=list(self.mpd.commands)
        self.assertEqual((await self.agent.observe())["mpd"],"unavailable")
        self.assertEqual(self.mpd.commands,before)
        self.mpd.state="stop"
        self.assertEqual((await self.agent.observe())["revision"],-1)

    async def test_new_boot_waits_and_starts_at_zero(self):
        await self.command("sync",revision=1,items=self.entries[:WINDOW])
        await self.command("play")
        self.mpd.elapsed=42;self.mpd.state="pause"
        other=Agent(self.agent.config,self.root/"state",self.mpd)
        other.boot="simulated-new-boot";other.boot_pending=True
        result=await other.observe()
        self.assertEqual(result["state"],"stop")
        self.assertEqual(result["elapsed"],0)
        ack=await other.command({"id":uid(),"action":"play"})
        self.assertTrue(ack["ok"])
        self.assertEqual(self.mpd.elapsed,0)
    async def test_mpd_stream_command_timeout(self):
        path=self.root/"mpd.sock"
        captured=[]
        release_response=asyncio.Event()
        async def handler(reader,writer):
            writer.write(b"OK MPD 0.24.4\n")
            await writer.drain()
            cmd=(await reader.readline()).decode()
            captured.append(cmd)
            if cmd.startswith("addid "): writer.write(b"Id: 7\nOK\n")
            else: await release_response.wait()
            await writer.drain()
            writer.close()
        from unittest.mock import patch
        # Some CI sandboxes deny AF_UNIX; exercise the same protocol via a real TCP stream there.
        try:
            server=await asyncio.start_unix_server(handler,path)
            from contextlib import nullcontext
            transport=nullcontext()
        except PermissionError:
            server=await asyncio.start_server(handler,"127.0.0.1",0)
            port=server.sockets[0].getsockname()[1]
            async def through_tcp(_path,limit):
                return await asyncio.open_connection("127.0.0.1",port,limit=limit)
            transport=patch("asyncio.open_unix_connection",through_tcp)
        async with server:
            with transport:
                # Give the successful handshake scheduling headroom. The second
                # command intentionally never replies until the test releases it.
                mpd=MPD(str(path),timeout=.5)
                try:
                    self.assertEqual(await mpd.call("addid",'file:///test "name".flac',timeout=3),["Id: 7"])
                    self.assertEqual(captured[0], 'addid "file:///test '+chr(92)+'"name'+chr(92)+'".flac"'+chr(10))
                    with self.assertRaises(MPDError): await mpd.status()
                    self.assertEqual(captured[-1],"status\n")
                finally:
                    release_response.set()
            await asyncio.sleep(.05)

    async def test_validation_before_clear_and_idempotent_command(self):
        await self.command("sync",revision=1,items=self.entries[:WINDOW])
        await self.command("play")
        bad={**self.entries[0],"entry_id":uid(),"path":"../escape"}
        ack=await self.agent.command({"id":uid(),"action":"sync","revision":2,"items":[bad]})
        self.assertFalse(ack["ok"]); self.assertEqual(self.mpd.state,"play")
        cmd={"id":uid(),"action":"seek","position":10}
        first=await self.agent.command(cmd)
        self.mpd.elapsed=20
        self.assertEqual(await self.agent.command(cmd),first)
        self.assertEqual(self.mpd.elapsed,20)

class IntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_rest_websocket_queue_refill_and_core_restart(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);music=root/"music";music.mkdir()
            app=create_app(root/"db.sqlite",music)
            ids=seed(app.state.store,music,120)
            sock=socket.socket();sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);sock.bind(("127.0.0.1",0));sock.listen()
            port=sock.getsockname()[1]
            server=uvicorn.Server(uvicorn.Config(app,log_level="error",lifespan="off"))
            task=asyncio.create_task(server.serve(sockets=[sock]))
            agent_task=None
            target_task=None
            async def until(fn,timeout=12):
                end=time.monotonic()+timeout
                while time.monotonic()<end:
                    if await fn(): return
                    await asyncio.sleep(.1)
                self.fail("Condition did not become true")
            async def started():return server.started
            try:
                await until(started)
                url=f"http://127.0.0.1:{port}"
                async with httpx.AsyncClient(base_url=url,headers=HEADERS,timeout=30,trust_env=False) as c:
                    code=(await c.post("/api/v1/players/pairing-code",json={})).json()["code"]
                    p=(await c.post("/api/v1/players/pair",json={"code":code,"name":"Test"})).json()
                    path="/api/v1/players/"+p["id"]
                    mpd=FakeMPD()
                    agent=Agent({**p,"core_url":url,"music_root":str(music),"gpio_button":{}},root/"agent",mpd)
                    agent_task=asyncio.create_task(agent.connect())
                    async def ready():
                        result=(await c.get(path+"/status")).json()
                        return result.get("mpd")=="ok" and result.get("revision")==0 and agent.button_ready
                    await until(ready)
                    response=await c.post(path+"/queue",json={"revision":0,"track_ids":ids,"start":True})
                    self.assertEqual(response.status_code,200,response.text)
                    self.assertEqual(response.json()["total"],120)
                    self.assertEqual(len(mpd.items),WINDOW)
                    self.assertEqual(mpd.state,"play")
                    for _ in range(6):
                        mpd.elapsed=119;await agent.observe();mpd.advance();await agent.observe()
                    async def refilled():
                        return len(agent.data["items"])==WINDOW and agent.data["items"][0]["position"]==6
                    await until(refilled)
                    position=mpd.current;clears=mpd.commands.count(("clear",()))
                    page=(await c.get(path+"/queue?offset=100&limit=10")).json()
                    self.assertEqual(len(page["items"]),10)
                    move=page["items"][1]
                    response=await c.post(path+"/queue",json={"revision":1,"operation":"move","move_id":move["entry_id"],"move_to":100})
                    self.assertEqual(response.status_code,200,response.text)
                    self.assertEqual(mpd.current,position)
                    self.assertEqual(mpd.commands.count(("clear",())),clears)
                    before=app.state.store.entries(p["id"])
                    cursor=app.state.store.queue(p["id"],0,0)["cursor"]
                    r=await c.post(path+"/queue",json={"revision":2,"operation":"mode","mode":"random"})
                    self.assertEqual(r.status_code,200,r.text)
                    self.assertEqual(r.json()["mode"],"random")
                    after=app.state.store.entries(p["id"])
                    self.assertEqual(before[:cursor+1],after[:cursor+1])
                    self.assertCountEqual(before,after)
                    self.assertEqual(mpd.current,position)
                    r=await c.post(path+"/queue",json={"revision":3,"operation":"mode","mode":"sequential"})
                    self.assertEqual(r.status_code,200,r.text)
                    self.assertEqual(r.json()["mode"],"sequential")
                    self.assertEqual(app.state.store.entries(p["id"]),before)
                    victim=before[-1][0]
                    r=await c.post(path+"/queue",json={"revision":4,"operation":"remove","move_id":before[cursor][0]})
                    self.assertEqual(r.status_code,422)
                    r=await c.post(path+"/queue",json={"revision":4,"operation":"remove","move_id":victim})
                    self.assertEqual(r.status_code,200,r.text)
                    self.assertEqual(app.state.store.entries(p["id"]),before[:-1])
                    self.assertEqual(mpd.current,position)
                    self.assertEqual(mpd.commands.count(("clear",())),clears)
                    # Simulate lost transfer-end acknowledgement, then Core restart.
                    ack=await agent.command({"id":uid(),"action":"snapshot","button_guard":"begin","guard_id":"interrupted"})
                    self.assertTrue(ack["ok"])
                    # Disconnect WS, create a fresh Core process state over the same DB.
                    agent_task.cancel()
                    await asyncio.gather(agent_task,return_exceptions=True)
                    agent_task=None
                    server.should_exit=True
                    await task
                    sock.close()
                    self.assertEqual(mpd.state,"play")
                    await agent.button_toggle(agent.button_generation)
                    self.assertEqual(mpd.state,"play")
                    self.assertTrue(agent.data.get("button_guard"))
                    sock=socket.socket();sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);sock.bind(("127.0.0.1",port));sock.listen()
                    app2=create_app(root/"db.sqlite",music)
                    server=uvicorn.Server(uvicorn.Config(app2,log_level="error",lifespan="off"))
                    task=asyncio.create_task(server.serve(sockets=[sock]))
                    await until(started)
                    agent_task=asyncio.create_task(agent.connect())
                    async def reconnected():
                        result=(await c.get(path+"/status")).json()
                        return result.get("revision")==5 and result.get("mpd")=="ok" and agent.button_ready and not agent.data.get("button_guard")
                    await until(reconnected)
                    self.assertEqual(mpd.current,position)
                    self.assertEqual(mpd.commands.count(("clear",())),clears)
                    self.assertEqual((await c.get(path+"/queue")).json()["total"],119)
                    async def history():
                        return len((await c.get("/api/v1/history")).json())>=6
                    await until(history)
                    code=(await c.post("/api/v1/players/pairing-code",json={})).json()["code"]
                    p2=(await c.post("/api/v1/players/pair",json={"code":code,"name":"Target"})).json()
                    target_path="/api/v1/players/"+p2["id"]
                    target_mpd=FakeMPD()
                    target=Agent({**p2,"core_url":url,"music_root":str(music),"gpio_button":{}},root/"target",target_mpd)
                    target_task=asyncio.create_task(target.connect())
                    async def target_ready():
                        data=(await c.get(target_path+"/status")).json()
                        return data.get("revision")==0 and data.get("mpd")=="ok" and target.button_ready
                    await until(target_ready)
                    mpd.elapsed=55
                    sync_target=target.sync
                    async def during_transfer(cmd):
                        self.assertTrue(agent.data.get("button_guard"))
                        self.assertTrue(target.data.get("button_guard"))
                        before=(list(mpd.commands),list(target_mpd.commands))
                        await agent.button_toggle(agent.button_generation)
                        await target.button_toggle(target.button_generation)
                        self.assertEqual((mpd.commands,target_mpd.commands),before)
                        await sync_target(cmd)
                    with patch.object(target,"sync",side_effect=during_transfer):
                        response=await c.post(path+"/transfer",json={"target_id":p2["id"],
                            "source_revision":5, "target_revision":0, "state":"play",
                            "entry_id":agent.data["anchor"]})
                    self.assertFalse(agent.data.get("button_guard"))
                    self.assertFalse(target.data.get("button_guard"))
                    self.assertEqual(response.status_code,200,response.text)
                    self.assertEqual(mpd.state,"stop")
                    self.assertEqual(target_mpd.state,"play")
                    self.assertEqual(target_mpd.elapsed,55)
                    moved=(await c.get(target_path+"/queue")).json()
                    self.assertEqual((moved["total"],moved["cursor"]),(119,6))
                    self.assertEqual([t for _,t in app2.state.store.entries(p2["id"])],
                                     [t for _,t in app2.state.store.entries(p["id"])])
                    await c.put("/api/v1/tracks/"+ids[0]+"/preference",json={"value":-1})
                    response=await c.post(target_path+"/queue",json={"revision":1,"scope":"all","mode":"random","start":False})
                    self.assertEqual(response.status_code,200,response.text)
                    self.assertEqual(response.json()["total"],119)
                    self.assertEqual(target_mpd.state,"stop")
                    self.assertEqual((await c.post(target_path+"/queue",json={"revision":2,"operation":"clear"})).json()["total"],0)
                    # Search additions preserve the queue and include tracks on compilations.
                    app2.state.store.execute("UPDATE tracks SET album='Collection',album_artist='Various' WHERE id=?",(ids[0],))
                    r=await c.post(target_path+"/queue",json={"revision":3,"operation":"append","track_ids":[ids[1]]})
                    self.assertEqual(r.status_code,200,r.text)
                    r=await c.post(target_path+"/queue",json={"revision":4,"operation":"append","scope":"album","value":"Collection","album_artist":"Various"})
                    self.assertEqual(r.status_code,200,r.text)
                    self.assertEqual([x["id"] for x in r.json()["items"]],[ids[1],ids[0]])
                    r=await c.post(target_path+"/queue",json={"revision":5,"operation":"insert","scope":"artist","value":"Žluťoučký"})
                    self.assertEqual(r.status_code,200,r.text)
                    self.assertEqual(r.json()["total"],122)
                    self.assertEqual(r.json()["items"][0]["id"],ids[1])
                    self.assertEqual(target_mpd.state,"stop")
                    # Reversible shuffle with additions and removal while active.
                    original=app2.state.store.entries(p2["id"])
                    # Force a different next entry from the sequential baseline.
                    with patch("core.main.random.shuffle",side_effect=lambda items:items.reverse()):
                        r=await c.post(target_path+"/queue",json={"revision":6,"operation":"mode","mode":"random"})
                    self.assertEqual(r.status_code,200,r.text)
                    r=await c.post(target_path+"/queue",json={"revision":7,"operation":"remove","move_id":original[-1][0]})
                    self.assertEqual(r.status_code,200,r.text)
                    r=await c.post(target_path+"/queue",json={"revision":8,"operation":"append","track_ids":[ids[2]]})
                    self.assertEqual(r.status_code,200,r.text)
                    appended=app2.state.store.entries(p2["id"])[-1]
                    r=await c.post(target_path+"/queue",json={"revision":9,"operation":"insert","track_ids":[ids[3]]})
                    self.assertEqual(r.status_code,200,r.text)
                    inserted=app2.state.store.entries(p2["id"])[1]
                    r=await c.post(target_path+"/queue",json={"revision":10,"operation":"mode","mode":"sequential"})
                    self.assertEqual(r.status_code,200,r.text)
                    self.assertEqual(app2.state.store.entries(p2["id"]),original[:1]+[inserted]+original[1:-1]+[appended])
                    # Explicit stop unlocks the complete master queue; pause does not.
                    r=await c.post(target_path+"/transport",json={"action":"select","entry_id":inserted[0]})
                    self.assertEqual(r.status_code,200,r.text)
                    q=(await c.get(target_path+"/queue")).json()
                    rev=q["revision"]
                    before_commands=len(target_mpd.commands)
                    r=await c.post(target_path+"/transport",json={"action":"next"})
                    self.assertEqual(r.status_code,200,r.text)
                    self.assertEqual(r.json()["entry_id"],original[1][0])
                    self.assertEqual(r.json()["track"]["entry_id"],original[1][0])
                    self.assertEqual((await c.get(target_path+"/queue")).json()["revision"],rev)
                    self.assertEqual((await c.get(target_path+"/queue")).json()["cursor"],2)
                    self.assertFalse(any(cmd in ("clear","stop","addid") for cmd,_ in target_mpd.commands[before_commands:]))
                    r=await c.post(target_path+"/transport",json={"action":"previous"})
                    self.assertEqual(r.status_code,200,r.text)
                    self.assertEqual(r.json()["entry_id"],inserted[0])
                    # Simulate lost acknowledgement after a successful local selection.
                    conn=app2.state.players.connections[p2["id"]]
                    request=conn.request
                    async def uncertain(action,**args):
                        result=await request(action,**args)
                        if action=="select_local":
                            from fastapi import HTTPException
                            raise HTTPException(503,"Selection outcome uncertain")
                        return result
                    before_commands=len(target_mpd.commands)
                    with patch.object(conn,"request",side_effect=uncertain):
                        r=await c.post(target_path+"/transport",json={"action":"next"})
                    self.assertEqual(r.status_code,503,r.text)
                    self.assertEqual([cmd for cmd,_ in target_mpd.commands[before_commands:] if cmd in ("playid","clear","stop")],["playid"])
                    r=await c.post(target_path+"/transport",json={"action":"previous"})
                    self.assertEqual(r.status_code,200,r.text)
                    target_mpd.elapsed=42
                    r=await c.post(target_path+"/transport",json={"action":"pause"})
                    self.assertEqual(r.status_code,200,r.text)
                    self.assertEqual(target_mpd.state,"pause")
                    self.assertEqual(target_mpd.elapsed,42)
                    r=await c.post(target_path+"/transport",json={"action":"play"})
                    self.assertEqual(r.status_code,200,r.text)
                    self.assertEqual(target_mpd.state,"play")
                    self.assertEqual(target_mpd.elapsed,42)
                    r=await c.post(target_path+"/transport",json={"action":"pause"})
                    self.assertEqual(r.status_code,200,r.text)
                    q=(await c.get(target_path+"/queue")).json()
                    self.assertEqual(q["cursor"],1)
                    r=await c.post(target_path+"/queue",json={"revision":q["revision"],"operation":"remove","move_id":original[0][0]})
                    self.assertEqual(r.status_code,422)
                    before=app2.state.store.entries(p2["id"])
                    target.data["pending_seek"]=77
                    r=await c.post(target_path+"/transport",json={"action":"stop"})
                    self.assertEqual(r.status_code,200,r.text)
                    self.assertEqual(target_mpd.state,"stop")
                    now=(await c.get(target_path+"/now-playing")).json()
                    self.assertNotIn("pending_seek",target.data)
                    self.assertTrue(now["queue_unlocked"])
                    self.assertEqual(now["cursor"],0)
                    self.assertEqual(app2.state.store.entries(p2["id"]),before)
                    q=(await c.get(target_path+"/queue")).json()
                    r=await c.post(target_path+"/queue",json={"revision":q["revision"],"operation":"move","move_id":before[0][0],"move_to":2})
                    self.assertEqual(r.status_code,200,r.text)
                    r=await c.post(target_path+"/queue",json={"revision":r.json()["revision"],"operation":"remove","move_id":inserted[0]})
                    self.assertEqual(r.status_code,200,r.text)
                    expected=app2.state.store.entries(p2["id"])
                    r=await c.post(target_path+"/queue",json={"revision":r.json()["revision"],"operation":"mode","mode":"random"})
                    self.assertEqual(r.status_code,200,r.text)
                    r=await c.post(target_path+"/queue",json={"revision":r.json()["revision"],"operation":"mode","mode":"sequential"})
                    self.assertEqual(r.status_code,200,r.text)
                    self.assertEqual(app2.state.store.entries(p2["id"]),expected)
                    r=await c.post(target_path+"/transport",json={"action":"play"})
                    self.assertEqual(r.status_code,200,r.text)
                    self.assertEqual(target_mpd.state,"play")
                    now=(await c.get(target_path+"/now-playing")).json()
                    self.assertFalse(now["queue_unlocked"])
                    self.assertEqual(now["cursor"],0)
                    self.assertEqual(now["track"]["entry_id"],expected[0][0])
                    self.assertEqual(target_mpd.elapsed,0)
                    # Local button must update the public Core state and relock after Stop,
                    # without changing queue revision, disturbing source, or issuing a sync.
                    r=await c.post(target_path+"/transport",json={"action":"stop"})
                    self.assertEqual(r.status_code,200,r.text)
                    revision=target.data["revision"]
                    source_commands=list(mpd.commands)
                    async def button_available():
                        return target.button_allowed()
                    await until(button_available)
                    before_commands=len(target_mpd.commands)
                    await target.button_toggle(target.button_generation)
                    async def local_play_seen():
                        now=(await c.get(target_path+"/now-playing")).json()
                        return now["state"]=="play" and not now["queue_unlocked"]
                    await until(local_play_seen)
                    self.assertEqual(target.data["revision"],revision)
                    self.assertEqual(app2.state.store.entries(p2["id"]),expected)
                    self.assertEqual([cmd for cmd,_ in target_mpd.commands[before_commands:]],["playid"])
                    await until(button_available)
                    await target.button_toggle(target.button_generation)
                    async def local_pause_seen():
                        return (await c.get(target_path+"/status")).json().get("state")=="pause"
                    await until(local_pause_seen)
                    self.assertEqual(mpd.commands,source_commands)

            finally:
                if target_task:
                    target_task.cancel();await asyncio.gather(target_task,return_exceptions=True)
                if agent_task:
                    agent_task.cancel();await asyncio.gather(agent_task,return_exceptions=True)
                server.should_exit=True
                await task

if __name__=="__main__":unittest.main()
