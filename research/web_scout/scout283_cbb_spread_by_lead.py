# scout283 (cbbspread): entry-lead re-run of an earlier scout script; lead window from argv. Original header:
# scout: CBB spread/moneyline analog of #276. Fit a Normal to each game's near-tip Kalshi spread ladder (other rungs, leave-one-out),
# sd fit from 2024-26 margin-vs-close residuals, and price spread + moneyline legs. Compare with cal_p and the leg's own mid. read-only, exploratory.
import json, math, numpy as np, pandas as pd
from statistics import NormalDist
from datetime import datetime
import sys
LO,HI=float(sys.argv[1]),float(sys.argv[2])
N=NormalDist()
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True].copy(); g['game_id']=g.game_id.astype(str)
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['home_spread']).sort_values('priority').drop_duplicates('game_id'); cl['game_id']=cl.game_id.astype(str)
h=g.merge(cl[['game_id','home_spread','season']],on='game_id',suffixes=('','_c')); h=h[h.season.isin([2024,2025,2026])]
rr=(h.home_score-h.away_score)+h.home_spread; SD=float(rr.std())
P(f'margin sd vs close 2024-26: n={len(h)} mean {rr.mean():+.2f} sd {SD:.2f}')
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: x=json.loads(l)
    except: continue
    if x.get('status') in ('finalized','settled') and x.get('result') in ('yes','no'): res[x['ticker']]=x['result']
last={}
for l in open('research/forward_tracker/log.jsonl'):
    if '"ncaab"' not in l or ('"spread"' not in l and '"moneyline"' not in l): continue
    try: x=json.loads(l)
    except: continue
    tk=x.get('ticker')
    if x.get('sport')!='ncaab' or x.get('market') not in ('spread','moneyline') or tk not in res: continue
    if not x.get('tip') or not x.get('logged_at'): continue
    lead=(T(x['tip'])-T(x['logged_at']))/3600
    if lead<=LO or lead>HI: continue
    k=(tk,x.get('side'))
    if k not in last or lead<last[k][0]: last[k]=(lead,x)
# per-ticker p_yes from mid; game key = game_id; reference team = alphabetically first team seen in that game's spread rungs
rung={}
for (tk,side),(lead,x) in last.items():
    a,b=x.get('ask'),x.get('bid')
    if x['market']!='spread' or a is None or b is None or a<=b or x.get('threshold') is None: continue
    p=(a+b)/2 if side=='yes' else 1-(a+b)/2
    rung.setdefault(tk,[]).append((p,str(x['game_id']),x['team'],x['threshold']))
gr={}
for tk,L in rung.items():
    gr.setdefault(L[0][1],[]).append((tk,float(np.mean([v[0] for v in L])),L[0][2],L[0][3]))
ref={k:sorted(set(t for _,_,t,_ in v))[0] for k,v in gr.items()}
def fit(gid,skip):
    pts=[]
    for tk,p,team,th in gr.get(gid,[]):
        if tk==skip or not (0.03<=p<=0.97): continue
        m=th+SD*N.inv_cdf(p); m=m if team==ref[gid] else -m
        pts.append((p*(1-p),m))
    if len(pts)<2: return None
    w=np.array([a for a,_ in pts]); return float((w*np.array([b for _,b in pts])).sum()/w.sum())
rows=[]
for (tk,side),(lead,x) in last.items():
    if side not in ('yes','no') or x.get('cal_p') is None: continue
    gid=str(x['game_id'])
    if gid not in ref: continue
    m=fit(gid,tk)
    if m is None: continue
    mt=m if x['team']==ref[gid] else -m
    th=x['threshold'] if x['market']=='spread' else 0.0
    py=1-N.cdf((th-mt)/SD); pl=py if side=='yes' else 1-py
    a,b=x.get('ask'),x.get('bid'); mid=(a+b)/2 if a is not None and b is not None and a>b else None
    if mid is None: continue
    if side=='no': mid=mid  # mid already for the side's own contract
    rows.append(dict(mk=x['market'],y=1.0 if res[tk]==side else 0.0,cp=x['cal_p'],pl=pl,mid=mid,ask=a,g=gid,side=side))
D=pd.DataFrame(rows)
def clse(v,g):
    m=v.mean(); s=pd.DataFrame({'e':v-m,'g':g}).groupby('g').e.sum(); return m, math.sqrt((s**2).sum())/len(v)
def ll(p,y): p=np.clip(p,0.005,0.995); return float(-(y*np.log(p)+(1-y)*np.log(1-p)).mean())
for mk in ['spread','moneyline']:
    M=D[D.mk==mk]; P(f'### {mk}: legs {len(M)} games {M.g.nunique()}')
    S=M[M.cp>=0.75]
    if len(S)<40: continue
    P(f'  cal_p>=0.75 n={len(S)} log loss cp={ll(S.cp.values,S.y.values):.4f} pl={ll(S.pl.values,S.y.values):.4f} mid={ll(S.mid.values,S.y.values):.4f} | hit {100*S.y.mean():.1f} '+' '.join(f'{a} {100*clse(S.y-S[a],S.g)[0]:+.1f}({100*clse(S.y-S[a],S.g)[1]:.1f})' for a in ['cp','pl','mid']))
    for sd_ in ['yes','no']:
        s=S[S.side==sd_]
        if len(s)>=40: P(f'    side {sd_}: n={len(s)} hit {100*s.y.mean():.1f} '+' '.join(f'{a} {100*(s.y-s[a]).mean():+.1f}' for a in ['cp','pl','mid']))
    for arm in ['cp','pl','mid']:
        t=M[M[arm]>=0.80]
        if len(t)>=40: m,se=clse(t.y-t[arm],t.g); P(f'  own>=0.80 {arm:3s} n={len(t):5d} hit {100*t.y.mean():5.1f} p {100*t[arm].mean():5.1f} hit-p {100*m:+5.1f} (se {100*se:.1f}) hit-ask {100*(t.y-t.ask).mean():+5.1f}')
    B=M[(M.mid>=0.80)&(M.mid<=0.97)].copy(); B['d']=B.pl-B.mid
    for lo,hi in [(-1,-0.02),(-0.02,0.02),(0.02,1)]:
        t=B[(B.d>=lo)&(B.d<hi)]
        if len(t)>=40: m,se=clse(t.y-t.mid,t.g); P(f'  mid .80-.97, pl-mid [{lo},{hi}): n={len(t):4d} hit-mid {100*m:+5.1f} (se {100*se:.1f}) hit-ask {100*(t.y-t.ask).mean():+5.1f}')
open(f'research/web_scout/scout283_cbbspread_lead_{LO}-{HI}h.out.txt','w').write('\n'.join(out)+'\n')
