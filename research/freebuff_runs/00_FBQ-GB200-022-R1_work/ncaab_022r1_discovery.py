"""GB200-022-R1 NCAAB F_submarkets refill pass 1: discovery-only scan + frozen rule freeze.

HOLDOUT DISCIPLINE: this script never loads is_holdout==1 rows. It verifies that
all loaded rows are strictly before 2026-12-28. It writes frozen_rules.json
(with SHA-256) and the discovery ledger before any holdout scoring.
"""
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import pandas as pd

from ncaab_022r1_defs import (OUT, load_u1, load_u2, load_fs, build_variants,
                              u1_masks, u2_masks, fs_masks, U1_E_HOLD_KEY)

RNG = np.random.default_rng(20261230)
B = 2000
HOLDOUT_START = '2026-12-28'
PRIOR_022 = Path('/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-022_work')


def add_folds(df, n_folds):
    dates = sorted(df['date_s'].unique())
    counts = df.groupby('date_s').size().reindex(dates).fillna(0).values
    cum = np.cumsum(counts)
    total = cum[-1]
    targets = np.linspace(0, total, n_folds + 1)[1:-1]
    mids = cum - counts / 2.0
    fold_map = {d: min(int(np.searchsorted(targets, m, side='right')), n_folds - 1)
                for d, m in zip(dates, mids)}
    df['fold'] = df['date_s'].map(fold_map).astype(int)
    return df


def add_season_folds(df):
    seasons = sorted(df['season'].unique())
    smap = {s: i for i, s in enumerate(seasons)}
    df['fold'] = df['season'].map(smap).astype(int)
    return df


def wilson(hits, n, z=1.96):
    if n <= 0:
        return (np.nan, np.nan)
    p = hits / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def make_boot(df, cluster_col):
    clusters = df[cluster_col].unique()
    cidx = {c: i for i, c in enumerate(clusters)}
    G = len(clusters)
    row_cluster = df[cluster_col].map(cidx).values
    counts = RNG.multinomial(G, np.full(G, 1.0 / G), size=B).astype(np.int16)
    return dict(clusters=clusters, cidx=cidx, row_cluster=row_cluster, counts=counts, G=G)


def boot_edges(rows, df, boot, price_col):
    if len(rows) == 0:
        return None
    G = boot['G']
    counts = boot['counts']
    rc = boot['row_cluster'][rows]
    n_c = np.bincount(rc, minlength=G).astype(float)
    h_c = np.bincount(rc, weights=df['hit'].values[rows].astype(float), minlength=G)
    p_c = np.bincount(rc, weights=df[price_col].values[rows].astype(float), minlength=G)
    nb = counts @ n_c
    with np.errstate(divide='ignore', invalid='ignore'):
        eb = (counts @ h_c) / nb - (counts @ p_c) / nb
    return eb[np.isfinite(eb)]


def p_two(eb):
    if eb is None or len(eb) == 0:
        return np.nan
    p_neg = ((eb <= 0).sum() + 1) / (len(eb) + 1)
    p_pos = ((eb >= 0).sum() + 1) / (len(eb) + 1)
    return min(1.0, 2.0 * min(p_neg, p_pos))


def bh_q(p):
    p = np.asarray(p, dtype=float)
    p = np.where(np.isfinite(p), p, 1.0)
    m = len(p)
    order = np.argsort(p)
    ranked = p[order]
    q = ranked * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.minimum(q, 1.0)
    out = np.empty(m)
    out[order] = q
    return out


