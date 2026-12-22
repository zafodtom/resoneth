"""OS-09 integration with persistent Store, real Agent commands and simulated MPD."""
import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from core.db import Store, uid
from core.models import Transfer
from core.players import Players
from core.transfer import handoff, pending
from resoneth_player.agent import Agent
from test_foundation import FakeMPD, seed


class Local:
    gpio_button = True
    paused_transfer = True
    button_guard_pending = False

    def __init__(self, players, root, name):
        self.device_id = players.pair(players.issue_code()["code"], name)["id"]
        self.agent = Agent({"music_root": str(root), "gpio_button": {}}, root/name, FakeMPD())
        self.state = {}
        self.log = []
        self.after = None
        self.attach(players)

    def attach(self, players):
        import time
        self.last_seen = time.monotonic()
        players.connections[self.device_id] = self

    async def request(self, action, **args):
        self.log.append(action)
        ack = await self.agent.command({"action": action, "id": uid(), **args})
        if not ack["ok"]:
            raise HTTPException(503, ack["error"])
        self.state = ack["result"]
        self.button_guard_pending = bool(self.agent.data.get("button_guard"))
        if self.after:
            self.after(action)
        return self.state


class Transfers(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.store = Store(root/"db")
        self.players = Players(self.store)
        ids = seed(self.store, root, 6)
        self.a, self.b = [Local(self.players, root, n) for n in ("A","B")]
        self.src, self.dst = self.a.device_id, self.b.device_id
        self.original = [(uid(), ids[i]) for i in [3,0,3,5,1]]
        self.order = [self.original[i][0] for i in [1,3,4,0,2]]
        self.old = [(uid(), ids[2]), (uid(), ids[4])]
        self.store.revise_queue(self.src, 0, self.original, 2, "random",
                                {"shuffle_order":self.order,"scope":"selection"})
        self.store.revise_queue(self.dst, 0, self.old, 1)
        for conn in (self.a, self.b):
            await self.players.sync(conn)
            await conn.request("snapshot", button_guard="reset")
        await self.a.request("play")
        self.a.agent.mpd.elapsed = 38.25
        self.args = dict(state="play", source_revision=1, target_revision=1,
                         entry_id=self.original[2][0], target_id=self.dst, replace_target=True)

    async def move(self, **args):
        async with self.players.control(self.src, self.dst) as (a,b):
            return await handoff(self.players, a, b, Transfer(**{**self.args, **args}))

    async def test_complete_queue_and_duplicate_identity(self):
        result = await self.move()
        self.assertIsNone(result["warning"])
        q = self.store.queue(self.dst)
        self.assertEqual((q["cursor"], q["total"], q["mode"]), (2,5,"random"))
        new = self.store.entries(self.dst)
        self.assertEqual([t for _,t in new], [t for _,t in self.original])
        ids = dict(zip([e for e,_ in self.original], [e for e,_ in new]))
        self.assertTrue(set(ids).isdisjoint(ids.values()))
        self.assertEqual(q["context"]["shuffle_order"], [ids[e] for e in self.order])
        self.assertEqual(self.store.entries(self.src), self.original)
        self.assertEqual(self.b.agent.mpd.elapsed, 38.25)
        self.assertEqual(self.a.agent.mpd.state, "stop")
        self.assertEqual(pending(self.store), [])
        with self.assertRaises(HTTPException):
            await self.move()
        self.assertEqual(self.b.log.count("resume_at"), 1)

    async def test_stopped_source_all_destination_states(self):
        await self.a.request("stop")
        for revision, target_state in enumerate(("stop","pause","play"),1):
            if target_state != "stop":
                await self.b.request("play")
                if target_state == "pause":
                    await self.b.request("pause")
            before = len(self.b.agent.mpd.commands)
            result = await self.move(state="stop",target_revision=revision,replace_target=False)
            self.assertIsNone(result["warning"])
            self.assertEqual(result["state"],"stop")
            q = self.store.queue(self.dst)
            self.assertEqual((q["cursor"],q["total"],q["mode"]),(2,5,"random"))
            self.assertEqual([t for _,t in self.store.entries(self.dst)],[t for _,t in self.original])
            self.assertEqual(self.b.agent.mpd.state,"stop")
            self.assertNotIn("playid",[c for c,_ in self.b.agent.mpd.commands[before:]])
            self.assertEqual(self.store.entries(self.src),self.original)
            self.assertFalse(pending(self.store))
        self.assertNotIn("hold",self.a.log)
        self.assertNotIn("resume_at",self.b.log)
        await self.b.request("play")
        self.assertEqual(self.b.state["entry_id"],self.store.entries(self.dst)[2][0])
        self.assertEqual(self.b.state["elapsed"],0)

    async def test_stopped_source_commit_failure(self):
        await self.a.request("stop")
        await self.b.request("play")
        with patch.object(self.store,"revise_queue",side_effect=ValueError("CAS")):
            with self.assertRaises(HTTPException):
                await self.move(state="stop")
        self.assertEqual(self.store.entries(self.dst),self.old)
        self.assertEqual(self.a.agent.mpd.state,"stop")
        self.assertEqual(self.b.agent.mpd.state,"stop")
        self.assertFalse(pending(self.store))

    async def test_pause_no_audio_seek_and_play(self):
        await self.a.request("pause")
        await self.move(state="pause")
        self.assertEqual(self.b.agent.mpd.state, "stop")
        self.assertNotIn("playid", [c for c,_ in self.b.agent.mpd.commands])
        self.assertEqual((self.b.state["state"], self.b.state["elapsed"]), ("pause",38.25))
        await self.b.request("seek", position=27)
        await self.b.agent.button_toggle(self.b.agent.button_generation)
        self.assertEqual((self.b.agent.mpd.state,self.b.agent.mpd.elapsed), ("play",27))

    async def test_reject_stale(self):
        before = list(self.b.agent.mpd.commands)
        for args in ({"target_revision":0},
                     {"source_revision":0}, {"entry_id":self.original[0][0]}, {"state":"pause"}):
            with self.assertRaises(HTTPException) as ctx:
                await self.move(**args)
            self.assertEqual(ctx.exception.status_code,409)
        self.assertEqual(before,self.b.agent.mpd.commands)
    async def test_replace_playing_target_without_confirmation(self):
        await self.b.request("play")
        await self.move(replace_target=False)
        self.assertEqual(self.b.agent.mpd.state,"play")
        self.assertEqual(self.a.agent.mpd.state,"stop")
        self.assertEqual(self.store.queue(self.dst)["total"],5)

    async def test_replace_paused_target(self):
        await self.b.request("play")
        await self.b.request("pause")
        await self.a.request("pause")
        await self.move(state="pause",replace_target=False)
        self.assertEqual(self.b.state["state"],"pause")
        self.assertEqual(self.b.state["elapsed"],38.25)

    async def test_active_target_failed_staging_restores_stopped_queue(self):
        await self.b.request("play")
        original = self.b.agent.sync
        async def fail_once(cmd):
            if cmd["revision"] == 2:
                raise ValueError("staging failed")
            await original(cmd)
        with patch.object(self.b.agent,"sync",side_effect=fail_once):
            with self.assertRaises(HTTPException):
                await self.move(replace_target=False)
        self.assertEqual(self.store.entries(self.dst),self.old)
        self.assertEqual(self.b.agent.mpd.state,"stop")
        self.assertEqual(self.a.agent.mpd.state,"play")
        self.assertFalse(pending(self.store))

    async def test_legacy_pause_target_rejected_before_staging(self):
        self.b.paused_transfer=False
        await self.a.request("pause")
        with self.assertRaises(HTTPException):
            await self.move(state="pause")
        self.assertEqual(self.b.log.count("sync"),1)
        self.assertEqual(self.a.agent.mpd.state,"pause")

    async def test_lost_start_ack_rolls_back_without_second_play(self):
        def lost(action):
            if action == "resume_at":
                raise HTTPException(503)
        self.b.after = lost
        with self.assertRaises(HTTPException):
            await self.move()
        self.assertEqual(self.store.entries(self.dst), self.old)
        self.assertEqual(self.store.queue(self.dst)["cursor"],1)
        self.assertEqual(self.b.agent.data["anchor"],self.old[1][0])
        self.assertEqual(self.b.agent.mpd.state,"stop")
        self.assertEqual(self.a.agent.mpd.state,"pause")
        self.assertNotIn("stop",self.a.log)
        self.assertEqual(self.b.log.count("resume_at"),1)
        self.assertEqual(pending(self.store),[])

    async def test_advance_during_staging_does_not_stop_source(self):
        self.b.after=lambda op: self.a.agent.mpd.advance() if op=="sync" else None
        with self.assertRaises(HTTPException):
            await self.move()
        self.assertEqual(self.a.agent.mpd.state,"play")
        self.assertNotIn("hold", self.a.log)
        self.assertEqual(self.store.entries(self.dst),self.old)

    async def test_disconnect_and_restart_repair_before_unlock(self):
        def disconnect(action):
            if action == "resume_at":
                self.players.connections.pop(self.dst)
                raise HTTPException(503)
        self.b.after=disconnect
        with self.assertRaises(HTTPException):
            await self.move()
        self.assertFalse(self.a.agent.button_allowed())
        self.assertFalse(self.b.agent.button_allowed())
        self.assertEqual(self.store.entries(self.dst),self.old)
        self.b.after=None
        reboot = Players(Store(self.store.path))
        for conn in (self.a,self.b):
            conn.attach(reboot)
        with self.assertRaises(HTTPException):
            async with reboot.control(self.src):
                self.fail("source must remain fenced")
        await reboot.repair_queue(self.a)
        self.assertFalse(self.a.agent.button_allowed())
        await reboot.repair_queue(self.b)
        self.assertEqual(self.b.agent.mpd.state,"stop")
        self.assertEqual(self.b.agent.data["revision"],3)
        self.assertEqual(self.b.agent.data["anchor"],self.old[1][0])
        self.assertFalse(pending(self.store))
        for conn in (self.a,self.b):
            await reboot.repair_queue(conn)
            self.assertTrue(conn.agent.button_allowed())
        self.assertEqual(self.b.log.count("resume_at"),1)

    async def test_commit_failure_rolls_back_and_releases_guards(self):
        with patch.object(self.store,"revise_queue",side_effect=ValueError("CAS")):
            with self.assertRaises(HTTPException):
                await self.move()
        self.assertEqual(self.store.entries(self.dst),self.old)
        self.assertEqual(self.b.agent.mpd.state,"stop")
        self.assertTrue(self.a.agent.button_allowed())
        self.assertTrue(self.b.agent.button_allowed())

    async def test_stop_ack_loss_after_commit_does_not_undo_handoff(self):
        def lost(action):
            if action == "stop":
                raise HTTPException(503)
        self.a.after=lost
        result = await self.move()
        self.assertTrue(result["warning"])
        self.assertEqual(self.a.log.count("stop"),1)
        self.assertEqual(self.b.log.count("resume_at"),1)
        self.assertEqual(self.b.agent.mpd.state,"play")
        self.assertEqual(self.store.queue(self.dst)["total"],5)
        self.assertFalse(pending(self.store))

    async def test_same_revision_replaced_only_once_under_contention(self):
        results=await asyncio.gather(self.move(),self.move(),return_exceptions=True)
        self.assertEqual(sum(isinstance(r,HTTPException) for r in results),1)
        self.assertEqual(self.b.log.count("resume_at"),1)

    async def test_cancel_before_hold_restores_destination(self):
        def cancel(action):
            if action=="sync" and self.b.state["revision"]==2:
                raise asyncio.CancelledError
        self.b.after=cancel
        with self.assertRaises(asyncio.CancelledError):
            await self.move()
        self.assertEqual(self.a.agent.mpd.state,"play")
        self.assertEqual(self.b.agent.data["anchor"],self.old[1][0])
        self.assertFalse(pending(self.store))

    async def test_reject_incorrect_target_position(self):
        def wrong_position(action):
            if action=="resume_at":
                self.b.state["elapsed"]=0
        self.b.after=wrong_position
        with self.assertRaises(HTTPException):
            await self.move()
        self.assertEqual(self.store.entries(self.dst),self.old)
        self.assertEqual(self.a.agent.mpd.state,"pause")
        self.assertEqual(self.b.agent.mpd.state,"stop")

    async def test_rollback_sql_atomicity_and_schema(self):
        self.store.execute("""CREATE TRIGGER reject_transfer BEFORE DELETE ON settings
            WHEN OLD.key GLOB 'transfer.pending.*' BEGIN SELECT RAISE(ABORT,'test'); END""")
        with self.assertRaises(HTTPException):
            await self.move()
        self.assertEqual(self.store.entries(self.dst),self.old)
        self.assertEqual(self.store.one("PRAGMA user_version")["user_version"],4)
        self.assertTrue(pending(self.store))
        self.store.execute("DROP TRIGGER reject_transfer")
        await self.players.repair_queue(self.b)
        self.assertFalse(pending(self.store))
        self.assertEqual(self.b.agent.mpd.state,"stop")
