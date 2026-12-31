#!/usr/bin/env python3
"""GB200-017-R2 NCAAB A_band_situations refill pass 2: discovery-only scan.

Reads discovery data ONLY:
  U1 all rows (max date 2026-12-23 < 2026-12-28)
  U2 is_holdout==0
  U3 oos_priced_legs.parquet (Dec 1-16 < 2026-12-28)
  FS NCAAB band seasons 2024-25, 2025-26
Writes discovery ledger, frozen_rules.json (all variants, no cherry-picking).
"""
import json, hashlib, time
from datetime import date
import numpy as np
import pandas as pd
import r2_defs as D

T0 = time.time()
B = 2000
SEED = 20261230

u1 = D.load_u1()
u2d = D.load_u2(holdout=False)
u3d = D.load_u3(holdout=False)
fs = D.load_fs()

assert str(u1['date'].max()) < '2026-12-28', 'holdout leaked into U1'
assert u2d['placed_date'].max() < '2026-12-28', 'holdout leaked into U2 discovery'
assert str(u3d['gd'].max()) < '2026-12-28', 'holdout leaked into U3 discovery'
assert str(fs['date'].max()) < '2026-12-28', 'holdout leaked into FS'

print('U1', len(u1), 'dates', u1['date'].nunique(), 'games', u1['game_id'].nunique(),
      'hit', round(float(u1['hit'].mean()), 4), 'ask', round(float(u1['price'].mean()), 4))
print('U2 disc', len(u2d), 'dates', u2d['date'].nunique(), 'games', u2d['cluster_game'].nunique(),
      'hit', round(float(u2d['hit'].mean()), 4), 'price', round(float(u2d['price'].mean()), 4))
print('U3 disc', len(u3d), 'dates', u3d['gd'].nunique(), 'games', u3d['cluster_game'].nunique(),
      'hit', round(float(u3d['hit'].mean()), 4), 'ask', round(float(u3d['price'].mean()), 4))
print('FS', len(fs), 'seasons', fs['season'].nunique(),
      'hit', round(float(fs['hit'].mean()), 4), 'ask', round(float(fs['price'].mean()), 4))

FOLDS = {
    'U1': [
        ('F0', date(1900, 1, 1), date(2026, 11, 8)),
        ('F1', date(2026, 11, 9), date(2026, 11, 20)),
        ('F2', date(2026, 11, 21), date(2026, 12, 6)),
        ('F3', date(2026, 12, 7), date(2100, 1, 1)),
    ],
    'U2': [
        ('F0', date(1900, 1, 1), date(2026, 12, 3)),
        ('F1', date(2026, 12, 4), date(2026, 12, 8)),
        ('F2', date(2026, 12, 9), date(2100, 1, 1)),
    ],
}
FOLD_MIN_N = {'U1': 15, 'U2': 10, 'U3': 20}
FS_FOLDS = ['2024-25', '2025-26']

# U3 folds: split sorted unique dates into 3 contiguous date blocks
u3_dates = sorted(pd.unique(u3d['date']))
u3_blocks = np.array_split(np.array(u3_dates, dtype=object), 3)
U3_FOLD_MAP = {}
for fi, blk in enumerate(u3_blocks):
    for dd in blk:
        U3_FOLD_MAP[dd] = 'F%d' % fi


def fold_labels(df, uni):
    if uni == 'FS':
        return df['season'].astype(str).values
    if uni == 'U3':
        return df['date'].map(U3_FOLD_MAP).values
    d = np.array([x.date() if hasattr(x, 'date') and not isinstance(x, date) else x for x in df['date']], dtype=object)
    lab = np.full(len(df), 'other', dtype=object)
    for nm, lo, hi in FOLDS[uni]:
        sel = (d >= lo) & (d <= hi)
        lab[sel] = nm
    return lab


u1['_fold'] = fold_labels(u1, 'U1')
u2d['_fold'] = fold_labels(u2d, 'U2')
u3d['_fold'] = fold_labels(u3d, 'U3')
fs['_fold'] = fold_labels(fs, 'FS')


def edge_stats(df, mask):
    m = np.asarray(mask, dtype=bool)
    n = int(m.sum())
    if n == 0:
        return dict(n=0, hit=np.nan, price=np.nan, edge=np.nan, games=0, dates=0)
    hit = float(df['hit'].values[m].mean())
    price = float(df['price'].values[m].mean())
    return dict(n=n, hit=hit, price=price, edge=hit - price,
                games=int(pd.Series(df['cluster_game'].values[m]).nunique()),
                dates=int(pd.Series(np.asarray(df['date'])[m]).nunique()))