def edge_fold_stable(vals, folds, min_n, mode):
    """vals: per-row edge (hit - price). folds: int array. Returns (stable, detail)."""
    uniq = sorted(set(folds.tolist()))
    fs = []
    for f in uniq:
        m = folds == f
        n = int(m.sum())
        if n < min_n:
            continue
        e = float(vals[m].mean())
        fs.append((f, n, e))
    if mode == 'u1':
        pos = sum(1 for _, _, e in fs if e > 0)
        neg = sum(1 for _, _, e in fs if e < 0)
        valid = len(fs)
        stable = valid >= 2 and ((pos >= 3 and pos >= max(3, valid - 1)) or
                                 (neg >= 3 and neg >= max(3, valid - 1)))
        return stable, f"{pos} pos / {neg} neg of {valid} valid folds"
    elif mode == 'u2':
        pos = sum(1 for _, _, e in fs if e > 0)
        neg = sum(1 for _, _, e in fs if e < 0)
        valid = len(fs)
        stable = valid >= 2 and (pos == valid or neg == valid)
        return stable, f"{pos} pos / {neg} neg of {valid} valid folds"
    else:  # fs: both seasons same sign
        pos = sum(1 for _, _, e in fs if e > 0)
        neg = sum(1 for _, _, e in fs if e < 0)
        valid = len(fs)
        stable = valid >= 2 and (pos == valid or neg == valid)
        return stable, f"{pos} pos / {neg} neg of {valid} valid seasons"


def phase_split_stable(dates, vals, min_n=10):
    """Split selected phase rows into 2 row-balanced chronological halves."""
    d = pd.DataFrame({'date': dates, 'e': vals})
    cnt = d.groupby('date').size().sort_index()
    if len(cnt) == 0:
        return False, 'no dates'
    cum = np.cumsum(cnt.values)
    total = cum[-1]
    mid = total / 2.0
    # first date index where cumulative count crosses half
    k = int(np.searchsorted(cum, mid, side='left'))
    dvals = cnt.index.values
    first_dates = set(dvals[:k + 1])
    h1 = d['date'].isin(first_dates).values
    h2 = ~h1
    res = []
    for m in (h1, h2):
        if m.sum() < min_n:
            res.append(None)
        else:
            res.append(float(d['e'].values[m].mean()))
    if any(x is None for x in res):
        return False, f'halves n={int(h1.sum())}/{int(h2.sum())} (one <{min_n})'
    stable = (res[0] > 0 and res[1] > 0) or (res[0] < 0 and res[1] < 0)
    return stable, f"halves edges {res[0]*100:+.2f}pp / {res[1]*100:+.2f}pp"


def cluster_diff_boot(df, mask1, mask2, price_col, boot):
    """Two-group mean edge difference with cluster bootstrap (same clusters)."""
    G = boot['G']
    counts = boot['counts']
    rc = boot['row_cluster']
    vals = df['hit'].values.astype(float) - df[price_col].values.astype(float)

    def sums(mask):
        rows = np.where(mask)[0]
        if len(rows) == 0:
            return np.zeros(G), np.zeros(G)
        c = rc[rows]
        n = np.bincount(c, minlength=G).astype(float)
        s = np.bincount(c, weights=vals[rows], minlength=G)
        return n, s

    n1, s1 = sums(mask1)
    n2, s2 = sums(mask2)
    obs = (s1.sum() / max(n1.sum(), 1)) - (s2.sum() / max(n2.sum(), 1))
    nb1 = counts @ n1
    nb2 = counts @ n2
    with np.errstate(divide='ignore', invalid='ignore'):
        d = (counts @ s1) / nb1 - (counts @ s2) / nb2
    d = d[np.isfinite(d)]
    return obs, p_two(d), int(n1.sum()), int(n2.sum())


