# scout257: test of SCH-P07 (Fodor et al. ML vs spread) on Kalshi CBB near tip. read-only, exploratory.
# Per game, last quote <=3h before tip per ticker. Spread-implied home margin mu_s = mean over rungs (p_yes 0.15-0.85) of X + s*z(p);
# ML-implied mu_m = s*z(p_ml); s=11 (CBB margin sd ~11, scout #226). d = mu_m - mu_s. Do >=70% spread legs on the side ML favors beat mid?
import json, numpy as np, collections
from statistics import NormalDist
from datetime import datetime
Z=NormalDist().inv_cdf; S=11.0
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: r=json.loads(l)
    except: continue
    if r.get('status') in ('finalized','settled') and r.get('result') in ('yes','no'): res[r['ticker']]=(r['result'],r.get('settled',''))
last={}
for l in open('research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    if r.get('sport')!='ncaab' or r.get('market') not in ('spread','moneyline'): continue
    tk=r.get('ticker'); a,b=r.get('ask'),r.get('bid')
    if a is None or b is None or a<=b or not r.get('tip') or not r.get('logged_at') or '@' not in (r.get('teams') or ''): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0 or lead>3: continue
    k=(tk,r['side'])
    if k not in last or lead<last[k]['lead']: last[k]=dict(lead=lead,r=r,m=(a+b)/2,a=a)
G=collections.defaultdict(lambda: dict(ms=[],mm=[],legs=[]))
for (tk,side),v in last.items():
    r=v['r']; home=r['teams'].split('@')[1]; sign=1 if r['team']==home else -1
    py_=v['m'] if side=='yes' else 1-v['m']; g=G[r['game_id']]
    if 0.15<=py_<=0.85:
        if r['market']=='spread': g['ms'].append(sign*(float(r['threshold'])+S*Z(py_)))
        else: g['mm'].append(sign*S*Z(py_))
    if r['market']=='spread' and tk in res and 0.70<=v['m']<=0.97:
        fav_home= sign if side=='yes' else -sign
        g['legs'].append(dict(m=v['m'],a=v['a'],y=1 if res[tk][0]==side else 0,fh=fav_home,day=res[tk][1][:10]))
rows=[]; ds=[]
for gid,g in G.items():
    if not g['ms'] or not g['mm'] or not g['legs']: continue
    d=np.mean(g['mm'])-np.mean(g['ms']); ds.append(d)
    for x in g['legs']: x=dict(x); x['dt']=d*x['fh']; x['game']=gid; rows.append(x)
P('games with ML + spread-implied margins near tip and settled >=70% spread legs:',len(ds),'| d (pts) sd',round(float(np.std(ds)),2),'p10/p90',[round(float(q),2) for q in np.percentile(ds,[10,90])])
P('spread legs mid 0.70-0.97:',len(rows))
def show(lbl,sel):
    if len(sel)<30: P(f'  {lbl:36s} n={len(sel)} (too few)'); return
    y=np.array([x['y'] for x in sel],float); m=np.array([x['m'] for x in sel]); a=np.array([x['a'] for x in sel]); g=np.array([x['game'] for x in sel])
    r=y-m; se=np.sqrt(sum(r[g==v].sum()**2 for v in np.unique(g)))/len(r)
    P(f'  {lbl:36s} n={len(sel):5d} games={len(np.unique(g)):4d} hit {100*y.mean():5.1f} mid {100*m.mean():5.1f} hit-mid {100*r.mean():+5.1f} (cl se {100*se:.1f}) hit-ask {100*(y-a).mean():+5.1f}')
for half,cond in (('all',lambda x:True),('settle<=Dec6',lambda x:x['day']<='2026-12-06'),('settle>Dec6',lambda x:x['day']>'2026-12-06')):
    P(half); Sx=[x for x in rows if cond(x)]
    show('ML leans toward leg (dt>=+1)',[x for x in Sx if x['dt']>=1])
    show('ML mild toward (0..+1)',[x for x in Sx if 0<=x['dt']<1])
    show('ML mild against (-1..0)',[x for x in Sx if -1<x['dt']<0])
    show('ML leans against leg (dt<=-1)',[x for x in Sx if x['dt']<=-1])
open('research/web_scout/scout257_ml_vs_spread.out.txt','w').write('\n'.join(out)+'\n')
