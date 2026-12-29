"""Lift of crew-based point rules vs the unconditional same-side ROI (removes the vig/overs-bias baseline). Holdout = season 2025."""
import pandas as pd, numpy as np, json
rng=np.random.default_rng(11)
D='/workspace/master-betting/data/nba_factors/'
g=pd.read_csv('nba_games_refs_asof.csv',dtype={'gid':str})
c=pd.read_pickle(D+'contracts.pkl'); c['gid']=c.gid.astype(str)
p=c[c.market=='player_points'].merge(g[['gid','crew_whistle','crew_fta_rate','crew_pace48']],on='gid').dropna(subset=['crew_whistle'])
tr=p[p.season<=2024]; ho=p[p.season==2025]
def pay(d,side): return np.where(side=='over',np.where(d.y==1,d.over_med-1,-1.0),np.where(d.y==0,d.under_med-1,-1.0))
def lift(d,mask,side,n=3000):
    r=pd.Series(pay(d,side),index=d.index); gid=d.gid
    m=mask.reindex(d.index).fillna(False)
    df=pd.DataFrame({'g':gid,'r':r,'m':m}); a=df.groupby('g').apply(lambda x:pd.Series({'sr':x.r[x.m].sum(),'sn':x.m.sum(),'ar':x.r.sum(),'an':len(x)}))
    sr,sn,ar,an=a.sr.values,a.sn.values,a.ar.values,a.an.values
    pt=sr.sum()/sn.sum()-ar.sum()/an.sum(); out=[]
    for _ in range(n):
        ix=rng.integers(0,len(a),len(a)); out.append(sr[ix].sum()/max(sn[ix].sum(),1)-ar[ix].sum()/an[ix].sum())
    return dict(n=int(sn.sum()),roi=float(sr.sum()/sn.sum()),baseline_roi=float(ar.sum()/an.sum()),lift=float(pt),lift_ci95=[float(np.percentile(out,2.5)),float(np.percentile(out,97.5))])
sd={k:tr[k].std() for k in ['crew_whistle','crew_fta_rate','crew_pace48']}
R={}
for name,col,thr,side in [('under | crew_whistle<=-1SD','crew_whistle',-1,'under'),('over | crew_whistle>=+1SD','crew_whistle',1,'over'),
    ('under | crew_whistle<=-0.5SD','crew_whistle',-.5,'under'),('over | crew_whistle>=+0.5SD','crew_whistle',.5,'over'),
    ('under | crew_pace<=-1SD','crew_pace48',-1,'under'),('over | crew_pace>=+1SD','crew_pace48',1,'over'),
    ('over | crew_fta_rate>=+1SD','crew_fta_rate',1,'over'),('under | crew_fta_rate<=-1SD','crew_fta_rate',-1,'under')]:
    f=(lambda d:d[col]>=thr*sd[col]) if thr>0 else (lambda d:d[col]<=thr*sd[col])
    R[name]={'train':lift(tr,f(tr),side),'holdout':lift(ho,f(ho),side)}
# quintile table (cutoffs from train) for crew_whistle
q=np.quantile(tr.crew_whistle,[.2,.4,.6,.8]); lab=lambda d:np.digitize(d.crew_whistle,q)
T={}
for l,d in [('train',tr),('holdout',ho)]:
    d=d.assign(q=lab(d)); T[l]={int(k):dict(n=int(len(x)),over_hit_minus_implied=float((x.y-x.market_p).mean())) for k,x in d.groupby('q')}
R['quintiles_crew_whistle_over_hit_minus_market']=T
json.dump(R,open('nba_ref_lift.json','w'),indent=1)
for k,v in R.items():
    if k.startswith('quint'): print(json.dumps(v)); continue
    print(k,'| train',{a:(round(b,4) if not isinstance(b,list) else [round(x,3) for x in b]) for a,b in v['train'].items()},'| HOLD',{a:(round(b,4) if not isinstance(b,list) else [round(x,3) for x in b]) for a,b in v['holdout'].items()})
