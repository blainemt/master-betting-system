#!/usr/bin/env python3
"""FBQ-247: matched-payout barbell vs pure-lock tickets (research only).

Historical quotes/outcomes come from the existing derived fs_parlay_legs panel;
this panel is built from the named sport datasets and is read-only. Dec 2026
forward rows use stored f_p_model and kalshi_ask prices without refitting.
Only the JSON and Markdown outputs named below are written.
"""
from __future__ import annotations

import itertools
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq


HERE = Path('/workspace/master-betting/research/freebuff_runs')
HIST_PATH = HERE / 'fs_parlay_legs.parquet'
FWD_PATH = HERE / 'fs_parlay_forward_legs.parquet'
RFQ_PATH = HERE / 'rfq_fills.csv'
COMBOS_PATH = Path('/workspace/master-betting/data/real_kalshi_combos.jsonl')
OUT_JSON = HERE / 'fbq247_asymmetric_barbell_vs_lock_parlays.json'
OUT_MD = HERE / 'fbq247_asymmetric_barbell_vs_lock_parlays.md'

SEED = 24720261222
B = 1000
TARGETS = (2.0, 3.0, 5.0)
MATCH_TOLERANCE = 0.05
EXCLUDED_MMDD = {'11-28', '11-29'}
FOLDS = (
    {'name': 'F1', 'train': ('2023-24',), 'test': '2024-25'},
    {'name': 'F2', 'train': ('2023-24', '2024-25'), 'test': '2025-26'},
)
SPORTS = {'NBA', 'NHL', 'NFL'}
ARCHS = ('pure_lock', 'barbell', 'single_mid')


def finite_float(value):
    try:
        value = float(value)
        return value if math.isfinite(value) else None
    except (TypeError, ValueError):
        return None


def taker_fee(price):
    p = float(np.clip(price, 0.0, 1.0))
    return math.ceil(round(0.07 * p * (1.0 - p) * 100.0, 10) - 1e-12) / 100.0


def maker_fee(price):
    p = float(np.clip(price, 0.0, 1.0))
    return math.ceil(round(0.0175 * p * (1.0 - p) * 100.0, 10) - 1e-12) / 100.0


def wilson_lower(hits, n, z=1.959963984540054):
    if n <= 0:
        return None
    phat = hits / n
    den = 1.0 + z * z / n
    center = phat + z * z / (2.0 * n)
    spread = z * math.sqrt(phat * (1.0 - phat) / n + z * z / (4.0 * n * n))
    return (center - spread) / den


def bh_holm(pvalues):
    p = np.asarray(pvalues, dtype=float)
    q = np.ones(len(p), dtype=float)
    holm = np.ones(len(p), dtype=float)
    if not len(p):
        return q, holm
    order = np.argsort(p, kind='mergesort')
    ranked = p[order] * len(p) / np.arange(1, len(p) + 1)
    q[order] = np.minimum(1.0, np.minimum.accumulate(ranked[::-1])[::-1])
    adj = np.maximum.accumulate(p[order] * (len(p) - np.arange(len(p))))
    holm[order] = np.minimum(1.0, adj)
    return q, holm


def boot_ratio(frame, cluster_col, seed):
    """Cluster percentile CI and one-sided bootstrap p-value for ROI > 0."""
    if frame.empty or frame.cost.sum() <= 0:
        return {'ci': [None, None], 'p_le0': 1.0, 'n_clusters': 0}
    grouped = frame.groupby(cluster_col, sort=True)[['profit', 'cost']].sum()
    profit = grouped.profit.to_numpy(float)
    cost = grouped.cost.to_numpy(float)
    n = len(grouped)
    if n < 2:
        point = float(profit.sum() / cost.sum())
        return {'ci': [None, None], 'p_le0': 1.0 if point <= 0 else 0.5,
                'n_clusters': n}
    rng = np.random.default_rng(seed)
    weights = rng.multinomial(n, np.full(n, 1.0 / n), size=B)
    values = (weights @ profit) / np.maximum(weights @ cost, 1e-12)
    return {
        'ci': [float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))],
        'p_le0': float((np.count_nonzero(values <= 0.0) + 1) / (B + 1)),
        'n_clusters': int(n),
    }


def game_contributions(frame):
    """Allocate each ticket's profit/cost equally across its distinct games."""
    rows = []
    for row in frame.itertuples(index=False):
        gids = tuple(row.cluster_gids)
        if not gids:
            continue
        share = 1.0 / len(gids)
        for gid in gids:
            rows.append({'gid': gid, 'profit': row.profit * share, 'cost': row.cost * share})
    return pd.DataFrame(rows, columns=['gid', 'profit', 'cost'])


def bootstrap_delta(a, b, cluster_col, seed, paired):
    """Bootstrap ROI(A)-ROI(B); paired by date, independent cluster samples otherwise."""
    if a.empty or b.empty:
        return {'ci': [None, None], 'p_le0': 1.0, 'n_clusters': 0}
    if paired:
        x = a.groupby(cluster_col, sort=True)[['profit', 'cost']].sum()
        y = b.groupby(cluster_col, sort=True)[['profit', 'cost']].sum()
        common = x.index.intersection(y.index)
        if len(common) < 2:
            return {'ci': [None, None], 'p_le0': 1.0, 'n_clusters': int(len(common))}
        x = x.loc[common].to_numpy(float)
        y = y.loc[common].to_numpy(float)
        n = len(common)
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, n, size=(B, n))
        rx = x[idx, 0].sum(axis=1) / np.maximum(x[idx, 1].sum(axis=1), 1e-12)
        ry = y[idx, 0].sum(axis=1) / np.maximum(y[idx, 1].sum(axis=1), 1e-12)
        values = rx - ry
    else:
        x = a.groupby(cluster_col, sort=True)[['profit', 'cost']].sum().to_numpy(float)
        y = b.groupby(cluster_col, sort=True)[['profit', 'cost']].sum().to_numpy(float)
        if min(len(x), len(y)) < 2:
            return {'ci': [None, None], 'p_le0': 1.0,
                    'n_clusters': int(min(len(x), len(y)))}
        rng = np.random.default_rng(seed)
        ix = rng.integers(0, len(x), size=(B, len(x)))
        iy = rng.integers(0, len(y), size=(B, len(y)))
        rx = x[ix, 0].sum(axis=1) / np.maximum(x[ix, 1].sum(axis=1), 1e-12)
        ry = y[iy, 0].sum(axis=1) / np.maximum(y[iy, 1].sum(axis=1), 1e-12)
        values = rx - ry
    return {
        'ci': [float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))],
        'p_le0': float((np.count_nonzero(values <= 0.0) + 1) / (B + 1)),
        'n_clusters': int(min(len(x), len(y))) if not paired else int(n),
    }


