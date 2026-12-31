#!/usr/bin/env python3
"""GB200-010-R2 (NHL B_nearlocks refill pass 2): red-team prior candidates.

Discovery-only red-team of GB200-010 frozen candidates plus independent
NHL 85-95c Kalshi real-ask and fs_parlay real-vig checks.
No holdout outcomes are read or used for selection here.
"""
import json, math, re
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
IN = ROOT / 'research/gb200_zero_miss/inputs'
WORK = ROOT / 'research/freebuff_runs/00_FBQ-GB200-010-R2_nhl_B_nearlo_work'
WORK.mkdir(parents=True, exist_ok=True)
PRIOR = ROOT / 'research/freebuff_runs/00_FBQ-GB200-010_work'

import sys
sys.path.insert(0, str(PRIOR))
from rules_nhl import mask_for  # noqa: E402


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (None, None)
    p = k / n
    den = 1 + z * z / n
    ctr = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, ctr - half), min(1.0, ctr + half))


def cluster_p_one_sided(sub, key, col='hit', price_col='price'):
    if len(sub) < 2:
        return 1.0, 0
    r = (sub[col].to_numpy(float) - sub[price_col].to_numpy(float))
    n = len(r)
    mu = r.mean()
    groups = sub[key].to_numpy()
    u = pd.Series(r - mu).groupby(groups).sum().to_numpy()
    G = len(u)
    if G < 2:
        return 1.0, G
    var = (G / (G - 1)) * float(np.sum(u * u)) / (n * n)
    if var <= 1e-18:
        return (0.0 if mu > 0 else 1.0), G
    t = mu / math.sqrt(var)
    p = float(stats.t.sf(t, df=G - 1))
    return p, G


def stats_for(sub, price_col='price', hit_col='hit', game_col='game_key', date_col='slate_date_et'):
    n = len(sub)
    if n == 0:
        return dict(n=0, hits=0, hit=None, price=None, edge=None,
                    wilson_lo=None, wilson_hi=None, p_edge_game=None,
                    p_edge_date=None, p_edge_binom=None, p_edge_cons=None,
                    n_games=0, n_dates=0)
    k = int(sub[hit_col].sum())
    hit = k / n
    price = float(sub[price_col].mean())
    edge = hit - price
    wlo, whi = wilson(k, n)
    pg, ng = cluster_p_one_sided(sub, game_col, hit_col, price_col)
    pd_, nd = cluster_p_one_sided(sub, date_col, hit_col, price_col)
    p0 = min(max(price, 1e-9), 1 - 1e-9)
    pb = float(stats.binom.sf(k - 1, n, p0)) if k > 0 else 1.0
    p_cons = max(pg, pd_, pb)
    return dict(n=int(n), hits=k, hit=round(hit, 6), price=round(price, 6),
                edge=round(edge, 6), wilson_lo=None if wlo is None else round(wlo, 6),
                wilson_hi=None if whi is None else round(whi, 6),
                p_edge_game=round(pg, 6), p_edge_date=round(pd_, 6),
                p_edge_binom=round(pb, 6), p_edge_cons=round(p_cons, 6),
                n_games=int(ng), n_dates=int(nd))


# ---------- load real distinct NHL ----------
df = pd.read_parquet(IN / 'real_distinct_legs.parquet')
nhl = df[df['sport'].str.lower() == 'nhl'].copy().reset_index(drop=True)
# ET slate date derived properly from UTC start -> America/New_York (no UTC slicing)
st = pd.to_datetime(nhl['start'], utc=True).dt.tz_convert('America/New_York')
nhl['slate_date_et'] = st.dt.strftime('%Y-%m-%d')
nhl['start_hour_et'] = st.dt.hour
nhl['weekday_et'] = st.dt.dayofweek
nhl['weekend_et'] = nhl['weekday_et'] >= 5
nhl['fallback_cal_eq_price'] = (nhl['cal_p'].notna()) & (np.isclose(nhl['cal_p'].fillna(-1), nhl['price']))
nhl['has_model'] = nhl['model_p'].notna() | nhl['cal_p'].notna()
nhl['price_cent'] = (nhl['price'] * 100).round().astype(int)

