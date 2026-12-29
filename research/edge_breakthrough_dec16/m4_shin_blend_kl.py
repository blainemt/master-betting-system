"""Mission 4 (+ full-season part of Mission 1): Shin devig vs multiplicative, walk-forward log-odds blend, KL ranking,
Exp231 veto, structural Under/NO, on FULL SEASONS of book main lines (fs_parlay_legs consensus_main/book_contract pairs).
Folds: 2023-24 -> 2024-25 ; 2023-24..2024-25 -> 2025-26 (NBA/NFL/NHL). Prices are BOOK proxies (no historical Kalshi books exist on disk).
Taker = vigged book price + exact Kalshi taker fee; 'maker proxy' = resting at Shin fair (0 fee) with adverse-selection stress."""
import pandas as pd, numpy as np, os, sys, json
from scipy.stats import norm
from scipy.special import logit, expit
from sklearn.linear_model import LogisticRegression
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H); from common import *
cols=['sport','season','date','gid','player_key','market','side','line','ask','fair','hit','price_source','f_mean','f_sd','actual']
d=pd.read_parquet('/workspace/master-betting/research/freebuff_runs/fs_parlay_legs.parquet',columns=cols)
d=d[d.price_source.isin(['consensus_main','book_contract'])&d.sport.isin(['NBA','NFL','NHL'])]
k=['sport','season','date','gid','player_key','market','line']
y=d[d.side=='YES'].drop_duplicates(k).set_index(k); n=d[d.side=='NO'].drop_duplicates(k).set_index(k)
P=y.join(n[['ask','fair','hit']],rsuffix='_no',how='inner').reset_index()
P=P[(P.ask>0.02)&(P.ask_no>0.02)&(P.ask+P.ask_no>1.0)&(P.ask+P.ask_no<1.25)]
S=P.ask+P.ask_no
P['p_mult']=P.ask/S
P['p_add']=P.ask-(S-1)/2
def shin(a,b):
    s=a+b; lo,hi=0.0,0.4
    for _ in range(60):
        z=(lo+hi)/2
        f=lambda pi: (np.sqrt(z*z+4*(1-z)*pi*pi/s)-z)/(2*(1-z))
        tot=f(a)+f(b); hi=np.where(tot<1,z,hi); lo=np.where(tot<1,lo,z)
    z=(lo+hi)/2; return (np.sqrt(z*z+4*(1-z)*a*a/s)-z)/(2*(1-z))
P['p_shin']=shin(P.ask.values,P.ask_no.values)
def pw(a,b):
    lo,hi=1.0,3.0
    for _ in range(50):
        kk=(lo+hi)/2; t=a**kk+b**kk; lo=np.where(t>1,kk,lo); hi=np.where(t>1,hi,kk)
    return a**((lo+hi)/2)
P['p_pow']=pw(P.ask.values,P.ask_no.values)
P['y']=P.hit.astype(int)
dev=[]
for (sp,se),g in P.groupby(['sport','season']):
    r=dict(sport=sp,season=se,n=len(g))
    for m in ['p_mult','p_add','p_shin','p_pow','fair']:
        p=np.clip(g[m],1e-4,1-1e-4); r['brier_'+m]=np.mean((p-g.y)**2); r['ll_'+m]=-np.mean(g.y*np.log(p)+(1-g.y)*np.log(1-p))
    dev.append(r)
DEV=pd.DataFrame(dev); print(DEV.round(5).to_string(index=False)); DEV.to_csv(H+'/m4_devig_compare.csv',index=False)
# stat model (no market): normal approx from pre-game rolling mean/sd
P['p_stat']=np.clip(1-norm.cdf((P.line-P.f_mean)/np.maximum(P.f_sd,0.5)),0.01,0.99)
P=P[P.f_mean.notna()]
folds=[(['2023-24'],'2024-25'),(['2023-24','2024-25'],'2025-26')]
legs=[]
for tr,te in folds:
    for (sp,mk),g in P.groupby(['sport','market']):
        a=g[g.season.isin(tr)]; b=g[g.season==te].copy()
        if len(a)<300 or len(b)<100: continue
        X=lambda z: np.c_[logit(np.clip(z.p_stat,0.01,0.99)),logit(np.clip(z.p_shin,0.01,0.99))]
        lr=LogisticRegression(C=1.0).fit(X(a),a.y)
        b['p_blend']=lr.predict_proba(X(b))[:,1]; b['w_model']=lr.coef_[0][0]; b['w_market']=lr.coef_[0][1]; b['fold']=te
        legs.append(b)
