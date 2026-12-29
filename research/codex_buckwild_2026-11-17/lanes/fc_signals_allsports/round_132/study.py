#!/usr/bin/env python3
"""Fixed 2021-24 NFL opposing trench report interaction replay; no sealed seasons read."""
from collections import Counter, defaultdict
from datetime import timedelta
from itertools import groupby
from pathlib import Path
import csv, gzip, hashlib, json, math
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
SRC=ROOT/'research/historical_trends/data/games_nfl.parquet'
INJ=ROOT/'research/codex_buckwild_2026-11-17/lanes/nfl_props/round_80'
ALIAS={'LA':'LAR','JAC':'JAX','OAK':'LV'}
OL={'OL','OT','OG','C','G','T'}
DL={'DL','DE','DT','NT'}
POS=OL|DL
KNOWN={'','QUESTIONABLE','DOUBTFUL','OUT','PROBABLE'}
FLAG={'QUESTIONABLE','DOUBTFUL','OUT'}
def team(x): return ALIAS.get(x,x) if isinstance(x,str) and x else None
def integer(x):
 try: return pd.notna(x) and math.isfinite(float(x)) and float(x)>=0 and float(x).is_integer()
 except (TypeError,ValueError): return False
def digest(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def logit_prob(z):return min(.995,max(.005,1/(1+math.exp(-z))))
def loss(y,p):return -math.log(p if y else 1-p)
cols=['season','week','date','home','away','post','gid','hs','as_']
df=pd.read_parquet(SRC,columns=cols,filters=[('season','>=',2021),('season','<=',2024)])
sourcehash=hashlib.sha256(pd.util.hash_pandas_object(df,index=True).values.tobytes()).hexdigest()
df=df[df.post==0].copy(); df['date']=pd.to_datetime(df.date,errors='coerce');df['home']=df.home.map(team);df['away']=df.away.map(team)
c=Counter(); candidates=[]
for g in df.to_dict('records'):
 if not (g['season'] in range(2021,2025) and integer(g['week']) and g['week']>=1 and pd.notna(g['date']) and g['home'] and g['away'] and g['home']!=g['away'] and isinstance(g['gid'],str) and g['gid'] and integer(g['hs']) and integer(g['as_']) and g['hs']!=g['as_']):
  c['invalid_or_tied']+=1; continue
 g['date']=g['date'].date();g['week']=int(g['week']);candidates.append(g)
ids=Counter(g['gid'] for g in candidates)
pairs=Counter((g['season'],g['week'],*sorted([g['home'],g['away']])) for g in candidates)
tw=Counter((g['season'],g['week'],t) for g in candidates for t in (g['home'],g['away']))
td=Counter((g['season'],g['date'],t) for g in candidates for t in (g['home'],g['away']))
games=[]
for g in candidates:
 if ids[g['gid']]!=1 or pairs[(g['season'],g['week'],*sorted([g['home'],g['away']]))]!=1 or any(tw[(g['season'],g['week'],t)]!=1 or td[(g['season'],g['date'],t)]!=1 for t in (g['home'],g['away'])):
  c['duplicate_schedule_key']+=1;continue
 games.append(g)
games.sort(key=lambda g:(g['date'],g['gid']))
inj=defaultdict(list); hashes={}
for season in range(2021,2025):
 path=INJ/f'injuries_{season}.csv.gz';hashes[str(season)]=digest(path)
 with gzip.open(path,'rt',newline='') as f:
  rd=csv.DictReader(f)
  assert {'season','game_type','team','week','gsis_id','position','report_status','date_modified'} <= set(rd.fieldnames)
  for r in rd:
   if r['season']!=str(season) or r['game_type']!='REG':continue
   if not r['week'].isdigit() or not team(r['team']) or not r['gsis_id']:
    c['invalid_injury_key']+=1;continue
   inj[(season,int(r['week']),team(r['team']))].append(r)
def get_flags(g,t):
 rs=inj[(g['season'],g['week'],t)]
 if not rs:return None,'no_report'
 if len({r['gsis_id'] for r in rs})!=len(rs):return None,'duplicate_injury_id'
 for r in rs:
  d=pd.to_datetime(r['date_modified'],errors='coerce',utc=True)
  if pd.isna(d) or d.date()>=g['date']:return None,'unverified_report_date'
 selected=[r for r in rs if r['position'].strip().upper() in POS]
 if any(r['report_status'].strip().upper() not in KNOWN for r in selected):return None,'unknown_selected_status'
 return (min(2,sum(r['position'].strip().upper() in OL and r['report_status'].strip().upper() in FLAG for r in selected)), min(2,sum(r['position'].strip().upper() in DL and r['report_status'].strip().upper() in FLAG for r in selected))),None
history=defaultdict(list);rows=[];vintage=Counter(); status=Counter(); report_coverage=Counter()
for day,group in groupby(games,key=lambda g:g['date']):
 today=list(group)
 for g in today:
  h,a=g['home'],g['away'];hh=history[(g['season'],h)];ah=history[(g['season'],a)]
  if len(hh)<3 or len(ah)<3:c['insufficient_prior']+=1;continue
  if hh[-1]['date']>day-timedelta(days=2) or ah[-1]['date']>day-timedelta(days=2):c['one_day_guard']+=1;continue
  hf,he=get_flags(g,h);af,ae=get_flags(g,a)
  err=he or ae
  if err:c['excluded_'+err]+=1;continue
  ho,hd=hf;ao,ad=af
  x=ao*hd-ho*ad; odiff=ao-ho; ddiff=ad-hd
  hm=np.clip(np.mean([v['margin'] for v in hh[-3:]]),-28,28);am=np.clip(np.mean([v['margin'] for v in ah[-3:]]),-28,28)
  z=.15+(hm-am)/20+.15*odiff+.15*ddiff
  rows.append({'season':g['season'],'date':day.isoformat(),'gid':g['gid'],'y':int(g['hs']>g['as_']),'x':x,'odiff':odiff,'ddiff':ddiff,'ho':ho,'hd':hd,'ao':ao,'ad':ad,'base':logit_prob(z),'plus':logit_prob(z+.15*x),'minus':logit_prob(z-.15*x)})
 for g in today:
  history[(g['season'],g['home'])].append({'date':day,'margin':g['hs']-g['as_'],'game':g})
  history[(g['season'],g['away'])].append({'date':day,'margin':g['as_']-g['hs'],'game':g})
assert len(rows)+c['insufficient_prior']+c['one_day_guard']+sum(v for k,v in c.items() if k.startswith('excluded_'))==len(games)
def summary(rs):
 out={'games':len(rs),'dates':len({r['date'] for r in rs}),'feature_counts':dict(Counter(str(r['x']) for r in rs))}
 if not rs:return out
 y=np.array([r['y'] for r in rs]);out['hit_rate']=float(y.mean())
 for name in ('base','plus','minus'):
  p=np.array([r[name] for r in rs]);out[name]={'mean_p':float(p.mean()),'calibration':float(p.mean()-y.mean()),'log_loss':float(np.mean(-y*np.log(p)-(1-y)*np.log(1-p))),'brier':float(np.mean((p-y)**2))}
 return out
rng=np.random.default_rng(132132);tests=[]
for year in (2023,2024):
 rs=[r for r in rows if r['season']==year]
 for name in ('plus','minus'):
  t={'season':year,'direction':name,'games':len(rs),'dates':len({r['date'] for r in rs}),'exposed_games':sum(r['x']!=0 for r in rs)}
  if t['games']>=100 and t['dates']>=20 and t['exposed_games']>=20:
   v=np.array([loss(r['y'],r['base'])-loss(r['y'],r[name]) for r in rs]);n=len(v);eff=float(v.mean())
   boot=np.array([v[rng.integers(0,n,n)].mean() for _ in range(5000)])
   groups=defaultdict(list)
   for r,value in zip(rs,v):groups[r['date']].append(value)
   keys=sorted(groups);sums=np.array([sum(groups[k]) for k in keys]);sizes=np.array([len(groups[k]) for k in keys]);nd=len(keys)
   db=np.empty(5000)
   for i in range(5000):
    ix=rng.integers(0,nd,nd);db[i]=sums[ix].sum()/sizes[ix].sum()
   t.update(effect=eff,game_ci=np.quantile(boot,[.025,.975]).tolist(),date_ci=np.quantile(db,[.025,.975]).tolist(),p=float(1.0 if eff==0 and np.all(boot==0) else max((1+np.count_nonzero(np.abs(boot-eff)>=abs(eff)))/5001, (1+np.count_nonzero(np.abs(db-eff)>=abs(eff)))/5001)))
  tests.append(t)
def adjust(ps,factor):
 order=sorted(range(len(ps)),key=ps.__getitem__);out=[1.]*len(ps);prev=1.
 for rank in range(len(ps),0,-1):
  i=order[rank-1];prev=min(prev,ps[i]*len(ps)*factor/rank,1.);out[i]=prev
 return out
ps=[t.get('p',1.) for t in tests]+[1.,1.];bh=adjust(ps,1);by=adjust(ps,sum(1/i for i in range(1,7)))
for i,t in enumerate(tests):t.update(bh_q=bh[i],by_q=by[i])
out={'prereg_commit':'b2a3c6a9b','schedule_filtered_row_hash':sourcehash,'injury_sha256':hashes,'regular_schedule_rows':len(df),'valid_games':len(games),'eligible':len(rows),'counts':dict(c),'report_coverage':dict(report_coverage),'flag_status':dict(status),'flagged_modified_date_utc':dict(vintage),'summaries':{str(s):summary([r for r in rows if (r['season'] in (2021,2022) if s=='discovery' else r['season']==s)]) for s in ('discovery',2023,2024)},'predictive_planned':4,'predictive_estimable':sum('p' in t for t in tests),'economic_planned':2,'economic_estimable':0,'family_m':6,'tests':tests}
with (HERE/'scored.csv').open('w',newline='') as f:
 writer=csv.DictWriter(f,fieldnames=['season','date','gid','y','x','odiff','ddiff','ho','hd','ao','ad','base','plus','minus']);writer.writeheader();writer.writerows(rows)
(HERE/'results.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
