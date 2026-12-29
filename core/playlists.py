"""One ordered selection for playlist browsing, copying and playback."""
from fastapi import HTTPException
from .dr import DR_NUMBER_SQL

RATINGS={'liked':(1,'Oblíbené'),'disliked':(-1,'Neoblíbené')}
ORDER={'name':'sort_text(t.title)','artist':'sort_text(t.artist)','album':'sort_text(t.album)',
       'duration':'t.duration','position':'i.position','codec':'sort_text(t.codec)','dr':DR_NUMBER_SQL}


def header(c,ident):
    if ident in RATINGS:
        rating,name=RATINGS[ident]
        rev=c.execute("SELECT revision FROM overview_sections WHERE name='ratings'").fetchone()[0]
        n=c.execute('SELECT count(*) FROM preferences WHERE value=?',(rating,)).fetchone()[0]
        return dict(id=ident,name=name,revision=rev,n=n,system=True,description='')
    row=c.execute('SELECT * FROM playlists WHERE id=?',(ident,)).fetchone()
    if not row:raise HTTPException(404,'Neznámý playlist')
    return dict(row)


def selection(ident,sort='position',desc=False,q='',play=False,random=False,*,codec='',bits=0,rate=0,dr='',genre='',sub=''):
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
    for expr,value in [('t.codec',codec),('t.bits',bits),('t.sample_rate',rate)]:
        if value:
            sql+=' AND '+expr+'=?'
            args.append(value)
    if dr:
        if not dr.isdecimal() or len(dr)>3:raise HTTPException(422,'Neplatný DR filtr')
        sql+=' AND '+DR_NUMBER_SQL+'=?'
        args.append(int(dr))
    if genre:
        sql+=" AND t.id IN (SELECT track_id FROM track_genres JOIN genre_map USING(alias) WHERE main=? AND (?='' OR sub=?))"
        args.extend((genre,sub,sub))
    if play:sql+=' AND u.track_id IS NULL'
    if random:sql+=' AND t.id NOT IN (SELECT track_id FROM preferences WHERE value=-1)'
    return sql,args,' ORDER BY '+ORDER[sort]+(' DESC' if desc else '')+',i.position,i.id'
