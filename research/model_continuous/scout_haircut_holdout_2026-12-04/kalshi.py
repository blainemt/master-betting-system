"""Kalshi-rung fee-adjusted returns (PREREG section 6; descriptive). Run after score.py (reads anchors_with_mu.pkl). Seed 20261203, own stream."""
import sys, os, json, numpy as np, pandas as pd
from scipy.stats import poisson
D=os.path.dirname(os.path.abspath(__file__)); R='/workspace/master-betting'
sys.path.insert(0,f'{R}/research/model_continuous/nba_dud_mixture_2026-12-04'); sys.path.insert(0,R)
from mixlib import nsf; from models.harness import norm_name
rng=np.random.default_rng(20261203); B=2000; LOG=[]
def pr(*a):
    s=' '.join(str(x) for x in a); print(s); LOG.append(s)
M=pd.read_pickle(f'{D}/anchors_with_mu.pkl'); AA,NB=M['AA2'],M['NB']  # AA2 = NBA anchors incl. 'absent' (post-hoc split of nomatch)
Lad=pd.read_pickle(f'{D}/ladder.pkl'); Lad=Lad[Lad.yes_ask.notna()].copy(); Lad['threshold']=Lad.threshold.astype(float); Lad['ask']=Lad.yes_ask.astype(float)
Lad['pn']=Lad.player.map(norm_name); Lad['ts']=pd.to_datetime(Lad.fetched_at,utc=True,format='ISO8601')
def rungs(A,market):
    Lm={k:v for k,v in Lad[Lad.market==market].groupby(['event_id','pn'])}; rows=[]; nm=0
    for r in A.itertuples():
        g=Lm.get((r.event_id,norm_name(r.player)))
        if g is None: continue
        tip=pd.to_datetime(r.start,utc=True); g=g[g.ts<tip]
        if g.empty: continue
        ta=pd.to_datetime(r.fetched_at,utc=True); dt=(g.ts-ta).abs()
        if dt.min()>pd.Timedelta(minutes=20): continue
        s=g[g.ts==g.loc[dt.idxmin(),'ts']].drop_duplicates('threshold'); nm+=1
        for t in s.itertuples(): rows.append(dict(event_id=r.event_id,player=r.player,k=t.threshold,ask=t.ask,bid=t.yes_bid))
    return pd.DataFrame(rows),nm
def run(A,market,kind,cut,zero_sets):
    K,nm=rungs(A,market); K=K.merge(A[['event_id','player','line','mu','astat','y_val']+(['r'] if kind=='nb' else [])],on=['event_id','player'])
    fl=np.floor(K.line)
    if kind=='nb': K=K[(K.k>=1)&(K.k<=fl)&(K.k>=fl-5)].copy(); K['pm']=nsf(K.k.values,K.mu.values,K.r.values)
    else: K=K[(K.k>=1)&(K.k<=3)].copy(); K['pm']=poisson.sf(K.k.values-1,K.mu.values)
    K=K[(K.ask>0)&(K.ask<1)].copy(); K['pc']=K.pm-cut; K['gid']=K.event_id; K['hit']=(K.y_val>=K.k).astype(float); K['fee']=0.07*K.ask*(1-K.ask)
    pr(f'\n#### {market} kalshi: anchors matched {nm} of {len(A)}, rung legs {len(K)}, games {K.gid.nunique()}')
    out={}
    base=(K.ask>=.825)&(K.ask<=.995)
    sets={'ask_only':base,'uncut':base&(np.minimum(K.pm,K.ask)>=.8),'cut':base&(np.minimum(K.pc,K.ask)>=.8)}
    sets['uncut_not_cut']=sets['uncut']&~sets['cut']
    for tag,zero in zero_sets.items():
        y=np.where(K.astat=='ok',K.hit,np.where(K.astat.isin(zero),0.0,np.nan)) if zero is not None else np.where(K.astat=='ok',K.hit,np.nan)
        out[tag]={}
        for sn,m in sets.items():
            ok=m.values&~np.isnan(y); z=K[ok].copy(); z['y']=y[ok]; z['ret']=z.y-z.ask-z.fee
            if len(z)==0: out[tag][sn]=dict(n=0); continue
            g=z.groupby('gid').agg(n=('y','size'),y=('y','sum'),ask=('ask','sum'),ret=('ret','sum')); n=len(g); idx=rng.integers(n,size=(B,n)); S=g.values[idx].sum(1)
            rb=S[:,3]/np.maximum(S[:,0],1); lo,hi=np.percentile(rb,[2.5,97.5])
            out[tag][sn]=dict(n=int(len(z)),games=int(n),hit=float(z.y.mean()),ask=float(z.ask.mean()),ret=float(z.ret.mean()),lo=float(lo),hi=float(hi))
            pr(f'  ({tag}) {sn:14s} n={len(z):5d} g={n:3d} hit={z.y.mean():.4f} ask={z.ask.mean():.4f} ret={z.ret.mean()*100:+.2f}% [{lo*100:+.2f},{hi*100:+.2f}]')
    return out
res={}
res['A_reb']=run(AA,'PROP:player_rebounds','nb',0.009,{'b':None,'a_dnp':['dnp','min0'],'a2_dnp_absent':['dnp','min0','absent']})
res['B_nhl']=run(NB,'PROP:player_points','pois',0.03,{'b':None,'a_dnp_absent':['dnp','min0','absent']})
json.dump(res,open(f'{D}/results_kalshi.json','w'),indent=1); open(f'{D}/results_kalshi.txt','w').write('\n'.join(LOG))
