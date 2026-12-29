#!/usr/bin/env python3
"""MR-47 scorer. Follows PREREG.md (commit in git log). Read-only inputs."""
import json, re, math, sys, glob, copy, collections
import numpy as np, pandas as pd
from scipy.stats import norm
from scipy.special import ndtr
from scipy.optimize import least_squares
ROOT='/workspace/master-betting'; MY=ROOT+'/research/model_continuous/mr47_cbb_blowout_spread_no_2026-12-09'
sys.path.insert(0,ROOT)
SEED=20261203; B=2000; EPS=1e-4
rng=np.random.default_rng(SEED)
OUT={}
def boot_mean(v,B=B,seed=SEED):
    v=np.asarray(v,float); n=len(v)
    if n==0: return (None,None,None)
    r=np.random.default_rng(seed); idx=r.integers(0,n,(B,n)); m=v[idx].mean(1)
    return (float(v.mean()),float(np.percentile(m,2.5)),float(np.percentile(m,97.5)))
def fmt(t,d=4): return None if t[0] is None else [round(t[0],d),round(t[1],d),round(t[2],d)]
# ---------------- Part H
cl=pd.read_parquet(ROOT+'/data/cbb/closing_lines.parquet')[['game_id','home_spread']].groupby('game_id',as_index=False).median()
g=pd.read_parquet(ROOT+'/data/cbb/games.parquet'); g=g[g.final==True]
d=g.merge(cl,on='game_id').dropna(subset=['home_spread','home_score','away_score']); d=d[d.home_spread!=0].copy()
d['S']=d.home_spread.abs(); hfav=d.home_spread<0
d['M']=np.where(hfav,d.home_score-d.away_score,d.away_score-d.home_score); d['R']=d.M-d.S
BE=[0,10,15,20,25,30,999]; BL=['<10','10-15','15-20','20-25','25-30','30+']
d['b']=pd.cut(d.S,BE,right=False,labels=BL).astype(str); d=d.reset_index(drop=True)
H1=[]
for s in [2024,2025,2026,2027,'all']:
    for b in BL:
        x=d[(d.b==b)&((d.season==s) if s!='all' else True)].R.values
        if len(x)<2: H1.append(dict(season=s,b=b,n=len(x))); continue
        e=dict(season=s,b=b,n=len(x),mean=round(float(x.mean()),2),sd=round(float(x.std(ddof=1)),2),rms=round(float(np.sqrt((x**2).mean())),2))
        if s=='all':
            r=np.random.default_rng(SEED); idx=r.integers(0,len(x),(B,len(x))); sds=x[idx].std(1,ddof=1); e['sd_ci']=[round(float(np.percentile(sds,2.5)),2),round(float(np.percentile(sds,97.5)),2)]
        H1.append(e)
OUT['H1']=H1
def sd_ratio(df,lo_mask,hi_mask,seed=SEED):
    a=df[lo_mask].R.values; b_=df[hi_mask].R.values
    r=np.random.default_rng(seed); ia=r.integers(0,len(a),(B,len(a))); ib=r.integers(0,len(b_),(B,len(b_)))
    rat=b_[ib].std(1,ddof=1)/a[ia].std(1,ddof=1)
    return float(b_.std(ddof=1)/a.std(ddof=1)),float(np.percentile(rat,2.5)),float(np.percentile(rat,97.5)),len(a),len(b_)
def slope(df,seed=SEED):
    S=df.S.values; y=df.R.values**2; n=len(S)
    def sl(S,y): 
        Sc=S-S.mean(); return (Sc*(y-y.mean())).sum()/(Sc**2).sum()
    r=np.random.default_rng(seed); idx=r.integers(0,n,(B,n)); bs=np.array([sl(S[i],y[i]) for i in idx])
    return float(sl(S,y)),float(np.percentile(bs,2.5)),float(np.percentile(bs,97.5))
