#!/usr/bin/env python3
"""Public GET-only paper observer for one frozen NBA combo. No credentials."""
import argparse, base64, concurrent.futures, datetime as dt, gzip, hashlib, json, subprocess, urllib.error, urllib.parse, urllib.request
from pathlib import Path
R = Path(__file__).resolve().parent
BASE = 'https://api.elections.kalshi.com/trade-api/v2/markets/'
COMBO = 'KXMVECROSSCATEGORY-S202624XNVPQ2NJ5NBQGR-C4XQZT2RX'
LEGS = ['KXNBAGAME-26DEC01LACPHX-PHX','KXNBAGAME-26DEC01MEMPHI-PHI','KXNBAGAME-26DEC01MINPOR-POR','KXNBAGAME-26DEC01NYKCHI-NYK','KXNBAGAME-26DEC01TORHOU-HOU','KXNBAGAME-26DEC01UTAGSW-GSW','KXNBASPREAD-26DEC01ATLMIA-ATL9']
SLOT = dt.datetime(2026, 12, 2, 3, 30, tzinfo=dt.timezone.utc)
FIRST = dt.datetime(2026, 12, 2, 0, 0, tzinfo=dt.timezone.utc)
REG = '4783ae06b'
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs): return None
OPENER = urllib.request.build_opener(NoRedirect)
def now(): return dt.datetime.now(dt.timezone.utc)
def fetch(task):
    ticker, suffix = task
    u = BASE + urllib.parse.quote(ticker, safe='') + suffix
    rec = {'ticker':ticker, 'endpoint':suffix or 'market', 'url':u, 'start':now().isoformat()}
    try:
        req = urllib.request.Request(u, headers={'Accept':'application/json','User-Agent':'paper-cashout-observer/1'}, method='GET')
        with OPENER.open(req,timeout=8) as response:
            rec['http_status'] = response.status
            raw = response.read(2_000_001)
        if len(raw)>2_000_000: rec['error']='response_too_large'
        else:
            rec['sha256']=hashlib.sha256(raw).hexdigest()
            rec['body_base64']=base64.b64encode(raw).decode('ascii')
    except urllib.error.HTTPError as exc: rec.update(http_status=exc.code,error='http_error')
    except (urllib.error.URLError, TimeoutError, OSError) as exc: rec['error']=type(exc).__name__
    finally: rec['end']=now().isoformat()
    return rec

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('phase',choices=('baseline','slot')); args=parser.parse_args()
    out=R / ('capture_'+args.phase+'.json.gz')
    if out.exists(): raise SystemExit('Refusing overwrite')
    stamp=now()
    if args.phase=='baseline' and stamp>=FIRST: raise SystemExit('Baseline too late; no network requests')
    if args.phase=='slot' and stamp<SLOT: raise SystemExit('Too early; no network requests')
    prereg= subprocess.check_output(['git','show',REG+':research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_139/PREREG.md'],cwd=R)
    info={'phase':args.phase,'started_utc':stamp.isoformat(),'prereg_commit':REG,'prereg_sha256':hashlib.sha256(prereg).hexdigest(),'status':'raw_capture','reads':[]}
    if args.phase=='slot' and now()>SLOT+dt.timedelta(seconds=10): info['status']='missed'
    else:
        if args.phase=='slot' and now()>SLOT+dt.timedelta(seconds=10): raise SystemExit('Slot expired during validation; no network requests')
        tasks=[(t,s) for t in [COMBO]+LEGS for s in ('','/orderbook')]
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool: info['reads']=list(pool.map(fetch,tasks))
        times=[dt.datetime.fromisoformat(x[k]) for x in info['reads'] for k in ('start','end')]
        info['whole_set_skew_seconds']=(max(times)-min(times)).total_seconds()
        info['all_before_first_nominal_tip']=max(times)<FIRST
        info['eligible_timing_only']=args.phase=='slot' and info['whole_set_skew_seconds']<=10
    info['ended_utc']=now().isoformat()
    with out.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(json.dumps(info,sort_keys=True,separators=(',',':')).encode())
    print(json.dumps({'phase':args.phase,'status':info['status'],'requests':len(info['reads']),'http_200':sum(x.get('http_status')==200 for x in info['reads']),'whole_set_skew_seconds':info.get('whole_set_skew_seconds'),'all_before_first_nominal_tip':info.get('all_before_first_nominal_tip'),'path':str(out)}))
if __name__=='__main__': main()
