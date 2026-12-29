#!/usr/bin/env python3
from collections import Counter, defaultdict
from datetime import timedelta
from fractions import Fraction
from itertools import groupby
from pathlib import Path
import hashlib, json, math, re
import numpy as np
import pandas as pd
from scipy.special import ndtr

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
SRC=ROOT/'research/college_pregame_2026-11-28'
c=Counter(); games=[]; boxes=defaultdict(list); hashes={}
def digest(p):
 with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def boxval(yards,s):
 if not re.fullmatch(r"\s*\d+\s*",str(yards)):return None
 y=int(yards)
 if y>1000:return None
 m=re.fullmatch(r'\s*(\d+)\s*[-/]\s*(\d+)\s*',str(s))
 if not m:return None
 v,n=map(int,m.groups())
 return (y,n) if 0<=v<=n<=150 and n>0 else None
for yr in range(2022,2026):
 sp=SRC/f'cfb_schedule_{yr}.parquet';bp=SRC/f'cfb_team_box_{yr}.parquet'
 hashes[sp.name]=digest(sp);hashes[bp.name]=digest(bp)
 s=pd.read_parquet(sp,columns=['game_id','season','game_date','neutral_site','home_id','away_id','home_score','away_score','status'])
 for r in s.itertuples(index=False):
  if r.status!='STATUS_FINAL':c['nonfinal']+=1;continue
  try:
   assert int(r.season)==yr and all(pd.notna(x) for x in (r.game_id,r.home_id,r.away_id,r.home_score,r.away_score))
   gid,h,a,hs,aws=map(int,(r.game_id,r.home_id,r.away_id,r.home_score,r.away_score))
   assert h!=a and hs>=0 and aws>=0 and hs==r.home_score and aws==r.away_score and hs!=aws
   ts=pd.Timestamp(r.game_date);assert ts.tzinfo is not None
   day=ts.tz_convert('America/Los_Angeles').date();assert day.year in (yr,yr+1)
   games.append(dict(season=yr,gid=gid,home=h,away=a,day=day,y=int(hs>aws),neutral=bool(r.neutral_site) if pd.notna(r.neutral_site) else None))
  except (AssertionError,ValueError,TypeError,OverflowError):c['invalid_final']+=1
 b=pd.read_parquet(bp,columns=['season','game_id','team_id','netPassingYards','completionAttempts'])
 for r in b.itertuples(index=False):
  try:
   assert int(r.season)==yr and pd.notna(r.game_id) and pd.notna(r.team_id)
   boxes[(yr,int(r.game_id),int(r.team_id))].append(boxval(r.netPassingYards,r.completionAttempts))
  except (AssertionError,ValueError,TypeError,OverflowError):c['invalid_box_key']+=1
ids=Counter((g['season'],g['gid']) for g in games);td=Counter((g['season'],g['day'],t) for g in games for t in (g['home'],g['away']))
valid=[]
for g in games:
 if ids[(g['season'],g['gid'])]!=1 or any(td[(g['season'],g['day'],t)]!=1 for t in (g['home'],g['away'])):c['ambiguous_game']+=1
 else:valid.append(g)
games=sorted(valid,key=lambda g:(g['day'],g['gid']))
p=pd.read_parquet(SRC/'cfb_v2_predictions.parquet',columns=['season','event','date','features_asof','train_max_date','mean_margin','sd_margin'],filters=[('season','>=',2022),('season','<=',2025)])
hashes['pred_filtered_rows']=hashlib.sha256(pd.util.hash_pandas_object(p,index=True).values.tobytes()).hexdigest()
preds=defaultdict(list)
for r in p.itertuples(index=False):preds[(int(r.season),str(r.event))].append(r)
def rates(hist,season,team):
 own=[];opp=[]
 for g in hist[-3:]:
  other=g['away'] if g['home']==team else g['home']
  a=boxes[(season,g['gid'],team)];b=boxes[(season,g['gid'],other)]
  if len(a)!=1 or len(b)!=1 or a[0] is None or b[0] is None:return None
  own.append(a[0]);opp.append(b[0])
 return Fraction(sum(z[0] for z in own),sum(z[1] for z in own)),Fraction(sum(z[0] for z in opp),sum(z[1] for z in opp))
