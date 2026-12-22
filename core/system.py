"""Allowlisted diagnostics, operator-triggered release check and listening aggregates."""
import json
import re
import shutil
from typing import Literal
from urllib.request import build_opener, Request
from fastapi import APIRouter, HTTPException, Query
from protocol.messages import VERSION
from .ambient import NoRedirect


def router(store,music,players,version):
    api=APIRouter(prefix='/api/v1/system')

    @api.get('/overview')
    async def overview():
        devices=[]
        for device in store.all('SELECT id FROM devices ORDER BY created'):
            id=device['id']
            status=players.status(id)
            devices.append({'online':status['online'],'version':getattr(players.connections.get(id),'build',None),
                            'storage_ok':status.get('storage')=='mounted','audio_error':status.get('audio')=='error'})
        last=store.one('SELECT state,errors FROM jobs ORDER BY started DESC LIMIT 1')
        return dict(core=version,control=version,protocol=VERSION,devices=devices,
                    schema=store.one('PRAGMA user_version')['user_version'],
                    free_mb=shutil.disk_usage(store.path.parent).free//1048576,
                    root_visible=music.is_dir(),scan_errors=last['errors'] if last else None,
                    missing=store.one('SELECT count(*) n FROM unavailable')['n'])

    @api.post('/check')
    def check():
        try:
            req=Request('https://api.github.com/repos/zafodtom/resoneth/releases/latest',
                        headers={'User-Agent':'Resoneth/'+version})
            with build_opener(NoRedirect()).open(req,timeout=5) as res:
                tag=json.loads(res.read(262144))['tag_name']
            if not re.fullmatch(r'v\d{1,5}\.\d{1,5}\.\d{1,5}',tag):
                raise ValueError()
            latest=tuple(map(int,tag[1:].split('.')))
            local=tuple(map(int,version.split('-')[0].split('.')))
            return dict(tag=tag,newer=latest>local or (latest==local and '-' in version))
        except (OSError,ValueError,TypeError,KeyError):
            raise HTTPException(502,'Vydání se nepodařilo ověřit') from None

    @api.get('/statistics')
    def statistics(group:Literal['artist','album','genre','device','day','month'],days:int=Query(0,ge=0,le=36500)):
        expr={'artist':'t.artist','album':"t.album_artist || ' · ' || t.album",
              'genre':"COALESCE((SELECT group_concat(DISTINCT g.main) FROM track_genres tg JOIN genre_map g USING(alias) WHERE tg.track_id=t.id),t.genre)",
              'device':'d.name','day':"date(h.started,'unixepoch')",
              'month':"strftime('%Y-%m',h.started,'unixepoch')"}[group]
        order='label DESC' if group in ('day','month') else 'seconds DESC,label'
        return store.all(f"""SELECT {expr} label,count(*) events,sum(max(0,h.elapsed)) seconds
            FROM history h JOIN tracks t ON t.id=h.track_id JOIN devices d ON d.id=h.device_id
            WHERE ?=0 OR h.started>=unixepoch()-?*86400
            GROUP BY label ORDER BY {order} LIMIT 100""",(days,days))
    return api
