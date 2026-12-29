#!/usr/bin/env python3
"""One public, GET-only snapshot for three future college dates; no outcomes."""
import datetime as dt, gzip, hashlib, importlib.util, json, math, sys, urllib.parse
from pathlib import Path
sys.dont_write_bytecode = True
H = Path(__file__).resolve().parent
ROOT = H.parents[2]
spec = importlib.util.spec_from_file_location('r790', ROOT/'round_790'/'capture.py')
r = importlib.util.module_from_spec(spec); spec.loader.exec_module(r)
s = r.s
DATES = [dt.date(2026,12,d) for d in (2,3,4)]
SERIES = ('KXNCAAMBSPREAD','KXNCAAMBGAME')

def put(path, obj):
    with path.open('x') as f:
        json.dump(obj,f,indent=2,sort_keys=True,allow_nan=False); f.write('\n')

def value(m, field):
    try:
        v = m.get(field+'_dollars')
        v = float(v) if v is not None else float(m[field])/100
        return v if math.isfinite(v) and 0 < v < 1 else None
    except (ValueError,TypeError,KeyError): return None

def size(m, side):
    try:
        v = float(m.get(side+'_ask_size_fp',m.get(side+'_ask_size')))
        return v if math.isfinite(v) and v>0 else None
    except (ValueError,TypeError): return None

def capture():
    put(H/'claim.json', {'at_utc':s.now(),'prereg_sha256':s.sha((H/'PREREG.md').read_bytes()),'capture_sha256':s.sha((H/'capture.py').read_bytes())})
    reads=[]; errors=[]; cohorts={}; inventories={}
    try:
        schedules={}
        for day in DATES:
            url='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':day.strftime('%Y%m%d'),'limit':1000,'groups':50})
            z=s.get(url); reads.append(z); schedules[day]=s.body(z)['events']
        for series in SERIES:
            events=[]; cursor=''; seen=set(); complete=False
            for _ in range(10):
                q={'series_ticker':series,'status':'open','with_nested_markets':'true','limit':200}
                if cursor:q['cursor']=cursor
                z=s.get(s.BASE+'events?'+urllib.parse.urlencode(q));reads.append(z); obj=s.body(z)
                if not isinstance(obj.get('events'),list):raise ValueError('missing_events')
                events.extend(obj['events']); cursor=obj.get('cursor') or ''
                if not cursor:complete=True;break
                if cursor in seen:raise ValueError('cursor_loop')
                seen.add(cursor)
            if not complete:raise ValueError('incomplete_pagination')
            inventories[series]=events
        cutoff=dt.datetime.fromisoformat(reads[-1]['end'])
        markets={m.get('ticker'):m for e in inventories[SERIES[0]] for m in e.get('markets',[])}
        for day in DATES:
            r.DATE=day
            rows,counts=r.select(schedules[day],inventories[SERIES[0]],inventories[SERIES[1]],cutoff)
            output=[]
            for row in rows:
                m=markets[row['spread']['ticker']]; mid=(row['moneyline']['bid']+row['moneyline']['ask'])/2; k=row['spread']['strike']
                prices={side:{'ask':value(m,side+'_ask'),'ask_size':size(m,side)} for side in ('yes','no')}
                forecasts={str(a):max(.01,min(.99,mid*math.exp(-a*k))) for a in (.02,.06)}
                sides={}
                for side in ('yes','no'):
                    q=prices[side]['ask']; depth=prices[side]['ask_size']
                    if q is None or depth is None: continue
                    sides[side]={'ask':q,'ask_size':depth,'scenario':{a:{'p':p if side=='yes' else 1-p,'screen':(p if side=='yes' else 1-p)>=q+.07*q*(1-q)+.05} for a,p in forecasts.items()}}
                row['sides']=sides;row['cutoff_utc']=cutoff.isoformat();output.append(row)
            counts['eligible_yes']=sum('yes' in z['sides'] for z in output)
            counts['eligible_no']=sum('no' in z['sides'] for z in output)
            cohorts[str(day)]={'counts':counts,'games':output}
    except Exception as e: errors.append((type(e).__name__+': '+str(e))[:300]);cohorts={}
    receipt={'reads':reads,'prereg_sha256':s.sha((H/'PREREG.md').read_bytes()),'capture_sha256':s.sha((H/'capture.py').read_bytes()),'r790_sha256':s.sha((ROOT/'round_790'/'capture.py').read_bytes()),'selector_sha256':s.sha((ROOT/'round_223'/'selector.py').read_bytes())}
    with (H/'receipt.json.gz').open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(json.dumps(receipt,sort_keys=True,separators=(',',':')).encode())
    result={'cohorts':cohorts,'errors':errors,'receipt_sha256':s.sha((H/'receipt.json.gz').read_bytes()),'status':'WAITING' if cohorts and not errors else 'COVERAGE_FAILURE'}
    put(H/'cohort.json',result)
    print(json.dumps({'counts':{k:v['counts'] for k,v in cohorts.items()},'errors':errors,'status':result['status']},sort_keys=True))
if __name__=='__main__':capture()
