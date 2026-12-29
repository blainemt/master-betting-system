"""Fixed B6 reception-count comparison; paper only, no DB or network."""
from pathlib import Path
import hashlib, json
import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson
ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
THRESHOLDS=(1,3,5)
def prepare(d):
    n0=len(d); count=pd.to_numeric(d.receptions,errors='coerce'); week=pd.to_numeric(d.week,errors='coerce'); season=pd.to_numeric(d.season,errors='coerce')
    ok=(d.season_type.eq('REG') & d.position.isin(['WR','TE','RB']) & d.player_id.notna() & d.game_id.notna() & count.notna() & (count>=0) & (count%1==0) & week.notna() & season.notna())
    x=d.loc[ok,['player_id','game_id','season','week','receptions']].copy()
    x['season']=season[ok].astype(int); x['week']=week[ok].astype(int); x['receptions']=count[ok].astype(int)
    before=len(x); x=x.loc[~x.duplicated(['player_id','game_id'],keep=False)]; dup_game=before-len(x)
    before=len(x); x=x.loc[~x.duplicated(['player_id','season','week'],keep=False)]; dup_week=before-len(x)
    x=x.sort_values(['player_id','season','week'],kind='stable')
    x['mu']=x.groupby('player_id',sort=False)['receptions'].transform(lambda s:s.shift(1).rolling(8,min_periods=5).mean())
    y=x[x.season.isin([2024,2025]) & x.mu.notna()].copy()
    return y,{'input_rows':n0,'excluded_invalid_or_other':n0-int(ok.sum()),'duplicate_game_rows_removed':dup_game,'duplicate_player_week_rows_removed':dup_week,'eligible_test_player_games':len(y),'test_games':int(y.game_id.nunique())}
def probabilities(mu,k):
    mu=np.asarray(mu,dtype=float); shape=1/.15
    return poisson.sf(k-1,mu),nbinom.sf(k-1,shape,shape/(shape+mu))
def holm(p):
    p=np.asarray(p); order=np.argsort(p); out=np.empty(len(p)); prev=0.
    for rank,i in enumerate(order):
        prev=max(prev,min(1.,(len(p)-rank)*p[i])); out[i]=prev
    return out
def calculate(x,draws=5000,seed=27762):
    game,ids=pd.factorize(x.game_id,sort=True); ng=len(ids); rng=np.random.default_rng(seed)
    weights=rng.multinomial(ng,np.full(ng,1/ng),size=draws)
    boot_den=weights @ np.bincount(game,minlength=ng); results=[]; raw_p=[]
    for k in THRESHOLDS:
        truth=(x.receptions.to_numpy()>=k).astype(float); a,b=probabilities(x.mu.to_numpy(),k)
        for metric in ('brier','log_loss'):
            if metric=='brier': la,lb=(a-truth)**2,(b-truth)**2
            else:
                aa,bb=np.clip(a,.001,.999),np.clip(b,.001,.999)
                la=-(truth*np.log(aa)+(1-truth)*np.log1p(-aa)); lb=-(truth*np.log(bb)+(1-truth)*np.log1p(-bb))
            diff=lb-la; boot=(weights @ np.bincount(game,weights=diff,minlength=ng))/boot_den
            raw_p.append(min(1.,2*(min(np.count_nonzero(boot<=0),np.count_nonzero(boot>=0))+1)/(draws+1)))
            results.append({'threshold':k,'metric':metric,'n':len(x),'baseline':float(la.mean()),'candidate':float(lb.mean()),'difference':float(diff.mean()),'game_ci_95':[float(v) for v in np.quantile(boot,[.025,.975])]})
        band=(b>=.70)&(b<.90)
        results.append({'threshold':k,'metric':'candidate_band_70_90_descriptive','n':int(band.sum()),'mean_p':float(b[band].mean()) if band.any() else None,'hit_rate':float(truth[band].mean()) if band.any() else None})
    adjusted=iter(holm(raw_p))
    for row in results:
        if row['metric']!='candidate_band_70_90_descriptive': row['holm_p']=float(next(adjusted))
    return results
def main():
    files=[ROOT/'data/raw'/f'nfl_week_{y}.csv' for y in range(2020,2026)]
    cols=['player_id','game_id','season','week','season_type','position','receptions']
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    d=pd.concat([pd.read_csv(p,usecols=cols,low_memory=False) for p in files],ignore_index=True)
    x,counts=prepare(d)
    if not len(x): raise ValueError('no eligible observations')
    result={'prereg':'round_27762/PREREG.md','sources_sha256':hashes,'counts':counts,'by_test_season':{str(k):int(v) for k,v in x.groupby('season').size().items()},'results':calculate(x)}
    (OUT/'results.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps(result,indent=2))
if __name__=='__main__': main()
