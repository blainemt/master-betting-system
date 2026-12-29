#!/usr/bin/env python3
"""Inventory previously verified CBB winner rows plus this round; no rescoring."""
import gzip, hashlib, json
from pathlib import Path
R = Path(__file__).resolve().parents[3]
O = Path(__file__).resolve().parent
paths = {
    'baseline': R/'research/model_continuous/freeze_cumulative/score.json',
    'prior_regrade': R/'research/model_continuous/round_346/recovered_market_verification.json.gz',
    'identity_correction': R/'research/codex_manager/cbb_market_identity/score_market_identity.json',
    'round_372': O/'delta.json.gz',
}
def read(p):
    with (gzip.open(p, 'rt') if p.suffix == '.gz' else p.open()) as f:
        return json.load(f)
base, regrade, correction, new = (read(paths[k]) for k in paths)
cohorts = {
    'dec1_existing_baseline': base['priced_rows'],
    'dec1_outcome_exposed_regrade': [x['score'] for x in regrade['receipts'] if x.get('reason') == 'priced' and x.get('prior_matches') is True],
    'dec1_outcome_exposed_identity_correction': correction['new_rows'],
    'dec2_new_prospective': new['scores'],
}
assert [len(x) for x in cohorts.values()] == [31, 7, 2, 1]
all_rows = [r for rows in cohorts.values() for r in rows]
assert len({r['game_id'] for r in all_rows}) == len(all_rows)
included, excluded = [], []
for label, rows in cohorts.items():
    for row in rows:
        item = {'cohort': label, **row}
        (included if .05 < float(row['model_p']) < .95 else excluded).append(item)
assert len(included) == 37 and len(excluded) == 4
obj = {'description': 'Partial cumulative inventory, not a homogeneous held-out test. Prior identity regrades were outcome-exposed; earlier baseline used the prior grader. Raw saturation flags are not independently available. No cumulative statistical sensitivity is run.',
       'sources_sha256': {str(p.relative_to(R)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths.values()},
       'priced_included': included, 'priced_excluded_outside_open_05_95': excluded,
       'unpriced_baseline_count': len(base['unpriced_rows']),
       'known_unresolved_dec1_game': '401911213', 'notes': 'The unresolved prior game is omitted. The original baseline unpriced rows are not mixed with priced rows and are not newly scored here.'}
(O/'cumulative_inventory.json').write_text(json.dumps(obj, indent=2, allow_nan=False)+'\n')
print(json.dumps({'included':len(included), 'excluded':len(excluded), 'cohorts':{k:sum(x['cohort']==k for x in included) for k in cohorts}, 'unpriced_prior':len(base['unpriced_rows'])},indent=2))