disc = nhl[nhl['is_holdout'] == 0].copy().reset_index(drop=True)
hold = nhl[nhl['is_holdout'] == 1].copy().reset_index(drop=True)

# chronological 3 folds balanced by leg count on ET slate date
date_counts = disc.groupby('slate_date_et').size().sort_index()
cum = date_counts.cumsum() / date_counts.sum()
fold_of_date = {}
for d, c in cum.items():
    fold_of_date[d] = 1 if c <= 1 / 3 else (2 if c <= 2 / 3 else 3)
disc['fold'] = disc['slate_date_et'].map(fold_of_date)
fold_dates = {f: sorted([d for d, v in fold_of_date.items() if v == f]) for f in (1, 2, 3)}
fold_sizes = {f: int((disc['fold'] == f).sum()) for f in (1, 2, 3)}

# ---------- join real_legs_preholdout features (deduped per ticker|side) ----------
rows = []
with open(IN / 'real_legs_preholdout.jsonl') as f:
    for line in f:
        r = json.loads(line)
        if str(r.get('sport', '')).lower() == 'nhl':
            rows.append(r)
rl = pd.DataFrame(rows)
rl['key'] = rl['ticker'].astype(str) + '|' + rl['side'].astype(str)
feat_cols = ['l10_reach', 'l10_side_rate', 'l10_mean', 'l5_min', 'season_min',
             'n_prior', 'pos', 'stat', 'line', 'live_state_reason']
rlg = rl.sort_values('live_state_reason', na_position='last').groupby('key').agg(
    {c: 'first' for c in feat_cols}
)
nhl['key'] = nhl['market_ticker'].astype(str) + '|' + nhl['side'].astype(str)
nhl = nhl.merge(rlg, left_on='key', right_index=True, how='left')
for c in ['l10_reach', 'l10_side_rate', 'l10_mean', 'l5_min', 'season_min', 'n_prior']:
    nhl[c] = pd.to_numeric(nhl[c], errors='coerce')
nhl['has_l10'] = nhl['l10_side_rate'].notna()
nhl['has_live_state_text'] = nhl['live_state_reason'].notna()

# refresh disc/hold with joined cols
disc = nhl[nhl['is_holdout'] == 0].copy().reset_index(drop=True)
hold = nhl[nhl['is_holdout'] == 1].copy().reset_index(drop=True)
disc['fold'] = disc['slate_date_et'].map(fold_of_date)

out = {}
out['scope'] = dict(
    nhl_total=int(len(nhl)), discovery_n=int(len(disc)), holdout_n=int(len(hold)),
    discovery_dates=sorted(disc['slate_date_et'].unique().tolist()),
    holdout_dates=sorted(hold['slate_date_et'].unique().tolist()),
    holdout_et_counts=hold['slate_date_et'].value_counts().sort_index().to_dict(),
    fold_dates={str(k): v for k, v in fold_dates.items()},
    fold_sizes=fold_sizes,
    placed_date_et_date_shifted=int((nhl['placed_date'] != nhl['slate_date_et']).sum()),
    l10_joined_distinct=int(nhl['has_l10'].sum()),
    l10_joined_discovery=int(disc['has_l10'].sum()),
    l10_joined_holdout=int(hold['has_l10'].sum()),
    l10_discovery_dates=sorted(disc.loc[disc['has_l10'], 'slate_date_et'].unique().tolist()),
    l10_fold_coverage={str(f): int((disc['has_l10'] & (disc['fold'] == f)).sum()) for f in (1, 2, 3)},
)


def loo_stats(sub, key):
    if sub[key].nunique() < 2:
        return None
    edges, hits = [], []
    for v in sub[key].dropna().unique():
        s = sub[sub[key] != v]
        if len(s) == 0:
            continue
        edges.append(float(s['hit'].mean() - s['price'].mean()))
        hits.append(float(s['hit'].mean()))
    if not edges:
        return None
    return dict(edge_min=round(min(edges), 4), edge_max=round(max(edges), 4),
                hit_min=round(min(hits), 4), hit_max=round(max(hits), 4),
                n_dropped=int(sub[key].nunique()))


