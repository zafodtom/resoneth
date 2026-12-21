import asyncio
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, Mock, patch

from resoneth_display.lcd import LCD
from resoneth_display.screen import big, clean, clock, playing, progress, rate, scroll, startup
from resoneth_display.source import Entry, Playback, Queue, endpoint, lookup, match
from resoneth_player.mpd import MPDError


class Layout(unittest.TestCase):
    def test_big(self):
        for hour in range(24):
            for minute in range(60):
                frame = clock(f"{hour:02}:{minute:02}")
                self.assertEqual(frame.rows[0], b" " * 20)
                self.assertEqual(frame.rows[3], b" " * 20)
                self.assertTrue(all(b == 32 or b < 8 for row in frame.rows for b in row))
        self.assertEqual(len({big(str(n)) for n in range(10)}), 10)
        self.assertEqual(startup("192.0.2.1").rows[3].strip(), b"192.0.2.1")

    def test_clock_font(self):
        from resoneth_display.screen import BIG, CLOCK_DIGITS, CLOCK_GLYPHS
        self.assertEqual(len(CLOCK_GLYPHS), 8)
        self.assertTrue(all(len(g) == 8 and all(0 <= n <= 31 for n in g)
                            for g in CLOCK_GLYPHS))
        self.assertEqual(len({CLOCK_DIGITS[str(n)] for n in range(10)}), 10)
        self.assertEqual(CLOCK_DIGITS["1"], ("40 ", "202"))
        self.assertEqual(CLOCK_GLYPHS[4], (1, 3, 7, 15, 31, 0, 0, 0))
        for n in range(10):
            rows = big(str(n), letters=CLOCK_DIGITS)
            self.assertTrue(all(len(row) == 20 for row in rows))
            self.assertTrue(all(c == 32 or c < 8 for row in rows for c in row))
        self.assertEqual(startup().glyphs, BIG)
        self.assertEqual(startup().rows[:2], big("OSIRIS"))
        self.assertEqual(clock("11:11").glyphs, CLOCK_GLYPHS)

    def test_scroll(self):
        self.assertEqual(clean("Příliš\nžluťoučký kůň – ľščťž"), "Prilis zlutoucky kun - lsctz")
        self.assertEqual([scroll("abcdef", 4, t) for t in (0, 1, 2, 3, 4.5)],
                         ["abcd", "abcd", "bcde", "cdef", "abcd"])
        song = {"Artist": "abcdefghijklmno", "Album": "CD", "Title": "x"*20 + "z"}
        first, album, title, last = playing({"audio": "dsd64:2"}, song, "25/250", 3, "08:40").rows
        self.assertEqual(first, b"cdefghijklmno 25/250")
        self.assertEqual(album, b"CD".ljust(20))
        self.assertTrue(title.endswith(b"z"))
        self.assertEqual(last, b"DSD64 -------- 08:40")

    def test_formats(self):
        for audio, label in (("44100:16:2", "44.1k"), ("96000:24:2", "96k"),
                             ("352800:24:2", "352.8k"), ("dsd128:2", "DSD128"), ("", "--")):
            self.assertEqual(rate(audio), label)
            rows = playing({"audio": audio}, {"file": "file:///test/A%20B.dsf"},
                           "100000/100000", 0, "23:59").rows
            self.assertEqual(rows[2].strip(), b"A B")
        self.assertEqual(progress("1", "2", 3), b"\x04\x01-")
        self.assertEqual(progress("20", "2", 3), b"\x04"*3)
        for t in ("0", "nan", None, "unknown"):
            self.assertEqual(progress("1", t, 3), b"---")


class Driver(unittest.TestCase):
    @patch("resoneth_display.lcd.sleep")
    def test_bus_and_cache(self, sleep):
        writes = []
        bus = Mock()
        bus.write_byte.side_effect = lambda a, v: writes.append((a, v))
        lcd = LCD(bus)
        self.assertEqual([v for a, v in writes[:12]], [56, 60, 56]*3 + [40, 44, 40])
        writes.clear()
        lcd.draw(clock("12:00"))
        self.assertEqual({a for a, v in writes}, {0x27})
        def commands():
            values = [v for a, v in writes]
            return [(v & 240) | (values[i+3] >> 4) for i, v in enumerate(values)
                    if i % 6 == 0 and not v & 1]
        self.assertEqual(commands(), [8, 64, 128, 192, 148, 212, 12])
        writes.clear()
        lcd.draw(clock("12:00"))
        self.assertFalse(writes)
        lcd.draw(clock("12:01"))
        self.assertNotIn(64, commands())
        self.assertLess(len(writes), 100)
        writes.clear()
        lcd.draw(playing({}, {}, "", 0, "12:02"))
        self.assertIn(64, commands())
        self.assertNotIn(1, commands())