def boot_p(df, mask, b=B, seed=0):
    m = np.asarray(mask, dtype=bool)
    if m.sum() < 5:
        return np.nan, np.nan, np.nan
    hit = df['hit'].values[m].astype(float)
    price = df['price'].values[m].astype(float)
    r = np.random.default_rng(SEED + seed)
    out = {}
    for cname in ['cluster_game', 'date']:
        cl = pd.factorize(pd.Series(np.asarray(df[cname])[m]).astype(str))[0]
        k = cl.max() + 1
        if k < 3:
            out[cname] = np.nan
            continue
        sh = np.bincount(cl, weights=hit, minlength=k)
        sp = np.bincount(cl, weights=price, minlength=k)
        sn = np.bincount(cl, minlength=k).astype(float)
        idx = r.integers(0, k, size=(b, k))
        bh = sh[idx].sum(axis=1)
        bp = sp[idx].sum(axis=1)
        bn = sn[idx].sum(axis=1)
        eb = bh / np.maximum(bn, 1) - bp / np.maximum(bn, 1)
        p = 2.0 * min((eb <= 0).mean(), (eb >= 0).mean())
        out[cname] = float(min(1.0, max(p, 1.0 / b)))
    ps = [v for v in out.values() if np.isfinite(v)]
    pcons = max(ps) if ps else np.nan
    return out.get('cluster_game', np.nan), out.get('date', np.nan), pcons


def boot_p_diff(df, ma, mb, b=B, seed=0):
    ma = np.asarray(ma, dtype=bool)
    mb = np.asarray(mb, dtype=bool)
    if ma.sum() < 5 or mb.sum() < 5:
        return np.nan, np.nan, np.nan
    ya = df['hit'].values[ma].astype(float) - df['price'].values[ma].astype(float)
    yb = df['hit'].values[mb].astype(float) - df['price'].values[mb].astype(float)
    r = np.random.default_rng(SEED + seed)
    out = {}
    for cname in ['cluster_game', 'date']:
        cla = pd.factorize(pd.Series(np.asarray(df[cname])[ma]).astype(str))[0]
        clb = pd.factorize(pd.Series(np.asarray(df[cname])[mb]).astype(str))[0]
        ka, kb = cla.max() + 1, clb.max() + 1
        if min(ka, kb) < 3:
            out[cname] = np.nan
            continue
        sa = np.bincount(cla, weights=ya, minlength=ka)
        na = np.bincount(cla, minlength=ka).astype(float)
        sb = np.bincount(clb, weights=yb, minlength=kb)
        nb = np.bincount(clb, minlength=kb).astype(float)
        ia = r.integers(0, ka, size=(b, ka))
        ib = r.integers(0, kb, size=(b, kb))
        da = sa[ia].sum(axis=1) / np.maximum(na[ia].sum(axis=1), 1)
        db = sb[ib].sum(axis=1) / np.maximum(nb[ib].sum(axis=1), 1)
        d = da - db
        p = 2.0 * min((d <= 0).mean(), (d >= 0).mean())
        out[cname] = float(min(1.0, max(p, 1.0 / b)))
    ps = [v for v in out.values() if np.isfinite(v)]
    pcons = max(ps) if ps else np.nan
    return out.get('cluster_game', np.nan), out.get('date', np.nan), pcons


def fold_stability(df, mask, uni, disc_edge):
    if uni == 'FS':
        labs = FS_FOLDS
        min_n = 15
    else:
        labs = [f[0] for f in FOLDS[uni]] if uni != 'U3' else ['F0', 'F1', 'F2']
        min_n = FOLD_MIN_N[uni]
    m = np.asarray(mask, dtype=bool)
    vals, same, valid = [], 0, 0
    for lab in labs:
        fm = m & (df['_fold'].values == lab)
        n = int(fm.sum())
        if n < min_n:
            vals.append((lab, n, np.nan))
            continue
        e = float(df['hit'].values[fm].mean() - df['price'].values[fm].mean())
        valid += 1
        if np.sign(e) == np.sign(disc_edge) and e != 0:
            same += 1
        vals.append((lab, n, e))
    if uni == 'U1':
        stable = bool(valid >= 3 and same >= valid - 1)
    elif uni == 'U3':
        stable = bool(valid >= 2 and same == valid)
    elif uni == 'U2':
        stable = bool(valid >= 2 and same == valid)
    else:
        stable = bool(valid == 2 and same == 2)
    return stable, same, valid, vals


def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(np.where(np.isfinite(p), p, 1.0))
    q = np.ones(m, dtype=float)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        pi = p[i] if np.isfinite(p[i]) else 1.0
        val = min(prev, pi * m / rank)
        q[i] = val
        prev = val
    return q


