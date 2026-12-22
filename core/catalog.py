"""Derived catalog. Track UUIDs and the original v1 tables remain authoritative."""
import json
import re
import sqlite3
import unicodedata
import uuid
from pathlib import PurePosixPath

V2 = """
CREATE TABLE albums(id TEXT PRIMARY KEY, title TEXT NOT NULL, artist TEXT NOT NULL);
CREATE TABLE releases(id TEXT PRIMARY KEY, album_id TEXT NOT NULL REFERENCES albums(id),
 folder TEXT NOT NULL);
CREATE INDEX releases_album ON releases(album_id);
CREATE TABLE catalog(track_id TEXT PRIMARY KEY REFERENCES tracks(id),
 release_id TEXT NOT NULL REFERENCES releases(id), raw_tags TEXT, issues TEXT NOT NULL,
 year TEXT, edition TEXT, compilation INTEGER NOT NULL, soundtrack INTEGER NOT NULL);
CREATE INDEX catalog_release ON catalog(release_id);
CREATE TABLE unavailable(track_id TEXT PRIMARY KEY REFERENCES tracks(id), since REAL NOT NULL);
CREATE TABLE genre_map(alias TEXT PRIMARY KEY, main TEXT NOT NULL, sub TEXT NOT NULL);
CREATE TABLE track_genres(track_id TEXT NOT NULL REFERENCES tracks(id), alias TEXT NOT NULL,
 PRIMARY KEY(track_id,alias));
CREATE INDEX genre_tracks ON track_genres(alias);
CREATE TABLE playlists(id TEXT PRIMARY KEY, name TEXT UNIQUE NOT NULL, revision INTEGER NOT NULL DEFAULT 0);
CREATE TABLE playlist_items(id TEXT PRIMARY KEY, playlist_id TEXT NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
 track_id TEXT NOT NULL REFERENCES tracks(id), position INTEGER NOT NULL, UNIQUE(playlist_id,position));
CREATE INDEX history_track ON history(track_id,ended);
"""

V3 = """
ALTER TABLE jobs ADD COLUMN total INTEGER;
ALTER TABLE genre_map ADD COLUMN assigned INTEGER NOT NULL DEFAULT 0;
CREATE TABLE genre_tree(main TEXT NOT NULL, sub TEXT NOT NULL DEFAULT '', PRIMARY KEY(main,sub));
"""

V4 = """
CREATE TABLE sources(track_id TEXT PRIMARY KEY REFERENCES tracks(id), digest TEXT, original TEXT NOT NULL);
CREATE INDEX source_digest ON sources(digest);
CREATE TABLE edits(track_id TEXT REFERENCES tracks(id), field TEXT, value TEXT NOT NULL,
 updated REAL NOT NULL, PRIMARY KEY(track_id,field));
CREATE TABLE choices(album_id TEXT PRIMARY KEY, release_id TEXT NOT NULL);
CREATE TABLE illustrations(release_id TEXT PRIMARY KEY, track_id TEXT REFERENCES tracks(id));
CREATE TABLE articles(kind TEXT, entity TEXT, source TEXT, language TEXT, updated REAL,
 data TEXT NOT NULL, PRIMARY KEY(kind,entity,source,language));
CREATE TABLE identities(track_id TEXT PRIMARY KEY REFERENCES tracks(id), artist_id TEXT, album_id TEXT, release_id TEXT);
CREATE TABLE artist_names(name TEXT PRIMARY KEY, artist_id TEXT NOT NULL);
"""


V5 = """
CREATE TABLE external_links(
 kind TEXT NOT NULL, entity TEXT NOT NULL, provider TEXT NOT NULL,
 external_id TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('legacy','automatic','manual','rejected')),
 updated REAL NOT NULL, PRIMARY KEY(kind,entity,provider,external_id));
CREATE TABLE external_fields(
 kind TEXT NOT NULL, entity TEXT NOT NULL, provider TEXT NOT NULL,
 field TEXT NOT NULL, language TEXT NOT NULL DEFAULT 'und',
 state TEXT NOT NULL CHECK(state IN ('ready','missing','failed','pending','review')),
 value TEXT, updated REAL NOT NULL, expires REAL,
 PRIMARY KEY(kind,entity,provider,field,language));
CREATE TABLE external_jobs(
 id TEXT PRIMARY KEY, mode TEXT NOT NULL, state TEXT NOT NULL,
 scope TEXT NOT NULL, checkpoint TEXT NOT NULL DEFAULT '{}',
 updated REAL NOT NULL);
CREATE INDEX external_fields_due ON external_fields(state,expires);
INSERT OR IGNORE INTO external_links(kind,entity,provider,external_id,state,updated)
 SELECT kind,entity,'MusicBrainz',json_extract(data,'$.mbid'),'legacy',updated
 FROM articles WHERE source='MusicBrainz' AND json_valid(data)
 AND typeof(json_extract(data,'$.mbid'))='text'
 AND length(json_extract(data,'$.mbid'))=36;
"""

