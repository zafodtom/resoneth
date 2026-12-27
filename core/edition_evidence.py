"""Transient candidate evidence. Keep only matching inputs from remote records."""
import json
import math
import re


def positive(value):
    try:
        n = float(value)
        return n if math.isfinite(n) and n > 0 else None
    except (TypeError, ValueError, OverflowError):
        return None


def local_record(rows):
    tags = []
    for row in rows:
        try:
            raw = json.loads(row.get('raw_tags') or '{}')
            if isinstance(raw, dict):
                tags.append(raw)
        except (ValueError, TypeError):
            pass

    def unique(key):
        values = {str(t[key]).strip() for t in tags if t.get(key)}
        return values.pop() if len(values) == 1 else None

    times = [positive(r.get('duration')) for r in rows]
    first = {k:v for k,v in rows[0].items() if k != 'raw_tags'}
    return dict(first, track_count=len(rows), track_titles=[r['title'] for r in rows],
                duration=sum(times) if all(times) else None, seconds=times,
                catalog_number=unique('catalognumber'), release_type=unique('media'))


def listing(tracks, expected=None):
    if not tracks or len(tracks)>500 or (expected is not None and positive(expected)!=len(tracks)):
        return {}
    if any(not isinstance(t,str) or not t.strip() for t,_ in tracks):
        return {}
    times = [positive(s) for _,s in tracks]
    return dict(tracks=[t.strip()[:500] for t,_ in tracks], count=len(tracks),
                seconds=times, duration=sum(times) if all(times) else None)


def clock(text):
    if not re.fullmatch(r'(?:[0-9]{1,3}:)?[0-9]{1,3}:[0-5][0-9]',str(text)):
        return None
    parts = list(map(int,text.split(':')))
    if len(parts)==3 and parts[1]>=60:
        return None
    return sum(v*60**i for i,v in enumerate(reversed(parts)))


def discogs_record(data):
    tracks = [x for x in data.get('tracklist') or [] if x.get('type_')!='heading']
    out = dict(name=data.get('title'), year=str(data.get('year') or ''),
               credit=', '.join(x['name'] for x in data.get('artists') or [] if x.get('name')))
    for field,items,key in [('catalog_number','labels','catno'),('release_type','formats','name')]:
        values = {x[key] for x in data.get(items) or [] if x.get(key)}
        if len(values)==1:
            out[field]=values.pop()
    out.update(country=data.get('country'),label=', '.join(x['name'] for x in data.get('labels') or [] if x.get('name')))
    out['positions']=discogs_positions(tracks)
    if all(t.get('type_','track')=='track' and not t.get('sub_tracks') for t in tracks):
        out.update(listing([(x.get('title'),clock(x.get('duration'))) for x in tracks]))
    return out


def apple_record(match, items):
    out = dict(name=match.get('collectionName'), credit=match.get('artistName'),
               count=match.get('trackCount'), release_type='Digital Media',
               year=str(match.get('releaseDate') or '')[:4])
    tracks = [x for x in items if x.get('wrapperType')=='track'
              and x.get('collectionId')==match['collectionId']]
    positions = [(int(x.get('discNumber') or 1),int(x.get('trackNumber') or 0)) for x in tracks]
    out['positions']=[dict(disc=d,track=n,title=x.get('trackName'),artist=x.get('artistName'),
                           seconds=(positive(x.get('trackTimeMillis')) or 0)/1000,
                           external_id=str(x.get('trackId') or '')) for (d,n),x in zip(positions,tracks) if d>0 and n>0]
    out['country']=match.get('country')
    if len(set(positions))==len(tracks) and all(min(p)>0 for p in positions) and out['count']:
        out.update(listing([(x.get('trackName'),(positive(x.get('trackTimeMillis')) or 0)/1000)
                            for _,x in sorted(zip(positions,tracks))],out['count']))
    return out


def track_credits(relations,discogs=False):
    """Only unambiguous factual track-scoped roles, not release-wide credits."""
    names={}
    mapping={'composer':'composer','composed by':'composer','lyricist':'lyricist','lyrics by':'lyricist',
        'conductor':'conductor','conducted by':'conductor','producer':'producer','produced by':'producer',
        'orchestra':'orchestra','soloist':'soloist'}
    for rel in relations or []:
        if not isinstance(rel,dict):continue
        role=mapping.get(str(rel.get('role' if discogs else 'type','')).casefold())
        name=rel.get('name') if discogs else (rel.get('artist') or {}).get('name')
        if role and isinstance(name,str) and name and name not in names.setdefault(role,[]):names[role].append(name)
    return {k:'; '.join(v) for k,v in names.items()}