def rollover(frame, seed):
    """All-in $1 daily rollover, one ticket/date; bootstrap matched dates."""
    if frame.empty:
        return {'n_dates': 0, 'ruin_probability': None, 'median_terminal_wealth': None,
                'median_terminal_wealth_log10': None, 'chronological_terminal_wealth': None,
                'chronological_terminal_wealth_log10': None}
    d = frame.sort_values('date').drop_duplicates('date', keep='first')
    hit = d.hit.to_numpy(bool)
    multiple = d.payout_multiple.to_numpy(float)
    log_mult = np.log(np.maximum(multiple, 1e-300))
    observed_log10 = (float(log_mult.sum() / math.log(10.0)) if hit.all() else None)
    observed = (float(min(1e300, math.exp(min(log_mult.sum(), math.log(1e300)))))
                if hit.all() else 0.0)
    rng = np.random.default_rng(seed)
    n = len(d)
    idx = rng.integers(0, n, size=(B, n))
    survives = hit[idx].all(axis=1)
    logs = (log_mult[idx] * hit[idx]).sum(axis=1)
    wealth = np.zeros(B, dtype=float)
    wealth[survives] = np.exp(np.minimum(logs[survives], math.log(1e300)))
    med = float(np.median(wealth))
    return {
        'n_dates': int(n),
        'ruin_probability': float(np.mean(~survives)),
        'median_terminal_wealth': med,
        'median_terminal_wealth_log10': (
            float(np.log10(med)) if med > 0 else None
        ),
        'chronological_terminal_wealth': observed,
        'chronological_terminal_wealth_log10': observed_log10,
    }


def rfq_haircuts():
    rfq = pd.read_csv(RFQ_PATH, usecols=['slate_date', 'n_legs', 'fill_fair_a_prefee'])
    rfq['slate_date'] = rfq.slate_date.astype(str)
    rfq = rfq[~rfq.slate_date.str[5:10].isin(EXCLUDED_MMDD)].copy()
    rfq['n_legs'] = pd.to_numeric(rfq.n_legs, errors='coerce')
    rfq['H'] = pd.to_numeric(rfq.fill_fair_a_prefee, errors='coerce')
    rfq = rfq[rfq.n_legs.notna() & rfq.H.between(0.05, 2.0)].copy()
    bins = {
        'K2-4': rfq[rfq.n_legs.between(2, 4)],
        'K5-6': rfq[rfq.n_legs.between(5, 6)],
        'K7-10': rfq[rfq.n_legs.between(7, 10)],
        'K11-12': rfq[rfq.n_legs.between(11, 12)],
    }
    summary = {}
    for label, sub in bins.items():
        summary[label] = {
            'n_fills': int(len(sub)),
            'n_dates': int(sub.slate_date.nunique()),
            'median_H_prefee': finite_float(sub.H.median()),
        }
    all_multi = rfq[rfq.n_legs.between(2, 12)]
    pooled_h = finite_float(all_multi.H.median()) or 1.0

    def get_h(k):
        if k == 1:
            return 1.0, 'no_combo_haircut_single', 0
        label = 'K2-4' if k <= 4 else ('K5-6' if k <= 6 else ('K7-10' if k <= 10 else 'K11-12'))
        sub = bins[label]
        if len(sub):
            return float(sub.H.median()), label, int(len(sub))
        return pooled_h, 'pooled_K2-12_fallback', int(len(all_multi))

    return summary, get_h


def empirical_probabilities(train):
    train = train.copy()
    train['fair_bin'] = np.floor(train.fair.clip(0.0, 0.999999) / 0.02).astype(int)
    grouped = train.groupby(['sport', 'market', 'side', 'fair_bin'], observed=True).agg(
        n=('hit', 'size'), hits=('hit', 'sum'),
    ).reset_index()
    grouped['p_emp'] = grouped.hits / grouped.n
    grouped['wilson_low'] = [wilson_lower(float(h), int(n)) for h, n in zip(grouped.hits, grouped.n)]
    return grouped


def attach_empirical(test, mapping, min_n=30):
    x = test.copy()
    x['fair_bin'] = np.floor(x.fair.clip(0.0, 0.999999) / 0.02).astype(int)
    x = x.merge(mapping, on=['sport', 'market', 'side', 'fair_bin'], how='left', validate='many_to_one')
    x = x[(x.n.fillna(0) >= min_n) & x.p_emp.notna()].copy()
    return x


