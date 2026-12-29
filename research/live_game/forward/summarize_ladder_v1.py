#!/usr/bin/env python3
"""Render ladder_2026-12-10/ladder_metrics.json -> summary.md (read-only on the JSON)."""
import json
from pathlib import Path
D = Path(__file__).resolve().parent / 'ladder_2026-12-10'
m = json.loads((D / 'ladder_metrics.json').read_text())

def ci(x): return f"[{x[0]:+.4f}, {x[1]:+.4f}]"
def line(name, s):
    if not s.get('rows'): return f"| {name} | 0 | | | | | | |"
    c1 = ci(s['brier_diff_ci90']) if 'brier_diff_ci90' in s else 'n/a'
    c2 = ci(s['logloss_diff_ci90']) if 'logloss_diff_ci90' in s else 'n/a'
    pr = s['paper_rule']
    rule = f"{pr['picks']} picks, hit {pr['hit_rate']:.3f} vs ask {pr['mean_ask_of_picks']:.3f}, P/L {pr['pl_per_1_contract_before_fees']:+.4f}" if pr['picks'] else '0 picks'
    pl = f" {[round(x,3) for x in pr['pl_ci90']]}" if pr.get('pl_ci90') else ''
    return f"| {name} | {s['rows']} | {s['games']} | {s['brier_model']:.4f} / {s['brier_ask']:.4f} | {s['brier_model_minus_ask']:+.4f} {c1} | {s['logloss_model_minus_ask']:+.4f} {c2} | {rule}{pl} |"
H = "| slice | rows | games | Brier model / ask | Brier model-ask (90% game CI) | logloss model-ask (90% game CI) | paper rule (model>=ask+.03), P/L per $1 contract before fees [90% CI] |\n|---|---|---|---|---|---|---|"
out = ["# Ladder adapter results (frozen clock_emp_v1, paper only)", "", f"config: {json.dumps(m['config'])}", ""]
for v in ('A_batch_aligned', 'B_att_le180', 'B_att_all'):
    for sd in ('S2_both_sides', 'S1_yes_only'):
        r = m['results'][f'{v}|{sd}']
        out += [f"## {v} | {sd}", H]
        for k in ('headline_excl_degenerate', 'SPREAD_excl_degenerate', 'TOTAL_excl_degenerate', 'ask_ge_0.75_excl_degenerate', 'degenerate_only', 'all_incl_degenerate'):
            out.append(line(k, r[k]))
        if sd == 'S2_both_sides':
            for k in r:
                if k.startswith('band_') or k.startswith('time_'): out.append(line(k, r[k]))
        out.append("")
out += ["## master.db 34-game sample, same code path (5,000 resamples)", H]
for k, s in m['master34'].items(): out.append(line('master34 ' + k, s))
for k in ('SPREAD_excl_degenerate', 'TOTAL_excl_degenerate'): out.append(line('master34 ' + k, m['master34_SPREAD_TOTAL_slices'][k]))
for k, s in m['master34_SPREAD_TOTAL_slices'].items():
    if k.startswith('band_'): out.append(line('master34 SPREAD+TOTAL ' + k, s))
out += ["", "## Combined master34 (SPREAD+TOTAL) + ladder (disjoint games)", H]
for v, d in m['combined_master34_plus_ladder'].items():
    for k, s in d.items(): out.append(line(f'{v} {k}', s))
out += ["", "## State-staleness sensitivity (ESPN play age vs quote time)", H]
for v, d in m['state_staleness_sensitivity'].items():
    out.append(f"<!-- {v} play age quantiles {d['play_age_s_quantiles_all_rows']} ; rows with play newer than quote time: {d['rows_with_play_newer_than_quote_time(age<0)']} -->")
    out.append(line(f'{v} play age<=120s', d['headline_play_age_le_120s'])); out.append(line(f'{v} play age>120s', d['headline_play_age_gt_120s']))
out += ["", "## B_att_all by quote age (S2, excl degenerate): shows look-ahead from stale quotes", H]
for k, d in m['B_att_all_by_quote_age_S2_excl_degenerate'].items():
    for mk, s in d.items(): out.append(line(f'age {k} {mk}', s))
out += ["", f"overlap: {json.dumps(m['overlap'])}", f"attachments: {json.dumps(m['attachments'])}", f"skips: {json.dumps(m['skips'])}", "", "## Games", "| event | game | start_utc | final H-A | capture rows | rows A | rows B<=180 |", "|---|---|---|---|---|---|---|"]
for e, g in m['games'].items():
    out.append(f"| {e} | {g['short']} | {g['start_utc']} | {g.get('final_home_away')} | {g['cap_rows']} | {g['rows_A_batch_aligned']} | {g['rows_B_att_le180']} |")
(D / 'summary.md').write_text('\n'.join(out) + '\n')
print('ok')