def redteam_rule(rule, base_filter=None):
    d = disc if base_filter is None else disc[base_filter].copy()
    m = mask_for(d, rule).astype(bool)
    sub = d[m]
    st = stats_for(sub)
    res = dict(rule=rule, discovery=st)
    if len(sub) == 0:
        return res
    # fold stats
    folds = {}
    for f in (1, 2, 3):
        folds[str(f)] = stats_for(sub[sub['fold'] == f])
    res['folds'] = folds
    # date/game composition
    date_tab = sub.groupby('slate_date_et').agg(n=('hit', 'size'), hits=('hit', 'sum'),
                                                price=('price', 'mean')).reset_index()
    date_tab['hit'] = (date_tab['hits'] / date_tab['n']).round(4)
    date_tab['price'] = date_tab['price'].round(4)
    res['date_breakdown'] = date_tab.to_dict('records')
    res['top_date_share'] = round(float(date_tab['n'].max() / len(sub)), 4) if len(date_tab) else None
    g = sub.groupby('game_key').agg(n=('hit', 'size')).sort_values('n', ascending=False)
    res['top_game_share'] = round(float(g['n'].iloc[0] / len(sub)), 4) if len(g) else None
    res['n_teams'] = int(pd.concat([sub['subject_team']]).dropna().nunique())
    res['market_mix'] = sub['mtype'].value_counts().to_dict()
    res['side_mix'] = sub['side'].value_counts().to_dict()
    res['home_away_mix'] = sub['home_away'].fillna('NA').value_counts().to_dict()
    res['live_mix'] = sub['live'].fillna('NA').value_counts().to_dict()
    res['loo_date'] = loo_stats(sub, 'slate_date_et')
    res['loo_game'] = loo_stats(sub, 'game_key')
    # exclude top date
    if len(date_tab):
        topd = date_tab.sort_values('n', ascending=False)['slate_date_et'].iloc[0]
        res['exclude_top_date'] = dict(date=topd, stats=stats_for(sub[sub['slate_date_et'] != topd]))
    # misses list (compact)
    miss = sub[sub['hit'] == 0]
    if len(miss) <= 25:
        res['misses'] = miss[['slate_date_et', 'game_key', 'mtype', 'side', 'home_away',
                              'price', 'live', 'subject_team']].to_dict('records')
    else:
        res['misses_count'] = int(len(miss))
    return res


candidates = [
    'price>=0.93 & opp_b2b=True',
    'price>=0.95 & home_away=away',
    'price_band[0.95,0.97) & home_away=away',
    'price>=0.95 & live=True',
]
out['candidate_redteam'] = {}
for rule in candidates:
    out['candidate_redteam'][rule] = redteam_rule(rule)

# control comparisons for each candidate feature at the same price gate
controls = {
    'price>=0.95 by live': ('price>=0.95', 'live'),
    'price>=0.95 by home_away': ('price>=0.95', 'home_away'),
    'price>=0.95 by mtype': ('price>=0.95', 'mtype'),
    'price>=0.93 by opp_b2b': ('price>=0.93', 'opp_b2b'),
    'price_band[0.95,0.97) by home_away': ('price_band[0.95,0.97)', 'home_away'),
    'price>=0.95 by side': ('price>=0.95', 'side'),
    'all discovery price>=0.95 pregame_vs_live': ('price>=0.95', 'live'),
}
out['controls'] = {}
for label, (base, col) in controls.items():
    m = mask_for(disc, base).astype(bool)
    sub = disc[m]
    if col == 'mtype':
        grp = sub.groupby('mtype', dropna=False)
    elif col == 'home_away':
        grp = sub.groupby(sub['home_away'].fillna('NA'))
    elif col == 'live':
        grp = sub.groupby(sub['live'].fillna('NA'))
    elif col == 'opp_b2b':
        grp = sub.groupby(sub['opp_b2b'].fillna('NA'))
    elif col == 'side':
        grp = sub.groupby(sub['side'].fillna('NA'))
    out['controls'][label] = {str(k): stats_for(v) for k, v in grp}

