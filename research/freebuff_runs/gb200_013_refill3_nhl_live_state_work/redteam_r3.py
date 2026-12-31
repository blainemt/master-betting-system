#!/usr/bin/env python3
"""GB200-013 refill pass 3 red-team + combined multiple-testing ledger.

- Re-scores the 17 prior CONFIRMED rules on discovery with the R3 tracker to
  confirm backward compatibility.
- Merges all testable variants across pass-0, refill-1, refill-2 and refill-3
  for combined Benjamini-Hochberg (q=0.10) and Bonferroni correction.
- Summarises how the new R3 filters change PBP support on the 2-goal P3 base
  and the 3+ goal anchors (using stored ledgers; loss-event scan is separate).
"""
import csv, json, os, collections
from live_features_r3 import load_states, match_rule

BASE = '/workspace/master-betting/research/freebuff_runs'
OUT = os.path.dirname(os.path.abspath(__file__))
LIVE = '/workspace/master-betting/research/gb200_zero_miss/inputs/live_states_preholdout.jsonl'

P0 = f'{BASE}/gb200_013_nhl_live_state_work/discovery_variant_ledger.csv'
P1 = f'{BASE}/gb200_013_refill1_nhl_live_state_work/refill_variant_ledger.csv'
P2 = f'{BASE}/gb200_013_refill2_nhl_live_state_work/refill2_variant_ledger.csv'
P3 = f'{OUT}/refill3_variant_ledger.csv'
PBP2 = f'{BASE}/gb200_013_refill2_nhl_live_state_work/pbp_refill2_ledger.csv'
PBP3 = f'{OUT}/pbp_refill3_ledger.csv'

# ---- combined multiple testing across all passes ----
entries = []
for tag, path in [('pass0', P0), ('refill1', P1), ('refill2', P2), ('refill3', P3)]:
    for row in csv.DictReader(open(path)):
        pc = row.get('p_cons', '')
        if pc in ('', None):
            continue
        entries.append({'pass': tag, 'name': row['name'],
                        'p_cons': float(pc),
                        'hit': row.get('hit', ''),
                        'n_games': row.get('n_games', ''),
                        'n_snap': row.get('n_snap', '')})

# BH q=0.10 across combined testable variants
m_all = len(entries)
order = sorted(entries, key=lambda x: x['p_cons'])
prev = 1.0
for i in range(m_all - 1, -1, -1):
    rank = i + 1
    q = min(prev, order[i]['p_cons'] * m_all / rank)
    order[i]['q_bh_combined'] = round(q, 6)
    prev = q
for e in entries:
    e['bh_pass_combined'] = bool(e['q_bh_combined'] <= 0.10)
    e['bonf_pass_combined'] = bool(e['p_cons'] <= 0.05 / m_all)

combined = {
    'testable_variants_total': m_all,
    'by_pass': dict(collections.Counter(e['pass'] for e in entries)),
    'bh_q10_pass_count': sum(1 for e in entries if e['bh_pass_combined']),
    'bonferroni_pass_count': sum(1 for e in entries if e['bonf_pass_combined']),
    'bh_pass_by_pass': dict(collections.Counter(
        e['pass'] for e in entries if e['bh_pass_combined'])),
    'bonf_pass_by_pass': dict(collections.Counter(
        e['pass'] for e in entries if e['bonf_pass_combined'])),
    'bh_pass_variants': [{'pass': e['pass'], 'name': e['name'],
                          'p_cons': e['p_cons'], 'q_bh': e['q_bh_combined'],
                          'hit': e['hit'], 'n_games': e['n_games']}
                         for e in sorted(entries, key=lambda x: x['p_cons'])
                         if e['bh_pass_combined']],
    'bonf_pass_variants': [{'pass': e['pass'], 'name': e['name'],
                            'p_cons': e['p_cons']}
                           for e in sorted(entries, key=lambda x: x['p_cons'])
                           if e['bonf_pass_combined']],
    'note': ('p_cons is the pass-specific conservative one-sided cluster p-value '
             '(0.97^games for all-win variants). Pass-3 BH/Bonferroni in the '
             'discovery ledger is within pass-3; this block is across all passes.'),
}
print('combined testable', m_all, 'by pass', combined['by_pass'])
print('combined BH passes', combined['bh_q10_pass_count'],
      'Bonferroni', combined['bonferroni_pass_count'],
      'by pass BH', combined['bh_pass_by_pass'])

