#!/usr/bin/env python3
import gzip,json,hashlib,sys
from pathlib import Path
from datetime import datetime
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
x=json.loads((O/'analysis_results.json').read_text());mismatch=[]
for rel,sha in x['inputs_sha256'].items():
 p=R/rel
 if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=sha:mismatch.append(rel)
d=json.load(gzip.open(O/'paper_nov28_grades.json.gz','rt'));p=R/'data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-28/candidates.json.gz';assert hashlib.sha256(p.read_bytes()).hexdigest()==d['candidate_sha256'];c=json.load(gzip.open(p,'rt'));counts={};T=datetime.fromisoformat(d['captured_utc']);valid={}
for r in c['candidates_included']:
 m=d['markets'].get(r['ticker']);grade='unknown' if not m else 'pending' if m['status'] not in ('finalized','settled') else 'void' if m['result'] not in ('yes','no') else 'win' if m['result']==r['side'] else 'loss';counts[grade]=counts.get(grade,0)+1
 if grade in ('win','loss'):
  assert datetime.fromisoformat(m['settlement_ts'].replace('Z','+00:00'))<=T
  valid[(r['ticker'],r['side'])]=grade
assert counts==d['counts'];assert all(valid[(r['ticker'],r['side'])]==r['grade'] for r in d['graded']);assert len(d['graded'])==sum(counts[k] for k in ('win','loss'))
g=json.loads((O/'paper_grading_results.json').read_text());assert sum(v['n'] for v in g.values())==len(set(r['ticker'] for r in d['graded']))
print(json.dumps({'verified_grade_counts':counts,'selected_unique_tickers':sum(v['n'] for v in g.values()),'input_hash_mismatches':mismatch},indent=2));sys.exit(bool(mismatch))
