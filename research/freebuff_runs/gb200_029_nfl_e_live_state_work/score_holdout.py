#!/usr/bin/env python3
"""GB200-029 NFL E_live_state: ONE-TIME holdout scoring (ET dates >= 2026-12-28).

Scores the frozen state rules exactly as written on the untouched holdout
(2026-12-28..29 capture: 1 NFL game, NYG @ DET). No tuning here.
"""
import json, os, math
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
s = pd.read_parquet(f'{HERE}/panel_states.parquet')
s = s[(s['y'] >= 0) & (s['period'] >= 1)].copy()
hold = s[s['is_holdout'] == 1].copy().sort_values(['event_id', 'fetched_at']).reset_index(drop=True)
print('holdout states', len(hold), 'events', hold['event_id'].nunique(),
      'dates', sorted(hold['et_date'].unique()))


def wilson_lower(k, n, z=1.6448536):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - h) / d)


def rule_mask(df, r):
    sc = r['scope']
    m = df['abs_margin'] >= r['margin_min']
    if sc == 'GAME':
        return m
    if sc == 'Q1':
        return m & (df['period'] == 1) & (df['period_clock'] <= r['sec_max'])
    if sc == 'Q2':
        return m & (df['period'] == 2) & (df['period_clock'] <= r['sec_max'])
    if sc == 'Q3':
        return m & (df['period'] == 3) & (df['period_clock'] <= r['sec_max'])
    if sc == 'Q4':
        return m & (df['period'] == 4) & (df['period_clock'] <= r['sec_max'])
    if sc == 'Q4_OT':
        return m & (df['period'] >= 4) & (df['period_clock'] <= r['sec_max'])
    if sc == 'H1':
        return m & (df['period'] <= 2) & (df['rem_half'] <= r['sec_max'])
    if sc == 'H2':
        return m & (df['period'] >= 3) & (df['reg_clock'] <= r['sec_max'])
    raise ValueError(sc)


frozen = json.load(open(f'{HERE}/results/frozen_rules.json'))

results = []
for fam, key in [('state_97', 'rules_97'), ('band_80_95', 'rules_band')]:
    for r in frozen[key]:
        sub = hold[rule_mask(hold, r)]
        n = len(sub); hits = int(sub['y'].sum()) if n else 0
        hit = (hits / n) if n else None
        first = sub.sort_values(['event_id', 'fetched_at']).groupby('event_id', sort=False).head(1)
        gn = len(first); ghits = int(first['y'].sum()) if gn else 0
        ghit = (ghits / gn) if gn else None
        if fam == 'state_97':
            if gn < 5:
                verdict = 'INCONCLUSIVE' if (n == 0 or hit >= 0.90) else 'NOT CONFIRMED'
            else:
                verdict = 'CONFIRMED' if (hit >= 0.97 and ghit >= 0.97) else 'NOT CONFIRMED'
        else:
            if gn < 5:
                verdict = 'INCONCLUSIVE' if (n == 0 or hit >= 0.70) else 'NOT CONFIRMED'
            else:
                verdict = 'CONFIRMED' if (hit >= 0.80 and ghit >= 0.70) else 'NOT CONFIRMED'
        results.append(dict(
            family=fam, rule=r['rule'], scope=r['scope'], margin_min=r['margin_min'],
            sec_max=r['sec_max'],
            discovery_n=r['n'], discovery_hit=r['hit'],
            discovery_games=r['games'], discovery_game_hit=r['game_hit'],
            discovery_dates=r['dates'],
            discovery_folds={fn: [f.get('games'), f.get('game_hit'), f.get('hit')]
                             for fn, f in r['folds'].items()},
            holdout_n=n, holdout_hits=hits,
            holdout_hit=(round(hit, 6) if hit is not None else None),
            holdout_games=gn, holdout_game_hits=ghits,
            holdout_game_hit=(round(ghit, 6) if ghit is not None else None),
            holdout_wilson_lb_state=(None if not n else round(wilson_lower(hits, n), 6)),
            holdout_wilson_lb_game=(None if not gn else round(wilson_lower(ghits, gn), 6)),
            verdict=verdict,
        ))

print('\n--- Frozen rules on holdout ---')
for x in results:
    print(f"{x['family']:12s} {x['rule']:42s} D n={x['discovery_n']:4d} hit={x['discovery_hit']:.4f} "
          f"ghit={x['discovery_game_hit']:.4f} | H n={x['holdout_n']:3d} hit={x['holdout_hit']} "
          f"games={x['holdout_games']} ghit={x['holdout_game_hit']} -> {x['verdict']}")

# Holdout descriptive landscape
print('\nHoldout leader-win by period/margin (descriptive):')
rows_desc = []
for per in sorted(hold['period'].unique()):
    for lo, hi in [(1, 3), (4, 7), (8, 13), (14, 99)]:
        sub = hold[(hold['period'] == per) & (hold['abs_margin'] >= lo) & (hold['abs_margin'] <= hi)]
        if len(sub):
            rows_desc.append(dict(period=int(per), margin_lo=lo, margin_hi=hi, n=len(sub),
                                  hit=round(float(sub['y'].mean()), 6),
                                  games=int(sub['event_id'].nunique())))
for x in rows_desc:
    print(x)

out = dict(
    holdout_dates=sorted(hold['et_date'].unique().tolist()),
    holdout_events=sorted(hold['event_id'].unique().tolist()),
    holdout_games=int(hold['event_id'].nunique()),
    holdout_states=int(len(hold)),
    holdout_leader_win_overall=round(float(hold['y'].mean()), 6),
    holdout_final_by_event={
        str(e): dict(games=1, states=int(len(g)),
                     final_winner=str(g['final_winner'].iloc[0]),
                     leader_win=round(float(g['y'].mean()), 6))
        for e, g in hold.groupby('event_id')
    },
    frozen_rule_results=results,
    holdout_descriptive_cells=rows_desc,
)
json.dump(out, open(f'{HERE}/results/holdout_results.json', 'w'), indent=1)
print('\nsaved results/holdout_results.json')