B=pd.concat(legs)
rows=[]
for side in ('YES','NO'):
    x=B.copy(); x['side']=side
    if side=='YES': x['price']=x.ask; x['p_model']=x.p_blend; x['p_fair']=x.p_shin; x['out']=x.y
    else: x['price']=x.ask_no; x['p_model']=1-x.p_blend; x['p_fair']=1-x.p_shin; x['out']=1-x.y
    rows.append(x)
L=pd.concat(rows)
L['edge_c']=L.p_model-L.price-fee(L.price)
pm=np.clip(L.p_model,1e-4,1-1e-4); pr=np.clip(L.price,1e-4,1-1e-4)
L['kl']=pm*np.log(pm/pr)+(1-pm)*np.log((1-pm)/(1-pr))
L['veto']=(L.p_model>=0.80)&(L.p_fair<0.80) | ((L.p_model-L.price)>=0.03)&False
L.to_parquet(H+'/m4_fullseason_legs.parquet')
res=[]; saved={}
def evals(name,s):
    for liq,price,rate in (('taker',s.price,0.07),('maker_at_shin_fair',s.p_fair,0.0)):
        for kas in ((0,) if liq=='taker' else (0,.25,.5)):
            w=np.where(s.out==1,1-kas,1.0)
            for fold in ('2024-25','2025-26','pooled'):
                ss=s if fold=='pooled' else s[s.fold==fold]
                if len(ss)<50: continue
                ww=w if fold=='pooled' else w[(s.fold==fold).values]
                pp=price if fold=='pooled' else price[(s.fold==fold).values]
                m,lo,hi,p=cluster_ci(roi_rows(pp,ss.out,rate),ss.gid,weights=ww,B=500)
                res.append(dict(strategy=name,liq=liq,adverse=kas,fold=fold,n=len(ss),games=ss.gid.nunique(),hit=ss.out.mean(),price=float(np.mean(pp)),roi=m,lo=lo,hi=hi,p=p))
    saved[name]=s
evals('S1_all_NO_structural',L[L.side=='NO'])
evals('S1b_all_NO_price_0.6-0.9',L[(L.side=='NO')&L.price.between(0.6,0.9)])
evals('S2_blend_edge_pos',L[L.edge_c>0])
for fold_name in ['S3_top10pct_KL','S4_top10pct_cents']:
    pass
pos=L[L.edge_c>0]
q_kl=pos.groupby('fold').kl.transform(lambda s: s.quantile(0.9)); q_c=pos.groupby('fold').edge_c.transform(lambda s: s.quantile(0.9))
evals('S3_top10pct_KL',pos[pos.kl>=q_kl]); evals('S4_top10pct_cents',pos[pos.edge_c>=q_c])
evals('S5_KL_top10_plus_veto',pos[(pos.kl>=q_kl)&~pos.veto])
evals('S6_NO_edge_pos_veto',pos[(pos.side=='NO')&~pos.veto])
R=pd.DataFrame(res); R.to_csv(H+'/m4_results.csv',index=False)
pd.set_option('display.width',250); print(R[R.fold!='pooled'].round(4).to_string(index=False))
for nm,s in saved.items():
    s.assign(date=s.date,outcome=s.out,p_market=s.price,p_model=s.p_model)[['outcome','date','gid','p_market','p_model','fold','sport','market','side']].to_csv(H+f'/preds_m4_{nm}.csv',index=False)
print(B.groupby(['fold','sport','market'])[['w_model','w_market']].first().round(3).to_string())
