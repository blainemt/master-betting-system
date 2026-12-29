"""Audit selected production artifacts without pretending old holdouts are fresh."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from .core import scores,write_json,sha256
from .data import ROOT

FIXED={'player_points':[9.5,14.5,19.5,24.5,29.5], 'player_rebounds':[3.5,5.5,7.5,9.5],
       'player_assists':[2.5,4.5,6.5,8.5], 'player_threes':[.5,1.5,2.5,3.5],
       'player_points_rebounds_assists':[19.5,24.5,29.5,34.5,39.5], 'player_shots_on_goal':[1.5,2.5,3.5]}


def run(out):
 result={};manifest=[]
 for sport in ('nba','nhl','nfl'):
  path=ROOT/f'models/v2/{sport}/results.json';meta=json.loads(path.read_text())
  manifest.append({'path':str(path.relative_to(ROOT)),'sha256':sha256(path)})
  for market,info in meta.get('markets',{}).items():
   chosen=info.get('chosen');entry={'chosen':chosen,'generated':meta.get('generated'),'holdout_season':meta.get('holdout_season'),
    'passed_shared_harness':False,'reason':'No per-feature historical ingestion stamps/fit cutoff in selected OOF artifact. Original holdout is previously inspected; not fresh confirmation.'}
   base=(chosen or '').replace('_empirical','')
   p=ROOT/f'models/v2/{sport}/artifacts/p0/{market}_{base}_holdout.npz'
   if p.exists() and sport in ('nba','nhl') and market in FIXED:
    lines=FIXED[market]
    if sport=='nhl' and market=='player_points':lines=[.5,1.5]
    # PRA rung order differs among archive versions: fail on undocumented schema.
    if market=='player_points_rebounds_assists':entry['archive_status']='PRA fixed-strike schema not asserted; no guessed score'
    else:
     with np.load(p,allow_pickle=True) as z:
      if z['p'].ndim==2 and z['p'].shape[1]==len(lines)+1:
       pred=z['p'][:,1:];y=(z['target'][:,None]>np.array(lines)[None,:]).astype(int)
       entry['archive_metrics']=scores(y.ravel(),pred.ravel())
       entry['archive_is_exact_chosen']=chosen==base
       entry['archive_family']=base
       if chosen!=base:entry['archive_status']='Pre-empirical predecessor only; not relabeled as current calibrated model'
      else:entry['archive_status']='unverified rung schema; not scored'
    manifest.append({'path':str(p.relative_to(ROOT)),'sha256':sha256(p)})
   else:entry['archive_status']='No verified exact-strike OOF adapter for selected artifact'
   result[f'{sport}/{market}']=entry
 p=ROOT/'data/cbb/oos_contracts.parquet'
 if p.exists():
  d=pd.read_parquet(p,columns=['kind','p','y'])
  for k,a in d.groupby('kind'):
   a=a[a.y.isin([0,1])&a.p.between(0,1)]
   result['ncaab/'+k]={'archive_metrics':scores(a.y,a.p),'passed_shared_harness':False,
    'reason':'Reused OOS artifact; contract capture timestamp and per-feature ingestion history absent. No executable ROI implied.'}
  manifest.append({'path':str(p.relative_to(ROOT)),'sha256':sha256(p)})
 # Existing serving artifacts are audited as state, never imported (imports may
 # mutate caches or load large fitted models).
 for rel in ['research/gamelines_certified_buckets.json','data/cbb/production_calibration.json','models/v2/games/results.json']:
  p=ROOT/rel
  if p.exists():
   manifest.append({'path':rel,'sha256':sha256(p)})
   result[rel]={'passed_shared_harness':False,'reason':'Existing certification/selection metadata alone does not establish shared point-in-time/promotion gates.'}
 write_json(out/'incumbent_artifact_audit.json',{'models':result,'input_manifest':manifest,'promoted':[]})

if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();run(a.out)
