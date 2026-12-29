import pandas as pd, numpy as np, math
X=pd.read_parquet('rung_pairs_graded.parquet')
X['OU']=X.rec_over*(1-X.ryd_over); X['UO']=(1-X.rec_over)*X.ryd_over
def fee(c,coef=0.07): return math.ceil(coef*c*(1-c)*100-1e-9)/100 if 0<c<1 else 0.0
def boot(d,B=2000,seed=11):
    rng=np.random.default_rng(seed)
    g=d.groupby('event_id')[['hit','ct']].sum(); H=g.hit.values; C=g.ct.values
    idx=rng.integers(0,len(g),size=(B,len(g)))
    r=(H[idx].sum(1)-C[idx].sum(1))/C[idx].sum(1)
    # J bootstrap
    g2=d.groupby('event_id')[['hit','pa']].sum(); H2=g2.hit.values; P2=g2.pa.values
    j=H2[idx].sum(1)/P2[idx].sum(1)
    return np.percentile(r,2.5),np.percentile(r,97.5),np.percentile(j,2.5),np.percentile(j,97.5)
rows=[]
def summ(d,pat,label,a,b):
    if len(d)==0: return
    d=d.copy(); d['hit']=d[pat]; d['pa']=a.loc[d.index]*b.loc[d.index]
    d['ct']=[c+fee(c) for c in d.pa]
    lo,hi,jlo,jhi=boot(d)
    rows.append(dict(rule=label,pat=pat,n=len(d),games=d.event_id.nunique(),joint_hit=d.hit.mean(),prod_ask=d.pa.mean(),
       J=d.hit.mean()/d.pa.mean(),J_lo=jlo,J_hi=jhi,roi_taker=(d.hit.sum()-d.ct.sum())/d.ct.sum(),roi_lo=lo,roi_hi=hi,
       mean_cost_taker=d.ct.mean(), H_breakeven=d.pa.mean()/d.hit.mean()))
for pat,a,b in [('OO',X.over_rec,X.over_ryd),('UU',X.under_rec,X.under_ryd)]:
    Y=X.assign(sa=a,sb=b,mn=np.minimum(a,b),prod=a*b)
    # one per player-game: among rung pairs with both side asks>=0.75 choose max product (safest)
    s=Y[(Y.sa>=0.75)&(Y.sb>=0.75)].sort_values('prod',ascending=False).groupby(['event_id','player']).head(1)
    summ(s,pat,'1/player-game: safest pair both>=0.75',s.sa,s.sb)
    summ(s[s.week>=14],pat,'  same, wk14-15',s.sa,s.sb)
    summ(s[s.week<=13],pat,'  same, wk8-13',s.sa,s.sb)
    # one per player-game: pair whose product is closest to 0.5 (balanced)
    s2=Y.assign(dd=(Y['prod']-0.5).abs()).sort_values('dd').groupby(['event_id','player']).head(1)
    summ(s2,pat,'1/player-game: product closest to 0.50',s2.sa,s2.sb)
    m=X[X.rec_is_main & X.ryd_is_main]
    summ(m,pat,'main x main',a,b)
# cross-side controls on main lines
m=X[X.rec_is_main & X.ryd_is_main]
summ(m,'OU','main x main cross-side rec O + ryd U',m.over_rec,m.under_ryd)
summ(m,'UO','main x main cross-side rec U + ryd O',m.under_rec,m.over_ryd)
R=pd.DataFrame(rows); R.to_csv('dedupe_summary.csv',index=False)
print(R.round(4).to_string())
