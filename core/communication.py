"""Bounded privacy-safe communication diagnostics, persisted by Core."""
from collections import deque
from datetime import timezone
from email.utils import parsedate_to_datetime
import json
import re
import socket
import sqlite3
import ssl
import threading
import time
from urllib.error import HTTPError, URLError

from fastapi import HTTPException

_events = deque(maxlen=250)
_lock = threading.Lock()
_counter = 0
_store = None


def configure(store):
    """Keep a bounded, privacy-safe communication history across Core restarts."""
    global _store
    if store is None:
        _store = None
        return
    store.execute("""CREATE TABLE IF NOT EXISTS communication_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL, service TEXT NOT NULL,
        operation TEXT NOT NULL, outcome TEXT NOT NULL, status INTEGER, retry REAL NOT NULL,
        ms INTEGER)""")
    if not any(r['name']=='meta' for r in store.all('PRAGMA table_info(communication_events)')):
        store.execute("ALTER TABLE communication_events ADD COLUMN meta TEXT NOT NULL DEFAULT '{}'")
    store.execute("DELETE FROM communication_events WHERE id NOT IN (SELECT id FROM communication_events ORDER BY id DESC LIMIT 1000)")
    _store = store


def safe_metadata(headers,agent):
    fields={}
    if headers is not None:
        for name in ('Retry-After','X-Discogs-Ratelimit','X-Discogs-Ratelimit-Used','X-Discogs-Ratelimit-Remaining'):
            value=str(headers.get(name,'')).strip()
            if re.fullmatch('[0-9]{1,10}',value):
                fields[name]=int(value)
    product=(agent or '').partition(' ')[0]
    if re.fullmatch(r'Resoneth/[0-9.]{1,16}',product):
        fields['User-Agent']=product
    return fields


def note(service, operation, outcome, start=None, status=None, retry=0, headers=None, agent=None):
    global _counter
    with _lock:
        _counter += 1
        entry=dict(meta=safe_metadata(headers,agent),id=_counter, at=time.time(), service=service, operation=operation,
                   outcome=outcome, status=status, retry=retry,
                   ms=round(1000*(time.monotonic()-start)) if start is not None else None)
        _events.appendleft(entry)
        if _store is not None:
            try:
                _store.execute("INSERT INTO communication_events(at,service,operation,outcome,status,retry,ms,meta) VALUES(?,?,?,?,?,?,?,?)",
                               (entry['at'],service,operation,outcome,status,retry,entry['ms'],json.dumps(entry['meta'])))
                _store.execute("DELETE FROM communication_events WHERE id NOT IN (SELECT id FROM communication_events ORDER BY id DESC LIMIT 1000)")
            except (OSError,sqlite3.Error):
                pass


def events(clear=False, store=None):
    with _lock:
        target=store or _store
        if clear:
            _events.clear()
            if target is not None:
                target.execute('DELETE FROM communication_events')
                return []
        if target is not None:
            rows=target.all('SELECT id,at,service,operation,outcome,status,retry,ms,meta FROM communication_events ORDER BY id DESC LIMIT 250')
            for row in rows:
                row['meta']=json.loads(row['meta'])
            return rows
        return list(_events)


def delay_for(value):
    value = (value or '').strip()
    if value.isascii() and value.isdigit() and len(value)<=10:
        return max(1,int(value))
    try:
        resume = parsedate_to_datetime(value)
        if resume.tzinfo is None:
            resume = resume.replace(tzinfo=timezone.utc)
        return max(1,int(resume.timestamp()-time.time())+1)
    except (ValueError,TypeError,OverflowError,OSError):
        return 60


def error_name(exc):
    if isinstance(exc,HTTPError):
        return {400:'Neplatný požadavek',401:'Neautorizováno',403:'Přístup odmítnut',
                404:'Nenalezeno',429:'Limit požadavků',503:'Služba nedostupná'}.get(exc.code,'Chyba HTTP')
    reason = exc.reason if isinstance(exc,URLError) else exc
    if isinstance(reason,socket.gaierror):
        return 'DNS'
    if isinstance(reason,ssl.SSLError):
        return 'TLS'
    if isinstance(reason,TimeoutError):
        return 'Vypršel časový limit'
    if isinstance(reason,ConnectionRefusedError):
        return 'Spojení odmítnuto'
    if isinstance(reason,ValueError):
        return 'Neplatná nebo příliš velká odpověď'
    return 'Chyba spojení'


class Temporary(HTTPException):
    def __init__(self, service, reason, retry, deferred=False):
        self.deferred=deferred
        self.retry = max(1,int(retry))
        super().__init__(503,f'{service} · {reason}. Další pokus nejdříve za {self.retry} s.',
                         headers={'Retry-After':str(self.retry)})
