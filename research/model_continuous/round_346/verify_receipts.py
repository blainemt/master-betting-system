#!/usr/bin/env python3
"""Independent direct reconciliation of saved prior and public settlement receipts."""
import csv
import datetime as dt
import hashlib
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
source = OUT / 'recovered_market_verification.json.gz'
freeze = ROOT / 'research/model_continuous/freeze_2026-12-01/freeze.csv'
prior_path = ROOT / 'research/codex_manager/cbb_identity_regrade/score.json'
with gzip.open(source, 'rt') as f:
    x = json.load(f)
prior = json.loads(prior_path.read_text())
with freeze.open(newline='') as f:
    frozen = {r['game_id']: r for r in csv.DictReader(f)}
prior_rows = {r['game_id']:r for r in prior['recovered'] if 'ask' in r}
assert {r['game_id'] for r in x['receipts']} == set(prior_rows)
parse = lambda x: dt.datetime.fromisoformat(x.replace('Z', '+00:00'))
cutoff = parse('2026-12-01T21:35:49.684657+00:00')
commit = parse('2026-12-01T21:37:19+00:00')
verified, unresolved = [], []
for item in x['receipts']:
    gid=item['game_id']; f=frozen[gid]; prior_row=prior_rows[gid]
    assert item['frozen_row']==f and item['prior']==prior_row
    assert item['ticker']==f['ticker']==prior_row['ticker']
    if item['reason'] != 'priced':
        unresolved.append({'game_id':gid,'reason':item['reason']}); continue
    market=item['market']; summary=item['summary']; score=item['score']
    comp=summary['header']['competitions'][0]
    participants={c['homeAway']:c for c in comp['competitors']}
    starters=[p for p in summary['plays'] if p.get('text')=='Start game' and p.get('period',{}).get('number')==1 and p.get('clock',{}).get('displayValue')=='20:00' and p.get('wallclock')]
    assert len(starters)==1 and parse(starters[0]['wallclock'])>commit
    assert parse(f['tip_pt'])==parse(comp['date'])
    assert parse(f['model_observed_at'])<=cutoff and parse(f['ask_observed_at'])<=cutoff
    assert comp['status']['type']['name']=='STATUS_FINAL' and comp['status']['type']['completed']
    hs=int(participants['home']['score']); av=int(participants['away']['score']); assert hs != av
    y=int(hs>av)
    assert market['ticker']==f['ticker'] and market['status'] in ('finalized','settled') and market['result'] in ('yes','no')
    assert parse(market['settlement_ts'])>parse(starters[0]['wallclock'])
    assert y==int(market['result']=='yes')==prior_row['y']==score['y']
    assert hs==score['home_score']==prior_row['home_score'] and av==score['away_score']==prior_row['away_score']
    assert float(f['model_p'])==score['model_p']==prior_row['model_p']
    assert float(f['ask'])==score['ask']==prior_row['ask']
    assert item['prior_matches'] is True
    verified.append(gid)
assert len(verified)+len(unresolved)==len(prior_rows)
baseline_path = ROOT/'research/model_continuous/freeze_cumulative/score.json'
assert hashlib.sha256(baseline_path.read_bytes()).hexdigest() == prior['sources']['baseline_sha256']
baseline = json.loads(baseline_path.read_text())['priced_rows']
previous = json.loads((ROOT/'research/codex_manager/cbb_market_identity/score_market_identity.json').read_text())['new_rows']
all_ids = [r['game_id'] for r in baseline + previous] + verified
assert len(all_ids) == len(set(all_ids))
result={'receipt_sha256':hashlib.sha256(source.read_bytes()).hexdigest(), 'count':len(prior_rows), 'directly_reconciled':len(verified), 'unresolved':unresolved,
        'prior_baseline_verified':len(baseline), 'prior_corrected_verified':len(previous), 'distinct_verified_union':len(all_ids),
        'scope':'Direct score, contract ID, timing and terminal outcome consistency only; team and contract text identity follows the separate existing grader.'}
(OUT/'independent_verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
