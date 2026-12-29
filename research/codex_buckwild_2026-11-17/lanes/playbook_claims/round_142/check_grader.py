#!/usr/bin/env python3
"""Exercise R137 using fabricated contracts, mocked clock and in-memory network."""
import contextlib, datetime as dt, gzip, hashlib, importlib.util, io, json
from pathlib import Path
import sys
sys.dont_write_bytecode = True
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'round_137' / 'grade_after_settlement.py'
spec = importlib.util.spec_from_file_location('future_grader_r137', SOURCE)
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
run_id = 1
while (HERE / f'synthetic_run_{run_id:04d}').exists(): run_id += 1
RUN = HERE / f'synthetic_run_{run_id:04d}'
RUN.mkdir()
rows = [
 {'event':'SYNTH_A','ticker':'SYNTH_A1','series':'KXNCAAMBSPREAD','yes_ask':.40,'no_ask':.65},
 {'event':'SYNTH_B','ticker':'SYNTH_B1','series':'KXNCAAMBTOTAL','yes_ask':.70,'no_ask':.35},
 {'event':'SYNTH_C','ticker':'SYNTH_C1','series':'KXNCAAMBTOTAL','yes_ask':.60,'no_ask':.45},
]
AFTER = dt.datetime(2026, 12, 3, 12, 0, tzinfo=dt.timezone.utc)
BEFORE = dt.datetime(2026, 12, 1, 12, 0, tzinfo=dt.timezone.utc)

class Response:
 def __init__(self, raw): self.raw = raw
 def __enter__(self): return self
 def __exit__(self, *_): return False
 def read(self, n): return self.raw[:n]

def check(name, clock, cert, results):
 d = RUN / name
 d.mkdir(exist_ok=False)
 cohort = d / 'frozen_cohort_2026-12-01.json'
 cohort.write_text(json.dumps({'rows': rows}))
 if cert:
  h = hashlib.sha256(cohort.read_bytes()).hexdigest() if cert == 'valid' else 'wrong'
  (d/'settlement_rule_review.json').write_text(json.dumps({'cohort_sha256':h, **{k:True for k in ('identity_checked','thresholds_checked','official_terms_checked','void_and_corrections_checked')}}))
 calls=[]; decoded=[]
 oldloads = json.loads
 def decode(data, *args, **kw):
  obj=oldloads(data,*args,**kw)
  if isinstance(obj,dict) and 'markets' in obj: decoded.extend((x['ticker'],x['status'],x.get('result')) for x in obj['markets'])
  return obj
 def fake(req, timeout):
  event = __import__('urllib.parse',fromlist=['urlparse']).parse_qs(__import__('urllib.parse',fromlist=['urlparse']).urlparse(req.full_url).query)['event_ticker'][0]
  if event not in results: raise AssertionError('Unexpected synthetic request: '+event)
  calls.append(event)
  status, result = results[event]
  return Response(json.dumps({'markets':[{'ticker':event+'1','status':status,'result':result}]}).encode())
 out=io.StringIO(); error=None
 with patch.object(g,'P',d), patch.object(g,'now',lambda:clock), patch.object(g.time,'sleep',lambda _:None), patch.object(g.urllib.request,'urlopen',fake), patch.object(g.json,'loads',decode), contextlib.redirect_stdout(out):
  try: g.main()
  except SystemExit as e: error=str(e)
 outputs=list(d.glob('settlement_*.json.gz'))
 # Guard tests make no network call; a synthetic output only exists after all are terminal.
 if name in ('early','missing_cert','wrong_hash'): assert not calls and not outputs and error
 if name=='mixed':
  assert calls==['SYNTH_A','SYNTH_B','SYNTH_C'] and ('SYNTH_A1','settled','yes') in decoded and not outputs and error
 if name=='terminal':
  assert not error and len(outputs)==1
  with gzip.open(outputs[0],'rt') as f: payload=oldloads(f.read())['result']
  s=payload['families']['KXNCAAMBSPREAD']; t=payload['families']['KXNCAAMBTOTAL']
  assert (s['n_binary'],s['n_nonbinary'],t['n_binary'],t['n_nonbinary'])==(1,0,1,1)
  fee=lambda p:.07*p*(1-p)
  for rec, side, p, hit in ((s,'yes',.4,1),(s,'no',.65,0),(t,'yes',.7,0),(t,'no',.35,1)):
   assert abs(rec[side+'_roi']-(hit-p-fee(p))/(p+fee(p))) < 1e-12
   p+=.01
   assert abs(rec[side+'_roi_plus_1c']-(hit-p-fee(p))/(p+fee(p))) < 1e-12
 return {'case':name,'request_count':len(calls),'decoded_synthetic_results':len(decoded),'wrote_output':bool(outputs),'exit':error}

cases=[]
cases.append(check('early',BEFORE,None,{}))
cases.append(check('missing_cert',AFTER,None,{}))
cases.append(check('wrong_hash',AFTER,'wrong',{}))
cases.append(check('mixed',AFTER,'valid',{'SYNTH_A':('settled','yes'),'SYNTH_B':('open',''),'SYNTH_C':('settled','no')}))
cases.append(check('terminal',AFTER,'valid',{'SYNTH_A':('settled','yes'),'SYNTH_B':('settled','no'),'SYNTH_C':('settled','void')}))
counts={}
for rd in (137,138):
 path=HERE.parent/f'round_{rd}'/'frozen_cohort_2026-12-01.json'
 cohort=json.loads(path.read_text())
 for row in cohort['rows']:
  for side in ('yes','no'):
   k=f"r{rd}|{row['series']}|{side}"
   item=counts.setdefault(k,{'n':0,'stressed_over_99c':0})
   item['n']+=1
   # Integer cents avoid binary floating-point tie errors.
   price=round(row[side+'_ask']*100)
   assert abs(price/100-row[side+'_ask']) < 1e-8
   item['stressed_over_99c']+=int(price+1>99)
print(json.dumps({'cases':cases,'quote_only_ceiling_counts':counts},indent=2,sort_keys=True))