# pregame vs live / away split at high price and 80-95 bands
def rule_stats(sub, name):
    st = stats_for(sub)
    st['name'] = name
    return st

out['price_reflect'] = {}
price_rules = {
    'price>=0.95 (all)': disc['price'] >= 0.95,
    'price>=0.95 pregame (live!=True)': (disc['price'] >= 0.95) & (disc['live'] != True),
    'price>=0.95 live=True': (disc['price'] >= 0.95) & (disc['live'] == True),
    'price>=0.95 pregame away': (disc['price'] >= 0.95) & (disc['live'] != True) & (disc['home_away'] == 'away'),
    'price>=0.95 pregame home': (disc['price'] >= 0.95) & (disc['live'] != True) & (disc['home_away'] == 'home'),
    'price>=0.95 pregame props': (disc['price'] >= 0.95) & (disc['live'] != True) & (disc['mtype'].str.startswith('prop_')),
    'price>=0.95 pregame game_lines': (disc['price'] >= 0.95) & (disc['live'] != True) & (~disc['mtype'].str.startswith('prop_')),
    'price>=0.97 (all)': disc['price'] >= 0.97,
    'price>=0.97 pregame (live!=True)': (disc['price'] >= 0.97) & (disc['live'] != True),
    'price>=0.97 live=True': (disc['price'] >= 0.97) & (disc['live'] == True),
    'band[0.95,0.97) (all)': (disc['price'] >= 0.95) & (disc['price'] < 0.97),
    'band[0.80,0.95)': (disc['price'] >= 0.80) & (disc['price'] < 0.95),
    'band[0.80,0.85)': (disc['price'] >= 0.80) & (disc['price'] < 0.85),
    'band[0.85,0.90)': (disc['price'] >= 0.85) & (disc['price'] < 0.90),
    'band[0.90,0.95)': (disc['price'] >= 0.90) & (disc['price'] < 0.95),
    'price>=0.95 pregame live=False away': (disc['price'] >= 0.95) & (disc['live'] == False) & (disc['home_away'] == 'away'),  # noqa: E712
    'price>=0.93 opp_b2b all': (disc['price'] >= 0.93) & (disc['opp_b2b'] == True),  # noqa: E712
    'price>=0.93 opp_b2b excl 2026-11-28': (disc['price'] >= 0.93) & (disc['opp_b2b'] == True) & (disc['slate_date_et'] != '2026-11-28'),  # noqa: E712
    'price>=0.93 opp_b2b pregame': (disc['price'] >= 0.93) & (disc['opp_b2b'] == True) & (disc['live'] != True),  # noqa: E712
}
for name, m in price_rules.items():
    out['price_reflect'][name] = rule_stats(disc[m.astype(bool)], name)

# live legs: live_state_reason decode
live95 = disc[(disc['price'] >= 0.95) & (disc['live'] == True)].copy()
out['live95_rows'] = live95[['slate_date_et', 'game_key', 'market_ticker', 'mtype', 'side',
                             'home_away', 'price', 'hit', 'lead_h', 'live_state_reason']].to_dict('records')
out['live95_state_text_count'] = int(live95['live_state_reason'].notna().sum())
out['live95_date_counts'] = live95['slate_date_et'].value_counts().sort_index().to_dict()
out['live95_game_counts'] = live95['game_key'].value_counts().to_dict()

# ---------- Kalshi 85-95c NHL independent real-ask checks ----------
k = pd.read_csv(IN / 'kalshi_legs_85_95.csv.gz')
kn = k[k['sport'].str.upper() == 'NHL'].copy().reset_index(drop=True)
kn['date'] = pd.to_datetime(kn['date']).dt.strftime('%Y-%m-%d')
# parse game code: date 7 chars + away+home team codes (2-3 chars each)
def game_rem(g):
    if not isinstance(g, str):
        return None
    s = g.split(':')[-1]
    return s[7:] if len(s) > 7 else None

kn['rem'] = kn['game'].map(game_rem)

def team_from_ticker(r):
    if pd.notna(r['team']):
        return str(r['team'])
    t = str(r['kalshi_ticker'])
    suf = t.split('-')[-1]
    m = re.match(r'([A-Z]{2,3})[0-9.+-]*$', suf)
    return m.group(1) if m else None