# build masks once per universe
MASKS = {'U1': D.u1_masks(u1), 'U2': D.u2_masks(u2d), 'U3': D.u3_masks(u3d), 'FS': D.fs_masks(fs)}
DFS = {'U1': u1, 'U2': u2d, 'U3': u3d, 'FS': fs}

specs = D.variant_specs()
rows = []
for si, sp in enumerate(specs):
    uni = sp['universe']
    df = DFS[uni]
    mask = MASKS[uni].get(sp['key'])
    if mask is None:
        mask = np.zeros(len(df), dtype=bool)
    st = edge_stats(df, mask)
    pg, pd_, pc = boot_p(df, mask, seed=si + 17)
    if sp['row_type'] == 'redteam':
        stable, same, valid, fvals = (np.nan, np.nan, np.nan, [])
    else:
        if st['n'] >= 10:
            stable, same, valid, fvals = fold_stability(df, mask, uni, st['edge'])
        else:
            stable, same, valid, fvals = (False, 0, 0, [])
    rows.append(dict(id=sp['id'], row_type=sp['row_type'], universe=uni, group=sp['group'],
                     rule=sp['rule'], key=sp['key'], direction=sp['direction'],
                     disc_n=st['n'], disc_hit=st['hit'], disc_price=st['price'], disc_edge=st['edge'],
                     disc_games=st['games'], disc_dates=st['dates'],
                     p_game=pg, p_date=pd_, p_cons=pc,
                     folds_same=same, folds_valid=valid, fold_stable=stable,
                     fold_detail=json.dumps([(a, int(b), (None if not np.isfinite(c) else round(float(c), 4))) for a, b, c in fvals])))

led = pd.DataFrame(rows)
q_all = bh_q(led['p_cons'].values)
led['bh_q'] = q_all
led['bh_pass'] = (led['bh_q'] <= 0.10) & np.isfinite(led['bh_q'])
led['bonf_alpha05'] = 0.05 / max(len(led), 1)
led['bonf_pass'] = (led['p_cons'] <= led['bonf_alpha05']) & np.isfinite(led['p_cons'])
f_idx = led.index[led['row_type'] == 'filter'].tolist()
q_f = bh_q(led.loc[f_idx, 'p_cons'].values)
led['bh_q_filters'] = np.nan
led.loc[f_idx, 'bh_q_filters'] = q_f
led['bh_pass_filters'] = False
led.loc[f_idx, 'bh_pass_filters'] = (led.loc[f_idx, 'bh_q_filters'] <= 0.10) & np.isfinite(led.loc[f_idx, 'bh_q_filters'])
fsb = led['fold_stable'].fillna(False).astype(bool)
bhf = led['bh_pass_filters'].fillna(False).astype(bool)
isf = led['row_type'] == 'filter'
led['disc_qualified'] = isf & (led['disc_n'] >= 20) & bhf & fsb & (led['universe'] != 'FS')
led['qual_note'] = ''
led.loc[isf & (led['disc_n'] < 20), 'qual_note'] = 'disc n<20'
led.loc[isf & (led['disc_n'] >= 20) & ~bhf, 'qual_note'] = 'fails BH q=0.10'
led.loc[isf & (led['disc_n'] >= 20) & bhf & ~fsb, 'qual_note'] = 'fails fold stability'

# contrasts
crows = []
for ci, (cid, uni, rule, ka, kb) in enumerate(D.CONTRASTS):
    df = DFS[uni]
    ma = MASKS[uni][ka]
    mb = MASKS[uni][kb]
    sa = edge_stats(df, ma)
    sb = edge_stats(df, mb)
    pg, pd_, pc = boot_p_diff(df, ma, mb, seed=ci + 101)
    crows.append(dict(id=cid, row_type='contrast', universe=uni, group='contrast', rule=rule,
                      key=f'{ka}-{kb}', direction='DIFF',
                      disc_n=sa['n'], disc_hit=sa['hit'], disc_price=sa['price'], disc_edge=sa['edge'] - sb['edge'],
                      disc_edge_a=sa['edge'], disc_edge_b=sb['edge'],
                      disc_n_a=sa['n'], disc_n_b=sb['n'],
                      disc_games=sa['games'], disc_dates=sa['dates'],
                      p_game=pg, p_date=pd_, p_cons=pc,
                      folds_same=np.nan, folds_valid=np.nan, fold_stable=np.nan,
                      fold_detail='', bh_q=np.nan, bh_pass=False, bonf_pass=False,
                      bh_q_filters=np.nan, bh_pass_filters=False, disc_qualified=False,
                      qual_note='contrast'))
cled = pd.DataFrame(crows)
out_led = pd.concat([led, cled], ignore_index=True)

