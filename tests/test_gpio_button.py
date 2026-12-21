"""OS-08B: no real GPIO or audio device needed."""
import asyncio
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fastapi import HTTPException
from core.db import Store, uid
from core.players import Players
from resoneth_player.agent import Agent
from resoneth_player.gpio_button import ButtonConfig, Press, run_button, watch_button
from test_foundation import FakeMPD, seed


class ButtonTests(unittest.IsolatedAsyncioTestCase):
    def test_config_opt_in(self):
        for value in (None, False):
            self.assertIsNone(ButtonConfig.from_config(value))
        self.assertEqual(ButtonConfig.from_config({}), ButtonConfig())
        for value in (True, "17", {"line": True}, {"line": -1},
                      {"chip": "/etc/passwd"}, {"active_high": 1},
                      {"debounce_ms": 0}, {"unknown": 1}):
            with self.assertRaises((ValueError, TypeError)):
                ButtonConfig.from_config(value)

    def test_one_release_and_startup_held(self):
        button = Press(True)
        self.assertFalse(button.edge(False, True))
        self.assertFalse(button.edge(True, True))
        self.assertFalse(button.edge(True, True))
        self.assertTrue(button.edge(False, True))
        self.assertFalse(button.edge(False, True))
        self.assertFalse(button.edge(True, False))
        self.assertFalse(button.edge(False, True))
        self.assertFalse(button.edge(True, True))
        self.assertFalse(button.edge(False, False))
        self.assertFalse(button.edge(True, True))
        self.assertTrue(button.edge(False, True))

    async def test_optional_disabled_and_missing_binding(self):
        with patch("resoneth_player.gpio_button.watch_button", new_callable=AsyncMock) as watch:
            await run_button(SimpleNamespace(config={}))
            watch.assert_not_awaited()
        with patch.dict(sys.modules, {"gpiod": None}):
            await run_button(SimpleNamespace(config={"gpio_button": {}}))

    async def test_libgpiod2_settings_and_events(self):
        high, low = object(), object()
        rising, falling = object(), object()
        line = SimpleNamespace(Bias=SimpleNamespace(AS_IS="unchanged"),
                              Direction=SimpleNamespace(INPUT="input"),
                              Edge=SimpleNamespace(BOTH="both"),
                              Value=SimpleNamespace(ACTIVE=high))
        request = Mock()
        request.fd = 10
        request.get_value.return_value = low
        request.read_edge_events.side_effect = [
            [SimpleNamespace(line_seqno=1, timestamp_ns=time.monotonic_ns(), event_type=rising),
             SimpleNamespace(line_seqno=2, timestamp_ns=time.monotonic_ns(), event_type=falling)],
            # A sequence gap discards the first edge, then the release cannot trigger.
            [SimpleNamespace(line_seqno=4, timestamp_ns=time.monotonic_ns(), event_type=rising),
             SimpleNamespace(line_seqno=5, timestamp_ns=time.monotonic_ns(), event_type=falling)]
        ]
        cm = Mock()
        cm.__enter__ = Mock(return_value=request)
        cm.__exit__ = Mock(return_value=False)
        module = SimpleNamespace(LineSettings=Mock(return_value="settings"),
                                 request_lines=Mock(return_value=cm),
                                 EdgeEvent=SimpleNamespace(Type=SimpleNamespace(RISING_EDGE=rising)))
        agent = SimpleNamespace(button_generation=0, button_changed_ns=0,
                                button_allowed=lambda: True, button_toggle=AsyncMock())
        calls = 0
        async def ready(_):
            nonlocal calls
            calls += 1
            await asyncio.sleep(0)
            if calls == 3:
                raise asyncio.CancelledError
        with patch.dict(sys.modules, {"gpiod": module, "gpiod.line": line}):
            with patch("resoneth_player.gpio_button.readable", ready):
                with self.assertRaises(asyncio.CancelledError):
                    await watch_button(agent, ButtonConfig())
        args = module.LineSettings.call_args.kwargs
        self.assertEqual(args["direction"], "input")
        self.assertEqual(args["edge_detection"], "both")
        self.assertEqual(args["bias"], "unchanged")
        self.assertFalse(args["active_low"])
        self.assertEqual(args["debounce_period"].total_seconds(), .05)
        module.request_lines.assert_called_once_with("/dev/gpiochip0", {17: "settings"}, consumer="resoneth-button")
        agent.button_toggle.assert_awaited_once_with(0)


class AgentButtonTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.mpd = FakeMPD()
        self.config = {"music_root": str(self.root), "gpio_button": {}}
        self.agent = Agent(self.config, self.root / "state", self.mpd)
        (self.root / "track.flac").write_bytes(b"fixture")
        self.entry = dict(entry_id=uid(), track_id=uid(), path="track.flac", position=0)
        await self.command("sync", revision=1, items=[self.entry])

    async def asyncTearDown(self):
        self.temp.cleanup()

    async def command(self, action, **args):
        ack = await self.agent.command({"id": uid(), "action": action, **args})
        self.assertTrue(ack["ok"], ack)
        return ack["result"]

    async def toggle(self):
        await self.agent.button_toggle(self.agent.button_generation)

    async def test_offline_verified_window_play_pause_resume(self):
        await self.toggle()
        self.assertEqual(self.mpd.state, "stop")  # no compatible Core handshake
        await self.command("snapshot", button_guard="reset")
        await self.toggle()
        self.assertEqual(self.mpd.state, "play")
        self.mpd.elapsed = 45
        await self.toggle()
        self.assertEqual(self.mpd.state, "pause")
        await self.toggle()
        self.assertEqual((self.mpd.state, self.mpd.elapsed), ("play", 45))
        self.assertEqual(self.agent.last_state["entry_id"], self.entry["entry_id"])
        self.assertEqual(self.agent.data["revision"], 1)

    async def test_guard_persistent_and_concurrent_command(self):
        await self.command("snapshot", button_guard="reset")
        generation = self.agent.button_generation
        await self.command("snapshot", button_guard="begin", guard_id="transfer")
        await self.toggle()
        self.assertEqual(self.mpd.state, "stop")
        self.agent = Agent(self.config, self.root / "state", self.mpd)
        await self.toggle()
        self.assertEqual(self.mpd.state, "stop")
        ack = await self.agent.command({"id": uid(), "action": "snapshot", "button_guard": "end", "guard_id": "wrong"})
        self.assertFalse(ack["ok"])
        self.assertFalse(self.agent.button_allowed())
        await self.command("snapshot", button_guard="reset")
        await self.command("snapshot", button_guard="begin", guard_id="next")
        await self.command("snapshot", button_guard="end", guard_id="next")
        if generation == self.agent.button_generation:
            generation -= 1
        await self.agent.button_toggle(generation)
        self.assertEqual(self.mpd.state, "stop")
        async with self.agent.lock:
            await self.toggle()
        self.assertEqual(self.mpd.state, "stop")
        await self.toggle()
        self.assertEqual(self.mpd.state, "play")

    async def test_empty_unknown_and_unavailable_never_play(self):
        await self.command("snapshot", button_guard="reset")
        self.mpd.fail = True
        before = list(self.mpd.commands)
        await self.toggle()
        self.assertEqual(self.mpd.commands, before)
        self.mpd.fail = False
        self.mpd.items[0]["file"] = "unmanaged.flac"
        await self.toggle()
        self.assertEqual(self.mpd.commands, before)
        self.assertEqual(self.agent.data["revision"], -1)
        await self.command("sync", revision=2, items=[])
        before = list(self.mpd.commands)
        await self.toggle()
        self.assertEqual(self.mpd.commands, before)

    async def test_pause_transfer_resume_position_and_boot_protection(self):
        await self.command("snapshot", button_guard="reset")
        await self.command("resume_at", playing=False, position=42)
        self.agent.boot_pending = True
        await self.toggle()
        self.assertEqual(self.mpd.state, "stop")
        self.agent.boot_pending = False
        await self.toggle()
        self.assertEqual((self.mpd.state, self.mpd.elapsed), ("play", 42))


class CoreButtonTests(unittest.IsolatedAsyncioTestCase):
    async def test_both_guards_and_failed_release(self):
        players = Players(Mock())
        players.store.all.return_value = []
        calls = []
        def connection(name, fail=None):
            async def request(action, **kwargs):
                calls.append((name, kwargs["button_guard"], kwargs["guard_id"]))
                if kwargs["button_guard"] == fail:
                    raise HTTPException(503)
                return {}
            conn = SimpleNamespace(device_id=name, gpio_button=True, request=request, button_guard_pending=False)
            players.connections[name] = conn
            return conn
        src, dst = connection("source"), connection("target", "end")
        async with players.guard_buttons(src, dst):
            self.assertEqual([(n, op) for n, op, _ in calls], [("source", "begin"), ("target", "begin")])
        self.assertEqual([(n, op) for n, op, _ in calls][-2:], [("source", "end"), ("target", "end")])
        self.assertEqual(len({t for _, _, t in calls}), 1)
        self.assertTrue(dst.button_guard_pending)
        dst = connection("target", "begin")
        with self.assertRaises(HTTPException):
            async with players.guard_buttons(src, dst):
                self.fail("Transfer must not start with uncertain guard")
        self.assertEqual([(n, op) for n, op, _ in calls][-2:], [("source", "end"), ("target", "end")])

    async def test_legacy_player_needs_no_guards(self):
        players = Players(Mock())
        conn = SimpleNamespace(gpio_button=False, request=AsyncMock())
        async with players.guard_buttons(conn):
            pass
        conn.request.assert_not_awaited()

    async def test_observed_resume_relocks_queue_with_current_revision(self):
        with tempfile.TemporaryDirectory() as t:
            store = Store(Path(t)/"db.sqlite")
            ids = seed(store, t, 3)
            player = Players(store)
            device = player.pair(player.issue_code()["code"], "Test")["id"]
            entries = [(uid(), track) for track in ids]
            store.revise_queue(device, 0, entries, 0, "random", {"stopped_reset": True, "other": 1})
            store.observe_cursor(device, 0, entries[1][0], True)
            store.observe_cursor(device, 1, "invalid", True)
            store.observe_cursor(device, 1, entries[1][0], False)
            self.assertTrue(store.queue(device, 0, 0)["context"]["stopped_reset"])
            store.observe_cursor(device, 1, entries[1][0], True)
            q = store.queue(device, 0, 0)
            self.assertEqual((q["cursor"], q["revision"], q["context"]), (1, 1, {"other": 1}))
            self.assertEqual(store.entries(device), entries)