# ---- prior confirmed rules: re-score discovery with R3 tracker ----
def _opt(row, key, cast):
    v = row.get(key, '')
    if v == '' or v is None:
        return None
    if cast == bool:
        return v == 'True'
    return cast(v)


def spec_from_r12(row):
    return {
        'id': int(row['id']), 'name': row['name'], 'family': row['family'],
        'pmin': int(row['pmin']), 'pmax': int(row['pmax']),
        'mop': row['mop'], 'mval': int(row['mval']),
        'tlo': float(row['tlo']), 'thi': float(row['thi']),
        'total_min': _opt(row, 'total_min', int), 'total_max': _opt(row, 'total_max', int),
        'side': row['side'] if row.get('side') else None,
        'min_lead_age': _opt(row, 'min_lead_age', float),
        'min_sustain': _opt(row, 'min_sustain', float),
        'trailing_recent': _opt(row, 'trailing_recent', bool),
        'lead_shrank': _opt(row, 'lead_shrank', bool),
        'was_behind': _opt(row, 'was_behind', bool),
        'min_sec_remaining': _opt(row, 'min_sec_remaining', float),
        'min_quiet': _opt(row, 'min_quiet', float),
        'next_confirm': bool(row.get('next_confirm') == 'True'),
        'obs_ge2': bool(row.get('obs_ge2') == 'True'),
        'lead_changes_max': _opt(row, 'lead_changes_max', int),
        'led_since_p2': _opt(row, 'led_since_p2', bool),
        'min_game_states': _opt(row, 'min_game_states', int),
        'min_clock_span': _opt(row, 'min_clock_span', float),
    }


def spec_from_p0(row):
    # pass-0 ledger uses period_label / margin_op / margin_val
    p = int(str(row['period_label']).replace('P', ''))
    return {'id': int(row['id']), 'name': row['name'], 'family': 'pass0',
            'pmin': p, 'pmax': p, 'mop': row['margin_op'],
            'mval': int(row['margin_val']),
            'tlo': float(row['tlo']), 'thi': float(row['thi'])}


# prior confirmed rules (R2 report verdicts)
PRIOR_CONFIRMED = [
    ('pass0', 'P3|margin>=3|t[0,1200]', 'P3 lead>=3 any time'),
    ('pass0', 'P3|margin==3|t[0,1200]', 'P3 lead exactly 3 any time'),
    ('refill1', 'P3|margin>=2|t[0,300]|lead_shrank=False', 'R1 R4 late2_noshrank'),
    ('refill1', 'P3|margin>=2|t[60,180]', 'R1 R5 P3 lead>=2 1:00-3:00'),
    ('refill1', 'P3|margin>=1|t[0,120]|trailing_recent=False', 'R1 R6 late1_norecent'),
    ('refill1', 'P3|margin>=3|t[0,1200]|total_ge6', 'R1 R8 P3>=3 total>=6'),
    ('refill2', 'P3|margin>=3|t[0,360]', 'R2 F4 P3>=3 <=6:00'),
    ('refill2', 'P3|margin>=2|t[0,300]|next_confirm', 'R2 G3 P3>=2 <=5:00 next_confirm'),
    ('refill2', 'P3|margin>=2|t[0,180]|lead_shrank=False', 'R2 M1 P3>=2 <=3:00 no-shrink'),
    ('refill2', 'P3|margin>=2|t[0,180]|trailing_recent=False', 'R2 M2 P3>=2 <=3:00 no-recent'),
    ('refill2', 'P3|margin==2|t[0,300]|lead_shrank=False', 'R2 M3 exact2 <=5:00 no-shrink'),
    ('refill2', 'P3|margin>=1|t[0,180]|lead_shrank=False', 'R2 M4 P3>=1 <=3:00 no-shrink'),
    ('refill2', 'P3|margin>=2|t[0,300]|noshrank_norecent', 'R2 N1 P3>=2 <=5:00 no-shrink & no-recent'),
    ('refill2', 'P3|margin>=2|t[0,300]|noshrank_next_confirm', 'R2 N2 P3>=2 <=5:00 no-shrink & next-confirm'),
    ('refill2', 'P3|margin>=2|t[0,180]|total_ge6', 'R2 O1 P3>=2 <=3:00 total>=6'),
    ('refill2', 'P3|margin>=2|t[0,180]|min_sustain>=120', 'R2 P1 P3>=2 <=3:00 sustain>=120'),
    ('refill2', 'P3|margin>=3|t[0,300]|min_sustain>=60', 'R2 P2 P3>=3 <=5:00 sustain>=60'),
]

