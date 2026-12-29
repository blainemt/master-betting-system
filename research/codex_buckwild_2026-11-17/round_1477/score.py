"""R1477 registered historical look; input artifacts are read-only."""
import collections, importlib.util, json, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

D=Path(__file__).resolve().parent
OLD=D.parent/'round_1476'
spec=importlib.util.spec_from_file_location('r1476',OLD/'score.py')
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)

def features(df):
 rows=old.feat.make_features(df)
 by_id={r['gid']:r for r in rows}
 scored=collections.defaultdict(lambda:collections.deque(maxlen=20))
 allowed=collections.defaultdict(lambda:collections.deque(maxlen=20))
 def avg(queue): return (sum(queue)+500)/(len(queue)+5)
 for _,day in df.sort_values(['date','game_id']).groupby('date',sort=True):
  updates=[]
  for g in day.itertuples():
   if not g.neutral:
    row=by_id[str(g.game_id)]
    row['x'].extend([avg(scored[g.home])-avg(scored[g.away]),avg(allowed[g.home])-avg(allowed[g.away])])
   updates.append((g.home,g.away,float(g.home_pts),float(g.away_pts)))
  for h,a,hp,ap in updates:
   scored[h].append(hp);allowed[h].append(ap);scored[a].append(ap);allowed[a].append(hp)
 assert all(len(row['x'])==14 for row in rows)
 return rows

def paired(d,rng):
 n=len(d); mean=float(np.mean(d)); sims=np.empty(10000)
 for i in range(10000): sims[i]=np.mean(d[rng.integers(n,size=n)])
 p=float((1+(np.abs(sims-mean)>=abs(mean)).sum())/10001)
 return mean, np.quantile(sims,[.0025,.9975]).tolist(), p

def main():
 source=OLD/'games_2005_2008.csv';df=pd.read_csv(source,dtype={'game_id':str,'date':str});df[['home','away']]=df[['home','away']].replace({'NJN':'BRK'})
 rows=features(df); x=np.array([r['x'] for r in rows]); y=np.array([r['y'] for r in rows]); dates=np.array([r['date'] for r in rows]); predictions=[]
 for date in sorted(set(dates)):
  if not '2007-10-30'<=date<='2008-04-16':continue
  tr=np.flatnonzero(dates<date);te=np.flatnonzero(dates==date)
  if len(tr)<500:continue
  mod=make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=1000,solver='lbfgs'));mod.fit(x[tr],y[tr]);prob=mod.predict_proba(x[te])[:,1]
  predictions.extend({'gid':rows[i]['gid'],'date_new':date,'y_new':int(y[i]),'candidate':float(p)} for i,p in zip(te,prob))
 prior=pd.read_csv(OLD/'matched_predictions.csv',dtype={'gid':str,'date':str})
 joined=prior.merge(pd.DataFrame(predictions),on='gid',validate='one_to_one')
 assert len(joined)==len(prior)==1224 and (joined.date==joined.date_new).all() and (joined.y==joined.y_new).all()
 yy=joined.y.to_numpy(); first_rng=np.random.default_rng(1476);new_rng=np.random.default_rng(1477); output={};pvalues=[]
 for kind,comps,rng in [('prior',['elo','market'],first_rng),('candidate',['model','elo','market'],new_rng)]:
  candidate=joined['model' if kind=='prior' else 'candidate'].to_numpy()
  for comp in comps:
   L=old.feat.loss(yy,candidate);B=old.feat.loss(yy,joined[comp].to_numpy())
   for j,metric in enumerate(['log_loss','brier']):
    delta,ci,p=paired(L[j]-B[j],rng);pvalues.append(p)
    output[f'{kind}_vs_{comp}_{metric}']={'model':float(np.mean(L[j])),'comparator':float(np.mean(B[j])),'difference':delta,'simultaneous_95_ci':ci}
 adjusted=old.feat.base.holm(pvalues)
 for result,p in zip(output.values(),adjusted):result['holm_p']=p
 probs=joined.candidate.to_numpy(); both=np.r_[probs,1-probs];observed=np.r_[yy,1-yy];cal={}
 for lo,hi in [(.7,.8),(.8,.9)]:
  mask=(both>=lo)&(both<hi);cal[f'{lo}-{hi}']={'n':int(mask.sum()),'mean_p':float(both[mask].mean()) if mask.any() else None,'hits':int(observed[mask].sum())}
 res={'sample_id':'NBA-R1476-2007-2008-HOME-WIN','look_index':2,'n_matched':len(joined),'date_min':joined.date.min(),'date_max':joined.date.max(),'games_source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'matched_source_sha256':hashlib.sha256((OLD/'matched_predictions.csv').read_bytes()).hexdigest(),'comparisons':output,'calibration':cal,'method':'10,000 paired game bootstrap samples; Holm 10 tests, Bonferroni simultaneous 95% percentile intervals','injuries':'unavailable','odds_hist_game_closes':'unavailable','kalshi_roi':'unavailable','market_timing':'unauthenticated'}
 (D/'results.json').write_text(json.dumps(res,indent=2)+'\n');print(json.dumps(res,indent=2))
if __name__=='__main__':main()