kn['team_eff'] = kn.apply(team_from_ticker, axis=1)
def derive_ha(r):
    t, rem = r['team_eff'], r['rem']
    if not isinstance(t, str) or not isinstance(rem, str):
        return None
    if rem.startswith(t) and len(rem) > len(t):
        return 'away'
    if rem.endswith(t) and len(rem) > len(t):
        return 'home'
    return None
kn['home_away'] = kn.apply(derive_ha, axis=1)
# opponent team from remainder
def derive_opp(r):
    t, rem = r['team_eff'], r['rem']
    if not isinstance(t, str) or not isinstance(rem, str):
        return None
    if rem.startswith(t) and len(rem) > len(t):
        return rem[len(t):]
    if rem.endswith(t) and len(rem) > len(t):
        return rem[:-len(t)]
    return None
kn['opp_team'] = kn.apply(derive_opp, axis=1)

# build schedule from games where both teams can be identified
sched_rows = []
for (gdate, game), grp in kn.groupby(['date', 'game']):
    teams = set()
    for _, r in grp.iterrows():
        if isinstance(r['team_eff'], str):
            teams.add(r['team_eff'])
        if isinstance(r['opp_team'], str):
            teams.add(r['opp_team'])
    if len(teams) >= 2:
        # identify away/home from rem against team codes
        rem = grp['rem'].dropna().iloc[0] if grp['rem'].notna().any() else None
        av = hm = None
        if rem:
            for t in teams:
                if rem.startswith(t):
                    av = t
                if rem.endswith(t):
                    hm = t
        sched_rows.append(dict(date=gdate, game=game, away=av, home=hm, teams=sorted(teams)))
sched = pd.DataFrame(sched_rows)
print('kalshi games parsed', len(sched), 'of', kn['game'].nunique(), 'dates', sched['date'].nunique())

def team_games_set(dfg):
    s = set()
    for _, r in dfg.iterrows():
        for t in str(r['teams']).strip("[]").replace("'", "").split(', '):
            if t:
                s.add((r['date'], t))
    return s

tset = team_games_set(sched)
def played_prev(date_s, team, tset):
    if not isinstance(team, str):
        return None
    dt = pd.Timestamp(date_s) - pd.Timedelta(days=1)
    return (dt.strftime('%Y-%m-%d'), team) in tset

kn['team_b2b_derived'] = [played_prev(d, t, tset) for d, t in zip(kn['date'], kn['team_eff'])]
kn['opp_b2b_derived'] = [played_prev(d, t, tset) for d, t in zip(kn['date'], kn['opp_team'])]
kn['spread'] = kn['ask'] - kn['bid']

# validate derivation on real distinct (discovery rows with non-null home_away/opp_b2b)
def parse_distinct_rem(gk):
    if not isinstance(gk, str):
        return None
    return gk[7:] if len(gk) > 7 else None
dd = disc.copy()
dd['rem'] = dd['game_key'].map(parse_distinct_rem)
dd['ha_check'] = [('away' if rem.startswith(str(t)) else ('home' if rem.endswith(str(t)) else None))
                  if isinstance(rem, str) and pd.notna(t) else None
                  for rem, t in zip(dd['rem'], dd['subject_team'])]
val_ha = dd[dd['home_away'].notna() & dd['ha_check'].notna()]
# schedule from Kalshi restricted to dates available
val_opp = dd[dd['opp_b2b'].notna()].copy()
def dist_opp(r):
    rem, t = r['rem'], r['subject_team']
    if not isinstance(rem, str) or pd.isna(t):
        return None
    t = str(t)
    if rem.startswith(t):
        return rem[len(t):]
    if rem.endswith(t):
        return rem[:-len(t)]
    return None
val_opp['opp_team'] = val_opp.apply(dist_opp, axis=1)
val_opp['opp_b2b_calc'] = [played_prev(d, t, tset) for d, t in zip(val_opp['slate_date_et'], val_opp['opp_team'])]
val_opp2 = val_opp[val_opp['opp_b2b_calc'].notna() & val_opp['opp_team'].isin(set(t for _, t in tset))]
val_opp2 = val_opp2[val_opp2['date' if 'date' in val_opp2 else 'slate_date_et'].isin(set(sched['date']))] if len(val_opp2) else val_opp2

