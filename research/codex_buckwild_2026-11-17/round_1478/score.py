"""R1478: final registered exposed NBA winner look; prior inputs read only."""
import datetime as dt, hashlib, importlib.util, json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
D=Path(__file__).resolve().parent

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
alt=load('r1475',D.parent/'round_1475'/'score.py')
prev=load('r1477',D.parent/'round_1477'/'score.py')

def altitude_features(df, base_features=None):
    # Identical state logic to R1475, using R1476's era-compatible base.
    rows=(base_features or prev.old.feat.make_features)(df); by_id={str(r['gid']):r for r in rows}; prior={}
    for date,day in df.sort_values(['date','game_id']).groupby('date',sort=True):
        today=dt.date.fromisoformat(date); updates=[]
        for g in day.itertuples():
            venue=None if g.neutral else g.home
            def state(team):
                prior_state=prior.get(team)
                if not prior_state: return 0,0
                return alt.altitude_transition(prior_state[1],venue),int((today-prior_state[0]).days==1)
            h,hb=state(g.home);a,ab=state(g.away)
            if not g.neutral:
                row=by_id[str(g.game_id)];assert row['x'][4]==hb and row['x'][5]==ab
                row['x'] += [h,a,h*hb,a*ab]
            updates.extend([(g.home,(today,venue)),(g.away,(today,venue))])
        prior.update(updates)
    assert all(len(r['x'])==16 for r in rows)
    return rows

def predict(rows,label):
    x=np.array([r['x'] for r in rows]);y=np.array([r['y'] for r in rows]);dates=np.array([r['date'] for r in rows]);out=[]
    for date in sorted(set(dates)):
        if not '2007-10-30'<=date<='2008-04-16':continue
        tr=np.flatnonzero(dates<date);te=np.flatnonzero(dates==date)
        if len(tr)<500: continue
        mod=make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=1000,solver='lbfgs'))
        mod.fit(x[tr],y[tr]); ps=mod.predict_proba(x[te])[:,1]
        out.extend({'gid':str(rows[i]['gid']),'date':date,'y':int(y[i]),label:float(p)} for i,p in zip(te,ps))
    return pd.DataFrame(out)

def boot(d,rng):
    n=len(d); mean=float(np.mean(d)); sims=np.empty(10000)
    for i in range(len(sims)): sims[i]=np.mean(d[rng.integers(n,size=n)])
    p=float((1+(np.abs(sims-mean)>=abs(mean)).sum())/10001)
    return mean,np.quantile(sims,[.05/32,1-.05/32]).tolist(),p

def main():
    src=D.parent/'round_1476'/'games_2005_2008.csv'; matched=D.parent/'round_1476'/'matched_predictions.csv'
    df=pd.read_csv(src,dtype={'game_id':str,'date':str});df[['home','away']]=df[['home','away']].replace({'NJN':'BRK'})
    c=predict(altitude_features(df),'altitude'); a=predict(prev.features(df),'offdef')
    m=pd.read_csv(matched,dtype={'gid':str,'date':str}); n=len(m)
    for p in [c,a]: m=m.merge(p,on=['gid','date','y'],validate='one_to_one');assert len(m)==n==1224
    y=m.y.to_numpy();out={};pv=[]
    for candidate,comparators,seed in [('model',['elo','market'],1476),('offdef',['model','elo','market'],1477),('altitude',['model','elo','market'],1478)]:
        rng=np.random.default_rng(seed)
        for comp in comparators:
            lc=prev.old.feat.loss(y,m[candidate].to_numpy());lb=prev.old.feat.loss(y,m[comp].to_numpy())
            for j,metric in enumerate(['log_loss','brier']):
                d,ci,p=boot(lc[j]-lb[j],rng);pv.append(p)
                out[f'{candidate}_vs_{comp}_{metric}']={'model':float(lc[j].mean()),'comparator':float(lb[j].mean()),'difference':d,'simultaneous_95_ci':ci}
    adj=prev.old.feat.base.holm(pv);assert len(adj)==16
    for o,p in zip(out.values(),adj):o['holm_p']=float(p)
    both=np.r_[m.altitude,1-m.altitude];yy=np.r_[y,1-y];cal={}
    for lo,hi in [(0.7,0.8),(0.8,0.9)]:
        b=(both>=lo)&(both<hi);cal[f'{lo}-{hi}']={'n':int(b.sum()),'hits':int(yy[b].sum()),'mean_p':float(both[b].mean()) if b.any() else None}
    result={'sample_id':'NBA-R1476-2007-2008-HOME-WIN','look_index':3,'n_matched':n,'date_min':m.date.min(),'date_max':m.date.max(),'comparisons':out,'calibration':cal,'games_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'matched_sha256':hashlib.sha256(matched.read_bytes()).hexdigest(),'bootstrap_replicates':10000,'family_size':16,'market_timing':'unauthenticated','odds_hist_game_closes':'unavailable','pre_tip_injuries':'unavailable','kalshi_roi':'unavailable'}
    (D/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
