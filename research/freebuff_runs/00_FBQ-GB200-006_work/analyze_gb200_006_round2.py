import json, math, re
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
INP = ROOT / 'research/gb200_zero_miss/inputs'
OUT = ROOT / 'research/freebuff_runs/00_FBQ-GB200-006_work'
OUT.mkdir(parents=True, exist_ok=True)
RNG = np.random.default_rng(20261231)
B = 5000

k = pd.read_csv(INP / 'kalshi_legs_85_95.csv.gz')
u1 = k[k.sport == 'NBA'].copy()
u1['date'] = pd.to_datetime(u1['date']).dt.date
u1['spread_cents'] = u1['ask'] - u1['bid']
u1['game_id'] = u1['game']
u1['__price'] = u1['ask'].astype(float)
u1['hit'] = u1['outcome_hit'].astype(int)

r = pd.read_parquet(INP / 'real_distinct_legs.parquet')
r = r[r.sport == 'nba'].copy()
r['date'] = pd.to_datetime(r['placed_date']).dt.date
r['is_prop'] = r['mtype'].str.startswith('prop_')
r['is_game_line'] = r['mtype'].isin(['spread', 'total', 'team_total', 'moneyline'])
band = (r['price'] >= 0.80 - 1e-9) & (r['price'] <= 0.95 + 1e-9)
u2 = r[(r.is_holdout == 0) & band].copy()
hold = r[(r.is_holdout == 1) & band].copy()
u2['__price'] = u2['price'].astype(float)
u2['hit'] = u2['hit'].astype(int)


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


def wilson(hits, n, z=1.96):
    if n <= 0:
        return (np.nan, np.nan)
    p = hits / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def make_cluster_bootstrap(df, cluster_col):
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


def boot_p(mask, df, boot_obj):
    eb = boot_edge_arrays(mask, df, boot_obj)
    if eb is None or len(eb) == 0:
        return np.nan
    p_neg = ((eb <= 0).sum() + 1) / (len(eb) + 1)
    p_pos = ((eb >= 0).sum() + 1) / (len(eb) + 1)
    return min(1.0, 2.0 * min(p_neg, p_pos))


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


# ---------------- Feature engineering (U1, discovery only) ----------------
sp = u1['stat_family']
qmin = u1['quote_minutes_before_start']
wide = u1['spread_cents'] >= 0.0299
tight = u1['spread_cents'] <= 0.0101
early = qmin > 120
late = qmin <= 30

# Spread: KXNBASPREAD-...-<TEAM><MARGIN>
sp_mask = sp.eq('Spread')
sp_ex = u1.loc[sp_mask, 'kalshi_ticker'].str.extract(r'-([A-Z]{3})(\d+(?:\.\d+)?)$')
u1['sp_team'] = pd.Series(pd.NA, index=u1.index, dtype='object')
u1['sp_line'] = np.nan
u1.loc[sp_mask, 'sp_team'] = sp_ex[0].astype(str).values
u1.loc[sp_mask, 'sp_line'] = sp_ex[1].astype(float).values
u1['sp_anchor'] = u1.groupby(['game_id', 'sp_team'])['sp_line'].transform('min')
u1['sp_depth'] = u1['sp_line'] - u1['sp_anchor']
fav = u1.loc[sp_mask].groupby('game_id').apply(
    lambda d: d.loc[d['sp_anchor'].idxmin(), 'sp_team'] if len(d) else None, include_groups=False
)
u1['sp_fav_team'] = u1['game_id'].map(fav)
u1['sp_is_favorite'] = sp_mask & u1['sp_team'].eq(u1['sp_fav_team'])
u1['sp_is_underdog'] = sp_mask & ~u1['sp_is_favorite']

# Total: KXNBATOTAL-...-<LINE>; anchor = line of cheapest 85c YES (over) contract
tot_mask = sp.eq('Total')
u1['tot_line'] = np.nan
u1.loc[tot_mask, 'tot_line'] = u1.loc[tot_mask, 'kalshi_ticker'].str.extract(r'-(\d+(?:\.\d+)?)$')[0].astype(float).values
tot_anchor = u1.loc[tot_mask & u1['side'].eq('yes')].groupby('game_id').apply(
    lambda d: d.loc[d['ask'].idxmin(), 'tot_line'] if len(d) else np.nan, include_groups=False
)
u1['tot_center'] = u1['game_id'].map(tot_anchor)
u1['tot_above'] = tot_mask & (u1['tot_line'] > u1['tot_center'])
u1['tot_below'] = tot_mask & (u1['tot_line'] < u1['tot_center'])
u1['tot_at_center'] = tot_mask & (u1['tot_line'] == u1['tot_center'])
u1['tot_dist'] = (u1['tot_line'] - u1['tot_center']).abs()

