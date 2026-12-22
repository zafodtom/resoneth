"""Conservative, explainable candidate comparison. Missing data is not a mismatch."""
import re
import unicodedata
from difflib import SequenceMatcher


def _text(value):
    value=unicodedata.normalize('NFKD',str(value or '').casefold())
    value=''.join(ch for ch in value if not unicodedata.combining(ch))
    return ' '.join(re.findall(r'[a-z0-9]+',value))


def _similarity(left,right):
    a,b=_text(left),_text(right)
    if not a or not b:
        return None
    if a==b:
        return 1.0
    return SequenceMatcher(None,a,b).ratio()


def score_candidate(kind,local,hit):
    if kind=='artist':
        values=[('interpret',100,_similarity(local.get('artist'),hit.get('name')))]
    else:
        values=[
            ('název',50,_similarity(local.get('album'),hit.get('name'))),
            ('interpret',35,_similarity(local.get('album_artist') or local.get('artist'),hit.get('credit'))),
        ]
        local_year=str(local.get('year') or '')[:4]
        remote_year=str(hit.get('year') or '')[:4]
        year_score=None
        if local_year.isdigit() and remote_year.isdigit():
            delta=abs(int(local_year)-int(remote_year))
            year_score=1.0 if delta==0 else .7 if delta==1 else 0.0
        values.append(('rok',10,year_score))
        try:
            expected=int(local.get('track_count') or 0)
            actual=int(hit.get('count') or 0)
            count_score=(1.0 if expected==actual else 0.0) if expected>0 and actual>0 else None
        except (TypeError,ValueError):
            count_score=None
        values.append(('počet skladeb',5,count_score))
    available=[(name,weight,value) for name,weight,value in values if value is not None]
    coverage=sum(weight for _,weight,_ in available)
    if not coverage:
        return dict(score=None,coverage=0,matches=[],conflicts=[])
    total=sum(weight*value for _,weight,value in available)
    matches=[name for name,_,value in available if value>=.84]
    conflicts=[name for name,_,value in available if value<.5]
    return dict(score=round(100*total/coverage),coverage=coverage,matches=matches,conflicts=conflicts)
