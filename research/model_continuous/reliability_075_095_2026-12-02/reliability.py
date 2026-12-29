#!/usr/bin/env python3
"""Reliability table for served model_p in 0.75-0.95 (paper only, descriptive, exposed).

Universe: research/mass_search/data/k_legs.parquet.
Filters: settled win/loss only (voids already excluded by the builder), unique (ticker, side),
exclude saturated raw p (model_p_raw >= 0.999 or <= 0.001), require finite served model_p
and ask in (0, 1). Windows: main Nov 6-27 (Holm family), barred Nov 28-29 (shown separately),
forward after Nov 29 if any settled model_p+outcome rows exist (none found).

Served model_p in this parquet is models.serve_cap.serve_p_or_nan(raw): missing if raw <= 0.05
or raw >= 0.95, otherwise the raw value. It is NOT cap_served_p (the [0.01, 0.99] clamp).
model_p_saturated is True iff served p is NaN. Primary cells bin served model_p. Raw-p results
are reported where they differ (the unserved 0.95-0.999 tail).

Formal cells (Holm family, main window only): league in {NBA, NHL} x family x side x bin.
NFL is scored as a labelled supplementary grid (same bins, not in the Holm family).
NCAAB is not in k_legs.

Bins (served p): [0.75,0.80), [0.80,0.85), [0.85,0.90), [0.90,0.95), pooled [0.75,0.95), >=0.80.
Game-clustered bootstrap, 2000 draws, seed 20261203. THIN if n_games < 30.

Do not edit NBA predict, candidate-builder, cal_prob, frozen scripts, or live DBs/daemons.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
KLEGS = ROOT / 'research' / 'mass_search' / 'data' / 'k_legs.parquet'
LEDGER_DIR = ROOT / 'research' / 'model_continuous'
sys.path.insert(0, str(LEDGER_DIR))

SEED = 20261203
B = 2000
SAT_LO, SAT_HI = 0.001, 0.999
MAIN = ('2026-11-06', '2026-11-27')
BARRED = ('2026-11-28', '2026-11-29')
SAMPLE = 'klegs_reliability_075_095_nov6_27'
ROUND = 'reliability_075_095_20261202'
FORMAL_LEAGUES = ('nba', 'nhl')
SUPP_LEAGUES = ('nfl',)
SIDES = ('yes', 'no')
BINS = [
    ('0.75-0.80', 0.75, 0.80, 'right_open'),
    ('0.80-0.85', 0.80, 0.85, 'right_open'),
    ('0.85-0.90', 0.85, 0.90, 'right_open'),
    ('0.90-0.95', 0.90, 0.95, 'right_open'),
    ('0.75-0.95', 0.75, 0.95, 'right_open'),
    ('>=0.80', 0.80, None, 'lower'),
]
FAM_LABEL = {
    'player_threes': '3PM/threes',
    'player_points': 'points',
    'player_rebounds': 'rebounds',
    'player_assists': 'assists',
    'player_points_rebounds_assists': 'PRA',
    'player_pass_yds': 'pass_yds',
    'player_receptions': 'receptions',
    'player_reception_yds': 'rec_yds',
    'player_rush_yds': 'rush_yds',
    'SPREAD': 'spread',
    'TOTAL': 'total',
}


def in_bin(p, lo, hi, kind):
    if kind == 'lower':
        return p >= lo
    return (p >= lo) & (p < hi)


def load_universe():
    raw = pd.read_parquet(KLEGS)
    notes = {
        'k_legs_rows': int(len(raw)),
        'k_legs_days': sorted(raw.day.unique().tolist()),
        'ticker_side_dups': int(raw.duplicated(['ticker', 'side']).sum()),
        'y_values': {int(k): int(v) for k, v in raw.y.value_counts().to_dict().items()},
        'leagues': raw.league.value_counts().to_dict(),
        'ncaab_present': bool((raw.league.str.lower() == 'ncaab').any()) if 'league' in raw else False,
        'model_p_null': int(raw.model_p.isna().sum()),
        'model_p_saturated_flag': int(raw.model_p_saturated.fillna(False).sum()),
        'raw_sat_999_001': int(((raw.model_p_raw >= SAT_HI) | (raw.model_p_raw <= SAT_LO)).sum()),
        'ask_missing_or_not_open': int((~(raw.ask > 0) | ~(raw.ask < 1)).sum()),
        'max_day': str(raw.day.max()),
        'served_p_min_max_nonnull': (
            None if raw.model_p.notna().sum() == 0
            else [float(raw.model_p.min()), float(raw.model_p.max())]
        ),
    }
    if notes['ticker_side_dups']:
        raw = raw.drop_duplicates(['ticker', 'side'], keep='first')
    sat = (raw.model_p_raw >= SAT_HI) | (raw.model_p_raw <= SAT_LO)
    u = raw.loc[~sat].copy()
    notes['after_raw_sat_exclude'] = int(len(u))
    u = u[np.isfinite(u.model_p.to_numpy(dtype=float))].copy()
    notes['after_served_finite'] = int(len(u))
    u = u[(u.ask > 0) & (u.ask < 1)].copy()
    notes['after_ask_open'] = int(len(u))
    u['league'] = u.league.str.lower()
    u['side'] = u.side.str.lower()
    u['family'] = u.family.astype(str)
    u['p_pts'] = 100.0 * (u.y - u.model_p)
    u['ask_pts'] = 100.0 * (u.y - u.ask)
    return raw, u, notes


def families_for(u, leagues):
    out = {}
    for lg in leagues:
        out[lg] = sorted(u.loc[u.league == lg, 'family'].unique().tolist())
    return out


def boot_metrics(S, pcol, seed=SEED, B=B):
    """Game-clustered bootstrap of hit, mean p, mean ask, diffs, shrink factors."""
    n = int(len(S))
    n_games = int(S.game.nunique())
    n_days = int(S.day.nunique())
    if n == 0:
        return dict(n=0, n_games=0, n_days=0, n_ask=0, thin=True, ci_ok=False)
    hit = float(S.y.mean())
    mp = float(S[pcol].mean())
    ak = float(S.ask.mean())
    n_ask = int(S.ask.notna().sum())
    rec = dict(
        n=n, n_games=n_games, n_days=n_days, n_ask=n_ask,
        mean_model_p=mp, hit=hit, hit_minus_p=hit - mp,
        hit_minus_p_pts=100.0 * (hit - mp),
        mean_ask=ak, hit_minus_ask=hit - ak,
        hit_minus_ask_pts=100.0 * (hit - ak),
        thin=bool(n_games < 30),
    )
    # Multiplicative shrink and blend weight from the point estimates.
    rec['mult'] = (hit / mp) if mp > 0 else None
    denom = mp - ak
    rec['w'] = ((hit - ak) / denom) if abs(denom) > 1e-12 else None
    rec['mean_padj_w'] = (ak + rec['w'] * (mp - ak)) if rec['w'] is not None else None
    rec['mean_padj_mult'] = (rec['mult'] * mp) if rec['mult'] is not None else None
    # p_adj at a nominal 0.80, using the cell's mean ask for the blend.
    rec['padj_mult_at_080'] = (rec['mult'] * 0.80) if rec['mult'] is not None else None
    rec['padj_w_at_080'] = (ak + rec['w'] * (0.80 - ak)) if rec['w'] is not None else None
    rec['honest_floor_mult'] = (0.80 / rec['mult']) if rec['mult'] not in (None, 0) else None

    if n_games < 2:
        rec['ci_ok'] = False
        return rec

    g = S.groupby('game', sort=False).agg(
        n=('y', 'size'), ysum=('y', 'sum'), psum=(pcol, 'sum'), asum=('ask', 'sum')
    )
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), size=(B, len(g)))
    nn = g.n.values[idx].sum(1)
    # nn is always > 0 if every game has >=1 leg
    hit_b = g.ysum.values[idx].sum(1) / nn
    mp_b = g.psum.values[idx].sum(1) / nn
    ak_b = g.asum.values[idx].sum(1) / nn
    d_p = 100.0 * (hit_b - mp_b)
    d_a = 100.0 * (hit_b - ak_b)
    mult_b = np.divide(hit_b, mp_b, out=np.full_like(hit_b, np.nan), where=mp_b > 0)
    den_b = mp_b - ak_b
    w_b = np.divide(hit_b - ak_b, den_b, out=np.full_like(hit_b, np.nan), where=np.abs(den_b) > 1e-12)

    def ci(arr, est):
        arr = arr[np.isfinite(arr)]
        if len(arr) < 50:
            return None
        lo, hi = (float(x) for x in np.percentile(arr, [2.5, 97.5]))
        if not (lo < est < hi):
            # Degenerate or estimate on the boundary: still report the percentile
            # interval, but mark it unusable for the ledger (must strictly contain).
            return [lo, hi, False]
        return [lo, hi, True]

    c_p = ci(d_p, rec['hit_minus_p_pts'])
    c_a = ci(d_a, rec['hit_minus_ask_pts'])
    rec['ci_hit_minus_p_pts'] = None if c_p is None else [c_p[0], c_p[1]]
    rec['ci_hit_minus_p_ok'] = bool(c_p and c_p[2])
    rec['ci_hit_minus_ask_pts'] = None if c_a is None else [c_a[0], c_a[1]]
    rec['ci_hit_minus_ask_ok'] = bool(c_a and c_a[2])
    if rec['mult'] is not None:
        c_m = ci(mult_b, rec['mult'])
        rec['ci_mult'] = None if c_m is None else [c_m[0], c_m[1]]
        rec['ci_mult_ok'] = bool(c_m and c_m[2])
    else:
        rec['ci_mult'] = None
        rec['ci_mult_ok'] = False
    if rec['w'] is not None:
        c_w = ci(w_b, rec['w'])
        rec['ci_w'] = None if c_w is None else [c_w[0], c_w[1]]
        rec['ci_w_ok'] = bool(c_w and c_w[2])
    else:
        rec['ci_w'] = None
        rec['ci_w_ok'] = False
    rec['ci_ok'] = bool(rec['ci_hit_minus_p_ok'])
    # Two-sided bootstrap p for hit-mean_p = 0 (percentile, floored at 1/B).
    rec['p_hit_minus_p'] = max(
        2 * min(float((d_p >= 0).mean()), float((d_p <= 0).mean())),
        1.0 / B,
    )
    rec['p_hit_minus_ask'] = max(
        2 * min(float((d_a >= 0).mean()), float((d_a <= 0).mean())),
        1.0 / B,
    )
    return rec


def needs_shrink(rec):
    if rec.get('n', 0) == 0 or rec.get('hit_minus_p_pts') is None:
        return False
    if rec['hit_minus_p_pts'] >= -3.0:
        return False
    ci = rec.get('ci_hit_minus_p_pts')
    ci_excludes_3 = bool(ci and ci[1] < -3.0)
    n_adequate = rec.get('n_games', 0) >= 30
    return bool(ci_excludes_3 or n_adequate)


def score_grid(u, window, pcol, leagues, families, kind):
    lo_d, hi_d = window
    W = u[(u.day >= lo_d) & (u.day <= hi_d)]
    rows = []
    for lg in leagues:
        for fam in families.get(lg, []):
            for side in SIDES:
                base = W[(W.league == lg) & (W.family == fam) & (W.side == side)]
                for bname, lo, hi, bkind in BINS:
                    S = base[in_bin(base[pcol], lo, hi, bkind)]
                    rec = boot_metrics(S, pcol)
                    rec.update(
                        window=f'{lo_d}_{hi_d}',
                        window_label=('main' if window == MAIN else 'barred' if window == BARRED else 'other'),
                        kind=kind,
                        league=lg,
                        family=fam,
                        family_label=FAM_LABEL.get(fam, fam),
                        side=side,
                        bin=bname,
                        cell=f'{lg}|{fam}|{side}|{bname}',
                        formal=bool(lg in FORMAL_LEAGUES and kind == 'served' and window == MAIN),
                    )
                    rec['shrink_qualified'] = needs_shrink(rec)
                    rec['hit_ge_080'] = (rec['hit'] >= 0.80) if rec.get('n', 0) else False
                    rec['mean_p_ge_080'] = (rec.get('mean_model_p') or 0) >= 0.80 if rec.get('n', 0) else False
                    # After shrink, mean p_adj equals hit (MOM). "calibrated p >= 0.80 after shrink
                    # AND hit >= 0.80" is therefore hit >= 0.80. Also flag whether the 0.80 floor
                    # itself stays honest (p_adj at 0.80 >= 0.80).
                    if rec.get('n', 0) and rec['shrink_qualified'] and rec.get('mult') is not None:
                        rec['pass_80_after_shrink_mean'] = bool(rec['hit'] >= 0.80)
                        rec['floor_080_stays_honest_mult'] = bool(rec['padj_mult_at_080'] >= 0.80)
                        rec['floor_080_stays_honest_w'] = (
                            rec['padj_w_at_080'] >= 0.80 if rec['padj_w_at_080'] is not None else None
                        )
                    elif rec.get('n', 0) and not rec['shrink_qualified']:
                        rec['pass_80_after_shrink_mean'] = bool(rec['hit'] >= 0.80 and rec.get('mean_model_p', 0) >= 0.80)
                        rec['floor_080_stays_honest_mult'] = bool(
                            rec.get('padj_mult_at_080') is not None and rec['padj_mult_at_080'] >= 0.80
                        )
                        rec['floor_080_stays_honest_w'] = (
                            rec['padj_w_at_080'] >= 0.80 if rec['padj_w_at_080'] is not None else None
                        )
                    else:
                        rec['pass_80_after_shrink_mean'] = False
                        rec['floor_080_stays_honest_mult'] = False
                        rec['floor_080_stays_honest_w'] = None
                    rows.append(rec)
    return pd.DataFrame(rows), W


def score_summaries(u, window, pcol):
    """Descriptive aggregates (not in the Holm family): league x side x bin, and all x side x bin."""
    lo_d, hi_d = window
    W = u[(u.day >= lo_d) & (u.day <= hi_d)]
    rows = []
    groups = [('all', W)]
    for lg in sorted(W.league.unique()):
        groups.append((lg, W[W.league == lg]))
    for lg, G in groups:
        for side in SIDES:
            for bname, lo, hi, bkind in BINS:
                S = G[(G.side == side) & in_bin(G[pcol], lo, hi, bkind)]
                rec = boot_metrics(S, pcol)
                rec.update(
                    window=f'{lo_d}_{hi_d}',
                    window_label=('main' if window == MAIN else 'barred' if window == BARRED else 'other'),
                    kind='served_summary',
                    league=lg,
                    family='*',
                    family_label='all families',
                    side=side,
                    bin=bname,
                    cell=f'SUMMARY:{lg}|*|{side}|{bname}',
                    formal=False,
                )
                rec['shrink_qualified'] = needs_shrink(rec)
                rec['hit_ge_080'] = (rec['hit'] >= 0.80) if rec.get('n', 0) else False
                if rec.get('n', 0) and rec.get('mult') is not None:
                    rec['pass_80_after_shrink_mean'] = bool(rec['hit'] >= 0.80)
                    rec['floor_080_stays_honest_mult'] = bool(rec['padj_mult_at_080'] >= 0.80)
                    rec['floor_080_stays_honest_w'] = (
                        rec['padj_w_at_080'] >= 0.80 if rec['padj_w_at_080'] is not None else None
                    )
                else:
                    rec['pass_80_after_shrink_mean'] = False
                    rec['floor_080_stays_honest_mult'] = False
                    rec['floor_080_stays_honest_w'] = None
                rows.append(rec)
    return pd.DataFrame(rows)


def score_raw_tail(raw_all, window):
    """Unserved tail: raw p in [0.95, 0.999), same exclusions otherwise. Descriptive only."""
    lo_d, hi_d = window
    sat = (raw_all.model_p_raw >= SAT_HI) | (raw_all.model_p_raw <= SAT_LO)
    T = raw_all.loc[~sat].copy()
    T['league'] = T.league.str.lower()
    T['side'] = T.side.str.lower()
    T = T[(T.day >= lo_d) & (T.day <= hi_d)]
    T = T[(T.ask > 0) & (T.ask < 1)]
    T = T[(T.model_p_raw >= 0.95) & (T.model_p_raw < SAT_HI)]
    rows = []
    # overall and league x family x side
    rec = boot_metrics(T, 'model_p_raw')
    rec.update(
        window=f'{lo_d}_{hi_d}',
        window_label=('main' if window == MAIN else 'barred' if window == BARRED else 'other'),
        kind='raw_tail_0.95_0.999',
        league='all', family='*', family_label='all families',
        side='*', bin='0.95-0.999', cell='RAWTAIL:all|*|*|0.95-0.999', formal=False,
        shrink_qualified=needs_shrink(rec),
    )
    rows.append(rec)
    for (lg, fam, side), S in T.groupby(['league', 'family', 'side'], sort=True):
        rec = boot_metrics(S, 'model_p_raw')
        rec.update(
            window=f'{lo_d}_{hi_d}',
            window_label=('main' if window == MAIN else 'barred' if window == BARRED else 'other'),
            kind='raw_tail_0.95_0.999',
            league=lg, family=fam, family_label=FAM_LABEL.get(fam, fam),
            side=side, bin='0.95-0.999',
            cell=f'RAWTAIL:{lg}|{fam}|{side}|0.95-0.999', formal=False,
            shrink_qualified=needs_shrink(rec),
        )
        rows.append(rec)
    return pd.DataFrame(rows), T


def holm(ps):
    o = sorted(range(len(ps)), key=lambda i: ps[i])
    out = [0.0] * len(ps)
    run = 0.0
    for k, i in enumerate(o):
        run = max(run, min(1.0, (len(ps) - k) * ps[i]))
        out[i] = run
    return out


def main():
    raw, u, notes = load_universe()
    fam_formal = families_for(u, FORMAL_LEAGUES)
    fam_supp = families_for(u, SUPP_LEAGUES)

    formal_main, Wmain = score_grid(u, MAIN, 'model_p', FORMAL_LEAGUES, fam_formal, 'served')
    formal_barred, Wbar = score_grid(u, BARRED, 'model_p', FORMAL_LEAGUES, fam_formal, 'served')
    nfl_main, _ = score_grid(u, MAIN, 'model_p', SUPP_LEAGUES, fam_supp, 'served_nfl')
    nfl_barred, _ = score_grid(u, BARRED, 'model_p', SUPP_LEAGUES, fam_supp, 'served_nfl')
    summ_main = score_summaries(u, MAIN, 'model_p')
    summ_barred = score_summaries(u, BARRED, 'model_p')
    tail_main, Tmain = score_raw_tail(raw, MAIN)
    tail_barred, Tbar = score_raw_tail(raw, BARRED)

    # Holm on the formal main-window family: every pre-listed cell, missing as p=1.
    pvals = []
    for _, r in formal_main.iterrows():
        if r.n == 0 or not r.ci_ok or pd.isna(r.get('p_hit_minus_p')):
            pvals.append(1.0)
        else:
            pvals.append(float(r.p_hit_minus_p))
    formal_main = formal_main.copy()
    formal_main['holm_p'] = holm(pvals)
    formal_main['holm_reject'] = (formal_main['holm_p'] <= 0.05) & (formal_main['n'] > 0) & (formal_main['ci_ok'].fillna(False))

    all_rows = pd.concat(
        [formal_main, formal_barred, nfl_main, nfl_barred, summ_main, summ_barred, tail_main, tail_barred],
        ignore_index=True,
    )
    # Stable column order
    front = [
        'kind', 'formal', 'window_label', 'window', 'league', 'family', 'family_label', 'side', 'bin', 'cell',
        'n', 'n_games', 'n_days', 'n_ask', 'thin',
        'mean_model_p', 'hit', 'hit_minus_p', 'hit_minus_p_pts', 'ci_hit_minus_p_pts', 'ci_hit_minus_p_ok',
        'mean_ask', 'hit_minus_ask', 'hit_minus_ask_pts', 'ci_hit_minus_ask_pts', 'ci_hit_minus_ask_ok',
        'p_hit_minus_p', 'p_hit_minus_ask', 'holm_p', 'holm_reject',
        'shrink_qualified', 'w', 'ci_w', 'ci_w_ok', 'mult', 'ci_mult', 'ci_mult_ok',
        'mean_padj_w', 'mean_padj_mult', 'padj_mult_at_080', 'padj_w_at_080', 'honest_floor_mult',
        'hit_ge_080', 'mean_p_ge_080', 'pass_80_after_shrink_mean', 'floor_080_stays_honest_mult', 'floor_080_stays_honest_w',
        'ci_ok',
    ]
    cols = [c for c in front if c in all_rows.columns] + [c for c in all_rows.columns if c not in front]
    all_rows = all_rows[cols]
    all_rows.to_csv(HERE / 'results.csv', index=False)

    # Shrink subset for convenience
    shrink = all_rows[all_rows.shrink_qualified.fillna(False) & (all_rows.window_label == 'main')].copy()
    shrink.to_csv(HERE / 'shrink_factors.csv', index=False)

    notes.update(
        seed=SEED, B=B,
        main_days=sorted(Wmain.day.unique().tolist()),
        main_n_days=int(Wmain.day.nunique()),
        main_n_games=int(Wmain.game.nunique()),
        main_served_075_095=int(((Wmain.model_p >= 0.75) & (Wmain.model_p < 0.95)).sum()),
        main_served_ge080=int((Wmain.model_p >= 0.80).sum()),
        barred_days=sorted(Wbar.day.unique().tolist()),
        barred_n_days=int(Wbar.day.nunique()),
        barred_n_games=int(Wbar.game.nunique()),
        formal_cells=int(len(formal_main)),
        formal_cells_nonzero=int((formal_main.n > 0).sum()),
        formal_cells_thin=int(((formal_main.n > 0) & formal_main.thin).sum()),
        formal_cells_n_games_ge30=int(((formal_main.n > 0) & (formal_main.thin == False)).sum()),
        formal_holm_reject=int(formal_main.holm_reject.sum()),
        nfl_cells=int(len(nfl_main)),
        nfl_cells_nonzero=int((nfl_main.n > 0).sum()),
        raw_tail_main_n=int(len(Tmain)),
        raw_tail_barred_n=int(len(Tbar)),
        forward='none: k_legs ends 2026-11-29; Nov 30 paper-trial grades have 0 model_p (Exp 43 candle substitute, not frozen); quote_time_log has no settled outcomes (log/ empty of parquet; a pre-tip snapshot exists but games are not graded).',
        served_definition='serve_p_or_nan: NaN if raw<=0.05 or raw>=0.95, else raw. Not cap_served_p [0.01,0.99].',
        families_formal=fam_formal,
        families_nfl=fam_supp,
    )
    (HERE / 'results_meta.json').write_text(json.dumps(notes, indent=1, default=str) + '\n')

    # Ledger registrations for the formal main family only.
    from look_ledger import register_look, render, holm_adjust
    registered = 0
    for _, r in formal_main.iterrows():
        n = int(r.n)
        if r.ci_ok and r.ci_hit_minus_p_pts is not None and r.ci_hit_minus_p_pts[0] < r.hit_minus_p_pts < r.ci_hit_minus_p_pts[1]:
            register_look(SAMPLE, ROUND, r.cell, float(r.hit_minus_p_pts),
                          [float(r.ci_hit_minus_p_pts[0]), float(r.ci_hit_minus_p_pts[1])], n)
        else:
            register_look(SAMPLE, ROUND, r.cell, None, None, n)
        registered += 1
    render()
    adj = holm_adjust(SAMPLE)
    # Keep only this round's rows for the local ledger dump.
    this = [x for x in adj if x.get('round') == ROUND]
    (HERE / 'looks.json').write_text(json.dumps(this, indent=1) + '\n')
    led = {
        'round': ROUND,
        'date': '2026-12-02',
        'sample_id': SAMPLE,
        'note': 'Descriptive reliability table on the exposed k_legs Nov 6-27 sample. Labelled exposed, not held-out. Formal family = NBA/NHL x family x side x 6 bins (72 cells). No new variants beyond the pre-listed cells. Nov 28-29 shown separately and not registered on this sample. NFL and raw-tail and summaries are descriptive supplements, not in this Holm family.',
        'n_looks_registered': registered,
        'n_reject_zero': sum(x['verdict'] == 'reject zero' for x in this),
        'n_unavailable': sum(x['verdict'] == 'unavailable' for x in this),
        'n_not_significant': sum(x['verdict'] == 'not significant' for x in this),
    }
    (LEDGER_DIR / 'look_ledger' / '2026-12-02_reliability_075_095.json').write_text(json.dumps(led, indent=1) + '\n')
    print(json.dumps({k: notes[k] for k in (
        'k_legs_rows', 'after_raw_sat_exclude', 'after_served_finite', 'main_n_days', 'main_n_games',
        'main_served_075_095', 'main_served_ge080', 'formal_cells', 'formal_cells_nonzero',
        'formal_cells_n_games_ge30', 'formal_holm_reject', 'raw_tail_main_n', 'forward',
    )}, indent=1))
    print('registered', registered, 'ledger reject', led['n_reject_zero'], 'unavailable', led['n_unavailable'])


if __name__ == '__main__':
    main()
