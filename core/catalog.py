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

def install_editions(c):
    # Additive v6 extension. Preserve folder strings and existing release UUIDs.
    c.execute("""CREATE TABLE IF NOT EXISTS edition_keys(
        release_id TEXT PRIMARY KEY REFERENCES releases(id) ON DELETE CASCADE,
        edition TEXT NOT NULL, joined INTEGER NOT NULL DEFAULT 0)""")
    c.execute("CREATE INDEX IF NOT EXISTS release_folder ON releases(album_id,folder)")
    rows=c.execute("""SELECT x.release_id,x.edition,count(*) n FROM catalog x
        LEFT JOIN edition_keys e USING(release_id) WHERE e.release_id IS NULL
        GROUP BY x.release_id,x.edition ORDER BY n DESC,coalesce(x.edition,'')""").fetchall()
    c.executemany("INSERT OR IGNORE INTO edition_keys VALUES(?,?,0)",((r,key(v or '')) for r,v,_ in rows))


def index_track(c, t):
    raw = t.get('raw_tags')
    tags = raw or {}
    folder = PurePosixPath(t['path']).parent
    edition_folder, inferred = disc_folder(folder)
    if not inferred or disc_agrees(t,inferred):
        folder=edition_folder
    if t.get('scanning') or t.get('release_id'):
        # Never strand an annotated edition when folder inference changes.
        previous=c.execute("""SELECT r.folder,a.artist,a.title FROM catalog x JOIN releases r ON r.id=x.release_id
            JOIN albums a ON a.id=r.album_id WHERE x.track_id=? AND (
              EXISTS(SELECT 1 FROM suppressed_fields WHERE entity IN (r.id,a.id)) OR
              EXISTS(SELECT 1 FROM articles WHERE entity IN (r.id,a.id)) OR
              EXISTS(SELECT 1 FROM selected_facts WHERE entity IN (r.id,a.id)) OR
              EXISTS(SELECT 1 FROM external_links WHERE entity IN (r.id,a.id)) OR
              EXISTS(SELECT 1 FROM choices WHERE release_id=r.id) OR
              EXISTS(SELECT 1 FROM illustrations WHERE release_id=r.id) OR
              EXISTS(SELECT 1 FROM settings WHERE key IN ('cover:'||r.id,'info-image:release:'||r.id)))""",(t['id'],)).fetchone()
        if previous:
            if not t.get('moved'):
                folder=previous[0]
            if t.get('scanning') and (t['album_artist'],t['album'])!=(previous[1],previous[2]):
                # An annotated album must remain addressable until explicitly retagged.
                t.update(album_artist=previous[1],album=previous[2])
                c.execute("UPDATE tracks SET album_artist=?,album=? WHERE id=?",(previous[1],previous[2],t['id']))
    artist = t['album_artist'].strip()
    compilation = key(tags.get('compilation','')) in ('1','true','yes') or key(artist) in ('various','various artists','va')
    if compilation and not tags.get('albumartist') and raw is not None:
        artist = 'Various Artists'
    title = t['album'].strip()
    album = identity('album', key(artist), key(title), str(folder) if not artist or not title else '')
    mapping=c.execute("SELECT value FROM settings WHERE key=?",('album-key:'+album,)).fetchone()
    if mapping:
        album=mapping[0]
    edition=key(tags.get('edition') or '')
    # v1 migration and fixtures may project rows before the v6 extension exists.
    keyed=t.get('scanning') or t.get('release_id')
    found=None
    if keyed:
        prior=c.execute("""SELECT r.id,e.joined,e.edition,r.folder FROM catalog x JOIN releases r ON r.id=x.release_id
            JOIN edition_keys e ON e.release_id=r.id WHERE x.track_id=? AND r.album_id=?""",(t['id'],album)).fetchone()
        if prior and (prior[1] or (prior[2]==edition and prior[3]==str(folder))):
            found=prior
        else:
            found=c.execute("""SELECT r.id FROM releases r JOIN edition_keys e ON r.id=e.release_id
                WHERE r.album_id=? AND r.folder=? AND e.edition=? ORDER BY e.joined DESC,r.id LIMIT 1""",
                (album,str(folder),edition)).fetchone()
            # A retag must never silently absorb an annotated release into a sibling.
            if prior and previous and found and prior[0]!=found[0] and found[0] in t.get('original_releases',()):
                found=prior
    else:
        found=c.execute('SELECT id FROM releases WHERE album_id=? AND folder=?',(album,str(folder))).fetchone()
    release = found[0] if found else (identity('release',album,str(folder),edition) if edition else identity('release',album,str(folder)))
    if not found and c.execute('SELECT 1 FROM releases WHERE id=?',(release,)).fetchone():
        # A previous edition moved and its old folder was subsequently reused.
        release=str(uuid.uuid4())
    soundtrack = bool(re.search(r'\b(ost|soundtrack)\b', title+' '+t['genre'], re.I))
    c.execute("INSERT OR IGNORE INTO albums VALUES(?,?,?)",(album,title,artist))
    c.execute("INSERT OR IGNORE INTO releases VALUES(?,?,?)",(release,album,str(folder)))
    if keyed:
        c.execute("INSERT OR IGNORE INTO edition_keys VALUES(?,?,0)",(release,edition))
    issues = [name for name in ('title','artist','album','genre') if not (raw if raw is not None else t).get(name,'').strip()]
    if not t['track'] or (raw is not None and not tags.get('tracknumber')):
        issues.append('track')
    if (t.get('duration') or 0)<=0:
        issues.append('duration')
    for field in ('dr','album_dr'):
        if t.get(field) and not re.fullmatch(r'(?:DR\s*)?\d{1,2}(?:[.,]\d+)?', t[field].strip(),re.I):
            issues.append(field)
    c.execute("""INSERT INTO catalog VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(track_id) DO UPDATE SET
        release_id=excluded.release_id,raw_tags=excluded.raw_tags,issues=excluded.issues,
        year=excluded.year,edition=excluded.edition,compilation=excluded.compilation,soundtrack=excluded.soundtrack""",
        (t['id'],release,extra_tags(tags),','.join(issues),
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
    if version == 7:
        return
    if version in (1,2,3,4,5,6):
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
    from .ingest_schema import V7
    if version == 6:
        c.executescript('BEGIN IMMEDIATE;\n'+V7)
        c.execute('PRAGMA user_version=7')
        validate(c)
        return
    # executescript implicitly commits any open transaction. Start the entire upgrade here.
    c.executescript('BEGIN IMMEDIATE;\n'+(schema if version==0 else '')+(V2 if version<2 else '')+(V3 if version<3 else '')+(V4 if version<4 else '')+(V5 if version<5 else '')+V6+V7)
    if version<2:
        for row in c.execute('SELECT * FROM tracks'):
            index_track(c,dict(row))
    elif version==2:
        for alias,main,sub in c.execute('SELECT alias,main,sub FROM genre_map').fetchall():
            if sub or key(main)!=alias:
                c.execute('UPDATE genre_map SET assigned=1 WHERE alias=?',(alias,))
                c.executemany('INSERT OR IGNORE INTO genre_tree VALUES(?,?)',[(main,''),(main,sub)])
    # Resolve the current projection once, before retiring v5 source snapshots.
    for row in c.execute('SELECT t.*,x.raw_tags,x.year FROM tracks t JOIN catalog x ON x.track_id=t.id').fetchall():
        t=dict(row)
        tags=json.loads(t['raw_tags'] or '{}') or {}
        for field,value in c.execute('SELECT field,value FROM edits WHERE track_id=?',(t['id'],)):
            if field in CREDITS:
                tags[field]=json.loads(value)
            tags.pop('musicbrainz_'+field.replace('_','')+'id',None)
        c.execute('UPDATE catalog SET raw_tags=? WHERE track_id=?',(extra_tags(tags),t['id']))
        roles(c,t,tags)
    c.execute('ALTER TABLE sources DROP COLUMN original')
    c.execute('ALTER TABLE edits DROP COLUMN value')
    consolidate(c)
    c.execute('PRAGMA user_version=7')
    validate(c)


V6 = """
CREATE TABLE IF NOT EXISTS selected_facts(
 kind TEXT NOT NULL, entity TEXT NOT NULL, provider TEXT NOT NULL,
 external_id TEXT NOT NULL, field TEXT NOT NULL, value TEXT NOT NULL,
 updated REAL NOT NULL, PRIMARY KEY(kind,entity,provider,field));
CREATE TABLE contributors(id TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE contributor_links(mbid TEXT PRIMARY KEY,person TEXT UNIQUE REFERENCES contributors(id));
CREATE TABLE aliases(person TEXT REFERENCES contributors(id), name TEXT NOT NULL, PRIMARY KEY(person,name));
CREATE TABLE roles(track_id TEXT REFERENCES tracks(id), role TEXT NOT NULL,
 person TEXT REFERENCES contributors(id), position INTEGER NOT NULL, PRIMARY KEY(track_id,role,position));
CREATE INDEX role_people ON roles(person,role,track_id);
CREATE TABLE media_info(track_id TEXT PRIMARY KEY REFERENCES tracks(id), discs INTEGER, embedded INTEGER);
CREATE TABLE duplicate_reviews(digest TEXT PRIMARY KEY, membership TEXT NOT NULL, updated REAL NOT NULL);
CREATE INDEX article_entity ON articles(entity);
CREATE INDEX linked_entity ON external_links(entity);
CREATE INDEX track_identity ON identities(artist_id);
CREATE INDEX album_identity ON identities(album_id);
CREATE INDEX release_identity ON identities(release_id);
"""
CREDITS = ('composer','lyricist','conductor','orchestra','soloist','producer')


def extra_tags(tags):
    # Only supplemental fields have storage here. Core values live in tracks/catalog.
    shared={'artist','album','albumartist','genre','title','tracknumber','discnumber',
            'date','edition','DYNAMIC RANGE','ALBUM DYNAMIC RANGE','disctotal','totaldiscs'}
    return json.dumps({k:v for k,v in tags.items() if k not in shared and v},ensure_ascii=False)


def roles(c,t,tags):
    c.execute('DELETE FROM roles WHERE track_id=?',(t['id'],))
    for role in ('artist','album_artist',*CREDITS):
        label=t.get(role) if role in ('artist','album_artist') else tags.get(role)
        for pos,person in enumerate((label or '').split(';')):
            person=person.strip()
            if not person:
                continue
            name=key(person)
            known=c.execute('SELECT artist_id FROM artist_names WHERE name=?',(name,)).fetchone()
            reserved=c.execute("SELECT value FROM settings WHERE key=?",('artist-key:'+name,)).fetchone()
            ident=known[0] if known else reserved[0] if reserved else identity('artist',name)
            external=(tags.get('musicbrainz_'+role.replace('_','')+'id') or '').split(';')
            mbid=external[pos].strip().lower() if pos<len(external) else ''
            if re.fullmatch(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}',mbid):
                target=c.execute('SELECT person FROM contributor_links WHERE mbid=?',(mbid,)).fetchone()
                if target:
                    ident=target[0]
                elif c.execute("SELECT 1 FROM contributor_links WHERE person=? UNION ALL SELECT 1 FROM external_links WHERE kind='artist' AND provider='MusicBrainz' AND entity=? AND external_id<>? AND state IN ('manual','automatic')",(ident,ident,mbid)).fetchone():
                    ident=identity('artist-mbid',mbid)
            else:
                mbid=''
            c.execute('INSERT OR IGNORE INTO artist_names VALUES(?,?)',(name,ident))
            c.execute('INSERT INTO contributors VALUES(?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name WHERE name<>excluded.name',(ident,person))
            if mbid:
                c.execute('INSERT OR IGNORE INTO contributor_links VALUES(?,?)',(mbid,ident))
            c.execute('INSERT OR IGNORE INTO aliases VALUES(?,?)',(ident,person))
            c.execute('INSERT INTO roles VALUES(?,?,?,?)',(t['id'],role,ident,pos))


DISC_MARK = re.compile(r'(?<!\w)[(\[]?\s*(?:cd|disc|disk)\s*[-_. ]?(\d{1,3})(?:\s*(?:of|/)\s*\d+)?\s*[)\]]?(?!\w)',re.I)


def disc_agrees(track, inferred):
    """Conflicting tags take precedence over a guess based on a directory name."""
    return ((not track.get('disc') or track['disc']==inferred)
            and (not track.get('discs') or inferred<=track['discs'])
            and all(int(m[1])==inferred for m in DISC_MARK.finditer(track.get('album') or '')))


def disc_folder(folder):
    match=DISC_MARK.search(folder.name)
    if not match or not int(match[1]) or DISC_MARK.search(folder.name,match.end()):
        return folder,0
    rest=' '.join(DISC_MARK.sub(' ',folder.name).strip(' -_.').split())
    # Keep year, mastering and format in the edition key.
    return (folder.parent/rest if rest else folder.parent),int(match[1])


def consolidate(c):
    """Collapse overlapping fields once using v5 display precedence, scoped by language."""
    taken=set()
    for rowid,kind,entity,language,payload in c.execute("""SELECT rowid,kind,entity,language,data
            FROM articles WHERE source!='pending'
            ORDER BY source='manual' DESC,source='selected' DESC,updated DESC,rowid DESC""").fetchall():
        data=json.loads(payload)
        if not isinstance(data,dict):
            raise ValueError('Invalid article')
        before=len(data)
        for field in list(data):
            if field in ('mbid','matched','wiki'):
                continue
            field_id=(kind,entity,language,field)
            if field_id in taken:
                del data[field]
            elif data[field]:
                taken.add(field_id)
        if len(data)!=before:
            c.execute('UPDATE articles SET data=? WHERE rowid=?',(json.dumps(data),rowid))
    for rowid,kind,entity,field in c.execute("""SELECT rowid,kind,entity,field FROM selected_facts
            ORDER BY updated DESC,rowid DESC""").fetchall():
        field_id=(kind,entity,'und',field)
        if field_id in taken:
            c.execute('DELETE FROM selected_facts WHERE rowid=?',(rowid,))
        taken.add(field_id)
