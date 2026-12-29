# scout319: taker-direction proxy for Kalshi near-tip legs. Last trade (hourly candle close price, candle ended
# before our snapshot) vs the snapshot mid: trades printing at/above the YES ask side = buyers lifting. Does it predict
# hit-minus-mid for >=75% legs? Tests the logged Shah 'last trade is the wrong reference' / whale-flow ideas. read-only, exploratory.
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
vc=json.load(open('research/web_scout/scout318b_candle_cache.json'))
cache_f='research/web_scout/scout319_candle_px_cache.json'
cache=json.load(open(cache_f)) if os.path.exists(cache_f) else {}
need={}
for (tk,s),v in legs.items():
    pv=sum(x for ts,x in vc.get(tk,[]) if ts<=v[8])
    if pv>0 and tk not in cache: need[tk]=v[9]
def fetch(tk):
    ser=tk.split('-')[0]; tip=need[tk]
    url=f'https://api.elections.kalshi.com/trade-api/v2/series/{ser}/markets/{tk}/candlesticks?start_ts={int(tip-72*3600)}&end_ts={int(tip)}&period_interval=60'
    for i in range(3):
        try:
            d=json.load(urllib.request.urlopen(url,timeout=20))
            return tk,[[c['end_period_ts'],float(c.get('volume_fp') or 0),(c.get('price') or {}).get('close_dollars'),(c.get('price') or {}).get('mean_dollars')] for c in d.get('candlesticks',[])]
        except Exception: time.sleep(1+2*i)
    return tk,None
t0=time.time()
with ThreadPoolExecutor(8) as ex:
    for tk,c in ex.map(fetch,list(need)):
        if c is not None: cache[tk]=c
json.dump(cache,open(cache_f,'w'))
P(f'fetched {len(need)} tickers in {time.time()-t0:.0f}s')
rows=[]
for (tk,side),(lead,a,b,sp,mk,g,ev,cp,lt,tip) in legs.items():
    c=cache.get(tk)
    if not c: continue
    pre=[x for x in c if x[0]<=lt and x[1]>0 and x[2] is not None]
    if not pre: continue
    lastpx=float(pre[-1][2]); vw=sum(x[1]*float(x[3] or x[2]) for x in pre)/sum(x[1] for x in pre)
    # a,b are the side's own ask/bid; convert YES trade price into the side's terms
    if side=='no': lastpx=1-lastpx; vw=1-vw
    mid=(a+b)/2
    rows.append(dict(y=1.0 if res[tk]==side else 0.0,mid=mid,a=a,b=b,grp=f'{sp}/{mk}',g=g,cp=cp,d=lastpx-mid,dv=vw-mid,age=(lt-pre[-1][0])/3600,w=a-b))
P('near-tip >=0.75 legs with a pre-snapshot trade:',len(rows))
def rep(v,lbl):
    if len(v)<60: P(f'    {lbl:34s} n={len(v)} (too few)'); return
    d={}
    for r in v: d.setdefault(r['g'],[]).append(r['y']-r['mid'])
    m=np.mean([r['y']-r['mid'] for r in v]); gm=[np.sum(x) for x in d.values()]
    se=np.sqrt(np.sum((np.array(gm)-m*np.array([len(x) for x in d.values()]))**2))/len(v)
    ha=np.mean([r['y']-r['a'] for r in v]); cps=[r['y']-r['cp'] for r in v if r['cp'] is not None]
    P(f'    {lbl:34s} n={len(v):5d} games={len(d):4d} d {100*np.mean([r["d"] for r in v]):+5.1f}c hit {100*np.mean([r["y"] for r in v]):5.1f} mid {100*np.mean([r["mid"] for r in v]):5.1f} hit-mid {100*m:+5.1f} (cl se {100*se:.1f}) hit-ask {100*ha:+5.1f} hit-cal {100*np.mean(cps) if cps else float("nan"):+5.1f}')
for key,name in [('d','last trade minus mid'),('dv','VWAP(pre) minus mid')]:
    P(f'== pooled by {name}')
    rep([r for r in rows if r[key]<=-0.02],'<= -2c (trades below mid)')
    rep([r for r in rows if -0.02<r[key]<-0.005],'-2c..-0.5c')
    rep([r for r in rows if abs(r[key])<=0.005],'at mid (+-0.5c)')
    rep([r for r in rows if 0.005<r[key]<0.02],'+0.5c..+2c')
    rep([r for r in rows if r[key]>=0.02],'>= +2c (trades above mid)')
P('== last trade minus mid, last trade within 2h of snapshot only')
rr=[r for r in rows if r['age']<=2]
rep([r for r in rr if r['d']<=-0.01],'<= -1c'); rep([r for r in rr if abs(r['d'])<0.01],'within 1c'); rep([r for r in rr if r['d']>=0.01],'>= +1c')
P('== by market, last trade below vs above mid (+-1c)')
from collections import Counter
for grp,c in Counter(r['grp'] for r in rows).most_common(6):
    v=[r for r in rows if r['grp']==grp]
    rep([r for r in v if r['d']<=-0.01],f'{grp} below'); rep([r for r in v if r['d']>=0.01],f'{grp} above')
P('== does last trade beat mid as a reference? mean y-last vs y-mid (Brier)')
y=np.array([r['y'] for r in rows]); mid=np.array([r['mid'] for r in rows]); lp=np.clip(mid+np.array([r['d'] for r in rows]),0.01,0.99); vw=np.clip(mid+np.array([r['dv'] for r in rows]),0.01,0.99)
P(f'    Brier mid {np.mean((y-mid)**2):.5f} | last trade {np.mean((y-lp)**2):.5f} | pre-VWAP {np.mean((y-vw)**2):.5f} | 50/50 blend mid+last {np.mean((y-(mid+lp)/2)**2):.5f}')
open('research/web_scout/scout319_kalshi_last_trade_flow.out.txt','w').write('\n'.join(out)+'\n')
