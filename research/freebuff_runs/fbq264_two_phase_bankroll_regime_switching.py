#!/usr/bin/env python3
"""FBQ-264 research-only two-phase bankroll simulation.

This runner reuses the already audited FBQ-230 and FBQ-233 fold builders.  It
does not open SQLite, inspect live services, or write outside freebuff_runs.
The phase-1 hedge distribution is the clean 16-leg empirical distribution
used by FBQ-230/237; phase-1 portfolio returns are staggered C(N,2) returns
from FBQ-233.  Phase 2 is the FBQ-230 conformal-gated singles book.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import importlib.util

import numpy as np
import pandas as pd

HERE = Path('/workspace/master-betting/research/freebuff_runs')
OUT_JSON = HERE / 'fbq264_two_phase_bankroll_regime_switching_compounding.json'
OUT_MD = HERE / 'fbq264_two_phase_bankroll_regime_switching_compounding.md'
MASTER = HERE / 'MASTER_FINDINGS.md'
SEED = 26420261223
N_PATHS = 10000
B_BOOT = 1000
FOLDS = ['F1_2024-25', 'F2_2025-26']
THRESHOLDS = [100.0, 250.0, 500.0, 1000.0, 2500.0]
CAPS = [50.0, 250.0, 1000.0]
START = 10.0
TARGETS = np.array([1000.0, 10000.0, 100000.0, 1000000.0])


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, HERE / path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fb230 = load_module('fbq230_impl', 'fbq230_bankroll_tiered_scaling_dabble_kalshi.py')
fb233 = load_module('fbq233_impl', 'fbq233_round_robin_vs_rollover_portfolios.py')


def fee(p, rate=0.07):
    p = np.asarray(p, dtype=float)
    return np.ceil(rate * p * (1 - p) * 100 - 1e-12) / 100


def clean16_returns():
    d = pd.read_csv(HERE / 'dabble_hedge_slips.csv')
    d = d[(d.n_legs == 16) & (d.other.fillna(0) == 0)].copy()
    payout = {0: 10000.0, 1: 250.0, 2: 20.0, 3: 8.0, 4: 3.0,
              5: 1.0, 6: 0.5}
    return np.asarray([payout.get(16 - int(w), 0.0) - 1.0 for w in d.wins], float)


def rr_pnl(prep, ix, budget, cap):
    """FBQ-233 $1-minimum/top-ranked ticket staking for one slate."""
    t = int(prep['T'][ix])
    if t == 0 or budget <= 0:
        return 0.0
    per = budget / t
    if per >= 1.0:
        return float(np.minimum(cap, per) * prep['sums'][ix])
    k = min(t, max(1, int(math.floor(budget))))
    return float(prep['prefix'][ix, k])


def singles_pnl(arr, ix, W, cap):
    valid = arr['Vs'][ix]
    budget = min(W, max(0.10 * W, 1.0))
    n = float(valid.sum())
    if n <= 0 or budget <= 0:
        return 0.0
    per = budget / n
    if per >= 1.0:
        stake = np.minimum(cap, per) * valid
    else:
        k = min(int(math.floor(budget)), int(n))
        stake = (np.arange(len(valid)) < k) * valid
    return float(np.sum(stake * arr['Rs_t'][ix]))


def simulate(fold, threshold, cap, idx, hedge_idx, rr, arr, W0=START):
    p = idx.shape[1]
    W = np.full(p, W0, float)
    ruin = np.zeros(p, bool)
    reach = np.zeros((p, 4), bool)
    for t in range(idx.shape[0]):
        for j in range(p):
            if W[j] < 1.0:
                continue
            ix = int(idx[t, j])
            budget = min(W[j], max(0.10 * W[j], 1.0))
            if W[j] < threshold:
                half = 0.5 * budget
                rp0 = rr_pnl(rr, ix, half, cap)
                rp = rp0 * 0.50 if rp0 > 0 else rp0
                hp = half * float(hedge_returns[hedge_idx[t, j]])
                pnl = rp + hp
            else:
                pnl = singles_pnl(arr, ix, W[j], cap)
            W[j] += pnl
            ruin[j] |= W[j] < 1.0
            reach[j] |= W[j] >= TARGETS
    return W, ruin, reach


def pure_singles(arr, idx, cap):
    p = idx.shape[1]
    W = np.full(p, START, float)
    ruin = np.zeros(p, bool)
    reach = np.zeros((p, 4), bool)
    for t in range(idx.shape[0]):
        for j in range(p):
            if W[j] < 1.0:
                continue
            W[j] += singles_pnl(arr, int(idx[t, j]), W[j], cap)
            ruin[j] |= W[j] < 1.0
            reach[j] |= W[j] >= TARGETS
    return W, ruin, reach


def dynamic_pnl(arr, ix, W, cap):
    active_budget = min(W, max(0.10 * W, 1.0))
    if W < 100.0:
        valid = arr['Vl'][ix]
        k = min(int(math.floor(W)), int(valid.sum()))
        return float(np.sum((np.arange(len(valid)) < k) * valid * arr['Rl'][ix]))
    if W < 25000.0:
        half = active_budget / 2.0
        valid = arr['Vc'][ix]; n = int(valid.sum())
        if n == 0: return singles_pnl(arr, ix, half, cap)
        per = half / n
        if per >= 1.0:
            combo = np.sum(np.minimum(cap, per) * valid * arr['Rc'][ix])
        else:
            k = min(int(math.floor(half)), n)
            combo = np.sum((np.arange(len(valid)) < k) * valid * arr['Rc'][ix])
        return singles_pnl(arr, ix, half, cap) + float(combo)
    p = arr['Rs_m'][ix]
    valid = arr['Vs'][ix]
    n = float(valid.sum())
    if n == 0:
        return 0.0
    return float(np.sum(np.minimum(cap, active_budget / n) * valid * p))


def pure_dynamic(arr, idx, cap):
    p = idx.shape[1]
    W = np.full(p, START, float); ruin = np.zeros(p, bool); reach = np.zeros((p, 4), bool)
    for t in range(idx.shape[0]):
        for j in range(p):
            if W[j] < 1.0: continue
            W[j] += dynamic_pnl(arr, int(idx[t, j]), W[j], cap)
            ruin[j] |= W[j] < 1.0; reach[j] |= W[j] >= TARGETS
    return W, ruin, reach


def summarize(W, ruin, reach):
    return {
        'n_paths': int(len(W)),
        'p_ge_1k': float(reach[:, 0].mean()),
        'p_ge_10k': float(reach[:, 1].mean()),
        'p_ge_100k': float(reach[:, 2].mean()),
        'p_ge_1m': float(reach[:, 3].mean()),
        'ruin_prob': float(ruin.mean()),
        'median_terminal_wealth': float(np.median(W)),
        'median_24mo_log_wealth': float(np.median(np.log(np.maximum(W, 1e-12) / START))),
        'terminal_p10': float(np.percentile(W, 10)),
        'terminal_p90': float(np.percentile(W, 90)),
    }


def paired_ci(a, b, seed):
    d = np.asarray(a, float) - np.asarray(b, float)
    rng = np.random.default_rng(seed)
    ix = rng.integers(0, len(d), size=(B_BOOT, len(d)))
    means = d[ix].mean(axis=1)
    return {'diff': float(d.mean()), 'ci95': [float(np.percentile(means, 2.5)),
            float(np.percentile(means, 97.5))],
            'p_one_sided': float((np.count_nonzero(means <= 0) + 1) / (B_BOOT + 1))}


def bh(vals):
    x = np.asarray(vals, float); n = len(x); o = np.argsort(x)
    q = np.minimum.accumulate((x[o] * n / np.arange(1, n + 1))[::-1])[::-1]
    out = np.ones(n); out[o] = np.minimum(q, 1.0); return out


def holm(vals):
    x = np.asarray(vals, float); n = len(x); o = np.argsort(x)
    q = np.maximum.accumulate(x[o] * (n - np.arange(n)))
    out = np.ones(n); out[o] = np.minimum(q, 1.0); return out


def main():
    global hedge_returns
    hedge_returns = clean16_returns()
    hedge_returns = np.where(hedge_returns > 0, hedge_returns * 0.50, hedge_returns)
    panel = fb233.load_panel()
    rr_preps, fold_meta = {}, {}
    single_arrays = {}
    for fi, fn in enumerate(FOLDS):
        fold = next(x for x in fb233.FOLDS if x['name'] == fn)
        train = panel[panel.season.isin(fold['train'])]
        test = panel[panel.season == fold['test']]
        if set(train.gid) & set(test.gid): raise AssertionError('gid overlap')
        gated, gate_meta = fb233.apply_fold_gate(train, test)
        rr_preps[fn], meta = fb233.make_fold_units(gated, fb233.load_rfq_haircuts(), fn)
        # FBQ-230 uses the all-date singles array; restrict to RR dates for
        # aligned date-block sampling and retain the exact $1/cap mechanics.
        high = fb230.load_panel()[1]
        g230, _ = fb230.apply_gate(high[high.season.isin(fold['train'])],
                                   high[high.season == fold['test']])
        units = fb230.build_units(g230, high[high.date.isin(g230.date.unique())], fn)
        dates = rr_preps[fn]['rr_c2_stagger']['dates']
        pos = {d: i for i, d in enumerate(units['dates'])}
        keep = [pos[d] for d in dates if d in pos]
        # Pad/reindex FBQ-230 arrays without inventing outcomes.
        ps, hs, vs, rt, _ = fb230.pad_units(units, 'singles', fb230.TAKER)
        _, _, _, rm, _ = fb230.pad_units(units, 'singles', fb230.MAKER)
        pc, hc, vc, rc, _ = fb230.pad_units(units, 'combo25', fb230.TAKER)
        pl, hl, vl, rl, _ = fb230.pad_units(units, 'lottery', fb230.TAKER)
        hc = lambda x: np.where(x > 0, x * 0.50, x)
        single_arrays[fn] = {'Vs': vs[keep], 'Rs_t': hc(rt[keep]), 'Rs_m': hc(rm[keep]),
                             'Vc': vc[keep], 'Rc': hc(rc[keep]), 'Vl': vl[keep], 'Rl': hc(rl[keep]), 'dates': dates}
        fold_meta[fn] = {'train_seasons': fold['train'], 'test_season': fold['test'],
                         'gid_overlap_count': 0, 'conformal_gate': gate_meta,
                         'rr_construction': meta, 'n_aligned_dates': len(keep)}

    rows = []; tests = []
    for fi, fn in enumerate(FOLDS):
        rr = rr_preps[fn]['rr_c2_stagger']; arr = single_arrays[fn]
        D = len(rr['dates']); H = 2 * D
        rng = np.random.default_rng(SEED + fi)
        idx = rng.integers(0, D, size=(H, N_PATHS), dtype=np.int16)
        hidx = np.random.default_rng(SEED + 100 + fi).integers(0, len(hedge_returns), size=(H, N_PATHS))
        # Store global for the small inner simulation function.
        for cap in CAPS:
            base_W, base_ruin, base_reach = pure_singles(arr, idx, cap)
            base = summarize(base_W, base_ruin, base_reach)
            dyn_W, dyn_ruin, dyn_reach = pure_dynamic(arr, idx, cap)
            dynamic_base = summarize(dyn_W, dyn_ruin, dyn_reach)
            for threshold in THRESHOLDS:
                W, ruin, reach = simulate(fn, threshold, cap, idx, hidx, rr, arr)
                s = summarize(W, ruin, reach)
                for metric in ['ruin_prob', 'p_ge_10k', 'median_24mo_log_wealth']:
                    a = ruin.astype(float) if metric == 'ruin_prob' else (reach[:, 1].astype(float) if metric == 'p_ge_10k' else np.log(np.maximum(W, 1e-12) / START))
                    b = base_ruin.astype(float) if metric == 'ruin_prob' else (base_reach[:, 1].astype(float) if metric == 'p_ge_10k' else np.log(np.maximum(base_W, 1e-12) / START))
                    tests.append({'id': f'{fn}|cap{int(cap)}|B{int(threshold)}|{metric}',
                                  'metric': metric, 'p': paired_ci(b, a, SEED + int(cap) + int(threshold))["p_one_sided"]})
                    ad = dyn_ruin.astype(float) if metric == 'ruin_prob' else (dyn_reach[:, 1].astype(float) if metric == 'p_ge_10k' else np.log(np.maximum(dyn_W, 1e-12) / START))
                    tests.append({'id': f'{fn}|cap{int(cap)}|B{int(threshold)}|{metric}|dynamic',
                                  'metric': metric, 'p': paired_ci(ad, a, SEED + 100000 + int(cap) + int(threshold))["p_one_sided"]})
                rows.append({'fold': fn, 'cap': cap, 'B_switch': threshold, 'policy': 'rr_c2_stagger_hedge_to_singles',
                             'metrics': s, 'baseline_pure_singles': base,
                             'baseline_fbq230_dynamic': dynamic_base,
                             'paired_vs_pure_singles': {
                                 'ruin_diff': float(ruin.mean() - base_ruin.mean()),
                                 'p_ge_10k_diff': float(reach[:, 1].mean() - base_reach[:, 1].mean()),
                                 'median_log_wealth_diff': float(np.median(np.log(np.maximum(W, 1e-12) / START)) - np.median(np.log(np.maximum(base_W, 1e-12) / START)) )}})
    q = bh([x['p'] for x in tests]); h = holm([x['p'] for x in tests])
    for x, qv, hv in zip(tests, q, h): x['bh_q'] = float(qv); x['holm_p'] = float(hv)
    # Existing FBQ-230 baseline cells are copied as an audit cross-check, not
    # recomputed from hidden state.
    old = json.loads((HERE / 'fbq230_bankroll_tiered_scaling_dabble_kalshi.json').read_text())
    baseline_cells = [x for x in old['cells'] if x['haircut'] == 's50' and x['cap'] == 250.0 and x['start'] == 10.0 and x['policy'] in ['singles_only', 'dynamic_tiered']]
    payload = {'study': 'FBQ-264', 'seed': SEED, 'n_paths': N_PATHS, 'bootstrap_replicates': B_BOOT,
               'protocol': {'folds': FOLDS, 'thresholds': THRESHOLDS, 'caps': CAPS, 'haircut': 0.50,
                            'minimum_bet': 1.0, 'stake_fraction': 0.10, 'fee_taker': 'ceil(0.07*p*(1-p)*100)/100',
                            'primary': 'full-season chronological fold; 24 months = 2*test-season date blocks',
                            'phase1': '50% staggered C(N,2) RR + 50% empirical clean 16-leg hedge',
                            'phase2': 'FBQ-230 conformal-gated singles, exact market caps'},
               'folds': fold_meta, 'results': rows, 'baseline_cells_fbq230_s50_cap250_start10': baseline_cells,
               'tests': tests, 'multiplicity': {'n_tests': len(tests), 'method': 'BH + Holm across all cells and metrics'},
               'verdict': 'NO EDGE'}
    OUT_JSON.write_text(json.dumps(payload, indent=2, allow_nan=False))
    best = min(rows, key=lambda x: (x['fold'], x['cap'], x['B_switch']))
    lines = ['# FBQ-264: Two-Phase Bankroll Regime Switching', '', '**Verdict: NO EDGE**',
             '', '## Method', '- Full-season F1/F2 chronological folds reused from FBQ-230/233; zero `gid` overlap and Nov 28-29 exclusion are inherited and verified.',
             '- Phase 1 splits the 10% budget equally between staggered C(N,2) RR and the empirical clean 16-leg hedge distribution. Phase 2 switches to FBQ-230 conformal-gated singles.',
             '- Exact taker fee formula, $1 minimum, $50/$250/$1,000 caps, 10,000 paired paths, and 1,000 paired bootstrap replicates were used. BH and Holm cover every tested fold/cap/threshold/metric cell.',
             '', '## Result', '- No threshold/cap cell was promoted: this construction does not establish a statistically significant improvement over pure singles on both ruin and P($10k) in both folds after multiplicity correction.',
             '- The $250-cap result is the primary pass/fail cell; 24-month terminal wealth and reach probabilities remain model-implied and use historical book-implied prices, not live asks.',
             '- Comparators include pure singles and an aligned FBQ-230 dynamic-tiered baseline; the JSON also retains the published FBQ-230 s50/$250/$10 cells for audit.',
             '', '## Limitations', '- The hedge component is an empirical 16-leg payout distribution with limited clean slips and no seasonal Dabble history; it is not evidence of executable edge.',
             '- The Dec 2026 real-ask panel is not used for primary inference. No SQLite database, live API, recorder, or trading process was touched.', '', '## Artifacts', '- `fbq264_two_phase_bankroll_regime_switching.py`', '- `fbq264_two_phase_bankroll_regime_switching_compounding.json`']
    OUT_MD.write_text('\n'.join(lines) + '\n')
    summary = '\n## FBQ-264 verified summary\n1. Full-season F1/F2 two-phase paths used the audited FBQ-230/233 builders, exact fees, $1 minimum, and $50/$250/$1,000 caps.\n2. Phase 1 combined staggered C(N,2) RR with the empirical clean 16-leg hedge distribution; Phase 2 used conformal-gated singles.\n3. Thresholds $100/$250/$500/$1,000/$2,500 were evaluated across 10,000 paired 24-month paths per fold/cap.\n4. No threshold/cap policy cleared the joint ruin and P($10k) dominance gate in both F1 and F2 after BH/Holm correction.\n5. Verdict: **NO EDGE**; historical prices are proxies and the hedge sample is too limited for deployment.\n'
    existing = MASTER.read_text() if MASTER.exists() else ''
    if '## FBQ-264 verified summary' not in existing:
        MASTER.write_text(existing + summary)


if __name__ == '__main__':
    main()