def matched_diff_boot(df, mask_a, mask_b, price_col, date_col='date_s', cluster_col='cluster_game'):
    """Matched within-game difference: mean(mean_a - mean_b) across games with both."""
    vals = df['hit'].values.astype(float) - df[price_col].values.astype(float)
    d = pd.DataFrame({'game': df[cluster_col].values, 'date': df[date_col].values,
                      'a': np.where(mask_a, vals, np.nan), 'b': np.where(mask_b, vals, np.nan)})
    ga = d.groupby('game').agg(a=('a', 'mean'), b=('b', 'mean'), date=('date', 'first'))
    ga = ga.dropna(subset=['a', 'b'])
    if len(ga) == 0:
        return dict(n_games=0, diff=np.nan, p_game=np.nan, p_date=np.nan, p_cons=np.nan)
    diff = (ga['a'] - ga['b']).values
    Gm = len(diff)
    idx = RNG.integers(0, Gm, size=(B, Gm))
    bs = diff[idx].mean(axis=1)
    p_game = min(1.0, 2 * min(((bs <= 0).sum() + 1) / (B + 1), ((bs >= 0).sum() + 1) / (B + 1)))
    # date-cluster bootstrap over per-game diffs
    gd = ga.assign(diff=diff).groupby('date')['diff'].mean()
    dv = gd.values
    Gd = len(dv)
    if Gd >= 2:
        idx2 = RNG.integers(0, Gd, size=(B, Gd))
        bsd = dv[idx2].mean(axis=1)
        p_date = min(1.0, 2 * min(((bsd <= 0).sum() + 1) / (B + 1), ((bsd >= 0).sum() + 1) / (B + 1)))
    else:
        p_date = np.nan
    return dict(n_games=Gm, diff=float(diff.mean()), p_game=float(p_game),
                p_date=float(p_date) if np.isfinite(p_date) else np.nan,
                p_cons=float(max(p_game, p_date)) if np.isfinite(p_date) else float(p_game))


# ---------------- load discovery-only universes ----------------
u1 = add_folds(load_u1(), 4)
full = pd.read_parquet('/workspace/master-betting/research/gb200_zero_miss/inputs/real_distinct_legs.parquet')
u2 = add_folds(load_u2(holdout=False, full=full), 3)
fs = add_season_folds(load_fs())

# holdout firewall assertions
assert u1['date_s'].max() < HOLDOUT_START
assert fs['date_s'].max() < HOLDOUT_START
assert u2['date_s'].max() < HOLDOUT_START
assert (u2['is_holdout'] == 0).all()

# masks
M1 = u1_masks(u1)
M2 = u2_masks(u2)
MFS = fs_masks(fs)
frames = {'U1': u1, 'U2': u2, 'FS': fs}
masks_all = {'U1': M1, 'U2': M2, 'FS': MFS}
boots = {
    'U1': {'game': make_boot(u1, 'cluster_game'), 'date': make_boot(u1, 'cluster_date')},
    'U2': {'game': make_boot(u2, 'cluster_game'), 'date': make_boot(u2, 'cluster_date')},
    'FS': {'game': make_boot(fs, 'cluster_game'), 'date': make_boot(fs, 'cluster_date')},
}
fold_mode = {'U1': 'u1', 'U2': 'u2', 'FS': 'fs'}
min_fold_n = {'U1': 15, 'U2': 10, 'FS': 10}

variants = build_variants()
ledger = []
for v in variants:
    uni = v['universe']
    df = frames[uni]
    mask = masks_all[uni][v['mask_key']]
    rows = np.where(mask)[0]
    n = int(len(rows))
    metric = v['metric']
    price_col = metric  # U1: ask/mid ; U2: ask ; FS: ask/fair
    if n == 0:
        rec = dict(v, disc_n=0, disc_hits=0, disc_hit=np.nan, disc_price=np.nan, disc_edge=np.nan)
        ledger.append(rec)
        continue
    d = df.iloc[rows]
    hits = int(d['hit'].sum())
    hit = hits / n
    price = float(d[price_col].mean())
    edge = hit - price
    e_vals = d['hit'].values.astype(float) - d[price_col].values.astype(float)
    # fold stability
    if v.get('phase_split') and uni == 'U1':
        fstable, fdetail = phase_split_stable(d['date_s'].values, e_vals, min_n=10)
    else:
        fstable, fdetail = edge_fold_stable(e_vals, d['fold'].values, min_fold_n[uni], fold_mode[uni])
    # bootstrap p
    eb_g = boot_edges(rows, df, boots[uni]['game'], price_col)
    eb_d = boot_edges(rows, df, boots[uni]['date'], price_col)
    p_g, p_d = p_two(eb_g), p_two(eb_d)
    p_cons = np.nanmax([p_g, p_d]) if (np.isfinite(p_g) or np.isfinite(p_d)) else np.nan
    wlo, whi = wilson(hits, n)
    rec = dict(v)
    rec.update(dict(
        disc_n=n, disc_hits=hits, disc_hit=hit, disc_price=price, disc_edge=edge,
        disc_wilson_lo=wlo, disc_wilson_hi=whi,
        disc_ask_mean=float(d['ask'].mean()) if 'ask' in d else np.nan,
        disc_mid_mean=float(d['mid'].mean()) if 'mid' in d else np.nan,
        disc_fair_mean=float(d['fair'].mean()) if 'fair' in d else np.nan,
        disc_e_ask=float(d['hit'].mean() - d['ask'].mean()) if 'ask' in d else np.nan,
        disc_e_mid=float(d['hit'].mean() - d['mid'].mean()) if 'mid' in d else np.nan,
        disc_e_fair=float(d['hit'].mean() - d['fair'].mean()) if 'fair' in d else np.nan,
        disc_ask_markup=float(d['ask'].mean() - d['mid'].mean()) if 'mid' in d else np.nan,
        fold_stable=bool(fstable), fold_detail=fdetail,
        p_game=p_g, p_date=p_d, p_cons=p_cons,
        disc_dates=int(d['date_s'].nunique()),
        disc_games=int(d['cluster_game'].nunique()),
    ))
    ledger.append(rec)

