#!/usr/bin/env python3
"""Freeze refill-3 rules selected ONLY from discovery ledger + historical PBP.

No holdout data is read here. Selection covers every new R3 family and
includes red-team contrasts / negative controls.
"""
import csv, json, os, hashlib
from variants_r3 import build_variants, SPEC_FIELDS

OUT = os.path.dirname(os.path.abspath(__file__))
disc = {r['name']: r for r in csv.DictReader(open(f'{OUT}/refill3_variant_ledger.csv'))}
pbp = {r['name']: r for r in csv.DictReader(open(f'{OUT}/pbp_refill3_ledger.csv'))}
specs = {v['name']: v for v in build_variants()}

FROZEN = [
    ('R3_A1_late2_180_next2', 'P3|margin>=2|t[0,180]|next2_confirm',
     'P3 lead>=2 <=3:00 + next two snapshots confirm (best new 2-goal rule)'),
    ('R3_A2_late2_180_mc1', 'P3|margin>=2|t[0,180]|margin_change300>=1',
     'P3 lead>=2 <=3:00 + margin grew in last 300s'),
    ('R3_A3_late2_180_trail600', 'P3|margin>=2|t[0,180]|min_trail_age>=600',
     'P3 lead>=2 <=3:00 + trailing team no goal in last 600s'),
    ('R3_A4_late2_180_minabs2', 'P3|margin>=2|t[0,180]|min_abs_p3>=2',
     'P3 lead>=2 <=3:00 + P3 never within 1 goal'),
    ('R3_A5_late2_300_next2', 'P3|margin>=2|t[0,300]|next2_confirm',
     'P3 lead>=2 <=5:00 + next two snapshots confirm'),
    ('R3_A6_late2_300_mc0', 'P3|margin>=2|t[0,300]|margin_change300>=0',
     'P3 lead>=2 <=5:00 + margin not smaller than 300s ago'),
    ('R3_A7_late2_300_trail600', 'P3|margin>=2|t[0,300]|min_trail_age>=600',
     'P3 lead>=2 <=5:00 + trailing team no goal in last 600s'),
    ('R3_A8_late2_300_minabs2', 'P3|margin>=2|t[0,300]|min_abs_p3>=2',
     'P3 lead>=2 <=5:00 + P3 never within 1 goal'),
    ('R3_A9_late2_300_mc0_next2', 'P3|margin>=2|t[0,300]|margin0_next2',
     'P3 lead>=2 <=5:00 + no 300s margin drop + next two confirm'),
    ('R3_A10_late2_300_noshrank_minabs2', 'P3|margin>=2|t[0,300]|noshrank_minabs2',
     'P3 lead>=2 <=5:00 + no lead shrink + P3 never within 1 goal'),
    ('R3_A11_exact2_300_next2_mc0', 'P3|margin==2|t[0,300]|next2_margin0',
     'P3 exact 2 lead <=5:00 + next two confirm + no 300s margin drop'),
    ('R3_A12_late2_600_next2', 'P3|margin>=2|t[0,600]|next2_confirm',
     'P3 lead>=2 <=10:00 + next two snapshots confirm'),
    ('R3_A13_late2_600_mc0', 'P3|margin>=2|t[0,600]|margin_change300>=0',
     'P3 lead>=2 <=10:00 + margin not smaller than 300s ago'),
    ('R3_A14_exact2_300_peak_eq3', 'P3|margin==2|t[0,300]|peak_eq3',
     'RED-TEAM: P3 exact 2 <=5:00 after a 3+ lead earlier (shrunk lead)'),
    ('R3_A15_late2_300_peak_ge3', 'P3|margin>=2|t[0,300]|peak_ge3',
     'RED-TEAM: P3 lead>=2 <=5:00 where game peak was 3+'),
    ('R3_A16_late2_300_peak_eq2', 'P3|margin>=2|t[0,300]|peak_eq2',
     'RED-TEAM: P3 exact 2 <=5:00 never led by 3 (peak==2)'),
    ('R3_B1_p3_3_300_next2', 'P3|margin>=3|t[0,300]|next2_confirm',
     'P3 lead>=3 <=5:00 + next two snapshots confirm (anchor)'),
    ('R3_B2_p3_3_300_mc1', 'P3|margin>=3|t[0,300]|margin_change300>=1',
     'P3 lead>=3 <=5:00 + margin grew in last 300s (anchor)'),
    ('R3_B3_p3_3_300_total7', 'P3|margin>=3|t[0,300]|total>=7',
     'P3 lead>=3 <=5:00 + total goals >=7 (anchor)'),
    ('R3_B4_p3_3_300_peak_eq3', 'P3|margin>=3|t[0,300]|peak_eq3',
     'P3 lead>=3 <=5:00 where peak was exactly 3 (anchor)'),
    ('R3_B5_p3_3_1200_total7', 'P3|margin>=3|t[0,1200]|total>=7',
     'P3 lead>=3 any time + total goals >=7 (anchor)'),
    ('R3_B6_p3_3_1200_trail600', 'P3|margin>=3|t[0,1200]|min_trail_age>=600',
     'P3 lead>=3 any time + trailing team no goal in last 600s (anchor)'),
    ('R3_B7_p3_eq3_1200_next2', 'P3|margin==3|t[0,1200]|next2_confirm',
     'P3 lead exactly 3 any time + next two snapshots confirm (anchor)'),
    ('R3_B8_late2_600_minabs3', 'P3|margin>=2|t[0,600]|min_abs_p3>=3',
     'P3 lead>=3* <=10:00 with P3 min abs margin >=3 (follow-up anchor)'),
    ('R3_C1_late1_120_next2', 'P3|margin>=1|t[0,120]|next2_confirm',
     'P3 lead>=1 <=2:00 + next two snapshots confirm'),
    ('R3_C2_late1_120_trail600', 'P3|margin>=1|t[0,120]|min_trail_age>=600',
     'P3 lead>=1 <=2:00 + trailing team no goal in last 600s'),
    ('R3_C3_late1_180_next2', 'P3|margin>=1|t[0,180]|next2_confirm',
     'P3 lead>=1 <=3:00 + next two snapshots confirm'),
    ('R3_D1_late2_300_tiedp3', 'P3|margin>=2|t[0,300]|tied_p3=True',
     'COUNTERINTUITIVE: P3 lead>=2 <=5:00 after P3 was tied earlier'),
    ('R3_E1_p2_3_next2', 'P2|margin>=3|t[1200,2400]|next2_confirm',
     'NEGATIVE CONTROL: P2 lead>=3 any time + next two confirm'),
    ('R3_E2_p2_3_trail600', 'P2|margin>=3|t[1200,2400]|min_trail_age>=600',
     'NEGATIVE CONTROL: P2 lead>=3 any time + no trailing goal 600s'),
    ('R3_E3_p2_3_total7', 'P2|margin>=3|t[1200,2400]|total>=7',
     'NEGATIVE/FOLOW-UP: P2 lead>=3 any time + total goals >=7'),
    ('R3_E4_p1_2_next2', 'P1|margin>=2|t[2400,3600]|next2_confirm',
     'NEGATIVE CONTROL: P1 lead>=2 any time + next two confirm'),
    ('R3_E5_p1_2_trail600', 'P1|margin>=2|t[2400,3600]|min_trail_age>=600',
     'NEGATIVE CONTROL: P1 lead>=2 any time + no trailing goal 600s'),
    ('R3_F1_late2_300_mc_neg', 'P3|margin>=2|t[0,300]|margin_change300<=-1',
     'DANGER CONTRAST: P3 lead>=2 <=5:00 and margin shrank in last 300s'),
    ('R3_F2_late2_300_lastgoal_trailer', 'P3|margin>=2|t[0,300]|last_goal_is_trailer',
     'RED-TEAM CONTRAST: P3 lead>=2 <=5:00 and last observed goal was trailer'),
]

