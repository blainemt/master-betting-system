"""Reproducible NFL selected-recipe weekly replay; never mutates live artifacts.
Run python3 models/v2/nfl/v4_replay.py [--parity-only].
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='2';os.environ['OMP_NUM_THREADS']='2'
import sys,json,pickle,copy,hashlib,argparse
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
sys.path[:0]=[str(HERE),str(ROOT/'models/v2/market'),str(ROOT)]
import numpy as np
import pandas as pd
import core
from p0 import Core,NFLCore
from v4_features import enrich_v4,GROUPS
from models.lab.run import correction
from models.lab.projection import apply as signal_mean
from models.lab.vacated import runtime_block
RUN=ROOT/'research/loop_runs/nflcfb_2026-10-30';CACHE=ROOT/'data/raw/nfl_v4'

def dump(path,obj):
 path.write_text(json.dumps(obj,indent=2,allow_nan=False,default=lambda x:x.item() if isinstance(x,np.generic) else str(x))+'\n')

def load_spec(market):
 e=json.loads((HERE/'results.json').read_text())['markets'][market]
 with (HERE/'artifacts/p0'/f'{market}.pkl').open('rb') as f:m=pickle.load(f)
 assert e['chosen']==m.family
 return m

def fit_recipe(saved,train,extra=()):
 """Restore constructor family aliases; deepcopy.fit is WRONG for p0 Core aliases."""
 cols=list(dict.fromkeys(saved.cols+list(extra)));family=saved.family
 if isinstance(saved,NFLCore):m=NFLCore(family,saved.market,cols).fit(train)
 else:
  kind=family.replace('p0_glm_no_dvp','v3_glm').replace('p0_lightgbm_no_dvp','v3_lightgbm')
  m=Core(kind,cols,saved.chain,saved.count).fit(train);m.family=family;m.market=saved.market
 m.train_max_date=str(train.date.max());return m

def shifted_mean(m,train,test):
 mu=m.mean(test)
 if m.market=='player_reception_yds':
  delta,_=correction(train[['snap3','snap8']].to_numpy(float),train.y.to_numpy()-m.mean(train),test[['snap3','snap8']].to_numpy(float));mu=np.maximum(.01,mu+delta)
 return mu

def served_probability(dist,mu,lines):
 """Exactly runtime.p_over: exported 99 quantiles or unnormalised PMF tail."""
 p=[]
 for mean,line in zip(mu,lines):
  e=dist.export(float(mean))
  if e.get('pmf') is not None:p.append(np.clip(1-sum(e['pmf'][:max(0,int(np.floor(line))+1)]),0,1))
  else:
   q=e['quantiles'];below=sum(v<=line for v in q);p.append(np.clip(1-(below+.5)/(len(q)+1),.5/(len(q)+1),1-.5/(len(q)+1)))
 return np.asarray(p)

def parity(frame):
 rows=[]
 for path in sorted((ROOT/'data/predictions').glob('nfl_2026-10-*.json')):
  payload=json.loads(path.read_text());date=payload['date']
  # Build target features from saved identities, independent of outcome participation.
  from serving_receipts import history_cutoff
  from v4_data import load_current
  raw,g=load_current();cutoff=history_cutoff(date,payload['generated']);raw=raw[raw.date<cutoff];future=[]
  for key,p in payload['players'].items():
   pid=p.get('athlete_id');gid=p.get('event_id')
   if not pid or not gid or gid not in g.index:continue
   h=raw[raw.player_id.eq(pid)&raw.date.lt(date)]
   if h.empty:continue
   gg=g.loc[gid];future.append(dict(player_id=pid,player_display_name=p['display'],position=h.iloc[-1].position,team=p['team'],season=gg.season,week=gg.week,game_id=gid,date=date,future=True))
  f=core.build(raw[raw.date<date],g,future=future);f=f[f.date==date]
  from v3_features import enrich
  from p0 import nfl_opportunity
  f=nfl_opportunity(enrich(f,raw[raw.date<date],g),raw[raw.date<date])
  for market in core.MARKETS:
   saved=load_spec(market);tr=frame[(frame.market==market)&(frame.date<=saved.train_max_date)]
   refit=fit_recipe(saved,tr);va=f[f.market==market]
   if va.empty:continue
   # Saved projection correction must exactly match the operational cutoff.
   for mode,m in [('loaded_artifact',saved),('refit_original_cutoff',refit)]:
    mu=signal_mean(m,va,'nfl',market,date)
    for i,r in enumerate(va.itertuples()):
     target=payload['players'][core.norm_name(r.player_display_name)]['markets'].get(market)
     if not target:continue
     exported=m.dist.export(float(mu[i]))
     left=np.asarray(target.get('pmf',target.get('quantiles')));right=np.asarray(exported.get('pmf',exported.get('quantiles')))
     err=max(abs(float(target['mean'])-float(exported['mean'])),float(np.max(abs(left-right)))) if left.shape==right.shape else float('inf')
     rows.append(dict(file=str(path.relative_to(ROOT)),market=market,player=r.player_display_name,mode=mode,max_error=err if np.isfinite(err) else None,passed=bool(err<=1e-8)))
 dump(RUN/'N_PARITY.json',dict(tolerance=1e-8,rows=rows,passed=bool(rows) and all(x['passed'] for x in rows),certified=False,limitations=['Issue-date statistics cutoff corrected; mutable roof and historical signal deployment still require issued numeric serving receipts. Numeric match alone does not certify publication or current-incumbent identity.']))
 return rows

def panel():
 p=CACHE/'replay_features_current.pkl.gz'
 if p.exists():return pd.read_pickle(p)
 from v4_data import load_current
 raw,g=load_current();f=pd.read_pickle(HERE/'artifacts/p0/features.pkl.gz')
 if raw.date.max()>f.date.max():
  from v3_features import enrich
  from p0 import nfl_opportunity
  built=core.build(raw,g);built=built[built.date>f.date.max()]
  newer=nfl_opportunity(enrich(built,raw,g),raw)
  f=pd.concat([f,newer],ignore_index=True)
 # No re-use of retained OOF probabilities; this is the incumbent feature recipe only.
 f=enrich_v4(f,raw,g);assert (f.features_asof<f.date).all();f.to_pickle(p);return f

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--parity-only',action='store_true');ap.add_argument('--market');args=ap.parse_args()
 frame=panel()
 if not args.market:
  checks=parity(frame);print('PARITY',len(checks),sum(x['passed'] for x in checks),flush=True)
 if args.parity_only:return
 contracts=pd.read_pickle(ROOT/'data/projection_cache/nfl_contracts.pkl').rename(columns={'gid':'game_id','pid':'player_id','line':'strike','y':'truth','date':'quote_date'})
 hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [HERE/'results.json',HERE/'artifacts/p0/features.pkl.gz',ROOT/'models/lab/artifacts/nfl_player_reception_yds.json']}
 dump(RUN/'N_REPLAY_MANIFEST.json',dict(hashes=hashes,weekly_train_policy='date < first PT date of season/week',max_observed_date=str(frame.date.max()),max_2026_week=int(frame[frame.season==2026].week.max()),limitations=['Frozen family selection uses 2023/24; auxiliary only','2025 architecture holdout reused','Historical publication timestamps not independently certified','Weekly refit is selected-recipe counterfactual, not archived historical deployment','Operational parity reported separately; saved means alone do not certify historical full serving path']))
 for market in ([args.market] if args.market else core.MARKETS):
  output=CACHE/f'replay_{market}.pkl.gz'
  if output.exists():print('CACHED',market,flush=True);continue
  z=frame[frame.market==market].copy();saved=load_spec(market);pieces=[]
  for (season,week),va in z[z.season.between(2023,2026)].groupby(['season','week'],sort=True):
   if season==2026 and week>8:continue
   tr=z[z.date<va.date.min()];assert tr.date.max()<va.date.min()
   m=fit_recipe(saved,tr);mb=shifted_mean(m,tr,va)
   base=va[['game_id','player_id','date','season','week','market','y','line']].copy().rename(columns={'line':'strike','y':'actual'})
   base['kind']='pseudo'
   if market=='targets6':base['strike']=5.5
   real=contracts[contracts.market==market].merge(va[['game_id','player_id','date','season','week','market','y']],on=['game_id','player_id','market'],how='inner',validate='many_to_one',suffixes=('_old',''))
   if len(real):
    assert np.allclose(real.actual,real.y)
    real=real[['game_id','player_id','date','season','week','market','actual','strike','market_p']].copy();real['kind']='real'
   board=pd.concat([base,real],ignore_index=True);board=board.drop_duplicates(['game_id','player_id','market','strike','kind'])
   idx={(r.game_id,r.player_id):i for i,r in enumerate(va.itertuples())};take=np.array([idx[(r.game_id,r.player_id)] for r in board.itertuples()]);board['incumbent']=served_probability(m.dist,mb[take],board.strike.to_numpy());board['train_max_date']=str(tr.date.max());board['truth']=(board.actual>board.strike).astype(int)
   board=board[board.actual!=board.strike].copy();take=np.array([idx[(r.game_id,r.player_id)] for r in board.itertuples()])
   for group,cols in GROUPS.items():
    if season<2025:board[group]=np.nan;continue
    cm=fit_recipe(saved,tr,cols);mc=shifted_mean(cm,tr,va);board[group]=served_probability(cm.dist,mc[take],board.strike.to_numpy())
   pieces.append(board);print(market,season,week,'train',len(tr),'test',len(board),flush=True)
  pd.concat(pieces,ignore_index=True).to_pickle(output)
 print('NFL replay complete; research only',flush=True)
if __name__=='__main__':main()
