#!/usr/bin/env python3
"""SLQ-089 Strategy Lab cycle 2026-12-28 1130 PT — parlay-construction walk-forward.

Research only. Read-only derived files (no SQLite, no network, no bets).
Inputs:
  - research/freebuff_runs/fbq880_work/f3_panel.parquet (real Kalshi pregame asks, ET slate_date)
  - research/runpod_gpu/batch03_build/data/fs_parlay_legs.parquet (price_source=consensus_main ONLY)
Cutoff: F3 slate_date <= 2026-12-26 (train 12-03..12-10, test 12-11..12-26).
Outputs: research/freebuff_runs/slq089_strategy_lab_parlay_construction_wf.json/.md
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
HIST = ROOT / 'research/runpod_gpu/batch03_build/data/fs_parlay_legs.parquet'
OUT_JSON = RUNS / 'slq089_strategy_lab_parlay_construction_wf.json'
OUT_MD = RUNS / 'slq089_strategy_lab_parlay_construction_wf.md'

CUTOFF = '2026-12-26'
TRAIN_END = '2026-12-10'
SEED = 20261228
B_BOOT = 1000
T_PER_DATE = 300
CUTS = (1.0854, 1.20)  # SLQ-028 sub-25x median RFQ cut; conservative 1/0.85~1.176 rounded to 1.20

rng = np.random.default_rng(SEED)


def fee_exact(p):
    p = np.asarray(p, dtype=float)
    # Kalshi taker fee per $1 contract: ceil(0.07 * p * (1-p) * 100)/100 dollars
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def norm_pdf(x):
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def boot_ci_date(df, col, dates, B=B_BOOT, rng=None):
    """Date-clustered bootstrap CI of the ticket-weighted mean of col."""
    if len(df) == 0:
        return [None, None]
    rng = rng or np.random.default_rng(SEED)
    by_date = {d: g[col].to_numpy(dtype=float) for d, g in df.groupby('slate_date')}
    ds = list(by_date.keys())
    if len(ds) == 0:
        return [None, None]
    vals = []
    for _ in range(B):
        pick = rng.integers(0, len(ds), len(ds))
        chunks = [by_date[ds[i]] for i in pick]
        arr = np.concatenate(chunks)
        vals.append(arr.mean())
    return [float(np.nanpercentile(vals, 2.5)), float(np.nanpercentile(vals, 97.5))]


def fmt(x, nd=3):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return 'NA'
    return f'{x:.{nd}f}'


# ----------------------------------------------------------------------------
# Load F3 real-ask panel
# ----------------------------------------------------------------------------
cols = ['slate_date', 'sport', 'series', 'market_type', 'ticker', 'line', 'strike_type',
        'game_key', 'entity', 'side', 'bid', 'ask', 'spread', 'mid', 'minutes_to_tip',
        'model_p', 'hit']
p = pd.read_parquet(F3, columns=cols)
p['slate_date'] = p['slate_date'].astype(str)
p = p[(p['slate_date'] <= CUTOFF) & (p['spread'] <= 0.05) & (p['ask'] >= 0.05) & (p['ask'] <= 0.99)].copy()
p = p[p['hit'].isin([0, 1])].copy()
p['side'] = p['side'].astype(str).str.lower()
p['is_prop'] = p['market_type'].astype(str).str.startswith('prop')
p['is_player'] = p['is_prop']
p['entity_key'] = p['entity'].astype(str)
p['game_key'] = p['game_key'].astype(str)
p['ladder_key'] = p['game_key'] + '|' + p['entity_key'] + '|' + p['series'].astype(str)
p['hit'] = p['hit'].astype(int)
p['split'] = np.where(p['slate_date'] <= TRAIN_END, 'train', 'test')
# sanity: ticker-side uniqueness
assert not p.duplicated(['ticker', 'side']).any(), 'duplicate ticker-side rows'

f3_dates = sorted(p['slate_date'].unique().tolist())
f3_meta = {
    'rows_side_legs': int(len(p)),
    'tickers': int(p['ticker'].nunique()),
    'et_dates': len(f3_dates),
    'date_min': f3_dates[0], 'date_max': f3_dates[-1],
    'train_dates': sorted(p[p.split == 'train'].slate_date.unique().tolist()),
    'test_dates': sorted(p[p.split == 'test'].slate_date.unique().tolist()),
    'sports': p.drop_duplicates('ticker')['sport'].value_counts().to_dict(),
    'translated_main_fair_used': 0,
    'nov28_29_excluded': True,
}

# ----------------------------------------------------------------------------
# Near-miss q on F3 prop ladders: q = ask(side at L) - ask(same side at next stricter rung)
# YES stricter = line + 1.0 ; NO stricter = line - 1.0
# ----------------------------------------------------------------------------
look = p.set_index(['slate_date', 'ladder_key', 'side', 'line'])['ask'].to_dict()
qvals = np.full(len(p), np.nan)
lines = p['line'].to_numpy(dtype=float)
sides = p['side'].to_numpy()
sd_ = p['slate_date'].to_numpy()
lk = p['ladder_key'].to_numpy()
asks = p['ask'].to_numpy(dtype=float)
for i in range(len(p)):
    if not p['is_prop'].iat[i] or math.isnan(lines[i]):
        continue
    nxt = lines[i] + (1.0 if sides[i] == 'yes' else -1.0)
    key = (sd_[i], lk[i], sides[i], nxt)
    if key in look:
        qvals[i] = asks[i] - look[key]
p['nm_q'] = qvals
p['nm_has_q'] = p['nm_q'].notna()

# Inverse-side ask/hit lookup: opposite row of the same ticker
opp = p[['ticker', 'side', 'ask', 'hit']].copy()
opp['side'] = opp['side'].map({'yes': 'no', 'no': 'yes'})
opp = opp.rename(columns={'ask': 'inv_ask', 'hit': 'inv_hit'})
p = p.merge(opp, on=['ticker', 'side'], how='left')
p['has_inv'] = p['inv_ask'].notna()
print('rows without inverse side:', int((~p['has_inv']).sum()), 'tickers:', int(p.loc[~p['has_inv'], 'ticker'].nunique()))

# ----------------------------------------------------------------------------
# Ticket sampler
# ----------------------------------------------------------------------------
LEG_COLS = ['ticker', 'game_key', 'ladder_key', 'entity_key', 'is_player', 'series',
            'side', 'ask', 'hit', 'model_p', 'sport', 'slate_date']


def pool_rows(df):
    return df[LEG_COLS].to_dict('records')


def draw_state():
    return {'tickers': set(), 'ladders': set(), 'games': {}, 'players': set(), 'legs': []}


def can_add(leg, st, cap_per_game, allow_same_player):
    if leg['ticker'] in st['tickers']:
        return False
    if leg['ladder_key'] in st['ladders']:
        return False
    if not allow_same_player and leg['is_player'] and leg['entity_key'] in st['players']:
        return False
    if cap_per_game is not None and st['games'].get(leg['game_key'], 0) >= cap_per_game:
        return False
    return True


def add_leg(leg, st):
    st['tickers'].add(leg['ticker'])
    st['ladders'].add(leg['ladder_key'])
    st['games'][leg['game_key']] = st['games'].get(leg['game_key'], 0) + 1
    if leg['is_player']:
        st['players'].add(leg['entity_key'])
    st['legs'].append(leg)


def sample_legs(pool, k, cap_per_game=1, allow_same_player=False, state=None, rng_=None):
    rng_ = rng_ or rng
    st = state if state is not None else draw_state()
    n = len(pool)
    if n == 0:
        return None, st
    for _ in range(k):
        ok = False
        for _try in range(250):
            leg = pool[int(rng_.integers(0, n))]
            if can_add(leg, st, cap_per_game, allow_same_player):
                add_leg(leg, st)
                ok = True
                break
        if not ok:
            return None, st
    return st['legs'], st


def sample_pair_same_game(pool, k, rng_):
    """2 legs same game (distinct entity/ladder), remaining cross-game."""
    if len(pool) < k:
        return None
    groups = {}
    for rec in pool:
        groups.setdefault(rec['game_key'], []).append(rec)
    gkeys = [g for g, recs in groups.items() if len({r['entity_key'] for r in recs}) >= 2 and len(recs) >= 2]
    if not gkeys:
        return None
    for _ in range(120):
        g = gkeys[int(rng_.integers(0, len(gkeys)))]
        recs = groups[g]
        st = draw_state()
        got = 0
        for _try in range(120):
            leg = recs[int(rng_.integers(0, len(recs)))]
            if can_add(leg, st, 2, False):
                add_leg(leg, st)
                got += 1
                if got == 2:
                    break
        if got < 2:
            continue
        # remaining legs from other games (cap 1 each)
        rem = [r for r in pool if r['game_key'] != g]
        legs2, st2 = sample_legs(rem, k - 2, cap_per_game=1, allow_same_player=False, state=st, rng_=rng_)
        if legs2 is not None:
            return legs2
    return None


def sample_pair_same_player(pool, k, rng_):
    """2 legs same player/entity, different series, same game; remaining cross-game."""
    if len(pool) < k:
        return None
    groups = {}
    for rec in pool:
        if rec['is_player']:
            groups.setdefault(rec['entity_key'] + '|' + rec['game_key'], []).append(rec)
    keys = [g for g, recs in groups.items() if len({(r['series']) for r in recs}) >= 2]
    if not keys:
        return None
    for _ in range(120):
        g = keys[int(rng_.integers(0, len(keys)))]
        recs = groups[g]
        st = draw_state()
        got = 0
        series_used = set()
        for _try in range(120):
            leg = recs[int(rng_.integers(0, len(recs)))]
            if leg['series'] in series_used:
                continue
            if can_add(leg, st, 2, True):
                add_leg(leg, st)
                series_used.add(leg['series'])
                got += 1
                if got == 2:
                    break
        if got < 2:
            continue
        used_games = {r['game_key'] for r in recs if r['game_key'] in st['games']}
        rem = [r for r in pool if r['game_key'] not in st['games']]
        legs2, st2 = sample_legs(rem, k - 2, cap_per_game=1, allow_same_player=False, state=st, rng_=rng_)
        if legs2 is not None:
            return legs2
    return None


def eval_tickets(tickets, arm, split_name, category, detail=None):
    rows = []
    for legs in tickets:
        asks = [l['ask'] for l in legs]
        A = float(np.prod(asks))
        fee = float(fee_exact(A))
        win = int(all(l['hit'] == 1 for l in legs))
        roi = (win - (A + fee)) / (A + fee)
        r_cuts = {}
        for c in CUTS:
            cc = A * c + fee
            r_cuts[str(c)] = (win - cc) / cc
        mp = [l['model_p'] for l in legs]
        pred_model = float(np.prod(mp)) if all(m is not None and not (isinstance(m, float) and math.isnan(m)) for m in mp) else np.nan
        rows.append({
            'slate_date': legs[0]['slate_date'],
            'arm': arm, 'category': category, 'detail': detail or '',
            'A': A, 'fee': fee, 'cost': A + fee, 'win': win,
            'roi': roi, 'hit_minus_A': win - A,
            'pred_model': pred_model,
            'hit_minus_model': (win - pred_model) if not math.isnan(pred_model) else np.nan,
            'roi_cut10854': r_cuts['1.0854'], 'roi_cut120': r_cuts['1.2'],
            'leg_hits': [l['hit'] for l in legs],
            'leg_asks': asks,
            'leg_sports': [l['sport'] for l in legs],
            'leg_nm_q': [l.get('nm_q', np.nan) for l in legs],
        })
    if not rows:
        return None
    df = pd.DataFrame(rows)
    dates = sorted(df.slate_date.unique().tolist())
    out = {
        'arm': arm, 'category': category, 'split': split_name, 'detail': detail or '',
        'n_tickets': int(len(df)), 'n_dates': len(dates),
        'date_min': dates[0], 'date_max': dates[-1],
        'n_unique_tickers': int(df.explode('leg_hits').shape[0]),
        'mean_k': float(df['leg_hits'].str.len().mean()),
        'mean_A': float(df['A'].mean()),
        'mean_fee': float(df['fee'].mean()),
        'hit_rate': float(df['win'].mean()),
        'hit_ci': boot_ci_date(df, 'win', dates, rng=np.random.default_rng(SEED + 1)),
        'cal_gap_pp': float(df['hit_minus_A'].mean() * 100),
        'cal_gap_ci_pp': [x * 100 if x is not None else None for x in boot_ci_date(df, 'hit_minus_A', dates, rng=np.random.default_rng(SEED + 2))],
        'model_cov_tickets': float(df['pred_model'].notna().mean()),
        'cal_gap_model_pp': float(np.nanmean(df['hit_minus_model'].to_numpy() * 100)) if df['hit_minus_model'].notna().any() else None,
        'roi': float(df['roi'].mean()),
        'roi_ci': boot_ci_date(df, 'roi', dates, rng=np.random.default_rng(SEED + 3)),
        'roi_agg': float((df['win'] - df['cost']).sum() / df['cost'].sum()),
        'roi_ci_cut10854': boot_ci_date(df, 'roi_cut10854', dates, rng=np.random.default_rng(SEED + 4)),
        'roi_mean_cut10854': float(df['roi_cut10854'].mean()),
        'roi_ci_cut120': boot_ci_date(df, 'roi_cut120', dates, rng=np.random.default_rng(SEED + 5)),
        'roi_mean_cut120': float(df['roi_cut120'].mean()),
        'leg_hit': float(df['leg_hits'].explode().mean()),
        'leg_ask': float(df['leg_asks'].explode().mean()),
        'leg_sport_mix': pd.Series(df['leg_sports'].explode()).value_counts().to_dict(),
    }
    by_date_roi = df.groupby('slate_date')['roi'].mean().to_numpy()
    if len(by_date_roi) >= 3:
        se = by_date_roi.std(ddof=1) / math.sqrt(len(by_date_roi))
        tstat = by_date_roi.mean() / se if se > 0 else np.nan
        out['t_date'] = float(tstat) if not math.isnan(tstat) else None
        out['p_date'] = float(2 * sps.t.sf(abs(tstat), len(by_date_roi) - 1)) if not math.isnan(tstat) else None
    else:
        out['t_date'] = None; out['p_date'] = None
    out['by_date'] = {d: {'n': int(len(g)), 'hit': float(g['win'].mean()), 'A': float(g['A'].mean()), 'roi': float(g['roi'].mean())}
                     for d, g in df.groupby('slate_date')}
    return out, df


# ----------------------------------------------------------------------------
# Build arm ticket samples on F3, per split (train/test) and universe
# ----------------------------------------------------------------------------
universes = {
    'all_sports': p.copy(),
    'live_no_ncaab': p[p['sport'] != 'NCAAB'].copy(),
}


def make_tickets(df, arm, per_date=T_PER_DATE, seed_offset=0):
    tickets = []
    dates = sorted(df['slate_date'].unique().tolist())
    rr = np.random.default_rng(SEED + 1000 + seed_offset)
    for d in dates:
        dd = df[df['slate_date'] == d]
        if arm == 'pure_mid_k3':
            band = dd[(dd['ask'] >= 0.35) & (dd['ask'] < 0.65)]
            pool = pool_rows(band)
            for _ in range(per_date):
                legs, st = sample_legs(pool, 3, cap_per_game=1, allow_same_player=False, rng_=rr)
                if legs is not None:
                    tickets.append(legs)
        elif arm == 'anchor2_booster3':
            anc = pool_rows(dd[(dd['ask'] >= 0.85) & (dd['ask'] < 0.98)])
            mid = pool_rows(dd[(dd['ask'] >= 0.35) & (dd['ask'] < 0.65)])
            for _ in range(per_date):
                st = draw_state()
                a, st = sample_legs(anc, 2, cap_per_game=1, allow_same_player=False, state=st, rng_=rr)
                if a is None:
                    continue
                b, st = sample_legs(mid, 3, cap_per_game=1, allow_same_player=False, state=st, rng_=rr)
                if b is not None:
                    tickets.append(b)
        elif arm == 'anchor1_booster2_k3':
            anc = pool_rows(dd[(dd['ask'] >= 0.85) & (dd['ask'] < 0.98)])
            mid = pool_rows(dd[(dd['ask'] >= 0.35) & (dd['ask'] < 0.65)])
            for _ in range(per_date):
                st = draw_state()
                a, st = sample_legs(anc, 1, cap_per_game=1, allow_same_player=False, state=st, rng_=rr)
                if a is None:
                    continue
                b, st = sample_legs(mid, 2, cap_per_game=1, allow_same_player=False, state=st, rng_=rr)
                if b is not None:
                    tickets.append(b)
        elif arm == 'anchor2_booster4_k6':
            anc = pool_rows(dd[(dd['ask'] >= 0.85) & (dd['ask'] < 0.98)])
            mid = pool_rows(dd[(dd['ask'] >= 0.35) & (dd['ask'] < 0.65)])
            for _ in range(per_date):
                st = draw_state()
                a, st = sample_legs(anc, 2, cap_per_game=1, allow_same_player=False, state=st, rng_=rr)
                if a is None:
                    continue
                b, st = sample_legs(mid, 4, cap_per_game=1, allow_same_player=False, state=st, rng_=rr)
                if b is not None:
                    tickets.append(b)
        elif arm == 'model_anchor2_booster3':
            anc_df = dd[(dd['ask'] >= 0.85) & (dd['ask'] < 0.98) & (dd['model_p'].notna()) & ((dd['model_p'] - dd['ask']) >= 0.02)]
            anc = pool_rows(anc_df)
            mid = pool_rows(dd[(dd['ask'] >= 0.35) & (dd['ask'] < 0.65)])
            if len(anc) >= 2:
                for _ in range(per_date):
                    st = draw_state()
                    a, st = sample_legs(anc, 2, cap_per_game=1, allow_same_player=False, state=st, rng_=rr)
                    if a is None:
                        continue
                    b, st = sample_legs(mid, 3, cap_per_game=1, allow_same_player=False, state=st, rng_=rr)
                    if b is not None:
                        tickets.append(b)
        elif arm == 'inverse_pure_mid_k3':
            # opposite-side mirror of pure_mid_k3: flip each sampled leg to the opposite side
            # build using original legs then flip side/ask/hit using ticker lookup
            tk = dd.set_index(['ticker', 'side'])[['ask', 'hit', 'model_p']].to_dict('index')
            base_pool = pool_rows(dd[(dd['ask'] >= 0.35) & (dd['ask'] < 0.65) & dd['has_inv']])
            for _ in range(per_date):
                st = draw_state()
                a, st = sample_legs(base_pool, 3, cap_per_game=1, allow_same_player=False, state=st, rng_=rr)
                if a is None:
                    continue
                flipped = []
                st2 = draw_state()
                ok = True
                for leg in a:
                    oside = 'no' if leg['side'] == 'yes' else 'yes'
                    rec = dict(leg)
                    rec['side'] = oside
                    rec['ask'] = float(tk[(leg['ticker'], oside)]['ask'])
                    rec['hit'] = int(tk[(leg['ticker'], oside)]['hit'])
                    mp = tk[(leg['ticker'], oside)]['model_p']
                    rec['model_p'] = mp if (mp is not None and not (isinstance(mp, float) and math.isnan(mp))) else np.nan
                    if not can_add(rec, st2, 1, False):
                        ok = False
                        break
                    add_leg(rec, st2)
                if ok:
                    tickets.append(st2['legs'])
        elif arm == 'corr_cross_game_k3':
            pool = pool_rows(dd[(dd['ask'] >= 0.35) & (dd['ask'] < 0.65)])
            for _ in range(per_date):
                legs, st = sample_legs(pool, 3, cap_per_game=1, allow_same_player=False, rng_=rr)
                if legs is not None:
                    tickets.append(legs)
        elif arm == 'corr_cap2_k3':
            pool = pool_rows(dd[(dd['ask'] >= 0.35) & (dd['ask'] < 0.65)])
            for _ in range(per_date):
                legs, st = sample_legs(pool, 3, cap_per_game=2, allow_same_player=False, rng_=rr)
                if legs is not None:
                    tickets.append(legs)
        elif arm == 'corr_cap3_k3':
            pool = pool_rows(dd[(dd['ask'] >= 0.35) & (dd['ask'] < 0.65)])
            for _ in range(per_date):
                legs, st = sample_legs(pool, 3, cap_per_game=3, allow_same_player=False, rng_=rr)
                if legs is not None:
                    tickets.append(legs)
        elif arm == 'corr_samegame_pair_k3':
            pool = pool_rows(dd[(dd['ask'] >= 0.35) & (dd['ask'] < 0.65)])
            for _ in range(per_date):
                legs = sample_pair_same_game(pool, 3, rr)
                if legs is not None:
                    tickets.append(legs)
        elif arm == 'corr_sameplayer_pair_k3':
            pool = pool_rows(dd[(dd['ask'] >= 0.35) & (dd['ask'] < 0.65)])
            for _ in range(per_date):
                legs = sample_pair_same_player(pool, 3, rr)
                if legs is not None:
                    tickets.append(legs)
        else:
            raise ValueError(arm)
    return tickets


# ----------------------------------------------------------------------------
# S1: Anchor/booster tier mix + pure-mid baseline + near-miss k neighbors + inverse mirror
# ----------------------------------------------------------------------------
results = {'meta': {}, 'S1': {}, 'S2': {}, 'S3_F3': {}, 'S3_HIST': {}, 'cells': []}

S1_ARMS = ['pure_mid_k3', 'anchor2_booster3', 'model_anchor2_booster3',
           'anchor1_booster2_k3', 'anchor2_booster4_k6', 'inverse_pure_mid_k3']
S2_ARMS = ['corr_cross_game_k3', 'corr_cap2_k3', 'corr_cap3_k3',
           'corr_samegame_pair_k3', 'corr_sameplayer_pair_k3']

# Model/price band mean selection on TRAIN (all-sports universe)
tr = universes['all_sports']
tr = tr[tr['split'] == 'train']
mid_mean = float(tr[(tr.ask >= 0.35) & (tr.ask < 0.65)]['ask'].mean())
anc_mean = float(tr[(tr.ask >= 0.85) & (tr.ask < 0.98)]['ask'].mean())
best_mid_k = min(range(2, 6), key=lambda k: abs(math.log(mid_mean ** k / 0.10)))
ab_grid = [(a, b) for a in (1, 2) for b in (1, 2, 3, 4)]
best_ab = min(ab_grid, key=lambda ab: abs(math.log((anc_mean ** ab[0]) * (mid_mean ** ab[1]) / 0.10)))
results['meta'].update({
    'train_mid_band_mean_ask': mid_mean, 'train_anchor_band_mean_ask': anc_mean,
    'train_selected_mid_k': best_mid_k, 'train_selected_anchor_booster_ab': list(best_ab),
    'train_selected_A_mid_k3': mid_mean ** 3,
    'train_selected_A_anchor2_booster3': (anc_mean ** 2) * (mid_mean ** 3),
})

# collect per-arm per-split results
arm_dfs = {}
for uname, udf in universes.items():
    for split in ('train', 'test'):
        sdf = udf[udf['split'] == split]
        for ai, arm in enumerate(S1_ARMS + S2_ARMS):
            tickets = make_tickets(sdf, arm, per_date=T_PER_DATE, seed_offset=ai * 10 + (0 if split == 'train' else 1))
            category = 'S1' if arm in S1_ARMS else 'S2'
            if len(tickets) == 0:
                results[category].setdefault(uname, {}).setdefault(split, {})[arm] = {'n_tickets': 0}
                continue
            out, df = eval_tickets(tickets, arm, split, category)
            if uname == 'all_sports':
                arm_dfs[(arm, split)] = df
            results[category].setdefault(uname, {}).setdefault(split, {})[arm] = out
            results['cells'].append({'strategy': category, 'arm': arm, 'universe': uname,
                                     'split': split, 'n_tickets': out['n_tickets'],
                                     'roi': out['roi'], 'hit_rate': out['hit_rate']})

# Paired contrasts vs baseline on test (all_sports) by slate_date
def paired_contrast(df_a, df_b, col):
    da = df_a.groupby('slate_date')[col].mean()
    db = df_b.groupby('slate_date')[col].mean()
    j = da.index.intersection(db.index)
    if len(j) < 2:
        return None
    diff = (da.loc[j] - db.loc[j]).to_numpy()
    rr = np.random.default_rng(SEED + 77)
    vals = []
    for _ in range(B_BOOT):
        pick = rr.integers(0, len(diff), len(diff))
        vals.append(diff[pick].mean())
    return {'n_dates': int(len(j)), 'mean_diff_roi': float(diff.mean()),
            'ci_roi': [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]}

results['S1']['contrasts_test_all_sports'] = {}
base_test = arm_dfs.get(('pure_mid_k3', 'test'))
if base_test is not None:
    for arm in ['anchor2_booster3', 'model_anchor2_booster3', 'anchor1_booster2_k3',
                'anchor2_booster4_k6', 'inverse_pure_mid_k3']:
        a = arm_dfs.get((arm, 'test'))
        if a is not None:
            c = paired_contrast(a, base_test, 'roi')
            if c:
                results['S1']['contrasts_test_all_sports'][f'{arm}_minus_pure_mid_k3'] = c
                c2 = paired_contrast(a, base_test, 'hit_minus_A')
                if c2:
                    results['S1']['contrasts_test_all_sports'][f'{arm}_minus_pure_mid_k3_cal'] = {
                        'mean_diff_cal_pp': c2['mean_diff_roi'] * 100,
                        'ci_pp': [x * 100 for x in c2['ci_roi']],
                        'n_dates': c2['n_dates']}

results['S2']['contrasts_test_all_sports'] = {}
for arm in ['corr_cap2_k3', 'corr_cap3_k3', 'corr_samegame_pair_k3', 'corr_sameplayer_pair_k3']:
    a = arm_dfs.get((arm, 'test'))
    if base_test is not None and a is not None:
        c = paired_contrast(a, base_test, 'roi')
        if c:
            results['S2']['contrasts_test_all_sports'][f'{arm}_minus_cross_game_k3'] = c
            c2 = paired_contrast(a, base_test, 'hit_minus_A')
            if c2:
                results['S2']['contrasts_test_all_sports'][f'{arm}_minus_cross_game_k3_cal'] = {
                    'mean_diff_cal_pp': c2['mean_diff_roi'] * 100,
                    'ci_pp': [x * 100 for x in c2['ci_roi']],
                    'n_dates': c2['n_dates']}

# Pairwise co-hit phi on test legs (same-game vs cross-game) for same slate
test_legs = p[p['split'] == 'test'].copy()
# build pairs within test legs per date for NBA (same game vs different game)
phi_rows = []
for d, g in test_legs.groupby('slate_date'):
    # sample pairs to bound compute: all pairs within date may be large; use per-player/sample
    n = len(g)
    if n < 2:
        continue
    # restrict to NBA prop/total/spread legs for phi; sample 1500 random pairs
    gg = g.reset_index(drop=True)
    for _ in range(1500):
        i, j = np.random.default_rng(SEED + len(phi_rows)).integers(0, n, 2)
        if i == j:
            continue
        a = gg.iloc[i]; b = gg.iloc[j]
        if a['ticker'] == b['ticker']:
            continue
        same_game = int(a['game_key'] == b['game_key'])
        p1 = max(min(a['ask'], 0.99), 0.01); p2 = max(min(b['ask'], 0.99), 0.01)
        h1 = a['hit']; h2 = b['hit']
        # residual covariance contribution
        phi_rows.append((same_game, (h1 - p1) * (h2 - p2), math.sqrt(p1 * (1 - p1) * p2 * (1 - p2))))
if phi_rows:
    phidf = pd.DataFrame(phi_rows, columns=['same_game', 'num', 'den'])
    phig = phidf.groupby('same_game').sum()
    results['S2']['pair_phi_test'] = {
        'same_game': {'n_pairs': int(phidf[phidf.same_game == 1].shape[0]),
                      'phi': float(phig.loc[1, 'num'] / phig.loc[1, 'den']) if 1 in phig.index and phig.loc[1, 'den'] > 0 else None},
        'cross_game': {'n_pairs': int(phidf[phidf.same_game == 0].shape[0]),
                       'phi': float(phig.loc[0, 'num'] / phig.loc[0, 'den']) if 0 in phig.index and phig.loc[0, 'den'] > 0 else None},
    }

# ----------------------------------------------------------------------------
# S3: near-miss line filter (F3)
# ----------------------------------------------------------------------------
prop = p[p['is_prop'] & p['nm_has_q']].copy()
prop['nm_q'] = prop['nm_q'].astype(float)
train_q = prop[prop.split == 'train']['nm_q']
thr_q = float(train_q.median()) if len(train_q) else None
results['S3_F3']['meta'] = {
    'prop_legs_total': int(p['is_prop'].sum()),
    'prop_legs_with_adjacent_rung': int(len(prop)),
    'train_q_n': int(len(train_q)),
    'train_q_median_threshold': thr_q,
    'train_q_quantiles': {str(k): float(train_q.quantile(k)) for k in (0.1, 0.25, 0.5, 0.75, 0.9)} if len(train_q) else {},
    'q_by_split': {s: {'n': int((prop.split == s).sum()), 'median_q': float(prop[prop.split == s].nm_q.median()) if (prop.split == s).any() else None}
                   for s in ('train', 'test')},
}

# leg-level: low_q vs high_q on test (q <= thr vs > thr), all prop legs with q
def leg_metrics(d):
    if len(d) == 0:
        return {'n': 0}
    d = d.copy()
    d['_fee'] = fee_exact(d['ask'].to_numpy())
    d['_roi'] = (d['hit'].to_numpy() - d['ask'].to_numpy() - d['_fee']) / d['ask'].to_numpy()
    fee = fee_exact(d['ask'].to_numpy())
    roi = (d['hit'].to_numpy() - d['ask'].to_numpy() - fee) / d['ask'].to_numpy()
    # date cluster CI
    tmp = pd.DataFrame({'slate_date': d['slate_date'].to_numpy(), 'roi': roi,
                        'hit_minus_ask': d['hit'].to_numpy() - d['ask'].to_numpy()})
    inv_roi = None
    if 'inv_ask' in d.columns and d['inv_ask'].notna().any():
        ia = d['inv_ask'].to_numpy(dtype=float)
        ih = (1 - d['hit'].to_numpy(dtype=float))
        mask = ~np.isnan(ia)
        if mask.any():
            inv_roi = float(((ih[mask] - ia[mask] - fee_exact(ia[mask])) / ia[mask]).mean())
    m = d.groupby('slate_date')['_roi'].mean()
    t_val = None; p_val = None
    if len(m) >= 3 and m.std(ddof=1) > 0:
        t_val = float(m.mean() / (m.std(ddof=1) / math.sqrt(len(m))))
        p_val = float(2 * sps.t.sf(abs(t_val), len(m) - 1))
    return {
        'n': int(len(d)), 'n_dates': int(d['slate_date'].nunique()),
        'hit': float(d['hit'].mean()), 'ask': float(d['ask'].mean()),
        'hit_minus_ask_pp': float((d['hit'].mean() - d['ask'].mean()) * 100),
        'roi': float(roi.mean()),
        'roi_ci': [float(x) for x in boot_ci_date(tmp, 'roi', None, rng=np.random.default_rng(SEED + 9))],
        'hit_minus_ask_ci_pp': [float(x) * 100 for x in boot_ci_date(tmp, 'hit_minus_ask', None, rng=np.random.default_rng(SEED + 10))],
        'inverse_side_roi': inv_roi,
        't_date': t_val, 'p_date': p_val,
    }

for split in ('train', 'test'):
    psp = prop[prop.split == split]
    lo = psp[psp['nm_q'] <= thr_q] if thr_q is not None else psp.iloc[0:0]
    hi = psp[psp['nm_q'] > thr_q] if thr_q is not None else psp.iloc[0:0]
    results['S3_F3'].setdefault('leg_level', {})[split] = {
        'all_prop': leg_metrics(psp),
        'low_q': leg_metrics(lo),
        'high_q': leg_metrics(hi),
    }
    # inverse side mirror (flip side of every prop leg in split with an opposite-side row)
    inv = psp[psp['has_inv']].copy()
    inv['ask'] = inv['inv_ask']
    inv['hit'] = inv['inv_hit']
    results['S3_F3']['leg_level'][split]['inverse_side_all_prop'] = leg_metrics(inv)

# ticket-level near-miss filter: pure-mid k3 tickets built from low_q / all / high_q legs on test/train
def tickets_by_q(sdf, q_mode, per_date=T_PER_DATE, seed_off=0):
    tickets = []
    rr = np.random.default_rng(SEED + 5000 + seed_off)
    dates = sorted(sdf['slate_date'].unique().tolist())
    for d in dates:
        dd = sdf[sdf['slate_date'] == d]
        dd = dd[dd['is_prop'] & dd['nm_has_q']]
        dd = dd[(dd['ask'] >= 0.35) & (dd['ask'] < 0.65)]
        if thr_q is not None:
            if q_mode == 'low_q':
                dd = dd[dd['nm_q'] <= thr_q]
            elif q_mode == 'high_q':
                dd = dd[dd['nm_q'] > thr_q]
        pool = pool_rows(dd)
        if len(pool) < 3:
            continue
        for _ in range(per_date):
            legs, st = sample_legs(pool, 3, cap_per_game=1, allow_same_player=False, rng_=rr)
            if legs is not None:
                tickets.append(legs)
    return tickets

for split in ('train', 'test'):
    sdf = prop[prop.split == split]
    results['S3_F3'].setdefault('ticket_level', {})[split] = {}
    for mode in ('all_prop', 'low_q', 'high_q'):
        tk = tickets_by_q(sdf, mode, seed_off=0 if split == 'train' else 7)
        if not tk:
            results['S3_F3']['ticket_level'][split][mode] = {'n_tickets': 0}
            continue
        out, df = eval_tickets(tk, f'nm_{mode}', split, 'S3')
        results['S3_F3']['ticket_level'][split][mode] = out
        results['cells'].append({'strategy': 'S3', 'arm': f'nm_{mode}', 'universe': 'all_sports',
                                 'split': split, 'n_tickets': out['n_tickets'],
                                 'roi': out['roi'], 'hit_rate': out['hit_rate']})

# ----------------------------------------------------------------------------
# S3 historical: near-miss boundary-mass proxy on real-vig consensus_main (NBA)
# ----------------------------------------------------------------------------
h = pd.read_parquet(HIST, columns=['season', 'date', 'gid', 'entity', 'market', 'side',
                                   'line', 'ask', 'hit', 'price_source', 'actual',
                                   'f_mean', 'f_sd', 'f_z'])
h = h[h['price_source'] == 'consensus_main'].copy()
h['date'] = h['date'].astype(str)
assert h['date'].max() <= CUTOFF
h = h[(h['f_sd'] > 0.2) & h['f_mean'].notna() & h['f_sd'].notna()].copy()
z = (h['line'].to_numpy(dtype=float) - h['f_mean'].to_numpy(dtype=float)) / h['f_sd'].to_numpy(dtype=float)
pdf = np.exp(-0.5 * z * z) / math.sqrt(2 * math.pi)
h['bm'] = 2.0 * pdf / h['f_sd'].to_numpy(dtype=float)
h['is_nearmiss_outcome'] = (h['actual'] - h['line']).abs().le(0.5).astype(int)
h['split'] = np.where(h['season'].isin(['2023-24', '2024-25']), 'train', 'test')
train_bm = h[h.split == 'train']['bm']
thr_bm = float(train_bm.median())
results['S3_HIST']['meta'] = {
    'rows': int(len(h)), 'seasons': h['season'].value_counts().to_dict(),
    'dates': int(h['date'].nunique()), 'games': int(h['gid'].nunique()),
    'train_n': int((h.split == 'train').sum()), 'test_n': int((h.split == 'test').sum()),
    'train_dates': int(h[h.split == 'train'].date.nunique()), 'test_dates': int(h[h.split == 'test'].date.nunique()),
    'train_bm_median_threshold': thr_bm,
    'nearmiss_outcome_share': float(h['is_nearmiss_outcome'].mean()),
    'bm_quartiles': {str(k): float(train_bm.quantile(k)) for k in (0.1, 0.25, 0.5, 0.75, 0.9)},
    'price_source': 'consensus_main only; translated_main_fair used=0',
}


def hist_leg_metrics(d):
    if len(d) == 0:
        return {'n': 0}
    fee = fee_exact(d['ask'].to_numpy())
    d = d.copy()
    d['roi'] = (d['hit'].to_numpy() - d['ask'].to_numpy() - fee) / d['ask'].to_numpy()
    d['hit_minus_ask'] = d['hit'].to_numpy() - d['ask'].to_numpy()
    return {
        'n': int(len(d)), 'n_dates': int(d['date'].nunique()), 'n_games': int(d['gid'].nunique()),
        'hit': float(d['hit'].mean()), 'ask': float(d['ask'].mean()),
        'hit_minus_ask_pp': float(d['hit_minus_ask'].mean() * 100),
        'hit_minus_ask_ci_pp': [float(x) * 100 for x in boot_ci_date(d.rename(columns={'date': 'slate_date'}), 'hit_minus_ask', None, rng=np.random.default_rng(SEED + 12))],
        'roi': float(d['roi'].mean()),
        'roi_ci': [float(x) for x in boot_ci_date(d.rename(columns={'date': 'slate_date'}), 'roi', None, rng=np.random.default_rng(SEED + 13))],
        'nearmiss_outcome_share': float(d['is_nearmiss_outcome'].mean()),
    }

results['S3_HIST']['leg_level'] = {}
for split in ('train', 'test'):
    hd = h[h.split == split]
    lo = hd[hd['bm'] <= thr_bm]
    hi = hd[hd['bm'] > thr_bm]
    results['S3_HIST']['leg_level'][split] = {
        'all': hist_leg_metrics(hd),
        'low_bm': hist_leg_metrics(lo),
        'high_bm': hist_leg_metrics(hi),
        'all_YES': hist_leg_metrics(hd[hd.side == 'YES']),
        'low_bm_YES': hist_leg_metrics(lo[lo.side == 'YES']),
        'high_bm_YES': hist_leg_metrics(hi[hi.side == 'YES']),
        'all_NO_inverse': hist_leg_metrics(hd[hd.side == 'NO']),
        'low_bm_NO_inverse': hist_leg_metrics(lo[lo.side == 'NO']),
        'high_bm_NO_inverse': hist_leg_metrics(hi[hi.side == 'NO']),
    }

# validate bm proxy: nearmiss outcome share by bm quintile on test
test_h = h[h.split == 'test'].copy()
test_h['bm_q'] = pd.qcut(test_h['bm'], 5, labels=False, duplicates='drop')
results['S3_HIST']['bm_validation_test'] = {
    str(int(k)): {'n': int(len(g)), 'nearmiss_outcome_share': float(g['is_nearmiss_outcome'].mean()),
                  'hit': float(g['hit'].mean()), 'ask': float(g['ask'].mean())}
    for k, g in test_h.groupby('bm_q')
}

# historical ticket-level near-miss filter: k=3 cross-game tickets (real-vig consensus_main)
def hist_tickets(hd, mode, per_date=120, seed_off=0):
    tickets = []
    rr = np.random.default_rng(SEED + 9000 + seed_off)
    dates = sorted(hd['date'].unique().tolist())
    for d in dates:
        dd = hd[hd['date'] == d]
        if mode == 'low_bm':
            dd = dd[dd['bm'] <= thr_bm]
        elif mode == 'high_bm':
            dd = dd[dd['bm'] > thr_bm]
        recs = []
        for r in dd.itertuples(index=False):
            recs.append({'ticker': f'{r.gid}|{r.entity}|{r.market}|{r.line}|{r.side}',
                         'game_key': str(r.gid), 'ladder_key': f'{r.gid}|{r.entity}|{r.market}',
                         'entity_key': str(r.entity), 'is_player': True, 'series': str(r.market),
                         'side': str(r.side).lower(), 'ask': float(r.ask), 'hit': int(r.hit),
                         'model_p': np.nan, 'sport': 'NBA', 'slate_date': d})
        if len(recs) < 3:
            continue
        for _ in range(per_date):
            legs, st = sample_legs(recs, 3, cap_per_game=1, allow_same_player=False, rng_=rr)
            if legs is not None:
                tickets.append(legs)
    return tickets

for split in ('train', 'test'):
    hd = h[h.split == split]
    results['S3_HIST'].setdefault('ticket_level', {})[split] = {}
    for mode in ('all', 'low_bm', 'high_bm'):
        tk = hist_tickets(hd, mode, seed_off=0 if split == 'train' else 3)
        if not tk:
            results['S3_HIST']['ticket_level'][split][mode] = {'n_tickets': 0}
            continue
        out, df = eval_tickets(tk, f'hist_nm_{mode}', split, 'S3_HIST')
        results['S3_HIST']['ticket_level'][split][mode] = out
        results['cells'].append({'strategy': 'S3_HIST', 'arm': f'nm_{mode}', 'universe': 'hist_consensus_main_nba',
                                 'split': split, 'n_tickets': out['n_tickets'],
                                 'roi': out['roi'], 'hit_rate': out['hit_rate']})

# ----------------------------------------------------------------------------
# Summary counts / multiplicity
# ----------------------------------------------------------------------------
results['meta']['f3_meta'] = f3_meta
results['meta']['n_cells_executed'] = len(results['cells'])
results['meta']['n_cells_test_oos'] = int(sum(1 for c in results['cells'] if c['split'] == 'test'))
results['meta']['prior_m_experiment_log_exp335'] = 6436
results['meta']['updated_m_after_slq089'] = 6436 + len(results['cells'])

# write compact JSON (drop by_date for small size? keep them; JSON is small)
with open(OUT_JSON, 'w') as f:
    json.dump(results, f, indent=1, default=str)

# print concise summary
print('== META ==')
print(json.dumps({k: v for k, v in results['meta'].items() if k != 'cells'}, indent=1, default=str)[:1500])

for cat in ('S1', 'S2'):
    print(f'\n== {cat} TEST (all_sports) ==')
    for arm, out in results[cat]['all_sports']['test'].items():
        if not out or out.get('n_tickets', 0) == 0:
            print(arm, 'EMPTY'); continue
        print(f"{arm}: n={out['n_tickets']} d={out['n_dates']} A={out['mean_A']:.3f} hit={out['hit_rate']:.3f} "
              f"cal={out['cal_gap_pp']:+.2f}pp roi={out['roi']*100:+.2f}% ci=[{out['roi_ci'][0]*100:+.1f},{out['roi_ci'][1]*100:+.1f}] "
              f"cut1.085={out['roi_mean_cut10854']*100:+.2f}% cut1.2={out['roi_mean_cut120']*100:+.2f}%")
    print(f'-- {cat} contrasts test (all_sports):')
    print(json.dumps(results[cat].get('contrasts_test_all_sports', {}), indent=1, default=str))

print('\n== S3 F3 leg level (test) ==')
print(json.dumps(results['S3_F3']['leg_level']['test'], indent=1, default=str)[:1800])
print('\n== S3 F3 ticket level (test) ==')
for mode, out in results['S3_F3']['ticket_level']['test'].items():
    if out and out.get('n_tickets', 0):
        print(f"{mode}: n={out['n_tickets']} d={out['n_dates']} A={out['mean_A']:.3f} hit={out['hit_rate']:.3f} cal={out['cal_gap_pp']:+.2f}pp roi={out['roi']*100:+.2f}% ci=[{out['roi_ci'][0]*100:+.1f},{out['roi_ci'][1]*100:+.1f}]")
print('\n== S3 HIST leg level (test) ==')
print(json.dumps(results['S3_HIST']['leg_level']['test'], indent=1, default=str)[:1800])
print('\n== S3 HIST ticket level (test) ==')
for mode, out in results['S3_HIST']['ticket_level']['test'].items():
    if out and out.get('n_tickets', 0):
        print(f"{mode}: n={out['n_tickets']} d={out['n_dates']} A={out['mean_A']:.3f} hit={out['hit_rate']:.3f} cal={out['cal_gap_pp']:+.2f}pp roi={out['roi']*100:+.2f}% ci=[{out['roi_ci'][0]*100:+.1f},{out['roi_ci'][1]*100:+.1f}]")
print('\ncells executed', len(results['cells']), 'test cells', results['meta']['n_cells_test_oos'], 'updated m', results['meta']['updated_m_after_slq089'])
