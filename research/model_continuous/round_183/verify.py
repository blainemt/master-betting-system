#!/usr/bin/env python3
import hashlib,json,math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit,logit
D=Path(__file__).resolve().parent;ROOT=D.parents[2]
c=json.loads((D/'cohort.json').read_text());out=json.loads((D/'results.json').read_text()); allrows=c['train']+c['test']
assert len({r['game_id'] for r in allrows})==len(allrows)
for path,sha in out['source_sha256'].items():assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==sha
G=pd.read_parquet(ROOT/'data/cbb/games.parquet',columns=['game_id','home_id','start_utc','neutral','final']).assign(game_id=lambda z:z.game_id.astype(str)).set_index('game_id')
P=pd.read_parquet(ROOT/'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet',columns=['ticker','horizon','result','yes_bid','yes_ask','floor_strike','candle_end_utc','scheduled_start_utc']);P=P[P.horizon.eq('last')].set_index('ticker')
used=set()
for r in allrows:
 t=G.loc[r['game_id']]; p=P.loc[r['ticker']];assert isinstance(p,pd.Series) and isinstance(t,pd.Series)
 assert str(t.home_id)==r['home_id'] and not bool(t.neutral)
 assert pd.Timestamp(p.candle_end_utc)<pd.Timestamp(p.scheduled_start_utc)==pd.Timestamp(r['start'])
 assert float(p.floor_strike)==r['strike'] and float(p.yes_bid)==r['bid'] and float(p.yes_ask)==r['ask'] and int(p.result=='yes')==r['y']
 vals=[]
 for day,gid,att in r['prior']:
  assert day<r['date'];h=G.loc[gid];assert str(h.home_id)==r['home_id'] and bool(h.final) and not bool(h.neutral) and str(pd.Timestamp(h.start_utc).date())==day
  f=ROOT/'data/cbb/summaries'/f'{gid}.json'; raw=f.read_bytes();assert hashlib.sha256(raw).hexdigest()==out['summary_sha256'][gid];info=json.loads(raw)['gameInfo'];assert str(info['venue']['id'])==r['venue'] and float(info['attendance'])==att;used.add(gid);vals.append(att)
 assert math.isclose(sum(vals)/len(vals),r['attendance'],abs_tol=1e-8)
 f=ROOT/'data/cbb/summaries'/f"{r['game_id']}.json";raw=f.read_bytes();assert hashlib.sha256(raw).hexdigest()==out['summary_sha256'][r['game_id']];assert str(json.loads(raw)['gameInfo']['venue']['id'])==r['venue'];used.add(r['game_id'])
assert len(c['train'])==out['train_n'] and len(c['test'])==out['test_n']
if isinstance(out['fit'],dict):
 b=out['fit']; y=np.array([r['y'] for r in c['test']]);
 for r in c['test']:
  assert abs(r['candidate']-expit(logit(r['mid'])+b['intercept']+b['attendance_per_10000']*r['attendance']/10000))<1e-12
  assert abs(r['intercept_only']-expit(logit(r['mid'])+b['intercept_only']))<1e-12
 for k in ('candidate','intercept_only','mid','ask'):
  p=np.array([r[k] for r in c['test']]);q=np.clip(p,.001,.999)
  assert abs(np.mean((p-y)**2)-out['metrics'][k]['brier'])<1e-12
  assert abs(np.mean(-y*np.log(q)-(1-y)*np.log1p(-q))-out['metrics'][k]['logloss'])<1e-12
print(json.dumps({'passed':True,'eligible_games_checked':len(allrows),'summary_files_checked':len(used),'note':'Does not independently rebuild selection/exclusions or establish historical receipt times, contract semantics or execution.'},indent=2))
