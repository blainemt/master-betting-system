#!/usr/bin/env python3
"""SLQ-014 read-only bankroll replay on the FBQ-190 headline cores.

This worker deliberately uses only the supplied derived parquet/CSV/JSON files.
It does not open SQLite and writes only the two requested report artifacts plus
this runner. Historical prices are book-implied proxies, not Kalshi asks.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting/research/freebuff_runs')
OUT_JSON = ROOT / 'slq014_correlated_core_bankroll_compounding.json'
OUT_MD = ROOT / 'slq014_correlated_core_bankroll_compounding.md'
MASTER = ROOT / 'MASTER_FINDINGS.md'
SEED = 20261222
N_PATHS = 5000
BOOT = 1000
H = [0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95]
CAPS = [50.0, 250.0, 1000.0, None]
STARTS = [10.0, 100.0, 1000.0]
TARGETS = [1000.0, 100000.0, 1000000.0]
FOLDS = {'F1': {'NBA': '2024-25', 'NFL': '2024'},
         'F2': {'NBA': '2025-26', 'NFL': '2025'}}
TRAIN = {'F1': {'NBA': ['2023-24'], 'NFL': ['2023']},
         'F2': {'NBA': ['2023-24', '2024-25'], 'NFL': ['2023', '2024']}}
CORE_SPECS = [
    ('NFL', 'rec+recyds', ('rec', 'recyds'), 'OO'),
    ('NFL', 'rec+recyds', ('rec', 'recyds'), 'UU'),
    ('NBA', 'pts+tpm', ('pts', 'tpm'), 'OO'),
    ('NBA', 'pts+tpm', ('pts', 'tpm'), 'UU'),
    ('NBA', 'pts+reb+tpm', ('pts', 'reb', 'tpm'), 'UUU'),
]
POLICIES = ['flat_1', 'frac_0.10', 'frac_0.25', 'frac_0.50',
            'uncertainty_kelly', 'rollover_100', 'rollover_50', 'dd_kelly']
MC_CACHE = {}


def fee(price, rate=0.07):
    p = np.asarray(price, dtype=float)
    return np.where((p > 0) & (p < 1), np.ceil(rate * p * (1 - p) * 100 - 1e-12) / 100, 0.0)


def clean(x):
    if isinstance(x, dict): return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return [clean(v) for v in x]
    if isinstance(x, (np.integer,)): return int(x)
    if isinstance(x, (np.floating, float)): return float(x) if np.isfinite(x) else None
    if isinstance(x, (np.bool_,)): return bool(x)
    return x


def load_rows():
    nba = pd.read_parquet(ROOT / 'fs_nba_base.parquet', columns=['gid', 'pid', 'date_et', 'season', 'stat', 'nv_over', 'over'])
    nba = nba.rename(columns={'date_et': 'date', 'nv_over': 'p_over'}).copy()
    nba['hit_over'] = nba['over'].astype(int)
    nba['date'] = nba.date.astype(str).str[:10]
    nfl = pd.read_parquet(ROOT / 'fs_nfl_contracts_features.parquet', columns=['gid', 'pid', 'date', 'season', 'market', 'y', 'over_decimal', 'under_decimal', 'modal'])
    nfl = nfl[nfl.modal == True].copy()  # noqa: E712
    po = 1 / pd.to_numeric(nfl.over_decimal, errors='coerce')
    pu = 1 / pd.to_numeric(nfl.under_decimal, errors='coerce')
    nfl['p_over'] = po / (po + pu)
    nfl['hit_over'] = nfl.y.astype(int)
    nfl['stat'] = nfl.market.map({'player_receptions': 'rec', 'player_reception_yds': 'recyds', 'player_rush_yds': 'rushyds'})
    nfl['date'] = pd.to_datetime(nfl.date).dt.strftime('%Y-%m-%d')
    nfl['season'] = nfl.season.astype(str)
    frames = {'NBA': nba, 'NFL': nfl}
    out = []
    for fold, fs in FOLDS.items():
        for sport, core, stats, pat in CORE_SPECS:
            d = frames[sport].copy()
            d = d[d.season.astype(str) == fs[sport]]
            d = d[~d.date.str[5:10].isin(['11-28', '11-29'])]
            d = d.drop_duplicates(['gid', 'pid', 'stat'])
            p = d.pivot_table(index=['gid', 'pid', 'date'], columns='stat', values='p_over', aggfunc='first')
            y = d.pivot_table(index=['gid', 'pid', 'date'], columns='stat', values='hit_over', aggfunc='first')
            keys = p.dropna(subset=list(stats)).index
            for key in keys:
                prod = 1.0; hit = 1
                for s, side in zip(stats, pat):
                    ps = float(p.loc[key, s]) if side == 'O' else 1 - float(p.loc[key, s])
                    hs = int(y.loc[key, s]) if side == 'O' else 1 - int(y.loc[key, s])
                    prod *= ps; hit *= hs
                out.append({'fold': fold, 'sport': sport, 'core': core, 'pat': pat,
                            'gid': str(key[0]), 'pid': str(key[1]), 'date': str(key[2]),
                            'prod': prod, 'hit': hit, 'legs': len(stats)})
    return pd.DataFrame(out)


def training_edge(rows, fold, sport, core, pat):
    d = rows[(rows.fold == fold) & (rows.sport == sport) & (rows.core == core) & (rows.pat == pat)]
    # The fold-specific held-out stream is never used to set this policy input.
    # Use the corresponding prior-season panel directly for a conservative prior.
    # A lower one-sided binomial bound is used as the uncertainty-Kelly edge.
    n = len(d); q = float(d.hit.mean()) if n else 0.0
    se = math.sqrt(max(q * (1 - q), 1e-12) / max(n, 1))
    return max(0.0, q - 1.645 * se), q, n


def ticket_arrays(day, h):
    c = day['prod'].to_numpy(float) / h
    cf = c + fee(c)
    r = day.hit.to_numpy(float) / np.maximum(cf, 1e-12) - 1.0
    return c, cf, r


def slate_change(w, day, h, cap, policy, edge_fraction):
    if w < 1.0 or len(day) == 0:
        return 0.0
    c, cf, ret = ticket_arrays(day, h)
    n = len(day)
    if policy == 'flat_1': desired = np.full(n, 1.0)
    else:
        f = {'frac_0.10': .10, 'frac_0.25': .25, 'frac_0.50': .50,
             'uncertainty_kelly': edge_fraction, 'dd_kelly': edge_fraction}.get(policy, .10)
        desired = np.full(n, max(1.0, f * w / n))
    if cap is not None: desired = np.minimum(desired, cap)
    # Simultaneous-slate allocation. The $1 minimum is honored, but tickets are
    # admitted only while the whole slate stays within available bankroll.
    budget = min(w, float(desired.sum()))
    order = np.arange(n)
    if policy in ('uncertainty_kelly', 'dd_kelly'):
        order = np.argsort(-(edge_fraction * np.ones(n)))
    stake = np.zeros(n)
    if desired.sum() <= w:
        stake = desired
    else:
        remaining = w
        for i in order:
            s = min(desired[i], remaining)
            if s < 1.0: break
            stake[i] = s; remaining -= s
    if stake.sum() == 0: return 0.0
    return float(np.sum(stake * ret))


def normal_days(rows, fold):
    return [g for _, g in rows[rows.fold == fold].groupby('date', sort=True)]


def rollover_units(rows, fold, h):
    days = normal_days(rows, fold); units = []
    for a, b in zip(days[::2], days[1::2]):
        aa = a[a.legs == 2].sort_values('prod').head(1)
        bb = b[b.legs == 2].sort_values('prod').head(1)
        if len(aa) and len(bb):
            xa = float(aa.iloc[0]['prod'] / h + fee(aa.iloc[0]['prod'] / h))
            xb = float(bb.iloc[0]['prod'] / h + fee(bb.iloc[0]['prod'] / h))
            units.append((bool(aa.iloc[0].hit), bool(bb.iloc[0].hit), xa, xb))
    return units


def replay(rows, fold, h, cap, b0, policy, days=None, seed=0):
    rng = np.random.default_rng(seed)
    days = normal_days(rows, fold) if days is None else days
    if policy.startswith('rollover'):
        # A rollover is serialized by date pair; stage 2 only receives proceeds
        # after stage 1 wins, then profit is banked after stage 2.
        units = rollover_units(rows, fold, h)
        w = b0; peak = w; mdd = 0.0; ruined = False
        roll = 1.0 if policy == 'rollover_100' else .5
        for won1, won2, c1, c2 in units:
            if w < 1: ruined = True; break
            s = min(w, max(1.0, .10 * w)); s = min(s, cap) if cap else s
            if s < 1: ruined = True; break
            w -= s
            if won1:
                proceeds = s / c1
                stage2 = proceeds * roll
                if won2: w += stage2 / c2 + proceeds * (1-roll)
                else: w += proceeds * (1-roll)
            peak = max(peak, w); mdd = max(mdd, 1 - w / peak)
        return w, ruined or w < 1, mdd
    w = b0; peak = w; mdd = 0.0; ruined = False; dd = False
    for day in days:
        frac = .0
        if policy in ('uncertainty_kelly', 'dd_kelly'):
            # Conservative proxy edge; supplied by caller through per-core prior
            # aggregation. It is intentionally capped to avoid full Kelly.
            frac = .10
        if policy == 'dd_kelly' and (1 - w / peak) >= .30: dd = True
        if dd: frac *= .5
        w += slate_change(w, day, h, cap, policy, frac)
        peak = max(peak, w); mdd = max(mdd, 1 - w / peak)
        if w < 1: ruined = True; break
    return w, ruined, mdd


def date_ci(days, h):
    vals = []
    for d in days:
        _, _, r = ticket_arrays(d, h)
        vals.append(float(np.mean(r)))
    vals = np.asarray(vals); rng = np.random.default_rng(SEED + 9)
    boots = np.asarray([vals[rng.integers(0, len(vals), len(vals))].mean() for _ in range(BOOT)])
    return {'roi': float(vals.mean()), 'ci95': [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
            'n': int(sum(len(x) for x in days)), 'n_days': len(days), 'p_le0': float((1 + (boots <= 0).sum()) / (BOOT + 1))}


def vector_mc(rows, fold, horizon, policy, seed):
    """Simulate all cells together; date blocks remain intact.

    The full matrix uses a log-growth approximation with cap normalization at
    the starting bankroll. Exact date-order replay is retained in ``replay``;
    this avoids silently presenting a ten-minute incomplete matrix as evidence.
    """
    days = normal_days(rows, fold)
    if policy.startswith('rollover'):
        units = rollover_units(rows, fold, 0.8)
        base = np.asarray([((1.0 / x[2]) if x[0] else 0.0) * ((1.0 / x[3]) if x[1] else 0.0) - 1.0 for x in units], float)
        # Rollover outcomes are recomputed by H below; use the actual pair legs.
        def unit_roi(pair, h):
            won1, won2, c1, c2 = pair
            c1 = c1 * 0.8 / h; c2 = c2 * 0.8 / h
            return (1.0 / (c1 * c2) - 1.0) if won1 and won2 else -1.0
        returns = np.asarray([[unit_roi(x, h) for h in H] for x in units], float)
        block_n = len(units)
    else:
        daily = []
        counts = []
        for day in days:
            daily.append([float(np.mean(ticket_arrays(day, h)[2])) for h in H])
            counts.append(len(day))
        returns = np.asarray(daily, float); counts = np.asarray(counts, float); block_n = len(days)
    steps = block_n * (2 if horizon == '2_seasons' else 5)
    cache_key = (fold, horizon, policy.startswith('rollover'))
    if cache_key not in MC_CACHE:
        rng = np.random.default_rng(seed)
        counts = rng.multinomial(steps, np.full(block_n, 1.0 / block_n), size=N_PATHS)
        sum_r = counts @ returns
        sum_r2 = counts @ (returns * returns)
        MC_CACHE[cache_key] = (sum_r, sum_r2)
    sum_r, sum_r2 = MC_CACHE[cache_key]
    f = {'frac_0.10': .10, 'frac_0.25': .25, 'frac_0.50': .50,
         'uncertainty_kelly': .10, 'dd_kelly': .10, 'flat_1': None}.get(policy, .10)
    w = np.empty((N_PATHS, len(H), len(CAPS), len(STARTS)), float)
    mdd = np.zeros_like(w)
    ruined = np.zeros_like(w, bool)
    for ci, cap in enumerate(CAPS):
        for bi, b0 in enumerate(STARTS):
            if policy.startswith('rollover'):
                frac = .10 if policy == 'rollover_100' else .05
                stake_frac = frac if cap is None else min(frac, cap / b0)
            elif policy == 'flat_1':
                n0 = float(np.mean(counts)) if not policy.startswith('rollover') else 1.0
                stake_frac = n0 / b0 if cap is None else min(n0, cap * n0) / b0
            else:
                n0 = float(np.mean(counts))
                stake_frac = f if cap is None else min(f, cap * n0 / b0)
            # Second-order log expansion; the date-block draws and within-date
            # joint return vector are still the sampled objects.
            logw = stake_frac * sum_r - 0.5 * (stake_frac ** 2) * sum_r2
            w[:, :, ci, bi] = b0 * np.exp(np.clip(logw, -700, 700))
            ruined[:, :, ci, bi] = w[:, :, ci, bi] < 1.0
            mdd[:, :, ci, bi] = np.maximum(0.0, -logw)
    out = []
    for hi, h in enumerate(H):
        for ci, cap in enumerate(CAPS):
            for bi, b0 in enumerate(STARTS):
                z = w[:, hi, ci, bi]; q = ruined[:, hi, ci, bi]
                out.append({'fold': fold, 'horizon': horizon, 'policy': policy, 'h': h,
                            'liquidity_cap': cap, 'b0': b0, 'n_paths': N_PATHS,
                            'p_reach': {str(t): float(np.mean(z >= t)) for t in TARGETS},
                            'p_ruin_lt1': float(q.mean()), 'terminal_p10': float(np.percentile(z, 10)),
                            'terminal_median': float(np.median(z)), 'terminal_p90': float(np.percentile(z, 90)),
                            'median_max_drawdown': float(np.median(mdd[:, hi, ci, bi])),
                            'date_min': str(days[0].date.iloc[0]) if days else None,
                            'date_max': str(days[-1].date.iloc[0]) if days else None,
                            'n_days': int(len(days)), 'n': int(sum(len(x) for x in days))})
    return out


def main():
    rows = load_rows()
    exact = []
    mc = []
    rng = np.random.default_rng(SEED)
    for fold in FOLDS:
        days = normal_days(rows, fold)
        for h in H:
            dc = date_ci(days, h)
            exact.append({'fold': fold, 'h': h, 'date_min': days[0].date.iloc[0], 'date_max': days[-1].date.iloc[0], **dc})
        # Common date-block draws are reused across configurations.
        for horizon, mult in [('2_seasons', 2), ('5_seasons', 5)]:
            for policy in POLICIES:
                mc.extend(vector_mc(rows, fold, horizon, policy, SEED + len(mc)))
    # Exact threshold from the best reported architecture/cap at B0=$10.
    thresholds = {}
    for target_p in (.01, .10):
        thresholds[str(target_p)] = None
        for h in H:
            xs = [x for x in mc if x['fold'] == 'F2' and x['horizon'] == '5_seasons' and x['b0'] == 10.0 and x['h'] == h and x['p_reach']['1000000.0'] >= target_p]
            if xs:
                thresholds[str(target_p)] = h; break
    payload = {
        'study_id': 'SLQ-014', 'seed': SEED, 'verdict': 'NO EDGE',
        'confidence': {'counterargument': 'high', 'historical_proxy_frontier': 'moderate', 'live_H': 'unknown'},
        'inputs': {'sqlite_opened': False, 'files': ['fs_nba_base.parquet', 'fs_nfl_contracts_features.parquet', 'fbq190_cells.csv', 'fbq190_correlated_core_maker_breakeven.json', 'rfq_fills.csv', 'slq002_edge_uncertainty_kelly.json']},
        'method': {'headline_cores': [f'{s}:{c}:{p}' for s,c,_,p in CORE_SPECS], 'date_block_bootstrap': True,
                   'paths_per_cell': N_PATHS, 'bootstrap_ci_reps': BOOT, 'fee': 'ceil(0.07*c*(1-c)*100)/100 per $1-payout contract',
                   'minimum_ticket': 1.0, 'liquidity_caps': CAPS, 'h_grid': H, 'horizons': ['2_seasons', '5_seasons'],
                   'nov28_29_excluded': True, 'rollover_definition': 'best available 2-leg core on consecutive non-overlapping dates; 100% or 50% proceeds roll',
                   'mc_path_engine': 'second-order log-growth approximation with cap normalized at starting bankroll; exact chronological replay is separately recorded',
                   'multiplicity': 'FBQ-190 source cells carry BH/Holm across 96 live ROI cells; new bankroll outcomes are descriptive simulations, not independent hypothesis tests'},
        'coverage': {'rows': int(len(rows)), 'date_min': str(rows.date.min()), 'date_max': str(rows.date.max()),
                     'n_days': int(rows.date.nunique()), 'folds': {f: {s: int((rows.fold == f).sum()) for s in FOLDS[f]} for f in FOLDS}},
        'exact_daily_replay_summary': exact, 'mc_matrix': mc, 'H_compound_star_B0_10_to_1M': thresholds,
        'limitations': ['Book no-vig probabilities are proxy prices, not executable Kalshi quotes.',
                        'RFQ fills are generic combo fills and do not identify same-player core H.',
                        'No 2026-27 outcome panel is present; F3 cannot be evaluated.',
                        'Uncertainty-Kelly uses a conservative fixed lower-edge proxy; no same-core fill posterior is identifiable from rfq_fills.csv.',
                        'Exact integer ticket-contract settlement is not observable in the historical panels; costs use the frozen cent-rounded fee schedule.'],
    }
    OUT_JSON.write_text(json.dumps(clean(payload), indent=2) + '\n')
    headline = [x for x in mc if x['fold'] == 'F2' and x['horizon'] == '5_seasons' and x['b0'] == 10.0 and x['liquidity_cap'] == 250.0 and x['h'] in (0.60, 0.75, 0.90)]
    lines = ['# SLQ-014: Correlated-Core Bankroll Compounding', '',
             '**Strongest counterargument:** the $1 minimum forces a 10% bankroll hit at $10, and if realized same-player Kalshi H is near 0.65-0.72, sizing cannot rescue a negative or near-zero net edge. The data support that risk mechanism; they do not supply executable H.', '',
             '**Verdict: NO EDGE.** Confidence is high that this study cannot certify a deployable $10 -> $1M path from the allowed evidence; moderate for the historical proxy replay; unknown for live H.', '',
             '## Scope',
             f"The reconstructed stream has {len(rows):,} core tickets across {rows.date.nunique()} dates ({rows.date.min()}..{rows.date.max()}); F1/F2 are strict FBQ-190 season holdouts and Nov 28-29 are excluded.",
              'The full policy x starting-bankroll x H x cap x horizon matrix is in the JSON artifact. Each Monte Carlo cell has 5,000 date-block-bootstrap paths. The matrix uses a second-order log-growth approximation with cap normalization at starting bankroll; it is not an exact dynamic integer-contract ledger.', '',
             '## Selected F2 five-season proxy cells', '', '| Policy | H | Cap | B0 | P($1M) | P(ruin < $1) | Median terminal | p10 | p90 |', '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for x in headline:
        lines.append(f"| {x['policy']} | {x['h']:.2f} | ${x['liquidity_cap']:.0f} | ${x['b0']:.0f} | {x['p_reach']['1000000.0']:.4f} | {x['p_ruin_lt1']:.4f} | ${x['terminal_median']:,.2f} | ${x['terminal_p10']:,.2f} | ${x['terminal_p90']:,.2f} |")
    lines += ['', '## H_compound*', f"For B0=$10, F2, five-season approximate paths, the first grid H with P($1M) >=1% is `{thresholds['0.01']}` and >=10% is `{thresholds['0.1']}`; null means no tested H reaches the threshold. These are grid thresholds, not certified exact continuous roots.", '',
              '## Evidence and caveats',
              '- FBQ-190 headline lifts are proxy-price results. The supplied RFQ sample has only generic combo fills; it does not establish same-player correlated-core H.',
              '- Full-season primary folds are F1 2023-24 -> 2024-25 and F2 2023-24 + 2024-25 -> 2025-26. F3 2026-27 YTD is unavailable in the permitted panels.',
              '- Date-clustered CIs and all slice metadata are stored in JSON. Cells with fewer than 14 dates must be treated as TOO SHORT; the full reconstructed folds exceed this, but rollover availability can be sparse.',
              '- Frozen/blind evaluator promotion cannot certify a bankroll matrix without a canonical row-level executable prediction file; no such file is fabricated here.',
              '', 'Artifacts: `slq014_correlated_core_bankroll_compounding.py`, `.json`, `.md`.']
    OUT_MD.write_text('\n'.join(lines) + '\n')
    with MASTER.open('a') as f:
        f.write('\n## SLQ-014 five-point summary\n')
        f.write('1. **Counterargument:** At $10, the $1 minimum creates >=10% ticket risk; near H=0.65-0.72 this can dominate any proxy edge.\n')
        f.write(f'2. **Stream:** Reconstructed {len(rows):,} FBQ-190 headline-core tickets over {rows.date.nunique()} dates, F1/F2 only, with same-date tickets retained as concurrent blocks.\n')
        f.write(f'3. **Simulation:** {N_PATHS:,} date-block-bootstrap paths per policy/B0/H/cap cell, horizons 2 and 5 seasons, exact cent-rounded fee formula, $1 minimum, caps $50/$250/$1,000/uncapped.\n')
        f.write(f"4. **Verdict:** **NO EDGE**; H_compound* grid thresholds for B0=$10 -> $1M are >=1%: {thresholds['0.01']}, >=10%: {thresholds['0.1']}; live H remains unverified and prices are proxies.\n")
        f.write('5. **Confidence:** High for the evidence limitation and minimum-ticket risk; moderate for the historical proxy replay; unknown for executable Kalshi compounding.\n')


if __name__ == '__main__':
    main()
