"""Training-only residual-vs-NB2 ablation on frozen selected NBA mean chains."""
import os,sys,json,pickle,copy
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='2'
ROOT=Path(__file__).resolve().parents[3];here=ROOT/'models/v2/nba';sys.path.insert(0,str(ROOT));sys.path.insert(0,str(Path(__file__).parent));sys.path.insert(0,str(here))
import pandas as pd
from p0 import Core,ResidualCore
from v3_common import score,summary,combine,ci
from v3_runner import market_frame,folds
import modeling
modeling.FIXED['pra']=[19.5,29.5,39.5,49.5]
r=json.loads((here/'results.json').read_text());art=here/'artifacts/p0';df=pd.read_pickle(art/'features.pkl.gz')
for mk,stat in {'player_points':'points','player_rebounds':'rebounds','player_assists':'assists','player_threes':'threes','player_points_rebounds_assists':'pra'}.items():
 e=r['markets'][mk];base=e['chosen'];saved=pickle.load(open(art/(mk+'.pkl'),'rb'));z=market_frame(df,'nba',mk,stat);pred=[];bpred=[]
 for name,tr,va in folds(z,'nba'):
  m=ResidualCore(base+'_empirical',saved.cols,saved.chain,True).fit(tr);pred.append(score(va,m.mean(va),m.dist));b=Core(base,saved.cols,saved.chain,True).fit(tr);bpred.append(score(va,b.mean(va),b.dist))
 a=combine(pred);b=combine(bpred);chosen=a['loss'].mean()<b['loss'].mean();f=base+'_empirical';e['families'][f]={'cv':summary(a)[0],'calibration':summary(a)[1],'holdout':None,'ci_vs_nb2':ci(a,b),'notes':'Same frozen mean family; distribution selected on pre-2025 CV, not holdout/live.'}
 e['p0_residual_comparison']={'nb2_cv':summary(b)[0],'empirical_cv':summary(a)[0],'selected':f if chosen else base}
 if chosen:
  hp=[]
  for name,tr,va in folds(z,'nba',True):
   m=ResidualCore(f,saved.cols,saved.chain,True).fit(tr);hp.append(score(va,m.mean(va),m.dist))
  e['families'][f]['holdout']=summary(combine(hp))[0]
  live=z[z.season=='2026-27']
  if len(live):
   m=ResidualCore(f,saved.cols,saved.chain,True).fit(z[z.date<live.date.min()]);e['families'][f]['live']=summary(score(live,m.mean(live),m.dist))[0]
  m=ResidualCore(f,saved.cols,saved.chain,True).fit(z[z.date<'2026-10-20']);m.market=mk;m.train_max_date=z[z.date<'2026-10-20'].date.max();pickle.dump(m,open(art/(mk+'.pkl'),'wb'));e['chosen']=f
 print(mk,'distribution selection',e['p0_residual_comparison']['selected'],flush=True)
(here/'results.json').write_text(json.dumps(r,indent=2,allow_nan=False))
