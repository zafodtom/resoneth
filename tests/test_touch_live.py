"""HTTP to real Core to real WebSocket Agent, with only MPD simulated."""
import asyncio
import socket
import io
from PIL import Image
import tempfile
import threading
import time
import unittest
from pathlib import Path

import httpx
import uvicorn

from core.main import create_app
from resoneth_player.agent import Agent
from resoneth_touch.__main__ import make_server
from resoneth_touch.client import Core, settings
from test_foundation import FakeMPD, seed


class LiveTest(unittest.IsolatedAsyncioTestCase):
    async def test_touch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = create_app(root/"db.sqlite", root)
            store, players = app.state.store, app.state.players
            ids = seed(store, root, 102)
            store.execute("INSERT INTO unavailable VALUES(?,1)", (ids[-1],))
            dev = players.pair(players.issue_code()["code"], "Test")
            other = players.pair(players.issue_code()["code"], "Other")
            sock = socket.socket()
            sock.bind(("127.0.0.1", 0))
            sock.listen()
            server = uvicorn.Server(uvicorn.Config(app, log_level="error", lifespan="off"))
            task = asyncio.create_task(server.serve(sockets=[sock]))
            url = f"http://127.0.0.1:{sock.getsockname()[1]}"
            config = dict(dev, core_url=url, music_root=tmp)
            self.assertEqual(set(settings(config)), {"core_url", "id"})
            core = Core(config)
            local = make_server(0, core)
            thread = threading.Thread(target=local.serve_forever, daemon=True)
            thread.start()
            origin = f"http://127.0.0.1:{local.server_port}"
            mpd = FakeMPD()
            agent = Agent(config, root/"agent", mpd)
            agent_task = None
            try:
                async with asyncio.timeout(10):
                    while not server.started:
                        await asyncio.sleep(.05)
                agent_task = asyncio.create_task(agent.connect())
                async with httpx.AsyncClient(base_url=origin, trust_env=False,
                        headers={"Origin":origin,"X-Resoneth":"1"}) as c:
                    async def state():
                        res = await c.get("/state")
                        self.assertEqual(res.status_code, 200)
                        self.assertNotIn("path", res.text)
                        self.assertNotIn(dev["token"], res.text)
                        return res.json()

                    async def command(action, code=200, at=None, **extra):
                        s = at or await state()
                        body = {k:s[k] for k in ("revision","entry_id","state")}
                        r = await c.post("/command", json=dict(body, action=action, **extra))
                        self.assertEqual(r.status_code, code, (action, s, r.text))
                        return await state()

                    async with asyncio.timeout(12):
                        while not (await state())["ready"]:
                            await asyncio.sleep(.1)
                    self.assertEqual((await c.post("/command", json={}, headers={"Origin":"http://bad"})).status_code,403)
                    self.assertEqual((await c.get("/cover/"+ids[0])).status_code,404)
                    await command("random",422)
                    await command("random",422,confirm=True,player_id=other["id"])
                    await command("play",409)
                    first = await command("random",confirm=True)
                    self.assertEqual((first["total"],first["state"],len(mpd.items)),(100,"stop",11))
                    self.assertFalse(any(cmd=="playid" for cmd,_ in mpd.commands))
                    tid = first["track"]["id"]
                    Image.new("RGB",(1024,1024)).save(root/"art.jpg")
                    store.execute("UPDATE tracks SET artwork='art.jpg' WHERE id=?",(tid,))
                    cover = await c.get("/cover/"+tid)
                    self.assertEqual(Image.open(io.BytesIO(cover.content)).size,(400,400))
                    self.assertEqual((await command("like"))["track"]["preference"],1)
                    self.assertEqual((await command("neutral"))["track"]["preference"],0)
                    self.assertEqual((await command("dislike"))["track"]["preference"],-1)
                    playing = await command("play")
                    self.assertEqual(playing["state"],"play")
                    await command("seek",422,position=121)
                    self.assertEqual((await command("seek",position=44))["elapsed"],44)
                    self.assertEqual((await command("pause"))["state"],"pause")
                    await command("play")
                    self.assertEqual((await command("next"))["cursor"],1)
                    await command("seek",409,at=playing,position=10)
                    await command("like",409,at=playing)
                    self.assertEqual((await command("previous"))["cursor"],0)
                    self.assertEqual((await command("shuffle"))["mode"],"random")
                    self.assertEqual((await command("sequential"))["mode"],"sequential")
                    await command("stop")
                    await command("random",409,at=first,confirm=True)
                    await command("random",confirm=True)
                    queue = store.entries(dev["id"])
                    self.assertEqual({t for _,t in queue},set(ids)-{tid,ids[-1]})
                    self.assertEqual(store.entries(other["id"]),[])
                    store.execute("INSERT OR IGNORE INTO unavailable SELECT id,1 FROM tracks")
                    await command("random",422,confirm=True)
                    self.assertEqual(store.entries(dev["id"]),queue)
                    core.busy.acquire()
                    await command("play",409)
                    core.busy.release()
                    before_disconnect = await state()
                    agent_task.cancel()
                    await asyncio.gather(agent_task,return_exceptions=True)
                    async with asyncio.timeout(4):
                        while (await state())["ready"]:
                            await asyncio.sleep(.05)
                    await command("play",409,at=before_disconnect)
            finally:
                if agent_task:
                    agent_task.cancel()
                    await asyncio.gather(agent_task,return_exceptions=True)
                server.should_exit = True
                await task
                await asyncio.to_thread(local.shutdown)
                local.server_close()
                thread.join()
