#!/usr/bin/env python3
import csv, datetime as dt, gzip, hashlib, json, math
from pathlib import Path
R = Path(__file__).resolve().parents[3]
D = Path(__file__).resolve().parent
freeze = R/'research/model_continuous/freeze_2026-12-01/freeze.csv'
base = R/'research/model_continuous/freeze_cumulative/score.json'
prior = R/'research/codex_manager/cbb_identity_regrade/score.json'
data = json.load(gzip.open(D/'delta.json.gz','rt'))
rows = {r['game_id']:r for r in csv.DictReader(freeze.open())}
old = json.loads(base.read_text())
recovered = {r['game_id']:r for r in json.loads(prior.read_text())['recovered']}
existing = old['priced_rows'] + old['unpriced_rows']
assert len({r['game_id'] for r in existing}) == len(existing)
assert hashlib.sha256(base.read_bytes()).hexdigest() == data['previous_cumulative_sha256']
assert not ({r['game_id'] for r in existing} & {r['game_id'] for r in data['delta']})
assert len({r['game_id'] for r in data['delta']}) == len(data['delta'])
def stamp(s): return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
cut = stamp('2026-12-01T21:35:49.684657+00:00')
commit = stamp('2026-12-01T21:37:19+00:00')
for d in data['delta']:
    r=rows[d['game_id']]; prev=recovered[d['game_id']]; rec=data['receipts'][d['game_id']]
    s=rec['summary']; c=s['header']['competitions'][0]
    h=next(x for x in c['competitors'] if x['homeAway']=='home')
    a=next(x for x in c['competitors'] if x['homeAway']=='away')
    assert s['header']['id']==d['game_id'] and r['status']=='INCLUDED'
    assert c['status']['type']['name']=='STATUS_FINAL' and c['status']['type']['completed']
    assert stamp(c['date'])==stamp(r['tip_pt']) and stamp(d['start_evidence'])>commit
    assert stamp(r['model_observed_at'])<=cut and float(r['model_p'])==d['model_p']
    assert int(h['score'])==d['home_score']==prev['home_score'] and int(a['score'])==d['away_score']==prev['away_score']
    assert d['y']==int(int(h['score'])>int(a['score']))==prev['y']
    assert d['model_p']==prev['model_p'] and d['ticker']==prev['ticker']
    if 'ask' in d:
        m=rec['market']; assert d['ask']==float(r['ask'])==prev['ask'] and stamp(r['ask_observed_at'])<=cut
        assert m['ticker']==d['ticker'] and m['status'] in ('settled','finalized')
        assert m['result']==d['market_result'] and int(m['result']=='yes')==d['y']
        assert stamp(m['settlement_ts'])>stamp(d['start_evidence'])
priced=[r for r in data['delta'] if 'ask' in r]
unpriced=[r for r in data['delta'] if 'ask' not in r]
assert len(priced)==5 and len(unpriced)==4 and len(existing)==42
assert len(recovered)==12
assert all(r['y']==1 for r in data['delta'])
def avg(x): return sum(x)/len(x)
# Independent direct calculations on the already-scored priced games.
mb=avg([(r['model_p']-r['y'])**2 for r in priced]); ab=avg([(r['ask']-r['y'])**2 for r in priced])
ml=avg([-math.log(r['model_p']) for r in priced]); al=avg([-math.log(r['ask']) for r in priced])
result={'delta_count':len(data['delta']), 'priced_previously_scored':len(priced),'unpriced_previously_scored':len(unpriced), 'previous_cumulative_count':len(existing), 'prior_recovered_count':len(recovered), 'delta_hits':sum(r['y'] for r in data['delta']), 'priced_brier_model':mb,'priced_brier_ask':ab,'priced_logloss_model':ml,'priced_logloss_ask':al,'cumulative_sha256':hashlib.sha256(base.read_bytes()).hexdigest(),'freeze_sha256':hashlib.sha256(freeze.read_bytes()).hexdigest(),'prior_sha256':hashlib.sha256(prior.read_bytes()).hexdigest(),'delta_sha256':hashlib.sha256((D/'delta.json.gz').read_bytes()).hexdigest()}
(D/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
