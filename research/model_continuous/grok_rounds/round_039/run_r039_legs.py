#!/usr/bin/env python3
"""Round 039 Part B-leg and Part C. See PREREG.md. Paper only, read-only inputs."""
import sys, numpy as np, pandas as pd, json
from pathlib import Path
from scipy.stats import spearmanr
H=Path(__file__).resolve().parent; G=H.parent
sys.path.insert(0,str(G/'round_029')); sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig029 as S
P=S.P.copy(); GF=S.GF.copy(); NB=2000; L=[]; J={}
def pct(x,q):
    x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
P['isP']=P.series=='KXNHLPTS'
pp=P[P.isP][['date','gid','pn','y','no_ask','role']].rename(columns={'y':'yP','no_ask':'aP','role':'roleP'})
pa=P[~P.isP][['date','gid','pn','y','no_ask','role']].rename(columns={'y':'yA','no_ask':'aA','role':'roleA'})
pr=pp.merge(pa,on=['date','gid','pn']).drop_duplicates(['date','gid','pn'])
pr['yy']=pr.yP*pr.yA; pr['aa']=pr.aP*pr.aA; pr['cls']=np.where((pr.aP<=0.90)&(pr.aA<=0.90),'LO','HI')
pr['role']=np.where(pr.roleP.isin(['TOP','D_PP','F_PP2']),pr.roleP,'other')
ld=np.array(sorted(pr.date.unique())); LI=np.random.default_rng(3931).integers(0,len(ld),(NB,len(ld)))
def lift(s):
    a=s.groupby('date')[['yy','aa','yP','aP','yA','aA']].sum().reindex(ld).fillna(0).values
    f=lambda x:(x[...,0]/x[...,1])/((x[...,2]/x[...,3])*(x[...,4]/x[...,5])); g=lambda x:x[...,0]/x[...,1]
    Sm=a[LI].sum(1)
    with np.errstate(all='ignore'): bl=f(Sm); br=g(Sm)
    t=a.sum(0); return float(f(t)),pct(bl,2.5),pct(bl,97.5),float(g(t)),pct(br,2.5),pct(br,97.5)
L.append(f'## Part B-leg: {len(pr)} same-player PTS+AST pairs (co-cash lift; pair return R = both-cash / Σ ask_P·ask_A)')
for lab,m in [('ALL',pr.index==pr.index),('LO (both <= .90)',pr.cls=='LO'),('HI (any > .90)',pr.cls=='HI')]+[(f'role {r_}',pr.role==r_) for r_ in ['TOP','D_PP','F_PP2','other']]+[(f'TOP LO',(pr.role=='TOP')&(pr.cls=='LO')),(f'TOP HI',(pr.role=='TOP')&(pr.cls=='HI'))]:
    s=pr[m]; v=lift(s); J.setdefault('legs',{})[lab]=dict(n=len(s),lift=v[0],lift_ci=v[1:3],R=v[3],R_ci=v[4:6],meanask=float(s.aa.mean()))
    L.append(f'{lab}: n {len(s)}; lift {v[0]:.3f} [{v[1]:.3f}, {v[2]:.3f}]; pair R {v[3]:.3f} [{v[4]:.3f}, {v[5]:.3f}]; mean pair price {s.aa.mean():.3f}')
# ---------- Part C
gp=pr.groupby('gid').agg(yy=('yy','sum'),aa=('aa','sum'),npair=('yy','size')).reset_index(); gp['PR']=gp.yy/gp.aa
GF['gid']=GF.gid.astype(str); gp['gid']=gp.gid.astype(str)
g=GF.merge(gp,on='gid',how='inner')
dp=pr.groupby('date').agg(yy=('yy','sum'),aa=('aa','sum'),npair=('yy','size')).reset_index(); dp['PR']=dp.yy/dp.aa
dg=g.groupby('date').agg(ngames=('gid','size'),goals=('goals','mean'),BX=('BX','mean')).reset_index(); dp=dp.merge(dg,on='date',how='left')
dp['rankPR']=dp.PR.rank(ascending=False).astype(int); dp['rankLowGoals']=dp.goals.rank()
L.append(f'## Part C: {len(g)} games with pairs matched to game flags (of {len(gp)}); {len(dp)} dates, {int(dp.goals.isna().sum())} without matched games')
L.append(f'All dates: median PR {dp.PR.median():.3f}, median slate goals {dp.goals.median():.2f}')
for dt in ['2026-11-09','2026-12-12']:
    r_=dp[dp.date==dt].iloc[0]; gg=g[g.date==dt].sort_values('PR',ascending=False)
    L.append(f'{dt}: PR {r_.PR:.3f} (rank {r_.rankPR}/{len(dp)}), {int(r_.ngames)} games, mean goals {r_.goals:.2f} (rank {r_.rankLowGoals:.0f} lowest of {int(dp.goals.notna().sum())}), pairs {int(r_.npair)}, slate BX {r_.BX:.2f}')
    L.append('   games: '+'; '.join(f'{x.away}@{x.home} {x.goals:.0f}g PR {x.PR:.2f} ({int(x.npair)} pairs) BX {x.BX:.2f} SEL {x.SEL:.0f}' for x in gg.itertuples()))
