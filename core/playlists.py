"""One ordered selection for playlist browsing, copying and playback."""
from fastapi import HTTPException

RATINGS={'liked':(1,'Oblíbené'),'disliked':(-1,'Neoblíbené')}
ORDER={'name':'sort_text(t.title)','artist':'sort_text(t.artist)','album':'sort_text(t.album)',
       'duration':'t.duration','position':'i.position'}


def header(c,ident):
    if ident in RATINGS:
        rating,name=RATINGS[ident]
        rev=c.execute("SELECT revision FROM overview_sections WHERE name='ratings'").fetchone()[0]
        n=c.execute('SELECT count(*) FROM preferences WHERE value=?',(rating,)).fetchone()[0]
        return dict(id=ident,name=name,revision=rev,n=n,system=True,description='')
    row=c.execute('SELECT * FROM playlists WHERE id=?',(ident,)).fetchone()
    if not row:raise HTTPException(404,'Neznámý playlist')
    return dict(row)


def selection(ident,sort='position',desc=False,q='',play=False,random=False):
    if sort not in ORDER:raise HTTPException(422,'Neznámé řazení')
    if ident in RATINGS:
        source='(SELECT track_id id,track_id,0 position FROM preferences WHERE value=?)'
        args=[RATINGS[ident][0]]
    else:
        source='(SELECT * FROM playlist_items WHERE playlist_id=?)'
        args=[ident]
    sql=f' FROM {source} i JOIN tracks t ON t.id=i.track_id LEFT JOIN unavailable u ON u.track_id=t.id WHERE 1'
    if q.strip():
        sql+=" AND instr(sort_text(t.title||' '||t.artist||' '||t.album),sort_text(?))>0"
        args.append(q.strip())
    if play:sql+=' AND u.track_id IS NULL'
    if random:sql+=' AND t.id NOT IN (SELECT track_id FROM preferences WHERE value=-1)'
    return sql,args,' ORDER BY '+ORDER[sort]+(' DESC' if desc else '')+',i.position,i.id'
