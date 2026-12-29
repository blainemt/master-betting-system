#!/usr/bin/env python3
"""Read-only audit of the pregame receipt, not authentication or fill proof."""
import base64, datetime as dt, gzip, hashlib, json, subprocess
from pathlib import Path
import observe
R=Path(__file__).resolve().parent
x=json.load(gzip.open(R/'capture_baseline.json.gz','rt'))
assert x['phase']=='baseline' and x['status']=='raw_capture' and len(x['reads'])==16
stamp=dt.datetime.fromisoformat(subprocess.check_output(['git','show','-s','--format=%cI',observe.REG],text=True).strip())
assert stamp < dt.datetime.fromisoformat(x['started_utc']) < observe.FIRST
seen=set(); books={}; markets={}; times=[]
for a in x['reads']:
    key=(a['ticker'],a['endpoint']); assert key not in seen; seen.add(key)
    assert a['http_status']==200
    raw=base64.b64decode(a['body_base64'],validate=True); assert hashlib.sha256(raw).hexdigest()==a['sha256']
    j=json.loads(raw); times.extend(dt.datetime.fromisoformat(a[k]) for k in ('start','end'))
    if a['endpoint']=='/orderbook': books[a['ticker']]=j['orderbook_fp']
    else: markets[a['ticker']]=j['market']
assert seen=={(t,s) for t in [observe.COMBO]+observe.LEGS for s in ('market','/orderbook')}
assert max(times)<observe.FIRST
assert abs((max(times)-min(times)).total_seconds()-x['whole_set_skew_seconds'])<1e-6
assert [(z['market_ticker'],z['side']) for z in markets[observe.COMBO]['mve_selected_legs']]==[(t,'no' if t.startswith('KXNBASPREAD') else 'yes') for t in observe.LEGS]
c=books[observe.COMBO]; assert c['yes_dollars']==[] and c['no_dollars']==[]
print(json.dumps({'hashes_verified':len(seen),'requests':len(seen),'prereg_before_capture':True,'all_before_nominal_first_tip':True,'whole_set_skew_seconds':x['whole_set_skew_seconds'],'combo_yes_levels':len(c['yes_dollars']),'combo_no_levels':len(c['no_dollars']),'constituent_books_with_both_sides':sum(bool(books[t]['yes_dollars']) and bool(books[t]['no_dollars']) for t in observe.LEGS)},sort_keys=True))
