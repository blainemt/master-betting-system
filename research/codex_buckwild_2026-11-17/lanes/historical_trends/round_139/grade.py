#!/usr/bin/env python3
"""After embargo: grade manually authenticated settlement receipts; never fetch or trade."""
import datetime as dt, json, math
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
from zoneinfo import ZoneInfo
P = Path(__file__).resolve().parent
if dt.datetime.now(dt.timezone.utc) < dt.datetime(2026,12,5,12,tzinfo=ZoneInfo('America/Los_Angeles')):
    raise SystemExit('Embargo: no grading before Dec 5 noon PT and full settlement.')
rows=json.loads((P/'capture_summary.json').read_text())['candidates']
data=json.loads((P/'settlements.json').read_text())
assert data.get('rules_authenticated') is True and data.get('all_contracts_settled') is True
assert data.get('rules_evidence_url') and data.get('settlement_evidence_url')
settlements=data['contracts']
assert len(rows)==len(settlements) and set(c['ticker'] for c in rows)==set(settlements)

def fee(p):
    x=Decimal(str(p));return float((Decimal('100')*Decimal('.07')*x*(1-x)).to_integral_value(rounding=ROUND_CEILING)/Decimal('100'))
def ll(y,p):return -y*math.log(p)-(1-y)*math.log(1-p)
def economy(side,stress):
    costs=[];profit=[];excluded=0
    for row in rows:
        raw=row['quote'][side+'_ask']; price=round(raw+stress, 2)
        if price>=1:excluded+=1;continue
        cost=price+fee(price);payout=settlements[row['ticker']][side+'_payout']
        costs.append(cost);profit.append(payout-cost)
    return {'n':len(costs),'excluded_stress':excluded,'cost':sum(costs),'net':sum(profit),'roi':sum(profit)/sum(costs) if costs else None}
for row in rows:
    s=settlements[row['ticker']]
    assert s['status'] in ('settled','void') and 0<=s['yes_payout']<=1 and 0<=s['no_payout']<=1
    assert s.get('settlement_evidence') and s.get('rules_evidence')
binary=[r for r in rows if settlements[r['ticker']]['status']=='settled' and (settlements[r['ticker']]['yes_payout'],settlements[r['ticker']]['no_payout']) in ((1,0),(0,1))]
metrics={}
for name,key in [('ask',None),('normalized','q'),('plus','forecast_plus'),('minus','forecast_minus')]:
    pairs=[(settlements[r['ticker']]['yes_payout'],r['quote']['yes_ask'] if key is None else r[key]) for r in binary]
    metrics[name]={'mean_forecast':sum(p for y,p in pairs)/len(pairs) if pairs else None,'log_loss':sum(ll(y,p) for y,p in pairs)/len(pairs) if pairs else None,'brier':sum((y-p)**2 for y,p in pairs)/len(pairs) if pairs else None}
out={'n_all':len(rows),'n_binary':len(binary),'n_nonbinary_or_void':len(rows)-len(binary),'binary_yes_rate':sum(settlements[r['ticker']]['yes_payout'] for r in binary)/len(binary) if binary else None,'metrics':metrics,'yes_ask':economy('yes',0),'no_ask':economy('no',0),'yes_stress':economy('yes',.01),'no_stress':economy('no',.01),'inference':'Single-date descriptive only; tests run 0, p/q/CI unavailable.'}
print(json.dumps(out,indent=2))