# Player props: terminal numeric threshold; tail = lowest-line YES (safe over) or highest-line NO (safe under)
prop_mask = sp.isin(['PTS', 'REB', 'AST', '3PM'])
u1['prop_line'] = np.nan
u1.loc[prop_mask, 'prop_line'] = u1.loc[prop_mask, 'kalshi_ticker'].str.extract(r'-(\d+(?:\.\d+)?)$')[0].astype(float).values
u1['prop_grp'] = u1['game_id'].astype(str) + '|' + u1['player'].astype(str) + '|' + u1['stat_family'].astype(str)
p_yes_min = u1.loc[prop_mask & u1['side'].eq('yes')].groupby('prop_grp')['prop_line'].min()
p_no_max = u1.loc[prop_mask & u1['side'].eq('no')].groupby('prop_grp')['prop_line'].max()
u1['p_yes_min'] = u1['prop_grp'].map(p_yes_min)
u1['p_no_max'] = u1['prop_grp'].map(p_no_max)
u1['prop_low_yes'] = prop_mask & u1['side'].eq('yes') & u1['prop_line'].eq(u1['p_yes_min'])
u1['prop_high_no'] = prop_mask & u1['side'].eq('no') & u1['prop_line'].eq(u1['p_no_max'])
u1['prop_extreme'] = u1['prop_low_yes'] | u1['prop_high_no']
u1['prop_interior'] = prop_mask & ~u1['prop_extreme']

# ---------------- Frozen variant list (defined before any results/holdout) ----------------
variants = []
contrasts = []


def add_v(vid, universe, rule, mask, hold_mask=None, hold_note=''):
    variants.append(dict(id=vid, universe=universe, rule=rule, mask=mask, hold_mask=hold_mask, hold_note=hold_note))


def hmt(m):
    return hold['mtype'].eq(m)


hprop = hold['is_prop']
hside_no = hold['side'].eq('no')
hside_yes = hold['side'].eq('yes')
hlead_gt2 = hold['lead_h'] > 2.0
hlead_le05 = hold['lead_h'] <= 0.5

# Spread ladder / wide-margin sub-market
add_v('R2-01', 'U1', 'Spread ladder anchor (depth=0)', sp_mask & u1['sp_depth'].eq(0), hmt('spread'))
add_v('R2-02', 'U1', 'Spread deep alternate depth>=4', sp_mask & (u1['sp_depth'] >= 4), hmt('spread'))
add_v('R2-03', 'U1', 'Spread very deep alternate depth>=8', sp_mask & (u1['sp_depth'] >= 8), hmt('spread'))
add_v('R2-04', 'U1', 'Spread shallow depth<=2', sp_mask & (u1['sp_depth'] <= 2), hmt('spread'))
add_v('R2-05', 'U1', 'Spread wide margin line>=20', sp_mask & (u1['sp_line'] >= 20), hmt('spread'))
add_v('R2-06', 'U1', 'Spread extreme margin line>=25', sp_mask & (u1['sp_line'] >= 25), hmt('spread'))
add_v('R2-07', 'U1', 'Spread tight margin line<=15', sp_mask & (u1['sp_line'] <= 15), hmt('spread'))
add_v('R2-08', 'U1', 'Spread favorite side', u1['sp_is_favorite'], hmt('spread'))
add_v('R2-09', 'U1', 'Spread underdog side', u1['sp_is_underdog'], hmt('spread'))
add_v('R2-10', 'U1', 'Spread deep depth>=4 & early >120m', sp_mask & (u1['sp_depth'] >= 4) & early,
      hmt('spread') & hlead_gt2, 'proxy: spread & placed >2h')
add_v('R2-11', 'U1', 'Spread deep depth>=4 & late <=30m', sp_mask & (u1['sp_depth'] >= 4) & late,
      hmt('spread') & hlead_le05, 'proxy: spread & placed <=0.5h')
