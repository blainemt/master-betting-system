#!/usr/bin/env python3
"""Round 040 Part C: pregame closing-total quiet-night signal vs same-player pair cashing. See PREREG.md. Paper only, read-only inputs."""
import sys, json, numpy as np, pandas as pd
from pathlib import Path
from scipy.stats import spearmanr
H=Path(__file__).resolve().parent; G=H.parent
sys.path.insert(0,str(H)); sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S, tq040
NB=2000; L=[]; J={}
def pct(x,q):
    x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
P=S.P.copy(); P['isP']=P.series=='KXNHLPTS'
pp=P[P.isP][['date','gid','pn','y','no_ask']].rename(columns={'y':'yP','no_ask':'aP'}); pa=P[~P.isP][['date','gid','pn','y','no_ask']].rename(columns={'y':'yA','no_ask':'aA'})
pr=pp.merge(pa,on=['date','gid','pn']).drop_duplicates(['date','gid','pn']); pr['yy']=pr.yP*pr.yA; pr['aa']=pr.aP*pr.aA
gp=pr.groupby('gid').agg(yy=('yy','sum'),aa=('aa','sum'),npair=('yy','size')).reset_index(); gp['gid']=gp.gid.astype(str); gp['PR']=gp.yy/gp.aa
GF=S.GF.copy(); GF['gid']=GF.gid.astype(str)
tq=tq040.load(S.GF); tq['src']='capture'
fill=pd.DataFrame(json.load(open(H/'espn_fill_totals.json')))
if len(fill):
    fill=fill.dropna(subset=['line','over','under']); po=tq040.american_to_p(fill.over); pu=tq040.american_to_p(fill.under)
    fill['pu']=pu/(po+pu); fill['TQ']=fill.line-fill.pu; fill['src']='espn_fill'
g0=GF.merge(gp,on='gid')
def analyze(tqdf,tag,primary):
    g=g0.merge(tqdf[['gid','line','pu','TQ']],on='gid',how='inner'); s=g[g.npair>=3].reset_index(drop=True)
    dts=np.array(sorted(s.date.unique())); bd={d_:np.flatnonzero(s.date.values==d_) for d_ in dts}
    I=np.random.default_rng(4041).integers(0,len(dts),(NB,len(dts)))
    r0=spearmanr(s.TQ,s.PR).statistic; B=[];BT=[];BG=[]
    q=s.TQ.quantile(1/3)
    def rat(ss): m=ss.TQ<=q; return (ss.yy[m].sum()/ss.aa[m].sum())/(ss.yy[~m].sum()/ss.aa[~m].sum())
    for row in I:
        ii=np.concatenate([bd[d_] for d_ in dts[row]]); ss=s.iloc[ii]
        B.append(spearmanr(ss.TQ,ss.PR).statistic); BT.append(rat(ss)); sg=ss.dropna(subset=['goals']); BG.append(spearmanr(sg.TQ,sg.goals).statistic)
    call='SIGNAL' if (pct(B,2.5)>0 or pct(B,97.5)<0) else 'NO SIGNAL'
    J[tag]=dict(n=len(s),rho=float(r0),ci=[pct(B,2.5),pct(B,97.5)],call=call,third=[float(rat(s)),pct(BT,2.5),pct(BT,97.5)],rho_goals=[float(spearmanr(s.dropna(subset=['goals']).TQ,s.dropna(subset=['goals']).goals).statistic),pct(BG,2.5),pct(BG,97.5)])
    L.append(f'{"PRIMARY" if primary else "sensitivity"} [{tag}] games {len(s)} (>=3 pairs, with total): Spearman ρ(TQ, pair return) {r0:+.3f} [{pct(B,2.5):+.3f}, {pct(B,97.5):+.3f}] -> {call}')
    L.append(f'   bottom-third TQ / rest pair return {rat(s):.3f} [{pct(BT,2.5):.3f}, {pct(BT,97.5):.3f}]; validity: ρ(TQ, actual goals) {J[tag]["rho_goals"][0]:+.3f} [{pct(BG,2.5):+.3f}, {pct(BG,97.5):+.3f}]')
    for ln in (5.5,6.5):
        m=s.line==ln; L.append(f'   line {ln}: games {int(m.sum())}, pair return {s.yy[m].sum()/s.aa[m].sum():.3f}, mean goals {s.goals[m].mean():.2f}')
    return g
L.append('## Part C — pregame DraftKings total (last capture before tip) vs same-player pair cashing')
g=analyze(tq,'captures',True)
if len(fill): analyze(pd.concat([tq,fill[['gid','line','pu','TQ']]]),'captures+espn_fill',False)
# slate level
dp=pr.groupby('date').agg(yy=('yy','sum'),aa=('aa','sum')).reset_index(); dp['PR']=dp.yy/dp.aa
ds=g.groupby('date').agg(TQ=('TQ','mean'),goals=('goals','mean'),n=('gid','size')).reset_index(); dp=dp.merge(ds,on='date')
I=np.random.default_rng(4043).integers(0,len(dp),(NB,len(dp)))
r0=spearmanr(dp.TQ,dp.PR).statistic; B=[spearmanr(dp.TQ.values[i],dp.PR.values[i]).statistic for i in I]
J['slate']=dict(n=len(dp),rho=float(r0),ci=[pct(B,2.5),pct(B,97.5)])
L.append(f'secondary slate level: mean TQ vs date pair return, {len(dp)} dates: ρ {r0:+.3f} [{pct(B,2.5):+.3f}, {pct(B,97.5):+.3f}]')
for dt in ['2026-11-09','2026-12-12']:
    x=dp[dp.date==dt]
    if len(x): x=x.iloc[0]; L.append(f'{dt}: slate mean TQ {x.TQ:.2f} (rank {int((dp.TQ<x.TQ).sum())+1} quietest of {len(dp)}), pair return {x.PR:.3f}')
    gg=g[g.date==dt]; L.append('   '+'; '.join(f'{r.away}@{r.home} line {r.line} pU {r.pu:.2f} goals {r.goals:.0f} PR {r.PR:.2f}' for r in gg.itertuples()))
txt='\n'.join(L); print(txt); (H/'results_c.txt').write_text(txt+'\n'); (H/'results_c.json').write_text(json.dumps(J,indent=1,default=str))
