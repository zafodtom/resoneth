"""Physical album identity. No file reads and no title-based album lookup."""
from collections import defaultdict
import json
from pathlib import PurePosixPath
import uuid
from .catalog import DISC_MARK, disc_agrees, disc_folder, key, validate

TYPES = ('album', 'compilation', 'various', 'soundtrack')


def classify(tags, artist):
    if key(tags.get('albumartist') or artist) in ('various', 'various artists', 'va'):
        return 'various'
    if key(tags.get('releasetype') or tags.get('musicbrainz_albumtype') or tags.get('genre') or '') in ('soundtrack','ost'):
        return 'soundtrack'
    if key(tags.get('compilation') or '') in ('1','true','yes'):
        return 'compilation'
    return 'album'


def location(t):
    folder = PurePosixPath(t['path']).parent
    root, inferred = disc_folder(folder)
    disc = t.get('disc') or 0
    conflict = bool(inferred and not disc_agrees(t, inferred))
    if not inferred and DISC_MARK.search(folder.name):
        conflict=True
    if not inferred and not disc and (t.get('discs') or 0)>1:
        conflict = True
    if disc and t.get('discs') and disc>t['discs']:
        conflict = True
    return str(folder if conflict else root), disc or (0 if conflict else inferred or 1), conflict


def series(path):
    folder=PurePosixPath(path).parent
    if not disc_folder(folder)[1]:return ''
    return key(DISC_MARK.sub(' ',folder.name).strip(' -_.'))


def resolve(c,t,tags):
    root,disc,conflict = location(t)
    group=series(t["path"])
    prior=c.execute("""SELECT a.* FROM catalog x JOIN albums a ON a.id=x.album_id
        WHERE x.track_id=?""",(t['id'],)).fetchone()
    artist,title=t['album_artist'].strip(),t['album'].strip()
    kind=classify(tags,artist)
    if prior and not t.get('moved'):
        if prior['joined']:conflict=False
        found=prior
    else:
        matches=c.execute("SELECT * FROM albums WHERE folder=? AND series=? ORDER BY id LIMIT 2",(root,group)).fetchall()
        # A previous scan may still consider the old paths available until
        # reconciliation. New files alone cannot prove this is the same album.
        matches=[a for a in matches if a['id'] not in t.get('detached_albums',())]
        found=matches[0] if len(matches)==1 else None
        if matches and (not found or t.get('moved') and found['id'] in t.get('original_releases',())):
            conflict=True
            found=None
        if found and t.get('scanning') and c.execute("""SELECT 1 FROM catalog WHERE album_id=?
            AND NOT EXISTS(SELECT 1 FROM unavailable WHERE unavailable.track_id=catalog.track_id) LIMIT 1""",(found['id'],)).fetchone() is None:
            found=None
            conflict=True
    if not found:
        ident=str(uuid.uuid4())
        c.execute('INSERT INTO albums(id,title,artist,folder,kind,review,series) VALUES(?,?,?,?,?,?,?)',
                  (ident,title,artist,root,kind,conflict,group))
    else:
        ident=found['id']
        conflict |= bool(found['review'])
        if found['manual']:
            kind=found['kind']
        elif found['kind']!=kind:
            if kind=='album':
                kind=found['kind']
            elif found['kind']=='album':
                c.execute('UPDATE albums SET kind=? WHERE id=?',(kind,ident))
            else:
                conflict=True
                kind=found['kind']
        if conflict and not found['review']:
            c.execute('UPDATE albums SET review=1 WHERE id=?',(ident,))
    if t['disc']!=disc:
        t['disc']=disc
        c.execute('UPDATE tracks SET disc=? WHERE id=?',(disc,t['id']))
    return ident,kind,conflict


