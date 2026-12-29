#!/usr/bin/env python3
"""Measure per-leg edge inputs for the growth sims from EXISTING read-only leg files.
Inputs: ../edge_hunt_2026-11-22/legs_{nfl,nba,nhl}.json (last pregame Kalshi ladder quote <=6h, settled via public API).
Outputs: edges_measured.json. No DB writes, no network, no orders."""
import json, math, collections, os, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'edge_hunt_2026-11-22')
FEE = lambda p: 0.07 * p * (1 - p)
PROPS = ('PROP:player_pass_yds', 'PROP:player_reception_yds', 'PROP:player_receptions', 'PROP:player_rush_yds')

def stats(legs, label):
    if not legs: return None
    by_g = collections.defaultdict(list)
    for l in legs: by_g[l['event'].split('-')[1] if '-' in l['event'] else l['event']].append(l)
    # cluster by game code (event suffix, e.g. 26NOV22MINSF)
    n = len(legs); hit = sum(l['hit'] for l in legs) / n
    cost = [l['ask'] + FEE(l['ask']) for l in legs]
    d = [l['hit'] - c for l, c in zip(legs, cost)]
    mean = sum(d) / n
    # game-clustered SE
    gs = collections.defaultdict(float); gn = collections.Counter()
    for l, x in zip(legs, d):
        g = l['event'].split('-')[1]; gs[g] += x - mean; gn[g] += 1
    G = len(gs); se = math.sqrt(sum(v * v for v in gs.values())) / n * math.sqrt(G / max(G - 1, 1))
    roi = sum(l['hit'] for l in legs) / sum(cost) - 1
    sizes = [l['size'] for l in legs if l.get('size') is not None]
    dollars = [l['size'] * l['ask'] for l in legs if l.get('size') is not None]
    dates = collections.Counter(l['start'][:10] for l in legs)
    # per-date ROI (slate-level dispersion)
    per_date = {}
    for dt_ in sorted(dates):
        ls = [l for l in legs if l['start'][:10] == dt_]
        c = sum(l['ask'] + FEE(l['ask']) for l in ls)
        per_date[dt_] = {'n': len(ls), 'roi': round(sum(l['hit'] for l in ls) / c - 1, 4)}
    return {'label': label, 'n': n, 'games': G, 'hit': round(hit, 4), 'avg_ask': round(sum(l['ask'] for l in legs) / n, 4),
            'hit_minus_cost_pp': round(100 * mean, 2), 'se_pp': round(100 * se, 2),
            'lcb90_pp': round(100 * (mean - 1.2816 * se), 2), 'ci95_pp': [round(100 * (mean - 1.96 * se), 2), round(100 * (mean + 1.96 * se), 2)],
            'roi_at_ask_fee': round(roi, 4), 'edge_per_dollar': round(mean / (sum(cost) / n), 4),
            'median_size_contracts': round(st.median(sizes), 1) if sizes else None,
            'p25_size_contracts': round(sorted(sizes)[len(sizes) // 4], 1) if sizes else None,
            'median_size_dollars': round(st.median(dollars), 2) if dollars else None,
            'p25_size_dollars': round(sorted(dollars)[len(dollars) // 4], 2) if dollars else None,
            'per_date': per_date}

out = {}
for lg in ('nfl', 'nba', 'nhl'):
    L = [l for l in json.load(open(os.path.join(SRC, f'legs_{lg}.json'))) if l['market'].startswith('PROP:') and l['mins_before'] <= 360]
    no = [l for l in L if l['side'] == 'NO']
    out[f'{lg}_NO_90_98'] = stats([l for l in no if 0.90 <= l['ask'] < 0.98], f'{lg} NO ask 0.90-0.98')
    out[f'{lg}_NO_15_60'] = stats([l for l in no if 0.15 <= l['ask'] <= 0.60], f'{lg} NO ask 0.15-0.60 (YES/over ~40-85c)')
    if lg == 'nfl':
        out['nfl_NO_15_60_receptions'] = stats([l for l in no if 0.15 <= l['ask'] <= 0.60 and l['market'] == 'PROP:player_receptions'], 'nfl receptions NO 0.15-0.60')
        out['nfl_NO_15_60_recyds'] = stats([l for l in no if 0.15 <= l['ask'] <= 0.60 and l['market'] == 'PROP:player_reception_yds'], 'nfl rec yds NO 0.15-0.60')
        out['nfl_NO_15_40'] = stats([l for l in no if 0.15 <= l['ask'] < 0.40], 'nfl NO 0.15-0.40')
        out['nfl_NO_40_60'] = stats([l for l in no if 0.40 <= l['ask'] <= 0.60], 'nfl NO 0.40-0.60')
        # discovery / holdout split matching P4 (Nov 13)
        out['nfl_NO_15_60_disc'] = stats([l for l in no if 0.15 <= l['ask'] <= 0.60 and l['start'] < '2026-11-13'], 'nfl NO 0.15-0.60 start<Nov13')
        out['nfl_NO_15_60_hold'] = stats([l for l in no if 0.15 <= l['ask'] <= 0.60 and l['start'] >= '2026-11-13'], 'nfl NO 0.15-0.60 start>=Nov13')
        out['nfl_YES_40_85'] = stats([l for l in L if l['side'] == 'YES' and 0.40 <= l['ask'] <= 0.85], 'nfl YES ask 0.40-0.85 (taker over)')
json.dump(out, open(os.path.join(HERE, 'edges_measured.json'), 'w'), indent=1)
for k, v in out.items():
    if v: print(k.ljust(26), {kk: vv for kk, vv in v.items() if kk not in ('per_date', 'label')})
