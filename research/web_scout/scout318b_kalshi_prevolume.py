# scout318b: leak-free version of scout318. Uses only Kalshi volume traded BEFORE our near-tip snapshot
# (hourly candlesticks, public API, end_period_ts <= logged_at), so in-play volume can't leak the outcome. read-only, exploratory.
import json, numpy as np, os, urllib.request, time
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: r=json.loads(l)
    except: continue
    if r.get('status') in ('finalized','settled') and r.get('result') in ('yes','no'): res[r['ticker']]=r['result']
last={}
for l in open('research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    tk=r.get('ticker'); ev=r.get('event')
    if not tk or not ev or tk not in res: continue
    a,b=r.get('ask'),r.get('bid')
    if a is None or b is None or a<=b or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0 or lead>3: continue
    k=(tk,r.get('side'))
    if k not in last or lead<last[k][0]: last[k]=(lead,a,b,r.get('sport'),r.get('market'),r.get('game_id') or ev,ev,r.get('cal_p'),T(r['logged_at']),T(r['tip']))
legs={k:v for k,v in last.items() if (v[1]+v[2])/2>=0.75 and k[1] in ('yes','no')}
cache_f='research/web_scout/scout318b_candle_cache.json'
cache=json.load(open(cache_f)) if os.path.exists(cache_f) else {}
need={}
for (tk,s),v in legs.items():
    if tk not in cache: need[tk]=(v[9],)
def fetch(tk):
    ser=tk.split('-')[0]; tip=need[tk][0]
    url=f'https://api.elections.kalshi.com/trade-api/v2/series/{ser}/markets/{tk}/candlesticks?start_ts={int(tip-72*3600)}&end_ts={int(tip)}&period_interval=60'
    for i in range(3):
        try:
            d=json.load(urllib.request.urlopen(url,timeout=20))
            return tk,[[c['end_period_ts'],float(c.get('volume_fp') or 0)] for c in d.get('candlesticks',[])]
        except Exception as e: time.sleep(1+2*i)
    return tk,None
t0=time.time()
with ThreadPoolExecutor(8) as ex:
    for tk,c in ex.map(fetch,list(need)):
        if c is not None: cache[tk]=c
json.dump(cache,open(cache_f,'w'))
P(f'fetched {len(need)} tickers in {time.time()-t0:.0f}s; cached {len(cache)}')
rows=[]
for (tk,side),(lead,a,b,sp,mk,g,ev,cp,lt,tip) in legs.items():
    c=cache.get(tk)
    if c is None: continue
    pv=sum(v for ts,v in c if ts<=lt)   # volume in hours fully ended before our snapshot
    rows.append(dict(y=1.0 if res[tk]==side else 0.0,mid=(a+b)/2,a=a,grp=f'{sp}/{mk}',g=g,vol=pv,cp=cp,w=a-b))
P('near-tip (<=3h) settled legs mid>=0.75 with pre-snapshot volume:',len(rows),'of',len(legs))
def rep(v,lbl):
    if len(v)<60: P(f'    {lbl:30s} n={len(v)} (too few)'); return
    d={}
    for r in v: d.setdefault(r['g'],[]).append(r['y']-r['mid'])
    m=np.mean([r['y']-r['mid'] for r in v]); gm=[np.sum(x) for x in d.values()]
    se=np.sqrt(np.sum((np.array(gm)-m*np.array([len(x) for x in d.values()]))**2))/len(v)
    ha=np.mean([r['y']-r['a'] for r in v]); cps=[r['y']-r['cp'] for r in v if r['cp'] is not None]
    P(f'    {lbl:30s} n={len(v):5d} games={len(d):4d} prevol med {np.median([r["vol"] for r in v]):8.0f} width {100*np.mean([r["w"] for r in v]):4.1f}c hit {100*np.mean([r["y"] for r in v]):5.1f} mid {100*np.mean([r["mid"] for r in v]):5.1f} hit-mid {100*m:+5.1f} (cl se {100*se:.1f}) hit-ask {100*ha:+5.1f} hit-cal {100*np.mean(cps) if cps else float("nan"):+5.1f}')
from collections import Counter
pool={0:[],1:[],2:[]}
for grp,c in Counter(r['grp'] for r in rows).most_common():
    v=[r for r in rows if r['grp']==grp]
    if len(v)<180: continue
    q=np.quantile([r['vol'] for r in v],[1/3,2/3])
    P(f'== {grp} n={len(v)} pre-snapshot volume terciles cut {q[0]:.0f}/{q[1]:.0f} (zero-volume share {np.mean([r["vol"]==0 for r in v]):.2f})')
    srt=sorted(v,key=lambda r:(r['vol'],np.random.default_rng(len(v)).random()))
    n=len(srt)
    for k,l in enumerate(['thin','mid','thick']):
        s=srt[k*n//3:(k+1)*n//3]; rep(s,l); pool[k]+=s
P('== pooled, within-group terciles')
for k,l in zip(range(3),['thin','mid','thick']): rep(pool[k],l+' (pooled)')
P('== pooled, zero pre-snapshot volume vs any')
allr=pool[0]+pool[1]+pool[2]
rep([r for r in allr if r['vol']==0],'zero volume'); rep([r for r in allr if r['vol']>0],'some volume')
P('== pooled thin vs thick by spread width')
for wl,wf in [('tight <=1c',lambda r:r['w']<=0.015),('wide >=2c',lambda r:r['w']>0.015)]:
    for k,l in [(0,'thin'),(2,'thick')]: rep([r for r in pool[k] if wf(r)],f'{wl} {l}')
e=np.array([r['y']-r['mid'] for r in allr]); w=np.array([r['vol'] for r in allr])
P(f'== count-weighted hit-mid {100*e.mean():+.2f} pp | pre-volume-weighted {100*(e*w).sum()/max(w.sum(),1):+.2f} pp | n={len(allr)}')
open('research/web_scout/scout318b_kalshi_prevolume.out.txt','w').write('\n'.join(out)+'\n')
