"""Check replay baseline against the earlier independent R75 record and reconciliation totals."""
import json, math
from pathlib import Path
p=Path(__file__).resolve().parent
now=json.loads((p/'results.json').read_text())
old=json.loads((p.parent/'round_75/results.json').read_text())
checks=[]
for r in now['rows']:
 o=next(z for z in old['rows'] if z['year']==r['year'] and z['threshold']==r['threshold'])
 for key in ('n','games','hit_rate','baseline_mean','baseline_ll','baseline_brier'):
  oldkey=key.replace('baseline_', 'challenger_')
  if not math.isclose(r[key],o[oldkey],rel_tol=1e-12,abs_tol=1e-12): raise ValueError((r['year'],r['threshold'],key,r[key],o[oldkey]))
 checks.append(f"{r['year']}/{r['threshold']}/{r['direction']}: baseline matches R75")
f=json.loads((p/'reconciliation.json').read_text())
for g in f['groups']:
 assert 0<=g['wins']<=g['matched']<=g['entries']
 assert g['entries']==g['matched']+sum(g['excluded'].values())
checks.append('each forward group matched plus excluded equals its entries; wins do not exceed matched')
(p/'verification.json').write_text(json.dumps({'checks':checks,'limitations':'Does not independently verify data sources, the recent-history challenger, clustering or public market receipts.'},indent=2)+'\n')
print('\n'.join(checks))
