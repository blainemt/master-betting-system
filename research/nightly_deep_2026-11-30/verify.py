import json,gzip,hashlib,collections
from pathlib import Path
import pandas as pd
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;d=json.load(gzip.open(O/'paper_nov29_grades.json.gz','rt'));candidate=R/'data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29/candidates.json.gz';raw=json.load(gzip.open(candidate,'rt'))['candidates_included'];g=d['graded'];err=[];c=collections.Counter()
if hashlib.sha256(candidate.read_bytes()).hexdigest()!=d['candidate_sha256']:err.append('candidate hash mismatch')
for r in g:
 m=d['markets'][r['ticker']];w=m['result']==r['side'];c[r['grade']]+=1
 if m['status'] not in ('settled','finalized') or m['result'] not in ('yes','no') or (r['grade']=='win')!=w:err.append('grade mismatch '+r['ticker'])
assert len(g)==c['win']+c['loss']
refs={}
for n in ('frozen_refits.json','frozen_refits_v2.json'):
 a=json.loads((O/n).read_text());broken=[]
 for k,h in a['inputs_sha256'].items():
  f=R/k
  if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest()!=h:broken.append(k)
 refs[n]={'checked':len(a['inputs_sha256']),'mismatches':broken};err.extend(n+': '+k for k in broken)
x=pd.read_parquet(O/'joined.parquet');z=x[(x.date=='2026-11-29')&(x.horizon==60)&x.y.isin([0,1])];pairs=z.groupby(['ticker','sport','market','gid']).agg(n=('side','size'),sy=('y','sum'));n_pairs=((pairs.n==2)&(pairs.sy==1)).sum();invalid=((pairs.n==2)&(pairs.sy!=1)).sum()
if invalid:err.append('recorder opposite-side label inconsistencies')
s=json.loads((O/'score_results.json').read_text());
if s['selected_count']!=len({r['ticker'] for r in g}):err.append('selected count mismatch')
out={'candidate_rows':len(raw),'graded_rows':len(g),'win_loss':dict(c),'unique_graded_tickers':len({r['ticker'] for r in g}),'recorded_side_pairs_checked':int(n_pairs),'recorded_side_pairs_inconsistent':int(invalid),'input_hashes':refs,'errors':err};(O/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2));raise SystemExit(bool(err))
