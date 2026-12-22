"""Ephemeral diagnostics. Only fixed labels and numeric timings are recorded."""
from collections import deque
from datetime import timezone
from email.utils import parsedate_to_datetime
import socket
import ssl
import threading
import time
from urllib.error import HTTPError, URLError

from fastapi import HTTPException

_events = deque(maxlen=250)
_lock = threading.Lock()
_counter = 0


def note(service, operation, outcome, start=None, status=None, retry=0):
    global _counter
    with _lock:
        _counter += 1
        _events.appendleft(dict(id=_counter, at=time.time(), service=service, operation=operation,
                                outcome=outcome, status=status, retry=retry,
                                ms=round(1000*(time.monotonic()-start)) if start is not None else None))


def events(clear=False):
    with _lock:
        if clear:
            _events.clear()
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
    def __init__(self, service, reason, retry):
        self.retry = max(1,int(retry))
        super().__init__(503,f'{service} · {reason}. Další pokus nejdříve za {self.retry} s.',
                         headers={'Retry-After':str(self.retry)})
