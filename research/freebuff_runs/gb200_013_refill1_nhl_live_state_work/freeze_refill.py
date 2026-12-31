#!/usr/bin/env python3
"""Freeze refill rules selected ONLY from discovery ledger + historical PBP support.
No holdout data read here."""
import csv, json, os

OUT = os.path.dirname(os.path.abspath(__file__))
disc = {int(r['id']): r for r in csv.DictReader(open(f'{OUT}/refill_variant_ledger.csv'))}
pbp = {int(r['id']): r for r in csv.DictReader(open(f'{OUT}/pbp_refill_ledger.csv'))}

NAME_TO_ID = {d['name']: i for i, d in disc.items()}

FROZEN = [
    ('R1_sustained2_600', 'P3|margin>=2|t[0,1200]|min_sustain>=600',
     'P3 lead>=2 sustained >=10 min (2+ margin held >=600s) - BH/Bonferroni discovery pass'),
    ('R2_late2_sustain120', 'P3|margin>=2|t[0,300]|min_sustain>=120',
     'P3 lead>=2 <=5:00 left AND 2+ margin held >=120s'),
    ('R3_late2_norecent', 'P3|margin>=2|t[0,300]|trailing_recent=False',
     'P3 lead>=2 <=5:00 left AND trailing team has not scored in last 300s'),
    ('R4_late2_noshrank', 'P3|margin>=2|t[0,300]|lead_shrank=False',
     'P3 lead>=2 <=5:00 left AND current margin equals game peak for leader'),
    ('R5_p3_2_60to180', 'P3|margin>=2|t[60,180]',
     'P3 lead>=2 with 1:00-3:00 left'),
    ('R6_late1_norecent', 'P3|margin>=1|t[0,120]|trailing_recent=False',
     'P3 lead>=1 <=2:00 left AND trailing team has not scored in last 300s'),
    ('R7_p3_3_sustain300', 'P3|margin>=3|t[0,1200]|min_sustain>=300',
     'P3 lead>=3 AND 3+ margin held >=300s'),
    ('R8_p3_3_totalge6', 'P3|margin>=3|t[0,1200]|total_ge6',
     'P3 lead>=3 AND total goals >=6'),
    ('R9_p3_1_last60_totalge6', 'P3|margin>=1|t[0,60]|total_ge6',
     'P3 lead>=1 <=1:00 left AND total goals >=6'),
    ('R10_p3_exact4', 'P3|margin==4|t[0,1200]',
     'P3 lead exactly 4 any time'),
    ('R11_p2_3_last2min', 'P2|margin>=3|t[1200,1320]',
     'P2 lead>=3 in last 2:00 of P2'),
    ('R12_negctrl_p2_3_age300', 'P2|margin>=3|t[1200,2400]|min_lead_age>=300',
     'NEGATIVE CONTROL: P2 lead>=3 AND lead age >=300s (PBP <97%)'),
    ('R13_negctrl_p1_2', 'P1|margin>=2|t[2400,3600]',
     'NEGATIVE CONTROL: P1 lead>=2 any time (PBP <97%)'),
    ('R14_mom_p3_2_recent', 'P3|margin>=2|t[0,1200]|trailing_recent=True',
     'RED-TEAM momentum: P3 lead>=2 any time AND trailing team scored in last 300s'),
]

rules = []
for rid, name, label in FROZEN:
    assert name in NAME_TO_ID, name
    vid = NAME_TO_ID[name]
    d = disc[vid]
    p = pbp.get(vid, {})
    spec = {
        'id': vid, 'name': name,
        'pmin': int(d['pmin']), 'pmax': int(d['pmax']),
        'mop': d['mop'], 'mval': int(d['mval']),
        'tlo': float(d['tlo']), 'thi': float(d['thi']),
        'total_min': int(d['total_min']) if d['total_min'] else None,
        'total_max': int(d['total_max']) if d['total_max'] else None,
        'side': d['side'] if d['side'] else None,
        'min_lead_age': float(d['min_lead_age']) if d['min_lead_age'] else None,
        'min_sustain': float(d['min_sustain']) if d['min_sustain'] else None,
        'trailing_recent': (d['trailing_recent'] == 'True') if d['trailing_recent'] != '' else None,
        'lead_shrank': (d['lead_shrank'] == 'True') if d['lead_shrank'] != '' else None,
        'was_behind': (d['was_behind'] == 'True') if d['was_behind'] != '' else None,
    }
    rules.append({
        'id': rid, 'label': label, 'variant_name': name, 'variant_id': vid, 'spec': spec,
        'discovery': {
            'n_snap': int(d['n_snap']), 'n_games': int(d['n_games']), 'n_dates': int(d['n_dates']),
            'hit': float(d['hit']), 'hit_by2': float(d['hit_by2']) if d['hit_by2'] else None,
            'price_proxy': float(d['price_proxy']) if d['price_proxy'] else None,
            'fold_stable': d['fold_stable'] == 'True',
            'bh_pass': d['bh_pass'] == 'True', 'bonf_pass': d['bonf_pass'] == 'True',
            'fold_stats': json.loads(d['fold_stats']) if d['fold_stats'] else {},
        },
        'pbp_support': {
            'n_snap': int(p['n_snap']) if p.get('n_snap') else 0,
            'n_games': int(p['n_games']) if p.get('n_games') else 0,
            'hit': float(p['hit']) if p.get('hit') else None,
            'p_vs_97': float(p['p_vs_97']) if p.get('p_vs_97') else None,
            'season_stats': json.loads(p['season_stats']) if p.get('season_stats') else {},
        },
    })

frozen = {
    'lane': '00_FBQ-GB200-013-R1',
    'frozen_at': '2026-12-30',
    'selection_source': 'discovery (Dec 9-27 live states) + 4-season PBP support only; holdout not read',
    'variant_count_discovery': len(disc),
    'rules': rules,
    'combined_policy': {
        'id': 'POLICY_P3_97_new',
        'rule_ids': ['R2_late2_sustain120', 'R3_late2_norecent', 'R4_late2_noshrank',
                     'R5_p3_2_60to180', 'R7_p3_3_sustain300', 'R8_p3_3_totalge6',
                     'R9_p3_1_last60_totalge6', 'R10_p3_exact4'],
    },
}
with open(f'{OUT}/frozen_rules_refill.json', 'w') as f:
    json.dump(frozen, f, indent=2)
print('frozen rules', len(rules))
for r in rules:
    print(f"{r['id']:26s} disc hit={r['discovery']['hit']} n={r['discovery']['n_snap']} g={r['discovery']['n_games']} "
          f"pbp hit={r['pbp_support']['hit']} g={r['pbp_support']['n_games']}")
