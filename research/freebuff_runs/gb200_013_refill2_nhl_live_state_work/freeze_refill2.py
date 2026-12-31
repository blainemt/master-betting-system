#!/usr/bin/env python3
"""Freeze refill-2 rules selected ONLY from discovery ledger + historical PBP.

No holdout data is read here. Selection favors: discovery hit>=97%, fold
stable, discovery games>=8, PBP overall & min-season >=97% (where applicable),
coverage of every new family (including PBP-n/a obs/coverage and 2 negative
controls).
"""
import csv, json, os, hashlib

OUT = os.path.dirname(os.path.abspath(__file__))
disc = {r['name']: r for r in csv.DictReader(open(f'{OUT}/refill2_variant_ledger.csv'))}
pbp = {r['name']: r for r in csv.DictReader(open(f'{OUT}/pbp_refill2_ledger.csv'))}

FROZEN = [
    ('F1_new_480', 'P3|margin>=2|t[0,480]', 'NEW cell: P3 lead>=2 <=8:00 (BH pass, disc 99.85%, PBP 99.27%)'),
    ('F2_new_360', 'P3|margin>=2|t[0,360]', 'NEW cell: P3 lead>=2 <=6:00 (disc 100%, PBP 99.48%)'),
    ('F3_exact2_480', 'P3|margin==2|t[0,480]', 'NEW cell: P3 exactly 2-goal lead <=8:00 (BH pass, disc 99.60%, PBP 98.53%)'),
    ('F4_p3_3_360', 'P3|margin>=3|t[0,360]', 'NEW cell: P3 lead>=3 <=6:00 (disc 100%, PBP 99.89%)'),
    ('G1_late1_next180', 'P3|margin>=1|t[0,180]|next_confirm', 'NEW filter next-snapshot confirm: P3 lead>=1 <=3:00 (BH, 98.91%, PBP 97.77%, 71g)'),
    ('G2_late2_next600', 'P3|margin>=2|t[0,600]|next_confirm', 'NEW filter next-snapshot confirm: P3 lead>=2 <=10:00 (BH, 99.59%, PBP 99.09%)'),
    ('G3_late2_next300', 'P3|margin>=2|t[0,300]|next_confirm', 'NEW filter next-snapshot confirm: P3 lead>=2 <=5:00 (100%, PBP 99.63%)'),
    ('G4_late1_next120', 'P3|margin>=1|t[0,120]|next_confirm', 'NEW filter next-snapshot confirm: P3 lead>=1 <=2:00 (BH, 99.12%, PBP 98.49%)'),
    ('H1_late2_obs2', 'P3|margin>=2|t[0,300]|obs>=2', 'NEW filter repeated observation: P3 lead>=2 <=5:00 (100%, PBP n/a)'),
    ('I1_late2_sec10_600', 'P3|margin>=2|t[0,600]|sec>=10', 'NEW filter clock safety (>=10s): P3 lead>=2 <=10:00 (BH, 99.48%, PBP 98.93%)'),
    ('I2_late2_sec10_300', 'P3|margin>=2|t[0,300]|sec>=10', 'NEW filter clock safety (>=10s): P3 lead>=2 <=5:00 (100%, PBP 99.52%)'),
    ('J1_late2_quiet120', 'P3|margin>=2|t[0,300]|quiet>=120', 'NEW filter any-goal quiet >=120s: P3 lead>=2 <=5:00 (100%, PBP 99.53%)'),
    ('J2_late2_quiet300', 'P3|margin>=2|t[0,300]|quiet>=300', 'NEW filter any-goal quiet >=300s: P3 lead>=2 <=5:00 (100%, PBP 99.59%)'),
    ('K1_late2_nochange', 'P3|margin>=2|t[0,300]|lead_changes_max=0', 'NEW filter no lead change observed: P3 lead>=2 <=5:00 (100%, PBP 99.57%)'),
    ('K2_late2_nevertrail', 'P3|margin>=2|t[0,300]|was_behind=False', 'NEW filter never trailed: P3 lead>=2 <=5:00 (100%, PBP 99.61%)'),
    ('K3_late2_ledp2', 'P3|margin>=2|t[0,300]|led_since_p2', 'NEW filter led at P2 end: P3 lead>=2 <=5:00 (100%, PBP 99.55%)'),
    ('L1_late2_cov30_600', 'P3|margin>=2|t[0,300]|cov30_600', 'NEW filter capture coverage >=30 states & >=600s: P3 lead>=2 <=5:00 (100%, PBP n/a; base PBP 99.57%)'),
    ('M1_late2_180_noshrank', 'P3|margin>=2|t[0,180]|lead_shrank=False', 'NEW base + no shrink: P3 lead>=2 <=3:00 (100%, PBP 99.88%)'),
    ('M2_late2_180_norecent', 'P3|margin>=2|t[0,180]|trailing_recent=False', 'NEW base + trailing no goal 300s: P3 lead>=2 <=3:00 (100%, PBP 99.83%)'),
    ('M3_exact2_noshrank', 'P3|margin==2|t[0,300]|lead_shrank=False', 'NEW exact-2 base + no shrink: P3 exact 2 lead <=5:00 (100%, PBP 99.38%)'),
    ('M4_late1_180_noshrank', 'P3|margin>=1|t[0,180]|lead_shrank=False', 'NEW 1-goal base + no shrink: P3 lead>=1 <=3:00 (100%, PBP 98.14%)'),
    ('N1_late2_combo', 'P3|margin>=2|t[0,300]|noshrank_norecent', 'NEW composite: P3 lead>=2 <=5:00, no shrink & no recent trailing goal (100%, PBP 99.75%)'),
    ('N2_late2_combo_next', 'P3|margin>=2|t[0,300]|noshrank_next_confirm', 'NEW composite: P3 lead>=2 <=5:00, no shrink & next snapshot confirms (100%, PBP 99.77%)'),
    ('O1_late2_180_total6', 'P3|margin>=2|t[0,180]|total_ge6', 'NEW base + total>=6: P3 lead>=2 <=3:00 (100%, PBP 99.77%)'),
    ('P1_late2_180_sustain120', 'P3|margin>=2|t[0,180]|min_sustain>=120', 'NEW sustain >=120s: P3 lead>=2 <=3:00 (100%, PBP 99.81%)'),
    ('P2_p3_3_300_sustain60', 'P3|margin>=3|t[0,300]|min_sustain>=60', 'NEW sustain >=60s: P3 lead>=3 <=5:00 (100%, PBP 99.93%)'),
    ('Q1_negctrl_p2_obs2', 'P2|margin>=3|t[1200,2400]|obs>=2', 'NEGATIVE CONTROL: P2 lead>=3 any, repeated observation (disc 100%; base PBP 95.75%)'),
    ('Q2_negctrl_p1_sec10', 'P1|margin>=2|t[2400,3600]|sec>=10', 'NEGATIVE CONTROL: P1 lead>=2 any, clock>=10s (disc 94.66%; PBP 83.20%)'),
]

