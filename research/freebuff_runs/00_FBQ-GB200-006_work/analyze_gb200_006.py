import json, math
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
INP = ROOT / 'research/gb200_zero_miss/inputs'
OUT = ROOT / 'research/freebuff_runs/00_FBQ-GB200-006_work'
OUT.mkdir(parents=True, exist_ok=True)
RNG = np.random.default_rng(20261230)
B = 5000

k = pd.read_csv(INP / 'kalshi_legs_85_95.csv.gz')
u1 = k[k.sport == 'NBA'].copy()
u1['date'] = pd.to_datetime(u1['date']).dt.date
u1['spread_cents'] = u1['ask'] - u1['bid']
u1['game_id'] = u1['game']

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

u1 = add_folds(u1)
u2 = add_folds(u2)


def wilson(k_hits, n, z=1.96):
    if n <= 0:
        return (np.nan, np.nan)
    p = k_hits / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def make_cluster_bootstrap(df, cluster_col, B=B):
    clusters = df[cluster_col].dropna().unique()
    cidx = {c: i for i, c in enumerate(clusters)}
    G = len(clusters)
    row_cluster = df[cluster_col].map(cidx).values
    counts = RNG.multinomial(G, np.full(G, 1.0 / G), size=B)
    return clusters, cidx, row_cluster, counts, G


u1_boot_date = make_cluster_bootstrap(u1, 'date')
u1_boot_game = make_cluster_bootstrap(u1, 'game_id')
u2_boot_date = make_cluster_bootstrap(u2, 'date')
u2_boot_game = make_cluster_bootstrap(u2, 'game_key')


def boot_edge_arrays(mask, df, boot_obj):
    clusters, cidx, row_cluster, counts, G = boot_obj
    rows = np.where(mask.values)[0]
    if len(rows) == 0:
        return None
    rc = row_cluster[rows]
    n_c = np.bincount(rc, minlength=G).astype(float)
    h_c = np.bincount(rc, weights=df['hit'].values[rows].astype(float), minlength=G)
    p_c = np.bincount(rc, weights=df['__price'].values[rows].astype(float), minlength=G)
    nb = counts @ n_c
    with np.errstate(divide='ignore', invalid='ignore'):
        edge_b = (counts @ h_c) / nb - (counts @ p_c) / nb
    return edge_b[np.isfinite(edge_b)]


def p_two_from_boot(edge_b):
    if edge_b is None or len(edge_b) == 0:
        return np.nan, np.nan, np.nan
    p_neg = ((edge_b <= 0).sum() + 1) / (len(edge_b) + 1)
    p_pos = ((edge_b >= 0).sum() + 1) / (len(edge_b) + 1)
    return min(1.0, 2.0 * min(p_neg, p_pos)), p_neg, p_pos


def boot_p(mask, df, boot_obj):
    return p_two_from_boot(boot_edge_arrays(mask, df, boot_obj))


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


u1['__price'] = u1['ask'].astype(float)
u1['hit'] = u1['outcome_hit'].astype(int)
u2['__price'] = u2['price'].astype(float)
u2['hit'] = u2['hit'].astype(int)

sp = u1['stat_family']
props1 = sp.isin(['PTS', 'REB', 'AST', '3PM'])
wide1 = u1['spread_cents'] >= 0.0299
vwide1 = u1['spread_cents'] >= 0.0499
tight1 = u1['spread_cents'] <= 0.0101
qmin1 = u1['quote_minutes_before_start']

variants = []
def add_v(vid, universe, rule, mask, hold_mask=None, hold_note=''):
    variants.append(dict(id=vid, row_type='filter', universe=universe, rule=rule, mask=mask, hold_mask=hold_mask, hold_note=hold_note))

