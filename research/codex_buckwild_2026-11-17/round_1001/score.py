#!/usr/bin/env python3
"""Score the complete, frozen R247 first date only after all rule checks pass."""
import base64, datetime as dt, gzip, hashlib, json
from decimal import Decimal as D, ROUND_CEILING
from pathlib import Path

HERE=Path(__file__).resolve().parent
SRC=HERE.parent/'round_247'
summary=json.loads((SRC/'freeze_summary.json').read_text())
with gzip.open(SRC/'freeze_receipt.json.gz','rt') as f: frozen=json.load(f)
with gzip.open(HERE/'settlements.json.gz','rt') as f: replies=json.load(f)
rows=[r for r in summary['games'] if r['reason']=='book_observed_rules_and_forecast_unverified']
assert len(rows)==len(replies)==12 and len({r['ticker'] for r in replies})==12
events={}
for r in frozen['reads']:
    if '/events?' in r['url']:
        for e in json.loads(base64.b64decode(r['body_b64']))['events']: events[e['event_ticker']]=e

def quote(m, side):
    key='yes_'+side+'_dollars'
    return D(str(m[key])) if m.get(key) is not None else D(str(m['yes_'+side]))/100

for row,rep in zip(rows,replies):
    assert 'error' not in rep and rep['status']==200
    body=base64.b64decode(rep['body_b64']); assert hashlib.sha256(body).hexdigest()==rep['sha256']
    m=json.loads(body)['market']; ticker=row['ticker']; event=ticker.rsplit('-',1)[0]
    assert rep['ticker']==m['ticker']==ticker and m['status']=='finalized' and m['result'] in ('yes','no')
    assert dt.datetime.fromisoformat(m['settlement_ts'].replace('Z','+00:00')) > dt.datetime.fromisoformat(row['start'])
    candidates=[]; seen=set(); old=None
    for x in events[event]['markets']:
        try:
            t=x['ticker']; bid=quote(x,'bid'); ask=quote(x,'ask')
            if t in seen or not t.startswith(event+'-') or x.get('event_ticker',event)!=event or x.get('status') not in ('open','active') or not 0<bid<=ask<1: continue
            seen.add(t); candidates.append((abs((bid+ask)/2-D('.5')),t))
            if t==ticker: old=x
        except (KeyError,ValueError,TypeError,ArithmeticError): continue
    assert min(candidates)[1]==ticker and old is not None
    assert m['strike_type']==old['strike_type']=='greater'
    assert D(str(m['floor_strike']))==D(str(old['floor_strike']))==D(str(row['strike']))
    assert D(str(row['strike']))%1==D('.5')
    assert m['rules_primary']==old['rules_primary']==row['selected_rules_primary']
    assert m['rules_secondary']==old['rules_secondary']
    rules=m['rules_secondary']
    assert 'regulation and overtime' in rules and 'shootout result will be recorded as one goal' in rules
    assert 'within 48 hours' in rules and 'fair price' in rules

fee=lambda p:(D('100')*D('.07')*p*(1-p)).to_integral_value(rounding=ROUND_CEILING)/100
result={}
for side in ('over','under'):
    prices=[]; costs=[]; stress=[]; hits=[]
    for row,rep in zip(rows,replies):
        p=D(row[side+'_ask']); q=p+D('.01')
        result_yes=json.loads(base64.b64decode(rep['body_b64']))['market']['result']=='yes'
        prices.append(p); costs.append(p+fee(p)); stress.append(q+fee(q)); hits.append(int(result_yes==(side=='over')))
    n=len(rows); wins=sum(hits); cost=sum(costs); stressed=sum(stress); mean=sum(prices)/n
    result[side]={'n':n,'wins':wins,'losses':n-wins,'mean_ask':float(mean),'hit_rate':wins/n,
                  'hit_minus_ask':float(D(wins)/n-mean),'cost':float(cost),'profit':float(D(wins)-cost),
                  'roi':float((D(wins)-cost)/cost),'stress_cost':float(stressed),
                  'stress_profit':float(D(wins)-stressed),'stress_roi':float((D(wins)-stressed)/stressed)}
assert result['over']['wins']+result['under']['wins']==12
out={'status':'SCORED_DESCRIPTIVE_ONE_DATE','series':'KXNHLTOTAL','scheduled':14,'excluded':2,'games':12,'dates':1,
     'model_forecasts':'unavailable','fee':'one-contract ceil-to-cent proxy','verified_fills':False,'results':result,
     'full_study':'WAITING: at least 30 eligible games on at least 3 Thanksgiving Eve dates before inference'}
(HERE/'score.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
