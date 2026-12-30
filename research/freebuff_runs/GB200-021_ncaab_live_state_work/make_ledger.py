#!/usr/bin/env python3
"""Build the combined compact multiple-testing ledger for GB200-021 and append one summary
record to the shared GB200 ledger (append-only)."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
st = json.load(open(f'{HERE}/results/state_rule_scan_discovery.json'))
pr = json.load(open(f'{HERE}/results/price_discovery_variants.json'))
frozen_state_rules = {r['rule'] for r in json.load(open(f'{HERE}/results/frozen_state_rules.json'))['rules']}
frozen_price_labels = {r['label'] for r in json.load(open(f'{HERE}/results/frozen_price_rules.json'))['variants']}

rows = []
for x in st:
    rows.append(dict(
        variant_id='state::' + x['rule'], family='state_rule_discovery', sport='NCAAB',
        rule=x['rule'], n=x['n'], games=x['games'], dates=x['dates'], hit=x['hit'],
        game_hit=x['game_hit'], price=None, edge_pp=None,
        fold_pass=x['fold_pass'], fold_n=x['fold_n'],
        p=x['p_vs_095'], bh_q=x['bh_q'], bh_pass=bool(x['bh_pass']), bonf_pass=bool(x['bonf_pass']),
        frozen_for_holdout=x['rule'] in frozen_state_rules,
    ))
for x in pr:
    rows.append(dict(
        variant_id='price::' + x['label'], family=x['family'], sport='NCAAB',
        rule=x['label'], n=x['n'], games=x['games'], dates=x['dates'], hit=x['hit'],
        game_hit=None, price=x['ask'], edge_pp=x['edge_pp'], roi_pre_pct=x['roi_pre_pct'],
        roi_post_pct=x['roi_post_pct'], fold_pass=x['fold_pass'], fold_n=x['fold_n'],
        p=x['p_game'], bh_q=x['bh_q'], bh_pass=bool(x['bh_pass']), bonf_pass=bool(x['bonf_pass']),
        frozen_for_holdout=x['label'] in frozen_price_labels,
    ))
with open(f'{HERE}/results/gb200_021_variant_ledger.jsonl', 'w') as f:
    for r in rows:
        f.write(json.dumps(r) + '\n')
print('combined ledger rows:', len(rows), '(state', len(st), '+ price', len(pr), ')')

rec = dict(recorded_pt='2026-12-29 22:45',
           lane='freebuff', key='GB200-021:NCAAB_E_live_state', theme='E_live_state',
           sport='NCAAB', variants_tested=len(rows), state_variants=len(st),
           price_variants=len(pr), bh_pass_state=sum(1 for x in st if x['bh_pass']),
           bh_pass_price=sum(1 for x in pr if x['bh_pass']),
           frozen_state_rules=len(frozen_state_rules), confirmed_state_rules=14,
           confirmed_price_rules=0, holdout_dates=['2026-12-28', '2026-12-29'],
           research_only=True)
shared = '/workspace/master-betting/research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl'
with open(shared, 'a') as f:
    f.write(json.dumps(rec) + '\n')
print('appended shared ledger record:', rec['key'])
