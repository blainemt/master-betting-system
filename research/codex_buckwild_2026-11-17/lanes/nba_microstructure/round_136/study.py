#!/usr/bin/env python3
import collections, concurrent.futures, datetime as dt, hashlib, json, math, subprocess, urllib.parse, urllib.request
from pathlib import Path
import numpy as np
from scipy.stats import ttest_1samp
P=Path(__file__).resolve().parent
ROOT=Path('/workspace/master-betting')
for name in ('PREREG.md','COACH_PROMPTS.md'):
    assert subprocess.check_output(['git','show',f'001add502:{(P/name).relative_to(ROOT)}'],cwd=ROOT)==(P/name).read_bytes()
def sha(b):return hashlib.sha256(b).hexdigest()
a=(P.parent/'round_125/results.json').read_bytes(); b=(P.parent/'round_124/results.json').read_bytes()
d=json.loads(a); old=json.loads(b); by=collections.defaultdict(list)
for x in old['rows']:by[x['event']].append(x)
assert len(d['rows'])==d['eligible_games']==131
assert len({x['event'] for x in d['rows']})==131
excluded=collections.Counter(); selected=[]
for r in d['rows']:
    try:
        o=by[r['event']]
        if len(o)!=1:raise ValueError('source_join_nonunique')
        o=o[0];cs=r['candles']
        if len(cs)!=2 or r['date']!=o['date'] or not '2025-11-04'<=r['date']<='2026-01-28':raise ValueError('identity_or_date')
        if not o['ticker'] or not o['opposing_ticker'] or o['ticker']==o['opposing_ticker']:raise ValueError('ticker')
        ends=[cs[0]['end'],cs[1]['end'],o['first']['end'],o['second']['end']]
        if len(set(ends))!=1 or type(ends[0])!=int:raise ValueError('end_mismatch')
        for c,src in zip(cs,(o['first'],o['second'])):
            for side,s in (('yes_bid','bid'),('yes_ask','ask')):
                q=c[side]; lo,cl,hi=(float(q[k]) for k in ('low','close','high'))
                if not (all(math.isfinite(v) and .01<=v<=.99 for v in (lo,cl,hi)) and lo<=cl<=hi and abs(cl-src[s]/100)<1e-8):raise ValueError('first_close_invalid')
            if c['yes_bid']['close']>c['yes_ask']['close']:raise ValueError('first_crossed')
        selected.append({'date':r['date'],'event':r['event'],'first':cs,'tickers':[o['ticker'],o['opposing_ticker']],'end':ends[0]})
    except (KeyError,TypeError,ValueError) as e:excluded[str(e)]+=1
base='https://api.elections.kalshi.com/trade-api/v2/historical/markets/'
def fetch(task):
    event,ticker,end=task; nxt=end+60
    start=dt.datetime.now(dt.timezone.utc).isoformat(); rec={'event':event,'ticker':ticker,'end':nxt,'start_utc':start}
    try:
        url=base+urllib.parse.quote(ticker,safe='')+'/candlesticks?'+urllib.parse.urlencode({'start_ts':end,'end_ts':nxt,'period_interval':1})
        with urllib.request.urlopen(urllib.request.Request(url,headers={'Accept':'application/json','User-Agent':'nba-paper-research/136'}),timeout=12) as f:
            raw=f.read(2000001);rec['http_status']=f.status
        rec['sha256']=sha(raw)
        if len(raw)>2000000:raise ValueError('body_too_large')
        doc=json.loads(raw); candidates=[x for x in doc.get('candlesticks',[]) if x.get('end_period_ts')==nxt]
        if len(candidates)!=1:raise ValueError('missing_or_duplicate_end')
        c=candidates[0];out={'end':nxt}
        for side in ('yes_bid','yes_ask'):
            q=c[side]; vals={k:float(q[k]) for k in ('low','high','close')}
            if not all(math.isfinite(v) and .01<=v<=.99 for v in vals.values()) or not vals['low']<=vals['close']<=vals['high']:raise ValueError('invalid_ohlc')
            out[side]=vals
        if out['yes_bid']['close']>out['yes_ask']['close']:raise ValueError('next_crossed')
        rec['candle']=out
    except Exception as e:rec['error']=type(e).__name__+': '+str(e)[:100]
    rec['finish_utc']=dt.datetime.now(dt.timezone.utc).isoformat()
    return rec