def prob(mu,sd):return float(np.clip(ndtr(mu/sd),.005,.995))
hist=defaultdict(list);rows=[]
for day,group in groupby(games,key=lambda g:g['day']):
 today=list(group)
 for g in today:
  h=hist[(g['season'],g['home'])];a=hist[(g['season'],g['away'])]
  if len(h)<3 or len(a)<3:c['insufficient_history']+=1;continue
  if h[-1]['day']>day-timedelta(days=2) or a[-1]['day']>day-timedelta(days=2):c['two_day_guard']+=1;continue
  hr=rates(h,g['season'],g['home']);ar=rates(a,g['season'],g['away'])
  if hr is None or ar is None:c['missing_or_malformed_box']+=1;continue
  ps=preds[(g['season'],str(g['gid']))]
  if len(ps)!=1:c['missing_or_duplicate_prediction']+=1;continue
  pr=ps[0]
  try:
   assert pr.date==day.isoformat() and pd.notna(pr.train_max_date) and pd.notna(pr.features_asof) and pr.train_max_date<pr.date and pr.features_asof<pr.date
   mu,sd=float(pr.mean_margin),float(pr.sd_margin);assert math.isfinite(mu) and math.isfinite(sd) and sd>0
  except (AssertionError,ValueError,TypeError):c['invalid_prediction']+=1;continue
  x=hr[0]+ar[1]-ar[0]-hr[1];sign=int((x>0)-(x<0))
  rows.append(dict(season=g['season'],gid=g['gid'],day=day.isoformat(),home=g['home'],away=g['away'],y=g['y'],sign=sign,x=float(x),neutral=g['neutral'],base=prob(mu,sd),plus=prob(mu+sign,sd),minus=prob(mu-sign,sd)))
 for g in today:
  for team in (g['home'],g['away']):hist[(g['season'],team)].append(g)
assert len(rows)+sum(c[k] for k in ('insufficient_history','two_day_guard','missing_or_malformed_box','missing_or_duplicate_prediction','invalid_prediction'))==len(games)
def summary(rs):
 o={'games':len(rs),'dates':len({r['day'] for r in rs}),'signals':dict(Counter(str(r['sign']) for r in rs)),'neutral':sum(r['neutral'] is True for r in rs),'neutral_unknown':sum(r['neutral'] is None for r in rs)}
 if rs:
  y=np.array([r['y'] for r in rs]);o['hit']=float(y.mean())
  for k in ('base','plus','minus'):
   q=np.array([r[k] for r in rs]);o[k]={'mean_p':float(q.mean()),'calibration':float(q.mean()-y.mean()),'log_loss':float(np.mean(-y*np.log(q)-(1-y)*np.log1p(-q))),'brier':float(np.mean((q-y)**2))}
 return o
rng=np.random.default_rng(134134);tests=[]
for year in (2023,2024,2025):
 rs=[r for r in rows if r['season']==year]
 for name in ('plus','minus'):
  t={'season':year,'direction':name,'games':len(rs),'dates':len({r['day'] for r in rs}),'nonzero':sum(r['sign']!=0 for r in rs)}
  if t['games']>=200 and t['dates']>=20 and t['nonzero']>=30:
   y=np.array([r['y'] for r in rs]);b=np.array([r['base'] for r in rs]);q=np.array([r[name] for r in rs]);v=(-y*np.log(b)-(1-y)*np.log1p(-b))-(-y*np.log(q)-(1-y)*np.log1p(-q));eff=float(v.mean());n=len(v)
   gb=np.array([v[rng.integers(0,n,n)].mean() for _ in range(5000)]);grp=defaultdict(list)
   for r,z in zip(rs,v):grp[r['day']].append(z)
   ds=sorted(grp);sums=np.array([sum(grp[d]) for d in ds]);sizes=np.array([len(grp[d]) for d in ds]);k=len(ds)
   db=np.empty(5000)
   for i in range(5000):
    ix=rng.integers(0,k,k);db[i]=sums[ix].sum()/sizes[ix].sum()
   pval=1. if not np.any(v) else max((1+np.count_nonzero(abs(gb-eff)>=abs(eff)))/5001,(1+np.count_nonzero(abs(db-eff)>=abs(eff)))/5001)
   t.update(effect=eff,brier_gain=float(np.mean((b-y)**2-(q-y)**2)),game_ci=np.quantile(gb,[.025,.975]).tolist(),date_ci=np.quantile(db,[.025,.975]).tolist(),p=float(pval))
  tests.append(t)
def adjust(ps,factor):
 order=sorted(range(len(ps)),key=ps.__getitem__);out=[1.]*len(ps);prev=1.
 for rank in range(len(ps),0,-1):
  i=order[rank-1];prev=min(prev,ps[i]*len(ps)*factor/rank,1.);out[i]=prev
 return out
ps=[t.get('p',1.) for t in tests]+[1.,1.];bh=adjust(ps,1);by=adjust(ps,sum(1/i for i in range(1,9)))
for i,t in enumerate(tests):t.update(bh_q=bh[i],by_q=by[i])
out={'prereg_commit':'22dbd2ace','source_fingerprints':hashes,'valid_games':len(games),'eligible_games':len(rows),'counts':dict(c),'summaries':{str(y):summary([r for r in rows if r['season']==y]) for y in range(2022,2026)},'predictive_planned':6,'predictive_estimable':sum('p' in t for t in tests),'economic_planned':2,'economic_estimable':0,'family_m':8,'tests':tests}
pd.DataFrame(rows).to_csv(HERE/'scored.csv',index=False)
(HERE/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,allow_nan=False))