_SCHEMA = (
    """CREATE TABLE albums(id TEXT PRIMARY KEY,title TEXT NOT NULL,artist TEXT NOT NULL,
       folder TEXT NOT NULL,kind TEXT NOT NULL DEFAULT 'album' CHECK(kind IN ('album','compilation','various','soundtrack')),
       manual INTEGER NOT NULL DEFAULT 0, review INTEGER NOT NULL DEFAULT 0, joined INTEGER NOT NULL DEFAULT 0,series TEXT NOT NULL DEFAULT '')""",
    "CREATE INDEX album_folder ON albums(folder,series)",
    """CREATE TABLE catalog(track_id TEXT PRIMARY KEY REFERENCES tracks(id),
       album_id TEXT NOT NULL REFERENCES albums(id),raw_tags TEXT,issues TEXT NOT NULL,
       year TEXT,edition TEXT,compilation INTEGER NOT NULL,soundtrack INTEGER NOT NULL,
       release_id TEXT GENERATED ALWAYS AS (album_id) VIRTUAL)""",
    "CREATE INDEX catalog_album ON catalog(album_id)",
    "CREATE INDEX catalog_compat ON catalog(release_id)",
    """CREATE TABLE identities(track_id TEXT PRIMARY KEY REFERENCES tracks(id),artist_id TEXT,
       album_id TEXT REFERENCES albums(id),release_id TEXT GENERATED ALWAYS AS (album_id) VIRTUAL)""",
    "CREATE INDEX artist_tracks ON identities(artist_id)",
    "CREATE INDEX album_tracks ON identities(album_id)",
    """CREATE TABLE album_migration(old_album TEXT,old_release TEXT,album_id TEXT,
       preferred INTEGER,PRIMARY KEY(old_album,old_release,album_id))""",
    "CREATE INDEX old_album_lookup ON album_migration(old_release)",
    "CREATE TABLE migration_counts(name TEXT PRIMARY KEY,before_n INTEGER,after_n INTEGER)",
    "CREATE TABLE credit_names(folded TEXT,person TEXT,PRIMARY KEY(folded,person))",
    "INSERT OR IGNORE INTO credit_names SELECT sort_text(name),person FROM aliases",
    """CREATE TRIGGER credit_alias_insert AFTER INSERT ON aliases BEGIN
       INSERT OR IGNORE INTO credit_names VALUES(sort_text(new.name),new.person); END""",
    """CREATE TRIGGER credit_alias_remove AFTER DELETE ON aliases BEGIN
       DELETE FROM credit_names WHERE folded=sort_text(old.name) AND person=old.person
       AND NOT EXISTS(SELECT 1 FROM aliases WHERE person=old.person AND sort_text(name)=sort_text(old.name)); END""",
    "CREATE TABLE track_order(id TEXT PRIMARY KEY,title TEXT,codec TEXT)",
    "CREATE INDEX tracks_by_title ON track_order(title,id)",
    "CREATE INDEX tracks_codec_title ON track_order(codec,title,id)",
    "INSERT INTO track_order SELECT id,sort_text(title),codec FROM tracks",
    """CREATE TRIGGER order_insert AFTER INSERT ON tracks BEGIN
       INSERT INTO track_order VALUES(new.id,sort_text(new.title),new.codec); END""",
    """CREATE TRIGGER order_update AFTER UPDATE OF title,codec ON tracks
       WHEN old.title<>new.title OR old.codec<>new.codec BEGIN
       UPDATE track_order SET title=sort_text(new.title),codec=new.codec WHERE id=new.id; END""",
    """CREATE TRIGGER order_delete AFTER DELETE ON tracks BEGIN
       DELETE FROM track_order WHERE id=old.id; END""",
    """CREATE TABLE credit_bindings(track_id TEXT REFERENCES tracks(id),role TEXT,position INTEGER,
       name TEXT, person TEXT REFERENCES contributors(id),PRIMARY KEY(track_id,role,position))""",
)


