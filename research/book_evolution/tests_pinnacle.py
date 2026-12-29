"""PREREG P1-P3: Pinnacle no-vig vs Kalshi mid vs retail no-vig on 2026-27 NBA props. -> results/pinnacle.json"""
import json, math, numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
K=pd.read_parquet('data/pin_panel.parquet'); K['split']=np.where(K.day<='2026-11-10','DISC','OOS')
K=K[(K.yes_ask>0)&(K.yes_bid>=0)&(K.yes_ask<1)]
def ll(p,y): p=np.clip(p,1e-3,1-1e-3); return -(y*np.log(p)+(1-y)*np.log(1-p))
def fee(P): return np.ceil(0.07*P*(1-P)*100-1e-9)/100
rng=np.random.default_rng(11)
def paired(df,a,b,B=2000):
    d=ll(df[a].values,df.y.values)-ll(df[b].values,df.y.values); t=pd.DataFrame(dict(d=d,g=df.event_id.values)).groupby('g').d.agg(['sum','size'])
    s=t['sum'].values; n=t['size'].values; obs=s.sum()/n.sum(); bs=[]
    for _ in range(B): i=rng.integers(0,len(s),len(s)); bs.append(s[i].sum()/n[i].sum())
    return dict(diff=round(obs,5),ci90=[round(x,5) for x in np.percentile(bs,[5,95])],p_a_not_better=round(float(np.mean(np.array(bs)>=0)),4),games=len(s),n=len(df))
R={}
P=K.dropna(subset=['nv_Pinnacle']).copy(); P['kmid']=P.mid.clip(.01,.99)
P['pin']=P.nv_Pinnacle
for sp in ['ALL','DISC','OOS']:
    d=P if sp=='ALL' else P[P.split==sp]
    r=dict(n=len(d),games=d.event_id.nunique(),ll_pin=round(ll(d.pin,d.y).mean(),5),ll_kmid=round(ll(d.kmid,d.y).mean(),5),
           brier_pin=round(float(((d.pin-d.y)**2).mean()),5),brier_kmid=round(float(((d.kmid-d.y)**2).mean()),5),
           pin_minus_kmid=paired(d,'pin','kmid'),hit=round(d.y.mean(),4),mean_pin=round(d.pin.mean(),4),mean_kmid=round(d.kmid.mean(),4),
           median_spread=round(float((d.yes_ask-d.yes_bid).median()),3),pin_overround=round(float(d.ovr_Pinnacle.median()),4))
    db=d.dropna(subset=['nv_Bovada'])
    if len(db)>100: r['bov_vs_pin']=paired(db.assign(bov=db.nv_Bovada),'bov','pin'); r['ll_bov']=round(ll(db.nv_Bovada,db.y).mean(),5)
    dd=d.dropna(subset=['nv_DraftKings'])
    if len(dd)>100: r['dk_vs_pin']=paired(dd.assign(dk=dd.nv_DraftKings),'dk','pin')
    R[f'P1_{sp}']=r
# retail-only bigger set: Bovada vs Kalshi mid
Bv=K.dropna(subset=['nv_Bovada']).copy(); Bv['kmid']=Bv.mid.clip(.01,.99); Bv['bov']=Bv.nv_Bovada
R['P1_bovada_vs_kmid_ALL']=paired(Bv,'bov','kmid'); R['P1_bovada_vs_kmid_OOS']=paired(Bv[Bv.split=='OOS'],'bov','kmid')
# P2 blend
L=lambda p: np.log(np.clip(p,1e-3,1-1e-3)/(1-np.clip(p,1e-3,1-1e-3)))
for name,df,col in [('P2_pin',P,'pin'),('P2_bov',Bv,'bov')]:
    D=df[df.split=='DISC']; O=df[df.split=='OOS'].copy()
    X=lambda x: np.c_[L(x.kmid),L(x[col])-L(x.kmid)]
    m=LogisticRegression(C=1e6,max_iter=1000).fit(X(D),D.y); O['blend']=m.predict_proba(X(O))[:,1]
    R[name]=dict(coef_logit_kmid=round(float(m.coef_[0][0]),3),coef_gap=round(float(m.coef_[0][1]),3),blend_vs_kmid_OOS=paired(O,'blend','kmid'),n_disc=len(D),n_oos=len(O))
# P3 bet tests
def bets(df,col,thr=0.03):
    fy=fee(df.yes_ask); fn=fee(df.no_ask); ey=df[col]-(df.yes_ask+fy); en=(1-df[col])-(df.no_ask+fn)
    yes=(ey>=thr)&(ey>=en)&(df.yes_ask<0.99); no=(en>=thr)&(en>ey)&(df.no_ask<0.99)&(df.no_ask>0)
    prof=np.where(yes,df.y-df.yes_ask-fy,np.where(no,(1-df.y)-df.no_ask-fn,np.nan))
    out={}
    for sp in ['DISC','OOS']:
        mm=(df.split==sp).values&~np.isnan(prof); pr=prof[mm]; g=df.event_id.values[mm]
        if len(pr)<5: out[sp]=dict(n=int(len(pr))); continue
        t=pd.DataFrame(dict(p=pr,g=g)).groupby('g').p.agg(['sum','size']); mu=t['sum'].sum()/t['size'].sum(); G=len(t)
        se=math.sqrt(((t['sum']-mu*t['size'])**2).sum()*G/(G-1))/t['size'].sum() if G>1 else np.nan
        out[sp]=dict(n=int(len(pr)),games=G,ev_per_contract=round(mu,4),z=round(mu/se,2) if se else None,p=math.erfc(abs(mu/se)/math.sqrt(2)) if se else None,yes_share=round(float(yes[mm].mean()),3))
    return out
R['P3_pin']=bets(P,'pin'); R['P3_bov']=bets(Bv,'bov')
# disagreement diagnostics: when |pin - kmid|>=0.05 who was closer?
dg=P[(P.pin-P.kmid).abs()>=0.05]
R['disagree_5pp']=dict(n=len(dg),games=dg.event_id.nunique(),ll_pin=round(ll(dg.pin,dg.y).mean(),4),ll_kmid=round(ll(dg.kmid,dg.y).mean(),4),pin_side_hit=round(float(np.mean(np.where(dg.pin>dg.kmid,dg.y,1-dg.y))),4))
R['timing']=dict(median_pin_age_min=float(P.pin_age_min.median()),median_kalshi_age_min=float(P.k_age_min.median()))
json.dump(R,open('results/pinnacle.json','w'),indent=1,default=float); print(json.dumps(R,indent=1,default=float))
