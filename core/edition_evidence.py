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
    if len(set(positions))==len(tracks) and all(min(p)>0 for p in positions) and out['count']:
        out.update(listing([(x.get('trackName'),(positive(x.get('trackTimeMillis')) or 0)/1000)
                            for _,x in sorted(zip(positions,tracks))],out['count']))
    return out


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
    tracks=[]
    for i,m in enumerate(media,1):
        rows=m.get('tracks') or []
        if not rows or int(m.get('position',i))!=i or int(m.get('track-count',len(rows)))!=len(rows):
            return out
        for j,t in enumerate(rows,1):
            if int(t.get('position',j))!=j:
                return out
            tracks.append((t.get('title'),(positive(t.get('length')) or 0)/1000))
    out.update(listing(tracks,data.get('track-count')))
    return out