# PBP proxy overrides for PBP-n/a variants (from recomputed prior PBP ledger)
PBP_PROXY = {
    'L1_late2_cov30_600': {'hit': 0.9957, 'min_season': 0.9888,
                           'note': 'base rule P3 lead>=2 <=5:00 on full-coverage PBP (all PBP games are fully covered)'},
    'Q1_negctrl_p2_obs2': {'hit': 0.9575, 'min_season': 0.9466,
                           'note': 'base rule P2 lead>=3 any on PBP (95.75%, one season 94.66%)'},
}

rules = []
for rid, name, label in FROZEN:
    assert name in disc, name
    d = disc[name]
    p = pbp.get(name, {})
    ph = float(p['hit']) if p and p.get('hit') else None
    ss = json.loads(p['season_stats']) if p and p.get('season_stats') else {}
    hs = [v['hit'] for v in ss.values() if v.get('games', 0) >= 10]
    pms = min(hs) if hs else None
    pbp_na = bool(p and p.get('pbp_na') == 'True')
    px = PBP_PROXY.get(rid)
    spec = {}
    for k in ['pmin', 'pmax', 'mop', 'mval', 'tlo', 'thi', 'total_min', 'total_max',
              'side', 'min_lead_age', 'min_sustain', 'trailing_recent', 'lead_shrank',
              'was_behind', 'min_sec_remaining', 'min_quiet', 'next_confirm', 'obs_ge2',
              'lead_changes_max', 'led_since_p2', 'min_game_states', 'min_clock_span']:
        v = d.get(k, '')
        if v in ('', None):
            spec[k] = None
        elif k in ('next_confirm', 'obs_ge2', 'led_since_p2'):
            spec[k] = (v == 'True') if v in ('True', 'False') else None
        elif k in ('trailing_recent', 'lead_shrank', 'was_behind'):
            spec[k] = (v == 'True') if v in ('True', 'False') else None
        elif k in ('pmin', 'pmax', 'mval', 'total_min', 'total_max', 'lead_changes_max', 'min_game_states'):
            spec[k] = int(v)
        elif k in ('mop', 'side'):
            spec[k] = v
        else:
            spec[k] = float(v)
    rules.append({
        'id': rid, 'label': label, 'variant_name': name, 'variant_id': int(d['id']),
        'spec': spec,
        'discovery': {
            'n_snap': int(d['n_snap']), 'n_games': int(d['n_games']), 'n_dates': int(d['n_dates']),
            'hit': float(d['hit']), 'hit_by2': float(d['hit_by2']) if d['hit_by2'] else None,
            'fold_stable': d['fold_stable'] == 'True',
            'bh_pass': d['bh_pass'] == 'True', 'bonf_pass': d['bonf_pass'] == 'True',
            'p_cons': float(d['p_cons']) if d['p_cons'] else None,
            'fold_stats': json.loads(d['fold_stats']) if d['fold_stats'] else {},
        },
        'pbp_support': {
            'n_snap': int(p['n_snap']) if p.get('n_snap') else 0,
            'n_games': int(p['n_games']) if p.get('n_games') else 0,
            'hit': ph, 'min_season': pms, 'season_stats': ss, 'pbp_na': pbp_na,
            'proxy': px,
        },
    })