add_v('R2-12', 'U1', 'Spread anchor depth=0 & wide quote >=3c', sp_mask & u1['sp_depth'].eq(0) & wide,
      None, 'no bid/ask in holdout')

# Total ladder / timing
add_v('R2-13', 'U1', 'Total OVER (side=yes)', tot_mask & u1['side'].eq('yes'),
      hold['mtype'].isin(['total', 'team_total']) & hside_yes)
add_v('R2-14', 'U1', 'Total UNDER (side=no)', tot_mask & u1['side'].eq('no'),
      hold['mtype'].isin(['total', 'team_total']) & hside_no)
add_v('R2-15', 'U1', 'Total above center (high over)', u1['tot_above'],
      hold['mtype'].isin(['total', 'team_total']) & hside_yes)
add_v('R2-16', 'U1', 'Total below center (high under)', u1['tot_below'],
      hold['mtype'].isin(['total', 'team_total']) & hside_no)
add_v('R2-17', 'U1', 'Total far from center >=8pts', tot_mask & (u1['tot_dist'] >= 8),
      hold['mtype'].isin(['total', 'team_total']))
add_v('R2-18', 'U1', 'Total early >120m & OVER', tot_mask & early & u1['side'].eq('yes'),
      hold['mtype'].isin(['total', 'team_total']) & hside_yes & hlead_gt2, 'proxy: placed >2h')
add_v('R2-19', 'U1', 'Total early >120m & UNDER', tot_mask & early & u1['side'].eq('no'),
      hold['mtype'].isin(['total', 'team_total']) & hside_no & hlead_gt2, 'proxy: placed >2h')
add_v('R2-20', 'U1', 'Total late <=30m & OVER', tot_mask & late & u1['side'].eq('yes'),
      hold['mtype'].isin(['total', 'team_total']) & hside_yes & hlead_le05, 'proxy: placed <=0.5h')
add_v('R2-21', 'U1', 'Total late <=30m & UNDER', tot_mask & late & u1['side'].eq('no'),
      hold['mtype'].isin(['total', 'team_total']) & hside_no & hlead_le05, 'proxy: placed <=0.5h')
add_v('R2-22', 'U1', 'Total early >120m & wide quote >=3c', tot_mask & early & wide,
      None, 'no bid/ask in holdout')

# Player prop tails / liquidity / YES-NO / family-side
add_v('R2-23', 'U1', 'All player props NO', prop_mask & u1['side'].eq('no'), hprop & hside_no)
add_v('R2-24', 'U1', 'All player props YES', prop_mask & u1['side'].eq('yes'), hprop & hside_yes)
add_v('R2-25', 'U1', 'Prop lowest-line YES (over tail)', u1['prop_low_yes'], None, 'no line field in holdout')
add_v('R2-26', 'U1', 'Prop highest-line NO (under tail)', u1['prop_high_no'], None, 'no line field in holdout')
add_v('R2-27', 'U1', 'Prop extreme tail (lowest YES or highest NO)', u1['prop_extreme'], None, 'no line field in holdout')
add_v('R2-28', 'U1', 'Prop interior (non-tail)', u1['prop_interior'], None, 'no line field in holdout')
add_v('R2-29', 'U1', 'All player props wide quote >=3c', prop_mask & wide, None, 'no bid/ask in holdout')
add_v('R2-30', 'U1', 'All player props tight quote <=1c', prop_mask & tight, None, 'no bid/ask in holdout')
add_v('R2-31', 'U1', 'Props late <=30m & NO', prop_mask & late & u1['side'].eq('no'),
      hprop & hside_no & hlead_le05, 'proxy: placed <=0.5h')
add_v('R2-32', 'U1', 'Props late <=30m & YES', prop_mask & late & u1['side'].eq('yes'),
      hprop & hside_yes & hlead_le05, 'proxy: placed <=0.5h')
for i, (fam, mt) in enumerate([('3PM', 'prop_3pt'), ('REB', 'prop_reb'), ('PTS', 'prop_pts'), ('AST', 'prop_ast')], start=33):
    add_v(f'R2-{i}', 'U1', f'{fam} YES (over)', sp.eq(fam) & u1['side'].eq('yes'), hmt(mt) & hside_yes)
    add_v(f'R2-{i+4}', 'U1', f'{fam} NO (under)', sp.eq(fam) & u1['side'].eq('no'), hmt(mt) & hside_no)

