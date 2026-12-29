"""Matched-input sensitivity only, NOT independently issued prereg candidates."""
import json
from pathlib import Path
import numpy as np,pandas as pd
R=Path('/workspace/master-betting');O=Path(__file__).resolve().parent
G=pd.read_parquet(O/'joined.parquet');G=G[(G.horizon==60)&G.y.isin([0,1])&(G.date>='2026-12-04')&(G.date<='2026-12-08')];T=pd.read_csv(O/'health_tracker_rows_refreshed.csv.gz');T=T[(T.date>='2026-12-04')&(T.date<='2026-12-08')&(T.sport=='ncaab')&(T.side=='yes')]
def score(d,prob):
 if d.empty:return None
 y=d.y.to_numpy();a=np.clip(d.ask.to_numpy(),.001,.999);q=np.clip(prob,.001,.999);d=d.copy();d['bd']=(q-y)**2-(a-y)**2;d['ld']=-y*np.log(q/a)-(1-y)*np.log((1-q)/(1-a));res={'n':len(d),'games':int(d.game.nunique()),'dates':sorted(d.date.unique().tolist())}
 for col in ('bd','ld'):
  agg=d.groupby('date')[col].agg(['sum','count']).to_numpy();rng=np.random.default_rng(20261209);ix=rng.integers(0,len(agg),(10000,len(agg)));v=agg[ix].sum(1);v=v[:,0]/v[:,1];res[col]={'mean':float(d[col].mean()),'ci95':np.quantile(v,[.025,.975]).tolist() if len(agg)>1 else None,'p_one_sided':float(((v>=0).sum()+1)/10001) if len(agg)>1 else 1.}
 return res
out={}
for label,day,file,mult,k in [('dec01','2026-12-01','frozen_refits.json',5,24),('dec02','2026-12-02','frozen_refits.json',6,24),('dec03','2026-12-03','frozen_refits.json',7,8),('dec04','2026-12-04','frozen_refits.json',8,8),('dec04_cbb','2026-12-04','frozen_cbb_refits.json',9,6)]:
 fs=json.loads((R/f'research/nightly_deep_{day}'/file).read_text())['fits'];res={};pvals=[]
 for cell,fit in fs.items():
  sport,market=cell.split('|')
  if sport in ('nba','nhl') and market in ('SPREAD','TOTAL'):
   d=G[(G.sport==sport)&(G.market==market)].copy();d['game']=d.gid.astype(str);p=d.p.to_numpy();a=d.ask.to_numpy();p=np.where((p>=.95)|((p<=.05)&(label in ('dec03','dec04'))),a,p);res[cell]=score(d,a+fit['w']*(p-a))
  elif sport=='cbb' and market in ('spread','total','winner'):
   d=T[T.market=={'winner':'moneyline'}.get(market,market)].copy().dropna(subset=['raw']);p=d.raw.to_numpy();a=d.ask.to_numpy();p=np.where((p>=.95)|((p<=.05)&(label=='dec04_cbb')),a,p);res[cell]=score(d,a+fit['w']*(p-a))
  else:res[cell]=None
  if res[cell]:
   for endpoint in ('bd','ld'):pvals.append((cell+'|'+endpoint,res[cell][endpoint]['p_one_sided']))
 # pad unavailable tests to family size
 pvals += [('unavailable_'+str(i),1.) for i in range(max(0,k-len(pvals)))];order=sorted(range(len(pvals)),key=lambda i:pvals[i][1]);run=0;adj={}
 for rank,i in enumerate(order):run=max(run,(len(pvals)-rank)*pvals[i][1]);adj[pvals[i][0]]=min(1.,mult*run)
 out[label]={'input_increment_dec04_to_dec08':res,'holm_times_set':adj,'family_size':k,'set_multiplier':mult,'qualifying_independently_issued_candidates_located':0,'gates_met':False,'note':'Matched-input exploratory sensitivity, CBB selected tracker rows and NBA/NHL retrospective reconstruction, not qualified candidate issuance. Native labels for tracker; final-score-derived game lines. December 1-3 sensitivity counts remain in prior nightly reports; not pooled here.'}
(O/'prior_calibration_results_refreshed.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');
for k,v in out.items():print(k,[(x,(r['n'],r['games'],len(r['dates'])) if r else None) for x,r in v['input_increment_dec04_to_dec08'].items()])
