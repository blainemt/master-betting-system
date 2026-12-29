"""Bounded, robots-aware HTTP transport. Deny paid odds hosts before opening."""
import json
import math
from datetime import datetime, timezone
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
UA = 'MasterBettingSnapshotRecorder/1.0 (public pregame research; read-only)'
def backoff_seconds(code, retry_after=None):
    if code == 403:
        return 21600
    try:
        seconds = float(retry_after)
    except (TypeError, ValueError):
        return 300
    return max(30, min(900, seconds)) if math.isfinite(seconds) else 300


class Client:
    def __init__(self, limit=160, opener=None, sleep=time.sleep, clock=time.monotonic, backoff=None):
        self.backoff=backoff
        self.limit=limit; self.requests=0; self.opener=opener or urllib.request.urlopen
        self.sleep=sleep; self.clock=clock; self.last={}; self.robots={}; self.cache={}; self.errors={}; self.fetched_at={}
    def _open(self,url):
        p=urllib.parse.urlsplit(url)
        if p.scheme!='https' or not p.hostname or 'odds-api' in p.hostname.lower() or 'draftkings' in p.hostname.lower():
            raise ValueError('forbidden source')
        if self.requests>=self.limit: raise RuntimeError('request budget exhausted')
        rp=self.robots.get(f'{p.scheme}://{p.netloc}')
        delay=max(2,(rp.crawl_delay(UA) or rp.crawl_delay('*') or 2) if rp else 2)
        if getattr(self,'news_spacing',False):delay=max(delay,60)
        if getattr(self,'news_spacing',False) and self.backoff is not None:
            origin=f'{p.scheme}://{p.netloc}'
            with self.backoff:
                # The recorder shares this connection; an open write transaction already holds the lock.
                if not self.backoff.in_transaction:self.backoff.execute('BEGIN IMMEDIATE')
                prev=self.backoff.execute('SELECT requested_at FROM news_host_request WHERE origin=?',(origin,)).fetchone()
                reserved=max(time.time(),prev[0]+60 if prev else 0)
                self.backoff.execute('INSERT OR REPLACE INTO news_host_request VALUES(?,?)',(origin,reserved))
            self.sleep(max(0,reserved-time.time()))
        wait=max(0,delay-(self.clock()-self.last.get(p.netloc,-1e12)))
        if wait:self.sleep(wait)
        if p.hostname=='api.elections.kalshi.com':
            # Share a conservative 2s reservation across the live recorder and alt worker.
            import fcntl, os
            from pathlib import Path
            folder=Path(os.environ.get('MB_DATA_DIR',Path(__file__).resolve().parents[1]/'data'))/'raw'
            folder.mkdir(parents=True,exist_ok=True)
            with (folder/'kalshi_http.lock').open('a+') as lock:
                fcntl.flock(lock,fcntl.LOCK_EX)
                lock.seek(0)
                try: previous=float(lock.read() or 0)
                except ValueError: previous=0
                self.sleep(max(0,previous+2-time.time()))
                lock.seek(0);lock.truncate();lock.write(str(time.time()));lock.flush()
        self.last[p.netloc]=self.clock();self.requests+=1
        with self.opener(urllib.request.Request(url,headers={'User-Agent':UA}),timeout=12) as r:
            body=r.read(64*1024*1024+1)
        if len(body)>64*1024*1024:raise ValueError('response too large')
        return body
    def block(self,origin,code,retry_after=None):
        self.errors[origin]=f'blocked HTTP {code}'
        if self.backoff is not None:
            # 403 = real block: 6h. 429 = bounded Retry-After, default 5m.
            self.backoff.execute('INSERT OR REPLACE INTO http_backoff VALUES(?,?)',(origin,time.time()+backoff_seconds(code,retry_after)))
            self.backoff.commit()
    def get(self,url):
        if url in self.cache:return self.cache[url]
        p=urllib.parse.urlsplit(url); origin=f'{p.scheme}://{p.netloc}'
        if self.backoff is not None:
            blocked=self.backoff.execute('SELECT blocked_until FROM http_backoff WHERE origin=?',(origin,)).fetchone()
            if blocked and blocked[0]>time.time():raise RuntimeError('source on HTTP backoff')
        if origin in self.errors:raise RuntimeError(self.errors[origin])
        if origin not in self.robots:
            rp=urllib.robotparser.RobotFileParser()
            try:rp.parse(self._open(origin+'/robots.txt').decode('utf-8','replace').splitlines())
            except urllib.error.HTTPError as e:
                if e.code==429:
                    self.block(origin,e.code,e.headers.get('Retry-After') if e.headers is not None else None)
                    raise
                if 400<=e.code<500:rp.parse([])  # incl. 403: ESPN serves 403 for robots.txt but 200 for the API  # RFC 9309 2.3.1.3: robots 4xx = unavailable = allow
                else:
                    self.errors[origin]=f'robots unavailable HTTP {e.code}'
                    raise RuntimeError(self.errors[origin]) from e
            self.robots[origin]=rp
        if not self.robots[origin].can_fetch(UA,url):raise RuntimeError('robots disallows URL')
        for attempt in range(2):
            try:
                body=self._open(url);self.cache[url]=body;self.fetched_at[url]=datetime.now(timezone.utc).isoformat();return body
            except urllib.error.HTTPError as e:
                if e.code in (403,429):
                    self.block(origin,e.code,e.headers.get('Retry-After') if e.headers is not None else None)
                    raise
                if e.code<500:raise
                if attempt:raise
                self.sleep(2**(attempt+1))
            except (TimeoutError,OSError):
                if attempt:raise
                self.sleep(2**(attempt+1))
    def json(self,url):return json.loads(self.get(url))
