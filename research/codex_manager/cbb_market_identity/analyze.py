#!/usr/bin/env python3
"""Read-only public-API identity dry run and Dec 1 settlement regrade; write once."""
import csv, datetime, hashlib, importlib.util, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('grader', ROOT/'research/model_continuous/cbb_identity_grader.py')
g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
prior_path = ROOT/'research/codex_manager/cbb_identity_regrade/score.json'
base_path = ROOT/'research/model_continuous/freeze_cumulative/score.json'
prior = json.loads(prior_path.read_text())
assert hashlib.sha256(base_path.read_bytes()).hexdigest() == prior['sources']['baseline_sha256']
base = json.loads(base_path.read_text())['priced_rows']
recovered = [r for r in prior['recovered'] if 'ask' in r]
def rows(day):
    path = ROOT/f'research/model_continuous/freeze_2026-12-{day}/freeze.csv'
    with path.open(newline='') as f: return list(csv.DictReader(f))
def fetch(row):
    summary = g.get('https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event='+row['game_id'])
    market = g.get('https://api.elections.kalshi.com/trade-api/v2/markets/'+row['ticker'])['market']
    return summary, market

g.COMMIT_AT = '2026-12-01T21:37:19+00:00'
g.CUTOFF = '2026-12-01T21:35:49.684657+00:00'
g.GAME_DAY = '2026-12-01'
wanted = {'401929177', '401917553'}
frozen = [r for r in rows('01') if r['game_id'] in wanted]
assert len(frozen) == 2
receipts = {}; new = []
for row in frozen:
    summary, market = fetch(row)
    score, reason = g.grade(row, summary, market)
    receipts[row['game_id']] = {'frozen_row':row, 'summary':summary, 'market':market, 'reason':reason, 'score':score}
    if reason == 'priced': new.append(score)
combined = base + recovered + new
assert len({r['game_id'] for r in combined}) == len(combined)
names = {'Michigan St', 'Indiana St', 'Morehead St', 'Texas St', 'Mississippi St'}
dry = []
for row in rows('02'):
    if row['home'] not in names or not row['ask']: continue
    summary, market = fetch(row)
    teams = {c['homeAway']:c['team'] for c in summary['header']['competitions'][0]['competitors']}
    identity = g.identity_reason(row, summary)
    market_reason = g.market_identity_reason(row, teams['home'], teams['away'], market)
    dry.append({'row':row, 'espn_header_id':summary['header']['id'], 'espn_teams':{side:{k:team.get(k) for k in g.FIELDS} for side,team in teams.items()}, 'market':{k:market.get(k) for k in ('ticker','yes_sub_title','rules_primary','status')}, 'identity_reason':identity, 'market_identity_reason':market_reason})
assert len(dry) == 5 and {r['row']['home'] for r in dry} == names
result = {'checked_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(), 'sources_sha256':{'prior_score':hashlib.sha256(prior_path.read_bytes()).hexdigest(),'baseline':hashlib.sha256(base_path.read_bytes()).hexdigest(), **{f'freeze_dec_{d}':hashlib.sha256((ROOT/f'research/model_continuous/freeze_2026-12-{d}/freeze.csv').read_bytes()).hexdigest() for d in ('01','02')}}, 'method':'Combined baseline settlement-verified rows, previous ESPN-only recovered rows, and newly settlement-verified rows; game bootstrap seed 20261201, 2000 draws.', 'new_receipts':receipts, 'new_rows':new, 'combined_priced_rows':combined, 'metrics':{'baseline':g.metrics(base),'prior_recovered_espn_only':g.metrics(recovered),'new_settlement_verified':g.metrics(new),'combined':g.metrics(combined)}, 'dec2_identity_dry_run':dry}
with (OUT/'score_market_identity.json').open('x') as f: json.dump(result,f,indent=2,allow_nan=False); f.write('\n')
print(json.dumps({'metrics':result['metrics'], 'new_reasons':{k:v['reason'] for k,v in receipts.items()}, 'dry':[{k:v for k,v in x.items() if k not in ('row','espn_teams')} | {'home':x['row']['home']} for x in dry]},indent=2))