def _metadata(c):
    # Provider 'album' (work) and 'release' (specific pressing) remain distinct
    # external namespaces. Both now point to the very same physical album ID.
    for table in ('articles','external_links','external_fields','selected_facts','suppressed_fields'):
        cols=[r[1] for r in c.execute('PRAGMA table_info('+table+')')]
        projection=','.join('m.album_id' if k=='entity' else 's.'+k for k in cols)
        c.execute(f"""INSERT INTO {table} SELECT DISTINCT {projection} FROM {table} s JOIN album_migration m
            ON s.entity=m.old_album WHERE s.kind='album' AND s.entity<>m.album_id""")
        c.execute(f"""DELETE FROM {table} WHERE kind='album' AND entity IN
            (SELECT old_album FROM album_migration EXCEPT SELECT album_id FROM album_migration)""")
    # When a historical collection splits, retain annotations on each physical
    # album, including the provider's pressing-specific facts.
    for old,new in c.execute('SELECT DISTINCT old_release,album_id FROM album_migration WHERE old_release<>album_id').fetchall():
        for table in ('articles','external_links','external_fields','selected_facts','suppressed_fields'):
            cols=[r[1] for r in c.execute('PRAGMA table_info('+table+')')]
            select=','.join('?' if col=='entity' else col for col in cols)
            c.execute(f"INSERT INTO {table} SELECT {select} FROM {table} WHERE kind='release' AND entity=?",(new,old))
        for prefix in ('info-image:release:','provenance:release:','cover:','import-cover:','info-review:'):
            anchor=prefix+old
            for k,v in c.execute("SELECT key,value FROM settings WHERE key=? OR substr(key,1,?)=?",(anchor,len(anchor)+1,anchor+':')).fetchall():
                c.execute('INSERT INTO settings VALUES(?,?)',(prefix+new+k[len(anchor):],v))
        c.execute('''UPDATE illustrations SET release_id=? WHERE release_id=? AND track_id IN
                     (SELECT track_id FROM catalog WHERE album_id=?)''',(new,old,new))
    for k,v in c.execute("""SELECT key,value FROM settings WHERE key LIKE '%:album:%'""").fetchall():
        prefix,_,tail=k.partition(':album:')
        old,sep,rest=tail.partition(':')
        ids=list(c.execute('SELECT DISTINCT album_id FROM album_migration WHERE old_album=?',(old,)))
        if ids:
            c.execute('DELETE FROM settings WHERE key=?',(k,))
            c.executemany('INSERT INTO settings VALUES(?,?)',((prefix+':album:'+i+sep+rest,v) for i, in ids))


