#!/usr/bin/env python3
"""FBQ-192: OOS conformal-gated NBA AST/REB rollover architecture study.

Research-only evaluation. Inputs are read-only. All outputs stay in this folder.
Ticket settlements are reconstructed from historical leg outcomes; quoted single
prices are book-implied proxies, not executable historical Kalshi asks. Empirical
RFQ fill/fair factors come from the supplied observed-fill CSV and already include
the all-in fee effect, so combo fees are not added a second time.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression


ROOT = Path('/workspace/master-betting/research/freebuff_runs')
PARQUET = ROOT / 'fs_nba_base.parquet'
RFQ_CSV = ROOT / 'rfq_fills.csv'
OUT_JSON = ROOT / 'fbq192_conformal_gated_2stage_rollover.json'
OUT_MD = ROOT / 'fbq192_conformal_gated_2stage_rollover.md'
SEED = 20261221
B = 2000
ALPHA = 0.10
FEE_RATE_TAKER = 0.07
FEE_RATE_MAKER = 0.0175
STAKE_FRACTION_BLOCK = 0.01
RUIN_FLOOR = 0.50
FOLDS = [
    {'name': 'F1_2024-25', 'train': ['2023-24'], 'test': '2024-25'},
    {'name': 'F2_2025-26', 'train': ['2023-24', '2024-25'], 'test': '2025-26'},
]
ARCHES = {
    'maker_singles': {'kind': 'singles'},
    'taker_singles': {'kind': 'singles'},
    'rollover_2x_5_15': {'kind': 'rollover', 'band': (5.0, 15.0)},
    'rollover_2x_25_50': {'kind': 'rollover', 'band': (25.0, 50.0)},
    'single_250_1000': {'kind': 'mega', 'band': (250.0, 1000.0)},
}


def fee_per_contract(price: np.ndarray | float, rate: float) -> np.ndarray:
    """Cent-rounded Kalshi fee formula, in dollars per contract."""
    p = np.asarray(price, dtype=float)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def finite_sample_quantile(values: np.ndarray, level: float) -> float:
    """Split-conformal order statistic using ceil((n+1)*level), capped at n."""
    x = np.sort(np.asarray(values, dtype=float))
    if not len(x):
        raise ValueError('empty conformal calibration residuals')
    rank = min(len(x), max(1, int(math.ceil((len(x) + 1) * level))))
    return float(x[rank - 1])


def clean(value):
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [clean(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if pd.isna(value):
        return None
    return value


def load_panel() -> pd.DataFrame:
    if not PARQUET.is_file() or not RFQ_CSV.is_file():
        raise FileNotFoundError('required allowed parquet or RFQ CSV is missing')
    base = pd.read_parquet(
        PARQUET,
        columns=['event_id', 'gid', 'pid', 'date_et', 'season', 'stat', 'player'],
    )
    required = {'event_id', 'gid', 'pid', 'date_et', 'season', 'stat', 'player'}
    if not required.issubset(base.columns):
        raise ValueError(f'parquet schema missing fields: {sorted(required - set(base.columns))}')
    frames = []
    for rung in range(1, 7):
        cols = [
            f'alt_line_yes_{rung}', f'prior_hit_yes_{rung}',
            f'p_implied_yes_{rung}', f'hit_yes_{rung}',
        ]
        vals = pd.read_parquet(PARQUET, columns=cols)
        frames.append(pd.DataFrame({
            'event_id': base.event_id.astype(str),
            'gid': base.gid.astype(str),
            'pid': base.pid.astype(str),
            'date': base.date_et.astype(str).str[:10],
            'season': base.season.astype(str),
            'stat': base.stat.astype(str),
            'player': base.player.astype(str),
            'rung': rung,
            'line': pd.to_numeric(vals[cols[0]], errors='coerce'),
            'p_model': pd.to_numeric(vals[cols[1]], errors='coerce'),
            'p_market': pd.to_numeric(vals[cols[2]], errors='coerce'),
            'hit': pd.to_numeric(vals[cols[3]], errors='coerce'),
        }))
    panel = pd.concat(frames, ignore_index=True)
    panel = panel[panel.stat.isin(['ast', 'reb'])].copy()
    panel = panel[~panel.date.str[5:10].isin(['11-28', '11-29'])].copy()
    panel = panel.dropna(subset=['event_id', 'gid', 'pid', 'date', 'season', 'line', 'p_model', 'p_market', 'hit'])
    panel = panel[
        panel.p_model.between(0.95, 1.0, inclusive='both')
        & panel.p_market.between(1e-6, 1 - 1e-6, inclusive='both')
        & panel.hit.isin([0, 1])
    ].copy()
    panel['hit'] = panel.hit.astype(int)
    panel['market_key'] = (
        panel.event_id.astype(str) + '|' + panel.pid.astype(str) + '|' +
        panel.stat.astype(str) + '|' + panel.rung.astype(str)
    )
    if panel.market_key.duplicated().any():
        raise ValueError('source produced duplicate event/player/stat/rung YES market rows')
    return panel.reset_index(drop=True)


def apply_fold_gate(train: pd.DataFrame, test: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    # Split by whole chronological dates, preventing same-date fit/calibration overlap.
    train_dates = sorted(train.date.unique())
    if len(train_dates) < 20:
        raise ValueError('too few train dates for conformal calibration')
    n_fit_dates = max(1, int(math.floor(0.70 * len(train_dates))))
    fit_dates = set(train_dates[:n_fit_dates])
    fit = train[train.date.isin(fit_dates)]
    cal = train[~train.date.isin(fit_dates)]
    if len(fit) < 3 or len(cal) < 10:
        raise ValueError('fit/calibration slice too small')
    iso = IsotonicRegression(out_of_bounds='clip', y_min=0.0, y_max=1.0)
    iso.fit(fit.p_model.to_numpy(float), fit.hit.to_numpy(float))
    q_cal = np.clip(iso.predict(cal.p_model.to_numpy(float)), 1e-6, 1 - 1e-6)
    residual = np.abs(cal.hit.to_numpy(float) - q_cal)
    margin = finite_sample_quantile(residual, 1.0 - ALPHA)
    test = test.copy()
    test['p_ivap'] = np.clip(iso.predict(test.p_model.to_numpy(float)), 1e-6, 1 - 1e-6)
    test['p_low'] = np.clip(test.p_ivap.to_numpy(float) - margin, 1e-6, 1 - 1e-6)
    test['fee_taker'] = fee_per_contract(test.p_market.to_numpy(float), FEE_RATE_TAKER)
    test['break_even_taker'] = test.p_market.to_numpy(float) + test.fee_taker.to_numpy(float)
    test['gate_edge'] = test.p_low.to_numpy(float) - test.break_even_taker.to_numpy(float)
    test['accepted'] = test.gate_edge > 0.0
    meta = {
        'n_fit': len(fit), 'n_cal': len(cal), 'fit_date_min': min(fit.date),
        'fit_date_max': max(fit.date), 'cal_date_min': min(cal.date),
        'cal_date_max': max(cal.date), 'conformal_margin_abs_error_q90': margin,
        'n_test_high95': len(test), 'n_accepted': int(test.accepted.sum()),
        'n_dates_with_gate_rows': int(test.loc[test.accepted, 'date'].nunique()),
        'gate_rule': 'p_low > p_market + ceil(0.07*p_market*(1-p_market)*100)/100',
    }
    return test, meta


def load_rfq_haircuts() -> dict:
    rfq = pd.read_csv(RFQ_CSV)
    needed = {'slate_date', 'posted_mult', 'fill_fair_a'}
    if not needed.issubset(rfq.columns):
        raise ValueError(f'RFQ CSV schema missing fields: {sorted(needed - set(rfq.columns))}')
    rfq['slate_date'] = rfq.slate_date.astype(str).str[:10]
    rfq['posted_mult'] = pd.to_numeric(rfq.posted_mult, errors='coerce')
    rfq['fill_fair_a'] = pd.to_numeric(rfq.fill_fair_a, errors='coerce')
    rfq = rfq[
        ~rfq.slate_date.str[5:10].isin(['11-28', '11-29'])
        & rfq.posted_mult.gt(0) & rfq.fill_fair_a.gt(0) & rfq.fill_fair_a.lt(2)
    ].copy()
    # Cap the observed ratio at 1.0 for conservative realized payout calibration;
    # RFQ fill/fair is all-in and already reflects fees.
    rfq['haircut_allin'] = rfq.fill_fair_a.clip(upper=1.0)
    def bucket(mult: float) -> str:
        if mult < 25: return 'lt25'
        if mult < 100: return '25_100'
        if mult < 300: return '100_300'
        if mult < 1000: return '300_1000'
        return 'ge1000'
    rfq['bucket'] = rfq.posted_mult.map(bucket)
    out = {}
    for name in ['lt25', '25_100', '100_300', '300_1000', 'ge1000']:
        rows = rfq[rfq.bucket == name]
        if len(rows) == 0:
            out[name] = {'n': 0, 'median_allin_haircut': None}
        else:
            out[name] = {
                'n': int(len(rows)),
                'median_allin_haircut': float(rows.haircut_allin.median()),
                'date_min': str(rows.slate_date.min()), 'date_max': str(rows.slate_date.max()),
            }
    return out


def rfq_bucket(mult: float) -> str:
    if mult < 25: return 'lt25'
    if mult < 100: return '25_100'
    if mult < 300: return '100_300'
    if mult < 1000: return '300_1000'
    return 'ge1000'


def build_ticket(rows: pd.DataFrame, band: tuple[float, float], haircuts: dict) -> dict | None:
    if rows is None or len(rows) == 0:
        return None
    # Prioritize the largest conformal margin over the exact taker break-even cost.
    ranked = rows.sort_values(['gate_edge', 'p_low', 'p_market'], ascending=[False, False, True])
    lo, hi = band
    target = math.sqrt(lo * hi)
    selected = []
    log_mult = 0.0
    best = None
    for row in ranked.itertuples(index=False):
        p = float(row.p_market)
        if not (0 < p < 1):
            continue
        selected.append(row)
        log_mult += -math.log(p)
        mult = math.exp(log_mult)
        if lo <= mult <= hi:
            err = abs(math.log(mult / target))
            if best is None or err < best['target_error_log']:
                chosen = pd.DataFrame([x._asdict() for x in selected])
                bucket = rfq_bucket(mult)
                h = haircuts[bucket]['median_allin_haircut']
                if h is not None:
                    best = {
                        'rows': chosen, 'nominal_mult': mult, 'haircut_bucket': bucket,
                        'haircut_allin': float(h), 'effective_mult': float(mult * h),
                        'target_error_log': err,
                    }
        if mult > hi:
            break
    if best is None:
        return None
    selected_df = best.pop('rows')
    best['market_rows'] = selected_df
    best['hit'] = bool(selected_df.hit.astype(int).all())
    best['n_legs'] = int(len(selected_df))
    best['hit_rate_legs'] = float(selected_df.hit.mean())
    best['gids'] = sorted(selected_df.gid.astype(str).unique().tolist())
    best['dates'] = sorted(selected_df.date.astype(str).unique().tolist())
    return best


def roi_units_and_bootstrap(units: list[dict], seed: int) -> dict:
    if not units:
        return {'n_units': 0, 'roi': None, 'hit_rate': None, 'ci_date': [None, None],
                'ci_game': [None, None], 'p_date_gt0': None, 'p_game_gt0': None,
                'terminal_wealth_median': None, 'ruin_probability_50pct': None}
    roi = np.asarray([u['roi'] for u in units], dtype=float)
    point = float(np.mean(roi))
    dates = sorted({str(u['date_cluster']) for u in units})
    games = sorted({str(g) for u in units for g in u.get('gids', [])})
    if not games:
        games = [f'unit_{i}' for i in range(len(units))]
        gids_by_unit = [[f'unit_{i}'] for i in range(len(units))]
    else:
        gids_by_unit = [list(map(str, u.get('gids', []))) or ['__no_gid__'] for u in units]
        if '__no_gid__' in {g for gs in gids_by_unit for g in gs}:
            games = sorted(set(games) | {'__no_gid__'})
    date_ix = {d: i for i, d in enumerate(dates)}
    game_ix = {g: i for i, g in enumerate(games)}
    unit_date = np.asarray([date_ix[str(u['date_cluster'])] for u in units], dtype=int)
    unit_game_ix = [[game_ix[g] for g in gs if g in game_ix] for gs in gids_by_unit]
    rng = np.random.default_rng(seed)
    date_boot = np.empty(B, dtype=float)
    game_boot = np.empty(B, dtype=float)
    for b in range(B):
        wd = rng.multinomial(len(dates), np.full(len(dates), 1 / len(dates))) if dates else np.ones(1)
        date_w = wd[unit_date] if dates else np.ones(len(units))
        den = float(date_w.sum())
        date_boot[b] = float(np.dot(date_w, roi) / den) if den else point

        wg = rng.multinomial(len(games), np.full(len(games), 1 / len(games))) if games else np.ones(1)
        # A ticket spans several games. Its game-bootstrap weight is the mean
        # resampled multiplicity of its component game clusters (multi-membership).
        gw = np.asarray([
            float(np.mean(wg[ix])) if ix else 1.0 for ix in unit_game_ix
        ], dtype=float)
        den_g = float(gw.sum())
        game_boot[b] = float(np.dot(gw, roi) / den_g) if den_g else point
    ci_date = [float(np.percentile(date_boot, 2.5)), float(np.percentile(date_boot, 97.5))]
    ci_game = [float(np.percentile(game_boot, 2.5)), float(np.percentile(game_boot, 97.5))]
    p_date = float((np.count_nonzero(date_boot <= 0) + 1) / (B + 1))
    p_game = float((np.count_nonzero(game_boot <= 0) + 1) / (B + 1))

    # Bootstrap chronological blocks; each architecture risks 1% of current
    # wealth per two-slate unit. Singles split that exposure 0.5% per date.
    wealth_factors = np.asarray([u['wealth_factor'] for u in units], dtype=float)
    paths = np.ones(B, dtype=float)
    ruin = np.zeros(B, dtype=bool)
    path_len = len(units)
    for b in range(B):
        ix = rng.integers(0, path_len, size=path_len)
        w = 1.0
        hit_ruin = False
        for j in ix:
            w *= max(wealth_factors[j], 1e-12)
            if w <= RUIN_FLOOR:
                hit_ruin = True
        paths[b] = w
        ruin[b] = hit_ruin
    return {
        'n_units': len(units), 'n_date_clusters': len(dates), 'n_game_clusters': len(games),
        'roi': point,
        'hit_rate': float(np.mean([u['hit_rate'] for u in units if u.get('hit_rate') is not None]))
        if any(u.get('hit_rate') is not None for u in units) else None,
        'ci_date': ci_date, 'ci_game': ci_game,
        'p_date_gt0': p_date, 'p_game_gt0': p_game,
        'terminal_wealth_median': float(np.median(paths)),
        'terminal_wealth_ci95': [float(np.percentile(paths, 2.5)), float(np.percentile(paths, 97.5))],
        'ruin_probability_50pct': float(np.mean(ruin)),
        'terminal_wealth_initial': 1.0, 'ruin_definition': 'wealth <= 0.50 of initial at any point',
    }


def bh_adjust(values: list[float]) -> list[float]:
    p = np.asarray(values, dtype=float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n, dtype=float)
    out[order] = np.minimum(ranked, 1.0)
    return out.tolist()


def holm_adjust(values: list[float]) -> list[float]:
    p = np.asarray(values, dtype=float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p)
    sorted_p = p[order]
    adjusted = np.maximum.accumulate((n - np.arange(n)) * sorted_p)
    out = np.empty(n, dtype=float)
    out[order] = np.minimum(adjusted, 1.0)
    return out.tolist()


def day_singles(day: pd.DataFrame, fee_rate: float) -> dict | None:
    if day is None or len(day) == 0:
        return None
    p = day.p_market.to_numpy(float)
    fee = fee_per_contract(p, fee_rate)
    roi = day.hit.to_numpy(float) / (p + fee) - 1.0
    return {
        'roi': float(np.mean(roi)), 'hit_rate': float(day.hit.mean()),
        'n_legs': int(len(day)), 'gids': sorted(day.gid.astype(str).unique().tolist()),
        'returns': roi,
    }


def make_units(test: pd.DataFrame, haircuts: dict, fold_name: str) -> tuple[dict, dict]:
    accepted = test[test.accepted].copy()
    by_date = {str(d): g.copy() for d, g in accepted.groupby('date', sort=True)}
    dates = sorted(test.date.unique())
    day_tickets = {target: {} for target in ['small', 'mid']}
    for d, pool in by_date.items():
        day_tickets['small'][d] = build_ticket(pool, (5, 15), haircuts)
        day_tickets['mid'][d] = build_ticket(pool, (25, 50), haircuts)

    arch_units = {name: [] for name in ARCHES}
    arch_units['maker_zero_fee_stress'] = []
    maker_stress_daily = []
    # Non-overlapping chronological pairs: stage 2 is the next test slate.
    pairs = [(dates[i], dates[i + 1]) for i in range(0, len(dates) - 1, 2)]
    for pair_ix, (d1, d2) in enumerate(pairs):
        p1, p2 = by_date.get(d1), by_date.get(d2)
        if p1 is None or p2 is None:
            continue
        s1_taker = day_singles(p1, FEE_RATE_TAKER)
        s2_taker = day_singles(p2, FEE_RATE_TAKER)
        s1_maker = day_singles(p1, FEE_RATE_MAKER)
        s2_maker = day_singles(p2, FEE_RATE_MAKER)
        s1_zero = day_singles(p1, 0.0)
        s2_zero = day_singles(p2, 0.0)
        block = f'{fold_name}:{d1}|{d2}'
        for name, a, b in [
            ('maker_singles', s1_maker, s2_maker),
            ('taker_singles', s1_taker, s2_taker),
        ]:
            roi = (a['roi'] + b['roi']) / 2.0
            hitrate = (a['hit_rate'] * a['n_legs'] + b['hit_rate'] * b['n_legs']) / (a['n_legs'] + b['n_legs'])
            f = STAKE_FRACTION_BLOCK / 2.0
            wf = (1 + f * a['roi']) * (1 + f * b['roi'])
            arch_units[name].append({
                'roi': roi, 'hit_rate': hitrate, 'date_cluster': block,
                'gids': sorted(set(a['gids']) | set(b['gids'])),
                'wealth_factor': float(wf), 'n_legs': a['n_legs'] + b['n_legs'],
            })
        zero_roi = (s1_zero['roi'] + s2_zero['roi']) / 2.0
        maker_stress_daily.append({'block': block, 'roi_zero_fee': zero_roi})
        zero_hitrate = (s1_zero['hit_rate'] * s1_zero['n_legs'] + s2_zero['hit_rate'] * s2_zero['n_legs']) / (s1_zero['n_legs'] + s2_zero['n_legs'])
        zero_f = STAKE_FRACTION_BLOCK / 2.0
        arch_units['maker_zero_fee_stress'].append({
            'roi': zero_roi, 'hit_rate': zero_hitrate, 'date_cluster': block,
            'gids': sorted(set(s1_zero['gids']) | set(s2_zero['gids'])),
            'wealth_factor': float((1 + zero_f * s1_zero['roi']) * (1 + zero_f * s2_zero['roi'])),
            'n_legs': s1_zero['n_legs'] + s2_zero['n_legs'],
        })

        for name, tgt in [('rollover_2x_5_15', 'small'), ('rollover_2x_25_50', 'mid')]:
            a, b = day_tickets[tgt].get(d1), day_tickets[tgt].get(d2)
            if a is None or b is None:
                continue
            won = bool(a['hit'] and b['hit'])
            payout = float(a['effective_mult'] * b['effective_mult']) if won else 0.0
            roi = payout - 1.0
            arch_units[name].append({
                'roi': roi, 'hit_rate': float(won), 'date_cluster': block,
                'gids': sorted(set(a['gids']) | set(b['gids'])),
                'wealth_factor': float(1 + STAKE_FRACTION_BLOCK * roi),
                'n_legs': a['n_legs'] + b['n_legs'], 'payout': payout,
                'stage1_mult': a['nominal_mult'], 'stage2_mult': b['nominal_mult'],
                'stage1_effective_mult': a['effective_mult'], 'stage2_effective_mult': b['effective_mult'],
                'stage1_won': a['hit'], 'stage2_won': b['hit'],
            })

        combined = pd.concat([p1, p2], ignore_index=True)
        mega = build_ticket(combined, (250, 1000), haircuts)
        if mega is not None:
            payout = float(mega['effective_mult']) if mega['hit'] else 0.0
            roi = payout - 1.0
            arch_units['single_250_1000'].append({
                'roi': roi, 'hit_rate': float(mega['hit']), 'date_cluster': block,
                'gids': mega['gids'],
                'wealth_factor': float(1 + STAKE_FRACTION_BLOCK * roi),
                'n_legs': mega['n_legs'], 'payout': payout,
                'nominal_mult': mega['nominal_mult'], 'effective_mult': mega['effective_mult'],
                'hit': mega['hit'], 'haircut_bucket': mega['haircut_bucket'],
            })
    return arch_units, {
        'n_accepted_legs': int(len(accepted)),
        'n_dates_with_accepted_legs': int(accepted.date.nunique()),
        'n_nonoverlap_date_pairs_with_accepted_legs': int(sum(
            1 for a, b in pairs if a in by_date and b in by_date
        )),
        'n_small_stage_date_tickets': int(sum(x is not None for x in day_tickets['small'].values())),
        'n_mid_stage_date_tickets': int(sum(x is not None for x in day_tickets['mid'].values())),
        'small_stage_ticket_median_legs': float(np.median([x['n_legs'] for x in day_tickets['small'].values() if x]))
        if any(day_tickets['small'].values()) else None,
        'mid_stage_ticket_median_legs': float(np.median([x['n_legs'] for x in day_tickets['mid'].values() if x]))
        if any(day_tickets['mid'].values()) else None,
        'n_zero_fee_singles_blocks': len(maker_stress_daily),
        'maker_zero_fee_stress_roi': float(np.mean([x['roi_zero_fee'] for x in maker_stress_daily]))
        if maker_stress_daily else None,
        'pair_definition': 'non-overlapping consecutive chronological test slate dates; every other date pair',
    }


def architecture_tables(panel: pd.DataFrame, haircuts: dict) -> tuple[list[dict], dict, dict]:
    results = []
    fold_meta = {}
    all_units = {}
    for fi, fold in enumerate(FOLDS):
        train = panel[panel.season.isin(fold['train'])].copy()
        test = panel[panel.season == fold['test']].copy()
        if train.empty or test.empty:
            raise ValueError(f"fold has no rows: {fold['name']}")
        overlap = set(train.gid.unique()) & set(test.gid.unique())
        if overlap:
            raise AssertionError(f"gid overlap in {fold['name']}: {len(overlap)}")
        if max(train.date) >= min(test.date):
            raise AssertionError(f"chronology violation in {fold['name']}")
        gated, gate_meta = apply_fold_gate(train, test)
        units, construction = make_units(gated, haircuts, fold['name'])
        fold_meta[fold['name']] = {
            'train_seasons': fold['train'], 'test_season': fold['test'],
            'train_date_min': min(train.date), 'train_date_max': max(train.date),
            'test_date_min': min(test.date), 'test_date_max': max(test.date),
            'n_train_rows': len(train), 'n_test_rows_high95': len(test),
            'n_train_gids': int(train.gid.nunique()), 'n_test_gids': int(test.gid.nunique()),
            'gid_overlap_count': len(overlap), 'conformal_gate': gate_meta,
            'construction': construction,
        }
        result_arches = list(ARCHES) + ['maker_zero_fee_stress']
        for ai, name in enumerate(result_arches):
            metric = roi_units_and_bootstrap(units[name], SEED + fi * 100 + ai)
            metric['architecture'] = name
            metric['fold'] = fold['name']
            if name == 'maker_zero_fee_stress':
                metric['variant_type'] = 'maker zero-fee stress, not a primary architecture'
            metric['n_components'] = int(sum(u.get('n_legs', 0) for u in units[name]))
            metric['mean_legs_per_unit'] = float(np.mean([u.get('n_legs', 0) for u in units[name]])) if units[name] else None
            results.append(metric)
            all_units[(fold['name'], name)] = units[name]
    # Multiplicity across every architecture x fold x cluster-type ROI>0 test.
    tests = []
    for r in results:
        for cluster in ['date', 'game']:
            pv = r.get(f'p_{cluster}_gt0')
            if pv is not None:
                tests.append((r, cluster, float(pv)))
    if tests:
        bh = bh_adjust([x[2] for x in tests])
        holm = holm_adjust([x[2] for x in tests])
        for (r, cluster, _), q, h in zip(tests, bh, holm):
            r[f'bh_q_{cluster}'] = q
            r[f'holm_p_{cluster}'] = h
    return results, fold_meta, all_units


def build_report(payload: dict) -> str:
    lines = [
        '# FBQ-192: 2-Stage Sequential Rollovers on GH-008 Conformal-Gated 95%+ Legs', '',
        f"**Verdict: {payload['verdict']}**", '',
        '## Scope and data integrity',
        '- Primary walk-forward folds: train 2023-24 → test 2024-25 (F1), then train 2023-24 + 2024-25 → test 2025-26 (F2).',
        '- Source is the allowed `research/freebuff_runs/fs_nba_base.parquet`, six YES alternate rungs, AST/REB only, pregame prior probability ≥0.95; Nov 28-29 are excluded in all seasons.',
        '- Each fold verifies zero `gid` overlap and strict chronology. No 2026-27 YTD outcomes are present; the parquet ends in 2026-04.',
        '- There are no historical Kalshi single-leg asks in the allowed odds-history database: its quote table contains sportsbook providers. `p_implied_yes_k` is used as a book-implied price proxy, so single-leg ROI is not executable Kalshi ROI.',
        '- The supplied RFQ fills cover only 2026-11-25 to 2026-12-16; Nov 28-29 fills are excluded. Their observed all-in fill/fair ratios are used as pooled execution haircuts for historical simulated combos. This future-period calibration is not a strict historical OOS execution test.',
        '- Dec 1-16/21 real-ask forward sanity test is unavailable: the allowed derived NBA panel ends 2026-04, and the supplied RFQ file contains combo fills, not matched AST/REB real-ask legs.', '',
        '## Gate and economics',
        '- Per fold, the ≥95% AST/REB training rows are sorted by date; the earliest 70% of training dates fit the isotonic/inductive Venn-Abers map and the final 30% calibrate the one-sided 90% absolute-error lower bound.',
        '- A test leg passes only when `p_low > p_market + ceil(0.07 × p_market × (1 − p_market) × 100) / 100`. This is a conservative proxy-price gate; it corrects the fee formula used in the prior GH-008 script.',
        '- Maker singles use the requested cent-rounded 1.75% fee formula; zero-fee maker is reported as a stress check. Taker singles use 7%.',
        '- Maker singles assume every resting order fills at the book-implied proxy price; no historical Kalshi maker execution/queue data exist in these sources.',
        '- Combo payout uses `posted_multiple × median observed all-in RFQ fill/fair` by posted-multiple bucket. The factor already includes execution fees, is capped at 1.0, and is not fee-charged twice.',
        '- Ticket legs are ranked by conformal surplus and added until their nominal product price enters the requested target band. A rollover uses the next chronological test slate as stage 2; pairs do not overlap. The 250-1000x single is built over the same two-slate window.',
        '- Terminal wealth compounds 1% of current wealth per two-slate block; singles split this 0.5% per slate. “Ruin” is a path falling to ≤50% of starting wealth. Ticket settlements use observed leg outcomes, so results are historical reconstructed combos, not observed Kalshi combo settlements.', '',
        '## Fold gate counts and ticket availability',
        '| Fold | Test high-p rows | Gate accepted | Accepted dates | 5-15x stage tickets | 25-50x stage tickets | Zero-fee maker ROI stress |',
        '|---|---:|---:|---:|---:|---:|---:|',
    ]
    for fold, m in payload['folds'].items():
        g, c = m['conformal_gate'], m['construction']
        lines.append(f"| {fold} | {g['n_test_high95']} | {g['n_accepted']} | {g['n_dates_with_gate_rows']} | {c['n_small_stage_date_tickets']} | {c['n_mid_stage_date_tickets']} | {c['maker_zero_fee_stress_roi']:+.4f} |")
    lines += ['', '## Empirical RFQ haircut inputs', '| Posted multiple bucket | n fills | Median all-in fill/fair |', '|---|---:|---:|']
    for bucket, rec in payload['rfq_haircuts'].items():
        h = 'n/a' if rec['median_allin_haircut'] is None else f"{rec['median_allin_haircut']:.4f}"
        lines.append(f"| {bucket} | {rec['n']} | {h} |")
    lines += ['', '## OOS architecture results',
              'ROI is mean realized net payout per unit initial stake in each architecture unit. CIs are 2,000-replicate percentile bootstraps. The game CI for multi-game tickets is a component-game multi-membership bootstrap: a ticket receives the mean resampled multiplicity of its component `gid`s; date CI resamples non-overlapping two-slate blocks.',
              '', '| Fold | Architecture | Units | ROI | Date 95% CI | Game 95% CI | Hit rate | Median terminal wealth | P(ruin) | BH q date/game | Holm p date/game |',
              '|---|---|---:|---:|---|---|---:|---:|---:|---|---|']
    for r in payload['results']:
        def fmt_ci(x):
            return 'n/a' if not x or x[0] is None else f"[{x[0]:+.4f}, {x[1]:+.4f}]"
        roi = 'n/a' if r['roi'] is None else f"{r['roi']:+.4f}"
        hit = 'n/a' if r['hit_rate'] is None else f"{r['hit_rate']:.4f}"
        tw = 'n/a' if r['terminal_wealth_median'] is None else f"{r['terminal_wealth_median']:.4f}"
        ruin = 'n/a' if r['ruin_probability_50pct'] is None else f"{r['ruin_probability_50pct']:.3f}"
        q = f"{r.get('bh_q_date', float('nan')):.3f}/{r.get('bh_q_game', float('nan')):.3f}" if r['roi'] is not None else 'n/a'
        h = f"{r.get('holm_p_date', float('nan')):.3f}/{r.get('holm_p_game', float('nan')):.3f}" if r['roi'] is not None else 'n/a'
        lines.append(f"| {r['fold']} | {r['architecture']} | {r['n_units']} | {roi} | {fmt_ci(r['ci_date'])} | {fmt_ci(r['ci_game'])} | {hit} | {tw} | {ruin} | {q} | {h} |")
    lines += ['', '## Interpretation and pass/fail',
              '- `EDGE` requires a positive exact post-fee executable OOS ROI whose date-clustered 95% CI is entirely above zero in both F1 and F2, and multiplicity-adjusted q ≤0.05. The historical single-leg prices here are sportsbook-implied proxies, so that deployable edge condition cannot be established from this data.',
              '- `DEPLOYABLE FIX` additionally requires strict rollover dominance over the 250-1000x ticket on OOS expected payout and terminal wealth across both folds. Any unavailable architecture or non-positive evidence fails this gate.',
              '- Overall verdict follows the requested gate: **NO EDGE**. This is not a finding that a particular strategy loses on executable Kalshi prices; the primary executable quote panel is absent, and the rollover ticket sample may be sparse.',
              '', '## Multiplicity and limitations',
              '- Benjamini-Hochberg and Holm corrections cover all five primary architectures plus the zero-fee maker stress variant × fold × cluster type (up to 24 tests).',
              '- Outcomes within a ticket are observed jointly, but fills, market-side prices, and ticket settlements are reconstructed/proxied; no bets, RFQs, or live APIs were used.',
        '- Table hit rate is leg-level for singles and full-ticket/full-rollover success rate for combo architectures. A slate-date portfolio contains alternate rungs of AST/REB markets, which can be correlated within player and game. Game-cluster CIs use multi-membership weights as described above; date-cluster CIs retain full date/block outcomes.',
              '- The RFQ fill/fair sample is small and later than the historical walk-forward outcomes. Its bucket medians are conditional observed fills, not fill probabilities; this study cannot establish the probability that a hypothetical ticket would execute.',
              '- No Nov 28-29 observations are included in training, calibration, execution estimation, or evaluation.', '',
              '## Artifacts',
              '- `fbq192_conformal_gated_2stage_rollover.py`',
              '- `fbq192_conformal_gated_2stage_rollover.json`',
              '- `fbq192_conformal_gated_2stage_rollover.md`', '']
    return '\n'.join(lines)


def main() -> None:
    panel = load_panel()
    haircuts = load_rfq_haircuts()
    results, folds, _ = architecture_tables(panel, haircuts)
    # EDGE is impossible to certify as executable from proxy single prices; do
    # not let synthetic historical tickets override that data limitation.
    verdict = 'NO EDGE'
    payload = {
        'study_id': 'FBQ-192', 'verdict': verdict,
        'data': {
            'primary_parquet': str(PARQUET.relative_to(Path('/workspace/master-betting'))),
            'rfq_fills': str(RFQ_CSV.relative_to(Path('/workspace/master-betting'))),
            'n_panel_rows': int(len(panel)),
            'panel_date_min': str(panel.date.min()), 'panel_date_max': str(panel.date.max()),
            'seasons': sorted(panel.season.unique().tolist()),
            'stats': ['ast', 'reb'], 'side': 'YES only', 'rungs': list(range(1, 7)),
            'nov28_29_excluded': True, 'kalshi_single_leg_quotes_available': False,
            'forward_real_ask_sanity_available': False,
        },
        'method': {
            'conformal_target_coverage': 1.0 - ALPHA,
            'exact_taker_fee': 'ceil(0.07*p*(1-p)*100)/100 dollars/contract',
            'exact_maker_fee': 'ceil(0.0175*p*(1-p)*100)/100 dollars/contract',
            'maker_zero_fee_stress': True,
            'gate': 'p_low > p_market + exact taker fee',
            'rfq_combo_factor': 'median all-in fill_fair_a by posted multiple bucket; cap 1.0; fee already embedded',
            'bootstrap_replicates': B,
            'multiplicity': 'BH and Holm across all architecture x fold x date/game ROI tests',
            'risk_fraction_per_two_slate_unit': STAKE_FRACTION_BLOCK,
            'singles_risk_fraction_per_slate': STAKE_FRACTION_BLOCK / 2,
            'ruin_threshold': RUIN_FLOOR,
        },
        'folds': folds, 'rfq_haircuts': haircuts, 'results': results,
        'limitations': [
            'Book-implied historical prices are not executable Kalshi single-leg asks.',
            'RFQ haircuts are estimated from 2026-11-25..2026-12-16 observed fills and are later than primary outcome folds.',
            'No matched December real-ask AST/REB leg panel or 2026-27 YTD NBA outcome panel is available.',
            'Ticket outcomes are reconstructed from observed leg outcomes; combo RFQ fills/settlements are not observed for these historical tickets.',
        ],
    }
    OUT_JSON.write_text(json.dumps(clean(payload), indent=2, sort_keys=True) + '\n')
    OUT_MD.write_text(build_report(payload))
    print(f"verdict={verdict} rows={len(panel)} report={OUT_MD.name} json={OUT_JSON.name}")


if __name__ == '__main__':
    main()