# ---- U1: real Kalshi 85-95c pregame universe, NBA ----
add_v('U1-01', 'U1', 'Spread game_team (alternate spreads)', sp.eq('Spread'), hold['mtype'].eq('spread'))
add_v('U1-02', 'U1', 'Total game_total', sp.eq('Total'), hold['mtype'].eq('total'))
add_v('U1-03', 'U1', 'All player props', props1, hold['is_prop'])
add_v('U1-04', 'U1', 'Player props NO', props1 & u1['leg_type'].eq('player_no'), hold['is_prop'] & hold['side'].eq('no'))
add_v('U1-05', 'U1', 'Player props YES', props1 & u1['leg_type'].eq('player_yes'), hold['is_prop'] & hold['side'].eq('yes'))
add_v('U1-06', 'U1', 'PTS player props', sp.eq('PTS'), hold['mtype'].eq('prop_pts'))
add_v('U1-07', 'U1', 'REB player props', sp.eq('REB'), hold['mtype'].eq('prop_reb'))
add_v('U1-08', 'U1', 'AST player props', sp.eq('AST'), hold['mtype'].eq('prop_ast'))
add_v('U1-09', 'U1', '3PM player props', sp.eq('3PM'), hold['mtype'].eq('prop_3pt'))
add_v('U1-10', 'U1', 'Wide quote spread >=3c', wide1, None, 'no bid/ask field in holdout')
add_v('U1-11', 'U1', 'Very wide quote >=5c', vwide1, None, 'no bid/ask field in holdout')
add_v('U1-12', 'U1', 'Tight quote <=1c', tight1, None, 'no bid/ask field in holdout')
add_v('U1-13', 'U1', 'Early quote >120m pregame (all mkt)', qmin1 > 120, hold['lead_h'] > 2.0, 'proxy: placed >2h pregame')
add_v('U1-14', 'U1', 'Very early quote >360m pregame (all mkt)', qmin1 > 360, hold['lead_h'] > 6.0, 'proxy: placed >6h pregame')
add_v('U1-15', 'U1', 'Late quote <=30m pregame (all mkt)', qmin1 <= 30, hold['lead_h'] <= 0.5, 'proxy: placed <=0.5h pregame')
add_v('U1-16', 'U1', 'Ask 0.85-0.90', (u1['ask'] >= 0.85) & (u1['ask'] < 0.90), (hold['price'] >= 0.85) & (hold['price'] < 0.90))
add_v('U1-17', 'U1', 'Ask 0.90-0.93', (u1['ask'] >= 0.90) & (u1['ask'] < 0.93), (hold['price'] >= 0.90) & (hold['price'] < 0.93))
add_v('U1-18', 'U1', 'Ask 0.93-0.95', (u1['ask'] >= 0.93) & (u1['ask'] <= 0.9501), (hold['price'] >= 0.93) & (hold['price'] <= 0.9501))
add_v('U1-19', 'U1', 'Spread & wide quote >=3c', sp.eq('Spread') & wide1, None, 'no bid/ask field in holdout')
add_v('U1-20', 'U1', 'Spread & early >120m', sp.eq('Spread') & (qmin1 > 120), hold['mtype'].eq('spread') & (hold['lead_h'] > 2.0), 'proxy: spread & placed >2h')
add_v('U1-21', 'U1', 'Spread & ask <0.90', sp.eq('Spread') & (u1['ask'] < 0.90), hold['mtype'].eq('spread') & (hold['price'] < 0.90))
add_v('U1-22', 'U1', 'Props & wide quote >=3c', props1 & wide1, None, 'no bid/ask field in holdout')
add_v('U1-23', 'U1', 'Total & early >120m', sp.eq('Total') & (qmin1 > 120), hold['mtype'].eq('total') & (hold['lead_h'] > 2.0), 'proxy: total & placed >2h')
add_v('U1-24', 'U1', '3PM props & ask <0.90', sp.eq('3PM') & (u1['ask'] < 0.90), hold['mtype'].eq('prop_3pt') & (hold['price'] < 0.90))
add_v('U1-25', 'U1', 'Total & late <=30m', sp.eq('Total') & (qmin1 <= 30), hold['mtype'].eq('total') & (hold['lead_h'] <= 0.5), 'proxy: total & placed <=0.5h')
add_v('U1-26', 'U1', 'Spread & late <=30m', sp.eq('Spread') & (qmin1 <= 30), hold['mtype'].eq('spread') & (hold['lead_h'] <= 0.5), 'proxy: spread & placed <=0.5h')
add_v('U1-27', 'U1', 'Total & very early >360m', sp.eq('Total') & (qmin1 > 360), hold['mtype'].eq('total') & (hold['lead_h'] > 6.0), 'proxy: total & placed >6h')
add_v('U1-28', 'U1', 'Spread & very early >360m', sp.eq('Spread') & (qmin1 > 360), hold['mtype'].eq('spread') & (hold['lead_h'] > 6.0), 'proxy: spread & placed >6h')