CONFIG = {"id": "p", "core_url": "http://core.invalid", "token": "unused"}
SONG = {"Id": "15", "file": "/test/example.flac"}
ITEM = {"mpd_id": "15", "uri": "file:///test/example.flac", "entry_id": "e",
        "track_id": "t", "position": 42}
STATE = {"revision": 7, "items": [ITEM]}
ENTRY = Entry(7, 42, "e", "t")


class Data(unittest.IsolatedAsyncioTestCase):
    def test_match(self):
        self.assertEqual(match(STATE, SONG), ENTRY)
        self.assertIsNone(match(STATE, {**SONG, "file": "wrong"}))
        self.assertIsNone(match({**STATE, "revision": -1}, SONG))
        self.assertIsNone(endpoint({"id": "p", "core_url": "file:///tmp"}))
        self.assertEqual(endpoint(CONFIG), "http://core.invalid/api/v1/players/p/queue")

    @patch("resoneth_display.source.build_opener")
    def test_global(self, build):
        request = build.return_value.open
        read = request.return_value.__enter__.return_value.read
        row = dict(position=42, id="t", entry_id="e", artist="A")
        data = dict(revision=7, total=500, items=[row])
        read.return_value = json.dumps(data)
        self.assertEqual(lookup(endpoint(CONFIG), ENTRY), ("43/500", {"Artist": "A"}))
        request.assert_called_once_with(endpoint(CONFIG)+"?offset=42&limit=1", timeout=2)
        for wrong in (dict(revision=6), dict(total=11), dict(items=[]),
                      dict(items=[{**row, "entry_id": "other"}])):
            read.return_value = json.dumps({**data, **wrong})
            self.assertIsNone(lookup(endpoint(CONFIG), ENTRY))
        request.side_effect = TimeoutError()
        self.assertIsNone(lookup(endpoint(CONFIG), ENTRY))

    @patch("resoneth_display.source.lookup", return_value=("43/500", {"Title": "T"}))
    async def test_late_response(self, get):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory)/"state.json"
            p.write_text(json.dumps(STATE))
            q = Queue(CONFIG, p)
            self.assertEqual(q.enrich(SONG, 0), ("", SONG))
            await q.pending
            self.assertEqual(q.enrich({}, 1), ("", {}))
            q.enrich(SONG, 2)
            await q.pending
            self.assertEqual(q.enrich(SONG, 3), ("43/500", {**SONG, "Title": "T"}))
            q.enrich(SONG, 4)
            self.assertEqual(get.call_count, 2)
            p.unlink()
            self.assertEqual(q.enrich(SONG, 5), ("", SONG))

    async def test_playback(self):
        mpd = AsyncMock()
        status = {"state": "play", "songid": "15", "playlist": "8"}
        mpd.status.side_effect = [status, status, status, {"state": "pause"},
                                  {"state": "stop"}, MPDError(), status]
        mpd.call.side_effect = [["Id: 14"], ["Id: 15"], ["Id: 15"]]
        source = Playback(mpd)
        self.assertIsNone(await source.poll())
        for _ in range(2):
            self.assertEqual(await source.poll(), (status, {"Id": "15"}))
        for _ in range(3):
            self.assertEqual(await source.poll(), ({}, {}))
        self.assertEqual(await source.poll(), (status, {"Id": "15"}))
        self.assertEqual(mpd.call.await_count, 3)
        for call in mpd.call.await_args_list:
            self.assertEqual(call.args, ("currentsong",))

    @patch("asyncio.open_unix_connection")
    async def test_mpd_wire_format(self, connect):
        from resoneth_player.mpd import MPD
        writer = Mock(drain=AsyncMock())
        def stream(reply):
            reader = asyncio.StreamReader()
            reader.feed_data(("OK MPD 0.25.0\n" + reply + "OK\n").encode())
            reader.feed_eof()
            return reader, writer
        connect.side_effect = [
            stream("state: play\nsongid: 5\nplaylistlength: 11\naudio: 44100:16:2\n"),
            stream("Id: 5\nTitle: Měsíc\n"),
        ]
        status, song = await Playback(MPD()).poll()
        rows = playing(status, song, "", 0, "00:00").rows
        self.assertEqual(rows[2].strip(), b"Mesic")
        self.assertFalse(rows[0].strip())
        self.assertEqual([call.args[0] for call in writer.write.call_args_list],
                         [b"status\n", b"currentsong\n"])
