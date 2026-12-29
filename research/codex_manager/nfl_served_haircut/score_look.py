#!/usr/bin/env python3
"""Pre-registered scorer: NFL served-path hit - Kalshi ask, by side and family (Dec 6-7 2026 forward sample).
Frozen before any outcome exists. DO NOT RUN on real data before 2026-12-08 08:00 PT. See PREREG_LOOK.md.
Usage: python3 score_look.py [--kleg research/mass_search/data/k_legs.parquet] [--days 2026-12-06,2026-12-07] [--out OUT.json]
"""
import argparse, json, math
import numpy as np, pandas as pd

SEED, B, P_MIN, MIN_GAMES = 20261207, 2000, 0.80, 25
FAMS = ['player_receptions', 'player_reception_yds', 'player_rush_yds', 'player_pass_yds']


def cluster_boot(vals, clusters, seed=SEED, b=B):
    vals = np.asarray(vals, float); cl = pd.factorize(np.asarray(clusters))[0]
    k = cl.max() + 1
    sums = np.bincount(cl, weights=vals, minlength=k); cnt = np.bincount(cl, minlength=k).astype(float)
    rng = np.random.default_rng(seed); idx = rng.integers(0, k, size=(b, k))
    est = sums[idx].sum(1) / cnt[idx].sum(1)
    return float(vals.mean()), [float(np.percentile(est, 2.5)), float(np.percentile(est, 97.5))]


def cell(df):
    if len(df) == 0:
        return dict(n=0, games=0)
    e, ci = cluster_boot(df['y'] - df['ask'], df['event_id'])
    ep, cip = cluster_boot(df['y'] - df['p_pre'], df['event_id'])
    return dict(n=int(len(df)), games=int(df['event_id'].nunique()), hit=float(df['y'].mean()), mean_ask=float(df['ask'].mean()),
                mean_p_pre=float(df['p_pre'].mean()), hit_minus_ask=e, hit_minus_ask_ci=ci, hit_minus_p=ep, hit_minus_p_ci=cip)


def score(k, days):
    d = k[(k['league'].astype(str).str.lower() == 'nfl') & (k['day'].astype(str).isin(days))].copy()
    d = d.dropna(subset=['ask', 'y', 'model_p_raw']); d['p_pre'] = d['model_p_raw']
    hi = d[d['p_pre'] >= P_MIN]
    prim = cell(hi[hi['side'] == 'yes'])
    out = dict(sample_id='NFL-SERVED-ASK-DEC6-7', primary_yes_p80=prim, descriptive={}, p_min=P_MIN, min_games=MIN_GAMES)
    for side in ('yes', 'no'):
        for fam in FAMS + ['other']:
            m = hi['side'] == side
            m &= hi['family'].isin(FAMS[:]) & (hi['family'] == fam) if fam != 'other' else ~hi['family'].isin(FAMS)
            out['descriptive'][f'{side}|{fam}'] = cell(hi[m])
    out['descriptive']['both_sides_p80'] = cell(hi)
    post = d[(d['p_pre'] - 0.02) >= P_MIN]; out['descriptive']['post_haircut_p80'] = cell(post)
    if prim['n'] == 0:
        v = 'NO_DATA'
    elif prim['games'] < MIN_GAMES:
        v = 'INSUFFICIENT_GAMES'
    elif prim['hit_minus_ask_ci'][1] < 0:
        v = 'KEEP_RULE_YES_BELOW_ASK'
    elif prim['hit_minus_ask_ci'][0] > 0:
        v = 'NO_RULE_EDGE_CLAIMED'
    else:
        v = 'NO_RULE_CI_INCLUDES_0'
    out['verdict'] = v
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--kleg', default='research/mass_search/data/k_legs.parquet')
    ap.add_argument('--days', default='2026-12-06,2026-12-07'); ap.add_argument('--out')
    a = ap.parse_args(); r = score(pd.read_parquet(a.kleg), a.days.split(','))
    s = json.dumps(r, indent=1, default=float); print(s)
    if a.out: open(a.out, 'w').write(s)