# ---- U2: real distinct ticket legs, pre-holdout, 0.80-0.95 price band ----
mt = u2['mtype']
add_v('U2-01', 'U2', 'Game-line contracts (spread/total/team_total/ML)', u2['is_game_line'], hold['is_game_line'])
add_v('U2-02', 'U2', 'Spread only', mt.eq('spread'), hold['mtype'].eq('spread'))
add_v('U2-03', 'U2', 'Total + team_total', mt.isin(['total', 'team_total']), hold['mtype'].isin(['total', 'team_total']))
add_v('U2-04', 'U2', 'All player props', u2['is_prop'], hold['is_prop'])
add_v('U2-05', 'U2', 'Core player props (PTS/REB/AST/3PT)', u2['is_core_prop'], hold['is_core_prop'])
add_v('U2-06', 'U2', 'Obscure props (PRA/STL/BLK/2D/3D/STOCK)', u2['is_obscure'], hold['is_obscure'])
add_v('U2-07', 'U2', 'prop_pts', mt.eq('prop_pts'), hold['mtype'].eq('prop_pts'))
add_v('U2-08', 'U2', 'prop_ast', mt.eq('prop_ast'), hold['mtype'].eq('prop_ast'))
add_v('U2-09', 'U2', 'prop_3pt', mt.eq('prop_3pt'), hold['mtype'].eq('prop_3pt'))
add_v('U2-10', 'U2', 'prop_reb', mt.eq('prop_reb'), hold['mtype'].eq('prop_reb'))
add_v('U2-11', 'U2', 'Live leg (placed after start)', u2['live'].eq(True), hold['live'].eq(True))
add_v('U2-12', 'U2', 'Protected (PROT) leg', u2['prot'].eq(True), hold['prot'].eq(True))
add_v('U2-13', 'U2', 'Early placement lead_h >8h', u2['lead_h'] > 8, hold['lead_h'] > 8)
add_v('U2-14', 'U2', 'Early placement lead_h >2h', u2['lead_h'] > 2, hold['lead_h'] > 2)
add_v('U2-15', 'U2', 'Late placement lead_h <=1h', u2['lead_h'] <= 1, hold['lead_h'] <= 1)
add_v('U2-16', 'U2', 'Large game spread abs_spread >=9', u2['abs_spread'] >= 9, hold['abs_spread'] >= 9)
add_v('U2-17', 'U2', 'Mid game spread abs_spread 6-9', (u2['abs_spread'] >= 6) & (u2['abs_spread'] < 9), (hold['abs_spread'] >= 6) & (hold['abs_spread'] < 9))
add_v('U2-18', 'U2', 'Price 0.80-0.85', (u2['price'] >= 0.80 - 1e-9) & (u2['price'] < 0.85), (hold['price'] >= 0.80 - 1e-9) & (hold['price'] < 0.85))
add_v('U2-19', 'U2', 'Price 0.85-0.90', (u2['price'] >= 0.85) & (u2['price'] < 0.90), (hold['price'] >= 0.85) & (hold['price'] < 0.90))
add_v('U2-20', 'U2', 'Price 0.90-0.95', (u2['price'] >= 0.90) & (u2['price'] <= 0.9501), (hold['price'] >= 0.90) & (hold['price'] <= 0.9501))
add_v('U2-21', 'U2', 'Model model_p <0.80 (disagrees with 80%+ price)', u2['model_p'].notna() & (u2['model_p'] < 0.80), hold['model_p'].notna() & (hold['model_p'] < 0.80))
add_v('U2-22', 'U2', 'Model model_p < price -0.03', u2['model_p'].notna() & ((u2['model_p'] - u2['price']) < -0.03), hold['model_p'].notna() & ((hold['model_p'] - hold['price']) < -0.03))