requests=[(r['event'],t,r['end']) for r in selected for t in r['tickers']]
assert not (P/'receipts.jsonl').exists(), 'Refuse to overwrite receipts or retry'
receipts=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool, (P/'receipts.jsonl').open('x') as out:
    for i,rec in enumerate(pool.map(fetch,requests)):
        receipts.append(rec);out.write(json.dumps(rec,allow_nan=False)+'\n');out.flush()
        if (i+1)%40==0:print('requests',i+1,'of',len(requests),flush=True)
look={(x['event'],x['ticker']):x for x in receipts}; valid=[]
for r in selected:
    rs=[look[(r['event'],t)] for t in r['tickers']]
    if any('candle' not in x for x in rs):excluded['next_missing_or_invalid']+=1;continue
    r['next']=[x['candle'] for x in rs];valid.append(r)
assert len(valid)+sum(excluded.values())==131
def cost(p):return p+.07*p*(1-p)
def price(c,side):return c['yes_ask']['close'] if side=='YES' else 1-c['yes_bid']['close']
def boot(vals,keys,seed):
    clusters=collections.defaultdict(lambda:np.zeros(2))
    for v,k in zip(vals,keys):clusters[k]+=np.array([v,1.])
    a=np.array(list(clusters.values()));rng=np.random.default_rng(seed);out=[]
    for _ in range(50):
        ix=rng.integers(0,len(a),size=(100,len(a)));v=a[ix].sum(axis=1);out.extend(v[:,0]/v[:,1])
    return np.quantile(out,[.025,.975]).tolist()
def adjust(ps,f):
    n=len(ps);order=np.argsort(ps);v=1.;q=[1.]*n
    for j in range(n-1,-1,-1):
        i=int(order[j]);v=min(v,f*n*ps[i]/(j+1));q[i]=float(v)
    return q
cells=[]; records=[]
for period,lo,hi in [('discovery','2025-11-04','2025-12-15'),('replay','2025-12-16','2026-01-28')]:
    for direction,sides in [('A_wins',('YES','NO')),('A_loses',('NO','YES'))]:
        rr=[]
        for r in valid:
            if not lo<=r['date']<=hi:continue
            p0=[price(c,s) for c,s in zip(r['first'],sides)];p1=[price(c,s) for c,s in zip(r['next'],sides)]
            i=0 if cost(p0[0])<=cost(p0[1])+1e-12 else 1;j=1-i
            rr.append({'event':r['event'],'date':r['date'],'period':period,'direction':direction,'selected':i,'first_prices':p0,'next_prices':p1,'first_saving':cost(p0[j])-cost(p0[i]),'saving':cost(p1[j])-cost(p1[i]),'stress_saving':cost(p1[j])-cost(p1[i]+.01) if p1[i]+.01<1 else None})
        records.extend(rr);n=len(rr);dates=sorted({r['date'] for r in rr});cell={'period':period,'direction':direction,'n':n,'dates':len(dates),'p':None}
        if n:
            z=np.array([x['saving'] for x in rr]);stress=[x['stress_saving'] for x in rr if x['stress_saving'] is not None]
            cell.update(mean=float(z.mean()),first_mean=float(np.mean([x['first_saving'] for x in rr])),positive=int(sum(z>1e-12)),zero=int(sum(abs(z)<=1e-12)),negative=int(sum(z< -1e-12)),stress_n=len(stress),stress_excluded=n-len(stress),stress_mean=float(np.mean(stress)) if stress else None)
            if n>=2:
                cell['game_ci']=boot(z,[x['event'] for x in rr],1362026+2*len(cells));cell['date_ci']=boot(z,[x['date'] for x in rr],1362027+2*len(cells))
            dm=np.array([np.mean([r['saving'] for r in rr if r['date']==day]) for day in dates]);cell['equal_date_mean']=float(dm.mean())
            if n>=20 and len(dates)>=8 and np.std(dm,ddof=1)>1e-12:
                p=float(ttest_1samp(dm,0).pvalue)
                if math.isfinite(p):cell['p']=p
        cells.append(cell)
ps=[c['p'] if c['p'] is not None else 1. for c in cells]
for c,bh,byq in zip(cells,adjust(ps,1),adjust(ps,sum(1/i for i in range(1,5)))):c.update(bh_q=bh,by_q=byq)
out={'prereg_commit':'001add502','source_125_sha256':sha(a),'source_124_sha256':sha(b),'source_count':len(d['rows']),'eligible_before_requests':len(selected),'requests':len(receipts),'errors':dict(collections.Counter(x.get('error','none') for x in receipts)),'excluded':dict(excluded),'eligible_games':len(valid),'planned_tests':4,'estimable_tests':sum(c['p'] is not None for c in cells),'cells':cells,'records':records}
(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='records'},indent=2),flush=True)
