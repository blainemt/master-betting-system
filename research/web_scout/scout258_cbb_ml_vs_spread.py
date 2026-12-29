# scout258: Fodor et al. (2012) ML-vs-spread test on CBB book closes. Within the same close spread (and spread juice),
# does a home ML that is richer than usual predict the home margin residual vs the spread? read-only, exploratory
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
imp=lambda o: np.where(o<0,-o/(-o+100),100/(o+100))
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['home_spread','home_ml','away_ml','home_spread_odds','away_spread_odds'])
cl=cl.sort_values('priority').drop_duplicates('game_id')
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True]
d=g[['game_id','home_score','away_score']].merge(cl,on='game_id')
ph,pa=imp(d.home_ml.values),imp(d.away_ml.values); d['pml']=ph/(ph+pa)
sh,sa=imp(d.home_spread_odds.values),imp(d.away_spread_odds.values); d['psp']=sh/(sh+sa)
d['r']=(d.home_score-d.away_score)+d.home_spread
d=d[(d.home_spread.abs()<=20)&(d.pml>0.02)&(d.pml<0.98)]
P('games',len(d),'seasons',sorted(d.season.unique().tolist()),'books',d.book.value_counts().head(3).to_dict())
lg=lambda p: np.log(p/(1-p))
tr=d[d.season<=2025].copy(); te=d[d.season>=2026].copy()
# expected logit(pml) given spread and spread-juice: OLS on train with spread, spread^2, spread^3, logit(psp)
def X(x): s=x.home_spread.values; return np.column_stack([np.ones(len(x)),s,s**2,s**3,lg(x.psp.values)])
b,*_=np.linalg.lstsq(X(tr),lg(tr.pml.values),rcond=None)
for x in (tr,te): x['e']=lg(x.pml.values)-X(x)@b
q=np.quantile(tr.e,[0.2,0.4,0.6,0.8]); P('train e quintile cuts (logit)',np.round(q,3).tolist(),'| e sd train',round(tr.e.std(),3))
for name,x in (('train <=2025',tr),('holdout 2026+',te)):
    x['qq']=np.searchsorted(q,x.e)
    P(f'== {name} n={len(x)}')
    for k in range(5):
        y=x[x.qq==k]; nz=y[y.r!=0]
        P(f'  e quintile {k+1} (1=ML cheaper on home than spread implies): n={len(y):5d} mean home resid {y.r.mean():+5.2f} (se {y.r.std()/np.sqrt(len(y)):.2f}) home cover {100*(nz.r>0).mean():5.1f}% sd resid {y.r.std():5.2f}')
    bb=np.polyfit(x.e,x.r,1)[0]; P(f'  slope of home resid on e: {bb:+.2f} pts per logit unit')
    # alt-cushion relevance: favorite +-10 cushions
    fav=np.where(x.home_spread<=0,1,-1); fr=x.r*fav; top=x.e*fav>=np.quantile((tr.e*np.where(tr.home_spread<=0,1,-1)),0.8); bot=x.e*fav<=np.quantile((tr.e*np.where(tr.home_spread<=0,1,-1)),0.2)
    for lbl,m in (('fav ML rich (top20% e toward fav)',top),('fav ML cheap (bottom20%)',bot),('middle',~(top|bot))):
        z=fr[m]; P(f'    {lbl:34s} n={m.sum():5d} fav resid {z.mean():+5.2f} | fav covers spread-8 (resid>-8) {100*(z>-8).mean():5.1f}% | dog +8 holds (resid<8) {100*(z<8).mean():5.1f}%')
open('research/web_scout/scout258_cbb_ml_vs_spread.out.txt','w').write('\n'.join(out)+'\n')
