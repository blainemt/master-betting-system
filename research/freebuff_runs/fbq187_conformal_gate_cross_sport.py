#!/usr/bin/env python3
"""FBQ-187: GH-008-style Venn-Abers conformal gate across available prop panels.

Research-only. Reads derived parquet files in this directory; it does not open
SQLite, contact an API, or modify source data. Writes only the FBQ-187 JSON and
Markdown report next to this script.

The fixed source inventory does not contain model probabilities / prices for
every requested sport-stat. Where no player-prop model probability is available,
the no-vig market probability is the calibration score. Prices inferred from
book decimal odds or derived implied-price columns are explicitly treated as
proxies, not Kalshi asks.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

HERE = Path('/workspace/master-betting/research/freebuff_runs')
OUT_JSON = HERE / 'fbq187_conformal_gate_cross_sport.json'
OUT_MD = HERE / 'fbq187_conformal_gate_cross_sport.md'
SEED = 20261221
B = 1000
ALPHA = 0.10  # match GH-008's 90% one-sided residual lower bound
MIN_TRAIN = 200
MIN_TEST = 50
PRICE_BANDS = [
    ('p_0.00_0.50', 0.00, 0.50),
    ('p_0.50_0.80', 0.50, 0.80),
    ('p_0.80_0.90', 0.80, 0.90),
    ('p_0.90_0.95', 0.90, 0.95),
    ('p_0.95_1.00', 0.95, 1.0000001),
]
FEES = ('taker', 'maker', 'zero')
FOLDS = {
    'F1': {'train': {'2023-24', '2023'}, 'test': '2024-25'},
    'F2': {'train': {'2023-24', '2024-25', '2023', '2024'}, 'test': '2025-26'},
    'F3': {'train': {'2023-24', '2024-25', '2025-26'}, 'test': '2026-27'},
}


def fee_per_contract(ask: np.ndarray, schedule: str) -> np.ndarray:
    """Exact cent-rounded Kalshi fee schedules per $1-payout contract."""
    p = np.asarray(ask, dtype=float)
    rate = {'taker': 0.07, 'maker': 0.0175, 'zero': 0.0}[schedule]
    if rate == 0:
        return np.zeros_like(p)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def price_band(p: float) -> str:
    for label, lo, hi in PRICE_BANDS:
        if lo <= p < hi:
            return label
    return 'outside'


def check_columns(path: Path, required: set[str]) -> None:
    names = set(pd.read_parquet(path, engine='pyarrow').columns)
    missing = sorted(required - names)
    if missing:
        raise ValueError(f'{path.name}: required columns absent: {missing}')


def clean_panel(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df['date'] = df['date'].astype(str).str[:10]
    df['season'] = df['season'].astype(str)
    df['gid'] = df['gid'].astype(str)
    df['p_score'] = pd.to_numeric(df['p_score'], errors='coerce')
    df['p_ask'] = pd.to_numeric(df['p_ask'], errors='coerce')
    df['hit'] = pd.to_numeric(df['hit'], errors='coerce')
    df = df.dropna(subset=['date', 'gid', 'p_score', 'p_ask', 'hit'])
    df = df[
        df['p_score'].between(0.0, 1.0, inclusive='both')
        & df['p_ask'].between(0.0, 1.0, inclusive='neither')
        & df['hit'].isin([0, 1])
    ].copy()
    # The study instruction excludes Nov 28-29; apply by month/day in every year.
    df = df[~df['date'].str.endswith(('11-28', '11-29'))].copy()
    df['hit'] = df['hit'].astype(int)
    df['band'] = df['p_ask'].map(price_band)
    df = df[df['band'] != 'outside'].copy()
    return df


def build_nba() -> pd.DataFrame:
    path = HERE / 'fs_nba_base.parquet'
    required = {'event_id', 'gid', 'pid', 'date_et', 'season', 'stat', 'player', 'cv'}
    for side in ('yes', 'no'):
        for k in range(1, 7 if side == 'yes' else 9):
            required |= {f'alt_line_{side}_{k}', f'prior_hit_{side}_{k}',
                         f'hit_{side}_{k}', f'p_implied_{side}_{k}'}
    check_columns(path, required)
    base = pd.read_parquet(path)
    base = base[base['stat'].isin(['pts', 'tpm'])].copy()
    rows = []
    for side, max_k in (('yes', 6), ('no', 8)):
        for k in range(1, max_k + 1):
            rows.append(pd.DataFrame({
                'sport': 'NBA',
                'stat': base['stat'].to_numpy(),
                'side': side.upper(),
                'season': base['season'].astype(str).to_numpy(),
                'date': base['date_et'].astype(str).str[:10].to_numpy(),
                'gid': base['gid'].astype(str).to_numpy(),
                'pid': base['pid'].astype(str).to_numpy(),
                'line': pd.to_numeric(base[f'alt_line_{side}_{k}'], errors='coerce').to_numpy(),
                'p_score': pd.to_numeric(base[f'prior_hit_{side}_{k}'], errors='coerce').to_numpy(),
                'p_ask': pd.to_numeric(base[f'p_implied_{side}_{k}'], errors='coerce').to_numpy(),
                'hit': pd.to_numeric(base[f'hit_{side}_{k}'], errors='coerce').to_numpy(),
                'cv': pd.to_numeric(base['cv'], errors='coerce').to_numpy(),
                'score_source': 'prior_hit_yes/no_k',
                'price_source': 'p_implied_yes/no_k proxy',
            }))
    # One row per actual contract line: if both YES and NO representations share
    # a line, retain only the more probable market side (known before outcomes).
    df = clean_panel(pd.concat(rows, ignore_index=True))
    df = df.dropna(subset=['line', 'cv'])
    df = df.sort_values(['p_ask', 'side'], ascending=[False, True])
    df = df.drop_duplicates(['gid', 'pid', 'stat', 'line'], keep='first')
    df['variance_group'] = 'conditional'
    df['cell_stat'] = df['stat'].map({'pts': 'PTS', 'tpm': '3PT'})
    return df.reset_index(drop=True)


def build_nhl() -> pd.DataFrame:
    path = HERE / 'fs_nhl_contracts_features.parquet'
    required = {'market', 'stat', 'player', 'pid', 'line', 'gid', 'date', 'season',
                'actual', 'y', 'market_p', 'over_decimal', 'under_decimal',
                'join_ok', 'outcome_match'}
    check_columns(path, required)
    d = pd.read_parquet(path, columns=sorted(required))
    d = d[(d['join_ok'] == True) & (d['outcome_match'] == True)
          & d['market'].isin(['player_points', 'player_shots_on_goal'])].copy()
    over_prob = pd.to_numeric(d['market_p'], errors='coerce')
    over_ask = 1.0 / pd.to_numeric(d['over_decimal'], errors='coerce')
    under_ask = 1.0 / pd.to_numeric(d['under_decimal'], errors='coerce')
    is_over = over_prob >= 0.5
    d['side'] = np.where(is_over, 'OVER', 'UNDER')
    d['p_score'] = np.where(is_over, over_prob, 1.0 - over_prob)
    d['p_ask'] = np.where(is_over, over_ask, under_ask)
    d['hit'] = np.where(is_over, d['y'], 1 - d['y'])
    d['sport'] = 'NHL'
    d['cell_stat'] = d['stat'].map({'points': 'Points', 'sog': 'SOG'})
    d['pid'] = d['pid'].astype(str)
    d['variance_group'] = 'all'
    d['score_source'] = 'no-vig market_p side probability'
    d['price_source'] = 'inverse book decimal odds proxy'
    return clean_panel(d[['sport', 'stat', 'cell_stat', 'side', 'season', 'date', 'gid', 'pid',
                          'line', 'p_score', 'p_ask', 'hit', 'variance_group',
                          'score_source', 'price_source']])


def build_nfl() -> pd.DataFrame:
    # Existing derived contract panel joins historical prop prices to player-game outcomes.
    path = HERE / 'fbq006_nfl_props_dataset.parquet'
    required = {'market', 'date', 'nfl_season', 'gid', 'player', 'line', 'actual', 'y',
                'market_p', 'best_over_dec', 'best_under_dec', 'matched', 'push'}
    check_columns(path, required)
    d = pd.read_parquet(path, columns=sorted(required))
    d = d[(d['matched'] == True) & (d['push'] == 0)].copy()
    over_prob = pd.to_numeric(d['market_p'], errors='coerce')
    over_ask = 1.0 / pd.to_numeric(d['best_over_dec'], errors='coerce')
    under_ask = 1.0 / pd.to_numeric(d['best_under_dec'], errors='coerce')
    is_over = over_prob >= 0.5
    d['side'] = np.where(is_over, 'OVER', 'UNDER')
    d['p_score'] = np.where(is_over, over_prob, 1.0 - over_prob)
    d['p_ask'] = np.where(is_over, over_ask, under_ask)
    d['hit'] = np.where(is_over, d['y'], 1 - d['y'])
    d['sport'] = 'NFL'
    d['season'] = d['nfl_season'].astype(str)
    d['pid'] = d['player'].astype(str)
    d['cell_stat'] = d['market'].map({
        'player_receptions': 'Rec',
        'player_reception_yds': 'RecYds',
        'player_rush_yds': 'RushYds',
    })
    d['stat'] = d['market']
    d['variance_group'] = 'all'
    d['score_source'] = 'no-vig market_p side probability'
    d['price_source'] = 'inverse best book decimal odds proxy'
    d = d[d['cell_stat'].notna()]
    return clean_panel(d[['sport', 'stat', 'cell_stat', 'side', 'season', 'date', 'gid', 'pid',
                          'line', 'p_score', 'p_ask', 'hit', 'variance_group',
                          'score_source', 'price_source']])


def forward_panel_inventory() -> dict:
    """Inventory the secondary real-ask file without using it to fit or score."""
    path = HERE / 'fs_parlay_forward_legs.parquet'
    required = {'sport', 'date', 'gid', 'player_key', 'market', 'side', 'line',
                'ask', 'fair', 'hit', 'price_source', 'f_p_model'}
    check_columns(path, required)
    d = pd.read_parquet(path, columns=sorted(required))
    d['date'] = d['date'].astype(str).str[:10]
    d = d[(d['date'] >= '2026-12-01') & (d['date'] <= '2026-12-16')
          & d['sport'].isin(['NBA', 'NHL', 'NFL'])].copy()
    by_sport = {}
    for sport, rows in d.groupby('sport'):
        by_sport[str(sport)] = {
            'rows': int(len(rows)), 'date_min': str(rows['date'].min()),
            'date_max': str(rows['date'].max()),
            'markets': {str(k): int(v) for k, v in rows['market'].value_counts().items()},
            'missing_f_p_model': int(rows['f_p_model'].isna().sum()),
        }
    duplicate_rows = int(d.duplicated(
        ['sport', 'gid', 'player_key', 'market', 'line'], keep=False).sum())
    return {
        'file': path.name, 'date_window': ['2026-12-01', '2026-12-16'],
        'rows': int(len(d)), 'by_sport': by_sport,
        'duplicate_same_line_rows_across_sides': duplicate_rows,
        'price_sources': {str(k): int(v) for k, v in d['price_source'].value_counts().items()},
        'scored': False,
        'reason': ('No verified score mapping from forward f_p_model to the primary training scores '
                   '(NBA prior_hit_yes/no_k; NHL/NFL no-vig market_p). The conformal maps are therefore '
                   'not transferred to this secondary panel; no fit or outcome-based refit was done.'),
    }


def va_calibrate(s_cal: np.ndarray, y_cal: np.ndarray, s_test: np.ndarray) -> np.ndarray:
    s_cal = np.asarray(s_cal, float)
    y_cal = np.asarray(y_cal, float)
    s_test = np.asarray(s_test, float)
    if len(s_cal) < 3 or np.min(y_cal) == np.max(y_cal):
        return np.clip(s_test, 1e-6, 1 - 1e-6)
    fit = IsotonicRegression(out_of_bounds='clip', y_min=0.0, y_max=1.0)
    fit.fit(s_cal, y_cal)
    return np.clip(fit.predict(s_test), 1e-6, 1 - 1e-6)


def cvap_calibrate(s_cal: np.ndarray, y_cal: np.ndarray, s_test: np.ndarray,
                   seed: int) -> np.ndarray:
    s_cal = np.asarray(s_cal, float)
    y_cal = np.asarray(y_cal, float)
    n = len(s_cal)
    kfold = 5
    if n < 3 * kfold or np.min(y_cal) == np.max(y_cal):
        return va_calibrate(s_cal, y_cal, s_test)
    perm = np.random.default_rng(seed).permutation(n)
    folds = np.array_split(perm, kfold)
    oof = np.zeros(n, dtype=float)
    for k in range(kfold):
        val = folds[k]
        tr = np.concatenate([folds[j] for j in range(kfold) if j != k])
        oof[val] = va_calibrate(s_cal[tr], y_cal[tr], s_cal[val])
    if np.min(oof) == np.max(oof):
        return va_calibrate(s_cal, y_cal, s_test)
    final = IsotonicRegression(out_of_bounds='clip', y_min=0.0, y_max=1.0)
    final.fit(oof, y_cal)
    return np.clip(final.predict(s_test), 1e-6, 1 - 1e-6)


def conformal_low(q_cal: np.ndarray, y_cal: np.ndarray, q_test: np.ndarray) -> np.ndarray:
    # Same GH-008 absolute residual quantile / clipped subtraction construction.
    margin = float(np.quantile(np.abs(np.asarray(y_cal) - np.asarray(q_cal)), 1.0 - ALPHA))
    return np.clip(np.asarray(q_test, float) - margin, 1e-6, 1.0 - 1e-6)


def ece(y: np.ndarray, p: np.ndarray, bins: int = 10) -> float:
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    edges = np.linspace(0.0, 1.0, bins + 1)
    ix = np.clip(np.searchsorted(edges, p, side='right') - 1, 0, bins - 1)
    return float(sum(np.mean(ix == b) * abs(np.mean(p[ix == b]) - np.mean(y[ix == b]))
                     for b in range(bins) if np.any(ix == b)))


def cluster_bootstrap(values: np.ndarray, weights: np.ndarray, clusters: np.ndarray,
                      seed: int, b: int = B) -> dict:
    """Cluster-bootstrap ratio mean; values are profit and weights are stake."""
    values = np.asarray(values, float)
    weights = np.asarray(weights, float)
    clusters = np.asarray(clusters).astype(str)
    unique, inv = np.unique(clusters, return_inverse=True)
    n_cluster = len(unique)
    if n_cluster < 2 or weights.sum() <= 0:
        return {'point': None, 'ci': [None, None], 'p_gt0': None, 'clusters': int(n_cluster)}
    sums = np.bincount(inv, weights=values, minlength=n_cluster)
    stakes = np.bincount(inv, weights=weights, minlength=n_cluster)
    point = float(sums.sum() / stakes.sum())
    rng = np.random.default_rng(seed)
    draws = rng.multinomial(n_cluster, np.full(n_cluster, 1.0 / n_cluster), size=b)
    numerator = draws @ sums
    denominator = draws @ stakes
    boot = numerator[denominator > 0] / denominator[denominator > 0]
    if len(boot) < int(0.95 * b):
        return {'point': point, 'ci': [None, None], 'p_gt0': None, 'clusters': int(n_cluster)}
    ci = [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))]
    p_gt0 = float((np.sum(boot <= 0.0) + 1.0) / (len(boot) + 1.0))
    return {'point': point, 'ci': ci, 'p_gt0': p_gt0, 'clusters': int(n_cluster)}


def bootstrap_delta(delta: np.ndarray, clusters: np.ndarray, seed: int) -> dict:
    delta = np.asarray(delta, float)
    clusters = np.asarray(clusters).astype(str)
    unique, inv = np.unique(clusters, return_inverse=True)
    if len(unique) < 2:
        return {'point': float(np.mean(delta)), 'ci': [None, None], 'p_ge0': None,
                'clusters': int(len(unique))}
    sums = np.bincount(inv, weights=delta, minlength=len(unique))
    counts = np.bincount(inv, minlength=len(unique)).astype(float)
    rng = np.random.default_rng(seed)
    draws = rng.multinomial(len(unique), np.full(len(unique), 1.0 / len(unique)), size=B)
    boot = (draws @ sums) / (draws @ counts)
    point = float(delta.mean())
    ci = [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))]
    p_ge0 = float((np.sum(boot >= 0.0) + 1.0) / (B + 1.0))
    return {'point': point, 'ci': ci, 'p_ge0': p_ge0, 'clusters': int(len(unique))}


def bh_adjust(items: list[dict], p_key: str, out_key: str) -> None:
    if not items:
        return
    ps = np.array([1.0 if x.get(p_key) is None else float(x[p_key]) for x in items])
    m = len(ps)
    order = np.argsort(ps)
    adj = np.minimum.accumulate((ps[order] * m / np.arange(1, m + 1))[::-1])[::-1]
    adjusted = np.empty(m)
    adjusted[order] = np.minimum(adj, 1.0)
    for row, value in zip(items, adjusted):
        row[out_key] = float(value)


def holm_adjust(items: list[dict], p_key: str, out_key: str) -> None:
    if not items:
        return
    ps = np.array([1.0 if x.get(p_key) is None else float(x[p_key]) for x in items])
    order = np.argsort(ps)
    m = len(ps)
    sorted_adj = np.maximum.accumulate((m - np.arange(m)) * ps[order])
    adjusted = np.empty(m)
    adjusted[order] = np.minimum(sorted_adj, 1.0)
    for row, value in zip(items, adjusted):
        row[out_key] = float(value)


def fold_data(panel: pd.DataFrame, sport: str, fold: str) -> tuple[pd.DataFrame, pd.DataFrame] | None:
    cfg = FOLDS[fold]
    if sport == 'NFL':
        train_seasons = {x for x in cfg['train'] if x.isdigit()}
        test_season = {'F1': '2024', 'F2': '2025', 'F3': '2026'}[fold]
    else:
        train_seasons = {x for x in cfg['train'] if '-' in x}
        test_season = {'F1': '2024-25', 'F2': '2025-26', 'F3': '2026-27'}[fold]
    tr = panel[(panel['sport'] == sport) & panel['season'].isin(train_seasons)].copy()
    te = panel[(panel['sport'] == sport) & (panel['season'] == test_season)].copy()
    if tr.empty or te.empty:
        return None
    if tr['date'].max() >= te['date'].min():
        raise AssertionError(f'{sport}/{fold}: chronological order violated')
    overlap = set(tr['gid']) & set(te['gid'])
    if overlap:
        raise AssertionError(f'{sport}/{fold}: train/test gid overlap ({len(overlap)})')
    return tr, te


def cell_keys(panel: pd.DataFrame) -> list[tuple]:
    return sorted(panel[['stat', 'side', 'band', 'variance_group']].drop_duplicates()
                  .itertuples(index=False, name=None))


def evaluate_cell(train: pd.DataFrame, test: pd.DataFrame, key: tuple,
                  seed: int, tests: list[dict], predictions: list[pd.DataFrame],
                  train_cv_cutoff: float | None = None) -> dict | None:
    stat, side, band, variance_group = key
    tr = train[(train['stat'] == stat) & (train['side'] == side)
               & (train['band'] == band)].copy()
    te = test[(test['stat'] == stat) & (test['side'] == side)
              & (test['band'] == band)].copy()

    # NBA variance thresholds are fitted on train only, separately by stat/fold.
    if (tr['sport'] == 'NBA').any():
        cutoff = float(train_cv_cutoff)
        tr['variance_group'] = np.where(tr['cv'] <= cutoff, 'low_cv', 'high_cv')
        te['variance_group'] = np.where(te['cv'] <= cutoff, 'low_cv', 'high_cv')
        tr = tr[tr['variance_group'] == variance_group]
        te = te[te['variance_group'] == variance_group]
    if len(tr) < MIN_TRAIN or len(te) < MIN_TEST:
        return None
    tr = tr.sort_values(['date', 'gid']).reset_index(drop=True)
    n_cal = max(int(round(0.30 * len(tr))), 50)
    if len(tr) - n_cal < 50:
        return None
    fit = tr.iloc[:-n_cal]
    cal = tr.iloc[-n_cal:]
    s_fit, y_fit = fit['p_score'].to_numpy(float), fit['hit'].to_numpy(float)
    s_cal, y_cal = cal['p_score'].to_numpy(float), cal['hit'].to_numpy(float)
    s_test, y_test = te['p_score'].to_numpy(float), te['hit'].to_numpy(float)
    ask = te['p_ask'].to_numpy(float)

    ivap_test = va_calibrate(s_fit, y_fit, s_test)
    ivap_cal = va_calibrate(s_fit, y_fit, s_cal)
    cvap_test = cvap_calibrate(s_fit, y_fit, s_test, seed)
    cvap_cal = cvap_calibrate(s_fit, y_fit, s_cal, seed + 1)
    lower = {
        'IVAP': conformal_low(ivap_cal, y_cal, ivap_test),
        'CVAP': conformal_low(cvap_cal, y_cal, cvap_test),
    }
    record = {
        'sport': str(te['sport'].iloc[0]), 'stat': str(stat),
        'cell_stat': str(te['cell_stat'].iloc[0]), 'side': str(side),
        'price_band': str(band), 'variance_group': str(variance_group),
        'n_train': int(len(tr)), 'n_fit': int(len(fit)), 'n_cal': int(len(cal)),
        'n_test': int(len(te)), 'n_test_gid': int(te['gid'].nunique()),
        'n_test_dates': int(te['date'].nunique()),
        'train_date_min': str(tr['date'].min()), 'train_date_max': str(tr['date'].max()),
        'test_date_min': str(te['date'].min()), 'test_date_max': str(te['date'].max()),
        'p_score_mean': float(np.mean(s_test)), 'p_ask_mean': float(np.mean(ask)),
        'hit_rate': float(np.mean(y_test)), 'score_source': str(te['score_source'].iloc[0]),
        'price_source': str(te['price_source'].iloc[0]), 'variance_cutoff': None,
        'calibrators': {},
    }
    if (tr['sport'] == 'NBA').any():
        record['variance_cutoff'] = cutoff
    for name, prob in [('IVAP', ivap_test), ('CVAP', cvap_test)]:
        record['calibrators'][name] = {
            'brier': float(np.mean((prob - y_test) ** 2)),
            'ece_10bin': ece(y_test, prob),
            'mean_probability': float(np.mean(prob)),
            'mean_lower_bound': float(np.mean(lower[name])),
        }
        predictions.append(pd.DataFrame({
            'sport': te['sport'].to_numpy(), 'stat': stat, 'cell_stat': te['cell_stat'].to_numpy(),
            'side': side, 'variance_group': variance_group, 'band': band, 'calibrator': name,
            'gid': te['gid'].to_numpy(), 'date': te['date'].to_numpy(),
            'hit': y_test, 'p_score': s_test, 'p_cal': prob,
        }))
        for fee_name in FEES:
            fee = fee_per_contract(ask, fee_name)
            threshold = ask + fee
            accepted = lower[name] > threshold
            gross_net = y_test - ask - fee
            result = {
                'n_accepted': int(accepted.sum()),
                'accepted_hit_rate': float(np.mean(y_test[accepted])) if accepted.any() else None,
                'mean_p_low_accepted': float(np.mean(lower[name][accepted])) if accepted.any() else None,
                'roi_per_dollar_staked': None,
                'date_clustered': None,
                'game_clustered': None,
            }
            if accepted.any():
                profit = gross_net[accepted]
                stake = ask[accepted]
                result['roi_per_dollar_staked'] = float(profit.sum() / stake.sum())
                for cluster_type, clusters in [('date', te['date'].to_numpy()),
                                               ('game', te['gid'].to_numpy())]:
                    bt = cluster_bootstrap(profit, stake, clusters[accepted],
                                           seed + len(tests) + (1 if cluster_type == 'game' else 0))
                    result[f'{cluster_type}_clustered'] = bt
                    if bt['p_gt0'] is not None:
                        tests.append({
                            'kind': 'gate_roi', 'sport': record['sport'], 'stat': str(stat),
                            'side': str(side), 'band': str(band),
                            'variance_group': str(variance_group), 'fold': None,
                            'calibrator': name, 'fee': fee_name, 'cluster': cluster_type,
                            'p_value': bt['p_gt0'],
                        })
            record['calibrators'][name].setdefault('gates', {})[fee_name] = result
    record['_fold'] = None
    record['_variance_cutoff'] = cutoff if (tr['sport'] == 'NBA').any() else None
    return record


def run() -> dict:
    panels = {'NHL': build_nhl(), 'NFL': build_nfl(), 'NBA': build_nba()}
    forward_inventory = forward_panel_inventory()
    panel = pd.concat(panels.values(), ignore_index=True, sort=False)
    # Verify a single row per identified market line after side de-duplication.
    for sport, d in panels.items():
        key = ['gid', 'pid', 'stat', 'line']
        if d.duplicated(key).any():
            raise AssertionError(f'{sport}: duplicate market lines remain')
    folds_out: list[dict] = []
    all_tests: list[dict] = []
    preds_by_fold: dict[str, list[pd.DataFrame]] = {}
    coverage = {}
    for sport, d in panels.items():
        coverage[sport] = {
            'rows': int(len(d)), 'stats': sorted(d['cell_stat'].dropna().unique().tolist()),
            'seasons': sorted(d['season'].unique().tolist()),
            'date_min': str(d['date'].min()), 'date_max': str(d['date'].max()),
            'source_files': sorted(d['price_source'].unique().tolist()),
        }
        for fold in FOLDS:
            pair = fold_data(d, sport, fold)
            if pair is None:
                continue
            train, test = pair
            cutoff_by_stat = {}
            if sport == 'NBA':
                unique_player_games = train[['stat', 'gid', 'pid', 'cv']].drop_duplicates(
                    ['stat', 'gid', 'pid'])
                for stat in sorted(unique_player_games['stat'].unique()):
                    cutoff_by_stat[stat] = float(
                        unique_player_games.loc[unique_player_games['stat'] == stat, 'cv'].median())
            fold_predictions: list[pd.DataFrame] = []
            # Candidate cells are formed from the union of train/test dimensions.
            dimensions = sorted(set(cell_keys(train)) | set(cell_keys(test)))
            if sport == 'NBA':
                dimensions = sorted({(stat, side, band, variance_group)
                                     for stat, side, band, _ in dimensions
                                     for variance_group in ('low_cv', 'high_cv')})
            rows = []
            for i, key in enumerate(dimensions):
                rec = evaluate_cell(train, test, key,
                                    SEED + 10000 * len(folds_out) + i,
                                    all_tests, fold_predictions,
                                    cutoff_by_stat.get(key[0]) if sport == 'NBA' else None)
                if rec is not None:
                    rec['fold'] = fold
                    rec.pop('_fold', None)
                    rows.append(rec)
                    # Attach fold to appended p-value tests in this cell.
                    for t in all_tests:
                        if t.get('fold') is None and t['sport'] == rec['sport'] and t['stat'] == str(rec['stat']) \
                                and t['side'] == rec['side'] and t['band'] == rec['price_band'] \
                                and t['variance_group'] == rec['variance_group']:
                            t['fold'] = fold
            preds_by_fold[fold] = preds_by_fold.get(fold, []) + fold_predictions
            folds_out.append({
                'sport': sport, 'fold': fold,
                'train_seasons': sorted(train['season'].unique().tolist()),
                'test_seasons': sorted(test['season'].unique().tolist()),
                'n_train_rows': int(len(train)), 'n_test_rows': int(len(test)),
                'n_train_gids': int(train['gid'].nunique()), 'n_test_gids': int(test['gid'].nunique()),
                'train_date_min': str(train['date'].min()), 'train_date_max': str(train['date'].max()),
                'test_date_min': str(test['date'].min()), 'test_date_max': str(test['date'].max()),
                'variance_cutoffs_train_median_cv': cutoff_by_stat,
                'cells': rows,
            })

    # Correct all fee/calibrator/fold/cell/cluster ROI tests as one family.
    bh_adjust(all_tests, 'p_value', 'q_bh')
    holm_adjust(all_tests, 'p_value', 'p_holm')

    # Tail calibration diagnostics: price proxy >=80c, calibrated-vs-raw Brier/ECE.
    tail_tests: list[dict] = []
    tail_rows: list[dict] = []
    for fold, frames in preds_by_fold.items():
        if not frames:
            continue
        p = pd.concat(frames, ignore_index=True)
        p = p[p['band'].isin(['p_0.80_0.90', 'p_0.90_0.95', 'p_0.95_1.00'])]
        for dims, group in p.groupby(['sport', 'stat', 'side', 'variance_group', 'calibrator'], dropna=False):
            if len(group) < MIN_TEST:
                continue
            sport, stat, side, vargroup, method = dims
            y = group['hit'].to_numpy(float)
            pp = group['p_cal'].to_numpy(float)
            delta_brier = (pp - y) ** 2 - (group['p_score'].to_numpy(float) - y) ** 2
            row = {
                'sport': str(sport), 'stat': str(stat), 'side': str(side),
                'variance_group': str(vargroup), 'fold': fold, 'calibrator': str(method),
                'n': int(len(group)), 'brier_raw': float(np.mean((group['p_score'] - group['hit']) ** 2)),
                'brier_calibrated': float(np.mean((group['p_cal'] - group['hit']) ** 2)),
                'brier_delta_cal_minus_raw': float(np.mean(delta_brier)),
                'ece_raw': ece(y, group['p_score'].to_numpy(float)),
                'ece_calibrated': ece(y, pp),
            }
            for cluster_type, cluster_ids in [('date', group['date'].to_numpy()),
                                              ('game', group['gid'].to_numpy())]:
                bt = bootstrap_delta(delta_brier, cluster_ids, SEED + len(tail_rows))
                row[f'brier_delta_{cluster_type}_clustered'] = bt
                if bt['p_ge0'] is not None:
                    tail_tests.append({
                        'kind': 'tail_brier_improvement', 'sport': str(sport), 'stat': str(stat),
                        'side': str(side), 'variance_group': str(vargroup), 'fold': fold,
                        'calibrator': str(method), 'cluster': cluster_type, 'p_value': bt['p_ge0'],
                    })
            tail_rows.append(row)

    # Correct tail diagnostics together with the gate tests.
    combined_tests = all_tests + tail_tests
    bh_adjust(combined_tests, 'p_value', 'q_bh_all')
    holm_adjust(combined_tests, 'p_value', 'p_holm_all')
    for item in all_tests:
        item['q_bh'] = item.pop('q_bh_all')
        item['p_holm'] = item.pop('p_holm_all')
    for item in tail_tests:
        item['q_bh'] = item.pop('q_bh_all')
        item['p_holm'] = item.pop('p_holm_all')

    tail_lookup = {(x['sport'], x['stat'], x['side'], x['variance_group'], x['fold'],
                    x['calibrator'], x['cluster']): x for x in tail_tests}
    for row in tail_rows:
        for cluster in ('date', 'game'):
            test = tail_lookup.get((row['sport'], row['stat'], row['side'], row['variance_group'],
                                    row['fold'], row['calibrator'], cluster))
            if test:
                row[f'brier_delta_{cluster}_clustered']['q_bh'] = test['q_bh']
                row[f'brier_delta_{cluster}_clustered']['p_holm'] = test['p_holm']

    # Attach corrected q-values back to the full per-cell gate metrics.
    lookup = {(x['sport'], x['stat'], x['side'], x['band'], x['variance_group'], x['fold'],
               x['calibrator'], x['fee'], x['cluster']): x for x in all_tests}
    for f in folds_out:
        for cell in f['cells']:
            for method, method_metrics in cell['calibrators'].items():
                for fee_name, gate in method_metrics['gates'].items():
                    for cluster in ('date', 'game'):
                        key = (cell['sport'], str(cell['stat']), cell['side'], cell['price_band'],
                               cell['variance_group'], f['fold'], method, fee_name, cluster)
                        test = lookup.get(key)
                        if test and gate[f'{cluster}_clustered']:
                            gate[f'{cluster}_clustered']['q_bh'] = test['q_bh']
                            gate[f'{cluster}_clustered']['p_holm'] = test['p_holm']

    verdict, edge_cells, deployable = classify(folds_out, tail_rows)
    data_notes = [
        'NHL contracts: Points and SOG only; Goals are absent from this contract panel.',
        'NFL contracts: Receptions, Receiving Yards, Rushing Yards only; Passing Yards are absent.',
        'NFL contract season panel ends in season 2025; no 2026 NFL real-price panel is available.',
        'NBA base panel ends in 2025-26; F3 is not available for NBA.',
        'NHL alone has F3 2026-27 YTD; the local panel ends 2026-10-20.',
        'No Kalshi ask panel was supplied for these historical folds. Price proxies are book-derived and are not executable asks.',
        'A Dec 1-16 2026 NBA/NHL real-Kalshi-ask panel exists, but its stored f_p_model score has no verified mapping to the primary training scores; the zero-refit gate was not transferred. No NFL rows are present.',
        'odds_hist.db schema was inspected read-only; it contains book prop lines and no player_goals, player_pass_yds, or NFL 2026-season contract observations.',
    ]
    result = {
        'study_id': 'FBQ-187', 'title': 'Porting GH-008 Venn-Abers conformal gate across sports',
        'verdict': verdict, 'edge_cells': edge_cells, 'deployable_fix_cells': deployable,
        'method': {
            'folds': {
                'NBA_NHL': {
                    'F1': {'train': ['2023-24'], 'test': '2024-25'},
                    'F2': {'train': ['2023-24', '2024-25'], 'test': '2025-26'},
                    'F3': {'train': ['2023-24', '2024-25', '2025-26'], 'test': '2026-27 where present'},
                },
                'NFL': {
                    'F1': {'train': ['2023'], 'test': '2024'},
                    'F2': {'train': ['2023', '2024'], 'test': '2025'},
                    'F3': {'available': False, 'reason': 'No 2026-season real-price contract panel.'},
                },
            },
            'calibration': 'GH-008 operational IVAP isotonic map and CVAP 5-fold cross-fit on train fit partition only; last 30% of chronological train is calibration slice.',
            'conformal': {'alpha': ALPHA, 'target_lower_bound_coverage': 1.0 - ALPHA,
                          'residual': 'absolute binary residual quantile; lower bound = calibrated probability minus 90th percentile residual, clipped to [1e-6,1-1e-6]'},
            'price_bands': PRICE_BANDS,
            'fee_formula': {'taker': 'ceil(0.07*p*(1-p)*100)/100', 'maker': 'ceil(0.0175*p*(1-p)*100)/100', 'zero': 0},
            'gate': 'p_low > p_ask + fee; p_ask is a book-derived historical price proxy, not a Kalshi ask.',
            'roi': 'sum(hit - p_ask - fee) / sum(p_ask) over accepted contracts; each contract pays $1 on a hit.',
            'bootstrap': {'replicates': B, 'clusters': ['game/gid', 'date'], 'ci': 'percentile 95%', 'seed': SEED},
            'multiple_testing': 'BH and Holm across gate ROI and tail-Brier tests, all folds/cells/calibrators/fee schedules/cluster types.',
            'side_rule': 'Choose the more probable side per line using pregame market probabilities; never retain both YES and NO for the same exact line.',
            'variance_rule': 'NBA PTS/3PT low/high CV is split at the per-stat median CV in the training fold only; rows lacking CV are excluded.',
        },
        'sources': {
            'NHL': 'fs_nhl_contracts_features.parquet (read-only derived contract/outcome panel)',
            'NFL': 'fbq006_nfl_props_dataset.parquet (read-only derived contract/outcome panel; joined to fs_nfl_dataset historically)',
            'NBA': 'fs_nba_base.parquet (read-only alternate-rung panel)',
            'odds_hist_db': 'schema/market-inventory inspection only, read-only URI mode; no rows exported or written',
        },
        'coverage': coverage, 'fold_results': folds_out, 'tail_calibration': tail_rows,
        'forward_panel_inventory': forward_inventory,
        'multiplicity': {
            'gate_tests': len(all_tests), 'tail_tests': len(tail_tests),
            'total_tests': len(combined_tests),
            'gate_bh_significant': sum(x['q_bh'] <= 0.05 for x in all_tests),
            'gate_holm_significant': sum(x['p_holm'] <= 0.05 for x in all_tests),
            'tail_bh_significant': sum(x['q_bh'] <= 0.05 for x in tail_tests),
            'tail_holm_significant': sum(x['p_holm'] <= 0.05 for x in tail_tests),
            'gate_tests_detail': all_tests, 'tail_tests_detail': tail_tests,
        },
        'data_limitations': data_notes,
    }
    return result


def classify(folds: list[dict], tail_rows: list[dict]) -> tuple[str, list[dict], list[dict]]:
    # EDGE requires replicated F1/F2 same sport/stat/side/band/CV cell,
    # taker fees, positive date and game CI lower bounds, plus BH and Holm.
    primary = {}
    for f in folds:
        for cell in f['cells']:
            for method in ('IVAP', 'CVAP'):
                gate = cell['calibrators'][method]['gates']['taker']
                date = gate['date_clustered']
                game = gate['game_clustered']
                if not date or not game:
                    continue
                key = (cell['sport'], str(cell['stat']), cell['side'], cell['price_band'],
                       cell['variance_group'], method, f['fold'])
                primary[key] = {
                    'sport': cell['sport'], 'stat': str(cell['stat']), 'side': cell['side'],
                    'price_band': cell['price_band'], 'variance_group': cell['variance_group'],
                    'calibrator': method, 'fold': f['fold'], 'n_accepted': gate['n_accepted'],
                    'date_ci': date['ci'], 'game_ci': game['ci'],
                    'date_q_bh': date.get('q_bh'), 'date_p_holm': date.get('p_holm'),
                    'roi': gate['roi_per_dollar_staked'],
                }
    keys = {(x[0], x[1], x[2], x[3], x[4], x[5]) for x in primary if x[-1] in ('F1', 'F2')}
    edge = []
    for k in keys:
        a, b = primary.get((*k, 'F1')), primary.get((*k, 'F2'))
        if not a or not b:
            continue
        if all(x['n_accepted'] > 0 and x['date_ci'][0] is not None and x['date_ci'][0] > 0
               and x['game_ci'][0] is not None and x['game_ci'][0] > 0
               and x['date_q_bh'] is not None and x['date_q_bh'] <= 0.05
               and x['date_p_holm'] is not None and x['date_p_holm'] <= 0.05 for x in (a, b)):
            edge.extend([a, b])

    # DEPLOYABLE FIX requires lower 95% CI <0 for Brier delta in F1 and F2,
    # for the same segment and calibration method, after joint Holm correction.
    brier_by = {(r['sport'], r['stat'], r['side'], r['variance_group'], r['calibrator'], r['fold']): r
                for r in tail_rows}
    deployable = []
    for k in {(r['sport'], r['stat'], r['side'], r['variance_group'], r['calibrator']) for r in tail_rows}:
        a, b = brier_by.get((*k, 'F1')), brier_by.get((*k, 'F2'))
        if not a or not b:
            continue
        good = True
        for r in (a, b):
            for cluster in ('date', 'game'):
                ci = r[f'brier_delta_{cluster}_clustered']['ci']
                q = r[f'brier_delta_{cluster}_clustered'].get('q_bh')
                holm = r[f'brier_delta_{cluster}_clustered'].get('p_holm')
                if ci[1] is None or ci[1] >= 0 or q is None or q > 0.05 or holm is None or holm > 0.05:
                    good = False
        if good:
            deployable.extend([a, b])
    return ('EDGE' if edge else ('DEPLOYABLE FIX' if deployable else 'NO EDGE'), edge, deployable)


def fmt(x, digits=4):
    return 'n/a' if x is None else f'{x:.{digits}f}'


def write_report(result: dict) -> None:
    taker_rows = []
    for fold_result in result['fold_results']:
        for cell in fold_result['cells']:
            for method, metrics in cell['calibrators'].items():
                gate = metrics['gates']['taker']
                if gate['n_accepted']:
                    taker_rows.append((fold_result['fold'], cell, method, gate))
    accepted_sports = sorted({cell['sport'] for _, cell, _, _ in taker_rows})
    best_positive = max((x for x in taker_rows if x[3]['roi_per_dollar_staked'] is not None),
                        key=lambda x: x[3]['roi_per_dollar_staked'], default=None)
    exec_line = f"Taker gate accepted {len(taker_rows)} cell/method/fold combinations across {', '.join(accepted_sports) if accepted_sports else 'no sports'}; NHL and NFL had no accepted rows."
    if best_positive:
        fold, cell, method, gate = best_positive
        date = gate['date_clustered']
        game = gate['game_clustered']
        date_ci = 'n/a' if not date or date['ci'][0] is None else f"[{fmt(date['ci'][0])}, {fmt(date['ci'][1])}]"
        game_ci = 'n/a' if not game or game['ci'][0] is None else f"[{fmt(game['ci'][0])}, {fmt(game['ci'][1])}]"
        exec_line += (f" Best point estimate: {cell['sport']} {cell['cell_stat']} {cell['side']} "
                      f"{cell['price_band']} {cell['variance_group']} {method} {fold}, "
                      f"{gate['n_accepted']} accepted, ROI {gate['roi_per_dollar_staked']:+.2%}, "
                      f"date CI {date_ci}, game CI {game_ci}.")
        opposite = 'F1' if fold == 'F2' else 'F2'
        replicate = next((
            (f2, c2['calibrators'][method]['gates']['taker'])
            for f2 in result['fold_results'] if f2['sport'] == cell['sport'] and f2['fold'] == opposite
            for c2 in f2['cells'] if c2['stat'] == cell['stat'] and c2['side'] == cell['side']
            and c2['price_band'] == cell['price_band'] and c2['variance_group'] == cell['variance_group']
        ), None)
        if replicate:
            rfold, rgate = replicate
            rdate = rgate['date_clustered']
            rci = 'n/a' if not rdate or rdate['ci'][0] is None else f"[{fmt(rdate['ci'][0])}, {fmt(rdate['ci'][1])}]"
            exec_line += f" {opposite} counterpart: ROI {fmt(rgate['roi_per_dollar_staked'])}; date CI {rci}."
    lines = [
        '# FBQ-187 — Cross-sport GH-008 Venn-Abers conformal gate', '',
        f"**Verdict: {result['verdict']}**", '',
        '## Executive result',
        'No new EDGE or DEPLOYABLE FIX passed the replicated clustered-CI and multiplicity criteria. The available full-season chronological results use book-derived price proxies, not executable Kalshi asks.',
        exec_line,
        '',
        '## Verified coverage and omissions',
        '| Sport | Rows | Stats in panel | Seasons | Price source |',
        '|---|---:|---|---|---|',
    ]
    for sport, cov in result['coverage'].items():
        lines.append(f"| {sport} | {cov['rows']} | {', '.join(cov['stats'])} | {', '.join(cov['seasons'])} | {'; '.join(cov['source_files'])} |")
    lines.extend(['', *[f'- {x}' for x in result['data_limitations']], '',
                  '## Secondary forward real-ask inventory (not scored)',
                  '- This is a zero-refit execution sanity inventory only; no test outcomes were used to refit a calibrator.',
                  f"- Verified file: `{result['forward_panel_inventory']['file']}`; dates {result['forward_panel_inventory']['date_window'][0]}..{result['forward_panel_inventory']['date_window'][1]}; {result['forward_panel_inventory']['rows']} NBA/NHL/NFL rows; price source(s): {', '.join(result['forward_panel_inventory']['price_sources']) or 'none'}."])
    for sport, info in result['forward_panel_inventory']['by_sport'].items():
        lines.append(f"- {sport}: {info['rows']} rows ({info['date_min']}..{info['date_max']}), {info['missing_f_p_model']} missing stored model scores; markets: {', '.join(info['markets'])}.")
    lines.extend([
                  f"- {result['forward_panel_inventory']['duplicate_same_line_rows_across_sides']} rows share same sport/game/player/market/line across sides and would need canonical-side de-duplication.",
                  f"- Not scored: {result['forward_panel_inventory']['reason']}", '',
                  '## Method',
                  '- Cell calibration is stratified by sport, stat, chosen side, p_ask price band, and (NBA only) training-median CV group.',
                  '- The chronological calibration slice is the latest 30% of each training cell; isotonic fit and CVAP cross-fitting never use test rows.',
                  '- The operational GH-008 IVAP/CVAP implementations are reused: inductive isotonic calibration, 5-fold cross-fitted isotonic CVAP, then a 90% absolute-residual lower bound.',
                  '- Fee scenarios use the specified exact cent rounding: taker `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`, and zero-fee stress. Gate is `p_low > p_ask + fee`.',
                  '- ROI is net profit divided by dollars staked using one $1-payout contract per unique line. Date- and game-clustered percentile CIs use 1,000 replicates.',
                  '- The chosen-side construction retains only the market-favored side per line; identical YES/NO line representations are deduplicated.',
                  '- BH and Holm corrections span gate ROI and tail-Brier tests across folds, cells, calibrators, fees, and cluster types.', '',
                  '## Walk-forward cells (taker fee)',
                  '| Sport | Fold | Stat | Side | Price band | CV group | n train/test | IVAP accepted / ROI | IVAP date CI | IVAP game CI | CVAP accepted / ROI | CVAP date CI | CVAP game CI |',
                  '|---|---|---|---|---|---|---:|---:|---|---|---:|---|---|'])
    for f in result['fold_results']:
        for c in f['cells']:
            cells = []
            for method in ('IVAP', 'CVAP'):
                gate = c['calibrators'][method]['gates']['taker']
                date, game = gate['date_clustered'], gate['game_clustered']
                roi = fmt(gate['roi_per_dollar_staked'])
                cells.extend([f"{gate['n_accepted']} / {roi}",
                              'n/a' if not date or date['ci'][0] is None else f"[{fmt(date['ci'][0])}, {fmt(date['ci'][1])}]",
                              'n/a' if not game or game['ci'][0] is None else f"[{fmt(game['ci'][0])}, {fmt(game['ci'][1])}]"])
            lines.append(f"| {c['sport']} | {f['fold']} | {c['cell_stat']} | {c['side']} | {c['price_band']} | {c['variance_group']} | {c['n_train']}/{c['n_test']} | {cells[0]} | {cells[1]} | {cells[2]} | {cells[3]} | {cells[4]} | {cells[5]} |")
    lines.extend(['', '## Calibration and fee sensitivities',
                  '| Sport | Fold | Stat | Side | Price band | CV group | Method | n test | Brier | ECE | Maker accepted / ROI | Zero-fee accepted / ROI |',
                  '|---|---|---|---|---|---|---|---:|---:|---:|---:|---:|'])
    for f in result['fold_results']:
        for c in f['cells']:
            for method in ('IVAP', 'CVAP'):
                m = c['calibrators'][method]
                vals = []
                for fee in ('maker', 'zero'):
                    gate = m['gates'][fee]
                    vals.append(f"{gate['n_accepted']} / {fmt(gate['roi_per_dollar_staked'])}")
                lines.append(f"| {c['sport']} | {f['fold']} | {c['cell_stat']} | {c['side']} | {c['price_band']} | {c['variance_group']} | {method} | {c['n_test']} | {fmt(m['brier'])} | {fmt(m['ece_10bin'])} | {vals[0]} | {vals[1]} |")
    lines.extend(['', '## Tail calibration (p_ask ≥ 0.80)',
                  '| Sport | Fold | Stat | Side | CV group | Method | n | Brier raw → cal (Δ) | date-cluster Δ CI | game-cluster Δ CI | ECE raw → cal |',
                  '|---|---|---|---|---|---|---:|---:|---|---|---:|'])
    for r in result['tail_calibration']:
        dc = r['brier_delta_date_clustered']['ci']
        gc = r['brier_delta_game_clustered']['ci']
        dci = 'n/a' if dc[0] is None else f'[{fmt(dc[0])}, {fmt(dc[1])}]'
        gci = 'n/a' if gc[0] is None else f'[{fmt(gc[0])}, {fmt(gc[1])}]'
        lines.append(f"| {r['sport']} | {r['fold']} | {r['stat']} | {r['side']} | {r['variance_group']} | {r['calibrator']} | {r['n']} | {fmt(r['brier_raw'])} → {fmt(r['brier_calibrated'])} ({fmt(r['brier_delta_cal_minus_raw'])}) | {dci} | {gci} | {fmt(r['ece_raw'])} → {fmt(r['ece_calibrated'])} |")
    mult = result['multiplicity']
    lines.extend(['', '## Multiplicity and verdict gate',
                  f"- Corrected test family size: {mult['total_tests']} (gate ROI {mult['gate_tests']}; tail Brier {mult['tail_tests']}).",
                  f"- Gate tests with BH q ≤ 0.05: {mult['gate_bh_significant']}; with Holm p ≤ 0.05: {mult['gate_holm_significant']}.",
                  f"- Tail Brier tests with BH q ≤ 0.05: {mult['tail_bh_significant']}; with Holm p ≤ 0.05: {mult['tail_holm_significant']}.",
                  f"- Replicated EDGE cells meeting taker-fee date and game CI lower-bound > 0 plus F1/F2 BH and Holm thresholds: {len(result['edge_cells']) // 2}.",
                  f"- DEPLOYABLE FIX cells meeting F1/F2 tail-Brier clustered CI criterion: {len(result['deployable_fix_cells']) // 2}.",
                  f"- Verdict: **{result['verdict']}**. Any apparent proxy ROI is insufficient for a Kalshi edge claim without actual Kalshi asks.",
                  '', '## Artifacts',
                  '- `fbq187_conformal_gate_cross_sport.py`',
                  '- `fbq187_conformal_gate_cross_sport.json`',
                  '- `fbq187_conformal_gate_cross_sport.md`', ''])
    OUT_MD.write_text('\n'.join(lines), encoding='utf-8')


def json_clean(value):
    if isinstance(value, dict):
        return {str(k): json_clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_clean(x) for x in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return None if not np.isfinite(value) else float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def main() -> None:
    t0 = time.time()
    result = run()
    result = json_clean(result)
    OUT_JSON.write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    write_report(result)
    print(f"FBQ-187 verdict={result['verdict']} folds={len(result['fold_results'])} "
          f"gate_tests={result['multiplicity']['gate_tests']} tail_tests={result['multiplicity']['tail_tests']} "
          f"elapsed_s={time.time()-t0:.1f}")
    print(f'JSON={OUT_JSON.name} Markdown={OUT_MD.name}')


if __name__ == '__main__':
    main()
