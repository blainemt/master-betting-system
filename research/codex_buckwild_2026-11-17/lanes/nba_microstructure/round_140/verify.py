#!/usr/bin/env python3
"""Independent saved-row arithmetic and receipt-hash checks; no settlement."""
import base64, decimal, gzip, hashlib, json, sys
from pathlib import Path
D=decimal.Decimal; H=Path(__file__).resolve().parent

def main():
 day=sys.argv[1]; capture=H/('capture_'+day+'.json.gz'); cohort=H/('cohort_'+day+'.json'); result=H/('verification_'+day+'.json')
 if result.exists(): raise SystemExit('refusing to overwrite verification')
 with gzip.open(capture,'rt') as f: data=json.load(f)
 doc=json.loads(cohort.read_text()); checks=0
 for rec in [data['schedule']]+data['first']+data['second']:
  b=base64.b64decode(rec['body_base64'],validate=True); assert hashlib.sha256(b).hexdigest()==rec['body_sha256']; checks+=1
 assert hashlib.sha256(capture.read_bytes()).hexdigest()==doc['summary']['capture_sha256']; checks+=1
 for row in doc['rows']:
  q1=row['first'];q2=row['second']; n=lambda a:D(str(a))
  diff=(n(q1['ask'])-n(q1['bid']))-(n(q2['ask'])-n(q2['bid']))
  sign=int(diff>0)-int(diff<0);assert sign==row['width_change_sign'];checks+=1
  mid=(n(q2['ask'])+n(q2['bid']))/2
  clip=lambda x:max(D('.01'),min(D('.99'),x))
  assert abs(n(row['p0_yes'])-clip(mid))<D('1e-9');checks+=1
  for label, offset in [('plus',D('.02')),('minus',D('-.02'))]:
   p=clip(mid+offset*sign); assert abs(n(row['p'+label+'_yes'])-p)<D('1e-9');checks+=1
   for side,prob,ask in [('YES',p,n(q2['ask'])),('NO',1-p,n(q2['no_ask']))]:
    fee=D('.07')*ask*(1-ask); selected=prob>ask+fee; key=label+'_'+side
    assert selected==(key in row['signals']);checks+=1
    if selected:
     expected=ask+D('.01'); expected=expected+D('.07')*expected*(1-expected) if expected<1 else None
     observed=row['signals'][key]['stress_cost']; assert (expected is None and observed is None) or abs(n(observed)-expected)<D('1e-9');checks+=1
 out={'checks_passed':checks,'verified':'response hashes and retained-row arithmetic only','not_verified':'universe completeness, source clocks, arrival, fills, source integrity, settlement rules, or inference'}
 result.write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
if __name__=='__main__':main()