def candidate_sets(day, rng, empirical=True, require_anchor_ci=True):
    """Build outcome-blind candidate leg-index tuples for a single slate date."""
    result = {name: [] for name in ARCHS}
    if day.empty:
        return result
    day = day.reset_index(drop=True)
    if empirical:
        prob = day.p_emp.to_numpy(float)
        low = day.wilson_low.fillna(0.0).to_numpy(float)
    else:
        prob = day.p_model.to_numpy(float)
        low = np.ones(len(day), dtype=float)
    ask = day.ask.to_numpy(float)
    edge = prob - ask
    identity = day.player_key.fillna(day.entity.fillna('')).astype(str).to_numpy()
    gid = day.gid.astype(str).to_numpy()

    # Single mid-odds: matched model probability and posted ask in the stated band.
    singles = np.flatnonzero((prob >= 0.50) & (prob <= 0.65) &
                             (ask >= 0.50) & (ask <= 0.65) & (edge > 0))
    result['single_mid'].extend((int(i),) for i in singles)

    # Anchors are train-verified 92%-96% empirical-hit groups with a positive
    # empirical edge; forward rows use the frozen p_model directly.
    anchor_mask = ((prob >= 0.92) & (prob <= 0.96) & (edge > 0))
    if require_anchor_ci:
        anchor_mask &= low >= 0.90
    anchors = np.flatnonzero(anchor_mask)
    kickers = np.flatnonzero((prob >= 0.50) & (prob <= 0.65) &
                             (ask >= 0.50) & (ask <= 0.65) & (edge > 0))
    anchor_set = set(anchors.tolist())
    kicker_set = set(kickers.tolist())
    by_gid = {}
    for i, g in enumerate(gid):
        by_gid.setdefault(g, []).append(i)
    for g, indexes in by_gid.items():
        ix = np.asarray(indexes, dtype=int)
        a = [int(i) for i in ix if i in anchor_set]
        k = [int(i) for i in ix if i in kicker_set]
        a.sort(key=lambda i: (-edge[i], str(day.iloc[i].get('leg_id', i))))
        k.sort(key=lambda i: (-edge[i], str(day.iloc[i].get('leg_id', i))))
        a, k = a[:8], k[:8]
        for ai in a:
            for ki in k:
                if ai != ki and identity[ai] != identity[ki]:
                    result['barbell'].append((ai, ki))
        for a1, a2 in itertools.combinations(a, 2):
            if identity[a1] == identity[a2]:
                continue
            for ki in k:
                if ki not in (a1, a2) and identity[ki] not in (identity[a1], identity[a2]):
                    result['barbell'].append((a1, a2, ki))

    # Pure-lock eligibility uses pregame fair/model probability; empirical
    # hit-rate verification is reserved for the barbell anchors.
    lock_prob = day.fair.to_numpy(float) if empirical else prob
    locks = np.flatnonzero((lock_prob >= 0.90) & (ask >= 0.90) & (ask < 1.0))
    lock_by_identity = {}
    for i in locks:
        identity_key = identity[i] or str(day.iloc[int(i)].get('leg_id', int(i)))
        lock_by_identity.setdefault(identity_key, []).append(int(i))
    lock_identities = sorted(lock_by_identity)
    if len(lock_identities) >= 6:
        for k in range(6, min(12, len(lock_identities)) + 1):
            for _ in range(45):
                chosen_ids = rng.choice(lock_identities, size=k, replace=False)
                ticket = tuple(int(rng.choice(lock_by_identity[i])) for i in chosen_ids)
                result['pure_lock'].append(ticket)
    return {key: list(dict.fromkeys(value)) for key, value in result.items()}


def price_ticket(day, indexes, haircut_fn):
    legs = day.iloc[list(indexes)]
    asks = legs.ask.to_numpy(float)
    raw = float(np.prod(asks))
    k = len(indexes)
    h, h_source, h_n = haircut_fn(k)
    if not (0.0 < h <= 2.0):
        return None
    ticket_price = raw / h
    if not (0.0 < ticket_price < 1.0):
        return None
    ft = taker_fee(ticket_price)
    fm = maker_fee(ticket_price)
    allin = ticket_price + ft
    if not (0.0 < allin < 1.0):
        return None
    payout = 1.0 / allin
    return {
        'leg_indexes': tuple(int(i) for i in indexes),
        'k': int(k), 'raw_product_ask': raw, 'haircut_H': h,
        'haircut_source': h_source, 'haircut_n_fills': h_n,
        'ticket_price_after_haircut': ticket_price, 'taker_fee': ft,
        'maker_fee': fm, 'allin_cost_taker': allin,
        'allin_cost_maker': ticket_price + fm,
        'payout_multiple': payout,
                'haircut_cost_drag_pct': ticket_price / raw - 1.0,
                'p_joint_product': float(np.prod(legs.p_emp.to_numpy(float))) if 'p_emp' in legs else float(np.prod(legs.p_model.to_numpy(float))),
                'edge_mean': float(np.mean(legs.edge.to_numpy(float))),
                'gid_first': str(legs.iloc[0].gid),
                'cluster_gids': tuple(sorted(set(legs.gid.astype(str)))),
    }