# U2 sub-market features on real ticket legs
add_v('R2-U2-01', 'U2', 'All ticket legs side=no', u2['side'].eq('no'), hold['side'].eq('no'))
add_v('R2-U2-02', 'U2', 'All ticket legs side=yes', u2['side'].eq('yes'), hold['side'].eq('yes'))
add_v('R2-U2-03', 'U2', 'Wide game spread abs_spread>=14', u2['abs_spread'] >= 14, hold['abs_spread'] >= 14)
add_v('R2-U2-04', 'U2', 'Tight game spread abs_spread<=4', u2['abs_spread'] <= 4, hold['abs_spread'] <= 4)
add_v('R2-U2-05', 'U2', 'Wide spread>=9 & side=no', (u2['abs_spread'] >= 9) & u2['side'].eq('no'),
      (hold['abs_spread'] >= 9) & hold['side'].eq('no'))
add_v('R2-U2-06', 'U2', 'Home team legs', u2['home_away'].eq('home'), hold['home_away'].eq('home'))
add_v('R2-U2-07', 'U2', 'Away team legs', u2['home_away'].eq('away'), hold['home_away'].eq('away'))
add_v('R2-U2-08', 'U2', 'Rest days>=2', u2['rest_days'] >= 2, hold['rest_days'] >= 2)
add_v('R2-U2-09', 'U2', 'Back-to-back (b2b=True)', u2['b2b'].eq(True), hold['b2b'].eq(True))
add_v('R2-U2-10', 'U2', 'Opponent back-to-back', u2['opp_b2b'].eq(True), hold['opp_b2b'].eq(True))
add_v('R2-U2-11', 'U2', 'Role-locked starter base_start_rate_l10>=0.8',
      u2['base_start_rate_l10'] >= 0.8, hold['base_start_rate_l10'] >= 0.8)
add_v('R2-U2-12', 'U2', 'High-minute base_l5_min>=28', u2['base_l5_min'] >= 28, hold['base_l5_min'] >= 28)
add_v('R2-U2-13', 'U2', 'Props & side=no', u2['is_prop'] & u2['side'].eq('no'), hprop & hside_no)
add_v('R2-U2-14', 'U2', 'Props & side=yes', u2['is_prop'] & u2['side'].eq('yes'), hprop & hside_yes)
add_v('R2-U2-15', 'U2', 'Totals early placement lead_h>2h',
      u2['mtype'].isin(['total', 'team_total']) & (u2['lead_h'] > 2),
      hold['mtype'].isin(['total', 'team_total']) & (hold['lead_h'] > 2))
add_v('R2-U2-16', 'U2', 'Totals late placement lead_h<=0.5h',
      u2['mtype'].isin(['total', 'team_total']) & (u2['lead_h'] <= 0.5),
      hold['mtype'].isin(['total', 'team_total']) & (hold['lead_h'] <= 0.5))

contrasts = [
    dict(id='R2-C1', universe='U1', rule='Spread depth>=4 minus depth=0 (edge diff)',
         mask_a=sp_mask & (u1['sp_depth'] >= 4), mask_b=sp_mask & u1['sp_depth'].eq(0)),
    dict(id='R2-C2', universe='U1', rule='Total early OVER minus late OVER (edge diff)',
         mask_a=tot_mask & early & u1['side'].eq('yes'), mask_b=tot_mask & late & u1['side'].eq('yes')),
    dict(id='R2-C3', universe='U1', rule='Total early UNDER minus late UNDER (edge diff)',
         mask_a=tot_mask & early & u1['side'].eq('no'), mask_b=tot_mask & late & u1['side'].eq('no')),
    dict(id='R2-C4', universe='U1', rule='Prop extreme tail minus interior (edge diff)',
         mask_a=u1['prop_extreme'], mask_b=u1['prop_interior']),
    dict(id='R2-C5', universe='U1', rule='Wide quote>=3c minus tight<=1c among props (edge diff)',
         mask_a=prop_mask & wide, mask_b=prop_mask & tight),
]

