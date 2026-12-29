import hashlib,json,math
from collections import Counter,defaultdict
from pathlib import Path
D=Path('research/model_continuous/round_440');ref=json.loads(Path('research/model_continuous/round_291/reliability/results.json').read_text());res=json.loads((D/'reliability_results.json').read_text());retained={};excluded=0
for name,sha in ref['inputs_sha256'].items():
 b=Path(name).read_bytes();assert hashlib.sha256(b).hexdigest()==sha
 for x in json.loads(b)['cohort']:
  side=x['side'].lower(); p=float(x['model_p']); raw=x.get('model_p_raw');flag=any(x.get(k) is True for k in ('model_p_saturated','model_p_capped',side+'_model_p_saturated',side+'_model_p_capped'))
  if not .05<p<.95 or flag or (raw is not None and not .05<float(raw)<.95):excluded+=1;continue
  key=(x['ticker'],side);assert key not in retained
  retained[key]=(p,float(x['ask']),int(x['result']),x.get('event_id') or x.get('game'))
rows=[json.loads(s) for s in (D/'reliability_rows.jsonl').read_text().splitlines()]
assert len(rows)==len(retained)==res['all']['n'] and excluded==res['excluded_saturated_or_flagged']
for r in rows:assert retained[(r['ticker'],r['side'])]==(r['p'],r['ask'],r['y'],r['game'])
def verify(data,report):
 assert len(data)==report['n'] and sum(x[2] for x in data)==report['hits'] and len({x[3] for x in data})==report['games']
 assert math.isclose(sum(x[0] for x in data)/len(data),report['mean_p'],abs_tol=1e-12) and math.isclose(sum(x[1] for x in data)/len(data),report['mean_ask'],abs_tol=1e-12)
verify(list(retained.values()),res['all'])
for name,lo,hi in [('<50',.05,.5),('50-60',.5,.6),('60-70',.6,.7),('70-80',.7,.8),('80-90',.8,.9),('90-95',.9,.95)]:verify([v for v in retained.values() if lo<=v[0]<hi],res['buckets'][name])
out={'verified':True,'source_files':len(ref['inputs_sha256']),'retained':len(retained),'excluded':excluded,'bucket_groups':len(res['buckets'])};(D/'reliability_verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
