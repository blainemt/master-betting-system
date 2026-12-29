#!/usr/bin/env python3
"""Eligible 28 Nov paper rows vs mapping's 28 Nov promotion; never claims prereg custody."""
import gzip,json,sys,collections
from pathlib import Path
from datetime import datetime
import numpy as np
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;sys.path.insert(0,str(R))
from engine.alt_ladder import cal_prob
P=json.loads((R/'data/engine/alt_ladder_v1.json').read_text()); d=json.load(gzip.open(O/'paper_nov28_grades.json.gz','rt'));T=datetime.fromisoformat('2026-11-28T13:54:27-08:00');parse=lambda s:datetime.fromisoformat(s.replace('Z','+00:00'));best={};exclude=collections.Counter()
for r in d['graded']:
 m=d['markets'][r['ticker']];start=parse(r['start_utc']);fetch=parse(r['source_fetched_at']);settle=parse(m['settlement_ts']) if m.get('settlement_ts') else None
 if start<=T or not fetch<start or not parse(d['candidate_frozen_at_pt'])<start or not settle or settle<=T:exclude['bad_timing']+=1;continue
 t=r['ticker']
 if t not in best or r['model_p']>best[t]['model_p']:best[t]=r
out={};rng=np.random.default_rng(20261129)
for s in ('nba','nhl'):
 rows=[v for v in best.values() if v['league']==s];games={}
 for r in rows:
  a=r['ask'];q=cal_prob(r['model_p'],a,s,r['market'],P);y=int(r['grade']=='win');ac=np.clip(a,.001,.999);qc=np.clip(q,.001,.999);v=games.setdefault(r['game'],[0,0.,0.]);v[0]+=1;v[1]+=(q-y)**2-(a-y)**2;v[2]+=-y*np.log(qc/ac)-(1-y)*np.log((1-qc)/(1-ac))
 a=np.array(list(games.values()));t=a.sum(0);ix=rng.integers(0,len(a),(10000,len(a)));z=a[ix].sum(1);out[s]={'legs':len(rows),'games':len(games),'brier':float(t[1]/t[0]),'ll':float(t[2]/t[0]),'game_ci95':np.quantile(z[:,1:]/z[:,0,None],[.025,.975],axis=0).T.tolist()}
out={'promotion_commit':'dbe84858f','promotion_committer_time_pt':T.isoformat(),'input_candidate_frozen_at_pt':d['candidate_frozen_at_pt'],'exclusions':dict(exclude),'segments':out,'limit':'Counterfactual recomputation using a previously frozen raw forecast. Settlements and games followed promotion, but the source candidate freeze preceded promotion, and prospective observation of the promoted output and prereg eligibility have not been established; results were exposed by this audit and cannot alone trigger rollback.'}
(O/'post_promotion_results.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
