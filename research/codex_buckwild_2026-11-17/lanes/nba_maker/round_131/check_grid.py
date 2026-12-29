#!/usr/bin/env python3
"""Independent integer-grid arithmetic checks; all books are synthetic."""
import json
from pathlib import Path
from replay import Quote, Decision, replay

count=0
failures=[]
for y in range(100):
 for n in range(100-y):
  quote=Quote('grid',1000,1,y,n,1,1)
  for side in ('yes','no'):
   bid,ask=(y,100-n) if side=='yes' else (n,100-y)
   for rule in ('mid','mid-1c','mid-2c','bid+1c'):
    for stress in (0,1):
     d=Decision('grid',side,1000,1300,rule)
     got=replay(d,[quote],stress)
     p=(bid+ask)//2 + {'mid':0,'mid-1c':-1,'mid-2c':-2,'bid+1c':0}[rule]+stress
     if rule=='bid+1c': p=bid+1+stress
     if not 1<=p<=99: expected=('ineligible','price_out_of_range')
     elif rule=='bid+1c' and p*2>bid+ask: expected=('ineligible','bid_plus_one_above_mid')
     elif p>=ask: expected=('ineligible','marketable')
     else: expected=('censored','missing_expiry_observation')
     count+=1
     if (got['status'],got['reason'])!=expected or got.get('price_cents')!=p:
      if len(failures)<5: failures.append({'yes':y,'no':n,'side':side,'rule':rule,'stress':stress,'expected':expected,'got':got})
# Verify the evidence-bound payload directly; no observed crossing is a fill.
cross=replay(Decision('grid','yes',1000,1300,'mid'),[Quote('grid',1000,1,40,50,1,1),Quote('grid',1100,2,40,56,1,1)])
if (cross.get('fill_lower'),cross.get('fill_upper'),cross.get('time_to_cross'))!=(0,1,100):
 failures.append({'cross_payload':cross})
out={'synthetic_only':True,'grid_cases':count,'failure_examples':failures,'payload_check':True,'passed':not failures}
Path(__file__).with_name('grid_results.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
raise SystemExit(bool(failures))
