"""Read-only local playback with optional, revision-checked Core metadata."""
import asyncio
from dataclasses import dataclass
from http.client import HTTPException
import json
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler

from resoneth_player.mpd import fields, MPDError

STATE = Path("/var/lib/resoneth-player")


def read_object(path):
    try:
        data = json.loads(path.read_bytes())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, RecursionError):
        return {}


@dataclass(frozen=True)
class Entry:
    revision: int
    position: int
    entry_id: str
    track_id: str


def match(state, song):
    revision = state.get("revision")
    items = state.get("items")
    if type(revision) is not int or revision < 0 or not isinstance(items, list):
        return None
    for item in items:
        if not isinstance(item, dict) or not song.get("Id") or item.get("mpd_id") != song["Id"]:
            continue
        uri = item.get("uri")
        pos = item.get("position")
        if (isinstance(uri, str) and uri.startswith("file://") and
                song.get("file") in (uri, uri[7:]) and type(pos) is int and 0 <= pos < 100000
                and all(isinstance(item.get(k), str) and item[k] for k in ("entry_id", "track_id"))):
            return Entry(revision, pos, item["entry_id"], item["track_id"])
    return None


class LocalOnly(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def lookup(url, entry):
    try:
        opener = build_opener(ProxyHandler({}), LocalOnly())
        with opener.open(f"{url}?offset={entry.position}&limit=1", timeout=2) as res:
            data = json.loads(res.read(131073))
        row = data["items"][0]
        total = data["total"]
        if (data["revision"] == entry.revision and row["position"] == entry.position
                and row["entry_id"] == entry.entry_id and row["id"] == entry.track_id
                and type(total) is int and entry.position < total <= 100000):
            tags = {k: row[k.lower()] for k in ("Title", "Album", "Artist")
                    if isinstance(row.get(k.lower()), str) and row[k.lower()]}
            return f"{entry.position + 1}/{total}", tags
    except (OSError, HTTPException, ValueError, KeyError, TypeError, IndexError, RecursionError):
        pass
    return None


def endpoint(config):
    base, key = config.get("core_url"), config.get("id")
    if not isinstance(base, str) or not isinstance(key, str) or not key:
        return None
    try:
        parts = urlsplit(base)
        if (parts.scheme in ("http", "https") and parts.hostname and parts.username is None
                and not parts.query and not parts.fragment and key not in (".", "..")):
            return base.rstrip("/") + "/api/v1/players/" + quote(key, safe="") + "/queue"
    except ValueError:
        pass
    return None


class Queue:
    """One outstanding request at most. A late reply cannot label another song."""
    def __init__(self, config, path=STATE / "state.json"):
        self.url = endpoint(config)
        self.path = path
        self.stamp = self.entry = self.pending = self.result = None
        self.state = {}
        self.retry = 0

    def enrich(self, song, now):
        if not self.url:
            return "", song
        try:
            stat = self.path.stat()
            stamp = (stat.st_ino, stat.st_mtime_ns)
        except OSError:
            stamp = None
        if stamp != self.stamp:
            self.state = read_object(self.path) if stamp else {}
            self.stamp = stamp
        entry = match(self.state, song)
        if entry != self.entry:
            self.entry, self.result, self.retry = entry, None, 0
        if self.pending and self.pending.done():
            value = self.pending.result()
            self.pending = None
            if self.requested == entry:
                self.result = value
                self.retry = now + 15
        if entry and not self.pending and not self.result and now >= self.retry:
            self.requested = entry
            self.pending = asyncio.create_task(asyncio.to_thread(lookup, self.url, entry))
        if self.result:
            counter, tags = self.result
            return counter, {**song, **tags}
        return "", song


class Playback:
    def __init__(self, mpd):
        self.mpd = mpd
        self.song = {}
        self.key = None

    async def poll(self):
        try:
            status = await self.mpd.status()
            if status.get("state") == "play":
                key = status.get("songid"), status.get("playlist")
                if key != self.key:
                    song = fields(await self.mpd.call("currentsong"))
                    if not key[0] or song.get("Id") != key[0]:
                        return None  # crossed a track boundary, retry next tick
                    self.song, self.key = song, key
                return status, self.song
        except (MPDError, ValueError):
            pass
        self.key = None
        return {}, {}
