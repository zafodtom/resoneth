"""Live Core ↔ C# agent test. Only audio hardware is substituted."""
import asyncio
import socket
import tempfile
from pathlib import Path

import httpx
import uvicorn

from core.main import create_app
from test_foundation import seed


async def check(root):
    app = create_app(root/"db.sqlite", root)
    store, players = app.state.store, app.state.players
    seed(store, root, 102)
    dev = players.pair(players.issue_code()["code"], "Test")
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    sock.listen()
    server = uvicorn.Server(uvicorn.Config(app, log_level="error", lifespan="off"))
    task = asyncio.create_task(server.serve(sockets=[sock]))
    url = f"http://127.0.0.1:{sock.getsockname()[1]}"
    path = "/api/v1/players/"+dev["id"]+"/touch"
    agent = await asyncio.create_subprocess_exec(
        "dotnet", "run", "--project", "player/windows/Tests", "--no-build",
        "--", str(root), url, dev["id"], stdin=asyncio.subprocess.PIPE)
    agent.stdin.write((dev["token"]+"\n").encode())
    await agent.stdin.drain()
    try:
        async with httpx.AsyncClient(base_url=url, trust_env=False, headers={"X-Resoneth":"1"}) as http:
            async def state():
                return (await http.get(path)).raise_for_status().json()

            async def send(action, **extra):
                view = await state()
                body = {k:view[k] for k in ("revision","entry_id","state")}
                (await http.post(path, json=dict(body, action=action, **extra))).raise_for_status()
                return await state()

            async with asyncio.timeout(20):
                while not (await state())["ready"]:
                    await asyncio.sleep(.2)
            first = await send("random", confirm=True)
            assert first["total"] == 100 and first["state"] == "stop"
            assert (await send("play"))["state"] == "play"
            assert (await send("like"))["track"]["preference"] == 1
            assert (await send("seek", position=42))["elapsed"] == 42
            assert (await send("pause"))["state"] == "pause"
            following = await send("next")
            assert following["entry_id"] != first["entry_id"]
            # The compact Control read must reflect the same non-initial queue entry.
            now = (await http.get(path.removesuffix("/touch")+"/now-playing")).raise_for_status().json()
            assert now["cursor"] == following["cursor"] == now["track"]["position"]
            assert now["track"]["entry_id"] == following["entry_id"]
            assert now["total"] == following["total"]
            assert (await send("previous"))["entry_id"] == first["entry_id"]
            assert (await send("stop"))["state"] == "stop"
            print("PASS live Core, queue, transport and rating")
    finally:
        if agent.returncode is None:
            agent.terminate()
        await agent.wait()
        server.should_exit = True
        await task


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(check(Path(tmp)))
