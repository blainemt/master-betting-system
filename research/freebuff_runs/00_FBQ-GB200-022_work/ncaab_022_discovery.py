"""GB200-022 NCAAB F_submarkets: discovery-only scan + frozen rule freeze.

HOLD-OUT DISCIPLINE: this script never loads is_holdout==1 rows. It verifies that
all loaded rows are strictly before 2026-12-28. It writes frozen_rules.json and
the discovery ledger. Holdout is scored once by ncaab_022_holdout.py.
"""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd

from ncaab_022_defs import (OUT, load_u1, load_u2, load_fs, build_variants)

RNG = np.random.default_rng(20261230)
B = 2000
HOLDOUT_START = '2026-12-28'


def add_folds(df, n_folds):
    dates = sorted(df['date'].unique())
    counts = df.groupby('date').size().reindex(dates).fillna(0).values
    cum = np.cumsum(counts)
    total = cum[-1]
    targets = np.linspace(0, total, n_folds + 1)[1:-1]
    mids = cum - counts / 2.0
    fold_map = {d: min(int(np.searchsorted(targets, m, side='right')), n_folds - 1)
                for d, m in zip(dates, mids)}
    df['fold'] = df['date'].map(fold_map).astype(int)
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
    clusters = df[cluster_col].dropna().unique()
    cidx = {c: i for i, c in enumerate(clusters)}
    G = len(clusters)
    row_cluster = df[cluster_col].map(cidx).values
    counts = RNG.multinomial(G, np.full(G, 1.0 / G), size=B).astype(np.int16)
    return dict(clusters=clusters, cidx=cidx, row_cluster=row_cluster, counts=counts, G=G)


def boot_edges(mask, df, boot):
    rows = np.where(np.asarray(mask, bool))[0]
    if len(rows) == 0:
        return None
    G = boot['G']; counts = boot['counts']
    rc = boot['row_cluster'][rows]
    n_c = np.bincount(rc, minlength=G).astype(float)
    h_c = np.bincount(rc, weights=df['hit'].values[rows].astype(float), minlength=G)
    p_c = np.bincount(rc, weights=df['__price'].values[rows].astype(float), minlength=G)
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


# ---------------- load discovery-only universes ----------------
u1 = load_u1()
u2 = load_u2(holdout=False)
fs = load_fs()

# holdout firewall assertions
assert pd.to_datetime(pd.Series(u1['date'])).max().strftime('%Y-%m-%d') < HOLDOUT_START
assert pd.to_datetime(pd.Series(fs['date'])).max().strftime('%Y-%m-%d') < HOLDOUT_START
assert u2['placed_date'].max() < HOLDOUT_START
assert (u2['is_holdout'] == 0).all()

# folds
u1 = add_folds(u1, 4)
u2 = add_folds(u2, 3)
fs = add_season_folds(fs)

# cluster bootstraps
boots = {
    'U1': {'game': make_boot(u1, 'cluster_game'), 'date': make_boot(u1, 'date')},
    'U2': {'game': make_boot(u2, 'cluster_game'), 'date': make_boot(u2, 'date')},
    'FS': {'game': make_boot(fs, 'cluster_game'), 'date': make_boot(fs, 'date')},
}
frames = {'U1': u1, 'U2': u2, 'FS': fs}
fold_counts = {'U1': 4, 'U2': 3, 'FS': 2}

# build variants using an empty hold frame placeholder (holdout not loaded)
u2_empty = u2.iloc[0:0].copy()
V, C = build_variants(u1, u2, u2_empty, fs)