# ---- planned subset contrasts (edgeA - edgeB) ----
contrasts = [
    dict(id='C1', universe='U1', rule='Total early >120m minus Total late <=30m (edge diff)',
         mask_a=sp.eq('Total') & (qmin1 > 120), mask_b=sp.eq('Total') & (qmin1 <= 30)),
    dict(id='C2', universe='U1', rule='Spread early >120m minus Spread late <=30m (edge diff)',
         mask_a=sp.eq('Spread') & (qmin1 > 120), mask_b=sp.eq('Spread') & (qmin1 <= 30)),
    dict(id='C3', universe='U1', rule='Wide quote >=3c minus Tight quote <=1c (edge diff)',
         mask_a=wide1, mask_b=tight1),
]

rows = []
for v in variants:
    df = u1 if v['universe'] == 'U1' else u2
    boot_date = u1_boot_date if v['universe'] == 'U1' else u2_boot_date
    boot_game = u1_boot_game if v['universe'] == 'U1' else u2_boot_game
    mask = v['mask'].reindex(df.index).fillna(False).astype(bool)
    d = df[mask]
    n = len(d)
    hits = int(d['hit'].sum()) if n else 0
    hit = hits / n if n else np.nan
    price = d['__price'].mean() if n else np.nan
    edge = hit - price if n else np.nan
    wlo, whi = wilson(hits, n)
    p_game, _, _ = boot_p(mask, df, boot_game)
    p_date, _, _ = boot_p(mask, df, boot_date)
    p_cons = np.nanmax([p_game, p_date]) if n else 1.0
    f_edges, f_ns = [], []
    for f in range(4):
        fd = df[mask & df['fold'].eq(f)]
        if len(fd) == 0:
            f_edges.append(np.nan); f_ns.append(0)
        else:
            f_edges.append(float(fd['hit'].mean() - fd['__price'].mean()))
            f_ns.append(int(len(fd)))
    nonempty = sum(1 for x in f_ns if x > 0)
    if n >= 20 and nonempty >= 2:
        sign = 1 if edge > 0 else -1
        same = sum(1 for e in f_edges if np.isfinite(e) and ((e > 0 and sign > 0) or (e < 0 and sign < 0)))
        fold_stable = (same >= max(3, nonempty - 1)) and (same >= 3)
        fold_str = f"{same}/{nonempty} {'neg' if sign < 0 else 'pos'}"
    else:
        fold_stable = False; fold_str = 'n/a'
    hn = hhits = hprice = hedge = hlo = hhi = np.nan
    if v['hold_mask'] is not None:
        hm = v['hold_mask'].reindex(hold.index).fillna(False).astype(bool).values
        hd = hold[hm]
        hn = len(hd)
        if hn:
            hhits = int(hd['hit'].sum())
            hprice = float(hd['price'].mean())
            hedge = hhits / hn - hprice
            hlo, hhi = wilson(hhits, hn)
    rows.append(dict(
        row_type='filter', variant_id=v['id'], universe=v['universe'], sport='NBA', rule=v['rule'],
        disc_n=n, disc_hits=hits, disc_hit=hit, disc_price=price, disc_edge=edge,
        disc_games=int(d['game'].nunique() if v['universe'] == 'U1' else d['game_key'].nunique()) if n else 0,
        disc_dates=int(d['date'].nunique()) if n else 0,
        wilson_lo=wlo, wilson_hi=whi, p_game=p_game, p_date=p_date, p_cons=p_cons,
        fold_edges=';'.join('' if not np.isfinite(x) else f"{x:+.4f}" for x in f_edges),
        fold_ns=';'.join(str(x) for x in f_ns), fold_stability=fold_str, fold_stable=bool(fold_stable),
        holdout_n=hn if np.isfinite(hn) else None, holdout_hits=hhits if np.isfinite(hn) else None,
        holdout_hit=(hhits / hn) if (np.isfinite(hn) and hn > 0) else np.nan,
        holdout_price=hprice, holdout_edge=hedge, holdout_wilson_lo=hlo, holdout_wilson_hi=hhi,
        holdout_note=v['hold_note'],
    ))

