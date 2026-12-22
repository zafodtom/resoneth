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

    def __init__(self, adapters, rates, clock=monotonic, cache_ttl=None, cache_size=128):
        self.adapters = dict(adapters)
        self.rates = dict(rates)
        if any(self.rates.get(name, 0) <= 0 for name in self.adapters):
            raise ValueError('Positive provider rate required')
        self.clock = clock
        self.lock = Lock()
        self.next = {}
        self.failures = {}
        self.cooldown = {}
        self.active = set()
        self.disabled = set()
        self.cache = OrderedDict()
        self.cache_ttl = dict(cache_ttl or {})
        self.cache_size = max(0, min(1024, cache_size))

    def attempt(self, name, operation, query):
        with self.lock:
            now = self.clock()
            key = (name, operation, json.dumps(query, sort_keys=True))
            cached = self.cache.get(key)
            if cached and cached[0] > now:
                self.cache.move_to_end(key)
                return cached[1]
            self.cache.pop(key, None)
            if name in self.disabled:
                return Result('disabled')
            wait = max(self.next.get(name, 0), self.cooldown.get(name, 0)) - now
            if wait > 0 or name in self.active:
                return Result('waiting', retry=max(1, wait))
            self.active.add(name)
            self.next[name] = now + 60 / self.rates[name]
        try:
            result = self.adapters[name](operation, query)
            if not isinstance(result, Result) or result.state not in (
                    'ready', 'missing', 'review', 'temporary', 'invalid', 'auth'):
                result = Result('invalid')
        except (OSError, ValueError):
            result = Result('temporary')
        except BaseException:
            with self.lock:
                self.active.discard(name)
            raise
        with self.lock:
            self.active.discard(name)
            if result.state in ('temporary', 'invalid'):
                count = self.failures.get(name, 0) + 1
                self.failures[name] = count
                delay = max(self.delays[min(count-1, len(self.delays)-1)], result.retry)
                self.cooldown[name] = self.clock() + delay
                return Result(result.state, retry=delay)
            if result.state == 'auth':
                self.disabled.add(name)
            else:
                self.failures.pop(name, None)
                self.cooldown.pop(name, None)
                ttl = self.cache_ttl.get(name, 0)
                if ttl > 0 and self.cache_size and result.state in ('ready', 'missing'):
                    self.cache[key] = (self.clock() + ttl, result)
                    while len(self.cache) > self.cache_size:
                        self.cache.popitem(last=False)
        return result

    def independent(self, requests):
        """One bounded concurrent request per provider; preserve input order."""
        requests=list(requests)
        if not requests:
            return []
        with ThreadPoolExecutor(max_workers=min(4,len(requests))) as pool:
            futures=[pool.submit(self.attempt,name,operation,query)
                     for name,operation,query in requests]
            return [(name,future.result()) for (name,_,_),future in zip(requests,futures)]

    def status(self):
        with self.lock:
            now=self.clock()
            return [dict(provider=name,disabled=name in self.disabled,
                         active=name in self.active,failures=self.failures.get(name,0),
                         retry=max(0,self.next.get(name,0)-now,self.cooldown.get(name,0)-now))
                    for name in self.adapters]

    def search(self, order, operation, query):
        """Return first validated match and outcomes; preserve review candidates."""
        outcomes = []
        for name in dict.fromkeys(order):
            if name not in self.adapters:
                continue
            result = self.attempt(name, operation, query)
            outcomes.append((name, result))
            if result.state == 'ready':
                break
        return outcomes