rows = []
for v in V:
    uni = v['universe']
    df = frames[uni]
    mask = v['disc_mask'].reindex(df.index).fillna(False).astype(bool).values
    d = df[mask]
    n = len(d)
    hits = int(d['hit'].sum()) if n else 0
    hit = hits / n if n else np.nan
    price = float(d['__price'].mean()) if n else np.nan
    edge = hit - price if n else np.nan
    wlo, whi = wilson(hits, n)
    p_game = p_two(boot_edges(mask, df, boots[uni]['game']))
    p_date = p_two(boot_edges(mask, df, boots[uni]['date']))
    p_cons = float(np.nanmax([p_game, p_date])) if n and np.isfinite(p_game) and np.isfinite(p_date) else 1.0
    nf = fold_counts[uni]
    f_edges, f_ns = [], []
    for f in range(nf):
        fd = df[mask & df['fold'].eq(f).values]
        f_edges.append(float(fd['hit'].mean() - fd['__price'].mean()) if len(fd) else np.nan)
        f_ns.append(int(len(fd)))
    nonempty = sum(1 for x in f_ns if x > 0)
    if n >= 20 and nonempty >= 2:
        sign = 1 if edge > 0 else -1
        same = sum(1 for e in f_edges if np.isfinite(e) and ((e > 0 and sign > 0) or (e < 0 and sign < 0)))
        if uni == 'U1':
            fold_stable = (same >= max(3, nonempty - 1)) and (same >= 3)
        elif uni == 'U2':
            fold_stable = (same == nonempty)
        else:  # FS two season folds
            fold_stable = (same == nonempty) and (nonempty >= 2)
        fold_str = f"{same}/{nonempty} {'neg' if sign < 0 else 'pos'}"
    else:
        fold_stable = False
        fold_str = 'n/a'
    rows.append(dict(
        row_type='filter', variant_id=v['id'], universe=uni, sport='NCAAB', rule=v['rule'],
        disc_key=v['disc_key'], hold_key=v['hold_key'],
        disc_n=n, disc_hits=hits, disc_hit=hit, disc_price=price, disc_edge=edge,
        disc_games=int(d['cluster_game'].nunique()) if n else 0,
        disc_dates=int(d['date'].nunique()) if n else 0,
        wilson_lo=wlo, wilson_hi=whi,
        p_game=p_game, p_date=p_date, p_cons=p_cons,
        fold_edges=';'.join('' if not np.isfinite(x) else f"{x:+.4f}" for x in f_edges),
        fold_ns=';'.join(str(x) for x in f_ns),
        fold_stability=fold_str, fold_stable=bool(fold_stable),
        holdout_note=v['hold_note'],
    ))


def contrast_p(uni, ma, mb, boot):
    df = frames[uni]
    out = []
    G = boot['G']; counts = boot['counts']
    for m in (ma, mb):
        rows_ = np.where(np.asarray(m, bool))[0]
        if len(rows_) == 0:
            return np.nan
        rc = boot['row_cluster'][rows_]
        n_c = np.bincount(rc, minlength=G).astype(float)
        h_c = np.bincount(rc, weights=df['hit'].values[rows_].astype(float), minlength=G)
        p_c = np.bincount(rc, weights=df['__price'].values[rows_].astype(float), minlength=G)
        nb = counts @ n_c
        with np.errstate(divide='ignore', invalid='ignore'):
            out.append((counts @ h_c) / nb - (counts @ p_c) / nb)
    d = out[0] - out[1]
    d = d[np.isfinite(d)]
    return p_two(d) if len(d) else np.nan


for c in C:
    uni = c['universe']
    df = frames[uni]
    ma = c['disc_a'].reindex(df.index).fillna(False).astype(bool).values
    mb = c['disc_b'].reindex(df.index).fillna(False).astype(bool).values
    da, db = df[ma], df[mb]
    ea = da['hit'].mean() - da['__price'].mean() if len(da) else np.nan
    eb = db['hit'].mean() - db['__price'].mean() if len(db) else np.nan
    diff = ea - eb
    p_game = contrast_p(uni, ma, mb, boots[uni]['game'])
    p_date = contrast_p(uni, ma, mb, boots[uni]['date'])
    p_cons = float(np.nanmax([p_game, p_date])) if np.isfinite(p_game) and np.isfinite(p_date) else 1.0
    nf = fold_counts[uni]
    f_diffs, f_ns = [], []
    for f in range(nf):
        dfa = df[ma & df['fold'].eq(f).values]
        dfb = df[mb & df['fold'].eq(f).values]
        if len(dfa) and len(dfb):
            f_diffs.append(float((dfa['hit'].mean() - dfa['__price'].mean()) - (dfb['hit'].mean() - dfb['__price'].mean())))
            f_ns.append(int(len(dfa) + len(dfb)))
        else:
            f_diffs.append(np.nan); f_ns.append(0)
    nonempty = sum(1 for x in f_ns if x > 0)
    if nonempty >= (2 if uni != 'U1' else 3):
        sign = 1 if diff > 0 else -1
        same = sum(1 for e in f_diffs if np.isfinite(e) and ((e > 0 and sign > 0) or (e < 0 and sign < 0)))
        fold_stable = same >= (nonempty if uni != 'U1' else 3)
        fold_str = f"{same}/{nonempty} {'pos' if sign > 0 else 'neg'} diff"
    else:
        fold_str = 'n/a'; fold_stable = False
    rows.append(dict(
        row_type='contrast', variant_id=c['id'], universe=uni, sport='NCAAB', rule=c['rule'],
        disc_key='|'.join([c['disc_key_a'], c['disc_key_b']]), hold_key=c['hold_key_a'] + '|' + c['hold_key_b'],
        disc_n=len(da) + len(db), disc_hits=np.nan, disc_hit=np.nan, disc_price=np.nan, disc_edge=diff,
        disc_games=int(pd.concat([da, db])['cluster_game'].nunique()),
        disc_dates=int(pd.concat([da, db])['date'].nunique()),
        wilson_lo=np.nan, wilson_hi=np.nan,
        p_game=p_game, p_date=p_date, p_cons=p_cons,
        fold_edges=';'.join('' if not np.isfinite(x) else f"{x:+.4f}" for x in f_diffs),
        fold_ns=';'.join(str(x) for x in f_ns),
        fold_stability=fold_str, fold_stable=bool(fold_stable),
        holdout_note='contrast',
    ))