kalshi_val = dict(
    home_away_checked=int(len(val_ha)),
    home_away_agreement=round(float((val_ha['home_away'] == val_ha['ha_check']).mean()), 4) if len(val_ha) else None,
    opp_b2b_checked=int(len(val_opp2)),
    opp_b2b_agreement=round(float((val_opp2['opp_b2b'].astype(bool) == val_opp2['opp_b2b_calc'].astype(bool)).mean()), 4) if len(val_opp2) else None,
    kalshi_games=int(len(sched)),
    kalshi_rows_with_team=int(kn['team_eff'].notna().sum()),
    kalshi_rows_home_away=int(kn['home_away'].notna().sum()),
)

# Kalshi stats with ask as price, outcome_hit as hit, game as cluster, date as date cluster
kk = kn.rename(columns={'outcome_hit': 'hit', 'ask': 'price', 'date': 'slate_date_et', 'game': 'game_key'})
kk['price'] = pd.to_numeric(kk['price'])
kk['hit'] = pd.to_numeric(kk['hit'])
# cluster key game string is unique per game id; date cluster slate_date_et
out['kalshi_validation'] = kalshi_val
out['kalshi_tests'] = {}
for ask_label, mask in [
    ('ask==0.95', kk['price'] == 0.95),
    ('ask>=0.94', kk['price'] >= 0.94),
    ('ask>=0.93', kk['price'] >= 0.93),
    ('ask>=0.92', kk['price'] >= 0.92),
    ('ask>=0.90', kk['price'] >= 0.90),
    ('all 85-95', kk['price'] >= 0.85),
]:
    sub = kk[mask]
    cell = {'n': int(len(sub))}
    cell['overall'] = stats_for(sub)
    # home/away
    if sub['home_away'].notna().any():
        for val in ['away', 'home']:
            s = sub[sub['home_away'] == val]
            cell[f'ha_{val}'] = stats_for(s)
    if sub['opp_b2b_derived'].notna().any():
        for val in [True, False]:
            s = sub[sub['opp_b2b_derived'] == val]
            cell[f'opp_b2b_{val}'] = stats_for(s)
    if sub['team_b2b_derived'].notna().any():
        for val in [True, False]:
            s = sub[sub['team_b2b_derived'] == val]
            cell[f'team_b2b_{val}'] = stats_for(s)
    if sub['leg_type'].nunique() > 1:
        cell['leg_type'] = {str(k2): stats_for(v) for k2, v in sub.groupby('leg_type')}
    out['kalshi_tests'][ask_label] = cell

# ---------- fs_parlay_legs real-vig NHL high-ask check ----------
fs_cols = ['sport', 'season', 'date', 'gid', 'market', 'side', 'line', 'ask', 'fair', 'hit',
           'price_source', 'f_b2b', 'f_opp_b2b']
fs = pd.read_parquet(IN / 'fs_parlay_legs.parquet', columns=fs_cols,
                     filters=[('sport', '==', 'NHL')])
