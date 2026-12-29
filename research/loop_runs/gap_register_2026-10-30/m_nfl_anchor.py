"""Offline anchored NFL audit. Reads existing caches; never refits serving artifacts."""
import os
os.environ['OPENBLAS_NUM_THREADS']='2'
import sys,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
from models.v2.nfl.v4_metrics import evaluate,cluster_ci
OUT=Path(__file__).resolve().parent
MARKETS=['player_reception_yds','player_receptions','player_rush_yds','player_pass_yds','targets6']

def walk_forward(d):
    d=d.copy();d['anchored']=np.nan;d['weight']=np.nan;fits=[]
    for (season,week),v in d.groupby(['season','week'],sort=True):
        cutoff=v.date.min();t=d[d.date<cutoff]
        if len(t)<200 or t.game_id.nunique()<20:continue
        weights=np.arange(21)/20
        p=t.market_p.to_numpy()[:,None]*(1-weights)+t.incumbent.to_numpy()[:,None]*weights
        y=t.truth.to_numpy()[:,None];loss=-(y*np.log(np.clip(p,1e-6,1-1e-6))+(1-y)*np.log1p(-np.clip(p,1e-6,1-1e-6))).mean(0)
        w=float(weights[np.argmin(loss)])
        d.loc[v.index,'anchored']=(1-w)*v.market_p+w*v.incumbent
        d.loc[v.index,'weight']=w
        fits.append(dict(season=int(season),week=int(week),cutoff=cutoff,train_max_date=t.date.max(),n=len(t),games=int(t.game_id.nunique()),weight=w))
    return d,fits

def top20(d,after):
    result={}
    for side in ['More','Less']:
        z=d.copy();z['hit']=z.truth if side=='More' else 1-z.truth
        a='incumbent';z['_b']=z[a] if side=='More' else 1-z[a];z['_a']=z[after] if side=='More' else 1-z[after]
        z=z.reset_index(drop=True)
        before=z.sort_values(['date','_b','game_id','player_id','strike'],ascending=[True,False,True,True,True]).groupby('date').head(20)
        new=z.sort_values(['date','_a','game_id','player_id','strike'],ascending=[True,False,True,True,True]).groupby('date').head(20)
        # Ratio bootstrap keeps changing per-game selection counts in the denominator.
        gs,codes=np.unique(z.game_id,return_inverse=True);s=np.zeros((len(gs),4))
        np.add.at(s,codes[before.index],np.c_[before.hit,np.ones(len(before)),np.zeros((len(before),2))])
        np.add.at(s,codes[new.index],np.c_[np.zeros((len(new),2)),new.hit,np.ones(len(new))])
        rng=np.random.default_rng(10302026);vals=[]
        for start in range(0,5000,100):
            x=s[rng.integers(len(gs),size=(100,len(gs)))].sum(1);ok=(x[:,1]>0)&(x[:,3]>0)
            vals.extend(x[ok,2]/x[ok,3]-x[ok,0]/x[ok,1])
        result[side]=dict(n=len(before),before=float(before.hit.mean()),after=float(new.hit.mean()),ci=np.quantile(vals,[.025,.975]).tolist() if len(gs)>1 else None)
    return result

def main():
    report={'prereg':'M_PREREG.md; unchanged I_PREREG grid','promotion':False,'blockers':['Historical roof snapshots and correction version differ; no issuance-timed 2025 input receipts; M_PARITY_DIAGNOSIS.json','Historical issued-before-quote serving receipts incomplete','2025 architecture holdout already examined; this is reused counterfactual evidence'],'markets':{}};allrows=[]
    for market in MARKETS:
        path=ROOT/'data/raw/nfl_v4'/f'replay_{market}.pkl.gz';d=pd.read_pickle(path)
        d=d[(d.kind=='real')&d.market_p.notna()&d.incumbent.notna()].copy()
        d=d.drop_duplicates(['game_id','player_id','market','strike']).sort_values(['date','game_id','player_id','strike']).reset_index(drop=True)
        if d.empty:
            report['markets'][market]={'real_scoreable_n':0,'tests':{'2025':{'n':0},'2026':{'n':0}},'decision':'no two-sided real contracts'}
            continue
        assert (d.train_max_date<d.date).all()
        d,fits=walk_forward(d);entry={'source':str(path.relative_to(ROOT)),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'real_scoreable_n':len(d),'fits':fits,'tests':{}}
        for period,mask in [('2025',d.season==2025),('2026',d.season==2026),('pooled2025_2026',d.season>=2025)]:
            z=d[mask&d.anchored.notna()].copy()
            if not len(z):entry['tests'][period]={'n':0};continue
            entry['tests'][period]={'blend_vs_incumbent_affected':evaluate(z,after='anchored',seed=10302026), 'blend_vs_incumbent_full':evaluate(z,after='anchored',affected=False,seed=10302026),'market_vs_incumbent':evaluate(z,after='market_p',seed=10302026),'blend_vs_market_affected':evaluate(z,before='market_p',after='anchored',seed=10302026),'blend_vs_market_full':evaluate(z,before='market_p',after='anchored',affected=False,seed=10302026),'top20_blend':top20(z,'anchored'),'top20_market':top20(z,'market_p')}
        report['markets'][market]=entry;allrows.append(d)
        print(market,len(d),'weights',pd.Series([f['weight'] for f in fits]).value_counts().to_dict(),flush=True)
    pd.concat(allrows).to_json(OUT/'M_NFL_ROWS.jsonl',orient='records',lines=True)
    (OUT/'M_NFL_RESULTS.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
