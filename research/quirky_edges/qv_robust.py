"""EXPLORATORY (post-hoc, after QV1/QV2 results): is the pregame flip signal more than team half-split habits a book would already use?"""
import pandas as pd, numpy as np, sys, os, json
sys.path.insert(0,'.'); from common import *
pb=pd.read_parquet('data/nba_pbp_features.parquet').sort_values(['date','game_id']).reset_index(drop=True)
# prior road D mean for visitor and prior home D mean for home team (season-to-date + prior season, no lookahead)
vr={}; hr={}; vD=[]; hD=[]
for r in pb.itertuples():
    a=[x for s,x in vr.get(r.away,[]) if s>=r.season-1]; b=[x for s,x in hr.get(r.home,[]) if s>=r.season-1]
    vD.append(np.mean(a[-41:]) if len(a)>=8 else np.nan); hD.append(np.mean(b[-41:]) if len(b)>=8 else np.nan)
    vr.setdefault(r.away,[]).append((r.season,r.D)); hr.setdefault(r.home,[]).append((r.season,r.D))
pb['vD']=vD; pb['hD']=hD
out={}
for era,g in pb.groupby('era'):
    g=g.dropna(subset=['vD','hD','pred_flip'])
    X=np.c_[np.ones(len(g)),g.pred_flip,g.vD,g.hD]; y=g.D.values
    b,res,_,_=np.linalg.lstsq(X,y,rcond=None); e=y-X@b
    # HC0 robust se
    XtXi=np.linalg.inv(X.T@X); V=XtXi@(X.T*(e**2))@X@XtXi; se=np.sqrt(np.diag(V))
    out[era]=dict(n=len(g),coef_predflip=round(b[1],3),se=round(se[1],3),z=round(b[1]/se[1],2),coef_vD=round(b[2],3),coef_hD=round(b[3],3))
    # within visitor-season: flip vs non-flip
    w=pb[pb.era==era].dropna(subset=['flip']); w=w.assign(dm=w.D-w.groupby(['season','away']).D.transform('mean'))
    out[era]['within_visitor_flip_minus_nonflip']=round(w[w.flip==1].dm.mean()-w[w.flip==0].dm.mean(),3)
    # 1H vs 2H split of the effect
    gg=pb[pb.era==era].dropna(subset=['pred_flip'])
    out[era]['tot1_predflip_minus_not']=round(gg[gg.pred_flip==1].tot1.mean()-gg[gg.pred_flip==0].tot1.mean(),2)
    out[era]['tot2_predflip_minus_not']=round(gg[gg.pred_flip==1].tot2.mean()-gg[gg.pred_flip==0].tot2.mean(),2)
    out[era]['full_predflip_minus_not']=round((gg[gg.pred_flip==1].tot1+gg[gg.pred_flip==1].tot2).mean()-(gg[gg.pred_flip==0].tot1+gg[gg.pred_flip==0].tot2).mean(),2)
json.dump(out,open('results/qv_robust.json','w'),indent=1); print(json.dumps(out,indent=1))
