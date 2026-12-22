"""Allowlisted diagnostics, operator-triggered release check and listening aggregates."""
import json
import time
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from .communication import events, configure, note, error_name
import re
import shutil
from typing import Literal
from urllib.request import build_opener, Request
from fastapi import APIRouter, HTTPException, Query
from protocol.messages import VERSION
from .ambient import NoRedirect


def router(store,music,players,version):
    configure(store)
    api=APIRouter(prefix='/api/v1/system')

    @api.get('/communication')
    def communication():
        return events(store=store)

    @api.delete('/communication')
    def clear():
        return events(clear=True,store=store)

    @api.get('/overview')
    async def overview(named:bool=False):
        devices=[]
        for device in store.all('SELECT id,name FROM devices ORDER BY created,id'):
            id=device['id']
            status=players.status(id)
            devices.append({'online':status['online'],'version':getattr(players.connections.get(id),'build',None),
                            'storage_ok':status.get('storage')=='mounted','audio_error':status.get('audio')=='error'})
            if named:
                devices[-1]['name']=device['name']
        last=store.one('SELECT state,errors FROM jobs ORDER BY started DESC LIMIT 1')
        return dict(core=version,control=version,protocol=VERSION,devices=devices,
                    schema=store.one('PRAGMA user_version')['user_version'],
                    free_mb=shutil.disk_usage(store.path.parent).free//1048576,
                    root_visible=music.is_dir(),scan_errors=last['errors'] if last else None,
                    missing=store.one('SELECT count(*) n FROM unavailable')['n'])

    @api.post('/check')
    def check():
        start=time.monotonic()
        try:
            req=Request('https://api.github.com/repos/zafodtom/resoneth/releases/latest',
                        headers={'User-Agent':'Resoneth/'+version})
            with build_opener(NoRedirect()).open(req,timeout=5) as res:
                tag=json.loads(res.read(262144))['tag_name']
            if not re.fullmatch(r'v\d{1,5}\.\d{1,5}\.\d{1,5}',tag):
                raise ValueError()
            latest=tuple(map(int,tag[1:].split('.')))
            local=tuple(map(int,version.split('-')[0].split('.')))
            note('GitHub','Kontrola vydání','OK',start,200)
            return dict(tag=tag,newer=latest>local or (latest==local and '-' in version))
        except (OSError,ValueError,TypeError,KeyError) as exc:
            note('GitHub','Kontrola vydání',error_name(exc),start,getattr(exc,'code',None))
            raise HTTPException(502,'Vydání se nepodařilo ověřit') from None

    @api.get('/statistics')
    def statistics(group:Literal['artist','album','genre','device','day','month'],days:int=Query(0,ge=0,le=36500),
                   zone:str=Query('Europe/Prague',max_length=80)):
        try:
            tz=ZoneInfo(zone)
        except (ValueError,ZoneInfoNotFoundError):
            raise HTTPException(422,'Neznámé časové pásmo') from None
        expr={'artist':'t.artist','album':"t.album_artist || ' · ' || t.album",
              'genre':"COALESCE((SELECT group_concat(DISTINCT g.main) FROM track_genres tg JOIN genre_map g USING(alias) WHERE tg.track_id=t.id),t.genre)",
              'device':'d.name','day':"local_period(h.started)",
              'month':"local_period(h.started)"}[group]
        order='label DESC' if group in ('day','month') else 'seconds DESC,label'
        with store.connect() as c:
            fmt='%Y-%m-%d' if group=='day' else '%Y-%m'
            c.create_function('local_period',1,lambda ts:datetime.fromtimestamp(ts,tz).strftime(fmt))
            return [dict(row) for row in c.execute(f"""SELECT {expr} label,count(*) events,sum(max(0,h.elapsed)) seconds
                FROM history h JOIN tracks t ON t.id=h.track_id JOIN devices d ON d.id=h.device_id
                WHERE ?=0 OR h.started>=unixepoch()-?*86400
                GROUP BY label ORDER BY {order} LIMIT 100""",(days,days))]
    return api