def upgrade(c):
    """Called under the Store startup write lock, without implicit commits."""
    tables=['tracks','catalog','sources','edits','roles','unavailable','illustrations',
            'preferences','history','playlist_items','queue_entries','import_analysis',
            'import_jobs','import_plans','import_drafts','import_receipts','import_reservations','import_events']
    def counts():
        return {name:c.execute('SELECT count(*) FROM '+name).fetchone()[0] for name in tables}
    before=counts()
    # v7 has overview triggers on tracks. Normalizing the derived disc number
    # must not strand an already confirmed Worker reservation on an artificial
    # revision change. Old unconfirmed plans are rejected separately at confirm.
    previous=None
    if c.execute("SELECT 1 FROM sqlite_master WHERE name='overview_sections'").fetchone():
        previous=c.execute("SELECT revision FROM overview_sections WHERE name='catalog'").fetchone()
    for name in ('albums','catalog','identities'):
        c.execute(f'ALTER TABLE {name} RENAME TO old_{name}')
    for sql in _SCHEMA:
        c.execute(sql)
    protected={r[0] for table in ('articles','external_links','external_fields','selected_facts','suppressed_fields')
               for r in c.execute('SELECT DISTINCT entity FROM '+table)}
    protected.update(r[0] for r in c.execute('SELECT release_id FROM illustrations UNION SELECT release_id FROM choices'))
    protected.update(part for k, in c.execute('SELECT key FROM settings') for part in k.split(':')[1:])
    # Keep any root referenced by an immutable publication or materials plan.
    for payload, in c.execute('SELECT payload FROM import_plans'):
        plan=json.loads(payload)
        protected.add(plan.get('release_id'))
        if plan.get('target'):
            protected.update(r[0] for r in c.execute('SELECT id FROM releases WHERE folder=?',(plan['target'],)))
    groups=defaultdict(list)
    for row in c.execute("""SELECT t.id,t.disc,t.path,t.album,t.genre,x.raw_tags,r.id rid,r.folder,r.album_id old,
            a.title,a.artist,m.discs,coalesce(e.joined,0) joined, h.release_id IS NOT NULL preferred
            FROM tracks t JOIN old_catalog x ON x.track_id=t.id JOIN releases r ON r.id=x.release_id
            JOIN old_albums a ON a.id=r.album_id LEFT JOIN media_info m ON m.track_id=t.id
            LEFT JOIN edition_keys e ON e.release_id=r.id LEFT JOIN choices h ON h.release_id=r.id ORDER BY r.id,t.id"""):
        t=dict(row)
        root,disc,conflict=location(t)
        if t['joined']:
            root=t['folder']
        groups[root,'' if t['joined'] else series(t['path'])].append(dict(t,number=disc,conflict=conflict))
    used=set()
    # Do not silently detach annotations if a former ID was spread across roots.
    roots=defaultdict(set)
    for group,tracks in groups.items():
        for track in tracks:roots[track['rid']].add(group)
    for (root,group),rows in groups.items():
        siblings={t['rid'] for t in rows}
        # Only unequivocal, non-overlapping discs can coalesce. Otherwise
        # retain separate profiles for explicit, previewed disc reconciliation.
        safe=(len({t['old'] for t in rows})==1 and not siblings & protected
              and not any(t['conflict'] for t in rows)
              and len({(t['number'],t['rid']) for t in rows})==len({t['number'] for t in rows}))
        parts=defaultdict(list)
        for t in rows:
            parts[min(siblings) if safe else t['rid']].append(t)
        for rid,part in parts.items():
            ident=rid if rid not in used else str(uuid.uuid4())
            used.add(ident)
            t=part[0]
            kinds={classify(dict(json.loads(p['raw_tags'] or '{}') or {},genre=p['genre']),p['artist']) for p in part}-{'album'}
            kind=next(iter(kinds)) if len(kinds)==1 else 'album'
            review=len(roots[rid])>1 or len(parts)>1 or len(kinds)>1 or any(p['conflict'] for p in part)
            c.execute('INSERT INTO albums VALUES(?,?,?,?,?,0,?,?,?)',(ident,t['title'],t['artist'],root,kind,review,t['joined'],group))
            c.executemany('INSERT INTO album_migration VALUES(?,?,?,?)',
                          {(p['old'],p['rid'],ident,p['preferred']) for p in part})
            c.executemany("""INSERT INTO catalog SELECT track_id,?,raw_tags,
                trim(issues||?,','),year,edition,?,? FROM old_catalog WHERE track_id=?""",
                ((ident,',disc_conflict' if review else '',kind=='compilation',kind=='soundtrack',p['id']) for p in part))
            c.executemany('UPDATE tracks SET disc=? WHERE id=?',
                          ((p['number'],p['id']) for p in part if p['number']!=p['disc']))
    c.execute("""INSERT INTO identities SELECT x.track_id,coalesce(i.artist_id,(SELECT person FROM roles
        WHERE track_id=x.track_id AND role='artist' AND position=0)),x.album_id FROM catalog x
        LEFT JOIN old_identities i ON i.track_id=x.track_id""")
    from .catalog import identity
    for track,name in c.execute('SELECT t.id,t.artist FROM tracks t JOIN identities i ON i.track_id=t.id WHERE i.artist_id IS NULL').fetchall():
        c.execute('UPDATE identities SET artist_id=? WHERE track_id=?',(identity('artist',key(name)),track))
    _metadata(c)
    for name,n in counts().items():
        if before[name]!=n:
            raise RuntimeError('Migration cardinality: '+name)
        c.execute('INSERT INTO migration_counts VALUES(?,?,?)',(name,n,n))
    for sql in ('SELECT track_id FROM old_catalog EXCEPT SELECT track_id FROM catalog',
                'SELECT track_id FROM old_identities EXCEPT SELECT track_id FROM identities',
                '''SELECT 1 FROM catalog x JOIN old_catalog o USING(track_id) LEFT JOIN album_migration m
                     ON m.old_release=o.release_id AND m.album_id=x.album_id WHERE m.album_id IS NULL'''):
        if c.execute(sql).fetchone():
            raise RuntimeError('Incomplete album migration')
    for table in ('old_catalog','old_identities','edition_keys','choices','releases','old_albums'):
        c.execute('DROP TABLE '+table)
    if previous:
        c.execute("UPDATE overview_sections SET revision=?,built=-1,payload=NULL WHERE name='catalog'",(previous[0],))
    validate(c)
    c.execute('PRAGMA user_version=8')