led = pd.DataFrame(rows)
led['bh_q'] = bh_q(led['p_cons'].values)
led['bh_q_game'] = bh_q(led['p_game'].values)
led['bh_q_date'] = bh_q(led['p_date'].values)
led['bh_q10_pass'] = led['bh_q'] <= 0.10
Vn = len(led)
led['bonferroni_05_pass'] = led['p_cons'] <= (0.05 / Vn)
led['bonferroni_10_pass'] = led['p_cons'] <= (0.10 / Vn)
led['direction'] = np.where(led['disc_edge'] < 0, 'avoid', 'prefer')

# discovery-only provisional verdict (holdout not loaded)
def prov(row):
    if row['row_type'] != 'filter':
        return 'N/A (contrast)'
    if row['disc_n'] < 20:
        return 'INCONCLUSIVE'
    if not (row['bh_q10_pass'] and row['fold_stable']):
        return 'NOT CONFIRMED'
    return 'FROZEN_AWAIT_HOLDOUT'
led['disc_verdict'] = led.apply(prov, axis=1)
led.to_csv(OUT / 'gb200_022_discovery_ledger.csv', index=False)

# frozen rule file: definitions only, no holdout outcomes
frozen = dict(
    study='GB200-022', lane='F_submarkets', sport='NCAAB',
    holdout_start=HOLDOUT_START,
    variant_count_total=len(led),
    filter_count=int((led.row_type == 'filter').sum()),
    contrast_count=int((led.row_type == 'contrast').sum()),
    filters=[dict(variant_id=r['variant_id'], universe=r['universe'], rule=r['rule'],
                  disc_key=r['disc_key'], hold_key=None if r['hold_key'] in ('', None) else r['hold_key'],
                  holdout_note=r.get('holdout_note', '')) for _, r in led[led.row_type == 'filter'].iterrows()],
    contrasts=[dict(variant_id=r['variant_id'], universe=r['universe'], rule=r['rule'],
                    hold_keys=r['hold_key'] if r['hold_key'] else None) for _, r in led[led.row_type == 'contrast'].iterrows()],
)
with open(OUT / 'frozen_rules.json', 'w') as fh:
    json.dump(frozen, fh, indent=1)

summary = dict(
    universe_counts=dict(
        U1=dict(n=int(len(u1)), dates=int(u1['date'].nunique()), games=int(u1['game_id'].nunique()),
                hit=float(u1['hit'].mean()), ask=float(u1['__price'].mean())),
        U2_disc=dict(n=int(len(u2)), dates=int(u2['date'].nunique()), games=int(u2['cluster_game'].nunique()),
                     hit=float(u2['hit'].mean()), price=float(u2['__price'].mean())),
        FS_band_ml_yes=dict(n=int(fs['band_yes'].sum()), dates=int(fs.loc[fs['band_yes'], 'date'].nunique()),
                            games=int(fs.loc[fs['band_yes'], 'cluster_game'].nunique()),
                            hit=float(fs.loc[fs['band_yes'], 'hit'].mean()),
                            ask=float(fs.loc[fs['band_yes'], '__price'].mean())),
    ),
    variant_count_total=int(len(led)),
    filter_count=int((led.row_type == 'filter').sum()),
    contrast_count=int((led.row_type == 'contrast').sum()),
    by_universe={u: int((led.universe == u).sum()) for u in ['U1', 'U2', 'FS']},
    bh_q10_pass=int((led['bh_q10_pass'] & (led.row_type == 'filter')).sum()),
    bonferroni_05_pass=int((led['bonferroni_05_pass'] & (led.row_type == 'filter')).sum()),
    frozen_await_holdout=int((led['disc_verdict'] == 'FROZEN_AWAIT_HOLDOUT').sum()),
    disc_verdict_counts=led['disc_verdict'].value_counts().to_dict(),
    fold_counts=fold_counts,
)
with open(OUT / 'gb200_022_discovery_summary.json', 'w') as fh:
    json.dump(summary, fh, indent=1)

pd.set_option('display.width', 240)
print(json.dumps(summary, indent=1))
cols = ['variant_id', 'row_type', 'universe', 'rule', 'disc_n', 'disc_hit', 'disc_price',
        'disc_edge', 'fold_stability', 'fold_stable', 'p_cons', 'bh_q', 'bh_q10_pass',
        'bonferroni_05_pass', 'disc_verdict']
print(led[cols].round(4).to_string(index=False))