fn = fs[fs['sport'].str.upper() == 'NHL'].copy().reset_index(drop=True)
fn['hit'] = pd.to_numeric(fn['hit'], errors='coerce')
fn['price'] = pd.to_numeric(fn['ask'], errors='coerce')
fn['game_key'] = fn['gid'].astype(str)
fn['slate_date_et'] = pd.to_datetime(fn['date'], errors='coerce').dt.strftime('%Y-%m-%d')
out['fs_info'] = dict(
    rows=int(len(fn)), seasons=fn['season'].value_counts().to_dict(),
    price_source=fn['price_source'].value_counts().to_dict(),
    fair_ne_ask_share=round(float((fn['fair'] != fn['ask']).mean()), 4),
    ask_ge_095=int((fn['price'] >= 0.95).sum()),
    ask_ge_093=int((fn['price'] >= 0.93).sum()),
    f_opp_b2b_nonnull=int(fn['f_opp_b2b'].notna().sum()),
    f_b2b_nonnull=int(fn['f_b2b'].notna().sum()),
)
out['fs_tests'] = {}
for label, mask in [
    ('ask>=0.97', fn['price'] >= 0.97),
    ('ask>=0.95', fn['price'] >= 0.95),
    ('ask>=0.93', fn['price'] >= 0.93),
    ('ask>=0.90', fn['price'] >= 0.90),
    ('all', fn['price'].notna()),
]:
    sub = fn[mask].dropna(subset=['hit', 'price'])
    cell = {'overall': stats_for(sub), 'seasons': {str(k2): stats_for(v) for k2, v in sub.groupby('season')}}
    if sub['f_opp_b2b'].notna().any():
        for val in [1.0, 0.0]:
            cell[f'opp_b2b_{int(val)}'] = stats_for(sub[sub['f_opp_b2b'] == val])
    if sub['f_b2b'].notna().any():
        for val in [1.0, 0.0]:
            cell[f'own_b2b_{int(val)}'] = stats_for(sub[sub['f_b2b'] == val])
    out['fs_tests'][label] = cell

# ---------- save ----------
with open(WORK / 'redteam_checks.json', 'w') as f:
    json.dump(out, f, indent=1, default=str)

print('scope:', out['scope'])
print('\nCandidates red-team summary:')
for rule, r in out['candidate_redteam'].items():
    d = r['discovery']
    print(f"- {rule}: n={d['n']} hits={d['hits']} hit={d['hit']} price={d['price']} edge={d['edge']} games={d['n_games']} dates={d['n_dates']} p_cons={d['p_edge_cons']}")
    print('  top_date_share', r.get('top_date_share'), 'top_game_share', r.get('top_game_share'), 'dates', [(x['slate_date_et'], x['n'], x['hit']) for x in r.get('date_breakdown', [])])
    print('  LOO date', r.get('loo_date'), 'LOO game', r.get('loo_game'))
    if r.get('exclude_top_date'):
        et = r['exclude_top_date']
        print('  excl top date', et['date'], {k: et['stats'][k] for k in ['n', 'hits', 'hit', 'price', 'edge', 'p_edge_cons']})
    print('  folds', {f: (v['n'], v['hit'], v['edge']) for f, v in r['folds'].items()})
    print('  matches:', r.get('misses'))
print('\ncontrols high price:')
for label, cell in out['controls'].items():
    print(label, {k: (v['n'], v['hit'], v['price'], v['edge']) for k, v in cell.items()})
print('\nprice_reflect:')
for k2, v in out['price_reflect'].items():
    print(f"  {k2}: n={v['n']} hit={v['hit']} price={v['price']} edge={v['edge']} p_cons={v['p_edge_cons']} games={v['n_games']} dates={v['n_dates']}")
print('\nKalshi validation:', kalshi_val)
for lbl, cell in out['kalshi_tests'].items():
    print('Kalshi', lbl, 'overall', cell['overall']['n'], cell['overall']['hit'], cell['overall']['price'], cell['overall']['edge'],
          'away', cell.get('ha_away', {}).get('n'), cell.get('ha_away', {}).get('edge'),
          'home', cell.get('ha_home', {}).get('n'), cell.get('ha_home', {}).get('edge'),
          'oppT', cell.get('opp_b2b_True', {}).get('n'), cell.get('opp_b2b_True', {}).get('edge'),
          'oppF', cell.get('opp_b2b_False', {}).get('n'), cell.get('opp_b2b_False', {}).get('edge'))
print('\nfs info:', out['fs_info'])
for lbl, cell in out['fs_tests'].items():
    print('fs', lbl, 'overall', cell['overall']['n'], cell['overall']['hit'], cell['overall']['price'], cell['overall']['edge'],
          'opp1', cell.get('opp_b2b_1', {}).get('n'), cell.get('opp_b2b_1', {}).get('hit'), cell.get('opp_b2b_1', {}).get('edge'),
          'opp0', cell.get('opp_b2b_0', {}).get('n'), cell.get('opp_b2b_0', {}).get('hit'), cell.get('opp_b2b_0', {}).get('edge'))