prior = pd.read_csv(OUT / 'gb200_006_variant_ledger.csv')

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
    p_game = boot_p(mask, df, boot_game)
    p_date = boot_p(mask, df, boot_date)
    p_cons = np.nanmax([p_game, p_date]) if n else 1.0
    f_edges, f_ns = [], []
    for f in range(4):
        fd = df[mask & df['fold'].eq(f)]
        f_edges.append(float(fd['hit'].mean() - fd['__price'].mean()) if len(fd) else np.nan)
        f_ns.append(int(len(fd)))
    nonempty = sum(1 for x in f_ns if x > 0)
    if n >= 20 and nonempty >= 2:
        sign = 1 if edge > 0 else -1
        same = sum(1 for e in f_edges if np.isfinite(e) and ((e > 0 and sign > 0) or (e < 0 and sign < 0)))
        fold_stable = (same >= max(3, nonempty - 1)) and (same >= 3)
        fold_str = f"{same}/{nonempty} {'neg' if sign < 0 else 'pos'}"
    else:
        fold_stable = False
        fold_str = 'n/a'
    hn = hhits = hprice = hedge = hlo = hhi = np.nan
    hm = v['hold_mask']
    if hm is not None:
        hmask = hm.reindex(hold.index).fillna(False).astype(bool).values
        hd = hold[hmask]
        hn = len(hd)
        if hn:
            hhits = int(hd['hit'].sum())
            hprice = float(hd['price'].mean())
            hedge = hhits / hn - hprice
            hlo, hhi = wilson(hhits, hn)
    rows.append(dict(
        row_type='filter', variant_id=v['id'], universe=v['universe'], sport='NBA', rule=v['rule'],
        disc_n=n, disc_hits=hits, disc_hit=hit, disc_price=price, disc_edge=edge,
        disc_games=int(d['game_id'].nunique() if v['universe'] == 'U1' else d['game_key'].nunique()) if n else 0,
        disc_dates=int(d['date'].nunique()) if n else 0,
        wilson_lo=wlo, wilson_hi=whi, p_game=p_game, p_date=p_date, p_cons=p_cons,
        fold_edges=';'.join(f'{e:+.4f}' if np.isfinite(e) else 'nan' for e in f_edges),
        fold_ns=';'.join(str(x) for x in f_ns), fold_stability=fold_str, fold_stable=fold_stable,
        holdout_n=hn, holdout_hits=hhits, holdout_hit=hhits / hn if hn else np.nan,
        holdout_price=hprice, holdout_edge=hedge,
        holdout_wilson_lo=hlo, holdout_wilson_hi=hhi, holdout_note=v['hold_note'],
    ))

for c in contrasts:
    df = u1
    bd, bg = u1_boot_date, u1_boot_game
    ma = c['mask_a'].reindex(df.index).fillna(False).astype(bool)
    mb = c['mask_b'].reindex(df.index).fillna(False).astype(bool)
    ea = boot_edge_arrays(ma, df, bg) - boot_edge_arrays(mb, df, bg)
    ed = boot_edge_arrays(ma, df, bd) - boot_edge_arrays(mb, df, bd)
    pg = min(1.0, 2.0 * min(((ea <= 0).sum() + 1) / (len(ea) + 1), ((ea >= 0).sum() + 1) / (len(ea) + 1)))
    pd_ = min(1.0, 2.0 * min(((ed <= 0).sum() + 1) / (len(ed) + 1), ((ed >= 0).sum() + 1) / (len(ed) + 1)))
    da, db = df[ma], df[mb]
    edge_a = float(da['hit'].mean() - da['__price'].mean())
    edge_b = float(db['hit'].mean() - db['__price'].mean())
    fe, fn = [], []
    for f in range(4):
        fa, fb = ma & df['fold'].eq(f), mb & df['fold'].eq(f)
        if fa.sum() and fb.sum():
            fe.append(float(df.loc[fa, 'hit'].mean() - df.loc[fa, '__price'].mean()) -
                      float(df.loc[fb, 'hit'].mean() - df.loc[fb, '__price'].mean()))
            fn.append(int(fa.sum()))
        else:
            fe.append(np.nan); fn.append(0)
    ne = sum(1 for x in fn if x > 0)
    sign = 1 if (edge_a - edge_b) > 0 else -1
    same = sum(1 for e in fe if np.isfinite(e) and ((e > 0 and sign > 0) or (e < 0 and sign < 0)))
    rows.append(dict(
        row_type='contrast', variant_id=c['id'], universe='U1', sport='NBA', rule=c['rule'],
        disc_n=int(ma.sum()), disc_hits=np.nan, disc_hit=np.nan, disc_price=np.nan,
        disc_edge=edge_a - edge_b, disc_games=int(da['game_id'].nunique()), disc_dates=int(da['date'].nunique()),
        wilson_lo=np.nan, wilson_hi=np.nan, p_game=pg, p_date=pd_, p_cons=max(pg, pd_),
        fold_edges=';'.join(f'{e:+.4f}' if np.isfinite(e) else 'nan' for e in fe),
        fold_ns=';'.join(str(x) for x in fn), fold_stability=f'{same}/{ne} {"neg" if sign < 0 else "pos"}',
        fold_stable=same >= max(3, ne - 1) and same >= 3,
        holdout_n=np.nan, holdout_hits=np.nan, holdout_hit=np.nan, holdout_price=np.nan,
        holdout_edge=np.nan, holdout_wilson_lo=np.nan, holdout_wilson_hi=np.nan, holdout_note='contrast',
    ))

