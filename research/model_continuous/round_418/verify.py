#!/usr/bin/env python3
"""Independent reconstruction of test rows, predictions and interval arithmetic."""
import hashlib,json,math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit,logit
root=Path(__file__).resolve().parents[3]; out=Path(__file__).resolve().parent
res=json.loads((out/'results.json').read_text()); files={k:root/'data/cbb'/f'{k}.parquet' for k in res['hashes']}
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(1048576),b''):h.update(block)
 return h.hexdigest()
assert res['hashes']=={k:sha(v) for k,v in files.items()}
g=pd.read_parquet(files['games']);g=g[g.season.eq(2027)].sort_values(['start_utc','game_id']); g['date']=g.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d'); byid=g.set_index('game_id')
p=pd.read_parquet(files['participation']);p=p[p.season.eq(2027)&p.athlete_id.notna()&p.minutes.notna()&p.minutes.ge(0)]; parts={k:v for k,v in p.groupby(['game_id','team_id'])}
b=pd.read_parquet(files['player_box_2027']); b=b[b.season.eq(2027)&b.minutes.notna()&b.minutes.ge(0)&b.starter.notna()]; boxes={k:v for k,v in b.groupby(['game_id','team_id'])}
l=pd.read_parquet(files['closing_lines']); l=l[(l.season==2027)&(l.phase=='explicit_close')]; l=l[np.isfinite(l.home_ml)&np.isfinite(l.away_ml)&(l.home_ml.abs()>=100)&(l.away_ml.abs()>=100)].sort_values(['game_id','priority','provider_id','book'],kind='mergesort').drop_duplicates('game_id').set_index('game_id')
own=pd.read_csv(out/'standalone_rows.csv');market=pd.read_csv(out/'market_rows.csv'); assert len(own)==res['own_n'] and len(market)==res['market_n'] and set(own.game_id).isdisjoint(market.game_id)
def reconstruct_feature(row):
 cur=byid.loc[row.game_id]; terms=[]
 for team in (cur.home_id,cur.away_id):
  before=g[(g.start_utc<cur.start_utc)|((g.start_utc==cur.start_utc)&(g.game_id<row.game_id))]; before=before[(before.home_id==team)|(before.away_id==team)]
  assert len(before)>0; last=before.iloc[-1]; assert last.final and last.date<cur.date
  key=(int(last.game_id),int(team)); a=parts[key]; b=boxes[key]
  assert len(a)>=5 and a.athlete_id.nunique()==len(a) and b.athlete_id.nunique()==len(b)
  aa=a.set_index('athlete_id').minutes.sort_index();bb=b.set_index('athlete_id').sort_index();assert aa.index.equals(bb.index) and np.allclose(aa.to_numpy(),bb.minutes.to_numpy(),atol=.01)
  share=float(bb.loc[~bb.starter.astype(bool),'minutes'].sum()/bb.minutes.sum()); terms.append(share*(last.home_score+last.away_score)/200)
 return terms[0]-terms[1]
def american(x):return 100/(x+100) if x>0 else -x/(100-x)
for frame,lo,hi in [(own,'2026-11-18','2026-11-20'),(market,'2026-11-21','2026-11-24')]:
 assert frame.game_id.nunique()==len(frame) and frame.date.between(lo,hi).all()
 for row in frame.itertuples():
  cur=byid.loc[row.game_id]; assert row.date==cur.date and cur.final and row.y==int(cur.home_score>cur.away_score)
  assert math.isclose(row.feature,reconstruct_feature(row),abs_tol=1e-10)
  odds=l.loc[row.game_id]; home=american(odds.home_ml); away=american(odds.away_ml); assert math.isclose(row.market,home/(home+away),abs_tol=1e-12)
 if frame is own:
  assert np.allclose(frame.intercept,expit(res['coefficients']['intercept'][0]),atol=1e-12)
  beta=res['coefficients']['standalone']; assert np.allclose(frame.standalone,expit(beta[0]+beta[1]*frame.feature),atol=1e-12)
 else:
  beta=res['coefficients']['market_plus']; assert np.allclose(frame.market_plus,expit(beta[0]+beta[1]*logit(frame.market)+beta[2]*frame.feature),atol=1e-12)
rng=np.random.default_rng(418)
for frame,a,b,key in [(own,'standalone','intercept','own_scores'),(market,'market_plus','market','market_scores')]:
 for metric in ['brier','logloss']:
  y=frame.y.to_numpy(); x=frame[a].to_numpy(); z=frame[b].to_numpy()
  if metric=='brier': delta=(x-y)**2-(z-y)**2
  else:
   x=np.clip(x,.001,.999);z=np.clip(z,.001,.999);delta=-y*np.log(x)-(1-y)*np.log1p(-x)+y*np.log(z)+(1-y)*np.log1p(-z)
  ids=[np.flatnonzero(frame.date.to_numpy()==day) for day in sorted(frame.date.unique())]; draws=[]
  for _ in range(2000):
   idx=np.concatenate([ids[i] for i in rng.integers(0,len(ids),len(ids))]);draws.append(np.mean(delta[idx]))
  assert np.isclose(delta.mean(),res[key][metric]['delta'],atol=1e-12) and np.allclose(np.quantile(draws,[.025,.975]),res[key][metric]['ci95'],atol=1e-12)
print(json.dumps({'input_hashes_match':True,'standalone_rows_reconstructed':len(own),'market_rows_reconstructed':len(market),'probabilities_and_all_scores_match':True,'training_coefficients_independently_refit':False},indent=2))