filters_df = pd.DataFrame(ledger)
filters_df['type'] = 'filter'
# BH q on filters
filters_df['bh_q'] = bh_q(filters_df['p_cons'].values)
m_filters = len(filters_df)
filters_df['bonf_05'] = filters_df['p_cons'] <= 0.05 / m_filters
filters_df['bonf_10'] = filters_df['p_cons'] <= 0.10 / m_filters
filters_df['disc_qualified'] = (
    (filters_df['disc_n'] >= 20) & (filters_df['bh_q'] <= 0.10) & (filters_df['fold_stable']))

# ---------------- contrasts (planned, new) ----------------
contrasts = []
# CA1/CA2: wide>=6c minus tight<=2c on U1 (mid and ask)
wide = M1['A03_wide_ge6']
tight = M1['A01_tight_le2']
for cid, metric_col, rule in [
    ('CA1', 'mid', 'Wide>=6c minus Tight<=2c edge vs MID (U1)'),
    ('CA2', 'ask', 'Wide>=6c minus Tight<=2c edge vs ASK (U1)'),
]:
    bw = boots['U1']
    obs_g, p_g, n1, n2 = cluster_diff_boot(u1, wide, tight, metric_col, bw['game'])
    obs_d, p_d, _, _ = cluster_diff_boot(u1, wide, tight, metric_col, bw['date'])
    p_cons = max(p_g, p_d) if (np.isfinite(p_g) and np.isfinite(p_d)) else np.nan
    contrasts.append(dict(variant_id=cid, type='contrast', family='contrast',
                          universe='U1', rule=rule, novelty='NEW: wide-minus-tight quoted edge on bid-ask MID (and ask); red-team of prior wide-quote ask finding.',
                          metric=metric_col, disc_n=n1 + n2, disc_hits=np.nan, disc_hit=np.nan,
                          disc_price=np.nan, disc_edge=obs_g,
                          disc_e_ask=obs_g if metric_col == 'ask' else np.nan,
                          disc_e_mid=obs_g if metric_col == 'mid' else np.nan,
                          fold_stable=np.nan, fold_detail=f'wide n={n1}, tight n={n2}',
                          p_game=p_g, p_date=p_d, p_cons=p_cons,
                          disc_dates=int(u1['date_s'].nunique()),
                          disc_games=int(u1['cluster_game'].nunique()),
                          hold_key=None, hold_note='no holdout bid/ask (not scorable)'))

