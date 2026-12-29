"""Conservative draft-only inference from explicit tags and naming conventions."""
import re
from pathlib import PurePosixPath
from .catalog import key, disc_folder
from .albums import classify

DISC = re.compile(r'(?i)^(?:CD|Disc|Disk)[ _.-]*(\d{1,2})$')
TRACK = re.compile(r'^(\d{1,3})(?:\s*[-_.]\s*|\s+)(.+)$')
FOLDER = re.compile(r'^(.+?)\s+-\s+(.+?)(?:\s+\((\d{4})\))?(?:\s+\[(?:FLAC|Hi-Res|DSD)\])?$', re.I)

def number(value):
    first=str(value or '').split('/')[0]
    return int(first) if first.isdecimal() and 0<int(first)<=9999 else 0

def consensus(values):
    known={v.strip() for v in values if isinstance(v,str) and v.strip()}
    return next(iter(known)) if len(known)==1 else ''

def infer(payload,store,now):
    rows=[r for r in payload['files'] if r['role']=='audio' and 'effective' in r]
    if not rows:return
    tags=[r['effective'] for r in rows]
    if all(str(r.get('technical',{}).get('compilation','')).casefold() in ('1','true','yes') for r in rows):payload['kind']='compilation'
    def fill(row,field,value,reason):
        if not value or row['effective'].get(field) or field in row.get('provenance',{}):return
        row['effective'][field]=str(value)
        row.setdefault('provenance',{})[field]=dict(source='inferred',reason=reason,at=now)
    # Only an explicit Artist - Album naming convention; a bare folder is not an identity.
    folders={PurePosixPath(r['path']).parts[1] for r in rows}
    hint=FOLDER.fullmatch(next(iter(folders))) if len(folders)==1 else None
    if hint and (hint[2].count(' - ') or not hint[1].strip() or not hint[2].strip()):hint=None
    artists=consensus([t.get('albumartist') for t in tags])
    album_credits={t.get('albumartist') for t in tags if t.get('albumartist')}
    performers=consensus([t.get('artist') for t in tags])
    existing_artists={t.get('artist') for t in tags if t.get('artist')}
    common=artists or (performers if not album_credits and len(existing_artists)==1 and payload.get('kind')=='album' else '')
    if not common and not album_credits and not existing_artists and hint:common=hint[1]
    if common.casefold() in ('various artists','variousartists','various','různí interpreti'):
        payload['kind']='various'
    albums={t.get('album') for t in tags if t.get('album')}
    if hint and (albums and albums!={hint[2]} or album_credits and album_credits!={hint[1]}):hint=None
    album=consensus([t.get('album') for t in tags]) or (hint[2] if hint and not albums else '')
    dates={t.get('date') for t in tags if t.get('date')}
    date=consensus(list(dates)) or (hint[3] if hint and not dates else '')
    genre=consensus([t.get('genre') for t in tags])
    kinds={classify(t,common) for t in tags}
    if len(kinds)==1 and 'album' not in kinds:payload['kind']=kinds.pop()
    disc_values=[]
    for row in rows:
        path=PurePosixPath(row['path']);t=row['effective']
        _,inferred=disc_folder(path.parent)
        disc_values.append(number(t.get('discnumber')) or inferred)
    multidisc=any(n>1 for n in disc_values) or any(number(t.get('disctotal'))>1 for t in tags)
    for row,disc in zip(rows,disc_values):
        t=row['effective'];stem=PurePosixPath(row['path']).stem
        fill(row,'albumartist',common,'album_credit')
        fill(row,'album',album,'album_identity')
        if payload.get('kind')=='album' and not (len(existing_artists)>1 or len(album_credits)>1):
            # A different album artist can indicate guest credits; never assume that performer.
            if not existing_artists or existing_artists=={common}:fill(row,'artist',common,'single_artist')
        fill(row,'date',date,'release_date')
        fill(row,'genre',genre,'common_genre')
        # Existing explicitly assigned aliases are canonical; retain original tags in draft.
        raw=t.get('genre','')
        if raw and not row.get('provenance',{}).get('genre',{}).get('source') in ('manual','MusicBrainz','Discogs','iTunes','TheAudioDB'):
            normalized=[]
            for name in raw.split(';'):
                alias=store.one('SELECT main,sub FROM genre_map WHERE alias=? AND assigned=1',(key(name),))
                normalized.append((alias['sub'] or alias['main']) if alias else name.strip())
            value='; '.join(dict.fromkeys(x for x in normalized if x))
            if value and value!=raw:
                t['genre']=value;row.setdefault('provenance',{})['genre']=dict(source='inferred',reason='genre_alias',at=now)
        fill(row,'discnumber',disc or (1 if not multidisc else 0),'disc_folder')
        matched=TRACK.fullmatch(stem)
        if stem.isdecimal():fill(row,'tracknumber',number(stem),'filename_number')
        elif matched:
            fill(row,'tracknumber',number(matched[1]),'filename_number')
            name=matched[2].strip()
            # A conventional Track - Artist - Title is only split if artist is already known.
            if t.get('artist') and name.startswith(t['artist']+' - '):name=name[len(t['artist'])+3:]
            if not name.isdecimal() and ' - ' not in name:fill(row,'title',name,'filename_title')
        # Preserve totals encoded in n/total.
        for field,total in (('tracknumber','tracktotal'),('discnumber','disctotal')):
            left,sep,right=str(t.get(field,'')).partition('/')
            if sep:fill(row,total,number(right),'number_total')
    discs=[number(t.get('discnumber')) for t in tags]
    if all(discs) and set(discs)==set(range(1,max(discs)+1)):
        declared={number(t.get('disctotal')) for t in tags if number(t.get('disctotal'))}
        if not declared or declared=={max(discs)}:
            for row in rows:fill(row,'disctotal',max(discs),'observed_discs')
        for d in set(discs):
            group=[r for r in rows if number(r['effective'].get('discnumber'))==d]
            positions=[number(r['effective'].get('tracknumber')) for r in group]
            totals={number(r['effective'].get('tracktotal')) for r in group if number(r['effective'].get('tracktotal'))}
            if sorted(positions)==list(range(1,len(group)+1)) and (not totals or totals=={len(group)}):
                for row in group:fill(row,'tracktotal',len(group),'observed_tracks')
