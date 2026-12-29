#!/usr/bin/env python3
"""Round 138: public read-only schedule and NBA winner event-list receipts."""
import datetime as dt, gzip, hashlib, json, sys, urllib.parse, urllib.request
from pathlib import Path
H=Path(__file__).resolve().parent
BASE='https://api.elections.kalshi.com/trade-api/v2/events?'
def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
def get(url):
    record={'url':url,'start_utc':now()}
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0','Accept':'application/json'})
        with urllib.request.urlopen(req,timeout=12) as r:
            body=r.read(5000001); record['status']=r.status
        if len(body)>5000000: raise ValueError('response exceeds 5 MB')
        record['body_sha256']=hashlib.sha256(body).hexdigest()
        record['body']=json.loads(body)
    except Exception as e:
        record['error']=str(type(e).__name__)+': '+str(e)[:200]
    record['end_utc']=now()
    return record
def capture(which):
    path=H/(which+'.json.gz')
    if path.exists(): raise SystemExit('capture exists')
    reads=[]; errors=[]
    if which=='pass1':
        reads.append(get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261201&limit=1000'))
        if 'error' in reads[-1]: errors.append('schedule failed')
    cursor=''; seen=set(); finished=False
    for _ in range(10):
        q={'series_ticker':'KXNBAGAME','status':'open','with_nested_markets':'true','limit':200}
        if cursor:q['cursor']=cursor
        r=get(BASE+urllib.parse.urlencode(q)); reads.append(r)
        if 'error' in r: errors.append('market request failed'); break
        data=r['body']; cursor=data.get('cursor') or ''
        if not isinstance(data.get('events'),list): errors.append('invalid events response');break
        if not cursor: finished=True;break
        if cursor in seen: errors.append('repeated cursor');break
        seen.add(cursor)
    if not finished: errors.append('incomplete pagination')
    obj={'pass':which,'completed_utc':now(),'reads':reads,'errors':errors,'prereg_sha256':hashlib.sha256((H/'PREREG.md').read_bytes()).hexdigest()}
    raw=json.dumps(obj,sort_keys=True,separators=(',',':')).encode()
    with path.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as g:g.write(raw)
    print(json.dumps({'pass':which,'complete_utc':obj['completed_utc'],'reads':len(reads),'errors':errors,'bytes_compressed':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}))
if __name__=='__main__':
    if len(sys.argv)!=2 or sys.argv[1] not in ('pass1','pass2'): raise SystemExit('choose pass1 or pass2')
    if sys.argv[1]=='pass2':
        with gzip.open(H/'pass1.json.gz','rt') as f: p=json.load(f)
        if (dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(p['completed_utc'])).total_seconds()<60:raise SystemExit('too early')
    capture(sys.argv[1])
