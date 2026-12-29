# scout361: NHL 2026-27 power-play regime shift check. Read-only, exploratory.
import json, math, numpy as np, pandas as pd
from datetime import datetime
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
d=pd.read_pickle('data/projection_cache/nhl_situ/team_games.pkl')
d['date']=pd.to_datetime(d['date'])
P('team_games rows',len(d),'max date',d['date'].max().date())
for s,g in d.groupby('season'):
    ng=g['gid'].nunique()
    oct_=g[g['date'].dt.month.isin([10,11])]
    P(f'season {s}: games {ng}  pens/game(both) {g["pens"].sum()/ng:.2f}  ppg/game(both) {g["ppg_for"].sum()/ng:.2f}  goals/game {g["gf"].sum()/ng:.2f}  PP share {g["ppg_for"].sum()/g["gf"].sum():.3f} | Oct-Nov only: pens/g {oct_["pens"].sum()/max(oct_["gid"].nunique(),1):.2f} ppg/g {oct_["ppg_for"].sum()/max(oct_["gid"].nunique(),1):.2f} n {oct_["gid"].nunique()}')
# forward tracker NHL legs near tip: over vs under by market
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00'))
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: x=json.loads(l)
    except: continue
    if x.get('status') in ('finalized','settled') and x.get('result') in ('yes','no'): res[x['ticker']]=x['result']
last={}
for l in open('research/forward_tracker/log.jsonl'):
    if '"nhl"' not in l: continue
    try: x=json.loads(l)
    except: continue
    if x.get('sport')!='nhl' or x.get('src')!='live' or x.get('ticker') not in res: continue
    try: lead=(T(x['tip'])-T(x['logged_at'])).total_seconds()/3600
    except: continue
    if lead<0 or lead>3: continue
    k=x['leg']
    if k not in last or x['logged_at']>last[k]['logged_at']: last[k]=x
rows=[]
for x in last.values():
    if x.get('ask') is None or x.get('bid') is None: continue
    a,b=float(x['ask']),float(x['bid'])
    if a-b>0.06 or not 0<a<1: continue
    rows.append(dict(m=x['market'],side=x['side'],y=1 if res[x['ticker']]==x['side'] else 0,mid=(a+b)/2,game=x.get('game_id') or x.get('event'),date=x['tip'][:10]))
P('\nNHL near-tip settled legs',len(rows), 'dates', min(r['date'] for r in rows) if rows else '', max(r['date'] for r in rows) if rows else '')
from collections import defaultdict
grp=defaultdict(list)
for r in rows: grp[(r['m'],r['side'])].append(r)
for k,v in sorted(grp.items(), key=lambda kv:-len(kv[1])):
    if len(v)<150: continue
    g=defaultdict(float)
    for r in v: g[r['game']]+=r['y']-r['mid']
    gv=np.array(list(g.values())); se=math.sqrt(len(gv)*np.var(gv))/len(v)
    P(f'{k[0]:28s} side={k[1]:3s} n={len(v):5d} games={len(g):3d} hit={np.mean([r["y"] for r in v]):.3f} mid={np.mean([r["mid"] for r in v]):.3f} hit-mid={100*np.mean([r["y"]-r["mid"] for r in v]):+.2f}pp cl_se={100*se:.2f}')
open('research/web_scout/scout361_nhl_pp_regime.out.txt','w').write('\n'.join(out)+'\n')

P('\nMonthly (both teams per game): pens / ppg / goals, by season')
d['mon']=d['date'].dt.month
order=[10,11,12,1,2,3,4]
for s,g in d.groupby('season'):
    parts=[]
    for m in order:
        h=g[g['mon']==m]; ng=h['gid'].nunique()
        if ng<20: continue
        parts.append(f'{m:>2}: {h["pens"].sum()/ng:.2f}/{h["ppg_for"].sum()/ng:.2f}/{h["gf"].sum()/ng:.2f} (n{ng})')
    P(f'season {s}: '+' | '.join(parts))
# pooled 2023-25: Oct-Nov vs Dec vs Jan-Apr with game-level se
x=d[d['season']<2026].groupby('gid').agg(pens=('pens','sum'),ppg=('ppg_for','sum'),gf=('gf','sum'),mon=('mon','first'),season=('season','first'))
for lab,ms in [('Oct-Nov',[10,11]),('Dec',[12]),('Jan-Feb',[1,2]),('Mar-Apr',[3,4])]:
    h=x[x['mon'].isin(ms)]
    P(f'2023-25 pooled {lab}: games {len(h)} pens {h.pens.mean():.2f} (se {h.pens.std()/math.sqrt(len(h)):.2f}) ppg {h.ppg.mean():.3f} (se {h.ppg.std()/math.sqrt(len(h)):.3f}) goals {h.gf.mean():.2f} (se {h.gf.std()/math.sqrt(len(h)):.2f}) PP share {h.ppg.sum()/h.gf.sum():.3f}')
open('research/web_scout/scout361_nhl_pp_regime.out.txt','w').write('\n'.join(out)+'\n')

