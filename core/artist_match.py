"""One catalogue snapshot for import suggestions. No changes until registration."""
from collections import defaultdict
from difflib import get_close_matches
from .catalog import CREDITS, identity, key
from .db import sort_text


def fold(name):
    return sort_text(key(name))


def credits(data):
    for item in data['files']:
        if item['role']!='audio' or not item['selected']:
            continue
        tags=item.get('effective',{})
        for field in ('artist','albumartist',*CREDITS):
            ids=item.get('credits',{}).get(field,'').split(';')
            for pos,name in enumerate(tags.get(field,'').split(';')):
                name=name.strip()
                if not name:continue
                mbid=ids[pos].strip().lower() if pos<len(ids) and tags.get(field)==item.get('original',{}).get(field) else ''
                yield item['path'],field,pos,name,mbid


def suggestions(c,data):
    subjects={(name,mbid) for _,_,_,name,mbid in credits(data)}
    if not subjects:return []
    names,labels,external,links=defaultdict(set),{},defaultdict(set),defaultdict(set)
    for person,name,alias in c.execute("""SELECT p.id,p.name,a.name FROM contributors p
            LEFT JOIN aliases a ON a.person=p.id"""):
        labels[person]=name
        for label in (name,alias):
            if label:names[fold(label)].add(person)
    for person,ext in c.execute("""SELECT person,mbid FROM contributor_links UNION
            SELECT entity,external_id FROM external_links WHERE kind='artist' AND provider='MusicBrainz'
            AND state IN ('manual','automatic')"""):
        external[ext.lower()].add(person)
        links[person].add(ext.lower())
    decisions=data.get('people',{})
    output=[]
    for name,mbid in sorted(subjects):
        token=identity('choice',name,mbid)
        exact=names.get(fold(name),set())
        linked=external.get(mbid,set()) if mbid else set()
        pool=exact|linked
        auto=next(iter(linked or exact),'') if len(linked or exact)==1 else ''
        if auto and (auto not in labels or mbid and (links[auto]-{mbid} or linked and exact and auto not in exact)):
            auto=''
        if not pool:
            for label in get_close_matches(fold(name),names,n=4,cutoff=.82):
                pool.update(names[label])
        chosen=decisions.get(token,{})
        selected=chosen.get('id',auto or ('' if pool else 'new'))
        if selected!='new' and (selected not in pool or selected not in labels):selected=''
        output.append(dict(token=token,name=name,mbid=mbid,selected=selected,
            alias=bool(chosen.get('alias')),options=[dict(id=p,name=labels[p],mbid=sorted(links[p])) for p in sorted(pool) if p in labels]))
    return output


def bindings(c,data):
    decisions={r['token']:r for r in suggestions(c,data)}
    bound=defaultdict(dict)
    for path,field,pos,name,mbid in credits(data):
        row=decisions[identity('choice',name,mbid)]
        if not row['selected']:
            raise ValueError('Rozhodněte o identitě interpreta: '+name)
        person=row['selected']
        if person=='new':
            if row['options']:
                person=identity('new-credit',data['draft_key'],row['token'])
            else:
                person=identity('artist-mbid',mbid) if mbid else identity('artist',fold(name))
        bound[path][field+':'+str(pos)]=dict(person=person,name=name,alias=row['alias'],new=row['selected']=='new')
    return dict(bound)