D.WORK.mkdir(parents=True, exist_ok=True)
led.to_csv(D.WORK / 'discovery_ledger_filters.csv', index=False)
cled.to_csv(D.WORK / 'discovery_ledger_contrasts.csv', index=False)

filters = led[led['row_type'] == 'filter']
print('\nFilters:', len(filters), 'Red-team rows:', int((led['row_type'] == 'redteam').sum()),
      'Contrasts:', len(cled))
print('BH q<=0.10 pass (filters):', int(filters['bh_pass_filters'].sum()),
      '| global (filters+redteam):', int(led['bh_pass'].sum()),
      '| Bonferroni pass:', int(led['bonf_pass'].sum()), 'alpha', round(0.05 / len(led), 6))
print('Disc-qualified filters:', int(filters['disc_qualified'].sum()))

cols = ['id', 'universe', 'rule', 'disc_n', 'disc_hit', 'disc_price', 'disc_edge', 'p_cons', 'bh_q_filters', 'fold_stable']
print('\nDisc-qualified filters (sorted by p_cons):')
q = filters[filters['disc_qualified']].sort_values('p_cons')
print(q[cols].head(35).to_string(index=False))

print('\nStrongest positive discovery edges among filters (n>=20):')
pos = filters[(filters['disc_n'] >= 20) & (filters['disc_edge'] > 0)].sort_values('disc_edge', ascending=False)
print(pos[cols + ['folds_same', 'folds_valid']].head(15).to_string(index=False))

print('\nRed-team rows:')
rt = led[led['row_type'] == 'redteam']
print(rt[['id', 'rule', 'disc_n', 'disc_hit', 'disc_price', 'disc_edge', 'p_cons', 'bh_pass']].to_string(index=False))

print('\nContrasts:')
print(cled[['id', 'universe', 'rule', 'disc_n_a', 'disc_n_b', 'disc_edge', 'disc_edge_a', 'disc_edge_b', 'p_cons']].to_string(index=False))

freeze = dict(
    study='gb200_zero_miss', lane='GB200-017-R2', sport='NCAAB', created_utc=time.strftime('%Y-%m-%d %H:%M:%S'),
    seed=SEED, bootstrap_B=B,
    variant_specs=specs,
    contrast_specs=[dict(id=a, universe=b, rule=c, a=d, b=e) for a, b, c, d, e in D.CONTRASTS],
    counts=dict(filters=len(filters), redteam=int((led['row_type'] == 'redteam').sum()),
                contrasts=len(cled), total=int(len(out_led))),
)
js = json.dumps(freeze, sort_keys=True, separators=(',', ':'))
freeze['sha256'] = hashlib.sha256(js.encode()).hexdigest()
(D.WORK / 'frozen_rules.json').write_text(json.dumps(freeze, indent=1))
(D.WORK / 'frozen_rules.sha256').write_text(freeze['sha256'] + '\n')

summary = dict(
    counts=freeze['counts'],
    u1=dict(n=len(u1), dates=int(u1['date'].nunique()), games=int(u1['game_id'].nunique()),
            hit=float(u1['hit'].mean()), ask=float(u1['price'].mean())),
    u2_disc=dict(n=len(u2d), dates=int(u2d['date'].nunique()), games=int(u2d['cluster_game'].nunique()),
                 hit=float(u2d['hit'].mean()), price=float(u2d['price'].mean()),
                 dates_min=str(u2d['date'].min()), dates_max=str(u2d['date'].max())),
    u3_disc=dict(n=len(u3d), dates=int(u3d['gd'].nunique()), games=int(u3d['cluster_game'].nunique()),
                 hit=float(u3d['hit'].mean()), ask=float(u3d['price'].mean()),
                 dates_min=str(u3d['gd'].min()), dates_max=str(u3d['gd'].max())),
    fs=dict(n=len(fs), seasons=int(fs['season'].nunique()), hit=float(fs['hit'].mean()),
            ask=float(fs['price'].mean()), fair=float(fs['fair_price'].mean())),
    bh_filters_pass=int(filters['bh_pass_filters'].sum()),
    bh_all_pass=int(led['bh_pass'].sum()),
    bonf_pass=int(led['bonf_pass'].sum()),
    bonf_alpha=float(led['bonf_alpha05'].iloc[0]),
    disc_qualified=int(filters['disc_qualified'].sum()),
    n_pos_qualified=int(((filters['disc_qualified']) & (filters['disc_edge'] > 0)).sum()),
    n_neg_qualified=int(((filters['disc_qualified']) & (filters['disc_edge'] < 0)).sum()),
)
(D.WORK / 'discovery_summary.json').write_text(json.dumps(summary, indent=1, default=float))
print('\nSeconds:', round(time.time() - T0, 1))
print('frozen sha256:', freeze['sha256'])