def brainz_record(data):
    out = dict(name=data.get('title'), year=str(data.get('date') or '')[:4],
               credit=', '.join(x['name'] for x in data.get('artist-credit',[]) if x.get('name')))
    media = data.get('media') or []
    formats = {m['format'] for m in media if m.get('format')}
    numbers = {x['catalog-number'] for x in data.get('label-info') or [] if x.get('catalog-number')}
    if len(formats)==1:
        out['release_type']=formats.pop()
    if len(numbers)==1:
        out['catalog_number']=numbers.pop()
    out.update(country=data.get('country'),label=', '.join(x['label']['name'] for x in data.get('label-info') or [] if x.get('label',{}).get('name')))
    tracks=[]
    positions=[]
    for i,m in enumerate(media,1):
        rows=m.get('tracks') or []
        if not rows or int(m.get('position',i))!=i or int(m.get('track-count',len(rows)))!=len(rows):
            return out
        for j,t in enumerate(rows,1):
            if int(t.get('position',j))!=j:
                return out
            seconds=(positive(t.get('length')) or 0)/1000
            rec=t.get('recording') or {}
            credit=t.get('artist-credit') or rec.get('artist-credit') or []
            relations=list(rec.get('relations') or [])
            for relation in rec.get('relations') or []:
                if relation.get('type')=='performance' and isinstance(relation.get('work'),dict):
                    relations.extend(relation['work'].get('relations') or [])
            positions.append(dict(disc=i,track=j,title=t.get('title'),seconds=seconds,
                artist=''.join(str(c.get('name') or '')+str(c.get('joinphrase') or '') for c in credit),
                external_id=rec.get('id'),isrc='; '.join(x for x in rec.get('isrcs',[]) if isinstance(x,str)),
                **track_credits(relations)))
            tracks.append((t.get('title'),seconds))
    out.update(listing(tracks,data.get('track-count')))
    out['positions']=positions
    return out


def discogs_positions(rows):
    """Only numeric CD positions. Never guess sides, headings or indexes."""
    result=[]
    for item in rows[:500]:
        match=re.fullmatch(r'(?i)(?:(?:CD\s*)?(\d{1,3})[-.])?(\d{1,3})',str(item.get('position','')))
        title=str(item.get('title') or '').strip()
        if not match or not 0<len(title)<=300 or item.get('type_','track')!='track' or item.get('sub_tracks'):
            continue
        result.append(dict(disc=int(match[1] or 1),track=int(match[2]),title=title,seconds=clock(item.get('duration')),artist=', '.join(x['name'] for x in item.get('artists') or [] if x.get('name')),
            **track_credits(item.get('extraartists'),discogs=True)))
    return result


def compare_titles(c,release,remote):
    from difflib import SequenceMatcher
    from collections import Counter
    rows=c.execute("""SELECT t.id,t.title,t.track,t.disc,t.duration,
        (SELECT updated FROM edits WHERE track_id=t.id AND field='title') edited
        FROM tracks t JOIN catalog x ON x.track_id=t.id WHERE x.release_id=? ORDER BY t.disc,t.track""",(release,)).fetchall()
    def positions(items):
        return Counter((r['disc'] or 1,r['track']) for r in items)
    local_counts=positions(rows)
    remote_counts=positions(remote)
    by_position={(r['disc'],r['track']):r for r in remote}
    comparisons=[]
    for row in rows:
        key=(row['disc'] or 1,row['track'])
        target=by_position.get(key)
        if not target or local_counts[key]!=1 or remote_counts[key]!=1:
            continue
        seconds=target['seconds']
        delta=abs(row['duration']-seconds) if seconds and row['duration'] else None
        similarity=SequenceMatcher(None,row['title'].casefold(),target['title'].casefold()).ratio()
        comparisons.append(dict(id=row['id'],disc=key[0],track=key[1],before=row['title'],after=target['title'],
            edited=row['edited'],delta=delta,similarity=round(similarity*100),
            strong=delta is not None and delta<=3 and similarity>=.85))
    return comparisons
