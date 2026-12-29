# scout282: #276 re-run by entry lead window (Bet Placer enters early). Original header:
# scout276: no-look-ahead version of #275. Instead of the final book close, centre each CBB total leg on the Kalshi ladder itself:
# fit m from the OTHER rungs of the same event (near-tip mids, m_i = X_i + sd*Phi^-1(p_over_i), weight p(1-p)), sd 16.53 from #275.
# Compare with cal_p, close anchor (#275) and the leg's own mid. read-only, exploratory, cluster se by game.
import json, math, numpy as np, pandas as pd
from statistics import NormalDist
from datetime import datetime
import sys
LO,HI=float(sys.argv[1]),float(sys.argv[2])
N=NormalDist(); SD=16.53
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['total']).sort_values('priority').drop_duplicates('game_id'); close=dict(zip(cl.game_id.astype(str),cl.total))
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: x=json.loads(l)
    except: continue
    if x.get('status') in ('finalized','settled') and x.get('result') in ('yes','no'): res[x['ticker']]=x['result']
last={}
for l in open('research/forward_tracker/log.jsonl'):
    if '"ncaab"' not in l or '"total"' not in l: continue
    try: x=json.loads(l)
    except: continue
    tk=x.get('ticker')
    if x.get('sport')!='ncaab' or x.get('market')!='total' or tk not in res or x.get('threshold') is None: continue
    if not x.get('tip') or not x.get('logged_at'): continue
    lead=(T(x['tip'])-T(x['logged_at']))/3600
    if lead<=LO or lead>HI: continue
    k=(tk,x.get('side'))
    if k not in last or lead<last[k][0]: last[k]=(lead,x)
# per-ticker p_over from mids (either side's row; YES-on-over mid = p_over)
po={}
for (tk,side),(lead,x) in last.items():
    a,b=x.get('ask'),x.get('bid')
    if a is None or b is None or a<=b or x.get('team')!='over': continue
    mid=(a+b)/2; p=mid if side=='yes' else 1-mid
    po.setdefault(tk,[]).append((p,x['event'],x['threshold']))
rung={tk:(np.mean([v[0] for v in L]),L[0][1],L[0][2]) for tk,L in po.items()}
ev={}
for tk,(p,e,th) in rung.items(): ev.setdefault(e,[]).append((tk,p,th))
rows=[]
for (tk,side),(lead,x) in last.items():
    if side not in ('yes','no') or x.get('cal_p') is None or x.get('team')!='over': continue
    e=x['event']; others=[(p,th) for t,p,th in ev.get(e,[]) if t!=tk and 0.03<=p<=0.97]
    if len(others)<2: continue
    w=np.array([p*(1-p) for p,_ in others]); m=float(np.sum(w*np.array([th+SD*N.inv_cdf(p) for p,th in others]))/w.sum())
    over=(side=='yes'); th=x['threshold']
    pl=1-N.cdf((th-m)/SD); pl=pl if over else 1-pl
    gid=str(x.get('game_id')); pc=None
    if gid in close:
        pc=1-N.cdf((th-close[gid])/SD); pc=pc if over else 1-pc
    a,b=x.get('ask'),x.get('bid'); mid=(a+b)/2 if a is not None and b is not None and a>b else None
    rows.append(dict(y=1.0 if res[tk]==side else 0.0,cp=x['cal_p'],pl=pl,pc=pc,mid=mid,ask=a,over=over,g=gid,m=m,c=close.get(gid),nr=len(others)))
D=pd.DataFrame(rows)
P('legs with >=2 other usable rungs:',len(D),'games',D.g.nunique(),'median other rungs',int(D.nr.median()))
dc=D.dropna(subset=['c']).drop_duplicates('g')
P(f'ladder-fit mean minus close (per game, n={len(dc)}): {(dc.m-dc.c).mean():+.2f} sd {(dc.m-dc.c).std():.2f}')
def clse(v,g):
    m=v.mean(); s=pd.DataFrame({'e':v-m,'g':g}).groupby('g').e.sum(); return m, math.sqrt((s**2).sum())/len(v)
def ll(p,y): p=np.clip(p,0.005,0.995); return float(-(y*np.log(p)+(1-y)*np.log(1-p)).mean())
S=D[D.cp>=0.75].dropna(subset=['pc','mid'])
P(f'== cal_p>=0.75 legs with all arms (n={len(S)}): log loss '+' '.join(f'{a}={ll(S[a].values,S.y.values):.4f}' for a in ['cp','pc','pl','mid']))
for side,sv in [('over',True),('under',False)]:
    s=S[S.over==sv]
    P(f'  {side}: n={len(s)} hit {100*s.y.mean():.1f} | '+' '.join(f'{a} {100*clse(s.y-s[a],s.g)[0]:+.1f}({100*clse(s.y-s[a],s.g)[1]:.1f})' for a in ['cp','pc','pl','mid']))
P('== each arm picks its own >=0.80 legs (all legs with mid)')
A=D.dropna(subset=['mid'])
for arm in ['cp','pl','mid']:
    t=A[A[arm]>=0.80]; m,se=clse(t.y-t[arm],t.g)
    P(f'  {arm:3s} n={len(t):5d} over {100*t.over.mean():4.1f}% hit {100*t.y.mean():5.1f} p {100*t[arm].mean():5.1f} hit-p {100*m:+5.1f} (se {100*se:.1f}) | hit-ask {100*(t.y-t.ask).mean():+5.1f}')
P('== does ladder-fit vs own mid disagreement predict? legs with mid 0.80-0.97, bucket pl-mid')
B=A[(A.mid>=0.80)&(A.mid<=0.97)].copy(); B['d']=B.pl-B.mid
for lo,hi in [(-1,-0.03),(-0.03,-0.01),(-0.01,0.01),(0.01,0.03),(0.03,1)]:
    t=B[(B.d>=lo)&(B.d<hi)]
    if len(t)>=40: m,se=clse(t.y-t.mid,t.g); P(f'  pl-mid [{lo},{hi}): n={len(t):4d} hit-mid {100*m:+5.1f} (se {100*se:.1f}) hit-ask {100*(t.y-t.ask).mean():+5.1f}')
open(f'research/web_scout/scout282_cbb_ladder_anchor_by_lead_{LO}-{HI}h.out.txt','w').write('\n'.join(out)+'\n')
