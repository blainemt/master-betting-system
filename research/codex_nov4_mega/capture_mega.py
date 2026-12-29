"""Nov4 fresh GET-only capture, adapted from codex_nov4_safe/capture_safe.py.

Uses the safe capture's exclusive-create evidence writer. No authenticated
client, combo creation, RFQ, order, accept, cancel, or account access.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
import hashlib
import json
import sys
import time

sys.dont_write_bytecode = True
ROOT = Path('/workspace/master-betting')
sys.path.insert(0, str(ROOT))
import requests
from research.codex_nov4_safe.capture_safe import save

BASE = ROOT/'research/codex_nov4_mega'
CAP = BASE/'capture'
API = 'https://api.elections.kalshi.com'
SPORTS = {'nba':'basketball/nba', 'nhl':'hockey/nhl',
          'cbb':'basketball/mens-college-basketball',
          'wbb':'basketball/womens-college-basketball',
          'cfb':'football/college-football', 'nfl':'football/nfl'}

def main():
    CAP.mkdir(exist_ok=True)
    save(BASE/'protected_before.json', {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
         for folder in ('data/lists','data/real_bets') for p in (ROOT/folder).rglob('*') if p.is_file()})
    receipts=[]
    def get(url):
        assert url.startswith(('https://api.elections.kalshi.com/trade-api/v2/',
                               'https://site.api.espn.com/'))
        for attempt in range(4):
            at=datetime.now(timezone.utc).isoformat()
            try:
                r=requests.get(url,timeout=40)
                receipts.append(dict(method='GET',url=url,status=r.status_code,captured_at=at))
                r.raise_for_status()
                return r.json(),at
            except requests.RequestException:
                if attempt==3:raise
                time.sleep(1+attempt)
    col,at=get(API+'/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R')
    save(CAP/'collection.json',dict(captured_at=at,payload=col))
    assoc={r['ticker']:r for r in col['multivariate_contract']['associated_events']}
    prefixes=('KXNBA','KXNHL','KXNCAAMB','KXNCAAWB','KXNCAAF','KXNFL')
    events=sorted(e for e in assoc if '26NOV04' in e and e.startswith(prefixes))
    def pull(e):
        out=[];cursor=''
        while True:
            q=dict(event_ticker=e,limit=1000)
            if cursor:q['cursor']=cursor
            d,t=get(API+'/trade-api/v2/markets?'+urlencode(q))
            for m in d['markets']:
                assert m['event_ticker']==e
                out.append(dict(m,_capture_utc=t,_combo_rules=assoc[e]))
            cursor=d.get('cursor')
            if not cursor:return out
    with ThreadPoolExecutor(max_workers=5) as pool:
        markets=[m for group in pool.map(pull,events) for m in group]
    save(CAP/'markets.json',markets)
    def public(job):
        name,url=job;d,t=get(url)
        save(CAP/name,dict(captured_at=t,url=url,payload=d))
    jobs=[]
    for sport,path in SPORTS.items():
        jobs.append((f'espn_{sport}.json',f'https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates=20261104&limit=1000'))
        if sport in ('nba','nhl'):
            jobs.append((f'injuries_{sport}.json',f'https://site.api.espn.com/apis/site/v2/sports/{path}/injuries?limit=1000'))
    with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(public,jobs))
    save(CAP/'receipts.json',receipts)
    print(json.dumps(dict(events=len(events),markets=len(markets),get_requests=len(receipts),
                         collection_size_max=col['multivariate_contract']['size_max']),indent=2),flush=True)

if __name__=='__main__':main()
