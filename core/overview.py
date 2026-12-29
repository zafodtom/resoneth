"""Small durable projections. Readers never hold a lock during a warm rebuild."""
import asyncio
import json
import threading
import time

TABLES = {
    'catalog': ('tracks','catalog','albums','unavailable','settings','import_analysis','roles','contributors'),
    'history': ('history','devices'),
    'ratings': ('preferences',),
}


def install(c):
    c.execute("""CREATE TABLE IF NOT EXISTS overview_sections(
        name TEXT PRIMARY KEY, revision INTEGER NOT NULL DEFAULT 0,
        built INTEGER NOT NULL DEFAULT -1, updated REAL NOT NULL DEFAULT 0, payload TEXT)""")
    new_dr_projection=not c.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' AND name='ov_import_analysis_INSERT'").fetchone()
    new_people_projection=not c.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' AND name='ov_roles_INSERT'").fetchone()
    for section,tables in TABLES.items():
        c.execute('INSERT OR IGNORE INTO overview_sections(name) VALUES(?)',(section,))
        for table in tables:
            for op in ('INSERT','UPDATE','DELETE'):
                changed = 'OLD' if op=='DELETE' else 'NEW'
                guard = f"WHEN {changed}.key='full_scan'" if table=='settings' else ''
                c.execute(f"""CREATE TRIGGER IF NOT EXISTS ov_{table}_{op} AFTER {op} ON {table}
                    {guard} BEGIN
                    UPDATE overview_sections SET revision=revision+1 WHERE name='{section}';
                    END""")

    if new_dr_projection or new_people_projection:c.execute("UPDATE overview_sections SET built=-1 WHERE name='catalog'")

def calculate(c, section):
    def one(sql):
        return dict(c.execute(sql).fetchone())
    if section=='ratings':
        return one('SELECT count(*) favorites FROM preferences WHERE value=1')
    if section=='history':
        return {**one('SELECT count(*) events,coalesce(sum(elapsed),0) listened FROM history'),
                'listening':[dict(row) for row in c.execute("""SELECT d.name,h.reason,count(*) n,sum(h.elapsed) seconds
                    FROM history h JOIN devices d ON d.id=h.device_id GROUP BY d.id,h.reason
                    ORDER BY d.name,h.reason""")]}
    return {
        **one("""SELECT count(*) tracks,coalesce(sum(duration),0) seconds,
            count(nullif(t.dr,'')) + (SELECT count(DISTINCT s.track_id) FROM import_analysis ia
                JOIN sources s ON s.digest=ia.audio_identity JOIN tracks dt ON dt.id=s.track_id
                WHERE ia.method='resoneth-dr-v2' AND json_extract(ia.result,'$.value') IS NOT NULL AND coalesce(dt.dr,'')='') dr,
            count(DISTINCT c.album_id) albums,
            count(nullif(issues,'')) problems FROM tracks t JOIN catalog c ON t.id=c.track_id
            """),
        **one("""SELECT count(*) artists FROM (
            SELECT 'person:'||person artist FROM roles WHERE role IN ('artist','album_artist')
            UNION SELECT t.artist FROM tracks t WHERE NOT EXISTS(SELECT 1 FROM roles WHERE track_id=t.id AND role='artist')
            UNION SELECT a.artist FROM albums a JOIN catalog x ON x.album_id=a.id JOIN tracks t ON t.id=x.track_id
            WHERE NOT EXISTS(SELECT 1 FROM roles WHERE track_id=t.id AND role='album_artist')
            AND (a.artist<>t.artist OR NOT EXISTS(SELECT 1 FROM roles WHERE track_id=t.id AND role='artist'))) WHERE artist<>''"""),
        **one("SELECT count(*) missing FROM unavailable"),
        'formats':[dict(row) for row in c.execute('SELECT codec,count(*) n FROM tracks GROUP BY codec ORDER BY n DESC')],
        'full':bool(c.execute("SELECT 1 FROM settings WHERE key='full_scan' AND value='1'").fetchone())
    }


class Overview:
    def __init__(self,store):
        self.store=store
        self.lock=threading.Lock()
        self.value=None
        self.status={'reason':'cold'}
        try:
            rows=store.all('SELECT name,payload FROM overview_sections WHERE payload IS NOT NULL')
            if {r['name'] for r in rows}==set(TABLES):
                self.value={k:v for r in rows for k,v in json.loads(r['payload']).items()}
                self.status={'reason':'restored'}
        except (ValueError,TypeError,AttributeError):
            self.invalidate()

    def invalidate(self):
        self.store.execute('UPDATE overview_sections SET revision=revision+1')

    def read(self):
        if self.value is None:
            self.refresh()
        return self.value

    def refresh(self):
        with self.lock:
            started=time.perf_counter()
            with self.store.connect() as c:
                c.execute('BEGIN')
                rows=c.execute('SELECT name,revision,built,updated FROM overview_sections').fetchall()
                dirty=[r for r in rows if self.value is None or r['built']!=r['revision'] or time.time()-r['updated']>=86400]
                if not dirty:
                    return
                updates={r['name']:calculate(c,r['name']) for r in dirty}
            stamp=time.time()
            # Publish the captured revision only. Concurrent writes stay dirty.
            with self.store.connect() as c:
                c.execute('BEGIN IMMEDIATE')
                for r in dirty:
                    c.execute('UPDATE overview_sections SET payload=?,built=?,updated=? WHERE name=?',
                              (json.dumps(updates[r['name']]),r['revision'],stamp,r['name']))
            self.value={**(self.value or {}),**{k:v for part in updates.values() for k,v in part.items()}}
            reason='initial' if any(r['built']==-1 for r in dirty) else (
                'changed' if any(r['built']!=r['revision'] for r in dirty) else 'daily')
            self.status=dict(updated=stamp,sections=list(updates),reason=reason,
                             elapsed_ms=round((time.perf_counter()-started)*1000,2))

    async def run(self):
        while True:
            try:
                await asyncio.to_thread(self.refresh)
                await asyncio.sleep(3)
            except Exception as exc:
                self.status={**self.status,'error':type(exc).__name__}
                await asyncio.sleep(30)
