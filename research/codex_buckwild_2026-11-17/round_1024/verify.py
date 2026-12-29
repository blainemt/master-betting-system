#!/usr/bin/env python3
"""Reconcile R247 from immutable git objects; never reads live or mixed data."""
import base64, datetime as dt, gzip, hashlib, json, subprocess
from decimal import Decimal as D, ROUND_CEILING
from pathlib import Path
base='research/codex_buckwild_2026-11-17/'
def get(commit,path): return subprocess.check_output(['git','show',f'{commit}:{base}{path}'])
def stamp(commit): return dt.datetime.fromisoformat(subprocess.check_output(['git','show','-s','--format=%aI',commit],text=True).strip())
def ts(value): return dt.datetime.fromisoformat(value.replace('Z','+00:00'))
def decode(receipt):
    b=base64.b64decode(receipt['body_b64']); assert hashlib.sha256(b).hexdigest()==receipt['sha256']; return json.loads(b)
reg=get('7fe6564f5','round_247/PREREG.md')
summary_bytes=get('e80af8240','round_247/freeze_summary.json')
freeze_bytes=get('e80af8240','round_247/freeze_receipt.json.gz')
s=json.loads(summary_bytes); frozen=json.loads(gzip.decompress(freeze_bytes)); assert s==frozen['summary']
reference=json.loads(get('HEAD','round_1001/score.json'))
custody=json.loads(get('HEAD','round_1001/custody.json'))
for name,b in [('prereg',reg),('summary',summary_bytes),('receipt',freeze_bytes)]: assert hashlib.sha256(b).hexdigest()==custody[name+'_sha256']
replies=json.loads(gzip.decompress(get('HEAD','round_1001/settlements.json.gz')))
rows=[r for r in s['games'] if r['reason']=='book_observed_rules_and_forecast_unverified']
assert len(s['games'])==14 and len(rows)==len(replies)==12 and len({r['game_id'] for r in rows})==12
assert all(r['reason']=='missing_or_ambiguous_event_or_late_inventory' for r in s['games'] if r not in rows)
books={}; events={}
for receipt in frozen['reads']:
    data=decode(receipt); assert receipt['http_status']==200
    if '/orderbook?' in receipt['url']: books[receipt['url'].split('/markets/')[1].split('/orderbook')[0]]=(receipt,data)
    elif '/events?' in receipt['url']:
        for event in data['events']: events[event['event_ticker']]=event
assert len(books)==12
fee=lambda p:(D('100')*D('.07')*p*(1-p)).to_integral_value(rounding=ROUND_CEILING)/100
result={side:{'wins':0,'cost':D(0),'stress_cost':D(0),'sum_ask':D(0)} for side in ('over','under')}
for row,receipt in zip(rows,replies):
    ticker=row['ticker']; rec, book=books[ticker]; assert ticker.startswith('KXNHLTOTAL-26NOV25')
    assert stamp('7fe6564f5')<=ts(rec['start'])<=ts(rec['end'])<ts(row['start']) and stamp('e80af8240')<ts(row['start'])
    assert rec['sha256']==row['book_sha256'] and rec['end']==row['book_received_utc']
    yes=max((D(p),D(n)) for p,n in book['orderbook_fp']['yes_dollars']); no=max((D(p),D(n)) for p,n in book['orderbook_fp']['no_dollars'])
    assert yes[0]+no[0]<1 and min(yes[1],no[1])>=1
    assert D(1)-no[0]==D(row['over_ask']) and no[1]==D(row['over_depth'])
    assert D(1)-yes[0]==D(row['under_ask']) and yes[1]==D(row['under_depth'])
    market=decode(receipt)['market']; assert receipt['status']==200 and receipt['ticker']==market['ticker']==ticker
    assert market['status']=='finalized' and market['result'] in ('yes','no') and ts(market['settlement_ts'])>ts(row['start'])
    event=events[ticker.rsplit('-',1)[0]]
    candidates=[]; selected=None
    for x in event['markets']:
        try:
            def q(side): return D(str(x['yes_'+side+'_dollars'])) if x.get('yes_'+side+'_dollars') is not None else D(str(x['yes_'+side]))/100
            bid,ask=q('bid'),q('ask'); t=x['ticker']
            if t.startswith(event['event_ticker']+'-') and x.get('event_ticker',event['event_ticker'])==event['event_ticker'] and x.get('status') in ('open','active') and 0<bid<=ask<1:
                candidates.append((abs((bid+ask)/2-D('.5')),t))
                if t==ticker: selected=x
        except (KeyError,TypeError,ValueError,ArithmeticError): pass
    assert min(candidates)[1]==ticker and selected is not None
    assert market['strike_type']==selected['strike_type']=='greater' and D(str(market['floor_strike']))==D(str(selected['floor_strike']))==D(str(row['strike'])) and D(str(row['strike']))%1==D('.5')
    assert market['rules_primary']==selected['rules_primary']==row['selected_rules_primary'] and market['rules_secondary']==selected['rules_secondary']
    assert all(x in market['rules_secondary'] for x in ('regulation and overtime','shootout result will be recorded as one goal','within 48 hours','fair price'))
    for side in ('over','under'):
        p=D(row[side+'_ask']); v=result[side]; v['sum_ask']+=p; v['cost']+=p+fee(p); v['stress_cost']+=p+D('.01')+fee(p+D('.01')); v['wins']+=int((market['result']=='yes')==(side=='over'))
out={}
for side,v in result.items():
    c=v['cost']; sc=v['stress_cost']; w=D(v['wins']); o=reference['results'][side]
    values={'wins':int(w),'losses':12-int(w),'mean_ask':float(v['sum_ask']/12),'hit_rate':float(w/12),'hit_minus_ask':float(w/12-v['sum_ask']/12),'cost':float(c),'profit':float(w-c),'roi':float((w-c)/c),'stress_cost':float(sc),'stress_profit':float(w-sc),'stress_roi':float((w-sc)/sc)}
    assert all(abs(o[k]-value)<1e-12 for k,value in values.items()), side
    out[side]=values
report={'games':12,'scheduled':14,'unmatched':2,'newly_scored_games':0,'source':'original git objects and retained R1001 settlement bytes','all_response_hashes_match':True,'reference_arithmetic_matches':True,'results':out}
Path(__file__).with_name('verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
