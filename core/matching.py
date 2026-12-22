"""Conservative, explainable candidate comparison. Missing data is not a mismatch."""
import re
from .edition_evidence import positive
import unicodedata
from difflib import SequenceMatcher


WEIGHTS={'interpret':20,'název':20,'tracklist':25,'počet skladeb':10,
         'délka':10,'rok':5,'typ vydání':5,'katalogové ID':5}


def _text(value):
    value=unicodedata.normalize('NFKD',str(value or '').casefold())
    value=''.join(ch for ch in value if not unicodedata.combining(ch))
    return ' '.join(re.findall(r'[^\W_]+',value))


def _similarity(left,right):
    a,b=_text(left),_text(right)
    if not a or not b:
        return None
    if a==b:
        return 1.0
    return SequenceMatcher(None,a,b).ratio()


def _list_similarity(left,right):
    if not isinstance(left,(list,tuple)) or not isinstance(right,(list,tuple)) or not left or not right:
        return None
    if any(not isinstance(t,str) or not _text(t) for t in (*left,*right)):
        return None
    return sum(_similarity(a,b) for a,b in zip(left,right))/max(len(left),len(right))


def catalog(value):
    text=_text(value).replace(' ','')
    return '' if text in ('none','unknown','na') else text


def score_candidate(kind,local,hit):
    if kind=='artist':
        values=[('interpret',100,_similarity(local.get('artist'),hit.get('name')))]
    else:
        values=[
            ('interpret',WEIGHTS['interpret'],_similarity(local.get('album_artist') or local.get('artist'),hit.get('credit'))),
            ('název',WEIGHTS['název'],_similarity(local.get('album'),hit.get('name'))),
            ('tracklist',WEIGHTS['tracklist'],_list_similarity(local.get('track_titles'),hit.get('tracks'))),
        ]
        try:
            expected=int(local.get('track_count') or 0)
            actual=int(hit.get('count') or 0)
            count_score=(1.0 if expected==actual else 0.0) if expected>0 and actual>0 else None
        except (TypeError,ValueError,OverflowError):
            count_score=None
        values.append(('počet skladeb',WEIGHTS['počet skladeb'],count_score))
        try:
            expected=positive(local.get('duration')) or 0
            actual=positive(hit.get('duration')) or 0
            duration_score=max(0.0,1.0-abs(expected-actual)/max(expected,actual)) if expected>0 and actual>0 else None
        except (TypeError,ValueError,OverflowError):
            duration_score=None
        values.append(('délka',WEIGHTS['délka'],duration_score))
        local_year=str(local.get('year') or '')[:4]
        remote_year=str(hit.get('year') or '')[:4]
        year_score=None
        if all(re.fullmatch('[1-9][0-9]{3}',y) for y in (local_year,remote_year)):
            delta=abs(int(local_year)-int(remote_year))
            year_score=1.0 if delta==0 else .7 if delta==1 else 0.0
        values.append(('rok',WEIGHTS['rok'],year_score))
        values.append(('typ vydání',WEIGHTS['typ vydání'],_similarity(local.get('release_type'),hit.get('release_type'))))
        values.append(('katalogové ID',WEIGHTS['katalogové ID'],(float(a==b) if (a:=catalog(local.get('catalog_number'))) and (b:=catalog(hit.get('catalog_number'))) else None)))
    available=[(name,weight,value) for name,weight,value in values if value is not None]
    coverage=sum(weight for _,weight,_ in available) if kind!='artist' else 100 if available else 0
    if not available:
        return dict(score=None,coverage=0,matches=[],conflicts=[],confidence='insufficient',hard_conflicts=[])
    total=sum(weight*value for _,weight,value in available)
    matches=[name for name,_,value in available if value>=.84]
    conflicts=[name for name,_,value in available if value<.65]
    score=round(100*total/coverage)
    hard_conflicts=[name for name,_,value in available
                    if (name in ('interpret','název','tracklist') and value<.65)
                    or (kind=='release' and name in ('počet skladeb','katalogové ID') and value<.84)]
    if kind=='release':
        pairs=zip(local.get('seconds') or [],hit.get('seconds') or [])
        if any(positive(x) and positive(y) and abs(float(x)-float(y))>2 for x,y in pairs):
            hard_conflicts.append('délka skladby')
        if 'typ vydání' in conflicts:
            hard_conflicts.append('typ vydání')
        if 'tracklist' in matches and any(_similarity(a,b)<.65 for a,b in zip(local['track_titles'],hit['tracks'])):
            hard_conflicts.append('pořadí nebo název skladby')
    # Similarity alone is not proof of an edition. Never auto-link here.
    if hard_conflicts:
        confidence='conflict'
    elif kind=='release' and (coverage<75 or not {'tracklist','počet skladeb'}.issubset(matches)):
        confidence='insufficient'
    elif score>=95 and coverage>=75 and not conflicts and (kind!='release' or all(v==1 for n,_,v in available if n in ('rok','tracklist','typ vydání'))):
        confidence='strong'
    elif score>=75:
        confidence='review'
    else:
        confidence='weak'
    return dict(score=score,coverage=coverage,matches=matches,conflicts=conflicts,
                confidence=confidence,hard_conflicts=hard_conflicts)
