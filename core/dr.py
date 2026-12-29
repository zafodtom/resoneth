"""Resoneth DR estimate v2. Separate from file tags and third-party reports."""
import math
import re

METHOD='resoneth-dr-v2'

def rounded(value):
    return math.floor(value+0.5)

def tag_number(value):
    match=re.fullmatch(r'(?:DR\s*)?(\d{1,3})',str(value).strip(),re.I)
    return int(match[1]) if match else None

def album(values):
    tracks=[v.get('dynamic_range') or {} for v in values]
    scores=[r['db'] for r in tracks if r.get('method')==METHOD and r.get('db') is not None]
    result=dict(method=METHOD,tracks=len(values),measured=len(scores),value=None,db=None)
    if scores and len(scores)==len(values):
        mean=math.fsum(scores)/len(scores)
        result.update(value=rounded(mean),db=mean)
    return result

class Meter:
    """One pass over interleaved samples. Store one energy and peak per channel/window."""
    def __init__(self,rate,channels):
        if rate<=0 or not 1<=channels<=8:raise ValueError('Invalid PCM layout')
        self.channels=channels
        self.period=3*rate*channels
        self.blocks=[[] for _ in range(channels)]
        self.reset()

    def reset(self):
        self.pos=0
        self.squares=[0.0]*self.channels
        self.peaks=[0.0]*self.channels

    def add(self,x):
        ch=self.pos%self.channels
        self.squares[ch]+=x*x
        if abs(x)>self.peaks[ch]:self.peaks[ch]=abs(x)
        self.pos+=1
        if self.pos==self.period:self.flush()

    def add_frames(self,frames):
        """Vector block input (float64, frames x channels); same window boundaries.
        NumPy remains a Worker dependency, not a Core requirement.
        """
        if self.pos%self.channels or len(frames.shape)!=2 or frames.shape[1]!=self.channels:
            raise ValueError('Invalid PCM frame block')
        start=0
        while start<len(frames):
            take=min(len(frames)-start,(self.period-self.pos)//self.channels)
            part=frames[start:start+take]
            squares=(part*part).sum(axis=0,dtype='float64')
            peaks=abs(part).max(axis=0)
            for i in range(self.channels):
                self.squares[i]+=float(squares[i])
                self.peaks[i]=max(self.peaks[i],float(peaks[i]))
            self.pos+=take*self.channels
            start+=take
            if self.pos==self.period:self.flush()

    def flush(self):
        if self.pos%self.channels:raise ValueError('Partial PCM frame')
        frames=self.pos//self.channels
        if not frames:return
        if len(self.blocks[0])>=100000:raise ValueError('Too many DR blocks')
        for i in range(self.channels):
            self.blocks[i].append((2*self.squares[i]/frames,self.peaks[i]))
        self.reset()

    def finish(self):
        self.flush()
        n=len(self.blocks[0])
        # Use the nearest whole number of windows for the loudest fifth.
        k=max(1,(n+2)//5)
        result=dict(method=METHOD,blocks=n,used=k if n else 0,db=None,value=None,channels=[])
        if not n:return dict(result,status='empty')
        for rows in self.blocks:
            top=sorted((power for power,_ in rows),reverse=True)[:k]
            rms=math.sqrt(math.fsum(top)/k)
            peaks=sorted((p for _,p in rows),reverse=True)
            peak=peaks[int(n>1)]
            # A single loud window can put the second peak below the
            # selected RMS. In that case use the maximum for this channel.
            if peak<rms:peak=peaks[0]
            if rms<=0 or peak<=0:return dict(result,status='no_reference_peak')
            result['channels'].append(max(0.0,20*math.log10(peak/rms)))
        score=math.fsum(result['channels'])/self.channels
        return dict(result,status='short' if n<2 else 'estimate',db=score,value=rounded(score))

# These expressions deliberately use the indexed, current audio identity rather
# than writing measured values back to the catalogue's original tag columns.
TRACK_RESULT_SQL = """(SELECT ia.result FROM sources ds JOIN import_analysis ia ON ia.audio_identity=ds.digest
    WHERE ds.track_id=t.id AND ia.method='resoneth-dr-v2' AND json_extract(ia.result,'$.value') IS NOT NULL
    ORDER BY ia.measured DESC,ia.version DESC,ia.parameters DESC LIMIT 1)"""
DISPLAY_DR_SQL = "coalesce(CAST(json_extract("+TRACK_RESULT_SQL+",'$.value') AS TEXT),nullif(t.dr,''))"
# Numeric filters match historic padded tags (07, DR 07) as well as measurements.
_DR_TEXT_SQL = "trim(replace(upper("+DISPLAY_DR_SQL+"),'DR',''))"
DR_NUMBER_SQL = "CASE WHEN "+_DR_TEXT_SQL+" GLOB '[0-9]*' AND "+_DR_TEXT_SQL+" NOT GLOB '*[^0-9.]*' THEN CAST("+_DR_TEXT_SQL+" AS REAL) END"


def apply_catalog_display(c,rows):
    """Enrich a bounded result page in one batch; original values remain in SQLite."""
    import json
    ids=list(dict.fromkeys(r['id'] for r in rows if 'id' in r and
        ('dr' in r or 'album_dr' in r) ))
    for row in rows:
        for field in ('dr','album_dr'):
            if row.get(field):row[field+'_source']='tag'
    if not ids:return rows
    # Result pages are bounded elsewhere; chunk to remain within SQLite variable limit.
    lookup={}
    for start in range(0,len(ids),300):
        part=ids[start:start+300];marks=','.join('?'*len(part))
        for r in c.execute("SELECT t.id,x.release_id,"+TRACK_RESULT_SQL+" reading FROM tracks t JOIN catalog x ON x.track_id=t.id WHERE t.id IN ("+marks+")",part):
            lookup[r['id']]=(r['release_id'],json.loads(r['reading']) if r['reading'] else {})
    releases={lookup[r['id']][0] for r in rows if r.get('id') in lookup and
              'album_dr' in r and lookup[r['id']][1].get('value') is not None}
    values=release_scores(c,releases)
    for row in rows:
        if row.get('id') not in lookup:continue
        release,reading=lookup[row['id']]
        if 'dr' in row and reading.get('method')==METHOD and reading.get('value') is not None:
            row.update(dr=str(reading['value']),dr_source=METHOD)
        if 'album_dr' in row and values.get(release) is not None:
            row.update(album_dr=str(values[release]),album_dr_source=METHOD)
    return rows


def release_scores(c,releases):
    import json
    grouped={release:[] for release in releases}
    release_list=list(releases)
    for start in range(0,len(release_list),300):
        part=release_list[start:start+300];marks=','.join('?'*len(part))
        for r in c.execute("SELECT x.release_id,"+TRACK_RESULT_SQL+" reading FROM catalog x JOIN tracks t ON t.id=x.track_id WHERE x.release_id IN ("+marks+")",part):
            grouped[r['release_id']].append({'dynamic_range':json.loads(r['reading']) if r['reading'] else {}})
    return {release:album(readings)['value'] for release,readings in grouped.items()}

def apply_release_display(c,rows):
    values=release_scores(c,{r['id'] for r in rows})
    for row in rows:
        if values.get(row['id']) is not None:
            row.update(album_dr=str(values[row['id']]),album_dr_source=METHOD,dr_conflict=False)
        elif row.get('album_dr'):row['album_dr_source']='tag'
    return rows