# CB1: matched within-game Spread minus Total (U1)
sp_m = M1['A03_wide_ge6'] & False  # placeholder no-op
spread_mask = (u1['fam'] == 'Spread').values
total_mask = (u1['fam'] == 'Total').values
for cid, metric_col in [('CB1', 'ask'), ('CB1m', 'mid')]:
    r = matched_diff_boot(u1, spread_mask, total_mask, metric_col)
    contrasts.append(dict(variant_id=cid, type='contrast', family='contrast', universe='U1',
                          rule=f'Matched within-game Spread minus Total edge vs {metric_col.upper()} (U1)',
                          novelty='NEW: matched within-game contrast (prior contrast C12 was pooled across games); red-team that spread is distinctly worse than total.',
                          metric=metric_col, disc_n=r['n_games'], disc_hits=np.nan, disc_hit=np.nan,
                          disc_price=np.nan, disc_edge=r['diff'],
                          disc_e_ask=r['diff'] if metric_col == 'ask' else np.nan,
                          disc_e_mid=r['diff'] if metric_col == 'mid' else np.nan,
                          fold_stable=np.nan, fold_detail=f"matched games={r['n_games']}",
                          p_game=r['p_game'], p_date=r['p_date'], p_cons=r['p_cons'],
                          disc_dates=int(u1['date_s'].nunique()),
                          disc_games=r['n_games'],
                          hold_key=None, hold_note='not a filter; holdout contrast scored separately'))

# CB2: matched within-game Spread side NO minus YES (U1)
no_mask = spread_mask & (u1['side_l'] == 'no').values
yes_mask = spread_mask & (u1['side_l'] == 'yes').values
for cid, metric_col in [('CB2', 'ask'), ('CB2m', 'mid')]:
    r = matched_diff_boot(u1, no_mask, yes_mask, metric_col)
    contrasts.append(dict(variant_id=cid, type='contrast', family='contrast', universe='U1',
                          rule=f'Matched within-game Spread side NO minus YES edge vs {metric_col.upper()} (U1)',
                          novelty='NEW: matched within-game side-NO vs side-YES contrast; red-team of prior U1-07 Spread side NO AVOID.',
                          metric=metric_col, disc_n=r['n_games'], disc_hits=np.nan, disc_hit=np.nan,
                          disc_price=np.nan, disc_edge=r['diff'],
                          disc_e_ask=r['diff'] if metric_col == 'ask' else np.nan,
                          disc_e_mid=r['diff'] if metric_col == 'mid' else np.nan,
                          fold_stable=np.nan, fold_detail=f"matched games={r['n_games']}",
                          p_game=r['p_game'], p_date=r['p_date'], p_cons=r['p_cons'],
                          disc_dates=int(u1['date_s'].nunique()),
                          disc_games=r['n_games'],
                          hold_key=None, hold_note='not a filter; holdout contrast scored separately'))

# CB3: matched within-game Spread(any) minus Total (U2 discovery)
u2_sp = M2['G08_spread_ge2lines'] | M2['G09_spread_1line']  # all spread_any rows
u2_tot = M2['G10_total_ge2lines'] | M2['G11_total_1line']   # all total rows
r = matched_diff_boot(u2, u2_sp, u2_tot, 'ask')
contrasts.append(dict(variant_id='CB3', type='contrast', family='contrast', universe='U2',
                      rule='Matched within-game Spread(any) minus Total edge vs ASK (U2 discovery)',
                      novelty='NEW: U2 matched within-game spread-total contrast; reflects real ticket legs.',
                      metric='ask', disc_n=r['n_games'], disc_hits=np.nan, disc_hit=np.nan,
                      disc_price=np.nan, disc_edge=r['diff'], disc_e_ask=r['diff'], disc_e_mid=np.nan,
                      fold_stable=np.nan, fold_detail=f"matched games={r['n_games']}",
                      p_game=r['p_game'], p_date=r['p_date'], p_cons=r['p_cons'],
                      disc_dates=int(u2['date_s'].nunique()), disc_games=r['n_games'],
                      hold_key=None, hold_note='holdout contrast scored separately'))

contr_df = pd.DataFrame(contrasts)

# global BH across filters + contrasts
all_rows = pd.concat([filters_df, contr_df], ignore_index=True, sort=False)
all_rows['bh_q_global'] = bh_q(all_rows['p_cons'].values)
filters_df['bh_q_global'] = all_rows.loc[:m_filters - 1, 'bh_q_global'].values
contr_df['bh_q_global'] = all_rows.loc[m_filters:, 'bh_q_global'].values

