#!/usr/bin/env python3
"""GB200-026-R3 NFL B_nearlocks refill pass 3: frozen-rule holdout scoring (once).

Lightweight local script. Reads frozen_manifest_refill3.json written by the
discovery scan, scores frozen NEW real-leg candidates (near-lock + 80-95 band)
and frozen NEW live-state rules once on untouched holdout rows (placed/dated
>= 2026-12-28), and writes per-slate near-lock counts for both splits.
Does not tune anything.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

WORK = Path(__file__).resolve().parent
ROOT = WORK.parents[2]
INPUTS = ROOT / 'research/gb200_zero_miss/inputs'
OUT = WORK / 'out'
sys.path.insert(0, str(WORK))
import refill3_atoms as A3  # noqa: E402
import refill2_atoms as A2  # noqa: E402

manifest = json.load(open(OUT / 'frozen_manifest_refill3.json'))
line_stats = manifest['real_line_stats_frozen']

# ---------------- real legs ----------------
raw = pd.read_parquet(INPUTS / 'real_distinct_legs.parquet')
nfl = raw[raw['sport'].astype(str).str.lower() == 'nfl'].copy()
disc = A3.prepare_real3(nfl[nfl['is_holdout'] == 0].copy().reset_index(drop=True), line_stats=line_stats)
hold = A3.prepare_real3(nfl[nfl['is_holdout'] == 1].copy().reset_index(drop=True), line_stats=line_stats)
disc, hold = A3.attach_real_causal(disc, hold)


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    den = 1 + z * z / n
    ctr = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, ctr - half), min(1.0, ctr + half))


def cluster_p_one_sided(sub, key):
    if len(sub) < 2:
        return 1.0, 0
    r = sub['hit'].to_numpy(float) - sub['price'].to_numpy(float)
    n = len(r)
    mu = float(r.mean())
    gs = sub[key].to_numpy()
    u = pd.Series(r - mu).groupby(gs).sum().to_numpy()
    G = len(u)
    if G < 2:
        return 1.0, G
    var = (G / (G - 1.0)) * float(np.sum(u * u)) / (n * n)
    if var <= 1e-18:
        return (0.0 if mu > 0 else 1.0), G
    t = mu / math.sqrt(var)
    return float(stats.t.sf(t, df=G - 1)), G


def st(sub):
    n = len(sub)
    if n == 0:
        return dict(n=0, hits=0, hit=None, price=None, edge=None, wilson_lo=None,
                    wilson_hi=None, p_edge_game=None, p_edge_date=None,
                    p_edge_binom=None, p_edge_cons=None, n_games=0, n_dates=0)
    k = int(sub['hit'].sum())
    hit = k / n
    price = float(sub['price'].mean())
    wlo, whi = wilson(k, n)
    pg, ng = cluster_p_one_sided(sub, 'game_key')
    pd_, nd = cluster_p_one_sided(sub, 'placed_date')
    pb = float(stats.binom.sf(k - 1, n, min(max(price, 1e-9), 1 - 1e-9))) if k > 0 else 1.0
    return dict(n=int(n), hits=int(k), hit=round(hit, 6), price=round(price, 6),
                edge=round(hit - price, 6), wilson_lo=round(wlo, 6),
                wilson_hi=round(whi, 6), p_edge_game=round(pg, 6),
                p_edge_date=round(pd_, 6), p_edge_binom=round(pb, 6),
                p_edge_cons=round(max(pg, pd_, pb), 6), n_games=int(ng), n_dates=int(nd))


near_cands = list(manifest.get('real_candidates', []))
band_cands = list(manifest.get('real_band_candidates', []))
refs = list(manifest.get('real_reference_rules', []))
band_set = set(band_cands)
near_set = set(near_cands)
frozen_real = list(dict.fromkeys(near_cands + band_cands + refs))

rows = []
for rule in frozen_real:
    m_d = A3.resolve_rule(disc, rule, A3.REAL3_ATOMS)
    m_h = A3.resolve_rule(hold, rule, A3.REAL3_ATOMS)
    rows.append(dict(rule=rule,
                     group=('near_candidate' if rule in near_set else
                            ('band_candidate' if rule in band_set else 'reference')),
                     disc=st(disc[m_d]), hold=st(hold[m_h])))

p = np.array([(x['hold'].get('p_edge_cons') if x['hold'].get('p_edge_cons') is not None else 1.0) for x in rows], float)
m = len(p)
if m:
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rp in range(m - 1, -1, -1):
        i = order[rp]
        val = min(prev, p[i] * m / (rp + 1))
        q[i] = min(1.0, val)
        prev = val
    for i, x in enumerate(rows):
        x['hold']['q_bh_edge_holdout'] = round(float(q[i]), 6)
        x['hold']['bonf_sig_edge_holdout'] = bool(p[i] <= 0.10 / m)

for x in rows:
    h = x['hold']
    hn, hh = h['n'], h['hit']
    grp = x['group']
    if grp == 'reference':
        if hn == 0:
            verdict, reason = 'REFERENCE (no holdout rows)', 'no holdout rows'
        else:
            verdict, reason = 'REFERENCE', f"holdout n={hn} hit={None if hh is None else round(hh, 3)}"
    else:
        is_band = (grp == 'band_candidate')
        hit_thr = 0.85 if is_band else 0.97
        if hn == 0 or hn is None:
            verdict, reason = 'INCONCLUSIVE', 'no holdout rows for rule'
        elif hn < 5:
            verdict, reason = 'INCONCLUSIVE', f'holdout n={hn} too small'
        elif hn < 10:
            low_hit = 0.75 if is_band else 0.90
            low_edge = -0.05 if is_band else -0.02
            if hh < low_hit or (h['edge'] is not None and h['edge'] < low_edge):
                verdict, reason = 'NOT CONFIRMED', f"holdout n={hn} hit={hh:.3f} edge={h['edge']:+.3f}"
            else:
                verdict, reason = 'INCONCLUSIVE', f'holdout n={hn} too small; hit={hh:.3f}'
        else:
            if hh >= hit_thr and h['edge'] >= -0.01:
                verdict, reason = 'CONFIRMED', f"holdout hit={hh:.3f} >= {hit_thr} and edge={h['edge']:+.3f}"
            else:
                verdict, reason = 'NOT CONFIRMED', f"holdout hit={hh:.3f}, edge={h['edge']:+.3f}"
    x['verdict'] = verdict
    x['verdict_reason'] = reason

# per-slate near-lock counts both splits
slates = []
for split, sub in [('discovery', disc), ('holdout', hold)]:
    for d, s in sub.groupby('placed_date'):
        rec = {
            'slate_date': str(d), 'split': split, 'n_legs': int(len(s)),
            'n_games': int(s['game_key'].nunique()), 'n_tickets': int(s['ticket'].nunique()),
            'price>=0.95': int((s['price'] >= 0.95).sum()),
            'price>=0.97': int((s['price'] >= 0.97).sum()),
            'price>=0.98': int((s['price'] >= 0.98).sum()),
            'price>=0.99': int((s['price'] >= 0.99).sum()),
            'price_band[0.97,0.99)': int(((s['price'] >= 0.97) & (s['price'] < 0.99)).sum()),
            'model_p>=0.98': int((s['model_p'] >= 0.98).sum()),
            'cal_p>=0.97': int((s['cal_p'] >= 0.97).sum()),
            'live&price>=0.90': int(((s['live'] == True) & (s['price'] >= 0.90)).sum()),  # noqa: E712
            'line_low_alt&price>=0.95': int(A3.resolve_rule(s, 'line_low_alt & price>=0.95', A3.REAL3_ATOMS).sum()),
            'player_prior_hit>=0.90&price>=0.95': int(A3.resolve_rule(s, 'player_prior_hit>=0.90 & price>=0.95', A3.REAL3_ATOMS).sum()),
            'price>=0.95 & not_prop_recyds_no': int(A3.resolve_rule(s, 'price>=0.95 & not_prop_recyds_no', A3.REAL3_ATOMS).sum()),
            'prop_recyds_no & live=False': int(A3.resolve_rule(s, 'prop_recyds_no & live=False', A3.REAL3_ATOMS).sum()),
        }
        if near_cands:
            rec['top_near_cand'] = int(A3.resolve_rule(s, near_cands[0], A3.REAL3_ATOMS).sum())
        if band_cands:
            rec['top_band_cand'] = int(A3.resolve_rule(s, band_cands[0], A3.REAL3_ATOMS).sum())
        slates.append(rec)
slate_df = pd.DataFrame(slates).sort_values(['slate_date', 'split']).reset_index(drop=True)
slate_df.to_csv(OUT / 'refill3_per_slate_counts.csv', index=False)

# ---------------- live-state holdout (capture 2026-12-28; 12-29 has no NFL) ----
capture_paths = [ROOT / 'research/live_game/capture/2026-12-28.jsonl',
                 ROOT / 'research/live_game/capture/2026-12-29.jsonl']
raw_live = []
finals = {}
for pth in capture_paths:
    if not pth.exists():
        continue
    with open(pth) as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get('league') != 'nfl':
                continue
            if r.get('is_final'):
                hs, aw = r.get('home_score'), r.get('away_score')
                if hs is not None and aw is not None and hs != aw:
                    finals[str(r['event_id'])] = (int(hs), int(aw))
                continue
            if r.get('status') != 'in' or r.get('period') is None:
                continue
            if r.get('home_score') is None or r.get('away_score') is None or r.get('sec_remaining') is None:
                continue
            raw_live.append(r)
panel_h = A2.build_live_panel_from_rows(raw_live, finals)
panel_h = panel_h[(panel_h['split'] == 'holdout') & (panel_h['y'] >= 0)].copy()
panel_h = panel_h.sort_values(['event_id', 'fetched_at']).reset_index(drop=True)

live_rows = []
if len(panel_h):
    y = panel_h['y'].to_numpy(float)
    ev_codes, _ = pd.factorize(panel_h['event_id'])
    dt_codes, _ = pd.factorize(panel_h['et_date'])
    for fr in manifest.get('live_frozen_rules', []):
        spec = fr['spec']
        mask = A3.apply_live_rule3(panel_h, spec).to_numpy(bool)
        idx = np.flatnonzero(mask)
        n = len(idx)
        if n == 0:
            hrec = dict(n=0, hits=0, hit=None, games=0, game_hits=0, game_hit=None, dates=0)
        else:
            hits = int(y[idx].sum())
            ec = ev_codes[idx]
            _, pos = np.unique(ec, return_index=True)
            first_idx = idx[pos]
            gn = len(first_idx)
            ghits = int(y[first_idx].sum())
            hrec = dict(n=int(n), hits=hits, hit=round(hits / n, 6),
                        games=int(gn), game_hits=ghits, game_hit=round(ghits / gn, 6),
                        dates=int(len(np.unique(dt_codes[idx]))))
        if hrec['games'] >= 5:
            if hrec['game_hit'] is not None and hrec['game_hit'] >= 0.97:
                verdict, reason = 'CONFIRMED', f"holdout games={hrec['games']} game_hit={hrec['game_hit']:.3f}"
            else:
                verdict, reason = 'NOT CONFIRMED', f"holdout games={hrec['games']} game_hit={hrec['game_hit']}"
        else:
            verdict, reason = 'INCONCLUSIVE', f"holdout games={hrec['games']} < 5 (1 NFL game on 2026-12-28; none on 2026-12-29)"
        live_rows.append(dict(rule=fr['rule'], family=fr.get('family'), spec=spec,
                              disc_n=fr.get('disc_n'), disc_hit=fr.get('disc_hit'),
                              disc_games=fr.get('disc_games'), disc_game_hit=fr.get('disc_game_hit'),
                              hold=hrec, verdict=verdict, verdict_reason=reason))

verdict_counts_real = pd.Series([x['verdict'] for x in rows]).value_counts().to_dict() if rows else {}
verdict_counts_live = pd.Series([x['verdict'] for x in live_rows]).value_counts().to_dict() if live_rows else {}
verdict_counts_real_by_group = {
    g: pd.Series([x['verdict'] for x in rows if x['group'] == g]).value_counts().to_dict()
    for g in ['near_candidate', 'band_candidate', 'reference']
}
holdout_results = {
    'frozen_manifest_used': str(OUT / 'frozen_manifest_refill3.json'),
    'holdout_universe_real_legs': {
        'n': int(len(hold)), 'dates': sorted(hold['placed_date'].dropna().unique().tolist()),
        'games': int(hold['game_key'].nunique()), 'tickets': int(hold['ticket'].nunique()),
    },
    'holdout_universe_live': {
        'n': int(len(panel_h)),
        'n_games': int(panel_h['event_id'].nunique()) if len(panel_h) else 0,
        'dates': sorted(panel_h['et_date'].dropna().unique().tolist()) if len(panel_h) else [],
    },
    'real_legs_results': rows,
    'live_state_results': live_rows,
    'verdict_counts_real': verdict_counts_real,
    'verdict_counts_live': verdict_counts_live,
    'verdict_counts_real_by_group': verdict_counts_real_by_group,
    'kalshi_fs_holdout': 'no 2026-12-28+ holdout rows (Kalshi ends 2026-12-26; FS ends 2025-26) -> INCONCLUSIVE (no holdout coverage)',
    'per_slate_summary': {
        split: {
            'n_slates': int(len(s)),
            'mean_legs_per_slate': round(float(s['n_legs'].mean()), 2),
            'total_price>=0.95': int(s['price>=0.95'].sum()),
            'total_price>=0.97': int(s['price>=0.97'].sum()),
            'total_price>=0.98': int(s['price>=0.98'].sum()),
            'total_price>=0.99': int(s['price>=0.99'].sum()),
            'max_price>=0.97_per_slate': int(s['price>=0.97'].max()),
            'slates_with_any_price>=0.97': int((s['price>=0.97'] > 0).sum()),
            'slates_with_any_price>=0.95': int((s['price>=0.95'] > 0).sum()),
        } for split, s in slate_df.groupby('split')
    },
}
with open(OUT / 'refill3_holdout_results.json', 'w') as f:
    json.dump(holdout_results, f, indent=1, default=str)

print('REAL frozen rules scored:', len(rows), 'verdicts:', verdict_counts_real)
print('by group:', verdict_counts_real_by_group)
print('LIVE frozen rules scored:', len(live_rows), 'verdicts:', verdict_counts_live)
print('holdout real n', len(hold), 'place dates', hold['placed_date'].unique().tolist())
print('DONE')
