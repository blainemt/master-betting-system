#!/usr/bin/env python3
"""Frozen exposed diagnostic; only reads saved research and parquet files."""
from collections import defaultdict, Counter
from pathlib import Path
import hashlib, json, math
import numpy as np
import pandas as pd
from scipy.special import expit, logit

root=Path(__file__).resolve().parents[3]; here=Path(__file__).resolve().parent
paths=[root/'research/model_continuous/round_233/rows.json',root/'research/cbb_track_2026-11-30/data/games.parquet']+[root/f'data/cbb/schedule_{y}.parquet' for y in range(2023,2028)]
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
old=json.loads(paths[0].read_text()); games=pd.read_parquet(paths[1],columns=['game_id','start_utc','neutral','final','home_id','away_id'])
games['gid']=games.game_id.astype(str); games['start']=pd.to_datetime(games.start_utc,utc=True); games=games[~games.gid.duplicated(False)].set_index('gid')
sched=pd.concat([pd.read_parquet(p,columns=['game_id','start_date','neutral_site','venue_id','home_id','away_id']) for p in paths[2:]],ignore_index=True).drop_duplicates('game_id',keep='last')
sched['start']=pd.to_datetime(sched.start_date,utc=True,errors='coerce'); sched=sched[sched.start.notna()].sort_values(['start','game_id'])
history=defaultdict(list)
for s in sched.itertuples():
    gid=str(s.game_id)
    if gid not in games.index or s.neutral_site != True or pd.isna(s.venue_id): continue
    g=games.loc[gid]
    if g['final'] != True or g['neutral'] != True or g['start']!=s.start or int(g.home_id)!=int(s.home_id) or int(g.away_id)!=int(s.away_id): continue
    for team in (s.home_id,s.away_id): history[(int(team),int(s.venue_id))].append((s.start,gid))
rows=[]
for r in old:
    start=pd.Timestamp(r['start']); candle=pd.Timestamp(r['candle']); prior=[]
    for team in (r['home_id'],r['away_id']):
        items=[{'gid':gid,'start':t.isoformat()} for t,gid in history[(team,r['venue_id'])] if start-pd.Timedelta(days=7)<=t<start and t.date()<start.date() and t<candle]
        prior.append(items)
    diff=len(prior[0])-len(prior[1]); f=float(np.clip(diff,-3,3)/3); d=float(np.clip((r['away_miles']-r['home_miles'])/1000,-3,3)); x=f*d; p=r['model']; z=logit(p)
    rows.append({**{k:r[k] for k in ('gid','ticker','start','date','candle','venue_id','home_id','away_id','home_miles','away_miles','geocode_match','y','model','ask')},'home_prior':prior[0],'away_prior':prior[1],'difference':diff,'f':f,'d':d,'x':x,'positive':float(expit(z+.15*x)),'negative':float(expit(z-.15*x)),'positive_main':float(expit(z+.15*f)),'negative_main':float(expit(z-.15*f))})
assert len(rows)==157 and len({r['gid'] for r in rows})==len(rows)
y=np.array([r['y'] for r in rows]); dates=sorted({r['date'] for r in rows}); inds=[np.array([i for i,r in enumerate(rows) if r['date']==d]) for d in dates]; losses={}; metrics={}
for key in ('model','ask','positive','negative','positive_main','negative_main'):
    p=np.array([r[key] for r in rows]); q=np.clip(p,.001,.999); b=(p-y)**2; l=-y*np.log(q)-(1-y)*np.log1p(-q); losses[key]=(b,l); metrics[key]={'mean':float(p.mean()),'brier':float(b.mean()),'logloss':float(l.mean())}
rng=np.random.default_rng(237); samples=rng.integers(0,len(dates),size=(5000,len(dates))); diffs={}
for a,b in [('model','ask'),('positive','ask'),('negative','ask'),('positive','positive_main'),('negative','negative_main')]:
    result={}
    for j,name in enumerate(('brier','logloss')):
        v=losses[a][j]-losses[b][j]; sums=np.array([v[i].sum() for i in inds]); counts=np.array([len(i) for i in inds]); vals=sums[samples].sum(axis=1)/counts[samples].sum(axis=1); result[name]=float(v.mean()); result[name+'_ci95']=np.quantile(vals,[.025,.975]).tolist()
    diffs[a+'_minus_'+b]=result
res={'source_sha256':{str(p.relative_to(root)):sha(p) for p in paths},'n':len(rows),'games':len({r['gid'] for r in rows}),'dates':len(dates),'hits':int(y.sum()),'home_prior_total':sum(len(r['home_prior']) for r in rows),'away_prior_total':sum(len(r['away_prior']) for r in rows),'difference_counts':dict(sorted(Counter(r['difference'] for r in rows).items())),'nonzero_load_difference':sum(r['difference']!=0 for r in rows),'nonzero_interaction':sum(abs(r['x'])>1e-12 for r in rows),'nonzero_interaction_dates':len({r['date'] for r in rows if abs(r['x'])>1e-12}),'geocode_counts':dict(Counter(r['geocode_match'] for r in rows)),'metrics':metrics,'differences':diffs}
(here/'rows.json').write_text(json.dumps(rows,indent=2)+'\n'); (here/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n'); print(json.dumps(res,indent=2,sort_keys=True))
