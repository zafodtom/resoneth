"""Nonblocking provider selection; adapters own transport and response validation."""
from dataclasses import dataclass
from collections import OrderedDict
import json
from threading import Lock
from concurrent.futures import ThreadPoolExecutor
from time import monotonic

@dataclass(frozen=True)
class Result:
    state: str
    value: object = None
    retry: float = 0

class MetadataManager:
    delays = (15, 30, 120, 300, 900)

    def __init__(self, adapters, rates, clock=monotonic, cache_ttl=None, cache_size=128, parallel_search=False):
        self.parallel_search = parallel_search
        self.configured = dict(adapters)
        self.adapters = dict(adapters)
        self.rates = dict(rates)
        if any(self.rates.get(name, 0) <= 0 for name in self.adapters):
            raise ValueError('Positive provider rate required')
        self.clock = clock
        self.lock = Lock()
        self.next = {}
        self.manual_until = {}
        self.failures = {}
        self.cooldown = {}
        self.active = set()
        self.disabled = set()
        self.cache = OrderedDict()
        self.cache_ttl = dict(cache_ttl or {})
        self.cache_size = max(0, min(1024, cache_size))

    def set_enabled(self, store, name, enabled):
        """Switch configured optional services only, without exposing credentials."""
        with self.lock:
            if name in self.active:
                return False
            if name not in self.configured or name not in ('MusicBrainz','Discogs','TheAudioDB','iTunes'):
                raise ValueError('Unknown optional provider')
            key='provider-disabled:'+name
            if enabled and name=='MusicBrainz':
                store.execute("INSERT OR REPLACE INTO settings VALUES(?,'0')",(key,))
            elif enabled:
                store.execute("DELETE FROM settings WHERE key=?",(key,))
            else:
                store.execute("INSERT OR REPLACE INTO settings VALUES(?,'1')",(key,))
            selected=set(self.adapters)
            if enabled:
                selected.add(name)
            else:
                selected.discard(name)
            self.adapters={k:v for k,v in self.configured.items() if k in selected}
            for entry in list(self.cache):
                if entry[0]==name:
                    self.cache.pop(entry)
            return True

    def attempt(self, name, operation, query, background=False):
        with self.lock:
            adapter=self.adapters.get(name)
            if not adapter or (name in self.disabled and operation!='test'):
                return Result('disabled')
            now = self.clock()
            key = (name, operation, json.dumps(query, sort_keys=True))
            cached = self.cache.get(key)
            if cached and cached[0] > now:
                self.cache.move_to_end(key)
                return cached[1]
            self.cache.pop(key, None)
            wait = max(self.next.get(name, 0), self.cooldown.get(name, 0)) - now
            if background:
                wait=max(wait,self.manual_until.get(name,0)-now)
            if wait > 0 or name in self.active:
                if not background:
                    # Reserve one short retry window without bypassing upstream limits.
                    self.manual_until[name]=now+max(1,wait)+3
                return Result('waiting', retry=max(1, wait))
            self.manual_until.pop(name,None)
            self.active.add(name)
            self.next[name] = now + 60 / self.rates[name]
        try:
            result = adapter(operation, query)
            if not isinstance(result, Result) or result.state not in (
                    'ready', 'missing', 'review', 'temporary', 'invalid', 'auth', 'waiting'):
                result = Result('invalid')
        except (OSError, ValueError):
            result = Result('temporary')
        except (TypeError, KeyError, AttributeError, IndexError, OverflowError):
            result = Result('invalid')
        except BaseException:
            with self.lock:
                self.active.discard(name)
            raise
        with self.lock:
            self.active.discard(name)
            if result.state=='waiting':
                self.next[name]=max(self.next[name],self.clock()+result.retry)
                return result
            if result.state in ('temporary', 'invalid'):
                count = self.failures.get(name, 0) + 1
                self.failures[name] = count
                delay = max(self.delays[min(count-1, len(self.delays)-1)], result.retry)
                self.cooldown[name] = self.clock() + delay
                return Result(result.state, retry=delay)
            if result.state == 'auth':
                self.disabled.add(name)
            else:
                if operation=='test' and result.state=='ready':
                    self.disabled.discard(name)
                self.failures.pop(name, None)
                self.cooldown.pop(name, None)
                ttl = self.cache_ttl.get(name, 0)
                if ttl > 0 and self.cache_size and result.state in ('ready', 'missing'):
                    self.cache[key] = (self.clock() + ttl, result)
                    while len(self.cache) > self.cache_size:
                        self.cache.popitem(last=False)
        return result

    def independent(self, requests, background=False):
        """One bounded concurrent request per provider; preserve input order."""
        requests=list(requests)
        if not requests:
            return []
        with ThreadPoolExecutor(max_workers=min(4,len(requests))) as pool:
            futures=[pool.submit(self.attempt,name,operation,query,background)
                     for name,operation,query in requests]
            return [(name,future.result()) for (name,_,_),future in zip(requests,futures)]

    def status(self):
        with self.lock:
            now=self.clock()
            return [dict(provider=name,disabled=name in self.disabled,
                         active=name in self.active,failures=self.failures.get(name,0),
                         retry=max(0,self.next.get(name,0)-now,self.cooldown.get(name,0)-now))
                    for name in self.adapters]

    def search(self, order, operation, query, background=False):
        """Return first validated match and outcomes; preserve review candidates."""
        if operation in ('artist','album','release') and self.parallel_search:
            return self.independent(((n,operation,query) for n in dict.fromkeys(order) if n in self.adapters),background)
        outcomes = []
        for name in dict.fromkeys(order):
            if name not in self.adapters:
                continue
            result = self.attempt(name, operation, query, background)
            outcomes.append((name, result))
            if result.state == 'ready':
                break
        return outcomes