for c in contrasts:
    df = u1 if c['universe'] == 'U1' else u2
    ma = c['mask_a'].reindex(df.index).fillna(False).astype(bool)
    mb = c['mask_b'].reindex(df.index).fillna(False).astype(bool)
    da, db = df[ma], df[mb]
    ea = da['hit'].mean() - da['__price'].mean() if len(da) else np.nan
    eb = db['hit'].mean() - db['__price'].mean() if len(db) else np.nan
    diff = ea - eb
    pvals = {}
    for label, boot_obj in ([('game', u1_boot_game), ('date', u1_boot_date)] if c['universe'] == 'U1' else [('game', u2_boot_game), ('date', u2_boot_date)]):
        aa = boot_edge_arrays(ma, df, boot_obj)
        bb = boot_edge_arrays(mb, df, boot_obj)
        if aa is None or bb is None:
            pvals[label] = np.nan
        else:
            # same bootstrap draw order; pair by position before finite filtering
            # recompute aligned finite pairs
            # boot_edge_arrays filtered independently, so align by rerunning below
            pvals[label] = np.nan
    # aligned contrast bootstrap
    def contrast_p(boot_obj, ma, mb, df):
        clusters, cidx, row_cluster, counts, G = boot_obj
        out = []
        for m in (ma, mb):
            rows_ = np.where(m.values)[0]
            rc = row_cluster[rows_]
            n_c = np.bincount(rc, minlength=G).astype(float)
            h_c = np.bincount(rc, weights=df['hit'].values[rows_].astype(float), minlength=G)
            p_c = np.bincount(rc, weights=df['__price'].values[rows_].astype(float), minlength=G)
            nb = counts @ n_c
            with np.errstate(divide='ignore', invalid='ignore'):
                out.append((counts @ h_c) / nb - (counts @ p_c) / nb)
        d = out[0] - out[1]
        d = d[np.isfinite(d)]
        return p_two_from_boot(d)[0] if len(d) else np.nan
    p_game = contrast_p(u1_boot_game if c['universe'] == 'U1' else u2_boot_game, ma, mb, df)
    p_date = contrast_p(u1_boot_date if c['universe'] == 'U1' else u2_boot_date, ma, mb, df)
    p_cons = np.nanmax([p_game, p_date]) if np.isfinite(p_game) and np.isfinite(p_date) else 1.0
    f_diffs, f_ns = [], []
    for f in range(4):
        dfa = df[ma & df['fold'].eq(f)]; dfb = df[mb & df['fold'].eq(f)]
        if len(dfa) and len(dfb):
            f_diffs.append(float((dfa['hit'].mean() - dfa['__price'].mean()) - (dfb['hit'].mean() - dfb['__price'].mean())))
            f_ns.append(int(len(dfa) + len(dfb)))
        else:
            f_diffs.append(np.nan); f_ns.append(0)
    nonempty = sum(1 for x in f_ns if x > 0)
    if nonempty >= 3:
        sign = 1 if diff > 0 else -1
        same = sum(1 for e in f_diffs if np.isfinite(e) and ((e > 0 and sign > 0) or (e < 0 and sign < 0)))
        fold_str = f"{same}/{nonempty} {'pos' if sign > 0 else 'neg'} diff"
        fold_stable = same >= 3
    else:
        fold_str = 'n/a'; fold_stable = False
    rows.append(dict(
        row_type='contrast', variant_id=c['id'], universe=c['universe'], sport='NBA', rule=c['rule'],
        disc_n=len(da) + len(db), disc_hits=np.nan, disc_hit=np.nan, disc_price=np.nan, disc_edge=diff,
        disc_games=int(pd.concat([da, db])['game'].nunique() if c['universe'] == 'U1' else pd.concat([da, db])['game_key'].nunique()),
        disc_dates=int(pd.concat([da, db])['date'].nunique()),
        wilson_lo=np.nan, wilson_hi=np.nan, p_game=p_game, p_date=p_date, p_cons=p_cons,
        fold_edges=';'.join('' if not np.isfinite(x) else f"{x:+.4f}" for x in f_diffs),
        fold_ns=';'.join(str(x) for x in f_ns), fold_stability=fold_str, fold_stable=bool(fold_stable),
        holdout_n=None, holdout_hits=None, holdout_hit=np.nan, holdout_price=np.nan, holdout_edge=np.nan,
        holdout_wilson_lo=np.nan, holdout_wilson_hi=np.nan, holdout_note='contrast not scored on holdout',
    ))

