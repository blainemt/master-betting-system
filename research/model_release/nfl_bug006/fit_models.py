"""Fit U (unpatched retrain) and B (patched retrain) exactly like models/v2/market/p0_train.py (NFL branch) and
predict A (live pickles), U, B, C (A on patched features) on H1 (date>=2026-10-20) and H2 (season 2025, train<2025).
Writes work/preds_*.pkl and model_patched/*.pkl. Never writes to live artifact paths."""
import sys,pickle,json
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=Path('/workspace/master-betting')
sys.path[:0]=[str(HERE/'unpatched'),str(ROOT/'models/v2/market'),str(ROOT/'models/v2/nfl'),str(ROOT)]
import numpy as np,pandas as pd
import core
assert core.__file__.startswith(str(HERE/'unpatched'))
from models.harness import norm_name
from v3_common import Model,score
from v3_runner import market_frame,folds
from p0 import Core,NFLCore
LIVE=ROOT/'models/v2/nfl'
res=json.load(open(LIVE/'results.json'))
CHOSEN={m:e['chosen'] for m,e in res['markets'].items()}
CFG={k:v[0] for k,v in core.MARKETS.items()}
dfU=pd.read_pickle(HERE/'work/features_unpatched.pkl');dfP=pd.read_pickle(HERE/'work/features_patched.pkl')
CUT='2026-10-20'
def spec(mk):
 old=pickle.load(open(LIVE/'artifacts/v3'/f'{mk}.pkl','rb'))
 cols=[c for c in old.cols if c not in ('opp_targets_allowed','opp_yards_allowed','opp_role_yards_per_target','opp_role_targets','total_line','implied_total','line_missing')]
 return cols,old.chain
def fit(f,mk,tr):
 cols,chain=spec(mk);kind=f.replace('p0_glm_no_dvp','v3_glm').replace('p0_lightgbm_no_dvp','v3_lightgbm')
 m=NFLCore(f,mk,cols).fit(tr) if f.startswith('p0_v2_') else Core(kind,cols,chain,mk in ('targets6','player_receptions')).fit(tr)
 m.family=f;m.market=mk;m.train_max_date=tr.date.max();return m
BL=pd.read_pickle(HERE/'work/booklines_2025.pkl')
def rows(z,m,tag):
 mu=m.mean(z);a=score(z,mu,m.dist)
 k=z[['game_id','market']].assign(namekey=z.player_display_name.map(norm_name).values).merge(BL,on=['game_id','market','namekey'],how='left')
 bl=k.book_line.values.astype(float);ok=~np.isnan(bl)&(np.abs(bl%1-.5)<1e-9)&(z.season.values==2025)
 bp=np.full(len(z),np.nan);bp[ok]=np.clip(m.dist.sf(bl[ok][:,None],mu[ok][:,None])[:,0],1e-6,1-1e-6)
 out=pd.DataFrame({'row_id':z.row_id.values,'game_id':z.game_id.values,'player_id':z.player_id.values,'date':z.date.values,'season':z.season.values,'market':z.market.values,'y':z.y.values,'line':z.line.values,'mean':mu,'p':a['p'][:,0],'loss':a['loss'],'brier':a['brier'],'count':a['count'],'fixed_p':a['p'][:,1] if a['p'].shape[1]>1 else np.nan,'book_line':np.where(ok,bl,np.nan),'book_p':bp,'book_over':k.over.values,'book_under':k.under.values})
 out['model']=tag;return out
(HERE/'model_patched').mkdir(exist_ok=True);(HERE/'work/model_unpatched').mkdir(exist_ok=True)
allrows=[];info={}
for mk,stat in CFG.items():
 zU=market_frame(dfU,'nfl',mk,stat);zP=market_frame(dfP,'nfl',mk,stat)
 assert (zU.row_id.values==zP.row_id.values).all() and (zU.y.values==zP.y.values).all(),mk
 f=CHOSEN[mk];cols,_=spec(mk)
 live=pickle.load(open(LIVE/'artifacts/p0'/f'{mk}.pkl','rb'));assert live.family==f
 info[mk]={'family':f,'live_train_max':str(live.train_max_date)}
 for H,(trU,vaU,trP,vaP) in {'H1':(zU[zU.date<CUT],zU[zU.date>=CUT],zP[zP.date<CUT],zP[zP.date>=CUT]),
   'H2':(zU[zU.season<2025],zU[zU.season==2025],zP[zP.season<2025],zP[zP.season==2025])}.items():
  U=fit(f,mk,trU);B=fit(f,mk,trP)
  if H=='H1':
   pickle.dump(B,open(HERE/'model_patched'/f'{mk}.pkl','wb'));pickle.dump(U,open(HERE/'work/model_unpatched'/f'{mk}.pkl','wb'))
  parts=[rows(vaU,U,'U'),rows(vaP,B,'B')]
  if H=='H1':parts+= [rows(vaU,live,'A'),rows(vaP,live,'C')]
  # feature-differs flag (model columns)
  diff=(np.abs(vaU[cols].values.astype(float)-vaP[cols].values.astype(float))>1e-9).any(1)
  for p in parts:p['H']=H;p['feat_differs']=diff
  allrows+=parts;print(mk,H,len(vaU),'train',len(trU),len(trP),'feat_diff rows',int(diff.sum()),flush=True)
out=pd.concat(allrows,ignore_index=True);out.to_pickle(HERE/'work/preds.pkl');json.dump(info,open(HERE/'work/fit_info.json','w'),indent=1)
# reproduction: features vs stored live features
old=pd.read_pickle(ROOT/'models/v2/nfl/artifacts/p0/features.pkl.gz');print('stored p0 features',old.shape)
