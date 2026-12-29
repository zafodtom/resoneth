"""One local read snapshot for the Library search sections."""
import re
from fastapi import Query, HTTPException

# SQL is fixed. Search text is always bound, including FTS terms.
SECTIONS={
    'artists':"""SELECT 'person:'||p.id id,p.name,
        CASE WHEN (SELECT count(*) FROM contributors WHERE name=p.name)>1 THEN
            'Profil '||substr(p.id,1,8) ELSE '' END detail,
        coalesce((SELECT group_concat(name) FROM aliases WHERE person=p.id),'') related
        FROM contributors p WHERE EXISTS(SELECT 1 FROM roles WHERE person=p.id AND role IN ('artist','album_artist'))
        UNION ALL SELECT n.name,n.name,'','' FROM (
          SELECT artist name FROM tracks t WHERE NOT EXISTS(SELECT 1 FROM roles WHERE track_id=t.id AND role='artist')
          UNION SELECT album_artist FROM tracks t WHERE NOT EXISTS(SELECT 1 FROM roles WHERE track_id=t.id AND role='album_artist')
             AND NOT (album_artist=artist AND EXISTS(SELECT 1 FROM roles WHERE track_id=t.id AND role='artist'))
        ) n WHERE name<>''""",
    'albums':"""SELECT a.id,a.title name,a.artist detail,a.artist related,
        a.id release FROM albums a WHERE EXISTS(SELECT 1 FROM catalog WHERE album_id=a.id)""",
    'tracks':"""SELECT t.id,t.title name,t.artist||' · '||t.album detail,
        t.artist||' '||t.album||' '||t.album_artist related, x.release_id release,t.rowid rid
        FROM tracks t JOIN catalog x ON x.track_id=t.id WHERE t.id NOT IN (SELECT track_id FROM unavailable)""",
    'people':"""SELECT p.id,p.name,group_concat(DISTINCT r.role) detail,
        (SELECT group_concat(name) FROM aliases WHERE person=p.id) related
        FROM contributors p JOIN roles r ON r.person=p.id WHERE r.role NOT IN ('artist','album_artist') GROUP BY p.id""",
    'genres':"""SELECT main id,main name,group_concat(DISTINCT nullif(sub,'')) detail,
        group_concat(alias||' '||sub) related FROM genre_map GROUP BY main""",
    'playlists':"""SELECT id,name,'' detail,'' related,revision FROM playlists"""
}


def register(router,store):
    @router.get('/find')
    def find(q:str=Query(min_length=1,max_length=150),section:str='',offset:int=Query(0,ge=0),limit:int=Query(5,ge=1,le=100)):
        if section and section not in SECTIONS:
            raise HTTPException(422,'Neznámý oddíl')
        if not q.strip():
            return {}
        terms=re.findall(r'[^\W_]+',q)[:12]
        result={}
        with store.connect() as c:
            c.execute('BEGIN')
            needle=c.execute("SELECT sort_text(?)",(q.strip(),)).fetchone()[0]
            for name,query in SECTIONS.items():
                if section and section!=name:
                    continue
                args=[needle,needle,needle]
                fast_tracks=name=='tracks' and bool(terms)
                if fast_tracks:
                    # Rank compact rows before looking up display metadata for the visible page.
                    query="""SELECT t.id,t.title name,t.rowid rid,o.title label FROM tracks t JOIN track_order o ON o.id=t.id
                        WHERE t.id NOT IN (SELECT track_id FROM unavailable)
                        AND EXISTS(SELECT 1 FROM catalog WHERE track_id=t.id)"""
                    related='rid IN (SELECT rowid FROM tracks_fts WHERE tracks_fts MATCH ?)'
                    args.append(' AND '.join('"'+term+'"*' for term in terms))
                else:
                    related='instr(sort_text(related),?)'
                    args.append(needle)
                folded='label' if fast_tracks else 'sort_text(name)'
                sql=f"""WITH candidates AS ({query}),
                    labels AS MATERIALIZED (SELECT *,{folded} folded FROM candidates),
                    scored AS (SELECT *,CASE WHEN folded=? THEN 0 WHEN instr(folded,?)=1 THEN 1
                      WHEN instr(folded,?)>0 THEN 2 WHEN {related} THEN {3 if name in ("artists","people","genres") else 4} END relevance FROM labels)
                    SELECT *,count(*) OVER () total FROM scored WHERE relevance IS NOT NULL
                    ORDER BY relevance,folded,id LIMIT ? OFFSET ?"""
                if fast_tracks:
                    sql=f'''SELECT page.*,t.artist||' · '||t.album detail,x.release_id release
                        FROM ({sql}) page JOIN tracks t ON t.rowid=page.rid JOIN catalog x ON x.track_id=t.id
                        ORDER BY page.relevance,page.folded,page.id'''
                rows=[dict(r) for r in c.execute(sql,(*args,limit,offset))]
                for row in rows:
                    for field in ('folded','related','rid','label'):
                        row.pop(field,None)
                result[name]=dict(total=rows[0]['total'] if rows else 0,items=rows)
        return result