led = pd.DataFrame(rows)
led['bh_q'] = bh_qvalues(led['p_cons'].values)
led['bh_q_game'] = bh_qvalues(led['p_game'].values)
led['bh_q_date'] = bh_qvalues(led['p_date'].values)
led['bh_q10_pass'] = led['bh_q'] <= 0.10
led['bh_q10_pass_game'] = led['bh_q_game'] <= 0.10
led['bh_q10_pass_date'] = led['bh_q_date'] <= 0.10
V = len(led)
led['bonferroni_05_pass'] = led['p_cons'] <= (0.05 / V)
led['bonferroni_10_pass'] = led['p_cons'] <= (0.10 / V)
led['direction'] = np.where(led['disc_edge'] < 0, 'avoid', 'prefer')

def verdict(row):
    if row['row_type'] != 'filter':
        return 'N/A (contrast)'
    if row['disc_n'] < 20:
        return 'INCONCLUSIVE'
    disc_ok = bool(row['bh_q10_pass']) and bool(row['fold_stable'])
    if not disc_ok:
        return 'NOT CONFIRMED'
    if row['holdout_n'] is None or pd.isna(row['holdout_n']) or row['holdout_n'] < 20:
        return 'INCONCLUSIVE'
    if not np.isfinite(row['holdout_edge']):
        return 'INCONCLUSIVE'
    same = (row['holdout_edge'] < 0) == (row['disc_edge'] < 0)
    if same and abs(row['holdout_edge']) > 1e-12:
        return 'CONFIRMED'
    return 'NOT CONFIRMED'

led['verdict'] = led.apply(verdict, axis=1)
led.to_csv(OUT / 'gb200_006_variant_ledger.csv', index=False)

filters = led[led.row_type == 'filter']
summary = {
    'universe_counts': {
        'U1_kalshi_NBA_85_95': {'n': int(len(u1)), 'dates': int(u1['date'].nunique()), 'games': int(u1['game_id'].nunique()),
                                 'hit': float(u1['hit'].mean()), 'ask': float(u1['ask'].mean())},
        'U2_real_distinct_NBA_preholdout_80_95': {'n': int(len(u2)), 'dates': int(u2['date'].nunique()), 'games': int(u2['game_key'].nunique()),
                                                  'hit': float(u2['hit'].mean()), 'price': float(u2['price'].mean())},
        'U2_holdout_NBA_80_95': {'n': int(len(hold)), 'dates': int(hold['date'].nunique()), 'games': int(hold['game_key'].nunique()),
                                 'hit': float(hold['hit'].mean()), 'price': float(hold['price'].mean())},
    },
    'variant_count_total_tests': int(V),
    'filter_variant_count': int((led.row_type == 'filter').sum()),
    'contrast_count': int((led.row_type == 'contrast').sum()),
    'variant_count_U1_filters': int(((led.row_type == 'filter') & (led.universe == 'U1')).sum()),
    'variant_count_U2_filters': int(((led.row_type == 'filter') & (led.universe == 'U2')).sum()),
    'bh_q10_passed_total': int(led['bh_q10_pass'].sum()),
    'bh_q10_passed_filters': int(filters['bh_q10_pass'].sum()),
    'bonferroni_05_passed_total': int(led['bonferroni_05_pass'].sum()),
    'bonferroni_10_passed_total': int(led['bonferroni_10_pass'].sum()),
    'bootstrap_replicates': B,
    'verdict_counts': filters['verdict'].value_counts().to_dict(),
}
(OUT / 'gb200_006_summary.json').write_text(json.dumps(summary, indent=2, default=str))

cols = ['variant_id','row_type','universe','rule','disc_n','disc_hit','disc_price','disc_edge','fold_stability','fold_stable','p_game','p_date','p_cons','bh_q','bh_q10_pass','bonferroni_05_pass','holdout_n','holdout_hit','holdout_price','holdout_edge','verdict']
print(json.dumps(summary, indent=2, default=str))
print(led[cols].to_string(index=False, float_format=lambda x: f'{x:.4f}'))
