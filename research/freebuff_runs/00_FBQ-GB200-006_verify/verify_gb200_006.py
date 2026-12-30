#!/usr/bin/env python3
"""GB200-006 verification: recompute round-1/round-2 filter aggregates from the read-only
inputs and cross-check the ledgers (n/hit/price/edge, holdout cells, fold stats, BH q,
Bonferroni flags, verdicts), plus universe counts, holdout cut, and fs_parlay guardrails.

Research only. No DB access, no writes outside this work dir.
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
INP = ROOT / 'research/gb200_zero_miss/inputs'
WORK = ROOT / 'research/freebuff_runs/00_FBQ-GB200-006_work'
COMB = WORK / 'gb200_006_round2_variant_ledger.csv'
SUMMARY = WORK / 'gb200_006_summary.json'


def load_inputs():
    k = pd.read_csv(INP / 'kalshi_legs_85_95.csv.gz')
    u1 = k[k.sport == 'NBA'].copy()
    u1['date'] = pd.to_datetime(u1['date']).dt.date
    u1['spread_cents'] = u1['ask'] - u1['bid']
    u1['game_id'] = u1['game']
    u1['hit'] = u1['outcome_hit'].astype(int)
    u1['__price'] = u1['ask'].astype(float)
    r = pd.read_parquet(INP / 'real_distinct_legs.parquet')
    r = r[r.sport == 'nba'].copy()
    r['date'] = pd.to_datetime(r['placed_date']).dt.date
    r['is_prop'] = r['mtype'].str.startswith('prop_')
    r['is_game_line'] = r['mtype'].isin(['spread', 'total', 'team_total', 'moneyline'])
    r['is_obscure'] = r['mtype'].isin(['prop_pra', 'prop_stl', 'prop_blk', 'prop_2d', 'prop_3d', 'prop_stock'])
    r['is_core_prop'] = r['mtype'].isin(['prop_reb', 'prop_3pt', 'prop_pts', 'prop_ast'])
    band = (r['price'] >= 0.80 - 1e-9) & (r['price'] <= 0.95 + 1e-9)
    u2 = r[(r.is_holdout == 0) & band].copy()
    hold = r[(r.is_holdout == 1) & band].copy()
    u2['__price'] = u2['price'].astype(float)
    u2['hit'] = u2['hit'].astype(int)
    hold['hit'] = hold['hit'].astype(int)
    return u1, u2, hold


def add_folds(df, n_folds=4):
    dates = sorted(df['date'].unique())
    counts = df.groupby('date').size().reindex(dates).fillna(0).values
    cum = np.cumsum(counts)
    total = cum[-1]
    targets = np.linspace(0, total, n_folds + 1)[1:-1]
    mids = cum - counts / 2.0
    fold_map = {d: min(int(np.searchsorted(targets, m, side='right')), n_folds - 1) for d, m in zip(dates, mids)}
    df['fold'] = df['date'].map(fold_map).astype(int)
    return df


u1, u2, hold = load_inputs()
u1 = add_folds(u1)
u2 = add_folds(u2)

# ---------------- round-1 variant block extraction ----------------
sp = u1['stat_family']
props1 = sp.isin(['PTS', 'REB', 'AST', '3PM'])
wide1 = u1['spread_cents'] >= 0.0299
vwide1 = u1['spread_cents'] >= 0.0499
tight1 = u1['spread_cents'] <= 0.0101
qmin1 = u1['quote_minutes_before_start']
mt = u2['mtype']

src1 = (WORK / 'analyze_gb200_006.py').read_text()
start1 = src1.index('variants = []')
end1 = src1.index('\nrows = []')
block1 = src1[start1:end1]
ns1 = dict(sp=sp, props1=props1, wide1=wide1, vwide1=vwide1, tight1=tight1, qmin1=qmin1,
           mt=mt, u1=u1, u2=u2, hold=hold)
exec(block1, ns1)
r1_variants = ns1['variants']
r1_contrasts = ns1['contrasts']

# ---------------- round-2: exec part1 to get engineered features, then extract variant block ----------------
src2 = (WORK / 'analyze_gb200_006_round2.py').read_text()
marker2 = '# ---------------- Frozen variant list (defined before any results/holdout) ----------------'
part1_src = src2.split(marker2)[0]
ns2 = {}
exec(part1_src, ns2)
ns2['hmt'] = lambda m: ns2['hold']['mtype'].eq(m)
ns2['hprop'] = ns2['hold']['is_prop']
ns2['hside_no'] = ns2['hold']['side'].eq('no')
ns2['hside_yes'] = ns2['hold']['side'].eq('yes')
ns2['hlead_gt2'] = ns2['hold']['lead_h'] > 2.0
ns2['hlead_le05'] = ns2['hold']['lead_h'] <= 0.5
start2 = src2.index('variants = []')
end2 = src2.index('\nprior = ')
block2 = src2[start2:end2]
exec(block2, ns2)
r2_variants = ns2['variants']
r2_contrasts = ns2['contrasts']


def align(mask, df):
    if mask is None:
        return None
    return mask.reindex(df.index).fillna(False).astype(bool)


def eval_variant(v):
    df = u1 if v['universe'] == 'U1' else u2
    mask = align(v['mask'], df)
    if mask is None or not mask.any():
        d = df.iloc[0:0]
    else:
        d = df[mask]
    n = int(len(d))
    if n:
        hits = int(d['hit'].sum())
        hit = hits / n
        price = float(d['__price'].mean())
        edge = hit - price
    else:
        hits = None
        hit = price = edge = None
    hn = None
    hhit = hprice = hedge = None
    if v['hold_mask'] is not None:
        hm = align(v['hold_mask'], hold)
        hd = hold[hm]
        hn = int(len(hd))
        if hn:
            hhit = float(hd['hit'].mean())
            hprice = float(hd['price'].mean())
            hedge = hhit - hprice
    f_ns = []
    f_edges = []
    if mask is not None:
        for f in range(4):
            fd = df[mask & df['fold'].eq(f)]
            f_ns.append(int(len(fd)))
            if len(fd):
                f_edges.append(float(fd['hit'].mean() - fd['__price'].mean()))
            else:
                f_edges.append(np.nan)
    nonempty = sum(1 for x in f_ns if x > 0)
    if n >= 20 and nonempty >= 2:
        sign = 1 if edge > 0 else -1
        same = sum(1 for e in f_edges if np.isfinite(e) and ((e > 0 and sign > 0) or (e < 0 and sign < 0)))
        fold_stable = (same >= max(3, nonempty - 1)) and (same >= 3)
        fold_str = "%d/%d %s" % (same, nonempty, 'neg' if sign < 0 else 'pos')
    else:
        fold_stable = False
        fold_str = 'n/a'
    return dict(vid=v['id'], universe=v['universe'], rule=v['rule'], n=n, hits=hits, hit=hit,
                price=price, edge=edge, hn=hn, hhit=hhit, hprice=hprice, hedge=hedge,
                fold_ns=f_ns, fold_edges=f_edges, fold_str=fold_str, fold_stable=fold_stable)


def eval_contrast(c):
    df = u1 if c['universe'] == 'U1' else u2
    ma = align(c['mask_a'], df)
    mb = align(c['mask_b'], df)
    da = df[ma] if ma is not None else df.iloc[0:0]
    db = df[mb] if mb is not None else df.iloc[0:0]
    ea = float(da['hit'].mean() - da['__price'].mean()) if len(da) else np.nan
    eb = float(db['hit'].mean() - db['__price'].mean()) if len(db) else np.nan
    diff = ea - eb
    n = int(len(da)) + int(len(db))
    return dict(vid=c['id'], n=n, edge=diff)


# ---------------- assemble ordered variant list (matches combined ledger order) ----------------
all_specs = []
for v in r1_variants:
    all_specs.append(('filter', v, eval_variant(v)))
for c in r1_contrasts:
    all_specs.append(('contrast', c, eval_contrast(c)))
for v in r2_variants:
    all_specs.append(('filter', v, eval_variant(v)))
for c in r2_contrasts:
    all_specs.append(('contrast', c, eval_contrast(c)))

led = pd.read_csv(COMB)


def num_eq(a, b):
    a = None if a is None else (float(a) if not np.isnan(float(a)) else None)
    b = None if b is None else (float(b) if not np.isnan(float(b)) else None)
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


def chk_bool(actual, expected, ctx, errs):
    if bool(actual) != bool(expected):
        errs.append(f"{ctx}: fold_stable actual={actual} expected={expected}")


# ---------------- compare each ledger row ----------------
errs = []
n_checked = 0
for i, (rtype, spec, ev) in enumerate(all_specs):
    row = led.iloc[i]
    n_checked += 1
    if row['variant_id'] != ev['vid']:
        errs.append(f"row {i}: variant_id {row['variant_id']} != {ev['vid']}")
        continue
    if rtype == 'filter':
        if int(row['disc_n']) != ev['n']:
            errs.append(f"{ev['vid']}: disc_n {row['disc_n']} != {ev['n']}")
        if not num_eq(row['disc_hit'], ev['hit']):
            errs.append(f"{ev['vid']}: disc_hit {row['disc_hit']} != {ev['hit']}")
        if not num_eq(row['disc_price'], ev['price']):
            errs.append(f"{ev['vid']}: disc_price {row['disc_price']} != {ev['price']}")
        if not num_eq(row['disc_edge'], ev['edge']):
            errs.append(f"{ev['vid']}: disc_edge {row['disc_edge']} != {ev['edge']}")
        if not num_eq(row['holdout_n'], ev['hn']):
            errs.append(f"{ev['vid']}: holdout_n {row['holdout_n']} != {ev['hn']}")
        if not num_eq(row['holdout_hit'], ev['hhit']):
            errs.append(f"{ev['vid']}: holdout_hit {row['holdout_hit']} != {ev['hhit']}")
        if not num_eq(row['holdout_price'], ev['hprice']):
            errs.append(f"{ev['vid']}: holdout_price {row['holdout_price']} != {ev['hprice']}")
        if not num_eq(row['holdout_edge'], ev['hedge']):
            errs.append(f"{ev['vid']}: holdout_edge {row['holdout_edge']} != {ev['hedge']}")
        if row['fold_stability'] != ev['fold_str']:
            errs.append(f"{ev['vid']}: fold_stability {row['fold_stability']} != {ev['fold_str']}")
        chk_bool(row['fold_stable'], ev['fold_stable'], ev['vid'], errs)
        exp_fold_ns = ';'.join(str(x) for x in ev['fold_ns'])
        if row['fold_ns'] != exp_fold_ns:
            errs.append(f"{ev['vid']}: fold_ns {row['fold_ns']} != {exp_fold_ns}")
        exp_fold_edges = ';'.join('' if not np.isfinite(e) else f"{e:+.4f}" for e in ev['fold_edges'])
        row_fe = row['fold_edges'].replace('nan', '')
        if row_fe != exp_fold_edges:
            errs.append(f"{ev['vid']}: fold_edges {row['fold_edges']} != {exp_fold_edges}")
    else:
        if not num_eq(row['disc_edge'], ev['edge']):
            errs.append(f"{ev['vid']}: contrast edge {row['disc_edge']} != {ev['edge']}")
        if not ev['vid'].startswith('R2-C') and int(row['disc_n']) != ev['n']:
            errs.append(f"{ev['vid']}: contrast disc_n {row['disc_n']} != {ev['n']}")

print(f"Compared {n_checked} ledger rows against recomputed variants; {len(errs)} mismatches")
for e in errs[:60]:
    print("  MISMATCH:", e)


# ---------------- internal consistency: p_cons, BH, Bonferroni, verdicts ----------------
def bh_qvalues(p):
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


def isnan_val(x):
    return x is None or (isinstance(x, float) and math.isnan(x)) or (isinstance(x, np.floating) and np.isnan(x))


V = len(led)
p_cons = led['p_cons'].values
p_game = led['p_game'].values
p_date = led['p_date'].values
q_cons = bh_qvalues(p_cons)
q_game = bh_qvalues(p_game)
q_date = bh_qvalues(p_date)
mt_errs = []
for j in range(V):
    a, b, c = p_game[j], p_date[j], p_cons[j]
    finite = [x for x in (a, b) if not isnan_val(x)]
    if len(finite) >= 1:
        exp = max(finite)
        if not num_eq(c, exp):
            mt_errs.append(f"row {j} ({led.iloc[j]['variant_id']}): p_cons {c} != max(p_game,p_date) {exp}")
    else:
        if not isnan_val(c):
            mt_errs.append(f"row {j}: p_cons should be nan")
    if not num_eq(led.iloc[j]['bh_q'], q_cons[j]):
        mt_errs.append(f"row {j}: bh_q {led.iloc[j]['bh_q']} != {q_cons[j]}")
    if not num_eq(led.iloc[j]['bh_q_game'], q_game[j]):
        mt_errs.append(f"row {j}: bh_q_game {led.iloc[j]['bh_q_game']} != {q_game[j]}")
    if not num_eq(led.iloc[j]['bh_q_date'], q_date[j]):
        mt_errs.append(f"row {j}: bh_q_date {led.iloc[j]['bh_q_date']} != {q_date[j]}")
    exp_bh10 = bool(q_cons[j] <= 0.10)
    if bool(led.iloc[j]['bh_q10_pass']) != exp_bh10:
        mt_errs.append(f"row {j}: bh_q10_pass {led.iloc[j]['bh_q10_pass']} != {exp_bh10}")
    c = p_cons[j]
    exp_b05 = (not isnan_val(c)) and c <= 0.05 / V
    if bool(led.iloc[j]['bonferroni_05_pass']) != exp_b05:
        mt_errs.append(f"row {j}: bonferroni_05_pass {led.iloc[j]['bonferroni_05_pass']} != {exp_b05}")
    exp_b10 = (not isnan_val(c)) and c <= 0.10 / V
    if bool(led.iloc[j]['bonferroni_10_pass']) != exp_b10:
        mt_errs.append(f"row {j}: bonferroni_10_pass {led.iloc[j]['bonferroni_10_pass']} != {exp_b10}")


def verdict_of(row):
    if row['row_type'] != 'filter':
        return 'N/A (contrast)'
    dn = row['disc_n']
    if dn is None or int(dn) < 20:
        return 'INCONCLUSIVE'
    if not (bool(row['bh_q10_pass']) and bool(row['fold_stable'])):
        return 'NOT CONFIRMED'
    hn = row['holdout_n']
    if hn is None or isnan_val(hn) or float(hn) < 20:
        return 'INCONCLUSIVE'
    hedge = row['holdout_edge']
    if isnan_val(hedge) or not np.isfinite(float(hedge)):
        return 'INCONCLUSIVE'
    same = (float(hedge) < 0) == (float(row['disc_edge']) < 0)
    if same and abs(float(hedge)) > 1e-12:
        return 'CONFIRMED'
    return 'NOT CONFIRMED'


vd_errs = []
for j in range(V):
    row = led.iloc[j]
    if row['row_type'] != 'filter':
        continue
    exp_v = verdict_of(row)
    if row['verdict'] != exp_v:
        vd_errs.append(f"row {j} ({row['variant_id']}): verdict {row['verdict']} != {exp_v}")
print(f"Internal consistency: {len(mt_errs)} errors, {len(vd_errs)} verdict errors")
for e in mt_errs[:40]:
    print("  MT:", e)
for e in vd_errs[:40]:
    print("  V:", e)

# ---------------- universe counts vs summary ----------------
summary = json.loads(SUMMARY.read_text())
exp_univ = {
    'U1_kalshi_NBA_85_95': dict(n=len(u1), dates=int(u1['date'].nunique()), games=int(u1['game_id'].nunique()),
                                hit=float(u1['hit'].mean()), ask=float(u1['__price'].mean())),
    'U2_real_distinct_NBA_preholdout_80_95': dict(n=len(u2), dates=int(u2['date'].nunique()), games=int(u2['game_key'].nunique()),
                                                  hit=float(u2['hit'].mean()), price=float(u2['__price'].mean())),
    'U2_holdout_NBA_80_95': dict(n=len(hold), dates=int(hold['date'].nunique()), games=int(hold['game_key'].nunique()),
                                hit=float(hold['hit'].mean()), price=float(hold['price'].mean())),
}
for name, exp in exp_univ.items():
    got = summary['universe_counts'][name]
    for k, v in exp.items():
        if abs(float(got[k]) - float(v)) > 1e-12:
            print(f"UNIV MISMATCH {name}.{k}: ledger {got[k]} vs recomputed {v}")
print("Universe counts checked:", {k: (summary['universe_counts'][k]) for k in exp_univ})

# ---------------- holdout cut check on full parquet ----------------
r_all = pd.read_parquet(INP / 'real_distinct_legs.parquet')
cut_ok = bool(((r_all.is_holdout == 1) == (r_all.placed_date >= '2026-12-28')).all())
print(f"Holdout cut (is_holdout==1 <=> placed_date>=2026-12-28): {cut_ok}")

# ---------------- fs_parlay guardrail ----------------
fs = pd.read_parquet(INP / 'fs_parlay_legs.parquet',
                     columns=['sport', 'ask', 'fair', 'price_source', 'side', 'market'])
nba_fs = fs[fs['sport'] == 'NBA']
bb = nba_fs[(nba_fs['ask'] >= 0.80) & (nba_fs['ask'] <= 0.95)]
tm = bb[bb['price_source'] == 'translated_main_fair']
cm = bb[bb['price_source'] == 'consensus_main']
print(f"fs guardrail: NBA band rows={len(bb)} translated_main_fair={len(tm)} fair==ask: {int((abs(tm['fair'] - tm['ask']) < 1e-9).sum())}/{len(tm)}")
print(f"fs guardrail: consensus_main rows={len(cm)}; all side==NO: {bool((cm['side'] == 'NO').all())}; all market==tpm: {bool((cm['market'] == 'tpm').all())}")

print("DONE")
