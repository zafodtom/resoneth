"""SQLite is owned by Core; all transactions are short except initial migration."""
from .catalog import migrate, initial
import contextlib
import json
import sqlite3
import time
import uuid
import unicodedata
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS tracks (
 id TEXT PRIMARY KEY, path TEXT UNIQUE NOT NULL, title TEXT NOT NULL,
 artist TEXT NOT NULL, album TEXT NOT NULL, album_artist TEXT NOT NULL,
 genre TEXT NOT NULL, disc INTEGER NOT NULL, track INTEGER NOT NULL,
 duration REAL, sample_rate INTEGER, bits INTEGER, channels INTEGER,
 codec TEXT NOT NULL, dr TEXT, album_dr TEXT, artwork TEXT,
 mtime_ns INTEGER NOT NULL, size INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS tracks_album ON tracks(album_artist,album,disc,track);
CREATE VIRTUAL TABLE IF NOT EXISTS tracks_fts USING fts5(title, artist, album, album_artist, genre, path,
 content='tracks', content_rowid='rowid', tokenize='unicode61 remove_diacritics 2');
CREATE TRIGGER IF NOT EXISTS tracks_ai AFTER INSERT ON tracks BEGIN
 INSERT INTO tracks_fts(rowid,title,artist,album,album_artist,genre,path)
 VALUES(new.rowid,new.title,new.artist,new.album,new.album_artist,new.genre,new.path);
END;
CREATE TRIGGER IF NOT EXISTS tracks_ad AFTER DELETE ON tracks BEGIN
 INSERT INTO tracks_fts(tracks_fts,rowid,title,artist,album,album_artist,genre,path)
 VALUES('delete',old.rowid,old.title,old.artist,old.album,old.album_artist,old.genre,old.path);
END;
CREATE TRIGGER IF NOT EXISTS tracks_au AFTER UPDATE ON tracks BEGIN
 INSERT INTO tracks_fts(tracks_fts,rowid,title,artist,album,album_artist,genre,path)
 VALUES('delete',old.rowid,old.title,old.artist,old.album,old.album_artist,old.genre,old.path);
 INSERT INTO tracks_fts(rowid,title,artist,album,album_artist,genre,path)
 VALUES(new.rowid,new.title,new.artist,new.album,new.album_artist,new.genre,new.path);
END;
CREATE TABLE IF NOT EXISTS devices (
 id TEXT PRIMARY KEY, slug TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
 token_hash TEXT NOT NULL, created REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS queues (
 device_id TEXT PRIMARY KEY REFERENCES devices(id) ON DELETE CASCADE,
 revision INTEGER NOT NULL DEFAULT 0, cursor INTEGER NOT NULL DEFAULT 0,
 mode TEXT NOT NULL DEFAULT 'sequential', context TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS queue_entries (
 id TEXT PRIMARY KEY, device_id TEXT NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
 position INTEGER NOT NULL, track_id TEXT NOT NULL REFERENCES tracks(id),
 UNIQUE(device_id,position)
);
CREATE TABLE IF NOT EXISTS history (
 id TEXT PRIMARY KEY, device_id TEXT NOT NULL REFERENCES devices(id),
 track_id TEXT NOT NULL REFERENCES tracks(id), entry_id TEXT NOT NULL,
 revision INTEGER NOT NULL, started REAL NOT NULL, ended REAL NOT NULL,
 elapsed REAL NOT NULL, duration REAL, reason TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS history_recent ON history(ended DESC);
CREATE TABLE IF NOT EXISTS preferences (
 track_id TEXT PRIMARY KEY REFERENCES tracks(id), value INTEGER NOT NULL CHECK(value IN(-1,1))
);
CREATE TABLE IF NOT EXISTS jobs (
 id TEXT PRIMARY KEY, state TEXT NOT NULL, scanned INTEGER NOT NULL DEFAULT 0,
 changed INTEGER NOT NULL DEFAULT 0, errors INTEGER NOT NULL DEFAULT 0,
 message TEXT NOT NULL DEFAULT '', started REAL NOT NULL, ended REAL
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS analytics (
 id TEXT PRIMARY KEY, timestamp REAL NOT NULL, client_id TEXT NOT NULL,
 session_id TEXT NOT NULL, player_id TEXT, action TEXT NOT NULL,
 screen TEXT NOT NULL, ui_version TEXT NOT NULL
);
"""

def sort_text(value):
    text=(value or "").casefold()
    if text.isascii():
        return text
    return "".join(ch for ch in unicodedata.normalize("NFD",text) if not unicodedata.combining(ch))


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect(create=True) as c:
            c.execute("PRAGMA journal_mode=WAL")
            version = c.execute("PRAGMA user_version").fetchone()[0]
            if version > 8:
                raise RuntimeError("Database is newer than this Core")
            migrate(c, self.path, SCHEMA, version)
            from .catalog import install_editions
            if version<8:
                install_editions(c)
            c.execute("CREATE INDEX IF NOT EXISTS playlist_track ON playlist_items(track_id)")
            c.execute("CREATE INDEX IF NOT EXISTS queue_track ON queue_entries(track_id)")
            from .overview import install

            c.execute("""CREATE TABLE IF NOT EXISTS suppressed_fields(
                kind TEXT,entity TEXT,language TEXT,field TEXT,PRIMARY KEY(kind,entity,language,field))""")
            c.execute("""CREATE TABLE IF NOT EXISTS contributor_links(
                mbid TEXT PRIMARY KEY,person TEXT UNIQUE REFERENCES contributors(id))""")
            c.execute("CREATE INDEX IF NOT EXISTS contributor_name ON contributors(name)")
            c.execute("CREATE INDEX IF NOT EXISTS selected_entity ON selected_facts(entity)")
            if version<8:
                from .albums import upgrade
                upgrade(c)
            install(c)
            c.execute("DELETE FROM articles WHERE source='pending'")
            c.execute("UPDATE jobs SET state='interrupted',ended=? WHERE state IN ('running','cancelling')", (time.time(),))

    @contextlib.contextmanager
    def connect(self, create=False):
        uri = self.path.absolute().as_uri() + ('?mode=rwc' if create else '?mode=rw')
        c = sqlite3.connect(uri, uri=True, timeout=5)
        c.create_function("initial",1,initial,deterministic=True)
        c.create_function("sort_text",1,sort_text,deterministic=True)
        c.create_function("title_key",1,lambda text: sort_text(text).strip(),deterministic=True)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        try:
            with c:
                yield c
        finally:
            c.close()

    def all(self, sql, args=()):
        with self.connect() as c:
            return [dict(row) for row in c.execute(sql,args)]

    def one(self, sql, args=()):
        rows = self.all(sql,args)
        return rows[0] if rows else None

    def execute(self, sql, args=()):
        with self.connect() as c:
            return c.execute(sql,args).rowcount

    def device(self, key):
        return self.one("SELECT id,slug,name,created FROM devices WHERE id=? OR slug=?", (key,key))

    def queue(self, device_id, offset=0, limit=100):
        with self.connect() as c:
            c.execute("BEGIN")
            q = dict(c.execute("SELECT * FROM queues WHERE device_id=?", (device_id,)).fetchone())
            q["total"] = c.execute("SELECT count(*) FROM queue_entries WHERE device_id=?", (device_id,)).fetchone()[0]
            # None selects the cursor within the same read transaction as the queue metadata.
            if offset is None:
                offset=q["cursor"]
            q["items"] = [dict(r) for r in c.execute("""
                SELECT e.id AS entry_id,e.position,t.*,EXISTS(SELECT 1 FROM unavailable WHERE track_id=t.id) AS unavailable FROM queue_entries e
                JOIN tracks t ON e.track_id=t.id WHERE e.device_id=? AND e.position>=?
                ORDER BY e.position LIMIT ?""",(device_id,offset,limit))]
            from .dr import apply_catalog_display
            apply_catalog_display(c,q["items"])
            q["context"] = json.loads(q["context"])
            return q

    def revise_queue(self, device_id, revision, items, cursor=0, mode="sequential", context=None, *, transfer_key=None):
        """Items are (stable queue entry UUID, track UUID). Revision CAS."""
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            row = c.execute("SELECT revision FROM queues WHERE device_id=?", (device_id,)).fetchone()
            if row[0] != revision:
                raise ValueError("Queue revision changed")
            c.execute("DELETE FROM queue_entries WHERE device_id=?", (device_id,))
            c.executemany("INSERT INTO queue_entries(id,device_id,position,track_id) VALUES(?,?,?,?)",
                          ((e,device_id,i,t) for i,(e,t) in enumerate(items)))
            c.execute("UPDATE queues SET revision=revision+1,cursor=?,mode=?,context=? WHERE device_id=?",
                      (cursor,mode,json.dumps(context or {}),device_id))
            if transfer_key is not None:
                if c.execute("DELETE FROM settings WHERE key=?", (transfer_key,)).rowcount != 1:
                    raise ValueError("Missing transfer reservation")
        return revision+1

    def revise_cursor(self, device_id, revision, cursor, context):
        """Advance the synchronization revision without rewriting queue entries."""
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            result = c.execute(
                "UPDATE queues SET revision=revision+1,cursor=?,context=? WHERE device_id=? AND revision=?",
                (cursor,json.dumps(context),device_id,revision))
            if result.rowcount != 1:
                raise ValueError("Queue revision changed")
        return revision+1

    def set_cursor(self, device_id, revision, entry_id):
        self.execute("""UPDATE queues SET cursor=(SELECT position FROM queue_entries WHERE device_id=? AND id=?)
          WHERE device_id=? AND revision=? AND EXISTS
          (SELECT 1 FROM queue_entries WHERE device_id=? AND id=?)""",
          (device_id,entry_id,device_id,revision,device_id,entry_id))

    def observe_cursor(self, device_id, revision, entry_id, active):
        """Apply verified playback, including local Play after explicit Stop."""
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            q = c.execute("SELECT revision,cursor,context FROM queues WHERE device_id=?", (device_id,)).fetchone()
            if q is None or q["revision"] != revision:
                return
            context = json.loads(q["context"])
            if context.get("stopped_reset") and not active:
                return
            row = c.execute("SELECT position FROM queue_entries WHERE device_id=? AND id=?",
                            (device_id, entry_id)).fetchone()
            if row is None:
                return
            if row["position"] == q["cursor"] and not context.get("stopped_reset"):
                return
            context.pop("stopped_reset", None)
            c.execute("UPDATE queues SET cursor=?,context=? WHERE device_id=? AND revision=?",
                      (row["position"], json.dumps(context), device_id, revision))

    def entries(self, device_id):
        return [(r["id"],r["track_id"]) for r in self.all(
            "SELECT id,track_id FROM queue_entries WHERE device_id=? ORDER BY position",(device_id,))]

    def record_event(self, device_id, event):
        # Ignore duplicate delivery; validate recorded track against local catalog.
        with self.connect() as c:
            c.execute("""INSERT OR IGNORE INTO history
             (id,device_id,track_id,entry_id,revision,started,ended,elapsed,duration,reason)
             SELECT ?,?,id,?,?,?,?,?,?,? FROM tracks WHERE id=?""",
             (event["id"],device_id,event["entry_id"],event["revision"],event["started"],
              event["ended"],event["elapsed"],event.get("duration"),event["reason"],event["track_id"]))

def uid():
    return str(uuid.uuid4())
