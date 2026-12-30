#!/usr/bin/env python3
"""Write frozen_rules.json from discovery ledger only (no holdout data read)."""
import json, os, pandas as pd
OUT = os.path.dirname(os.path.abspath(__file__))
d = pd.read_csv(f'{OUT}/discovery_variant_ledger.csv')
p = pd.read_csv(f'{OUT}/pbp_support_ledger.csv')
rules = [
    ('R1_P3_m3_all',     'P3|margin>=3|t[0,1200]', 'P3 lead>=3 any time'),
    ('R2_P3_m2_t300',    'P3|margin>=2|t[0,300]',  'P3 lead>=2, <=5:00 left'),
    ('R3_P3_m2_t600',    'P3|margin>=2|t[0,600]',  'P3 lead>=2, <=10:00 left'),
    ('R4_P3_m1_t60',     'P3|margin>=1|t[0,60]',   'P3 lead>=1, <=1:00 left'),
    ('R5_P3_m1_t120',    'P3|margin>=1|t[0,120]',  'P3 lead>=1, <=2:00 left'),
    ('R6_P3_m4_all',     'P3|margin>=4|t[0,1200]', 'P3 lead>=4 any time'),
    ('R7_P3_m3eq_all',   'P3|margin==3|t[0,1200]', 'P3 lead exactly 3 any time'),
    ('R8_P3_m2_all',     'P3|margin>=2|t[0,1200]', 'P3 lead>=2 any time'),
    ('R9_P2_m4_all',     'P2|margin>=4|t[1200,2400]', 'P2 lead>=4 any time'),
    ('R10_P2_m3_all',    'P2|margin>=3|t[1200,2400]', 'P2 lead>=3 any time'),
]
out = {'selected_on': 'discovery only (live_states_preholdout.jsonl, ET date 2026-12-09..2026-12-27)',
       'selection_note': 'Rules span discovery hit>=97% states; R1-R4,R6,R7 fold-stable; R5/R8/R10 include fold-failing or PBP-contradicted cells to test honestly; R9 small discovery n but PBP 99.0%.',
       'rules': []}
for rid, name, label in rules:
    row = d[d['name'] == name].iloc[0].to_dict()
    prow = p[p['name'] == name]
    pbp = prow.iloc[0].to_dict() if len(prow) else {}
    out['rules'].append({
        'id': rid, 'variant_name': name, 'label': label,
        'period_label': row['period_label'], 'margin_op': row['margin_op'],
        'margin_val': int(row['margin_val']), 'tlo': int(row['tlo']), 'thi': int(row['thi']),
        'discovery': {'n_snap': int(row['n_snap']), 'n_games': int(row['n_games']), 'hit': float(row['hit']),
                      'hit_by2': float(row['hit_by2']) if pd.notna(row['hit_by2']) else None,
                      'price_proxy': float(row['price_proxy']) if pd.notna(row['price_proxy']) else None,
                      'price_proxy_n': int(row['price_proxy_n']) if pd.notna(row['price_proxy_n']) else 0,
                      'fold_stable': bool(row['fold_stable']), 'fold_stats': json.loads(row['fold_stats']),
                      'p_cons': float(row['p_cons']) if pd.notna(row['p_cons']) else None,
                      'q_bh': float(row['q_bh']) if pd.notna(row['q_bh']) else None,
                      'bh_pass': bool(row['bh_pass']), 'fold_bh': bool(row['bh_pass']), 'bonf_pass': bool(row['bonf_pass'])},
        'pbp_support': {'n_snap': int(pbp.get('n_snap', 0) or 0), 'n_games': int(pbp.get('n_games', 0) or 0),
                        'hit': float(pbp.get('hit', 0) or 0),
                        'season_stats': json.loads(pbp['season_stats']) if pbp.get('season_stats') else {}},
    })
policy_names = ['R1_P3_m3_all','R2_P3_m2_t300','R3_P3_m2_t600','R4_P3_m1_t60','R6_P3_m4_all','R7_P3_m3eq_all']
out['combined_policy'] = {'id': 'POLICY_foldstable97', 'rule_ids': policy_names,
                          'note': 'union of discovery fold-stable hit>=97% frozen rules'}
with open(f'{OUT}/frozen_rules.json', 'w') as f:
    json.dump(out, f, indent=2)
print('froze', len(out['rules']), 'rules + 1 combined policy')