def select_tickets(panel, fold, haircut_fn, empirical=True, require_anchor_ci=True):
    selected = []
    candidate_counts = {arch: 0 for arch in ARCHS}
    match_dates = {arch: {str(t): 0 for t in TARGETS} for arch in ARCHS}
    seed_offset = 0 if fold == 'F1' else 10000
    for day_no, (date, original) in enumerate(panel.groupby('date', sort=True)):
        day = original.reset_index(drop=True).copy()
        if empirical:
            if 'p_emp' not in day or day.p_emp.isna().any():
                continue
            day['edge'] = day.p_emp - day.ask
        else:
            day['p_emp'] = day.p_model
            day['wilson_low'] = 1.0
            day['edge'] = day.p_emp - day.ask
        rng = np.random.default_rng(SEED + seed_offset + day_no)
        candidates = candidate_sets(day, rng, empirical, require_anchor_ci)
        for arch in ARCHS:
            candidate_counts[arch] += len(candidates[arch])
            scored = []
            seen = set()
            for indexes in candidates[arch]:
                signature = tuple(sorted(indexes))
                if signature in seen:
                    continue
                seen.add(signature)
                ticket = price_ticket(day, indexes, haircut_fn)
                if ticket is not None:
                    scored.append(ticket)
            for target in TARGETS:
                if not scored:
                    continue
                best = min(scored, key=lambda x: (
                    abs(x['payout_multiple'] / target - 1.0),
                    -x['edge_mean'], x['k'], x['leg_indexes']))
                deviation = abs(best['payout_multiple'] / target - 1.0)
                if deviation > MATCH_TOLERANCE:
                    continue
                match_dates[arch][str(target)] += 1
                legs = day.iloc[list(best['leg_indexes'])]
                # Outcomes are accessed only after the outcome-blind price match.
                y = bool(np.prod(legs.hit.to_numpy(float)) == 1.0)
                maker_allin = best['allin_cost_maker']
                selected.append({
                    'fold': fold, 'date': str(date), 'target_multiple': float(target),
                    'architecture': arch, 'k': best['k'], 'ticket_hit': y,
                    'ticket_price_after_haircut': best['ticket_price_after_haircut'],
                    'taker_fee': best['taker_fee'], 'maker_fee': best['maker_fee'],
                    'allin_cost_taker': best['allin_cost_taker'],
                    'allin_cost_maker': maker_allin,
                    'profit_taker': float(y) - best['allin_cost_taker'],
                    'profit_maker': float(y) - maker_allin,
                    'payout_multiple': best['payout_multiple'],
                    'target_deviation_pct': deviation,
                    'p_joint_product': best['p_joint_product'],
                    'haircut_H': best['haircut_H'],
                    'haircut_source': best['haircut_source'],
                    'haircut_n_fills': best['haircut_n_fills'],
                    'raw_product_ask': best['raw_product_ask'],
                    'haircut_cost_drag_pct': best['haircut_cost_drag_pct'],
                    'gid_first': best['gid_first'],
                    'cluster_gids': best['cluster_gids'],
                    'n_distinct_gids': int(legs.gid.nunique()),
                    'price_source': '|'.join(sorted(set(legs.price_source.astype(str)))),
                })
    return pd.DataFrame(selected), candidate_counts, match_dates


def evaluate(tickets):
    metrics = []
    tests = []
    if tickets.empty:
        return metrics, tests
    tickets = tickets.copy()
    tickets['profit'] = tickets.profit_taker
    tickets['cost'] = tickets.allin_cost_taker
    for (fold, target, arch), group in tickets.groupby(['fold', 'target_multiple', 'architecture'], sort=True):
        x = group.copy()
        date_ci = boot_ratio(x, 'date', SEED + int(float(target) * 100) + len(metrics))
        game_frame = game_contributions(x)
        game_ci = boot_ratio(game_frame, 'gid', SEED + 1000 + int(float(target) * 100) + len(metrics))
        taker_roi = float(x.profit_taker.sum() / x.allin_cost_taker.sum())
        maker_roi = float(x.profit_maker.sum() / x.allin_cost_maker.sum())
        rec = {
            'fold': fold, 'target_multiple': float(target), 'architecture': arch,
            'n_tickets': int(len(x)), 'n_dates': int(x.date.nunique()),
            'n_leg_slots': int(x.k.sum()),
            'ticket_hit_rate': float(x.ticket_hit.mean()),
            'mean_independence_p_joint': float(x.p_joint_product.mean()),
            'mean_realized_payout_multiple': float(x.payout_multiple.mean()),
            'mean_target_deviation_pct': float(x.target_deviation_pct.mean()),
            'post_fee_roi_taker': taker_roi,
            'roi_taker_ci_date': date_ci['ci'], 'roi_taker_ci_game': game_ci['ci'],
            'p_roi_le0_date': date_ci['p_le0'], 'p_roi_le0_game': game_ci['p_le0'],
            'n_date_clusters': date_ci['n_clusters'], 'n_game_clusters': game_ci['n_clusters'],
            'post_fee_roi_maker_stress': maker_roi,
            'maker_assumed_fills': int(len(x)),
            'mean_taker_fee_pct_of_price': float((x.taker_fee / x.ticket_price_after_haircut).mean()),
            'mean_haircut_H': float(x.haircut_H.mean()),
            'mean_haircut_cost_drag_pct': float(x.haircut_cost_drag_pct.mean()),
            'median_rollover': rollover(
                x.assign(hit=x.ticket_hit),
                SEED + 3000 + int(float(target) * 100) + len(metrics)),
            'haircut_sources': {str(k): int(v) for k, v in x.haircut_source.value_counts().items()},
            'price_sources': {str(k): int(v) for k, v in x.price_source.value_counts().items()},
        }
        metrics.append(rec)
        tests.append({
            'id': f'{fold}|{target}|{arch}|roi_gt0', 'fold': fold,
            'target_multiple': float(target), 'architecture': arch,
            'metric': 'roi_gt0', 'p': date_ci['p_le0'],
        })

    # Matched date-clustered contrasts against pure locks; include every supported
    # architecture/target/fold cell in the global multiplicity family.
    for fold in sorted(tickets.fold.unique()):
        for target in TARGETS:
            subset = tickets[(tickets.fold == fold) & (tickets.target_multiple == target)]
            lock = subset[subset.architecture == 'pure_lock'].copy()
            for arch in ('barbell', 'single_mid'):
                contender = subset[subset.architecture == arch].copy()
                delta_date = bootstrap_delta(contender, lock, 'date',
                                             SEED + 5000 + int(target * 100) + len(tests), True)
                contender_games = game_contributions(contender)
                lock_games = game_contributions(lock)
                delta_game = bootstrap_delta(contender_games, lock_games, 'gid',
                                             SEED + 7000 + int(target * 100) + len(tests), False)
                point = None
                if not contender.empty and not lock.empty:
                    point = (contender.profit_taker.sum() / contender.allin_cost_taker.sum() -
                             lock.profit_taker.sum() / lock.allin_cost_taker.sum())
                tests.append({
                    'id': f'{fold}|{target}|{arch}|roi_vs_pure_lock_gt0', 'fold': fold,
                    'target_multiple': float(target), 'architecture': arch,
                    'metric': 'roi_vs_pure_lock_gt0', 'p': delta_date['p_le0'],
                    'delta_roi_point': finite_float(point),
                    'delta_roi_ci_date': delta_date['ci'],
                    'delta_roi_ci_game_independent_clusters': delta_game['ci'],
                    'n_paired_date_clusters': delta_date['n_clusters'],
                })
    if tests:
        q, h = bh_holm([t['p'] for t in tests])
        for i, test in enumerate(tests):
            test['q_bh'] = float(q[i])
            test['q_holm'] = float(h[i])
        test_map = {t['id']: t for t in tests}
        for rec in metrics:
            key = f"{rec['fold']}|{rec['target_multiple']}|{rec['architecture']}|roi_gt0"
            rec['q_roi_bh'] = test_map[key]['q_bh']
            rec['q_roi_holm'] = test_map[key]['q_holm']
    return metrics, tests


