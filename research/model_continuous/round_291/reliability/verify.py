#!/usr/bin/env python3
"""Independent audit of prior scored cohort files, T0 timing and bucket arithmetic."""
import datetime as dt, hashlib, json, math
from collections import defaultdict,Counter
from pathlib import Path
from zoneinfo import ZoneInfo
base=Path('research/model_continuous'); out=base/'round_291/reliability'
ref=json.loads((out/'results.json').read_text()); groups=defaultdict(list); seen={}; date_count=Counter(); mismatches=[]
t0=dt.datetime.fromisoformat('2026-11-29T08:25:44+00:00')
def parse(x): return dt.datetime.fromisoformat(x.replace('Z','+00:00'))
def bucket(p):
    for bound,name in ((.5,'<50'),(.6,'50-60'),(.7,'60-70'),(.8,'70-80'),(.9,'80-90'),(.95,'90-95')):
        if p<bound:return name
    return '95+'
for path, sha in ref['inputs_sha256'].items():
    f=Path(path); assert hashlib.sha256(f.read_bytes()).hexdigest()==sha
    for r in json.loads(f.read_text())['cohort']:
        key=(r['ticker'],r['side'].lower()); assert key not in seen
        start=parse(r.get('start_utc') or r.get('scheduled_start'))
        assert start>t0 and t0<=parse(r['model_p_observed_at'])<start and t0<=parse(r['ask_observed_at'])<start
        assert parse(r.get('settlement_ts') or r.get('settlement_utc'))>t0
        p=float(r['model_p']); a=float(r['ask']); y=int(r['result']); assert 0<=p<=1 and 0<=a<=1 and y in (0,1)
        if r.get('market_result') in ('yes','no') and int(r['market_result']==key[1])!=y: mismatches.append(key)
        sport=next((s for s in ('NBA','NFL','NHL') if s in key[0]),'OTHER')
        game=r.get('event_id') or r.get('game'); assert game
        date_count[start.astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()]+=1
        row=(p,a,y,game); seen[key]=row
        groups['ALL'].append(row);groups[sport].append(row)
        groups[f'ALL / {bucket(p)}'].append(row);groups[f'{sport} / {bucket(p)}'].append(row)
assert not mismatches
assert len(seen)==ref['n'] and sum(x[2] for x in seen.values())==ref['hits']
for k,v in ref['buckets'].items():
    data=groups[k]; n=len(data)
    assert n==v['n'] and sum(t[2] for t in data)==v['hits'] and len({t[3] for t in data})==v['games']
    assert abs(sum(t[0] for t in data)/n-v['mean_p'])<1e-12 and abs(sum(t[1] for t in data)/n-v['mean_ask'])<1e-12

def scores(rs):
    n=len(rs)
    b=lambda x,y:(x-y)**2
    def ll(x,y):
        x=max(.001,min(.999,x));return -y*math.log(x)-(1-y)*math.log(1-x)
    return {'n':n,'games':len({r[3] for r in rs}),'hits':sum(r[2] for r in rs),'model_minus_ask_brier':sum(b(p,y)-b(a,y) for p,a,y,g in rs)/n,'model_minus_ask_logloss':sum(ll(p,y)-ll(a,y) for p,a,y,g in rs)/n}
result={'checked_rows':len(seen),'game_dates_pacific':dict(date_count),'settlement_side_conflicts':len(mismatches),'inputs_verified':len(ref['inputs_sha256']),'independently_verified_groups':len(ref['buckets']),'scores':{k:scores(groups[k]) for k in ('ALL','NBA','NFL','NHL')}}
(out/'verification.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result,indent=2))