def initial(value):
    first = unicodedata.normalize("NFD", value.lstrip()[:1]).upper()[:1]
    return first if 'A' <= first <= 'Z' else '#'

def key(value):
    return ' '.join(unicodedata.normalize('NFC', value).casefold().split())

def identity(*parts):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, json.dumps(['resoneth', *parts])))

def index_track(c, t):
    raw = t.get('raw_tags')
    tags = raw or {}
    folder = PurePosixPath(t['path']).parent
    if re.fullmatch(r'(cd|disc|disk)[ _.-]*\d+', folder.name, re.I):
        folder = folder.parent
    artist = t['album_artist'].strip()
    compilation = key(tags.get('compilation','')) in ('1','true','yes') or key(artist) in ('various','various artists','va')
    if compilation and not tags.get('albumartist') and raw is not None:
        artist = 'Various Artists'
    title = t['album'].strip()
    album = identity('album', key(artist), key(title), str(folder) if not artist or not title else '')
    mapping=c.execute("SELECT value FROM settings WHERE key=?",('album-key:'+album,)).fetchone()
    if mapping:
        album=mapping[0]
    found=c.execute('SELECT id FROM releases WHERE album_id=? AND folder=?',(album,str(folder))).fetchone()
    release = found[0] if found else identity('release', album, str(folder))
    if not found and c.execute('SELECT 1 FROM releases WHERE id=?',(release,)).fetchone():
        # A previous edition moved and its old folder was subsequently reused.
        release=str(uuid.uuid4())
    soundtrack = bool(re.search(r'\b(ost|soundtrack)\b', title+' '+t['genre'], re.I))
    c.execute("INSERT OR IGNORE INTO albums VALUES(?,?,?)",(album,title,artist))
    c.execute("INSERT OR IGNORE INTO releases VALUES(?,?,?)",(release,album,str(folder)))
    issues = [name for name in ('title','artist','album','genre') if not (raw if raw is not None else t).get(name,'').strip()]
    if not t['track'] or (raw is not None and not tags.get('tracknumber')):
        issues.append('track')
    if not t.get('duration'):
        issues.append('duration')
    for field in ('dr','album_dr'):
        if t.get(field) and not re.fullmatch(r'(?:DR\s*)?\d{1,2}(?:[.,]\d+)?', t[field].strip(),re.I):
            issues.append(field)
    c.execute("""INSERT INTO catalog VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(track_id) DO UPDATE SET
        release_id=excluded.release_id,raw_tags=excluded.raw_tags,issues=excluded.issues,
        year=excluded.year,edition=excluded.edition,compilation=excluded.compilation,soundtrack=excluded.soundtrack""",
        (t['id'],release,json.dumps(raw,ensure_ascii=False) if raw is not None else None,','.join(issues),
         tags.get('date'),tags.get('edition'),compilation,soundtrack))
    c.execute('DELETE FROM track_genres WHERE track_id=?',(t['id'],))
    for genre in t['genre'].split(';'):
        alias = key(genre)
        if alias:
            c.execute('INSERT OR IGNORE INTO genre_map(alias,main,sub) VALUES(?,?,?)',(alias,genre.strip(),''))
            c.execute('INSERT OR IGNORE INTO track_genres VALUES(?,?)',(t['id'],alias))

def validate(c):
    if c.execute('PRAGMA quick_check').fetchone()[0]!='ok' or c.execute('PRAGMA foreign_key_check').fetchone():
        raise RuntimeError('SQLite consistency check failed')

def migrate(c, path, schema, version):
    if version == 5:
        return
    if version in (1,2,3,4):
        validate(c)
        # Unique, exclusive destination. SQLite backup includes committed WAL data.
        backup = path.with_name(path.name+f'.v{version}-'+uuid.uuid4().hex+'.sqlite')
        backup.touch(mode=0o600,exist_ok=False)
        dest = sqlite3.connect(backup)
        try:
            c.backup(dest)
            validate(dest)
        finally:
            dest.close()
    elif c.execute("SELECT 1 FROM sqlite_master WHERE type='table'").fetchone():
        raise RuntimeError('Unversioned nonempty database')
    # executescript implicitly commits any open transaction. Start the entire upgrade here.
    c.executescript('BEGIN IMMEDIATE;\n'+(schema if version==0 else '')+(V2 if version<2 else '')+(V3 if version<3 else '')+(V4 if version<4 else '')+V5)
    if version<2:
        for row in c.execute('SELECT * FROM tracks'):
            index_track(c,dict(row))
    elif version==2:
        for alias,main,sub in c.execute('SELECT alias,main,sub FROM genre_map').fetchall():
            if sub or key(main)!=alias:
                c.execute('UPDATE genre_map SET assigned=1 WHERE alias=?',(alias,))
                c.executemany('INSERT OR IGNORE INTO genre_tree VALUES(?,?)',[(main,''),(main,sub)])
    c.execute('PRAGMA user_version=5')
    validate(c)
