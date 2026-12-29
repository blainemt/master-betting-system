"""Refresh every supported event, including previously rejected easy props. GET only."""
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
import json
import urllib.request
import sys
sys.dont_write_bytecode=True
ROOT=Path('/workspace/master-betting');BASE=ROOT/'research/codex_nov4_safe';CAP=BASE/'capture'
def save(p,d):p.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')
def main():
    CAP.mkdir(exist_ok=True)
    auth={};exec(open(ROOT/'research/live_snipe/nov2/k3/place_live.py').read().split('from datetime')[0],auth)
    receipts=[]
    def get(path):
        at=datetime.now(timezone.utc).isoformat();s,d=auth['req']('GET',path)
        receipts.append(dict(method='GET',path=path,status=s,captured_at=at));assert s==200,(path,s)
        return d,at
    col,at=get('/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R')
    assoc={e['ticker']:e for e in col['multivariate_contract']['associated_events']}
    supported={'KXNBAPTS','KXNBAREB','KXNBAAST','KXNBAPTSPROT','KXNBAREBPROT','KXNBAASTPROT',
       'KXNBAGAME','KXNBASPREAD','KXNBATOTAL','KXNBATEAMTOTAL','KXNHLPTS','KXNHLSOG',
       'KXNHLSHOTS','KXNHLGAME','KXNHLSPREAD','KXNHLTOTAL','KXNHLTEAMTOTAL'}
    events=sorted(e for e in assoc if '26NOV04' in e and e.split('-')[0] in supported)
    def pull(e):
        out=[];cursor=''
        while True:
            q=dict(event_ticker=e,limit=1000)
            if cursor:q['cursor']=cursor
            d,t=get('/trade-api/v2/markets?'+urlencode(q))
            for m in d['markets']:
                assert m['event_ticker']==e
                out.append(dict(m,_capture_utc=t,_combo_rules=assoc[e]))
            cursor=d.get('cursor')
            if not cursor:return out
    with ThreadPoolExecutor(max_workers=4) as pool:markets=[m for group in pool.map(pull,events) for m in group]
    save(CAP/'final_collection.json',col);save(CAP/'final_markets.json',markets);save(CAP/'final_receipts.json',receipts)
    def public(job):
        name,url=job
        with urllib.request.urlopen(url,timeout=30) as f:d=json.load(f)
        save(CAP/name,dict(captured_at=datetime.now(timezone.utc).isoformat(),url=url,payload=d))
    jobs=[]
    for sport,path in [('nba','basketball/nba'),('nhl','hockey/nhl')]:
        jobs.extend([(f'espn_{sport}.json',f'https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates=20261104&limit=1000'),
                     (f'injuries_{sport}.json',f'https://site.api.espn.com/apis/site/v2/sports/{path}/injuries?limit=1000')])
    with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(public,jobs))
    print('Full fresh GET capture',len(events),'events',len(markets),'markets',flush=True)
if __name__=='__main__':main()