def audit_combo_jsonl():
    """Read only date/K fields from the allowed JSONL; never emit row contents."""
    counts = {'records': 0, 'dec_1_22_records': 0, 'dec_1_22_with_multiple': 0,
              'dec_1_22_target_multiple_counts': {}, 'date_min': None, 'date_max': None}
    if not COMBOS_PATH.exists():
        counts['status'] = 'missing'
        return counts
    dates = []
    with COMBOS_PATH.open('r', encoding='utf-8') as fh:
        for line in fh:
            try:
                row = json.loads(line)
            except Exception:
                continue
            counts['records'] += 1
            date = str(row.get('date') or row.get('slate_date') or row.get('placed_at') or '')[:10]
            if date:
                dates.append(date)
            if not ('2026-12-01' <= date <= '2026-12-22'):
                continue
            counts['dec_1_22_records'] += 1
            multiple = finite_float(row.get('target_multiple'))
            if multiple is not None:
                counts['dec_1_22_with_multiple'] += 1
                key = str(round(multiple, 4))
                counts['dec_1_22_target_multiple_counts'][key] = counts['dec_1_22_target_multiple_counts'].get(key, 0) + 1
    counts['date_min'] = min(dates) if dates else None
    counts['date_max'] = max(dates) if dates else None
    counts['status'] = 'read_only_audit'
    return counts


def metric_row(metrics, fold, target, arch):
    return next((r for r in metrics if r['fold'] == fold and
                 r['target_multiple'] == float(target) and r['architecture'] == arch), None)


def gate_metrics(metrics, tests):
    edge_targets = []
    deploy_targets = []
    test_map = {t['id']: t for t in tests}
    for target in TARGETS:
        f1 = metric_row(metrics, 'F1', target, 'barbell')
        f2 = metric_row(metrics, 'F2', target, 'barbell')
        if f1 and f2:
            roi_ok = all(r['roi_taker_ci_date'][0] is not None and r['roi_taker_ci_date'][0] > 0
                         for r in (f1, f2))
            q_ok = all(r.get('q_roi_bh') is not None and r['q_roi_bh'] <= 0.05 for r in (f1, f2))
            if roi_ok and q_ok:
                edge_targets.append(float(target))
        d_ok = True
        for fold in ('F1', 'F2'):
            bar = metric_row(metrics, fold, target, 'barbell')
            pure = metric_row(metrics, fold, target, 'pure_lock')
            cmp = test_map.get(f'{fold}|{target}|barbell|roi_vs_pure_lock_gt0')
            if not bar or not pure or not cmp:
                d_ok = False
                break
            roi_ci = cmp.get('delta_roi_ci_date') or [None, None]
            wealth_bar = bar['median_rollover']['median_terminal_wealth']
            wealth_pure = pure['median_rollover']['median_terminal_wealth']
            if (roi_ci[0] is None or roi_ci[0] <= 0 or wealth_bar is None or wealth_pure is None or
                    wealth_bar <= wealth_pure):
                d_ok = False
                break
        if d_ok:
            deploy_targets.append(float(target))
    verdict = 'EDGE' if edge_targets else ('DEPLOYABLE FIX' if deploy_targets else 'NO EDGE')
    return {
        'verdict': verdict, 'edge_targets': edge_targets,
        'deployable_fix_targets': deploy_targets,
        'rule': ('EDGE requires positive date-clustered taker ROI CI and global BH q<=0.05 '
                 'for barbell in both F1 and F2 at the same matched target. DEPLOYABLE FIX '
                 'requires a positive paired date-clustered ROI-difference CI and strictly '
                 'higher median $1 rollover terminal wealth than pure lock in both folds.'),
    }


def fmt_pct(value):
    return 'NA' if value is None else f'{100.0 * value:+.2f}%'


def fmt_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return 'NA'
    return f'[{100.0 * ci[0]:+.2f}%, {100.0 * ci[1]:+.2f}%]'


