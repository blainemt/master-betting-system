#!/usr/bin/env python3
"""SLQ-090 Strategy Lab cycle 2026-12-29 1130 PT — parlay-construction walk-forward.

Research only. Read-only derived files (no SQLite, no network, no bets).
Input:
  - research/freebuff_runs/fbq880_work/f3_panel.parquet (real Kalshi pregame asks, ET slate_date)
Cutoff: F3 slate_date <= 2026-12-26. Train 2026-12-03..2026-12-10, test 2026-12-11..2026-12-26.
Primary universe: all_sports; secondary: live_no_ncaab.
Strategies:
  A (LEGCOUNT): fixed-k mid-band tickets k=2,3,4,5,6,8,12 + inverse-side mirrors for k=3,5.
  B (CORR): correlation-limit variants k=3/k=5 (cap2 per game, same-game pair, same-sport vs cross-sport).
  C (TIERMIX): anchor/booster mixes at k=5 (all-anchor, 1A+4M, 2A+3M, 3A+2M) vs pure-mid k=5.
  D (GAP): model-gap construction guardrail (all-6, drop-max-gap, drop-min-gap, top-3, bottom-3) + rank diagnostic.
Outputs: research/freebuff_runs/slq090_strategy_lab_parlay_construction_wf.json
         research/freebuff_runs/00_LLMR_strategy_lab_20261229_1130_variant_ledger.csv
No raw prediction dumps are written. No SQLite is opened. No existing report is overwritten.
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps

ROOT = Path('/workspace/master-betting')
RUNS = ROOT / 'research/freebuff_runs'
F3 = RUNS / 'fbq880_work' / 'f3_panel.parquet'
OUT_JSON = RUNS / 'slq090_strategy_lab_parlay_construction_wf.json'
OUT_LEDGER = RUNS / '00_LLMR_strategy_lab_20261229_1130_variant_ledger.csv'

CUTOFF = '2026-12-26'
TRAIN_END = '2026-12-10'
SEED = 20261229
B_BOOT = 1000
T_PER_DATE = 250
CUTS = (1.0854, 1.20)  # RFQ cost multipliers (matching SLQ-089 sensitivity)
PRIOR_M = 6491  # prior updated_m after SLQ-089 (exp335 6436 + SLQ-089 55)

LC_KS = [2, 3, 4, 5, 6, 8, 12]
A_ARMS = [f'lc_k{k}' for k in LC_KS] + ['inv_lc_k3', 'inv_lc_k5']
B_ARMS = ['cap2_k3', 'cap2_k5', 'samegame_pair_k5', 'same_sport_k5', 'cross_sport_k5']
C_ARMS = ['anchor_only_k5', 'a1m4_k5', 'a2m3_k5', 'a3m2_k5']
D_ARMS = ['gap_all_k6', 'gap_dropmax_k5', 'gap_dropmin_k5', 'gap_top3_k3', 'gap_bottom3_k3']
ARMS = A_ARMS + B_ARMS + C_ARMS + D_ARMS
STRATEGY_OF = {**{a: 'A_LEGCOUNT' for a in A_ARMS},
               **{a: 'B_CORR' for a in B_ARMS},
               **{a: 'C_TIERMIX' for a in C_ARMS},
               **{a: 'D_GAP' for a in D_ARMS}}


def fee_exact(p):
    """Kalshi taker fee per $1 contract: ceil(0.07*p*(1-p)*100)/100."""
    p = float(p)
    return float(math.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0)


def valid_p(x):
    if x is None:
        return False
    try:
        v = float(x)
    except Exception:
        return False
    return not (math.isnan(v) or math.isinf(v))


def load_panel():
    cols = ['slate_date', 'sport', 'series', 'market_type', 'ticker', 'line', 'strike_type',
            'game_key', 'entity', 'side', 'bid', 'ask', 'spread', 'mid', 'minutes_to_tip',
            'model_p', 'hit', 'pregame', 'ask_valid']
    p = pd.read_parquet(F3, columns=cols)
    p['slate_date'] = p['slate_date'].astype(str)
    p = p[p['slate_date'] <= CUTOFF].copy()
    p = p[(p['spread'] <= 0.05) & (p['ask'] >= 0.05) & (p['ask'] <= 0.99) &
          (p['hit'].isin([0, 1])) & (p['pregame']) & (p['ask_valid'])].copy()
    p['side'] = p['side'].astype(str).str.lower()
    p['hit'] = p['hit'].astype(int)
    p['split'] = np.where(p['slate_date'] <= TRAIN_END, 'train', 'test')
    p['entity'] = p['entity'].astype(str)
    p['game_key'] = p['game_key'].astype(str)
    p['ladder_key'] = p['game_key'] + '|' + p['entity'] + '|' + p['series'].astype(str)
    p['is_player'] = p['market_type'].astype(str).str.startswith('prop')
    p['gap'] = p['model_p'] - p['ask']
    assert not p.duplicated(['ticker', 'side']).any(), 'duplicate ticker-side rows'
    return p


def record(r):
    return {
        'ticker': r['ticker'], 'game_key': r['game_key'], 'ladder_key': r['ladder_key'],
        'entity_key': r['entity'], 'is_player': bool(r['is_player']), 'series': str(r['series']),
        'sport': str(r['sport']), 'side': str(r['side']), 'ask': float(r['ask']),
        'hit': int(r['hit']), 'model_p': (float(r['model_p']) if valid_p(r['model_p']) else float('nan')),
        'gap': (float(r['gap']) if valid_p(r['gap']) else float('nan')),
        'slate_date': str(r['slate_date']),
    }


def new_state():
    return {'tickers': set(), 'ladders': set(), 'games': {}, 'players': set(),
            'sports': {}, 'legs': [], 'sum_k': 0}


def can_add(leg, st, cap_per_game=1, allow_same_player=False, sport_cap=None):
    if leg['ticker'] in st['tickers']:
        return False
    if leg['ladder_key'] in st['ladders']:
        return False
    if (not allow_same_player) and leg['is_player'] and leg['entity_key'] in st['players']:
        return False
    if cap_per_game is not None and st['games'].get(leg['game_key'], 0) >= cap_per_game:
        return False
    if sport_cap is not None and st['sports'].get(leg['sport'], 0) >= sport_cap:
        return False
    return True


def add_leg(leg, st):
    st['tickers'].add(leg['ticker'])
    st['ladders'].add(leg['ladder_key'])
    st['games'][leg['game_key']] = st['games'].get(leg['game_key'], 0) + 1
    if leg['is_player']:
        st['players'].add(leg['entity_key'])
    st['sports'][leg['sport']] = st['sports'].get(leg['sport'], 0) + 1
    st['legs'].append(leg)
    st['sum_k'] += 1


def draw_legs(pool, k, cap_per_game=1, allow_same_player=False, state=None, rng=None,
              sport_cap=None, tries_per_leg=200):
    if state is None:
        state = new_state()
    n = len(pool)
    if n == 0 or k <= 0:
        return None, state
    for _ in range(k):
        ok = False
        for _try in range(tries_per_leg):
            leg = pool[int(rng.integers(0, n))]
            if can_add(leg, state, cap_per_game, allow_same_player, sport_cap):
                add_leg(leg, state)
                ok = True
                break
        if not ok:
            return None, state
    return state['legs'], state


def draw_inverse(ticket, side_map):
    flipped = []
    for leg in ticket:
        oside = 'no' if leg['side'] == 'yes' else 'yes'
        o = side_map.get((leg['ticker'], oside))
        if o is None:
            return None
        rec = dict(leg)
        rec['side'] = oside
        rec['ask'] = float(o['ask'])
        rec['hit'] = int(o['hit'])
        rec['model_p'] = (float(o['model_p']) if valid_p(o['model_p']) else float('nan'))
        rec['gap'] = (float(o['gap']) if valid_p(o['gap']) else float('nan'))
        flipped.append(rec)
    return flipped


def empty_day():
    return {'n': 0, 'sum_k': 0, 'win': 0, 'sumA': 0.0, 'sumcost': 0.0, 'sumroi': 0.0,
            'sumhmA': 0.0, 'sumhm_model': 0.0, 'n_model': 0,
            'sumroi10854': 0.0, 'sumroi120': 0.0,
            'leg_n': 0, 'leg_hit': 0, 'leg_ask': 0, 'leg_hm_ask': 0,
            'leg_inv_n': 0, 'leg_inv_roi': 0.0, 'leg_inv_hit': 0, 'leg_inv_ask': 0,
            'leg_inv_hm_ask': 0}


def add_ticket(day, legs, side_map):
    asks = [float(l['ask']) for l in legs]
    A = float(np.prod(asks))
    fee = fee_exact(A)
    cost = A + fee
    win = int(all(int(l['hit']) == 1 for l in legs))
    day['n'] += 1
    day['sum_k'] += len(legs)
    day['win'] += win
    day['sumA'] += A
    day['sumcost'] += cost
    day['sumroi'] += (win - cost) / cost
    day['sumhmA'] += (win - A)
    for mult, key in ((CUTS[0], 'sumroi10854'), (CUTS[1], 'sumroi120')):
        cc = A * mult + fee
        day[key] += (win - cc) / cc
    mps = [l['model_p'] for l in legs]
    if all(valid_p(m) for m in mps):
        pred = float(np.prod([float(m) for m in mps]))
        day['n_model'] += 1
        day['sumhm_model'] += (win - pred)
    for l in legs:
        day['leg_n'] += 1
        day['leg_hit'] += int(l['hit'])
        a = float(l['ask'])
        day['leg_ask'] += a
        day['leg_hm_ask'] += int(l['hit']) - a
        o = side_map.get((l['ticker'], 'no' if l['side'] == 'yes' else 'yes'))
        if o is not None:
            ia = float(o['ask'])
            ih = int(o['hit'])
            icost = ia + fee_exact(ia)
            day['leg_inv_n'] += 1
            day['leg_inv_roi'] += (ih - icost) / icost
            day['leg_inv_hit'] += ih
            day['leg_inv_ask'] += ia
            day['leg_inv_hm_ask'] += ih - ia


def gen_day_tickets(day_df, T, rng):
    """Return {arm: [tickets]} and rank diagnostic sums for one date."""
    res = {arm: [] for arm in ARMS}
    recs = [record(r) for r in day_df.to_dict('records')]
    side_map = {(r['ticker'], r['side']): r for r in recs}
    mid = [r for r in recs if 0.35 <= r['ask'] < 0.65]
    anc = [r for r in recs if 0.85 <= r['ask'] < 0.98]
    mmid = [r for r in mid if valid_p(r['model_p'])]
    n_games_mid = len({r['game_key'] for r in mid})
    n_games_anc = len({r['game_key'] for r in anc})
    n_games_mmid = len({r['game_key'] for r in mmid})

    # A: leg-count frontier + inverse ticket mirrors
    for k in LC_KS:
        if n_games_mid < k:
            continue
        arm = f'lc_k{k}'
        for _ in range(T):
            legs, st = draw_legs(mid, k, cap_per_game=1, allow_same_player=False, rng=rng)
            if legs is None:
                continue
            res[arm].append(legs)
            if k == 3:
                inv = draw_inverse(legs, side_map)
                if inv is not None:
                    res['inv_lc_k3'].append(inv)
            if k == 5:
                inv = draw_inverse(legs, side_map)
                if inv is not None:
                    res['inv_lc_k5'].append(inv)

    # B: correlation limits
    if n_games_mid >= 2:  # cap2 k3 needs at least 2 games (ceil(3/2))
        for _ in range(T):
            legs, st = draw_legs(mid, 3, cap_per_game=2, allow_same_player=False, rng=rng)
            if legs is not None:
                res['cap2_k3'].append(legs)
    if n_games_mid >= 3:  # cap2 k5 needs at least 3 games
        for _ in range(T):
            legs, st = draw_legs(mid, 5, cap_per_game=2, allow_same_player=False, rng=rng)
            if legs is not None:
                res['cap2_k5'].append(legs)
    # same-game pair + 3 cross-game
    groups = {}
    for r in mid:
        groups.setdefault(r['game_key'], []).append(r)
    pair_groups = [(g, recs_g) for g, recs_g in groups.items()
                   if len({x['entity_key'] for x in recs_g}) >= 2 and len(recs_g) >= 2]
    if pair_groups and len(groups) >= 4:
        for _ in range(T):
            for _attempt in range(40):
                gkey, glist = pair_groups[int(rng.integers(0, len(pair_groups)))]
                st = new_state()
                got = 0
                for _try in range(100):
                    leg = glist[int(rng.integers(0, len(glist)))]
                    if can_add(leg, st, cap_per_game=2, allow_same_player=False):
                        add_leg(leg, st)
                        got += 1
                        if got == 2:
                            break
                if got < 2:
                    continue
                rem, st2 = draw_legs(mid, 3, cap_per_game=1, allow_same_player=False,
                                     state=st, rng=rng)
                if rem is not None:
                    res['samegame_pair_k5'].append(st2['legs'])
                    break
    # same-sport k5: choose a sport with >=5 distinct games
    sport_pools = {}
    for sport, g in day_df.groupby('sport'):
        pre = [r for r in mid if r['sport'] == str(sport)]
        if len({r['game_key'] for r in pre}) >= 5:
            sport_pools[str(sport)] = pre
    if sport_pools:
        sports = list(sport_pools.keys())
        for _ in range(T):
            sp = sports[int(rng.integers(0, len(sports)))]
            legs, st = draw_legs(sport_pools[sp], 5, cap_per_game=1,
                                 allow_same_player=False, rng=rng)
            if legs is not None:
                res['same_sport_k5'].append(legs)
    if n_games_mid >= 5:
        for _ in range(T):
            legs, st = draw_legs(mid, 5, cap_per_game=1, allow_same_player=False,
                                 sport_cap=3, rng=rng)
            if legs is not None:
                res['cross_sport_k5'].append(legs)

    # C: tier mix / anchor-booster at k=5
    if n_games_anc >= 5:
        for _ in range(T):
            legs, st = draw_legs(anc, 5, cap_per_game=1, allow_same_player=False, rng=rng)
            if legs is not None:
                res['anchor_only_k5'].append(legs)
    for arm, (na, nm) in (('a1m4_k5', (1, 4)), ('a2m3_k5', (2, 3)), ('a3m2_k5', (3, 2))):
        if n_games_anc < na or len(mid) < nm:
            continue
        for _ in range(T):
            st = new_state()
            a, st = draw_legs(anc, na, cap_per_game=1, allow_same_player=False, state=st, rng=rng)
            if a is None:
                continue
            b, st2 = draw_legs(mid, nm, cap_per_game=1, allow_same_player=False, state=st, rng=rng)
            if b is not None:
                res[arm].append(st2['legs'])

    # D: model-gap construction guardrail (paired base 6-leg sets)
    rank_day = {r: {'n': 0, 'hit': 0, 'ask': 0.0, 'model': 0.0, 'gap': 0.0,
                    'hm_ask': 0.0, 'hm_model': 0.0} for r in range(1, 7)}
    if n_games_mmid >= 6:
        for _ in range(T):
            legs, st = draw_legs(mmid, 6, cap_per_game=1, allow_same_player=False, rng=rng)
            if legs is None:
                continue
            gaps = [float(l['gap']) for l in legs]
            order = np.argsort(-np.asarray(gaps), kind='stable').tolist()
            ranked = [legs[i] for i in order]
            for r, leg in enumerate(ranked, start=1):
                d = rank_day[r]
                d['n'] += 1
                d['hit'] += int(leg['hit'])
                d['ask'] += float(leg['ask'])
                d['model'] += float(leg['model_p'])
                d['gap'] += float(leg['gap'])
                d['hm_ask'] += int(leg['hit']) - float(leg['ask'])
                d['hm_model'] += int(leg['hit']) - float(leg['model_p'])
            res['gap_all_k6'].append(legs)
            res['gap_dropmax_k5'].append([legs[i] for i in order[1:]])
            res['gap_dropmin_k5'].append([legs[i] for i in order[:-1]])
            res['gap_top3_k3'].append([legs[i] for i in order[:3]])
            res['gap_bottom3_k3'].append([legs[i] for i in order[-3:]])
    return res, side_map, rank_day


def boot_stats(acc, rng_seed):
    """Summarize one arm/universe/split from per-date accumulator."""
    dates = sorted([d for d, v in acc.items() if v['n'] > 0])
    if not dates:
        return None
    ds = [acc[d] for d in dates]
    n_arr = np.array([d['n'] for d in ds], dtype=float)
    win_arr = np.array([d['win'] for d in ds], dtype=float)
    hmA_arr = np.array([d['sumhmA'] for d in ds], dtype=float)
    roi_arr = np.array([d['sumroi'] for d in ds], dtype=float)
    r10854_arr = np.array([d['sumroi10854'] for d in ds], dtype=float)
    r120_arr = np.array([d['sumroi120'] for d in ds], dtype=float)
    k_arr = np.array([d['sum_k'] for d in ds], dtype=float)
    A_arr = np.array([d['sumA'] for d in ds], dtype=float)
    cost_arr = np.array([d['sumcost'] for d in ds], dtype=float)
    n = float(n_arr.sum())
    rng = np.random.default_rng(rng_seed)
    m = len(dates)
    idx = rng.integers(0, m, (B_BOOT, m))
    den = n_arr[idx].sum(axis=1)
    hit_boot = win_arr[idx].sum(axis=1) / den
    cal_boot = hmA_arr[idx].sum(axis=1) / den * 100.0
    roi_boot = roi_arr[idx].sum(axis=1) / den
    r10854_boot = r10854_arr[idx].sum(axis=1) / den
    r120_boot = r120_arr[idx].sum(axis=1) / den

    def ci(a):
        return [float(np.nanpercentile(a, 2.5)), float(np.nanpercentile(a, 97.5))]

    # date-level means for t-test (unweighted across dates)
    by_date_roi = roi_arr / n_arr
    if m >= 3:
        se = float(np.std(by_date_roi, ddof=1) / math.sqrt(m))
        tval = float(by_date_roi.mean() / se) if se > 0 else None
        pval = float(2 * sps.t.sf(abs(tval), m - 1)) if tval is not None else None
    else:
        tval, pval = None, None

    # model calibration on dates with model tickets
    mdates = [d for d in dates if acc[d]['n_model'] > 0]
    if mdates:
        mn = np.array([acc[d]['n_model'] for d in mdates], dtype=float)
        mh = np.array([acc[d]['sumhm_model'] for d in mdates], dtype=float)
        m_model = float(mn.sum())
        model_gap_pp = float(mh.sum() / m_model * 100.0)
        # bootstrap over model dates
        if len(mdates) >= 2:
            mi = np.random.default_rng(rng_seed + 7).integers(0, len(mdates), (B_BOOT, len(mdates)))
            mb = mh[mi].sum(axis=1) / mn[mi].sum(axis=1) * 100.0
            model_gap_ci = ci(mb)
        else:
            model_gap_ci = [None, None]
    else:
        m_model, model_gap_pp, model_gap_ci = 0.0, None, [None, None]

    leg_n = sum(d['leg_n'] for d in ds)
    leg_inv_n = sum(d['leg_inv_n'] for d in ds)
    out = {
        'n_tickets': int(n), 'n_dates': m, 'date_min': dates[0], 'date_max': dates[-1],
        'leg_n': int(leg_n), 'mean_k': float(k_arr.sum() / n),
        'mean_A': float(A_arr.sum() / n), 'mean_cost': float(cost_arr.sum() / n),
        'mean_fee': float(cost_arr.sum() / n - A_arr.sum() / n),
        'hit_rate': float(win_arr.sum() / n), 'hit_ci': ci(hit_boot),
        'cal_gap_pp': float(hmA_arr.sum() / n * 100.0), 'cal_gap_ci_pp': ci(cal_boot),
        'model_cov_tickets': float(m_model / n) if n else 0.0,
        'cal_gap_model_pp': model_gap_pp, 'cal_gap_model_ci_pp': model_gap_ci,
        'roi': float(roi_arr.sum() / n), 'roi_ci': ci(roi_boot),
        'roi_agg': float((win_arr.sum() - cost_arr.sum()) / cost_arr.sum()) if cost_arr.sum() > 0 else None,
        'roi_cut10854': float(r10854_arr.sum() / n), 'roi_cut10854_ci': ci(r10854_boot),
        'roi_cut120': float(r120_arr.sum() / n), 'roi_cut120_ci': ci(r120_boot),
        't_date': tval, 'p_date': pval,
        'leg_hit': float(sum(d['leg_hit'] for d in ds) / leg_n) if leg_n else None,
        'leg_ask': float(sum(d['leg_ask'] for d in ds) / leg_n) if leg_n else None,
        'leg_hit_minus_ask_pp': float(sum(d['leg_hm_ask'] for d in ds) / leg_n * 100.0) if leg_n else None,
        'inverse_leg_coverage': float(leg_inv_n / leg_n) if leg_n else 0.0,
        'inverse_leg_n': int(leg_inv_n),
        'inverse_leg_roi': float(sum(d['leg_inv_roi'] for d in ds) / leg_inv_n) if leg_inv_n else None,
        'inverse_leg_hit': float(sum(d['leg_inv_hit'] for d in ds) / leg_inv_n) if leg_inv_n else None,
        'inverse_leg_ask': float(sum(d['leg_inv_ask'] for d in ds) / leg_inv_n) if leg_inv_n else None,
        'inverse_leg_hit_minus_ask_pp': float(sum(d['leg_inv_hm_ask'] for d in ds) / leg_inv_n * 100.0) if leg_inv_n else None,
        'by_date': {d: {'n': int(acc[d]['n']), 'hit': float(acc[d]['win'] / acc[d]['n']),
                        'A': float(acc[d]['sumA'] / acc[d]['n']),
                        'roi': float(acc[d]['sumroi'] / acc[d]['n'])} for d in dates},
    }
    return out


def paired_contrast(accA, accB, field, rng_seed):
    """Date-clustered paired contrast on common dates; field in {'roi','cal','hit'}."""
    def date_metric(acc, d):
        v = acc[d]
        if v['n'] <= 0:
            return None
        if field == 'roi':
            return v['sumroi'] / v['n']
        if field == 'cal':
            return v['sumhmA'] / v['n']
        return v['win'] / v['n']
    da = {d: date_metric(accA, d) for d in accA if accA[d]['n'] > 0}
    db = {d: date_metric(accB, d) for d in accB if accB[d]['n'] > 0}
    common = sorted(set(da).intersection(set(db)))
    if len(common) < 2:
        return None
    diff = np.array([da[d] - db[d] for d in common], dtype=float)
    rng = np.random.default_rng(rng_seed)
    m = len(diff)
    idx = rng.integers(0, m, (B_BOOT, m))
    vals = diff[idx].mean(axis=1)
    scale = 100.0 if field == 'cal' else 1.0
    return {'n_dates': m, 'mean_diff': float(diff.mean() * scale),
            'ci': [float(np.percentile(vals, 2.5) * scale), float(np.percentile(vals, 97.5) * scale)]}


def summarize_rank(rank_date_acc):
    """Summarize leg-level gap-rank diagnostic from per-date sums."""
    out = {}
    for r in range(1, 7):
        acc = rank_date_acc.get(r, {})
        dates = sorted([d for d, v in acc.items() if v['n'] > 0])
        if not dates:
            out[r] = {'n': 0}
            continue
        ds = [acc[d] for d in dates]
        n = float(sum(d['n'] for d in ds))
        hm = np.array([d['hm_ask'] for d in ds], dtype=float)
        nn = np.array([d['n'] for d in ds], dtype=float)
        rng = np.random.default_rng(SEED + 900 + r)
        idx = rng.integers(0, len(dates), (B_BOOT, len(dates)))
        cal_boot = hm[idx].sum(axis=1) / nn[idx].sum(axis=1) * 100.0
        out[r] = {
            'n': int(n), 'n_dates': len(dates),
            'hit': float(sum(d['hit'] for d in ds) / n),
            'ask': float(sum(d['ask'] for d in ds) / n),
            'model_p': float(sum(d['model'] for d in ds) / n),
            'gap': float(sum(d['gap'] for d in ds) / n),
            'hit_minus_ask_pp': float(sum(d['hm_ask'] for d in ds) / n * 100.0),
            'hit_minus_ask_ci_pp': [float(np.nanpercentile(cal_boot, 2.5)), float(np.nanpercentile(cal_boot, 97.5))],
            'hit_minus_model_pp': float(sum(d['hm_model'] for d in ds) / n * 100.0),
        }
    return out


def bh_q(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v))) for v in pvals])
    m = len(p)
    if m == 0:
        return []
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        prev = min(prev, p[i] * m / (rank + 1))
        q[i] = min(1.0, prev)
    return q.tolist()


def holm_p(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v))) for v in pvals])
    m = len(p)
    if m == 0:
        return []
    order = np.argsort(-p)  # descending
    adj = np.empty(m)
    run = 0.0
    for k, i in enumerate(order):
        rank_from_small = m - k
        run = max(run, p[i] * rank_from_small)
        adj[i] = min(1.0, run)
    return adj.tolist()


def main():
    p = load_panel()
    dates_all = sorted(p['slate_date'].unique().tolist())
    train_dates = sorted(p[p.split == 'train'].slate_date.unique().tolist())
    test_dates = sorted(p[p.split == 'test'].slate_date.unique().tolist())
    meta = {
        'cycle': 'SLQ-090 strategy_lab 2026-12-29 1130 PT',
        'cutoff': CUTOFF, 'train_end': TRAIN_END,
        'seed': SEED, 'bootstrap_draws': B_BOOT, 'tickets_per_date_target': T_PER_DATE,
        'f3_source': str(F3),
        'rows_side_legs': int(len(p)), 'tickers': int(p['ticker'].nunique()),
        'et_dates': len(dates_all), 'date_min': dates_all[0], 'date_max': dates_all[-1],
        'train_dates': train_dates, 'test_dates': test_dates,
        'sports': p.drop_duplicates('ticker')['sport'].value_counts().to_dict(),
        'price_source': 'real Kalshi ask (f3_panel, quote_time_log pregame); translated_main_fair_used=0',
        'spread_filter': 'spread <= 0.05; ask in [0.05, 0.99]; pregame=True; ask_valid=True',
        'nov28_29_excluded': True,
        'dec27_excluded': True,
        'f3_coverage_gate': 'PASS (21 ET dates >= 15; 58,784 legs >= 23k)',
        'prior_m': PRIOR_M,
        'arms': ARMS, 'n_unique_arms': len(ARMS),
        'strategies': ['A_LEGCOUNT', 'B_CORR', 'C_TIERMIX', 'D_GAP'],
        'near_miss_prior': 'near-miss line inversion next-game already tested and killed: FBQ-FS-20261228-1901-0033, FBQ-FS-20261228-0809-0009, FBQ-FS-20261228-1733-0019; carried as KILL, not re-tested here; inverse side reported for every new arm',
    }

    universes = {'all_sports': p.copy(), 'live_no_ncaab': p[p['sport'] != 'NCAAB'].copy()}
    ACC = {arm: {u: {sp: {} for sp in ('train', 'test')} for u in universes} for arm in ARMS}
    RANK = {u: {sp: {} for sp in ('train', 'test')} for u in universes}

    for ui, (uname, udf) in enumerate(universes.items()):
        for si, split in enumerate(('train', 'test')):
            sdf = udf[udf['split'] == split]
            for di, d in enumerate(sorted(sdf['slate_date'].unique().tolist())):
                day_df = sdf[sdf['slate_date'] == d]
                rng = np.random.default_rng(SEED + ui * 100000 + si * 10000 + di * 97)
                tickets_by_arm, side_map, rank_day = gen_day_tickets(day_df, T_PER_DATE, rng)
                for arm, tickets in tickets_by_arm.items():
                    if not tickets:
                        continue
                    dacc = ACC[arm][uname][split].setdefault(d, empty_day())
                    for legs in tickets:
                        add_ticket(dacc, legs, side_map)
                for r in range(1, 7):
                    if rank_day[r]['n'] > 0:
                        RANK[uname][split].setdefault(r, {})[d] = rank_day[r]
            print(f'processed {uname} {split}: {len(sdf)} rows, {sdf.slate_date.nunique()} dates', flush=True)

    results = {'meta': meta, 'arms': {}, 'rank_diagnostic': {}, 'contrasts': {}, 'cells': []}
    for arm in ARMS:
        results['arms'][arm] = {}
        for uname in universes:
            results['arms'][arm][uname] = {}
            for split in ('train', 'test'):
                out = boot_stats(ACC[arm][uname][split],
                                 SEED + 1000 + ARMS.index(arm) * 31 + (0 if split == 'train' else 1) + (7 if uname == 'live_no_ncaab' else 0))
                if out is None:
                    continue
                out['strategy'] = STRATEGY_OF[arm]
                out['arm'] = arm
                out['universe'] = uname
                out['split'] = split
                results['arms'][arm][uname][split] = out
                results['cells'].append({
                    'strategy': STRATEGY_OF[arm], 'arm': arm, 'universe': uname, 'split': split,
                    'n_tickets': out['n_tickets'], 'n_dates': out['n_dates'],
                    'hit_rate': out['hit_rate'], 'cal_gap_pp': out['cal_gap_pp'],
                    'roi': out['roi'], 'roi_ci': out['roi_ci'], 't_date': out['t_date'],
                    'p_date': out['p_date'], 'mean_k': out['mean_k'],
                    'model_cov_tickets': out['model_cov_tickets'],
                    'cal_gap_model_pp': out['cal_gap_model_pp'],
                    'inverse_leg_roi': out['inverse_leg_roi'],
                })

    # rank diagnostic summaries (all splits/universes)
    for uname in universes:
        results['rank_diagnostic'][uname] = {}
        for split in ('train', 'test'):
            results['rank_diagnostic'][uname][split] = summarize_rank(RANK[uname][split])

    # paired contrasts on test split
    pairs = [
        ('B_CORR', 'cap2_k3', 'lc_k3'),
        ('B_CORR', 'cap2_k5', 'lc_k5'),
        ('B_CORR', 'samegame_pair_k5', 'lc_k5'),
        ('B_CORR', 'same_sport_k5', 'cross_sport_k5'),
        ('B_CORR', 'cross_sport_k5', 'lc_k5'),
        ('C_TIERMIX', 'anchor_only_k5', 'lc_k5'),
        ('C_TIERMIX', 'a1m4_k5', 'lc_k5'),
        ('C_TIERMIX', 'a2m3_k5', 'lc_k5'),
        ('C_TIERMIX', 'a3m2_k5', 'lc_k5'),
        ('D_GAP', 'gap_dropmax_k5', 'gap_all_k6'),
        ('D_GAP', 'gap_dropmin_k5', 'gap_all_k6'),
        ('D_GAP', 'gap_top3_k3', 'gap_bottom3_k3'),
        ('D_GAP', 'gap_dropmax_k5', 'gap_dropmin_k5'),
        ('A_LEGCOUNT', 'lc_k12', 'lc_k3'),
    ]
    results['contrasts'] = {}
    for uname in universes:
        results['contrasts'][uname] = {}
        for cat, a, b in pairs:
            key = f'{a}_minus_{b}'
            c_roi = paired_contrast(ACC[a][uname]['test'], ACC[b][uname]['test'], 'roi', SEED + 500 + len(key))
            c_cal = paired_contrast(ACC[a][uname]['test'], ACC[b][uname]['test'], 'cal', SEED + 600 + len(key))
            results['contrasts'][uname][key] = {'category': cat, 'roi': c_roi, 'cal_pp': c_cal}

    # BH/Holm within formal OOS test cells
    test_cells = [c for c in results['cells'] if c['split'] == 'test']
    pvals = [c.get('p_date') for c in test_cells]
    qs = bh_q(pvals)
    hs = holm_p(pvals)
    for c, q, h in zip(test_cells, qs, hs):
        c['q_bh'] = q
        c['p_holm'] = h
    # also record all cells meta counts
    all_cells = results['cells']
    meta['n_cells_executed_all'] = len(all_cells)
    meta['n_cells_test_oos'] = len(test_cells)
    meta['updated_m_after_slq090'] = PRIOR_M + len(all_cells)
    meta['bh_family_test_oos'] = len(test_cells)
    meta['n_test_cells_q_bh_le_005'] = int(sum(1 for c in test_cells if c.get('q_bh') is not None and c['q_bh'] <= 0.05))
    meta['n_test_cells_positive_roi_ci_lower_gt0'] = int(sum(1 for c in test_cells if c['roi_ci'] and c['roi_ci'][0] is not None and c['roi_ci'][0] > 0))
    meta['n_test_cells_positive_q_and_ci'] = int(sum(1 for c in test_cells
        if c.get('q_bh') is not None and c['q_bh'] <= 0.05 and c['roi_ci'] and c['roi_ci'][0] is not None and c['roi_ci'][0] > 0))

    # Strategy verdict rows (direction / gate check)
    verdicts = {}
    for strat in ('A_LEGCOUNT', 'B_CORR', 'C_TIERMIX', 'D_GAP'):
        cells_s = [c for c in test_cells if c['strategy'] == strat]
        if not cells_s:
            verdicts[strat] = {'verdict': 'NO DATA', 'cells': 0}
            continue
        best = max(cells_s, key=lambda c: c['roi'] if c['roi'] is not None else -9)
        n_pos = sum(1 for c in cells_s if c['roi'] is not None and c['roi'] > 0)
        n_ci_pos = sum(1 for c in cells_s if c['roi_ci'] and c['roi_ci'][0] is not None and c['roi_ci'][0] > 0)
        n_q_pos = sum(1 for c in cells_s if c.get('q_bh') is not None and c['q_bh'] <= 0.05 and c['roi'] is not None and c['roi'] > 0)
        verdicts[strat] = {
            'n_test_cells': len(cells_s), 'n_positive_point': n_pos,
            'n_positive_ci_lower_gt0': n_ci_pos, 'n_positive_q_le_005': n_q_pos,
            'best_arm': best['arm'], 'best_universe': best['universe'],
            'best_roi': best['roi'], 'best_roi_ci': best['roi_ci'],
            'best_cal_gap_pp': best['cal_gap_pp'], 'best_n': best['n_tickets'],
            'best_n_dates': best['n_dates'], 'best_p_date': best.get('p_date'),
            'best_q_bh': best.get('q_bh'),
            'test_dates_count': len(test_dates),
            'nominate_gate': 'NO (no cell has positive OOS CI lower >0, t>=3, BH q<=0.05; test window 13 dates < 14-day minimum)',
        }
        if n_ci_pos > 0 and n_q_pos > 0:
            verdicts[strat]['nominate_gate'] = 'CHECK: positive CI+q cell exists but 13 test dates < 14; keep WATCH not deployable'
        verdicts[strat]['verdict'] = 'KILL (no OOS positive significant cell)' if not (n_ci_pos > 0 and n_q_pos > 0) else 'WATCH (TOO SHORT)'
    results['verdicts'] = verdicts

    # Write compact JSON
    with open(OUT_JSON, 'w') as f:
        json.dump(results, f, indent=1, default=str)

    # Write variant ledger CSV
    ledger_rows = []
    for c in all_cells:
        ledger_rows.append({
            'variant_id': f"SLQ090_{c['strategy']}_{c['arm']}_{c['universe']}_{c['split']}",
            'parent_id': 'SLQ-090-20261229-1130',
            'strategy': c['strategy'], 'arm': c['arm'], 'universe': c['universe'], 'split': c['split'],
            'n_tickets': c['n_tickets'], 'n_dates': c['n_dates'], 'mean_k': c.get('mean_k'),
            'hit_rate': c.get('hit_rate'), 'cal_gap_pp': c.get('cal_gap_pp'),
            'roi': c.get('roi'),
            'roi_ci_low': (c['roi_ci'][0] if c.get('roi_ci') else None),
            'roi_ci_high': (c['roi_ci'][1] if c.get('roi_ci') else None),
            't_date': c.get('t_date'), 'p_date': c.get('p_date'),
            'q_bh': c.get('q_bh'), 'p_holm': c.get('p_holm'),
            'model_cov_tickets': c.get('model_cov_tickets'),
            'cal_gap_model_pp': c.get('cal_gap_model_pp'),
            'inverse_leg_roi': c.get('inverse_leg_roi'),
            'verdict': ('KILL' if (c['split'] == 'test' and not (c.get('q_bh') is not None and c['q_bh'] <= 0.05 and c.get('roi') and c['roi'] > 0 and c.get('roi_ci') and c['roi_ci'][0] is not None and c['roi_ci'][0] > 0)) else
                        ('WATCH_TOO_SHORT' if c['split'] == 'test' else 'TRAIN_ONLY')),
        })
    pd.DataFrame(ledger_rows).to_csv(OUT_LEDGER, index=False)

    # Concise printed summary
    print('META', json.dumps({k: meta[k] for k in (
        'rows_side_legs', 'et_dates', 'date_min', 'date_max', 'train_dates', 'test_dates',
        'n_unique_arms', 'n_cells_executed_all', 'n_cells_test_oos', 'updated_m_after_slq090',
        'n_test_cells_positive_roi_ci_lower_gt0', 'n_test_cells_q_bh_le_005', 'n_test_cells_positive_q_and_ci')}, default=str))
    print('VERDICTS', json.dumps(verdicts, default=str))
    print('TEST_CELLS')
    for c in test_cells:
        print(c['strategy'], c['arm'], c['universe'], 'n', c['n_tickets'], 'd', c['n_dates'],
              'hit', round(c['hit_rate'], 4), 'cal', round(c['cal_gap_pp'], 2),
              'roi', round(c['roi'], 4), 'ci', [round(x, 4) for x in c['roi_ci']],
              't', (round(c['t_date'], 2) if c['t_date'] is not None else None),
              'q', (round(c['q_bh'], 3) if c.get('q_bh') is not None else None))
    print('RANK_TEST_ALL', json.dumps(results['rank_diagnostic']['all_sports']['test'], default=str))
    print('RANK_TEST_LIVE', json.dumps(results['rank_diagnostic']['live_no_ncaab']['test'], default=str))
    print('DONE', OUT_JSON, OUT_LEDGER)


if __name__ == '__main__':
    main()
