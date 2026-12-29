# scout275: replay test of #274's rule on the #271 leg set. Near-tip (<=3h) settled Kalshi CBB total legs (forward_tracker, Dec 2026).
# Arms: cal_p (live), model_p, ANCHOR = Normal(book close, sd fit on 2024-26 seasons), SHRINK = Normal(close + 0.2*(mean_total-close), same sd), Kalshi mid.
# Note: close = final book close from data/cbb/closing_lines.parquet (slight look-ahead vs a <=3h snapshot). read-only, exploratory, cluster se by game.
import json, math, numpy as np, pandas as pd
from datetime import datetime
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
Phi=lambda z: 0.5*(1+math.erf(z/math.sqrt(2)))
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True].copy(); g['game_id']=g.game_id.astype(str); g['act']=g.home_score+g.away_score
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['total']).sort_values('priority').drop_duplicates('game_id'); cl['game_id']=cl.game_id.astype(str)
h=g.merge(cl[['game_id','total','season']],on='game_id',suffixes=('','_c'))
fit=h[h.season.isin([2024,2025,2026])]; r=fit.act-fit.total
SD=float(r.std()); MU=float(r.mean())
P(f'sd fit 2024-26 seasons: n={len(fit)} resid mean {MU:+.2f} sd {SD:.2f} (anchor uses mean 0)')
close=dict(zip(cl.game_id,cl.total))
mt={}
for ln in open('research/cbb_track_2026-11-30/shadow/forecasts.jsonl'):
    try: f=json.loads(ln)
    except: continue
    if f.get('record_type')!='forecast' or f.get('dry_run') or f.get('mean_total') is None: continue
    if f.get('observed_at','')>f.get('start_utc','z'): continue
    k=str(f['game_id'])
    if k not in mt or f['run_id']>mt[k][0]: mt[k]=(f['run_id'],f['mean_total'])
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
    if x.get('sport')!='ncaab' or x.get('market')!='total' or tk not in res or x.get('cal_p') is None or x.get('threshold') is None: continue
    if not x.get('tip') or not x.get('logged_at'): continue
    lead=(T(x['tip'])-T(x['logged_at']))/3600
    if lead<=0 or lead>3: continue
    k=(tk,x.get('side'))
    if k not in last or lead<last[k][0]: last[k]=(lead,x)
rows=[]
for (tk,side),(lead,x) in last.items():
    gid=str(x.get('game_id'))
    if side not in ('yes','no') or gid not in close: continue
    over=(x.get('team')=='over')==(side=='yes')
    c=close[gid]; th=x['threshold']
    po=1-Phi((th-c)/SD); pa=po if over else 1-po
    if gid in mt:
        m2=c+0.2*(mt[gid][1]-c); ps=1-Phi((th-m2)/SD); ps=ps if over else 1-ps
    else: ps=None
    a,b=x.get('ask'),x.get('bid'); mid=(a+b)/2 if a is not None and b is not None and a>b else None
    rows.append(dict(y=1.0 if res[tk]==side else 0.0,cp=x['cal_p'],mp=x.get('model_p'),pa=pa,ps=ps,mid=mid,over=over,g=gid,day=x['tip'][:10]))
D=pd.DataFrame(rows)
P('legs with close:',len(D),'games',D.g.nunique(),'days',D.day.min(),'to',D.day.max(),'| with shadow mean_total:',D.ps.notna().sum())
def clse(v,g):
    m=v.mean(); s=pd.DataFrame({'e':v-m,'g':g}).groupby('g').e.sum(); return m, math.sqrt((s**2).sum())/len(v)
def ll(p,y): p=np.clip(p,0.005,0.995); return float(-(y*np.log(p)+(1-y)*np.log(1-p)).mean())
P('== Same legs as #271 (cal_p>=0.75): hit minus each arm, by side')
S=D[D.cp>=0.75]
for side,sv in [('over',True),('under',False)]:
    s=S[S.over==sv]
    for arm in ['cp','mp','pa','ps','mid']:
        t=s.dropna(subset=[arm]); m,se=clse(t.y-t[arm],t.g)
        P(f'  {side:5s} {arm:4s} n={len(t):5d} hit {100*t.y.mean():5.1f} p {100*t[arm].mean():5.1f} hit-p {100*m:+5.1f} (cl se {100*se:.1f})')
A=S.dropna(subset=['ps','mid'])
P(f'== log loss on cal_p>=0.75 legs with all arms (n={len(A)}): ' + ' '.join(f'{a}={ll(A[a].values,A.y.values):.4f}' for a in ['cp','mp','pa','ps','mid']))
P('== Each arm selecting its own >=0.80 legs (all near-tip legs): hit vs arm p, over/under mix')
for arm in ['cp','pa','ps','mid']:
    t=D.dropna(subset=[arm]); t=t[t[arm]>=0.80]; m,se=clse(t.y-t[arm],t.g)
    P(f'  {arm:4s} n={len(t):5d} over share {100*t.over.mean():4.1f}% hit {100*t.y.mean():5.1f} p {100*t[arm].mean():5.1f} hit-p {100*m:+5.1f} (cl se {100*se:.1f}); over hit-p {100*(t[t.over].y-t[t.over][arm]).mean():+5.1f} under hit-p {100*(t[~t.over].y-t[~t.over][arm]).mean():+5.1f}')
P('== by tip date, anchor arm, cal_p>=0.75 legs: over / under hit-pa')
for d in sorted(D.day.unique()):
    o=S[(S.day==d)&S.over]; u=S[(S.day==d)&~S.over]
    P(f'  {d}: over n={len(o):4d} {100*(o.y-o.pa).mean() if len(o) else float("nan"):+5.1f} | under n={len(u):4d} {100*(u.y-u.pa).mean() if len(u) else float("nan"):+5.1f}')
open('research/web_scout/scout275_cbb_anchor_replay.out.txt','w').write('\n'.join(out)+'\n')