new = pd.DataFrame(rows)
combined = pd.concat([prior, new], ignore_index=True)

# Multiple testing over the full lane family (prior 53 + round-2 59 = 112)
for col, qcol in [('p_cons', 'bh_q'), ('p_game', 'bh_q_game'), ('p_date', 'bh_q_date')]:
    combined[qcol] = bh_qvalues(combined[col].values)
combined['bh_q10_pass'] = combined['bh_q'] <= 0.10
combined['bh_q10_pass_game'] = combined['bh_q_game'] <= 0.10
combined['bh_q10_pass_date'] = combined['bh_q_date'] <= 0.10
m_tests = len(combined)
combined['bonferroni_05_pass'] = combined['p_cons'] <= 0.05 / m_tests
combined['bonferroni_10_pass'] = combined['p_cons'] <= 0.10 / m_tests

# Verdict (same fixed rule as round 1, applied to round-2 rows only)
def verdict(row):
    disc_pass = row['bh_q10_pass'] and bool(row['fold_stable'])
    hn = row['holdout_n']
    if not disc_pass:
        return 'NOT CONFIRMED'
    if pd.isna(hn) or hn < 20:
        return 'INCONCLUSIVE'
    if np.isfinite(row['holdout_edge']) and np.isfinite(row['disc_edge']) and (row['holdout_edge'] * row['disc_edge'] > 0):
        return 'CONFIRMED'
    return 'NOT CONFIRMED'

new_idx = combined['variant_id'].str.startswith('R2-')
combined.loc[new_idx, 'verdict'] = combined.loc[new_idx].apply(verdict, axis=1)
combined.loc[new_idx, 'direction'] = np.where(
    combined.loc[new_idx, 'disc_edge'] > 0, 'keep', 'avoid')

combined.to_csv(OUT / 'gb200_006_round2_variant_ledger.csv', index=False)

summary = dict(
    round1_tests=int(len(prior)), round2_new_tests=int(len(new)),
    round2_filters=int((new.row_type == 'filter').sum()), round2_contrasts=int((new.row_type == 'contrast').sum()),
    combined_tests=m_tests,
    bonferroni_alpha_05=0.05 / m_tests,
    round2_bh_q10_pass=int(combined.loc[new_idx, 'bh_q10_pass'].sum()),
    combined_bh_q10_pass=int(combined['bh_q10_pass'].sum()),
    combined_bonferroni_05_pass=int(combined['bonferroni_05_pass'].sum()),
    round2_verdicts=combined.loc[new_idx, 'verdict'].value_counts().to_dict(),
    holdout_n=int(len(hold)),
)
(OUT / 'gb200_006_round2_summary.json').write_text(json.dumps(summary, indent=2))

cols = ['variant_id', 'rule', 'disc_n', 'disc_hit', 'disc_price', 'disc_edge', 'fold_stability',
        'holdout_n', 'holdout_hit', 'holdout_price', 'holdout_edge', 'p_game', 'p_date', 'p_cons',
        'bh_q', 'verdict']
with open(OUT / 'gb200_006_round2_stdout.txt', 'w') as f:
    f.write(json.dumps(summary, indent=2) + '\n\n')
    f.write(combined.loc[new_idx, cols].to_string(index=False) + '\n')
    f.write('\n=== ALL BH q<=0.10 (combined family) ===\n')
    f.write(combined.loc[combined['bh_q10_pass'], cols].to_string(index=False) + '\n')
print(json.dumps(summary, indent=2))