L.append('Top 6 dates by PR: '+'; '.join(f'{x.date} PR {x.PR:.2f} goals {x.goals:.2f} games {int(x.ngames)}' for x in dp.sort_values('PR',ascending=False).head(6).itertuples()))
gd=np.array(sorted(g.date.unique())); GI=np.random.default_rng(3941).integers(0,len(gd),(NB,len(gd))); byd={d_:np.flatnonzero(g.date.values==d_) for d_ in gd}
def rho(col,src=None,minp=3):
    s=g[(g.npair>=minp)&g[col].notna()].reset_index(drop=True); bd={d_:np.flatnonzero(s.date.values==d_) for d_ in gd}
    r0=spearmanr(s[col],s.PR).statistic; B=[]
    for row in GI:
        ii=np.concatenate([bd[d_] for d_ in gd[row] if d_ in bd]); B.append(spearmanr(s[col].values[ii],s.PR.values[ii]).statistic)
    return len(s),float(r0),pct(B,2.5),pct(B,97.5),s
def third(col,s):
    q=s[col].quantile(1/3); lo=s[col]<=q
    def rat(ss,mm): return (ss.yy[mm].sum()/ss.aa[mm].sum())/(ss.yy[~mm].sum()/ss.aa[~mm].sum())
    B=[]; bd={d_:np.flatnonzero(s.date.values==d_) for d_ in gd}
    for row in GI:
        ii=np.concatenate([bd[d_] for d_ in gd[row] if d_ in bd]); ss=s.iloc[ii].reset_index(drop=True); mm=(ss[col]<=q).values
        if mm.any() and (~mm).any(): B.append(rat(ss,mm))
    return float(rat(s,lo.values)),pct(B,2.5),pct(B,97.5)
L.append('## Signal tests (game level, games with >= 3 pairs; date-clustered CI)')
for col,lab in [('BX','PRIMARY BX (recent-5 scoring proxy)'),('MM','secondary MM (goalie mismatch)'),('SEL','secondary SEL (non-usual goalie or B2B)'),('goals','outcome check: actual goals (not pregame)')]:
    n,r0,lo,hi,s=rho(col); call='SIGNAL' if (lo>0 or hi<0) else 'NO SIGNAL'
    extra=''
    if col in ('BX','MM'):
        t_,tl,th=third(col,s); extra=f'; PR bottom third / rest {t_:.3f} [{tl:.3f}, {th:.3f}]'
    if col=='SEL':
        m=s.SEL==1; extra=f'; PR SEL {s.yy[m].sum()/s.aa[m].sum():.3f} (n {int(m.sum())}) vs not {s.yy[~m].sum()/s.aa[~m].sum():.3f}'
    J.setdefault('signals',{})[col]=dict(n=n,rho=r0,ci=[lo,hi],call=call)
    L.append(f'{lab}: n {n}; Spearman ρ(signal, PR) {r0:+.3f} [{lo:+.3f}, {hi:+.3f}] -> {call}{extra}')
d2=dp.dropna(subset=['BX']); DI=np.random.default_rng(3942).integers(0,len(d2),(NB,len(d2)))
r0=spearmanr(d2.BX,d2.PR).statistic; B=[spearmanr(d2.BX.values[i],d2.PR.values[i]).statistic for i in DI]
L.append(f'secondary date level: slate mean BX vs PR_d, n {len(d2)}; ρ {r0:+.3f} [{pct(B,2.5):+.3f}, {pct(B,97.5):+.3f}]')
dz=dp.dropna(subset=['goals']); r1=spearmanr(dz.goals,dz.PR).statistic; L.append(f'outcome check date level: slate mean goals vs PR_d ρ {r1:+.3f}')
txt='\n'.join(L); print(txt); (H/'results_legs.txt').write_text(txt+'\n'); (H/'results_legs.json').write_text(json.dumps(J,indent=1,default=str))