frozen = {
    'lane': '00_FBQ-GB200-013-R2',
    'frozen_at': '2026-12-30',
    'selection_source': 'discovery (Dec 9-27 live states) + 4-season PBP support only; holdout not read',
    'variant_count_discovery': len(disc),
    'rules': rules,
    'verdict_criteria': (
        'CONFIRMED requires disc hit>=0.97, fold_stable, disc games>=8, PBP overall>=0.97 and '
        'PBP min-season>=0.97 (seasons with >=10 games; proxy for PBP-n/a coverage rule), '
        'holdout games>=5 and holdout hit>=0.97. NOT CONFIRMED if holdout games>=3 and '
        '(holdout hit<0.97 or PBP<0.97). Otherwise INCONCLUSIVE. PBP-n/a rules without proxy '
        '(H1 obs>=2) cannot be CONFIRMED on historical support alone.'),
}
with open(f'{OUT}/frozen_rules_refill2.json', 'w') as f:
    json.dump(frozen, f, indent=2)
h = hashlib.sha256(open(f'{OUT}/frozen_rules_refill2.json', 'rb').read()).hexdigest()
with open(f'{OUT}/frozen_rules_refill2.sha256', 'w') as f:
    f.write(h + '\n')
print('frozen rules', len(rules), 'sha256', h)
for r in rules:
    pp = r['pbp_support']
    print(f"{r['id']:26s} disc hit={r['discovery']['hit']} n={r['discovery']['n_snap']} g={r['discovery']['n_games']} "
          f"pbp hit={pp['hit']} g={pp['n_games']} minss={pp['min_season']} na={pp['pbp_na']}")