ledgers = {
    'pass0': {r['name']: r for r in csv.DictReader(open(P0))},
    'refill1': {r['name']: r for r in csv.DictReader(open(P1))},
    'refill2': {r['name']: r for r in csv.DictReader(open(P2))},
}
res = load_states([LIVE], max_date='2026-12-27')
ded_y = [r for r in res['ded'] if r.get('y') is not None]

prior_check = []
for ptag, name, label in PRIOR_CONFIRMED:
    row = ledgers[ptag].get(name)
    if row is None:
        prior_check.append({'pass': ptag, 'name': name, 'label': label,
                            'found': False})
        continue
    spec = spec_from_p0(row) if ptag == 'pass0' else spec_from_r12(row)
    sel = [r for r in ded_y if match_rule(spec, r)]
    hit = (sum(r['y'] for r in sel) / len(sel)) if sel else None
    stored_hit = float(row['hit']) if row.get('hit') not in ('', None) else None
    prior_check.append({
        'pass': ptag, 'name': name, 'label': label, 'found': True,
        'recomputed_n': len(sel),
        'recomputed_games': len(set(r['event_id'] for r in sel)),
        'recomputed_hit': round(hit, 4) if hit is not None else None,
        'stored_hit': stored_hit,
        'stored_n': int(row['n_snap']) if row.get('n_snap') not in ('', None) else None,
        'recomputed_match': (abs(hit - stored_hit) < 0.0002
                             if (hit is not None and stored_hit is not None) else None),
    })
mism = [x for x in prior_check if x.get('recomputed_match') is False]
print('prior confirmed rules re-scored', len(prior_check),
      'discovery mismatches', len(mism))
for x in prior_check:
    if not x.get('found'):
        print('  MISSING', x)
    elif not x.get('recomputed_match'):
        print('  MISMATCH', x)

# ---- anchor rescue summary: PBP base vs new filters ----
pbp2 = {r['name']: r for r in csv.DictReader(open(PBP2))}
pbp3 = {r['name']: r for r in csv.DictReader(open(PBP3))}
prior_ledger = {r['name']: r for r in csv.DictReader(open(
    f'{BASE}/gb200_013_refill2_nhl_live_state_work/pbp_prior_ledger.csv'))}
disc3 = {r['name']: r for r in csv.DictReader(open(P3))}
PBP_BASES = [
    'P3|margin>=3|t[0,1200]',
    'P3|margin==3|t[0,1200]',
    'P3|margin>=3|t[0,300]',
    'P3|margin>=2|t[0,300]',
    'P3|margin>=2|t[0,600]',
    'P3|margin==2|t[0,300]',
    'P3|margin>=1|t[0,180]',
    'P3|margin>=1|t[0,120]',
    'P2|margin>=3|t[1200,2400]',
    'P1|margin>=2|t[2400,3600]',
]
# pull corrected prior PBP if available (pass0/refill1 rules in redteam json)
rt2 = json.load(open(f'{BASE}/gb200_013_refill2_nhl_live_state_work/redteam_discovery_r2.json'))
prior_pbp = {}
for k in ('prior_rule_reverdict', 'prior_rules', 'rules'):
    if isinstance(rt2, dict) and k in rt2:
        block = rt2[k]
        if isinstance(block, list):
            for x in block:
                nm = x.get('variant_name') or x.get('name')
                if nm:
                    prior_pbp[nm] = x
