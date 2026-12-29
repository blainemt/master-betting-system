"""scout-2026-12-11-346: kill-check for #345/#173. Does the NHL thin-coverage (1-2 books) under lean survive pre-game role controls
(o_ewma5 = opportunity EWM, defense, pp_unit_ewm5) and does our own model p (poisson/nb columns) already capture it? Read-only, exploratory."""
import pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
def ols_cl(y,X,g):
    X=np.column_stack([np.ones(len(y))]+[np.asarray(c,float) for c in X]); y=np.asarray(y,float)
    XtXi=np.linalg.inv(X.T@X); b=XtXi@X.T@y; e=y-X@b
    M=np.zeros((X.shape[1],X.shape[1]))
    for gi in np.unique(g):
        s=X[g==gi].T@e[g==gi]; M+=np.outer(s,s)
    V=XtXi@M@XtXi; return b,np.sqrt(np.diag(V))
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
def se_g(q,col):
    gg=q.groupby('event_id')[col].sum(); return float(np.sqrt(len(gg)*gg.var(ddof=0))/len(q))
rows=[]
for m in ['points','sog']:
    x=pd.read_pickle(f'data/projection_cache/nhl_{m}_scored.pkl'); x['k']=x.event_id.astype(str)+'|'+x.pid.astype(str)
    nbk=x.groupby('k').books.sum().rename('nbk'); md=x[x.modal].drop_duplicates('k').merge(nbk,left_on='k',right_index=True); md['mkt']=m; rows.append(md)
d=pd.concat(rows); d['thin']=(d.nbk<=2).astype(int)
P('A. columns sanity: poisson/nb range', d.poisson.describe()[['min','mean','max']].round(3).to_dict(), d.nb.describe()[['min','mean','max']].round(3).to_dict())
P('   corr(poisson, market_p)', round(d[['poisson','market_p']].corr().iloc[0,1],3), 'corr(nb,market_p)', round(d[['nb','market_p']].corr().iloc[0,1],3))
P('B. role mix thin vs 3+ (points market)')
pt=d[d.mkt=='points']
for nm,q in [('thin',pt[pt.thin==1]),('3+',pt[pt.thin==0])]:
    P(f"  {nm}: n {len(q)} o_ewma5 {q.o_ewma5.mean():.2f} defense {q.defense.mean():.2f} pp_unit_ewm5 {q.pp_unit_ewm5.mean():.2f} market_p {q.market_p.mean():.3f} line {q.line.mean():.2f}")
P('C. OLS of (y - market_p) on thin + market dummy (+ controls), event-clustered se, all NHL points+sog modal rows')
d=d.dropna(subset=['o_ewma5','defense','pp_unit_ewm5']).copy()
g=pd.factorize(d.event_id)[0]; res=d.y-d.market_p
for nm,cols in [('base',[]),('controls',['o_ewma5','defense','pp_unit_ewm5'])]:
    X=[d.thin,(d.mkt=='points').astype(int),d.market_p]+[d[c] for c in cols]
    b,se=ols_cl(res,X,g)
    P(f"  {nm}: thin coef {b[1]:+.4f} (se {se[1]:.4f}) n {len(d)}")
P('D. high-p points unders (market p_under>=0.70): hit vs market p and vs our model p (1-poisson, 1-nb), by coverage and by o_ewma5 tercile')
h=d[(d.mkt=='points')&(d.market_p<=0.30)].copy()
h['hu']=1-h.y; h['pm']=1-h.market_p; h['pp']=1-h.poisson; h['pn']=1-h.nb
h['gm']=h.hu-h.pm; h['gp']=h.hu-h.pp; h['gn']=h.hu-h.pn
for nm,q in [('thin',h[h.thin==1]),('3+',h[h.thin==0]),('all',h)]:
    if len(q)<25: P(f"  {nm}: n {len(q)}"); continue
    P(f"  {nm:5s} n {len(q):4d} hit {q.hu.mean():.3f} mkt p {q.pm.mean():.3f} (gap {q.gm.mean():+.4f} se {se_g(q,'gm'):.4f}) model-pois p {q.pp.mean():.3f} (gap {q.gp.mean():+.4f}) model-nb p {q.pn.mean():.3f} (gap {q.gn.mean():+.4f})")
h['ter']=pd.qcut(h.o_ewma5,3,labels=['low','mid','high'])
for t in ['low','mid','high']:
    q=h[h.ter==t]; P(f"  o_ewma5 {t:4s} n {len(q):4d} gap vs mkt {q.gm.mean():+.4f} (se {se_g(q,'gm'):.4f}) thin share {q.thin.mean():.2f} defense {q.defense.mean():.2f}")
for dv in [0,1]:
    q=h[h.defense==dv]
    if len(q)>=25: P(f"  defense={dv} n {len(q)} gap vs mkt {q.gm.mean():+.4f} (se {se_g(q,'gm'):.4f})")
open('research/web_scout/scout346_nhl_thin_toi_control.out.txt','w').write('\n'.join(out)+'\n')
