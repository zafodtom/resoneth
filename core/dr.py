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
