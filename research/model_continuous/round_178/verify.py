#!/usr/bin/env python3
import collections, hashlib, json, re, unicodedata
from pathlib import Path
import numpy as np
import pandas as pd
D=Path(__file__).resolve().parent
result=json.loads((D/'results.json').read_text()); saved=json.loads((D/'cohort.json').read_text()); src=D.parent/'round_173/cohort.json'; box=D.parents[1]/'ideas/data_dig/clean/nba_espn_player_box_2026-10-21_2026-11-30.parquet'
for p,key in ((src,'cohort_sha256'),(box,'box_sha256')):assert hashlib.sha256(p.read_bytes()).hexdigest()==result['sources'][key]
x=pd.read_parquet(box,filters=[('date_utc','>=','2026-11-23'),('date_utc','<','2026-11-28T12:00Z')],columns=['date_utc','game_id','team_abbr','athlete_name','completed','did_not_play','pts','reb','ast'])
x['date']=pd.to_datetime(x.date_utc,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
x['team']=x.team_abbr.replace({'GS':'GSW','NO':'NOP','NY':'NYK','SA':'SAS','UTAH':'UTA','WSH':'WAS'})
groups={(date,gid):set(g.team) for (date,gid),g in x.groupby(['date','game_id'])}
def normalize(s):return ''.join(c for c in unicodedata.normalize('NFKD',str(s)).upper() if c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ')
def encode(s):
 words=[normalize(w) for w in str(s).split() if normalize(w) not in {'JR','SR','II','III','IV','V'}]
 return words[0][0]+''.join(words[1:]) if len(words)>1 else ''
x['encoding']=x.athlete_name.map(encode)
source=json.loads(src.read_text())['pairs']; expected={}; categories=collections.Counter()
def y(z):return z['y'] if z['side']=='yes' else 1-z['y']
for r in source:
 date,game,ticker=r['key']; match=game.split('|')[1]; s=re.sub(r'\d+$','',ticker)
 if len(match)!=6:categories['bad_game']+=1;continue
 candidate=x[(x.date==date)&(x.team==s[:3])&(x.encoding==s[3:])]
 candidate=candidate[[groups[(date,gid)]==set([match[:3],match[3:]]) for gid in candidate.game_id]]
 if len(candidate)!=1:categories['no_or_ambiguous_box']+=1;continue
 b=candidate.iloc[0]
 if not b.completed or b.did_not_play:categories['not_final_or_dnp']+=1;continue
 try:
  stats=[int(b[z]) for z in ['pts','reb','ast']];assert all(a>=0 and str(a)==str(b[z]).strip() for a,z in zip(stats,['pts','reb','ast']))
 except (ValueError,TypeError,AssertionError):categories['invalid_stats']+=1;continue
 component=stats[['KXNBAPTS','KXNBAREB','KXNBAAST'].index(r['series'])]; total=sum(stats)
 if [int(component>=r['k']),int(component>=r['m']),int(total>=r['m'])]!=[y(r['low']),y(r['high']),y(r['pra'])]:categories['grade_mismatch']+=1;continue
 key=tuple(r['key'])+(r['series'],r['k'],r['m']); assert key not in expected
 expected[key]=(component,total-component,r['y']);categories['matched']+=1
assert dict(categories)==result['matching_counts']
rows=saved['train']+saved['test']; assert len(rows)==len(expected)
for r in rows:assert expected[tuple(r['key'])+(r['series'],r['k'],r['m'])]==(r['component'],r['other'],r['y'])
train=saved['train']; test=saved['test']; others=np.array([r['other'] for r in train if r['interval']]); fraction=sum(r['y'] for r in train)/len(others)
assert abs(fraction-result['conditional_fraction'])<1e-14
def check(p,y,rec):
 p=np.asarray(p,dtype=float); y=np.asarray(y,dtype=float); c=np.clip(p,.001,.999)
 actual=[len(y),sum(y),p.mean(),np.mean((p-y)**2),np.mean(-y*np.log(c)-(1-y)*np.log1p(-c))]
 assert np.allclose(actual,[rec[k] for k in ['n','hits','mean','brier','ll']],atol=1e-12,rtol=0)
for r in test:
 F=np.mean([np.mean(others<=r['m']-1-v) for v in range(r['k'],r['m'])]); assert abs(r['allowance']-min(r['ind'],r['gap']*F))<1e-14
 assert abs(r['pooled']-min(r['ind'],r['gap']*fraction))<1e-14
 assert abs(r['cap']-min(r['ind'],r['gap']))<1e-14
for field in ('ind','cap','pooled','allowance'):check([r[field] for r in test],[r['y'] for r in test],result['joint_scores'][field])
for split in ('train','test'):
 rows=saved[split]; rec=result[split]; legs={(r[z]['date'],r[z]['ticker'],r[z]['side']):r[z] for r in rows for z in ('low','high','pra')}
 assert [len(rows),len(legs),len({tuple(r['key'][:2]) for r in rows}),len({tuple(r['key']) for r in rows}),sum(r['interval'] for r in rows),sum(r['y'] for r in rows)]==[rec[k] for k in ('pairs','legs','games','player_games','interval_hits','joint_hits')]
 assert sorted({r['key'][0] for r in rows})==rec['dates']
 if split=='test':
  for field in ('p','ask'):check([r[field] for r in legs.values()],[r['y'] for r in legs.values()],result['side_scores'][field])
assert dict(collections.Counter(r['series'] for r in test))==result['series']
output={'source_hashes':'pass','independent_box_rejoin_and_exclusions':'pass','cohort_counts':'pass','formula_and_scores':'pass'}
(D/'verification.json').write_text(json.dumps(output,indent=2)+'\n');print(json.dumps(output,indent=2))