rules = []
for rid, name, label in FROZEN:
    assert name in disc, name
    assert name in specs, name
    d = disc[name]
    p = pbp.get(name, {})
    ss = json.loads(p['season_stats']) if p.get('season_stats') else {}
    hs = [v['hit'] for v in ss.values() if v.get('games', 0) >= 10]
    pms = min(hs) if hs else None
    v = specs[name]
    spec = {k: v.get(k) for k in SPEC_FIELDS if k not in ('id', 'name', 'family')}
    rules.append({
        'id': rid, 'label': label, 'variant_name': name,
        'spec': spec,
        'discovery': {
            'n_snap': int(d['n_snap']), 'n_games': int(d['n_games']),
            'n_dates': int(d['n_dates']), 'hit': float(d['hit']),
            'hit_by2': float(d['hit_by2']) if d['hit_by2'] else None,
            'fold_stable': d['fold_stable'] == 'True',
            'bh_pass': d['bh_pass'] == 'True',
            'bonf_pass': d['bonf_pass'] == 'True',
            'p_cons': float(d['p_cons']) if d['p_cons'] else None,
            'fold_stats': json.loads(d['fold_stats']) if d['fold_stats'] else {},
        },
        'pbp_support': {
            'n_snap': int(p['n_snap']) if p.get('n_snap') else 0,
            'n_games': int(p['n_games']) if p.get('n_games') else 0,
            'hit': float(p['hit']) if p.get('hit') else None,
            'min_season': pms,
            'season_stats': ss,
            'pbp_na': p.get('pbp_na') == 'True',
            'proxy': None,
        },
    })

frozen = {
    'lane': '00_FBQ-GB200-013-R3',
    'frozen_at': '2026-12-30',
    'selection_source': 'discovery (Dec 9-27 live states) + 4-season PBP support only; holdout not read',
    'variant_count_discovery': len(disc),
    'rules': rules,
    'verdict_criteria': (
        'CONFIRMED requires discovery hit>=97%, fold-stable, discovery games>=8, '
        'PBP overall>=97% and PBP min-season>=97% (seasons with >=10 games), '
        'holdout games>=5 and holdout hit>=97%. NOT CONFIRMED if holdout games>=3 '
        'and (holdout hit<97% or PBP<97% or PBP min-season<97%). Otherwise INCONCLUSIVE. '
        'Fold stability = >=2 folds with >=5 games and fold hit>=97% '
        '(F1 Dec 9-12, F2 Dec 13-18, F3 Dec 19-27).'
    ),
}
text = json.dumps(frozen, indent=2)
with open(f'{OUT}/frozen_rules_refill3.json', 'w') as f:
    f.write(text)
sha = hashlib.sha256(text.encode()).hexdigest()
with open(f'{OUT}/frozen_rules_refill3.sha256', 'w') as f:
    f.write(sha + '\n')
print('frozen rules', len(rules), 'sha256', sha)
for r in rules:
    pp = r['pbp_support']
    print(f"{r['id']:40s} disc {r['discovery']['hit']:.4f}/{r['discovery']['n_games']:2d}g "
          f"fold={r['discovery']['fold_stable']} pbp {pp['hit']}/{pp['n_games']}g minS={pp['min_season']}")
