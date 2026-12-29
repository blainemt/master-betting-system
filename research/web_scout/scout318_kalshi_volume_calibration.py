# scout318: does Kalshi market dollar volume (after Polymarket 766M-trade efficiency paper, arXiv 2612.15568:
# "calibration errors concentrate in thin contracts") key near-tip mispricing of >=75% legs? read-only, exploratory.
# Volume = final market volume from the public Kalshi API (includes in-play trading -> proxy, look-ahead; see FINDINGS).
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
    if k not in last or lead<last[k][0]: last[k]=(lead,a,b,r.get('sport'),r.get('market'),r.get('game_id') or ev,ev,r.get('cal_p'))
cache_f='research/web_scout/scout318_vol_cache.json'
cache=json.load(open(cache_f)) if os.path.exists(cache_f) else {}
evs=sorted({v[6] for v in last.values()}-set(cache))
def fetch(ev):
    url=f'https://api.elections.kalshi.com/trade-api/v2/markets?event_ticker={ev}&limit=1000'
    for i in range(3):
        try:
            d=json.load(urllib.request.urlopen(url,timeout=20))
            return ev,{m['ticker']:[float(m.get('volume_fp') or m.get('volume') or 0),float(m.get('open_interest_fp') or m.get('open_interest') or 0)] for m in d.get('markets',[])}
        except Exception as e: time.sleep(1+i)
    return ev,None
with ThreadPoolExecutor(6) as ex:
    for ev,m in ex.map(fetch,evs):
        if m is not None: cache[ev]=m
json.dump(cache,open(cache_f,'w'))
rows=[]
for (tk,side),(lead,a,b,sp,mk,g,ev,cp) in last.items():
    mid=(a+b)/2
    if mid<0.75 or side not in ('yes','no'): continue
    vo=cache.get(ev,{}).get(tk)
    if not vo: continue
    rows.append(dict(y=1.0 if res[tk]==side else 0.0,mid=mid,a=a,grp=f'{sp}/{mk}',g=g,vol=vo[0],oi=vo[1],cp=cp,w=a-b))
P('settled near-tip (<=3h) legs mid>=0.75 with volume:',len(rows),'of',sum(1 for (tk,s),v in last.items() if (v[1]+v[2])/2>=0.75 and s in('yes','no')),'| events fetched',len(cache))
def rep(v,lbl,key='mid'):
    if len(v)<60: P(f'    {lbl:30s} n={len(v)} (too few)'); return
    d={}
    for r in v: d.setdefault(r['g'],[]).append(r['y']-r[key])
    m=np.mean([r['y']-r[key] for r in v]); gm=[np.sum(x) for x in d.values()]
    se=np.sqrt(np.sum((np.array(gm)-m*np.array([len(x) for x in d.values()]))**2))/len(v)
    ha=np.mean([r['y']-r['a'] for r in v])
    cps=[r['y']-r['cp'] for r in v if r['cp'] is not None]
    P(f'    {lbl:30s} n={len(v):5d} games={len(d):4d} vol med {np.median([r["vol"] for r in v]):9.0f} width {100*np.mean([r["w"] for r in v]):4.1f}c hit {100*np.mean([r["y"] for r in v]):5.1f} mid {100*np.mean([r["mid"] for r in v]):5.1f} hit-mid {100*m:+5.1f} (cl se {100*se:.1f}) hit-ask {100*ha:+5.1f} hit-cal {100*np.mean(cps) if cps else float("nan"):+5.1f}')
from collections import Counter
pool={0:[],1:[],2:[]}
for grp,c in Counter(r['grp'] for r in rows).most_common():
    v=[r for r in rows if r['grp']==grp]
    if len(v)<180: continue
    q=np.quantile([r['vol'] for r in v],[1/3,2/3])
    P(f'== {grp} n={len(v)} volume terciles cut {q[0]:.0f}/{q[1]:.0f}')
    for k,(lo,hi,l) in enumerate([(-1,q[0],'thin'),(q[0],q[1],'mid'),(q[1],1e18,'thick')]):
        s=[r for r in v if lo<r['vol']<=hi]; rep(s,l); pool[k]+=s
P('== pooled, within-group volume terciles')
for k,l in zip(range(3),['thin','mid','thick']): rep(pool[k],l+' (pooled)')
P('== pooled, thin vs thick holding spread width')
for wl,wf in [('tight <=1c',lambda r:r['w']<=0.015),('wide >=2c',lambda r:r['w']>0.015)]:
    for k,l in [(0,'thin'),(2,'thick')]: rep([r for r in pool[k] if wf(r)],f'{wl} {l}')
P('== pooled, by mid band x volume')
for lo,hi in [(0.75,0.85),(0.85,0.93),(0.93,1.0)]:
    for k,l in [(0,'thin'),(2,'thick')]: rep([r for r in pool[k] if lo<=r['mid']<hi],f'mid {lo}-{hi} {l}')
P('== volume-weighted vs count-weighted hit-mid (pooled, all rows in groups)')
allr=pool[0]+pool[1]+pool[2]
e=np.array([r['y']-r['mid'] for r in allr]); w=np.array([r['vol'] for r in allr])
P(f'    count-weighted {100*e.mean():+.2f} pp | volume-weighted {100*(e*w).sum()/w.sum():+.2f} pp | n={len(allr)}')
open('research/web_scout/scout318_kalshi_volume_calibration.out.txt','w').write('\n'.join(out)+'\n')
