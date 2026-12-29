#!/usr/bin/env python3
"""Bounded, public GET-only observer. Never submits transactions or RFQs."""
import argparse,base64,concurrent.futures,datetime as dt,gzip,hashlib,json,urllib.error,urllib.parse,urllib.request
from pathlib import Path
R=Path(__file__).resolve().parent
BASE='https://api.elections.kalshi.com/trade-api/v2/markets/'
FIRST=dt.datetime(2026,12,2,0,0,tzinfo=dt.timezone.utc)
SLOT=dt.datetime(2026,12,2,3,30,tzinfo=dt.timezone.utc)
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw): return None
OPENER=urllib.request.build_opener(NoRedirect)
def now(): return dt.datetime.now(dt.timezone.utc)
def fetch(task):
    ticker,suffix=task; u=BASE+urllib.parse.quote(ticker,safe='')+suffix
    x={'ticker':ticker,'endpoint':suffix or 'market','url':u,'start':now().isoformat()}
    try:
        req=urllib.request.Request(u,headers={'Accept':'application/json','User-Agent':'cashout-research-public-get/1'},method='GET')
        with OPENER.open(req,timeout=5) as r:
            x['http_status']=r.status; raw=r.read(2000001)
        if len(raw)>2000000: x['error']='response_too_large'
        else: x.update(sha256=hashlib.sha256(raw).hexdigest(),body_base64=base64.b64encode(raw).decode())
    except urllib.error.HTTPError as e: x.update(http_status=e.code,error='http_error')
    except (urllib.error.URLError,TimeoutError,OSError) as e: x['error']=type(e).__name__
    finally: x['end']=now().isoformat()
    return x
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('phase',choices=('baseline','slot')); args=ap.parse_args()
    out=R/('capture_'+args.phase+'.json.gz'); current=now()
    if out.exists(): raise SystemExit('refusing overwrite')
    if args.phase=='baseline' and current>=FIRST: raise SystemExit('baseline too late, no requests')
    if args.phase=='slot' and current<SLOT: raise SystemExit('slot too early, no requests')
    roster=json.loads((R/'roster.json').read_text())
    results={'phase':args.phase,'started_utc':current.isoformat(),'prereg_commit':'efbc67567','roster_commit':'693fa9513','roster_sha256':hashlib.sha256((R/'roster.json').read_bytes()).hexdigest(),'frames':[],'status':'capturing'}
    if args.phase=='slot' and current>SLOT+dt.timedelta(seconds=10): results['status']='missed'
    else:
        for candidate in roster['roster']:
            if args.phase=='baseline' and now()>=FIRST:
                results['status']='stopped_at_tip'; break
            tickers=[candidate['ticker']]+[l['ticker'] for l in candidate['legs']]
            suffixes=('/orderbook',) if args.phase=='baseline' else ('','/orderbook')
            tasks=[(t,s) for t in tickers for s in suffixes]
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool: reads=list(pool.map(fetch,tasks))
            times=[dt.datetime.fromisoformat(r[k]) for r in reads for k in ('start','end')]
            results['frames'].append({'ticker':candidate['ticker'],'reads':reads,'skew_s':(max(times)-min(times)).total_seconds(),'completed_before_first_tip':max(times)<FIRST})
        if results['status']=='capturing': results['status']='complete'
    results['ended_utc']=now().isoformat()
    with out.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z: z.write(json.dumps(results,sort_keys=True,separators=(',',':')).encode())
    print(json.dumps({'status':results['status'],'frames':len(results['frames']),'reads':sum(len(f['reads']) for f in results['frames']),'good_http':sum(r.get('http_status')==200 for f in results['frames'] for r in f['reads']),'path':str(out)}))
if __name__=='__main__':main()
