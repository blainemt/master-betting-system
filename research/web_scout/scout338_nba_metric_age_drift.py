"""scout-2026-12-11-338: metric-specific NBA in-season age drift (after Brahme & Franks arXiv 2609.33752: athletic metrics like blocks/OREB peak early 20s, shooting mid-20s+).
Extends #294 (points) to reb, oreb, blk, ast, tpm vs trailing EWM, and to book rebounds/assists/threes props by age band. Read-only, exploratory."""
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
d=pd.read_pickle('data/nba_factors/player_features.pkl')
d=d[d.dnp==0].sort_values(['pid','date']); g=d.groupby(['pid','season'])
d['min_prior']=g['min'].transform(lambda s:s.shift().ewm(halflife=8,min_periods=8).mean())
bands=[0,22,24,28,31,45]; labs=['<=22','22-24','24-28','28-31','31+']
d['ab']=pd.cut(d.age,bands,labels=labs)
s=d[(d.min_prior>=20)&d.season.isin([2023,2024,2025])].copy()
P('A. stat minus trailing EWM (hl 8, >=8 prior games, prior min>=20), per-36-normalized ratio = mean residual / mean prior; 2023-25 pooled and by season for 31+')
for st in ['pts','reb','oreb','dreb','blk','ast','tpm','min']:
    pr=s.groupby(['pid','season'])[st].transform(lambda x:x.shift().ewm(halflife=8,min_periods=8).mean()) if False else None
for st in ['pts','reb','oreb','dreb','blk','ast','tpm','min']:
    s[st+'_p']=s.groupby(['pid','season'])[st].transform(lambda x:x.shift().ewm(halflife=8,min_periods=8).mean())
row=[]
for st in ['pts','reb','oreb','dreb','blk','ast','tpm','min']:
    t=s[s[st+'_p'].notna()]; r=t[st]-t[st+'_p']
    line=[st]
    for b in labs:
        m=t.ab==b; line.append(f"{b}:{r[m].mean()/t[st+'_p'][m].mean()*100:+.1f}%")
    m31=t.ab=='31+'; bys=[f"{y}:{(r[m31&(t.season==y)].mean()/t[st+'_p'][m31&(t.season==y)].mean()*100):+.1f}%" for y in (2023,2024,2025)]
    P('  '+' '.join(line)+' | 31+ by season '+' '.join(bys)+f" | n31+={int(m31.sum())}")
P('B. book props over side: y minus no-vig market_p by age band (2023-25 seasons as in cache)')
f=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','age']]
f['gid']=f.gid.astype(str); f['pid']=f.pid.astype(str)
for mk in ['points','rebounds','assists','threes']:
    x=pd.read_pickle(f'data/projection_cache/nba_{mk}_scored.pkl')
    if 'modal' in x.columns: x=x[x.modal==True] if x.modal.dtype==bool else x
    x['gid']=x.gid.astype(str); x['pid']=x.pid.astype(str)
    x=x.merge(f,on=['gid','pid'],how='left'); x=x[x.age.notna()]
    dt=pd.to_datetime(x.date); x['season']=np.where(dt.dt.month>=9,dt.dt.year,dt.dt.year-1); x['rm']=x.y-x.market_p
    x['ab']=pd.cut(x.age,bands,labels=labs)
    def cse(q):
        gg=q.groupby('gid').rm.sum(); return float(np.sqrt(len(gg)*gg.var(ddof=0))/len(q))
    parts=[]
    for b in labs:
        q=x[x.ab==b]; parts.append(f"{b}:{q.rm.mean():+.4f}(n{len(q)})")
    q31=x[x.ab=='31+']; bys=' '.join(f"{y}:{q31[q31.season==y].rm.mean():+.4f}" for y in sorted(q31.season.unique()))
    P(f"  {mk:9s} pooled {x.rm.mean():+.4f} n {len(x)} | "+' '.join(parts)+f" | 31+ se {cse(q31):.4f} | 31+ minus pooled {q31.rm.mean()-x.rm.mean():+.4f} | 31+ by season {bys}")
    hi=x[(x.ab=='31+')&(x.market_p>=0.70)]; lo=x[(x.ab=='31+')&(x.market_p<=0.30)]
    P(f"     31+ over side at market_p>=0.70: n {len(hi)} y-mkt {hi.rm.mean():+.4f} | at market_p<=0.30 (=under>=0.70): n {len(lo)} y-mkt {lo.rm.mean():+.4f}")
open('research/web_scout/scout338_nba_metric_age_drift.out.txt','w').write('\n'.join(out)+'\n')