anchor_rows = []
for b in PBP_BASES:
    row = {'base': b}
    if b in disc3 and disc3[b]['n_snap'] != '0':
        row['disc_hit'] = disc3[b]['hit']
        row['disc_games'] = disc3[b]['n_games']
    else:
        for ltag in ('pass0', 'refill1', 'refill2'):
            if b in ledgers[ltag]:
                r0 = ledgers[ltag][b]
                row['disc_hit'] = r0['hit']
                row['disc_games'] = r0['n_games']
                break
    if b in pbp3 and pbp3[b]['hit'] != '':
        row['pbp_hit'] = pbp3[b]['hit']
        row['pbp_games'] = pbp3[b]['n_games']
        row['pbp_games_with_loss'] = pbp3[b]['games_with_loss']
    elif b in pbp2 and pbp2[b]['hit'] != '':
        row['pbp_hit'] = pbp2[b]['hit']
        row['pbp_games'] = pbp2[b]['n_games']
        row['pbp_games_with_loss'] = pbp2[b]['games_with_loss']
    elif b in prior_ledger:
        row['pbp_hit'] = prior_ledger[b]['hit']
        row['pbp_games'] = prior_ledger[b]['n_games']
        row['pbp_games_with_loss'] = ''
    else:
        # corrected prior PBP ledger from R2 red-team
        x = prior_pbp.get(b)
        if x:
            row['pbp_hit'] = x.get('recomputed_pbp_hit') or x.get('pbp_hit')
            row['pbp_games'] = x.get('recomputed_pbp_games') or x.get('pbp_games')
    # new filters on this exact base (present in refill3 ledger)
    new_filters = []
    for nm, d in disc3.items():
        if nm.startswith(b + '|') and d['n_snap'] != '0':
            p = pbp3.get(nm, {})
            new_filters.append({
                'filter': nm[len(b) + 1:],
                'disc_hit': d['hit'], 'disc_games': d['n_games'],
                'disc_stable': d['fold_stable'] == 'True',
                'pbp_hit': p.get('hit', ''), 'pbp_games': p.get('n_games', ''),
                'pbp_games_with_loss': p.get('games_with_loss', ''),
            })
    row['new_filter_count'] = len(new_filters)
    row['new_filters'] = sorted(new_filters,
                                key=lambda z: (-(float(z['pbp_hit']) if z['pbp_hit'] else 0)))
    anchor_rows.append(row)

out = {
    'combined_multiple_testing': combined,
    'prior_confirmed_discovery_revalidation': prior_check,
    'anchor_rescue_summary': anchor_rows,
}
with open(f'{OUT}/redteam_r3.json', 'w') as f:
    json.dump(out, f, indent=2)
with open(f'{OUT}/combined_multiple_testing_r3.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['pass', 'name', 'p_cons', 'q_bh_combined',
                                      'bh_pass_combined', 'bonf_pass_combined',
                                      'hit', 'n_games', 'n_snap'])
    w.writeheader()
    for e in sorted(entries, key=lambda x: x['p_cons']):
        w.writerow({k: e.get(k, '') for k in w.fieldnames})

print('\ncombined BH passes:')
for e in combined['bh_pass_variants']:
    print(f"  {e['pass']:8s} {e['name']:64s} hit={e['hit']} g={e['n_games']} q={e['q_bh']}")
print('\nanchor base PBP:')
for r in anchor_rows:
    print(f"  {r['base']:36s} disc={r.get('disc_hit')}/{r.get('disc_games')}g "
          f"pbp={r.get('pbp_hit')}/{r.get('pbp_games')}g LG={r.get('pbp_games_with_loss')} "
          f"newfilters={r['new_filter_count']}")
