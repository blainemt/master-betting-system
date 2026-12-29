"""One registered exposed historical look; no write outside round."""
import hashlib, importlib.util, json, sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
D=Path(__file__).resolve().parent
ROOT=D.parents[2]
spec=importlib.util.spec_from_file_location('features',D/'features.py')
feat=importlib.util.module_from_spec(spec);spec.loader.exec_module(feat)
def main():
 source=D/'games_2008_2013.csv'
 df=pd.read_csv(source,dtype={'game_id':str,'date':str})
 end={2009:'2009-04-15',2010:'2010-04-14',2011:'2011-04-13',2012:'2012-04-26',2013:'2013-04-17'}
 keep=np.array([s in end and date<=end[s] for s,date in zip(df.season,df.date)])
 excluded=int((~keep).sum());df=df.loc[keep].copy()
 mapping_count=int((df.home.eq('NJN')|df.away.eq('NJN')).sum())
 df[['home','away']]=df[['home','away']].replace({'NJN':'BRK'})
 rows=feat.make_features(df)
 x=np.array([r['x'] for r in rows]); y=np.array([r['y'] for r in rows]); dates=np.array([r['date'] for r in rows]);pred=[]
 for date in sorted(set(dates)):
  tr=np.flatnonzero(dates<date);te=np.flatnonzero(dates==date)
  if len(tr)<500:continue
  mod=make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=1000,solver='lbfgs'))
  mod.fit(x[tr],y[tr]);prob=mod.predict_proba(x[te])[:,1]
  pred.extend({**{k:v for k,v in rows[i].items() if k!='x'},'model':float(p),'n_train':len(tr)} for i,p in zip(te,prob))
 p=pd.DataFrame(pred);yy=p.y.to_numpy();model=feat.loss(yy,p.model);elo=feat.loss(yy,p.elo)
 rng=np.random.default_rng(1473);res={};raw=[]
 for j,metric in enumerate(['log_loss','brier']):
  d=model[j]-elo[j];n=len(d);observed=float(d.mean());sims=np.empty(10000)
  for b in range(10000):sims[b]=d[rng.integers(n,size=n)].mean()
  raw.append(float((1+(np.abs(sims-observed)>=abs(observed)).sum())/10001))
  res[metric]={'model':float(model[j].mean()),'elo':float(elo[j].mean()),'difference':observed,'simultaneous_95_ci':np.quantile(sims,[.00625,.99375]).tolist()}
 adj=feat.base.holm(raw+[1,1])
 for k,a in zip(('log_loss','brier'),adj):res[k]['holm_p']=a
 q=np.r_[p.model,1-p.model];outcomes=np.r_[yy,1-yy];cal={}
 for lo,hi in [(.7,.8),(.8,.9)]:
  m=(q>=lo)&(q<hi);cal[f'{lo}-{hi}']={'n':int(m.sum()),'mean_p':float(q[m].mean()) if m.any() else None,'hits':int(outcomes[m].sum())}
 con=sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro',uri=True)
 markets=con.execute("select market,count(*) from prop_lines where sport='basketball_nba' group by market order by market").fetchall();con.close()
 result={'n_games':len(p),'first_date':p.date.min(),'last_date':p.date.max(),'source_rows':len(df),'postseason_excluded':excluded,'neutral_games':int(df.neutral.sum()),'NJN_mapped_games':mapping_count,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'scores':res,'calibration':cal,'seasons':{},'nba_odds_markets':markets,'market_comparison':'unavailable: no verified game moneyline closing prices','injury_inputs':'unavailable: no authenticated as-of records','kalshi_ask_fee_roi':'unavailable','bootstrap_draws':10000,'bootstrap_seed':1473}
 for season,g in p.groupby('season'):
  ml=feat.loss(g.y.to_numpy(),g.model)[0].mean();el=feat.loss(g.y.to_numpy(),g.elo)[0].mean()
  result['seasons'][str(season)]={'n':len(g),'model_log_loss':float(ml),'elo_log_loss':float(el)}
 p.to_csv(D/'predictions.csv',index=False);(D/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