H2=dict(pooled_ratio=None,by_season={},slope_pooled=None,slope_by_season={})
H2['pooled_ratio']=[round(v,3) if isinstance(v,float) else v for v in sd_ratio(d,d.S<15,d.S>=25)]
H2['pooled_ratio_30p_vs_lt10']=[round(v,3) if isinstance(v,float) else v for v in sd_ratio(d,d.S<10,d.S>=30)]
for s in [2024,2025,2026,2027]:
    dd=d[d.season==s]; H2['by_season'][s]=[round(v,3) if isinstance(v,float) else v for v in sd_ratio(dd,dd.S<15,dd.S>=25)]
    H2['slope_by_season'][s]=[round(v,5) for v in slope(dd)]
H2['slope_pooled']=[round(v,5) for v in slope(d)]
OUT['H2']=H2
# H3
CS=[15,18,21,24]
tr=d[(d.season<=2025)&(d.S>=15)]
SD_TR=float(np.sqrt((tr.R**2).mean()))
def bsd(lo,hi): 
    x=d[(d.season<=2025)&(d.S>=lo)&(d.S<hi)].R.values; return float(np.sqrt((x**2).mean()))
SDB=dict(b1520=bsd(15,20),b2025=bsd(20,25),b25p=bsd(25,999),n25p=int(((d.season<=2025)&(d.S>=25)).sum()))
OUT['H3_sd']=dict(N112=11.2,NTR=round(SD_TR,3),NLAD=12.5,NTRB={k:round(v,3) for k,v in SDB.items()})
def sd_for(S,model):
    if model=='N112': return np.full_like(S,11.2,float)
    if model=='NTR': return np.full_like(S,SD_TR,float)
    if model=='NLAD': return np.full_like(S,12.5,float)
    if model=='NTRB': return np.where(S<20,SDB['b1520'],np.where(S<25,SDB['b2025'],SDB['b25p']))
MODELS=['N112','NTR','NLAD','NTRB']
def legs_df(sub,fam):
    rows=[]
    for gid,S,M,se in zip(sub.game_id,sub.S,sub.M,sub.season):
        if fam=='c':
            for c in CS:
                X=math.floor(S+c)+.5; rows.append((gid,se,S,X,M))
        else:
            for X in (39.5,44.5,49.5):
                if S>=25 and X-S>=10: rows.append((gid,se,S,X,M))
    L=pd.DataFrame(rows,columns=['gid','season','S','X','M']); 
    if len(L)==0: return L
    L['y']=(L.M<=np.floor(L.X)).astype(float)
    for m in MODELS: L['p_'+m]=ndtr((L.X-L.S)/sd_for(L.S.values,m))
    return L
def ll(y,p): p=np.clip(p,EPS,1-EPS); return -(y*np.log(p)+(1-y)*np.log(1-p))  # LOSS (lower better)
def gm(L,col):  # per-game mean of col
    return L.groupby('gid')[col].mean()
def summarize(L):
    o={'n_games':int(L.gid.nunique()),'n_legs':len(L),'hit':round(float(L.y.mean()),4)}
    for m in MODELS:
        o['gap_'+m]=fmt(boot_mean((gm(L.assign(g=L.y-L['p_'+m]),'g')).values),4)
        o['mean_p_'+m]=round(float(L['p_'+m].mean()),4)
    for m in MODELS[1:]:
        L=L.assign(dl=ll(L.y,L['p_'+m])-ll(L.y,L.p_N112)); o['dLL_'+m+'_vs_N112']=fmt(boot_mean(gm(L,'dl').values),4)
    L=L.assign(dl=ll(L.y,L.p_NTRB)-ll(L.y,L.p_NTR)); o['dLL_NTRB_vs_NTR']=fmt(boot_mean(gm(L,'dl').values),4)
    return o
H3={}
for fam in ('c','abs'):
    for lab,cond in (('S15-25',(d.S>=15)&(d.S<25)),('S25+',d.S>=25),('S30+',d.S>=30),('S15+',d.S>=15)):
        for hs,hm in (('2026',d.season==2026),('2027',d.season==2027),('hold',d.season>=2026)):
            sub=d[cond&hm]
            if len(sub)<5: continue
            L=legs_df(sub,fam)
            if len(L)==0: continue
            H3[f'{fam}|{lab}|{hs}']=summarize(L)
OUT['H3']=H3
json.dump(OUT,open(MY+'/results_H.json','w'),indent=1,default=str)

