"""Registered 2007-08 NBA historical winner test; local outputs only."""
import hashlib, importlib.util, json, sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
D=Path(__file__).resolve().parent
ROOT=D.parents[2]
spec=importlib.util.spec_from_file_location('features',D/'features.py');feat=importlib.util.module_from_spec(spec);spec.loader.exec_module(feat)
NAMES={'Atlanta':'ATL','Boston':'BOS','Charlotte':'CHO','Chicago':'CHI','Cleveland':'CLE','Dallas':'DAL','Denver':'DEN','Detroit':'DET','GoldenState':'GSW','Houston':'HOU','Indiana':'IND','LAClippers':'LAC','LALakers':'LAL','Memphis':'MEM','Miami':'MIA','Milwaukee':'MIL','Minnesota':'MIN','NewJersey':'BRK','NewOrleans':'NOP','NewYork':'NYK','Orlando':'ORL','Philadelphia':'PHI','Phoenix':'PHO','Portland':'POR','Sacramento':'SAC','SanAntonio':'SAS','Seattle':'SEA','Toronto':'TOR','Utah':'UTA','Washington':'WAS'}

def fair(a,b):
 def imp(v): return 100/(v+100) if v>0 else -v/(100-v)
 pa,pb=imp(a),imp(b);return pa/(pa+pb)

def load_prices():
 o=pd.read_excel(D/'nba_odds_2007_08.xlsx');assert len(o)%2==0
 out=[];reasons={}
 for i in range(0,len(o),2):
  v,h=o.iloc[i],o.iloc[i+1]
  if v.VH!='V' or h.VH!='H' or v.Date!=h.Date: raise ValueError('invalid side pair')
  md=str(int(h.Date)).zfill(4);date=f'{2007 if int(md[:2])>=10 else 2008}-{md[:2]}-{md[2:]}'
  if not '2007-10-30'<=date<='2008-04-16':continue
  if h.Team not in NAMES or v.Team not in NAMES: raise ValueError('team mapping missing')
  hp=pd.to_numeric(h.ML,errors='coerce');ap=pd.to_numeric(v.ML,errors='coerce')
  if not np.isfinite(hp) or not np.isfinite(ap) or abs(hp)<100 or abs(ap)<100:
   reasons['invalid_prices']=reasons.get('invalid_prices',0)+1;continue
  out.append({'date':date,'home':NAMES[h.Team],'away':NAMES[v.Team],'home_pts':int(h.Final),'away_pts':int(v.Final),'market':fair(hp,ap)})
 prices=pd.DataFrame(out);assert not prices.duplicated(['date','home','away']).any()
 return prices,reasons

def main():
 source=D/'games_2005_2008.csv';df=pd.read_csv(source,dtype={'game_id':str,'date':str});df[['home','away']]=df[['home','away']].replace({'NJN':'BRK'})
 rows=feat.make_features(df);x=np.array([r['x'] for r in rows]);y=np.array([r['y'] for r in rows]);dates=np.array([r['date'] for r in rows]);pred=[]
 for date in sorted(set(dates)):
  if not '2007-10-30'<=date<='2008-04-16':continue
  tr=np.flatnonzero(dates<date);te=np.flatnonzero(dates==date)
  if len(tr)<500:continue
  mod=make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=1000,solver='lbfgs'));mod.fit(x[tr],y[tr]);prob=mod.predict_proba(x[te])[:,1]
  pred.extend({**{k:v for k,v in rows[i].items() if k!='x'},'model':float(p)} for i,p in zip(te,prob))
 p=pd.DataFrame(pred); homes=df[df.neutral.eq(0)][['game_id','home','away','home_pts','away_pts']].rename(columns={'game_id':'gid'});p=p.merge(homes,on='gid',validate='one_to_one')
 prices,reasons=load_prices();matched=p.merge(prices,on=['date','home','away','home_pts','away_pts'],how='inner',validate='one_to_one');assert not matched.gid.duplicated().any()
 yy=matched.y.to_numpy();rng=np.random.default_rng(1476);results={};raw=[]
 for comp in ['elo','market']:
  model=feat.loss(yy,matched.model);baseline=feat.loss(yy,matched[comp])
  for j,name in enumerate(['log_loss','brier']):
   d=model[j]-baseline[j];n=len(d);val=float(d.mean());sims=np.empty(10000)
   for i in range(len(sims)):sims[i]=d[rng.integers(n,size=n)].mean()
   pv=float((1+np.sum(np.abs(sims-val)>=abs(val)))/10001);raw.append(pv)
   results[f'model_minus_{comp}_{name}']={'model':float(model[j].mean()),'comparator':float(baseline[j].mean()),'difference':val,'simultaneous_95_ci':np.quantile(sims,[.00625,.99375]).tolist()}
 adjusted=feat.base.holm(raw)
 for v,pv in zip(results.values(),adjusted):v['holm_p']=pv
 q=np.r_[matched.model,1-matched.model];outcomes=np.r_[yy,1-yy];cal={}
 for lo,hi in [(.7,.8),(.8,.9)]:
  m=(q>=lo)&(q<hi);cal[f'{lo}-{hi}']={'n':int(m.sum()),'mean_p':float(q[m].mean()) if m.any() else None,'hits':int(outcomes[m].sum())}
 con=sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro',uri=True);markets=con.execute("select market,count(*) from prop_lines where sport='basketball_nba' group by market order by market").fetchall();con.close()
 all_y=p.y.to_numpy();am=feat.loss(all_y,p.model);ae=feat.loss(all_y,p.elo)
 result={'scope':'2007-08 exposed historical development; unverified book timing','n_non_neutral_games':len(p),'n_price_pairs_in_scope':len(prices),'n_matched':len(matched),'missing_or_mismatched_games':len(p)-len(matched),'invalid_price_pairs':reasons,'scores_matched':results,'scores_all_descriptive':{'model_log_loss':float(am[0].mean()),'elo_log_loss':float(ae[0].mean()),'model_brier':float(am[1].mean()),'elo_brier':float(ae[1].mean())},'calibration_matched':cal,'date_min':p.date.min(),'date_max':p.date.max(),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'odds_sha256':hashlib.sha256((D/'nba_odds_2007_08.xlsx').read_bytes()).hexdigest(),'odds_hist_nba_markets':markets,'injuries':'unavailable','roi_at_kalshi':'unavailable','bootstrap_games':10000,'seed':1476}
 matched.to_csv(D/'matched_predictions.csv',index=False);(D/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