# ---------------- prior CONFIRMED rules red-team (mid decomposition) ----------------
prior_red = []
prior_sum = json.load(open(PRIOR_022 / 'gb200_022_final_summary.json'))
hold_map = {x['variant_id']: x for x in prior_sum.get('frozen_candidates_holdout_results', [])}
prior_rules = [
    ('U1-02', 'Spread (incl. alt spreads)', (u1['fam'] == 'Spread').values),
    ('U1-07', 'Spread side NO', spread_mask & (u1['side_l'] == 'no').values),
    ('U1-14', 'Ask 0.94-0.95', ((u1['ask'] >= 0.94) & (u1['ask'] <= 0.9501)).values),
    ('U1-25', 'Spread line <=7', spread_mask & (u1['line'] <= 7).values),
    ('U1-28', 'Spread line >=22', spread_mask & (u1['line'] >= 22).values),
    ('U1-29', 'Spread line >=15', spread_mask & (u1['line'] >= 15).values),
    ('U1-30', 'Spread line >=30', spread_mask & (u1['line'] >= 30).values),
    ('U1-35', 'Spread wide>=15 & side NO', spread_mask & (u1['line'] >= 15).values & (u1['side_l'] == 'no').values),
    ('diag_U1-06', 'Spread side YES (diagnostic)', spread_mask & (u1['side_l'] == 'yes').values),
    ('diag_ALL', 'All NCAAB 85-95 quotes (baseline)', np.ones(len(u1), dtype=bool)),
]
for pid, rule, mask in prior_rules:
    d = u1[mask]
    n = int(len(d))
    if n == 0:
        continue
    hits = int(d['hit'].sum())
    hit = hits / n
    e_ask = float((d['hit'] - d['ask']).mean())
    e_mid = float((d['hit'] - d['mid']).mean())
    rows = np.where(mask)[0]
    p_g = p_two(boot_edges(rows, u1, boots['U1']['game'], 'mid'))
    p_d = p_two(boot_edges(rows, u1, boots['U1']['date'], 'mid'))
    p_cons = np.nanmax([p_g, p_d])
    rec = dict(variant_id=pid, rule=rule, n=n, hits=hits, hit=hit,
               ask=float(d['ask'].mean()), mid=float(d['mid'].mean()),
               e_ask=e_ask, e_mid=e_mid,
               p_game_mid=p_g, p_date_mid=p_d, p_cons_mid=p_cons)
    hm = hold_map.get(pid)
    if hm:
        rec.update(prior_holdout_n=hm.get('holdout_n'), prior_holdout_edge=hm.get('holdout_edge'),
                   prior_verdict=hm.get('verdict'))
    prior_red.append(rec)
prior_red_df = pd.DataFrame(prior_red)

# ---------------- freeze + write ----------------
frozen = dict(
    lane='GB200-022-R1', run='F_submarkets_NCAAB_refill1', created_utc='2026-12-30',
    variant_count_filters=len(variants), contrast_count=len(contr_df),
    variant_count_total=len(variants) + len(contr_df),
    B=B, holdout_start=HOLDOUT_START,
    filters=[{k: (None if (isinstance(val, float) and np.isnan(val)) else val)
              for k, val in v.items()} for v in ledger],
    contrasts=[{k: (None if (isinstance(val, float) and np.isnan(val)) else val)
                for k, val in c.items()} for c in contrasts],
)
frozen_path = OUT / 'frozen_rules.json'
with open(frozen_path, 'w') as fh:
    json.dump(frozen, fh, indent=1, default=str)
sha = hashlib.sha256(frozen_path.read_bytes()).hexdigest()
(OUT / 'frozen_rules.sha256').write_text(sha + '\n')

frozen_out = pd.concat([
    filters_df[['variant_id', 'type', 'family', 'universe', 'rule', 'novelty', 'metric',
                'mask_key', 'hold_key', 'hold_note', 'phase_split']],
    contr_df[['variant_id', 'type', 'family', 'universe', 'rule', 'novelty', 'metric',
              'hold_key', 'hold_note']],
], ignore_index=True, sort=False)
frozen_out.to_csv(OUT / 'frozen_variants.csv', index=False)

