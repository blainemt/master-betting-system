"""Offline integrity and arithmetic checks; selector is shared with study."""
import base64, gzip, hashlib, json, math, datetime as dt
from pathlib import Path
import study
h=Path(__file__).resolve().parent
r=json.load(gzip.open(h/'receipt.json.gz','rt'));c=json.loads((h/'cohort.json').read_text())
assert study.sha((h/'receipt.json.gz').read_bytes())==c['receipt_sha256']
assert r['prereg_sha256']==study.sha((h/'PREREG.md').read_bytes())
assert r['source_sha256']==study.sha((h/'study.py').read_bytes())
raw=[]
for x in r['reads']:
 b=base64.b64decode(x['body_b64'],validate=True);assert hashlib.sha256(b).hexdigest()==x['sha256'];raw.append(json.loads(b))
sd=raw[0]['events'];i=1;data={}
for ser in study.SERIES:
 es=[]
 while True:
  v=raw[i];i+=1;es+=v['events']
  if not v.get('cursor'):break
 data[ser]=es
assert i==len(raw)
out,cnt=study.select(sd,data[study.SERIES[0]],data[study.SERIES[1]],dt.datetime.fromisoformat(r['reads'][-1]['end']))
assert out==c['selected'] and cnt==c['counts']
for row in out:
 a=row['first_half']['ask'];b=row['full_game']['ask'];assert abs(row['forecasts']['independence']-a*b)<1e-12
 for key,t in [('theta_minus_0_5',-.5),('theta_plus_0_5',.5),('theta_plus_1_0',1.)]:
  x=row['forecasts'][key];assert abs(x*(1-a-b+x)-math.exp(t)*(a-x)*(b-x))<1e-12
res={'read_hashes_verified':len(raw),'pairs_reconstructed':len(out),'counts_match':True,'forecast_equations_verified':True,'limitation':'Shared selector and sources; no independent identity, timing, settlement, depth or fill authentication.'}
(h/'verification.json').write_text(json.dumps(res,indent=2)+'\n');print(json.dumps(res))