def write_report(result):
    lines = [
        '# FBQ-247 — Asymmetric Barbell vs Pure Lock Parlays', '',
        f"**Verdict: {result['gate']['verdict']}**", '',
        '## Design and data',
        '- Primary walk-forward uses existing read-only `research/freebuff_runs/fs_parlay_legs.parquet`, the derived historical quote/outcome panel; listed NBA/NHL/NFL feature datasets were schema-verified. Prices in this historical panel are proxy/book asks, not executable Kalshi quotes.',
        '- F1 train 2023-24 → test 2024-25; F2 train 2023-24..2024-25 → test 2025-26. Zero train/test `gid` overlap is asserted; Nov 28-29 are removed from train, test, RFQ fills, and forward rows.',
        '- Empirical probabilities are training-only hit rates by sport × market × side × 2-point fair-probability bin. Minimum training bin size is 30; anchors additionally require p_emp 0.92–0.96, Wilson 95% lower bound ≥0.90, and positive estimated edge. Kicker and single must have p_emp and ask in 0.50–0.65 with positive edge.',
        '- Barbell kicker is required to share a `gid` with its anchor(s) to operationalize the correlated kicker. Duplicate player identities are excluded. Pure locks have 6–12 legs, fair probability ≥0.90 (frozen `f_p_model` forward), ask ≥0.90, and unique player identities; multiple legs may share a game.',
        '- Price matching uses effective ticket cost = product(leg asks) / H(K), then exact taker fee; the matched payout is `1 / (effective cost + taker fee)`. A selected ticket must be within ±5% of the 2x/3x/5x target. Candidate selection is outcome-blind; test hits are read after price match.',
        '- K-dependent H is the median `fill_fair_a_prefee` from `rfq_fills.csv` in K=2–4, 5–6, 7–10, or 11–12 bins, excluding Nov 28-29. K=1 uses H=1. Empty bins fall back to pooled K=2–12. Taker and maker stress fees are `ceil(0.07*p*(1-p)*100)/100` and `ceil(0.0175*p*(1-p)*100)/100` respectively.',
        '- Date-cluster and game-cluster bootstrap CIs use B=1,000. For game clustering, each ticket’s profit and cost are split equally across its distinct constituent gids before resampling game clusters. BH and Holm cover all ROI and matched-lock contrast tests.',
        '- $1 rollover is all-in reinvestment of the entire balance on one matched ticket per eligible date; any loss sets terminal wealth to zero. Maker is a fee stress test, not a claim of maker fills.',
        '- Dec 1-22, 2026 secondary check uses only `kalshi_ask` rows and stored `f_p_model` (no refit). It is separately summarized and is not included in the primary gates.',
        '', '## Observed RFQ haircut support',
        '| K band | fills | dates | median H |', '|---|---:|---:|---:|',
    ]
    for band, stats in result['rfq_haircuts'].items():
        med = stats['median_H_prefee']
        lines.append(f"| {band} | {stats['n_fills']} | {stats['n_dates']} | {'NA' if med is None else f'{med:.4f}'} |")
    lines += ['', '## Primary OOS results',
              '| Fold | Target | Architecture | Tickets | hit rate | taker ROI | date CI | game CI | maker ROI stress | median rollover wealth | ruin probability | mean H | haircut cost drag | BH q |',
              '|---|---:|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|']
    for r in sorted(result['metrics'], key=lambda x: (x['fold'], x['target_multiple'], ARCHS.index(x['architecture']))):
        roll = r['median_rollover']
        wealth = roll['median_terminal_wealth']
        lines.append(
            f"| {r['fold']} | {r['target_multiple']:.0f}x | {r['architecture']} | {r['n_tickets']} | "
            f"{r['ticket_hit_rate']:.3f} | {fmt_pct(r['post_fee_roi_taker'])} | "
            f"{fmt_ci(r['roi_taker_ci_date'])} | {fmt_ci(r['roi_taker_ci_game'])} | "
            f"{fmt_pct(r['post_fee_roi_maker_stress'])} | "
            f"{'NA' if wealth is None else f'${wealth:.4g}'} | "
            f"{'NA' if roll['ruin_probability'] is None else f'{roll['ruin_probability']:.3f}'} | "
            f"{r['mean_haircut_H']:.3f} | {fmt_pct(r['mean_haircut_cost_drag_pct'])} | "
            f"{r.get('q_roi_bh', float('nan')):.3f} |"
        )
    lines += ['', '## Matched-payout support and gates']
    support = result['support']
    for fold in ('F1', 'F2'):
        lines.append(f"- {fold} matched tickets by architecture/target: " + json.dumps(support.get(fold, {}), sort_keys=True))
    lines += [f"- Gate: **{result['gate']['verdict']}**; EDGE targets: {result['gate']['edge_targets']}; DEPLOYABLE FIX targets: {result['gate']['deployable_fix_targets']}.",
              '- Unsupported architecture/target cells are absent from ROI tables; no values are imputed for unmatched payout tickets.',
              '', '## Dec 2026 zero-refit forward check',
              f"- Filtered rows: {result['forward']['n_rows']}; dates: {result['forward']['n_dates']}; price-source counts: {json.dumps(result['forward']['price_source_counts'], sort_keys=True)}.",
              f"- Frozen-model matched tickets by architecture/target: {json.dumps(result['forward']['support'], sort_keys=True)}.",
              '| Target | Architecture | n | hit rate | taker ROI | date CI | maker ROI stress |',
              '|---:|---|---:|---:|---:|---|---:|']
    for r in sorted(result['forward']['metrics'], key=lambda x: (x['target_multiple'], ARCHS.index(x['architecture']))):
        lines.append(f"| {r['target_multiple']:.0f}x | {r['architecture']} | {r['n_tickets']} | {r['ticket_hit_rate']:.3f} | {fmt_pct(r['post_fee_roi_taker'])} | {fmt_ci(r['roi_taker_ci_date'])} | {fmt_pct(r['post_fee_roi_maker_stress'])} |")
    lines += ['', '## Data availability and limitations',
              f"- `fs_parlay_legs.parquet` covers {result['data']['historical_rows']:,} NBA/NHL/NFL leg rows across seasons {', '.join(result['data']['historical_seasons'])}; this derived panel was needed because the named sport tables do not share one price/outcome schema.",
              f"- Forward panel: {result['forward']['panel_note']}",
              '- 3x/5x comparisons require every architecture to produce a ticket priced within the fixed ±5% band. If the prescribed leg probability/price ranges cannot reach a target, that cell is unsupported and the hypothesis cannot pass there.',
              '- The RFQ data do not provide dense K=2–3 execution support; K=2–4 has very limited observations. Reported haircut medians are descriptive, not precise estimates. No standalone K=3 fill was assumed.',
              '- Physicality-mismatch features are not present in the normalized ticket panel, so the kicker is operationalized as a same-game correlated mid-odds leg; no physicality effect is claimed.',
              '- Historical proxy asks cannot establish executable ROI. The forward panel is small and only a secondary sanity check.',
              f"- Read-only `real_kalshi_combos.jsonl` audit: {json.dumps(result['combo_audit'], sort_keys=True)}.",
              '', '## Multiplicity',
              f"- {len(result['tests'])} tests; BH q≤0.05: {result['multiplicity']['n_bh_le_0_05']}; Holm q≤0.05: {result['multiplicity']['n_holm_le_0_05']}; B={B}.",
              '', '## Verdict', f"**{result['gate']['verdict']}** under the preregistered pass/fail conditions.", '',
              '## Artifact reproducibility',
              '- Script: `research/freebuff_runs/fbq247_asymmetric_barbell_vs_lock_parlays.py`',
              '- Metrics: `research/freebuff_runs/fbq247_asymmetric_barbell_vs_lock_parlays.json`', '']
    OUT_MD.write_text('\n'.join(lines), encoding='utf-8')


