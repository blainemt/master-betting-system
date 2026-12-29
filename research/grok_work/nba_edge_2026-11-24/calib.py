"""Task 2: market-anchored calibration on paper legs (A). Fit DISC (<=Nov15), eval OOS (Nov16-23). Read-only."""
import pandas as pd, numpy as np, json
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
k=pd.read_parquet('/workspace/master-betting/research/mass_search/data/k_legs.parquet'); k=k[k.league=='nba'].copy()
k['split']=np.where(k.day<='2026-11-15','disc',np.where(k.day<='2026-11-19','val','hold'))
eps=1e-4; L=lambda p: np.log(np.clip(p,eps,1-eps)/(1-np.clip(p,eps,1-eps)))
k['la']=L(k.ask); k['lm']=L(k.model_p); k['res']=k.lm-k.la
D=k[k.split=='disc']; O=k[k.split!='disc']
def fit_lr(X,y): m=LogisticRegression(C=1e6,max_iter=1000); m.fit(X,y); return m
preds={}
preds['K_ask']=O.ask.values
preds['M_raw']=O.model_p.values
iso=IsotonicRegression(out_of_bounds='clip',y_min=.001,y_max=.999).fit(D.model_p,D.y); preds['M_iso']=iso.predict(O.model_p)
ms=fit_lr(D[['lm']],D.y); preds['M_shrink']=ms.predict_proba(O[['lm']])[:,1]
ka=fit_lr(D[['la']],D.y); preds['K_recal']=ka.predict_proba(O[['la']])[:,1]
bl=fit_lr(D[['la','res']],D.y); preds['BLEND']=bl.predict_proba(O[['la','res']])[:,1]
def brier(p,y): return np.mean((p-y)**2)
def ll(p,y): p=np.clip(p,1e-4,1-1e-4); return -np.mean(y*np.log(p)+(1-y)*np.log(1-p))
y=O.y.values; g=O.game.values; ug=np.unique(g); gi={x:i for i,x in enumerate(ug)}; gidx=np.array([gi[x] for x in g])
rng=np.random.default_rng(7)
def paired(pa,pb,f,B=2000):
    # game-cluster bootstrap of difference in loss (a-b)
    la=(pa-y)**2 if f=='brier' else -(y*np.log(np.clip(pa,1e-4,1))+(1-y)*np.log(np.clip(1-pa,1e-4,1)))
    lb=(pb-y)**2 if f=='brier' else -(y*np.log(np.clip(pb,1e-4,1))+(1-y)*np.log(np.clip(1-pb,1e-4,1)))
    s=np.bincount(gidx,la-lb); n=np.bincount(gidx)
    obs=s.sum()/n.sum(); bs=[]
    for _ in range(B):
        idx=rng.integers(0,len(ug),len(ug)); bs.append(s[idx].sum()/n[idx].sum())
    bs=np.array(bs); return obs, np.percentile(bs,[5,95]).tolist(), float((bs>=0).mean())  # p that a is not better
res=dict(n_disc=len(D),games_disc=D.game.nunique(),n_oos=len(O),games_oos=O.game.nunique(),
 blend_coef=dict(intercept=float(bl.intercept_[0]),w_logit_ask=float(bl.coef_[0][0]),w_model_residual=float(bl.coef_[0][1])),
 shrink_coef=dict(a=float(ms.intercept_[0]),b=float(ms.coef_[0][0])),scores={})
for kname,p in preds.items():
    res['scores'][kname]=dict(brier=round(brier(p,y),5),logloss=round(ll(p,y),5))
for kname in ['M_raw','M_iso','M_shrink','K_recal','BLEND']:
    for f in ['brier','logloss']:
        o,ci,pv=paired(preds[kname],preds['K_ask'],f)
        res['scores'][kname][f'{f}_minus_K']=dict(diff=round(o,6),ci90=[round(c,6) for c in ci],p_not_better=round(pv,4))
# residual weight bootstrap on DISC (cluster) and refit on OOS
def boot_coef(df,B=500):
    gs=df.game.unique(); grp={gg:ix for gg,ix in df.groupby('game').indices.items()}; cs=[]
    for _ in range(B):
        pick=rng.choice(gs,len(gs)); ix=np.concatenate([grp[x] for x in pick]); s=df.iloc[ix]
        cs.append(fit_lr(s[['la','res']],s.y).coef_[0][1])
    return np.percentile(cs,[2.5,97.5]).tolist()
res['resid_weight_disc_ci95']=boot_coef(D)
bo=fit_lr(O[['la','res']],O.y); res['resid_weight_oos_refit']=float(bo.coef_[0][1]); res['resid_weight_oos_ci95']=boot_coef(O)
# reliability at top: model>=.9 / blend
O=O.assign(blend=preds['BLEND'],iso=preds['M_iso'])
rel=[]
for lo,hi in [(0,.25),(.25,.5),(.5,.75),(.75,.85),(.85,.9),(.9,1.01)]:
    s=O[(O.ask>=lo)&(O.ask<hi)]
    rel.append(dict(ask_band=f'{lo}-{hi}',n=len(s),hit=round(s.y.mean(),4),ask=round(s.ask.mean(),4),model=round(s.model_p.mean(),4),blend=round(s.blend.mean(),4)))
res['reliability_by_ask_oos']=rel
# blend edge bets OOS
fee=np.ceil(0.07*O.ask*(1-O.ask)*100)/100
e=O[(O.blend-O.ask-fee)>0.02]; f2=np.ceil(0.07*e.ask*(1-e.ask)*100)/100
pnl=np.where(e.y==1,1-e.ask-f2,-e.ask-f2)
res['blend_edge_bets_oos']=dict(n=len(e),games=e.game.nunique(),hit=float(e.y.mean()) if len(e) else None,roi=float(pnl.sum()/(e.ask+f2).sum()) if len(e) else None)
json.dump(res,open('calibration.json','w'),indent=1); print(json.dumps(res,indent=1))
