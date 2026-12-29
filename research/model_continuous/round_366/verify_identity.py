#!/usr/bin/env python3
"""Independently reconcile saved selection, inputs and decisions without network access."""
import collections, csv, datetime as dt, hashlib, importlib.util, json
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[2]
x=json.loads((here/'identity_validation.json').read_text())
freeze=root/'research/model_continuous/freeze_2026-12-02/freeze.csv'
prior=root/'research/model_continuous/round_353/identity_results.json'
guard=root/'research/model_continuous/round_365/identity_guard.py'
for key,path in [('freeze_sha256',freeze),('prior_sha256',prior),('guard_sha256',guard)]:
    assert x[key] == hashlib.sha256(path.read_bytes()).hexdigest(),key
spec=importlib.util.spec_from_file_location('candidate',guard)
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
excluded={r['row']['game_id'] for r in json.loads(prior.read_text())['cases']}
selected_at=dt.datetime.fromisoformat(x['selected_at_utc'])
with freeze.open(newline='') as f:
    rows=[r for r in csv.DictReader(f) if r['status']=='INCLUDED' and r['ask'] and r['game_id'] not in excluded and dt.datetime.fromisoformat(r['tip_pt'])>selected_at]
rows.sort(key=lambda r:(dt.datetime.fromisoformat(r['tip_pt']),r['game_id']))
assert x['eligible_count']==len(rows) and x['selected_count']==len(x['cases'])==10
assert [r['row']['game_id'] for r in x['cases']]==[r['game_id'] for r in rows[:10]]
counts=collections.Counter()
for z, full in zip(x['cases'],rows):
    row=z['row']; assert row=={k:full[k] for k in ('game_id','home','away','ticker','tip_pt')}
    if 'error' in z: counts['unresolved']+=1; continue
    h,a=z['teams']['home'],z['teams']['away'];market=z['market']
    summary={'header':{'id':z['espn_event_id'],'competitions':[{'competitors':[{'homeAway':'home','team':h},{'homeAway':'away','team':a}]}]}}
    assert c.g.identity_reason(row,summary)==z['team_reason']
    assert c.identity_reason(row,h,a,market)==z['guard_reason']
    assert z['opposite_ticker']!=row['ticker']
    assert z['opposite_ticker']==row['ticker'].rsplit('-',1)[0]+'-'+c.g.normalize(a['abbreviation']).upper()
    assert c.identity_reason(row,h,a,dict(market,ticker=z['opposite_ticker']))==z['opposite_reason']
    assert z['later_tip']==(dt.datetime.fromisoformat(row['tip_pt'])+dt.timedelta(days=1)).isoformat()
    assert c.identity_reason(dict(row,tip_pt=z['later_tip']),h,a,market)==z['later_reason']
    counts['team_pass' if z['team_reason'] is None else 'team_reject']+=1
    counts['guard_pass' if z['guard_reason'] is None else 'guard_reject']+=1
    counts['ticker_mutation_rejected' if z['opposite_reason'] is not None else 'ticker_mutation_accepted']+=1
    counts['date_mutation_rejected' if z['later_reason'] is not None else 'date_mutation_accepted']+=1
    counts['guard_reason:'+str(z['guard_reason'])]+=1
print(json.dumps(counts,indent=2))