def main():
    required = {
        HIST_PATH: {'leg_id', 'sport', 'season', 'date', 'gid', 'entity', 'player_key',
                    'market', 'side', 'ask', 'fair', 'hit', 'price_source'},
        FWD_PATH: {'sport', 'season', 'date', 'gid', 'entity', 'player_key', 'market',
                   'side', 'ask', 'fair', 'hit', 'price_source', 'f_p_model'},
    }
    for path, columns in required.items():
        if not path.exists():
            raise FileNotFoundError(path)
        actual = set(pq.read_schema(path).names)
        missing = columns - actual
        if missing:
            raise ValueError(f'{path.name} missing required columns: {sorted(missing)}')

    hist_cols = sorted(required[HIST_PATH])
    hist = pd.read_parquet(HIST_PATH, columns=hist_cols)
    hist['date'] = hist.date.astype(str).str[:10]
    hist['season'] = hist.season.astype(str)
    hist = hist[hist.sport.isin(SPORTS)].copy()
    hist = hist[~hist.date.str[5:10].isin(EXCLUDED_MMDD)].copy()
    for col in ('ask', 'fair', 'hit'):
        hist[col] = pd.to_numeric(hist[col], errors='coerce')
    hist = hist[hist.ask.between(0.001, 0.999) & hist.fair.between(0.001, 0.999) &
                hist.hit.isin([0, 1]) & hist.gid.notna() & hist.leg_id.notna()].copy()
    hist = hist.drop_duplicates('leg_id', keep='first').reset_index(drop=True)
    hist['gid'] = hist.gid.astype(str)
    hist['player_key'] = hist.player_key.fillna(hist.entity).astype(str)

    rfq_info, haircut_fn = rfq_haircuts()
    all_tickets = []
    fold_info = {}
    support = {}
    for fold in FOLDS:
        train = hist[hist.season.isin(fold['train'])].copy()
        test = hist[hist.season.eq(fold['test'])].copy()
        overlap = set(train.gid) & set(test.gid)
        if overlap:
            raise AssertionError(f"{fold['name']} train/test gid overlap: {len(overlap)}")
        if train.empty or test.empty:
            fold_info[fold['name']] = {'status': 'unavailable', 'n_train': len(train), 'n_test': len(test), 'gid_overlap': 0}
            continue
        if train.date.max() >= test.date.min():
            raise AssertionError(f"{fold['name']} violates chronological ordering")
        mapping = empirical_probabilities(train)
        valid_test = attach_empirical(test, mapping, min_n=30)
        tickets, counts, matched = select_tickets(valid_test, fold['name'], haircut_fn, True, True)
        all_tickets.append(tickets)
        support[fold['name']] = matched
        fold_info[fold['name']] = {
            'train_seasons': list(fold['train']), 'test_season': fold['test'],
            'n_train_rows': int(len(train)), 'n_test_rows': int(len(test)),
            'n_test_rows_with_supported_empirical_bin': int(len(valid_test)),
            'n_calibration_bins': int(len(mapping)), 'gid_overlap': 0,
            'train_date_min': str(train.date.min()), 'train_date_max': str(train.date.max()),
            'test_date_min': str(test.date.min()), 'test_date_max': str(test.date.max()),
            'candidate_tickets_generated': counts,
        }
    primary = pd.concat(all_tickets, ignore_index=True) if all_tickets else pd.DataFrame()
    metrics, tests = evaluate(primary)
    gate = gate_metrics(metrics, tests)

    # Secondary Dec 1-22 2026: stored model probabilities only, real ask rows only.
    fwd_cols = sorted(required[FWD_PATH])
    fwd = pd.read_parquet(FWD_PATH, columns=fwd_cols)
    fwd['date'] = fwd.date.astype(str).str[:10]
    fwd = fwd[fwd.sport.isin(SPORTS) & fwd.date.between('2026-12-01', '2026-12-22') &
                ~fwd.date.str[5:10].isin(EXCLUDED_MMDD) & fwd.price_source.eq('kalshi_ask')].copy()
    for col in ('ask', 'fair', 'hit', 'f_p_model'):
        fwd[col] = pd.to_numeric(fwd[col], errors='coerce')
    fwd = fwd[fwd.ask.between(0.001, 0.999) & fwd.hit.isin([0, 1]) &
              fwd.f_p_model.between(0.001, 0.999) & fwd.gid.notna()].copy()
    fwd = fwd.drop_duplicates(['sport', 'date', 'gid', 'entity', 'market', 'side', 'ask'], keep='first').reset_index(drop=True)
    fwd['gid'] = fwd.gid.astype(str)
    fwd['player_key'] = fwd.player_key.fillna(fwd.entity).astype(str)
    fwd['p_model'] = fwd.f_p_model
    fwd_tickets, fwd_candidates, fwd_support = select_tickets(fwd, 'FWD', haircut_fn, False, False)
    fwd_metrics, _ = evaluate(fwd_tickets)
    fwd_note = (
        '2026-27 full-season panel unavailable; Dec rows are zero-refit secondary only.'
        if not len(fwd) else
        f"Filtered to NBA/NHL/NFL real asks; NCAAB rows excluded. {fwd.date.nunique()} dates available."
    )

    # Audit only small public schema/summary fields from the JSONL; do not copy row data.
    combo_audit = audit_combo_jsonl()
    seasons = sorted(hist.season.unique())
    result = {
        'study': 'FBQ-247',
        'title': 'Asymmetric Barbell Tickets vs Pure K=6-12 Lock Parlays',
        'seed': SEED, 'bootstrap_replicates': B, 'generated_utc': pd.Timestamp.now(tz='UTC').isoformat(),
        'sources': {
            'historical_ticket_panel': 'research/freebuff_runs/fs_parlay_legs.parquet (read-only derived panel)',
            'forward_ticket_panel': 'research/freebuff_runs/fs_parlay_forward_legs.parquet (read-only; kalshi_ask rows)',
            'rfq_fills': 'research/freebuff_runs/rfq_fills.csv (read-only)',
            'combo_audit': 'data/real_kalshi_combos.jsonl (read-only minimal count/date/target summary)',
            'named_sport_feature_sources_schema_verified': [
                'research/freebuff_runs/fs_nba_base.parquet',
                'research/freebuff_runs/fs_nhl_dataset.parquet',
                'research/freebuff_runs/fs_nfl_dataset.parquet',
            ],
            'odds_hist_db': 'schema inspected through SQLite URI mode=ro; no rows used in scoring',
        },
        'data': {
            'historical_rows': int(len(hist)), 'historical_seasons': seasons,
            'historical_sports': {str(k): int(v) for k, v in hist.sport.value_counts().items()},
            'historical_price_sources': {str(k): int(v) for k, v in hist.price_source.value_counts().items()},
            'excluded_mmdd': sorted(EXCLUDED_MMDD), 'folds': fold_info,
        },
        'method': {
            'empirical_probability': 'train hit rate grouped by sport, market, side, and 0.02-wide fair bin; minimum n=30',
            'anchor_requirement': 'p_emp 0.92-0.96; Wilson 95% lower bound >=0.90; positive p_emp-ask',
            'kicker_requirement': 'p_emp and ask 0.50-0.65; positive p_emp-ask; same gid as anchor',
            'pure_lock_requirement': 'K 6-12; historical fair probability >=0.90 (stored model forward); ask >=0.90; unique player identities; games may repeat',
            'single_requirement': 'p_emp and ask 0.50-0.65; positive p_emp-ask',
            'payout_match': '1/(product(asks)/H(K) + exact taker fee) within +/-5% of target',
            'fee_formula': {
                'taker': 'ceil(0.07*p*(1-p)*100)/100',
                'maker_stress': 'ceil(0.0175*p*(1-p)*100)/100',
            },
            'rollover': 'all-in $1 bankroll, one matched ticket per eligible date; binary miss sets wealth to zero',
            'bootstrap': 'B=1000 date clusters; game-cluster contributions allocate each ticket profit/cost equally across distinct constituent gids; independent game-cluster samples for architecture contrasts',
            'multiplicity': 'BH and Holm across all supported strategy/fold/target ROI and pure-lock contrast tests',
        },
        'rfq_haircuts': rfq_info,
        'support': support,
        'metrics': metrics,
        'tests': tests,
        'multiplicity': {
            'n_tests': len(tests),
            'n_bh_le_0_05': int(sum(t['q_bh'] <= 0.05 for t in tests)),
            'n_holm_le_0_05': int(sum(t['q_holm'] <= 0.05 for t in tests)),
            'min_p': finite_float(min((t['p'] for t in tests), default=float('nan'))),
            'min_q_bh': finite_float(min((t['q_bh'] for t in tests), default=float('nan'))),
        },
        'gate': gate,
        'forward': {
            'n_rows': int(len(fwd)), 'n_dates': int(fwd.date.nunique()),
            'price_source_counts': {str(k): int(v) for k, v in fwd.price_source.value_counts().items()},
            'support': fwd_support, 'candidate_tickets_generated': fwd_candidates,
            'metrics': fwd_metrics, 'panel_note': fwd_note,
            'model_source': 'stored f_p_model; zero refit',
        },
        'combo_audit': combo_audit,
        'limitations': [
            'Historical prices are existing derived proxy/book asks, not executable Kalshi asks.',
            'RFQ haircut evidence is sparse in K=2-4 and does not identify a standalone K=3 fill effect.',
            'Physicality-mismatch variables are unavailable in the normalized ticket panel; same-game correlation is the kicker proxy.',
            'Game-cluster CI allocates each multi-game ticket profit and cost equally across its constituent gids; dependence across gids within a ticket remains approximate.',
            '3x and 5x support must arise from observed historical ask products after fees/haircuts; unsupported cells are not extrapolated.',
            'The Dec 2026 forward slice is a small zero-refit execution sanity check and does not replace full 2026-27 walk-forward evaluation.',
        ],
    }
    OUT_JSON.write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    write_report(result)
    print(json.dumps({
        'verdict': gate['verdict'], 'folds': fold_info,
        'support': support, 'primary_cells': len(metrics),
        'forward_rows': len(fwd), 'forward_cells': len(fwd_metrics),
        'artifact_json': str(OUT_JSON), 'artifact_md': str(OUT_MD),
    }, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
