"""Bounded comparison and suggestions for import; no audio I/O or provider calls."""
from collections import Counter
import unicodedata
from difflib import SequenceMatcher
from .edition_evidence import positive


def clean(value):
    return value.strip()[:300] if isinstance(value,str) and not any(ord(c)<32 for c in value) else ''


def normalized(value):
    return ''.join(c for c in unicodedata.normalize('NFKD',str(value).casefold()) if c.isalnum())


def position(value):
    n=str(value or '').split('/')[0]
    return int(n) if n.isascii() and n.isdigit() and len(n)<=4 else 0


def compare(files,remote):
    rows=[f for f in files if f['role']=='audio' and f['selected']]
    def local_pos(f):
        tags=f.get('effective',{})
        return position(tags.get('discnumber')) or 1,position(tags.get('tracknumber'))
    counts=Counter(map(local_pos,rows))
    positions=Counter((r['disc'],r['track']) for r in remote)
    suggestions=[]
    for f in rows:
        t=f.get('effective',{});p=local_pos(f)
        duration=positive(f.get('technical',{}).get('duration'))
        ranked=[]
        for i,r in enumerate(remote):
            rp=(r['disc'],r['track'])
            pos=p==rp and p[1]>0 and counts[p]==positions[rp]==1
            title=normalized(t.get('title',''));other=normalized(r.get('title',''))
            sim=SequenceMatcher(None,title,other).ratio() if title and other else 0
            seconds=positive(r.get('seconds'))
            delta=abs(duration-seconds) if duration and seconds else None
            artist=normalized(t.get('artist',''));credit=normalized(r.get('artist',''))
            close=delta is not None and delta<=3
            # A position is a suggestion, not identity proof. Without position require
            # both title and duration. Contradictory durations never auto-suggest.
            if delta is not None and delta>10:continue
            identity=bool(f.get('recording_id') and f['recording_id']==r.get('external_id'))
            if f.get('recording_id') and r.get('external_id') and not identity:continue
            if identity or pos or (sim>=.9 and close):
                ranked.append((int(identity)*16+int(pos)*4+int(close)*2+int(sim>=.9)*2+int(bool(artist and artist==credit)),i,identity or (sim>=.9 and (pos or close) and (delta is None or close) and not (artist and credit and artist!=credit))))
        ranked.sort(reverse=True)
        index=ranked[0][1] if ranked and (len(ranked)==1 or ranked[0][0]>ranked[1][0]) else None
        suggestions.append(dict(path=f['path'],title=t.get('title',''),disc=p[0],track=p[1],seconds=duration,index=index,strong=bool(index is not None and ranked[0][2])))
    used=Counter(s['index'] for s in suggestions if s['index'] is not None)
    for s in suggestions:
        if used[s['index']]>1:s.update(index=None,strong=False)
    return suggestions


def link(provider,key):
    return {'MusicBrainz':'https://musicbrainz.org/release/','Discogs':'https://www.discogs.com/release/',
            'iTunes':'https://itunes.apple.com/lookup?id=','TheAudioDB':'https://www.theaudiodb.com/album/'}[provider]+key