filters_df.to_csv(OUT / 'discovery_filters_ledger.csv', index=False)
contr_df.to_csv(OUT / 'discovery_contrasts_ledger.csv', index=False)
prior_red_df.to_csv(OUT / 'prior_confirmed_redteam.csv', index=False)

summary = dict(
    universe_U1=dict(n=len(u1), dates=int(u1['date_s'].nunique()), games=int(u1['cluster_game'].nunique()),
                     hit=float(u1['hit'].mean()), ask=float(u1['ask'].mean()), mid=float(u1['mid'].mean()),
                     e_ask=float((u1['hit'] - u1['ask']).mean()), e_mid=float((u1['hit'] - u1['mid']).mean()),
                     date_min=u1['date_s'].min(), date_max=u1['date_s'].max()),
    universe_U2=dict(n=len(u2), dates=int(u2['date_s'].nunique()), games=int(u2['cluster_game'].nunique()),
                     hit=float(u2['hit'].mean()), ask=float(u2['ask'].mean()),
                     e_ask=float((u2['hit'] - u2['ask']).mean()),
                     date_min=u2['date_s'].min(), date_max=u2['date_s'].max()),
    universe_FS=dict(n=len(fs), dates=int(fs['date_s'].nunique()), games=int(fs['cluster_game'].nunique()),
                     hit=float(fs['hit'].mean()), ask=float(fs['ask'].mean()), fair=float(fs['fair'].mean()),
                     e_ask=float((fs['hit'] - fs['ask']).mean()),
                     e_fair=float((fs['hit'] - fs['fair']).mean()),
                     seasons=sorted(fs['season'].unique().tolist())),
    variant_count_filters=len(variants), contrast_count=len(contr_df),
    variant_count_total=len(variants) + len(contr_df),
    bh_q10_pass_filters=int((filters_df['bh_q'] <= 0.10).sum()),
    bh_q10_qualified_filters=int(filters_df['disc_qualified'].sum()),
    bonf_05_pass_filters=int(filters_df['bonf_05'].sum()),
    bonf_10_pass_filters=int(filters_df['bonf_10'].sum()),
    global_bh_q10_filters=int((all_rows.loc[:m_filters - 1, 'bh_q_global'] <= 0.10).sum()),
    frozen_sha256=sha,
    prior_confirmed_redteam=prior_red,
)
with open(OUT / 'discovery_summary.json', 'w') as fh:
    json.dump(summary, fh, indent=1, default=str)

# compact stdout
print('U1', summary['universe_U1'])
print('U2 disc', summary['universe_U2'])
print('FS', summary['universe_FS'])
print('variants filters', len(variants), 'contrasts', len(contr_df), 'total', len(variants) + len(contr_df))
print('BH q<=0.10 filters:', summary['bh_q10_pass_filters'],
      'qualified:', summary['bh_q10_qualified_filters'],
      'Bonf05:', summary['bonf_05_pass_filters'], 'Bonf10:', summary['bonf_10_pass_filters'])
print('\nQualified filters:')
q = filters_df[filters_df['disc_qualified']].sort_values('p_cons')
cols = ['variant_id', 'universe', 'rule', 'metric', 'disc_n', 'disc_hit', 'disc_price',
        'disc_edge', 'disc_e_ask', 'disc_e_mid', 'fold_stable', 'p_cons', 'bh_q']
print(q[cols].to_string(index=False, float_format=lambda x: f'{x:.4f}'))
print('\nAll filters sorted by p_cons (top 30):')
print(filters_df.sort_values('p_cons')[cols].head(30).to_string(index=False, float_format=lambda x: f'{x:.4f}'))
print('\nContrasts:')
print(contr_df[['variant_id', 'universe', 'rule', 'disc_edge', 'p_game', 'p_date', 'p_cons', 'bh_q_global']].to_string(index=False, float_format=lambda x: f'{x:.4f}'))
print('\nPrior CONFIRMED red-team (mid):')
print(prior_red_df[['variant_id', 'rule', 'n', 'hit', 'ask', 'mid', 'e_ask', 'e_mid', 'p_cons_mid', 'prior_holdout_n', 'prior_holdout_edge']].to_string(index=False, float_format=lambda x: f'{x:.4f}'))
