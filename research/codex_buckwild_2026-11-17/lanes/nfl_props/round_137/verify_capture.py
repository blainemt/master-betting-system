#!/usr/bin/env python3
"""Independently check archived receipt and same-player rule text; no network."""
import base64,collections,datetime as dt,gzip,hashlib,json,math,re
from pathlib import Path
H=Path(__file__).resolve().parent
raw=(H/'receipt_retry.json.gz').read_bytes(); summary=json.loads((H/'capture_retry_summary.json').read_text()); assert hashlib.sha256(raw).hexdigest()==summary['receipt_sha256']
receipt=json.loads(gzip.decompress(raw)); listing=receipt['reads'][-1]; body=base64.b64decode(listing['body_b64']); assert hashlib.sha256(body).hexdigest()==listing['sha256']; events=json.loads(body)['events'];markets={m['ticker']:m for e in events for m in e.get('markets',[])}
rows=[]
for x in summary['candidates']:
 a=markets[x['anchor']];t=markets[x['target']]
 normalize=lambda s:re.sub(r'\brecords \d+\+ receptions\b','records N+ receptions',s)
 checks={'same_primary_except_threshold':normalize(a.get('rules_primary',''))==normalize(t.get('rules_primary','')) and bool(a.get('rules_primary')),'same_secondary':a.get('rules_secondary')==t.get('rules_secondary') and bool(a.get('rules_secondary')),'listing_ended_before_kickoff':dt.datetime.fromisoformat(listing['end'])+dt.timedelta(minutes=10)<dt.datetime.fromisoformat(x['start']),'recompute_model':abs(x['yes_p']-1/(1+math.exp(-(math.log(x['mid']/(1-x['mid']))-.70))))<1e-12,'sized_both_sides':x['yes_size']>=1 and x['no_size']>=1}
 rows.append({'target':x['target'],'checks':checks,'qualified':all(checks.values())})
result={'verified_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'receipt_sha256':summary['receipt_sha256'],'candidates':len(rows),'qualified':sum(r['qualified'] for r in rows),'games':len({x['game'] for x,r in zip(summary['candidates'],rows) if r['qualified']}),'rows':rows,'limits':'Same response, not independently synchronized books; same rule text does not verify execution, current roster or final binary settlement. Scalar inactive settlements block grading.'}
with (H/'verification.json').open('x') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps({k:result[k] for k in ('candidates','qualified','games')}))
