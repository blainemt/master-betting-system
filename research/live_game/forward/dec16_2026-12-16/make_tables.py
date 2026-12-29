#!/usr/bin/env python3
"""Render markdown tables from dec16_metrics.json (for NOTES)."""
import json
from pathlib import Path
d = json.loads((Path(__file__).resolve().parent / 'dec16_metrics.json').read_text())
R = d['results']
def ci(s, k): return f"[{s[k][0]:+.4f}, {s[k][1]:+.4f}]" if k in s else 'n/a'
def row(lbl, s):
    if not s.get('rows'): return f"| {lbl} | 0 | 0 | | | | | |"
    return (f"| {lbl} | {s['rows']:,} | {s['games']} | {s['hit_rate_all']:.3f} | {s['mean_model']:.3f} | {s['mean_ask']:.3f} | "
            f"{s['brier_model_minus_ask']:+.4f} {ci(s,'brier_diff_ci90')} | {s['logloss_model_minus_ask']:+.4f} {ci(s,'logloss_diff_ci90')} |")
def prow(lbl, s):
    if not s.get('rows'): return f"| {lbl} | 0 | | |"
    pr = s['paper_rule']; pl = pr.get('pl_per_1_contract_before_fees')
    c = f"[{pr['pl_ci90'][0]:+.4f}, {pr['pl_ci90'][1]:+.4f}]" if 'pl_ci90' in pr else 'n/a'
    return f"| {lbl} | {pr['picks']:,} | {'n/a' if pl is None else f'{pl:+.4f}'} | {c} |"
H = "| sample | n rows | games | hit | mean model | mean ask | Brier diff [90%] | log loss diff [90%] |\n|---|---:|---:|---:|---:|---:|---|---|"
groups = [('Prior 74 (reconstructed)', 'prior_74_reconstructed'), ('NEW Dec 16, SPREAD/TOTAL', 'new_dec16_spread_total'),
          ('NEW Dec 16, SPREAD/TOTAL + ML', 'new_dec16_incl_ml'), ('Combined 87, SPREAD/TOTAL + prior ML (morning market mix)', 'combined_87_spread_total_plus_prior_ml'),
          ('Combined 87, incl. Dec 16 ML', 'combined_87_incl_dec16_ml')]
print('### Headline (both sides, excl. degenerate)\n'); print(H)
for lbl, k in groups: print(row(lbl, R[k]['headline_excl_degenerate']))
print('\n### Pre-declared slices\n')
for lbl, k in groups[1:]:
    print(f'**{lbl}**\n'); print(H)
    for sl, name in [('SPREAD_excl_degenerate','SPREAD'),('TOTAL_excl_degenerate','TOTAL'),('ML_excl_degenerate','ML'),('ask_ge_0.75_excl_degenerate','ask >= 0.75'),
                     ('time_Q1_excl_degenerate','Q1'),('time_Q2_excl_degenerate','Q2'),('time_Q3_excl_degenerate','Q3'),('time_Q4_12_6_excl_degenerate','Q4 12-6'),
                     ('time_Q4_6_3_excl_degenerate','Q4 6-3'),('time_Q4_3_1_excl_degenerate','Q4 3-1'),('time_Q4_1_0_excl_degenerate','Q4 1-0'),('time_OT_excl_degenerate','OT')]:
        print(row(name, R[k][sl]))
    print()
print('### ML slice detail\n'); print(H)
print(row('ML prior (master, 34 games)', R['prior_74_reconstructed']['ML_excl_degenerate']))
print(row('ML Dec 16 candle grid (13 games, both tickers x both sides)', R['ml_dec16_candle_only']['headline_excl_degenerate']))
print(row('ML prior + Dec 16', R['ml_prior_master_plus_dec16_candle']['headline_excl_degenerate']))
print('\n### Frozen paper rule (model >= ask + 0.03), P/L per $1 contract before fees\n')
print('| sample / slice | picks | P/L per $1 | 90% CI |\n|---|---:|---:|---|')
for lbl, k in groups:
    for sl, name in [('headline_excl_degenerate','all'),('SPREAD_excl_degenerate','SPREAD'),('TOTAL_excl_degenerate','TOTAL'),('ML_excl_degenerate','ML'),('ask_ge_0.75_excl_degenerate','ask>=0.75')]:
        print(prow(f'{lbl}: {name}', R[k][sl]))
