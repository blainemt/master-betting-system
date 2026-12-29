"""Part A descriptive: 2026-27 Kalshi floor rungs at the live floor rule (PREREG sec 3). Own rng stream (default_rng(20261203)) — deviation: PREREG said one stream with score_a; this script restarts it."""
import os, sys, json, numpy as np, pandas as pd
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from lib import *
from models.harness import norm_name
rng=np.random.default_rng(20261203); B=2000; LOG=[]
def pr(*a):
    s=' '.join(str(x) for x in a); print(s,flush=True); LOG.append(s)
FP=json.load(open(f'{D}/fit_params.json'))['FINAL_2023-25']
def lg(p): p=np.clip(p,1e-6,1-1e-6); return np.log(p/(1-p))
def recal(p): p=np.asarray(p,float); return np.where(p>=.75,1/(1+np.exp(-(FP['recal']['a']+FP['recal']['b']*lg(p)))),p)
def flat(p): p=np.asarray(p,float); return np.where(p>=.75,np.clip(p+FP['flat']['delta'],1e-4,1-1e-4),p)
A=pd.read_pickle(f'{D}/anch26.pkl'); A=A[A.market.isin(['player_points','player_rebounds','player_assists'])].copy()
L1=pd.read_pickle(f'/workspace/master-betting/research/model_continuous/nba_dud_mixture_2026-12-04/ladder.pkl'); L2=pd.read_pickle(f'{D}/ladder_ast.pkl')
Lad=pd.concat([L1[L1.market.isin(['PROP:player_points','PROP:player_rebounds'])],L2]); Lad=Lad[Lad.yes_ask.notna()].copy()
Lad['threshold']=Lad.threshold.astype(float); Lad['ask']=Lad.yes_ask.astype(float); Lad['pn']=Lad.player.map(norm_name); Lad['ts']=pd.to_datetime(Lad.fetched_at,utc=True,format='ISO8601',errors='coerce'); Lad=Lad[Lad.ts.notna()]
LM={k:v for k,v in Lad.groupby(['market','event_id','pn'])}
rows=[]; nm=0
for r in A.itertuples():
    g=LM.get(('PROP:'+r.market,r.event_id,norm_name(r.player)))
    if g is None: continue
    tip=pd.to_datetime(r.start,utc=True); g=g[g.ts<tip]
    if g.empty: continue
    ta=pd.to_datetime(r.fetched_at,utc=True); dt=(g.ts-ta).abs()
    if dt.min()>pd.Timedelta(minutes=20): continue
    s=g[g.ts==g.loc[dt.idxmin(),'ts']].drop_duplicates('threshold'); nm+=1
    fl=np.floor(r.line); om=max(OFFS[r.market])
    for t in s.itertuples():
        if t.threshold>=1 and fl+1-om<=t.threshold<=fl: rows.append((r.market,r.event_id,r.player,r.line,r.mu,r.r,r.astat,r.y_val,t.threshold,t.ask,t.yes_bid))
K=pd.DataFrame(rows,columns=['market','gid','player','line','mu','r','astat','y_val','k','ask','bid']); K=K[(K.ask>0)&(K.ask<1)].copy()
K['p_tc']=nsf(K.k.values,K.mu.values,K.r.values); K['p_F']=flat(K.p_tc.values); K['p_R']=recal(K.p_tc.values)
K['hit']=(K.y_val>=K.k).astype(float); K['fee']=0.07*K.ask*(1-K.ask)
pr(f'anchors matched to ladder {nm} of {len(A)}; floor rung legs {len(K)}; games {K.gid.nunique()}; by market',K.market.value_counts().to_dict())
base=(K.ask>=.825)&(K.ask<=.995)
sets={'ask_only':base,'TC':base&(np.minimum(K.p_tc,K.ask)>=.8),'FLAT':base&(np.minimum(K.p_F,K.ask)>=.8),'RECAL':base&(np.minimum(K.p_R,K.ask)>=.8)}
sets['RECAL_not_TC']=sets['RECAL']&~sets['TC']; sets['TC_not_RECAL']=sets['TC']&~sets['RECAL']; sets['TC_not_FLAT']=sets['TC']&~sets['FLAT']
out={}
for tag,zero in [('b',[]),('a_dnp_min0',['dnp','min0'])]:
    y=np.where(K.astat=='ok',K.hit,np.where(K.astat.isin(zero),0.0,np.nan)); out[tag]={}
    for mkset,mk in [('ALL',None),('points','player_points'),('reb+ast',['player_rebounds','player_assists'])]:
        mm=np.ones(len(K),bool) if mk is None else (K.market==mk if isinstance(mk,str) else K.market.isin(mk)).values
        out[tag][mkset]={}
        for sn,m in sets.items():
            ok=m.values&~np.isnan(y)&mm; z=K[ok].copy(); z['y']=y[ok]; z['ret']=z.y-z.ask-z.fee
            if len(z)<5: out[tag][mkset][sn]=dict(n=int(len(z))); pr(f'  ({tag}/{mkset}) {sn:13s} n={len(z)}'); continue
            g=z.groupby('gid').agg(n=('y','size'),y=('y','sum'),ask=('ask','sum'),ret=('ret','sum')); n=len(g); idx=rng.integers(n,size=(B,n)); Sx=g.values[idx].sum(1)
            rb=Sx[:,3]/np.maximum(Sx[:,0],1); lo,hi=np.percentile(rb,[2.5,97.5])
            out[tag][mkset][sn]=dict(n=int(len(z)),games=int(n),hit=float(z.y.mean()),ask=float(z.ask.mean()),ret=float(z.ret.mean()),lo=float(lo),hi=float(hi))
            pr(f'  ({tag}/{mkset}) {sn:13s} n={len(z):6d} g={n:3d} hit={z.y.mean():.4f} ask={z.ask.mean():.4f} ret={z.ret.mean()*100:+.2f}% [{lo*100:+.2f},{hi*100:+.2f}]')
json.dump(out,open(f'{D}/results_kalshi.json','w'),indent=1); open(f'{D}/results_kalshi.txt','w').write('\n'.join(LOG))
