#!/usr/bin/env python3
"""
FBQ-884: NHL same-team skater point co-occurrence by TOI rank (PP-TOI unavailable).
Research only. Read-only inputs. Outputs compact JSON + markdown metrics.

Data:
- research/agent37_fleet/jobs/afl5_inputs/nhl_box_history.parquet (skater games 2023-10-10..2026-12-15, TOI only)
- research/runpod_gpu/batch19_build/data/nhl_box_player_games.parquet (2026-10-16..2026-12-26, TOI only, jersey)
- research/runpod_gpu/batch19_build/data/nhl_games.parquet (game/opponent/schedule)
- research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet (combo leg audit only)
- research/model_continuous/quote_time_log/log/snap_*.parquet (real Kalshi pregame quotes)
- research/forward_tracker/results.jsonl (settled outcomes)
- data/real_kalshi_combos.jsonl (RFQ fill audit only)

Guardrails: no synthetic asks, ET slate dates, no maker claim, void/DNP excluded,
fee = ceil(7*p*(1-p)*100)/100, spread <= 0.05.
"""
import os, json, math, glob
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import duckdb
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from scipy import stats

ROOT = '/workspace/master-betting'
OUT = os.path.join(ROOT, 'research/freebuff_runs')
WORK = os.path.join(OUT, 'fbq884_work')
os.makedirs(WORK, exist_ok=True)
RNG = np.random.default_rng(884)

def fee_taker(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0

def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))

def brier(y, p):
    return float(np.mean((np.asarray(y) - np.asarray(p)) ** 2))

def logloss(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    y = np.asarray(y)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def bh_holm(pvals):
    """Return dict of BH q and Holm-adjusted p, handling None/nan."""
    keys = [k for k, v in pvals.items() if v is not None and np.isfinite(v)]
    m = len(keys)
    out = {}
    if m == 0:
        return out
    pv = np.array([pvals[k] for k in keys], dtype=float)
    order = np.argsort(pv)
    # BH
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = min(prev, pv[i] * m / rank)
        q[i] = val
        prev = val
    # Holm
    holm = np.empty(m)
    prev = 0.0
    for rank in range(1, m + 1):
        i = order[rank - 1]
        val = max(prev, min(1.0, pv[i] * (m - rank + 1)))
        holm[i] = val
        prev = val
    for k, qi, hi in zip(keys, q, holm):
        out[k] = {'bh_q': float(qi), 'holm_p': float(hi), 'p': float(pvals[k])}
    return out

def cluster_boot_ci(vals, clusters, n_boot=500, alpha=0.05):
    """Percentile bootstrap over clusters (resample cluster-level sums)."""
    vals = np.asarray(vals, dtype=float)
    clusters = np.asarray(clusters)
    df = pd.DataFrame({'v': vals, 'c': clusters}).dropna()
    if len(df) == 0:
        return [float('nan'), float('nan')], float('nan')
    agg = df.groupby('c')['v'].agg(['sum', 'count'])
    uniq = agg.index.values
    sums = agg['sum'].values.astype(float)
    cnts = agg['count'].values.astype(float)
    if len(uniq) < 3:
        return [float('nan'), float('nan')], float('nan')
    n = len(uniq)
    boots = np.empty(n_boot)
    for b in range(n_boot):
        pick = RNG.integers(0, n, size=n)
        boots[b] = sums[pick].sum() / cnts[pick].sum()
    lo, hi = np.percentile(boots, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    p = float(2 * min(np.mean(boots <= 0), np.mean(boots >= 0)))
    p = max(p, 1.0 / (n_boot + 1))
    return [float(lo), float(hi)], p

def make_model(C=1.0):
    return make_pipeline(StandardScaler(), LogisticRegression(C=C, max_iter=1000))

# ---------------------------------------------------------------------------
# 1. Load box history and extend with late-Dec box player games
# ---------------------------------------------------------------------------
print('[1] loading box data', flush=True)
hist = pq.read_table(os.path.join(ROOT, 'research/agent37_fleet/jobs/afl5_inputs/nhl_box_history.parquet')).to_pandas()
hist = hist.rename(columns={'cur_toi': 'toi', 'y_goals': 'goals', 'y_assists': 'ast', 'y_points': 'pts', 'y_sog': 'sog'})
hist['date'] = pd.to_datetime(hist['date']).dt.strftime('%Y-%m-%d')
hist['pid'] = hist['pid'].astype(str)
hist['team'] = hist['team'].astype(str)
hist['src'] = 'history'

ext_raw = pq.read_table(os.path.join(ROOT, 'research/runpod_gpu/batch19_build/data/nhl_box_player_games.parquet')).to_pandas()
ext_raw['date'] = pd.to_datetime(ext_raw['date']).dt.strftime('%Y-%m-%d')
ext_raw = ext_raw[ext_raw['position'].astype(str).str.upper() != 'G'].copy()
ext = pd.DataFrame({
    'date': ext_raw['date'], 'team': ext_raw['team'].astype(str), 'pid': ext_raw['pid'].astype(str),
    'toi': pd.to_numeric(ext_raw['minutes'], errors='coerce'),
    'goals': pd.to_numeric(ext_raw['goals'], errors='coerce'),
    'ast': pd.to_numeric(ext_raw['ast'], errors='coerce'),
    'pts': pd.to_numeric(ext_raw['pts'], errors='coerce'),
    'sog': pd.to_numeric(ext_raw['sog'], errors='coerce'),
})
ext['src'] = 'batch19'
ext = ext[ext['date'] > '2026-12-15']
box = pd.concat([hist[['date', 'team', 'pid', 'toi', 'goals', 'ast', 'pts', 'sog', 'src']], ext], ignore_index=True)
box = box.dropna(subset=['toi', 'pts'])
box = box.sort_values(['date', 'team', 'pid']).drop_duplicates(['date', 'team', 'pid'], keep='first')
box['pts'] = box['pts'].astype(float)
box['y_pt'] = (box['pts'] >= 1).astype(int)
print('    box rows', len(box), 'dates', box.date.min(), box.date.max(), 'games(team-days)', box.groupby(['date', 'team']).ngroups, flush=True)

# Opponent and schedule from nhl_games
games = pq.read_table(os.path.join(ROOT, 'research/runpod_gpu/batch19_build/data/nhl_games.parquet')).to_pandas()
games['date'] = pd.to_datetime(games['date']).dt.strftime('%Y-%m-%d')
rows = []
for _, r in games.iterrows():
    if pd.isna(r['home']) or pd.isna(r['away']):
        continue
    rows.append((r['date'], r['home'], r['away'], 1))
    rows.append((r['date'], r['away'], r['home'], 0))
opp = pd.DataFrame(rows, columns=['date', 'team', 'opp', 'home']).drop_duplicates(['date', 'team'])
print('    opponent map', len(opp), flush=True)

# Team-game frame
tg = box.groupby(['date', 'team'], as_index=False).agg(gf=('goals', 'sum'), n_sk=('pid', 'size'))
tg = tg.merge(opp, on=['date', 'team'], how='left')
tg = tg.sort_values(['team', 'date']).reset_index(drop=True)
# team prior gf (before date)
tg['team_gf_prior'] = tg.groupby('team')['gf'].transform(lambda s: s.shift(1).expanding().mean())
# goals allowed = opp gf; map
gf_map = tg.set_index(['date', 'team'])['gf']
tg['ga'] = [gf_map.get((d, o), np.nan) for d, o in zip(tg['date'], tg['opp'])]
tg = tg.sort_values(['team', 'date']).reset_index(drop=True)
tg['team_ga_prior'] = tg.groupby('team')['ga'].transform(lambda s: s.shift(1).expanding().mean())
# opp prior goals allowed
ga_prior_map = tg.set_index(['date', 'team'])['team_ga_prior']
tg['opp_ga_prior'] = [ga_prior_map.get((d, o), np.nan) for d, o in zip(tg['date'], tg['opp'])]
tg['opp_gf_prior'] = [None if pd.isna(o) else gf_map.get((d, o), np.nan) for d, o in zip(tg['date'], tg['opp'])]
# rest days per team
tg['date_dt'] = pd.to_datetime(tg['date'])
tg['rest_days'] = tg.groupby('team')['date_dt'].diff().dt.days
tg['b2b'] = (tg['rest_days'] == 1).astype(float)
tg['rest_capped'] = tg['rest_days'].fillna(30).clip(upper=14)
# opp rest
opp_rest = tg[['date', 'team', 'b2b']].rename(columns={'team': 'opp', 'b2b': 'opp_b2b'})
tg = tg.merge(opp_rest, on=['date', 'opp'], how='left')
tg_cols = ['date', 'team', 'opp', 'home', 'gf', 'team_gf_prior', 'team_ga_prior', 'opp_ga_prior', 'opp_gf_prior',
           'rest_days', 'rest_capped', 'b2b', 'opp_b2b']
box = box.merge(tg[tg_cols], on=['date', 'team'], how='left')
box['date_dt'] = pd.to_datetime(box['date'])
box['season'] = np.where(box['date_dt'] >= pd.Timestamp('2023-07-01'), box['date_dt'].dt.year, box['date_dt'].dt.year - 1)

# Player prior features (chronological, per pid)
box = box.sort_values(['pid', 'date', 'team']).reset_index(drop=True)
g = box.groupby('pid')
box['prior_gp'] = g.cumcount()
for col, name in [('toi', 'prior_toi'), ('pts', 'prior_pts_pg'), ('goals', 'prior_goals_pg'), ('sog', 'prior_sog_pg')]:
    box[name] = g[col].transform(lambda s: s.shift(1).expanding().mean())
box['toi5'] = g['toi'].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
box['pts5'] = g['pts'].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
box['toi_trend'] = box['toi5'] - box['prior_toi']
# rank within team-game by prior TOI (pregame proxy for line/PP role)
box['toi_rank'] = box.groupby(['date', 'team'])['prior_toi'].rank(ascending=False, method='first')

# compact integer keys for memory-lean pair tables
box['date_i'] = (pd.to_datetime(box['date']) - pd.Timestamp('2023-01-01')).dt.days.astype('int32')
box['team_cat'] = pd.Categorical(box['team'])
box['team_i'] = pd.Categorical(box['team']).codes.astype('int16')
box['pid_cat'] = pd.Categorical(box['pid'])
box['pid_i'] = pd.Categorical(box['pid']).codes.astype('int32')
for c in ['cur_toi' if 'cur_toi' in box else 'toi', 'pts', 'goals', 'sog', 'prior_toi', 'prior_pts_pg',
          'prior_goals_pg', 'prior_sog_pg', 'toi5', 'toi_trend', 'team_gf_prior', 'opp_ga_prior', 'rest_capped']:
    if c in box.columns:
        box[c] = pd.to_numeric(box[c], errors='coerce').astype('float32')

# pair prior co-scoring history: vectorized self-join over prior_gp>=1 skaters
print('    building pair co-score history (vectorized)', flush=True)
box = box.sort_values(['date_i', 'team_i', 'pid_i']).reset_index(drop=True)
co_src = box[box['prior_gp'] >= 1][['date_i', 'team_i', 'pid_i', 'y_pt']].copy()
co_a = co_src.rename(columns={'pid_i': 'pid_a', 'y_pt': 'y_a'})
co_b = co_src.rename(columns={'pid_i': 'pid_b', 'y_pt': 'y_b'})
co_df = co_a.merge(co_b, on=['date_i', 'team_i'])
co_df = co_df[co_df['pid_a'] < co_df['pid_b']].copy()
co_df['both'] = ((co_df['y_a'] == 1) & (co_df['y_b'] == 1)).astype('int8')
co_df = co_df.sort_values(['team_i', 'pid_a', 'pid_b', 'date_i']).reset_index(drop=True)
gp_key = ['team_i', 'pid_a', 'pid_b']
co_df['pair_prior_gp'] = co_df.groupby(gp_key).cumcount().astype('int32')
co_df['pair_prior_both'] = (co_df.groupby(gp_key)['both'].cumsum() - co_df['both']).astype('int32')
co_df['pair_coscore_rate'] = (co_df['pair_prior_both'] / co_df['pair_prior_gp'].replace(0, 1)).astype('float32')
co_df = co_df[['date_i', 'team_i', 'pid_a', 'pid_b', 'pair_prior_gp', 'pair_coscore_rate']]
co_df = co_df.rename(columns={'pid_a': 'pmin', 'pid_b': 'pmax'})
del co_a, co_b, co_src
print('    pair history rows', len(co_df), flush=True)

# ---------------------------------------------------------------------------
# 2. Historical WF pair build + models
# ---------------------------------------------------------------------------
print('[2] building historical pair table', flush=True)
box['toi_rank_all'] = box.groupby(['date_i', 'team_i'])['prior_toi'].rank(ascending=False, method='first')
elig = box[(box['prior_gp'] >= 5) & box['prior_toi'].notna()].copy()
elig = elig.sort_values(['date_i', 'team_i', 'toi_rank_all']).reset_index(drop=True)
elig['grp_rank'] = elig.groupby(['date_i', 'team_i']).cumcount() + 1
e12 = elig[elig['grp_rank'] <= 12].copy()
cols_keep = ['date_i', 'team_i', 'pid_i', 'toi_rank_all', 'prior_toi', 'toi_trend', 'prior_gp',
             'prior_pts_pg', 'prior_goals_pg', 'prior_sog_pg', 'y_pt', 'team_gf_prior', 'opp_ga_prior',
             'rest_capped', 'b2b', 'opp_b2b', 'season']
pairs = e12[cols_keep].merge(e12[cols_keep], on=['date_i', 'team_i'], suffixes=('_a', '_b'))
pairs = pairs[pairs['toi_rank_all_a'] < pairs['toi_rank_all_b']].copy()
pairs = pairs.rename(columns={
    'pid_i_a': 'pid_a', 'pid_i_b': 'pid_b', 'toi_rank_all_a': 'r_a', 'toi_rank_all_b': 'r_b',
    'prior_toi_a': 'toi_a', 'prior_toi_b': 'toi_b', 'toi_trend_a': 'trend_a', 'toi_trend_b': 'trend_b',
    'prior_gp_a': 'gp_a', 'prior_gp_b': 'gp_b', 'prior_pts_pg_a': 'ppg_a', 'prior_pts_pg_b': 'ppg_b',
    'prior_goals_pg_a': 'gpg_a', 'prior_goals_pg_b': 'gpg_b', 'prior_sog_pg_a': 'sppg_a', 'prior_sog_pg_b': 'sppg_b',
    'y_pt_a': 'y_a', 'y_pt_b': 'y_b', 'team_gf_prior_a': 'team_gf_prior', 'opp_ga_prior_a': 'opp_ga_prior',
    'rest_capped_a': 'rest_capped', 'b2b_a': 'b2b', 'opp_b2b_a': 'opp_b2b', 'season_a': 'season'})
# merge co-score history on pid-ordered keys
pairs['pmin'] = pairs[['pid_a', 'pid_b']].min(axis=1).astype('int32')
pairs['pmax'] = pairs[['pid_a', 'pid_b']].max(axis=1).astype('int32')
pairs = pairs.drop(columns=['season_b'], errors='ignore')
pairs = pairs.merge(co_df, on=['date_i', 'team_i', 'pmin', 'pmax'], how='left')
pairs['pair_prior_gp'] = pairs['pair_prior_gp'].fillna(0).astype('int16')
pairs['pair_coscore_rate'] = pairs['pair_coscore_rate'].fillna(0.0).astype('float32')
pairs['y_both'] = ((pairs['y_a'] == 1) & (pairs['y_b'] == 1)).astype('int8')
pairs['game_key'] = (pairs['date_i'].astype('int64') * 100 + pairs['team_i'].astype('int64'))
pairs['scoring_env'] = (pairs['team_gf_prior'].fillna(2.8) * pairs['opp_ga_prior'].fillna(2.8)).astype('float32')
pairs['top2_pair'] = ((pairs['r_a'] == 1) & (pairs['r_b'] == 2)).astype('int8')
pairs['top6_pair'] = ((pairs['r_a'] <= 6) & (pairs['r_b'] <= 6)).astype('int8')
pairs['toi_sum'] = (pairs['toi_a'] + pairs['toi_b']).astype('float32')
pairs['trend_sum'] = (pairs['trend_a'] + pairs['trend_b']).astype('float32')
pairs['min_gp'] = pairs[['gp_a', 'gp_b']].min(axis=1).astype('int16')
del e12
keep_pair = ['date_i', 'team_i', 'pid_a', 'pid_b', 'y_a', 'y_b', 'y_both', 'r_a', 'r_b', 'toi_a', 'toi_b',
             'trend_a', 'trend_b', 'gp_a', 'gp_b', 'ppg_a', 'ppg_b', 'gpg_a', 'gpg_b', 'sppg_a', 'sppg_b',
             'game_key', 'season', 'team_gf_prior', 'opp_ga_prior', 'rest_capped', 'b2b', 'opp_b2b',
             'pair_prior_gp', 'pair_coscore_rate', 'scoring_env', 'top2_pair', 'toi_sum', 'trend_sum', 'min_gp']
pairs = pairs.loc[:, ~pairs.columns.duplicated()]
pairs = pairs[[c for c in keep_pair if c in pairs.columns]].copy()
for c in ['r_a', 'r_b', 'toi_a', 'toi_b', 'trend_a', 'trend_b', 'ppg_a', 'ppg_b', 'gpg_a', 'gpg_b', 'sppg_a', 'sppg_b',
          'team_gf_prior', 'opp_ga_prior', 'rest_capped', 'b2b', 'opp_b2b', 'scoring_env', 'toi_sum', 'trend_sum']:
    pairs[c] = pd.to_numeric(pairs[c], errors='coerce').astype('float32')
del co_df
print('    raw pairs', len(pairs), flush=True)
print('    pairs per season', pairs.groupby('season').size().to_dict(), flush=True)

# Marginal model features (same build used for Dec panel)
MARG_FEATS = ['prior_toi', 'prior_pts_pg', 'prior_goals_pg', 'prior_sog_pg', 'toi5', 'toi_trend',
              'log_gp', 'team_gf_prior', 'opp_ga_prior', 'rest_capped', 'b2b']
elig['log_gp'] = np.log1p(elig['prior_gp']).astype('float32')
for c in ['team_gf_prior', 'opp_ga_prior', 'rest_capped', 'b2b', 'toi_trend']:
    elig[c] = pd.to_numeric(elig[c], errors='coerce')

def fit_marginal(train_df):
    tr = train_df.dropna(subset=MARG_FEATS + ['y_pt']).copy()
    m = make_model()
    m.fit(tr[MARG_FEATS].astype('float64'), tr['y_pt'].astype(int))
    return m

PAIR_BASE = ['logit_p_a', 'logit_p_b', 'r_a', 'r_b', 'top2_pair', 'toi_sum', 'pair_coscore_rate', 'min_gp_log']
PAIR_EXTRA = ['trend_sum', 'scoring_env', 'b2b', 'opp_b2b', 'rest_capped', 'coscore_x_top2', 'toi_concentration']
pairs['min_gp_log'] = np.log1p(pairs['min_gp']).astype('float32')
pairs['coscore_x_top2'] = (pairs['pair_coscore_rate'] * pairs['top2_pair']).astype('float32')
pairs['toi_concentration'] = np.abs(pairs['toi_a'] - pairs['toi_b']).astype('float32')

# keep only columns needed for modeling
MODEL_COLS = ['date_i', 'team_i', 'pid_a', 'pid_b', 'season', 'game_key', 'r_a', 'r_b', 'y_both', 'y_a', 'y_b', 'min_gp', 'toi_a', 'toi_b', 'trend_a', 'trend_b', 'pf_dummy'] + \
             [c for c in PAIR_BASE + PAIR_EXTRA if c not in ('logit_p_a', 'logit_p_b')] + ['log_gp_a' if False else 'ppg_a']
pairs = pairs[list(dict.fromkeys([c for c in MODEL_COLS if c in pairs.columns]))].copy()

seasons = sorted(pairs['season'].dropna().unique().tolist())
hist_folds = []
oof_pair_rows = []
for si, test_season in enumerate(seasons):
    train_seasons = [s for s in seasons if s < test_season]
    if len(train_seasons) == 0:
        continue
    tr_el = elig[elig['season'] < test_season]
    m_marg = fit_marginal(tr_el)
    el = elig[['date_i', 'team_i', 'pid_i'] + MARG_FEATS].copy()
    med_m = tr_el[MARG_FEATS].apply(pd.to_numeric, errors='coerce').median()
    el['p_marg'] = m_marg.predict_proba(el[MARG_FEATS].astype('float64').fillna(med_m))[:, 1].astype('float32')
    pm = el.set_index(['date_i', 'team_i', 'pid_i'])['p_marg']
    tr_pairs = pairs[pairs['season'] < test_season].copy()
    te_pairs = pairs[pairs['season'] == test_season].copy()
    if tr_pairs.columns.duplicated().any():
        print('DUPCOLS', tr_pairs.columns[tr_pairs.columns.duplicated()].tolist(), flush=True)
    for df in (tr_pairs, te_pairs):
        df['p_a'] = pm.reindex(pd.MultiIndex.from_arrays([df['date_i'], df['team_i'], df['pid_a']])).values.astype('float32')
        df['p_b'] = pm.reindex(pd.MultiIndex.from_arrays([df['date_i'], df['team_i'], df['pid_b']])).values.astype('float32')
    tr_pairs = tr_pairs.dropna(subset=['p_a', 'p_b'])
    te_pairs = te_pairs.dropna(subset=['p_a', 'p_b'])
    for df in (tr_pairs, te_pairs):
        df['logit_p_a'] = logit(df['p_a'].values).astype('float32')
        df['logit_p_b'] = logit(df['p_b'].values).astype('float32')
    for c in PAIR_BASE + PAIR_EXTRA:
        med = pd.to_numeric(tr_pairs[c], errors='coerce').median()
        tr_pairs[c] = pd.to_numeric(tr_pairs[c], errors='coerce').fillna(med).astype('float32')
        te_pairs[c] = pd.to_numeric(te_pairs[c], errors='coerce').fillna(med).astype('float32')
    m_base = make_model(); m_base.fit(tr_pairs[PAIR_BASE].astype('float64'), tr_pairs['y_both'].astype(int))
    p_base = m_base.predict_proba(te_pairs[PAIR_BASE].astype('float64'))[:, 1]
    m_full = make_model(); m_full.fit(tr_pairs[PAIR_BASE + PAIR_EXTRA].astype('float64'), tr_pairs['y_both'].astype(int))
    p_full = m_full.predict_proba(te_pairs[PAIR_BASE + PAIR_EXTRA].astype('float64'))[:, 1]
    slim = pd.DataFrame({
        'season': te_pairs['season'].astype('int16').values,
        'game_key': te_pairs['game_key'].astype('int64').values,
        'r_a': te_pairs['r_a'].astype('int16').values, 'r_b': te_pairs['r_b'].astype('int16').values,
        'y_both': te_pairs['y_both'].astype('int8').values,
        'p_indep': (te_pairs['p_a'].values * te_pairs['p_b'].values).astype('float32'),
        'p_joint_base': p_base.astype('float32'), 'p_joint_full': p_full.astype('float32')})
    for c in PAIR_EXTRA:
        mm = make_model(); mm.fit(tr_pairs[PAIR_BASE + [c]].astype('float64'), tr_pairs['y_both'].astype(int))
        slim['p_joint_' + c] = mm.predict_proba(te_pairs[PAIR_BASE + [c]].astype('float64'))[:, 1].astype('float32')
    oof_pair_rows.append(slim)
    hist_folds.append({
        'fold': f'train<{int(test_season)}_test{int(test_season)}',
        'train_seasons': [int(s) for s in train_seasons], 'test_season': int(test_season),
        'n_train_pairs': int(len(tr_pairs)), 'n_test_pairs': int(len(te_pairs)),
        'n_test_games': int(te_pairs['game_key'].nunique()),
        'test_obs_joint': float(te_pairs['y_both'].mean()),
        'test_indep_product': float(slim['p_indep'].mean()),
        'test_p_joint_base_mean': float(p_base.mean()),
        'test_p_joint_full_mean': float(p_full.mean()),
        'brier_base': brier(slim['y_both'], p_base), 'brier_full': brier(slim['y_both'], p_full),
        'brier_indep': brier(slim['y_both'], slim['p_indep']),
        'logloss_base': logloss(slim['y_both'], p_base), 'logloss_full': logloss(slim['y_both'], p_full),
        'logloss_indep': logloss(slim['y_both'], slim['p_indep']),
    })
    print('   ', hist_folds[-1], flush=True)
    del tr_pairs, te_pairs, el, pm

oof = pd.concat(oof_pair_rows, ignore_index=True)
del oof_pair_rows
print('[2b] WF pair evaluation; OOS pairs', len(oof), flush=True)

# Pair lift by TOI rank cell (OOS)
print('[2b] WF pair evaluation; OOS pairs', len(oof), flush=True)

# Pair lift by TOI rank cell (OOS)
def rank_cell(a, b):
    if a == 1 and b == 2: return '1-2'
    if a == 1 and b == 3: return '1-3'
    if a == 2 and b == 3: return '2-3'
    if a <= 2 and b <= 6: return 'top2-top6'
    if a <= 6 and b <= 6: return 'top6-top6'
    if a <= 6 and b > 6: return 'top6-deep'
    return 'deep-deep'

oof['cell'] = [rank_cell(a, b) for a, b in zip(oof['r_a'], oof['r_b'])]
cell_rows = []
cell_pvals = {}
for cell, sub in oof.groupby('cell'):
    sub = sub.copy()
    sub['lift'] = sub['y_both'] / np.clip(sub['p_indep'], 1e-6, None)
    lift = float(sub['lift'].mean())
    ci0, p = cluster_boot_ci((sub['lift'].values - 1.0), sub['game_key'].values, n_boot=400)
    ci = [ci0[0] + 1.0, ci0[1] + 1.0]
    cell_pvals[cell] = p
    cell_rows.append({
        'cell': cell, 'pairs': int(len(sub)), 'games': int(sub['game_key'].nunique()),
        'obs_joint': float(sub['y_both'].mean()), 'indep_product': float(sub['p_indep'].mean()),
        'model_joint_base': float(sub['p_joint_base'].mean()),
        'lift_mean': lift, 'lift_ci_game': ci, 'p_game_cluster': p,
        'brier_base': brier(sub['y_both'], sub['p_joint_base']),
        'brier_indep': brier(sub['y_both'], sub['p_indep']),
    })
cell_adj = bh_holm(cell_pvals)
for r in cell_rows:
    r.update(cell_adj.get(r['cell'], {}))

# Feature discovery: incremental OOS dBrier vs base, game-cluster CI and p
feat_rows = []
feat_pvals = {}
for c in PAIR_EXTRA + ['full_all']:
    if c == 'full_all':
        pb = oof['p_joint_full'].values
    else:
        pb = oof['p_joint_' + c].values
    d = (oof['p_joint_base'].values - oof['y_both'].values) ** 2 - (pb - oof['y_both'].values) ** 2  # positive = improvement
    d = np.asarray(d, dtype=float)
    mean_d = float(np.mean(d))
    ci, p = cluster_boot_ci(d, oof['game_key'].values, n_boot=500)
    feat_pvals[c] = p
    feat_rows.append({
        'added_feature': c, 'n_pairs': int(len(oof)), 'dBrier_improvement': mean_d,
        'ci_game_95': ci, 'p_game_cluster': p,
        'brier_candidate': brier(oof['y_both'], pb),
        'logloss_candidate': logloss(oof['y_both'], pb),
    })
feat_adj = bh_holm(feat_pvals)
for r in feat_rows:
    r.update(feat_adj.get(r['added_feature'], {}))
print('    pair cells:', cell_rows, flush=True)

# ---------------------------------------------------------------------------
# 3. Dec-2026 Kalshi real-ask panel
# ---------------------------------------------------------------------------
print('[3] building Dec-2026 Kalshi KXNHLPTS 1+ point panel', flush=True)
con = duckdb.connect()
base = "read_parquet('research/model_continuous/quote_time_log/log/snap_*.parquet', union_by_name=True)"
q = f"""
with q as (
  select ticker, snapshot_id, snapshot_ts_utc, game_start_utc, event_ticker, player, team, line,
         yes_bid, yes_ask, no_bid, no_ask, mid, minutes_to_tip, side, pregame, ask_valid, market_status
  from {base}
  where sport='NHL' and series='KXNHLPTS' and split_part(ticker,'-',4)='1' and pregame=true
        and ask_valid=true and side='yes'
),
last_q as (
  select *, row_number() over (partition by ticker order by snapshot_ts_utc desc) rn
  from q
),
agg as (
  select ticker, count(*) n_snaps, avg(mid) kalshi_mid_avg, min(minutes_to_tip) min_left, max(minutes_to_tip) max_left
  from q group by 1
)
select l.ticker, l.snapshot_id, l.snapshot_ts_utc, l.game_start_utc, l.event_ticker, l.player, l.team,
       l.line, l.yes_bid, l.yes_ask, l.no_bid, l.no_ask, l.mid, a.n_snaps, a.kalshi_mid_avg,
       l.minutes_to_tip
from last_q l join agg a using(ticker)
where l.rn=1
"""
panel = con.execute(q).fetchdf()
panel['slate_et'] = pd.to_datetime(panel['game_start_utc'], utc=True).dt.tz_convert('America/New_York').dt.date.astype(str)
print('    panel tickers', len(panel), 'slate dates', panel.slate_et.nunique(), flush=True)

# global F3 audit coverage (all sports/series)
q_audit = f"""
with qlook as (
  select distinct ticker, snapshot_ts_utc, sport from {base}
  where pregame=true and ask_valid=true
),
ql as (select ticker, min(snapshot_ts_utc) first_ts from qlook group by 1)
select ticker, first_ts from ql
"""
tick_ql = con.execute(q_audit).fetchdf()
tick_ql['slate_et_proxy'] = pd.to_datetime(tick_ql['first_ts'], utc=True).dt.tz_convert('America/New_York').dt.date.astype(str)
# results
res_rows = []
for line in open(os.path.join(ROOT, 'research/forward_tracker/results.jsonl')):
    try:
        r = json.loads(line)
    except Exception:
        continue
    if r.get('status') == 'finalized' and r.get('result') in ('yes', 'no'):
        res_rows.append((r['ticker'], 1 if r['result'] == 'yes' else 0, r.get('settled')))
res = pd.DataFrame(res_rows, columns=['ticker', 'y', 'settled']).drop_duplicates('ticker')
f3_join = tick_ql.merge(res, on='ticker', how='inner')
f3_audit = {
    'quote_time_log_distinct_tickers': int(tick_ql.ticker.nunique()),
    'quote_time_log_et_date_proxy_dates': int(tick_ql.slate_et_proxy.nunique()),
    'results_finalized_yesno_tickers': int(res.ticker.nunique()),
    'joined_tickers': int(f3_join.ticker.nunique()),
    'joined_et_date_proxy_dates': int(f3_join.slate_et_proxy.nunique()),
    'joined_date_min': str(f3_join.slate_et_proxy.min()), 'joined_date_max': str(f3_join.slate_et_proxy.max()),
}
print('    F3 audit', f3_audit, flush=True)

panel = panel.merge(res, on='ticker', how='inner')
print('    panel joined finalized outcomes', len(panel), 'slate dates', panel.slate_et.nunique(), flush=True)

# Map Kalshi ticker player -> pid using batch19 box roster (team + jersey + last name)
b19 = ext_raw.copy()
b19['last'] = b19['player'].str.split('.').str[-1].str.strip().str.lower()
b19['init'] = b19['player'].str.split('.').str[0].str.strip().str.lower()
b19['jersey'] = pd.to_numeric(b19['jersey'], errors='coerce')
b19['pid'] = b19['pid'].astype(str)
roster = b19.sort_values('date').groupby(['team', 'pid'], as_index=False).tail(1)[['team', 'pid', 'player', 'last', 'init', 'jersey', 'position']].copy()
# also history pids have names empty; add name from game_sim stage for historical pids not in b19
try:
    gsim = pq.read_table(os.path.join(ROOT, 'research/game_sim/stage/nhl_box_players.parquet')).to_pandas()
    gsim['pid'] = gsim['pid'].astype(str)
    gs = gsim.sort_values('slate_date_et').groupby(['team', 'pid'], as_index=False).tail(1)
    gs = gs.rename(columns={'last_name': 'last'})[['team', 'pid', 'last']]
    gs['last'] = gs['last'].astype(str).str.lower()
    # add pids missing from roster (by team+last)
    known = set(zip(roster['team'], roster['pid']))
    add = gs[[(t, p) not in known for t, p in zip(gs['team'], gs['pid'])]]
    if len(add):
        roster = pd.concat([roster, add.assign(player='', init='', jersey=np.nan, position='')], ignore_index=True)
except Exception as e:
    print('    gsim roster extend skipped', e)

def parse_code(code):
    # e.g. VGKJLAUZON5 -> team prefix (letters), last letters, trailing digits
    import re
    m = re.match(r'^([A-Z]+?)([A-Z]+?)(\d+)$', code)
    if not m:
        return None, None, None
    # ambiguous team split: try known teams prefixes
    for tl in (3, 2):
        if code[:tl] in team_set:
            rest = code[tl:]
            m2 = re.match(r'^([A-Z])([A-Z]+?)(\d+)$', rest)
            if m2:
                return code[:tl], m2.group(2).lower(), int(m2.group(3))
    return None, None, None

team_set = set(roster['team'].astype(str).unique())
panel['part3'] = panel['ticker'].str.split('-').str[2]
parsed = [parse_code(c) for c in panel['part3']]
panel['code_team'] = [x[0] for x in parsed]
panel['code_last'] = [x[1] for x in parsed]
panel['code_jersey'] = [x[2] for x in parsed]
panel['snap_last'] = panel['player'].astype(str).str.split().str[-1].str.lower()
panel['snap_init'] = panel['player'].astype(str).str[0].str.lower()

# match to roster by team + jersey + last, fallback team+last
rkey = {}
for _, r in roster.iterrows():
    if pd.isna(r['last']):
        continue
    key = (str(r['team']), int(r['jersey']) if pd.notna(r['jersey']) else -1, str(r['last']))
    rkey.setdefault(key, []).append(r['pid'])
rkey2 = {}
for _, r in roster.iterrows():
    if pd.isna(r['last']):
        continue
    rkey2.setdefault((str(r['team']), str(r['last'])), []).append(r['pid'])

def match_pid(row):
    team = row['team'] if row['team'] in team_set else row['code_team']
    last = row['snap_last']
    jer = row['code_jersey']
    jv = -1 if (jer is None or (isinstance(jer, float) and pd.isna(jer))) else int(jer)
    cands = rkey.get((team, jv, last), [])
    if len(cands) == 1:
        return cands[0]
    cands2 = rkey2.get((team, last), [])
    if len(cands2) == 1:
        return cands2[0]
    # try last-name variations (code_last)
    if row['code_last']:
        cands3 = rkey2.get((team, row['code_last']), [])
        if len(cands3) == 1:
            return cands3[0]
    return None

panel['pid'] = [match_pid(r) for _, r in panel.iterrows()]
print('    panel pid matched', panel['pid'].notna().sum(), '/', len(panel), flush=True)

# Features for panel legs: as-of prior stats from box (date < slate_et)
box_sorted = box.sort_values(['pid', 'date']).reset_index(drop=True)
# precompute per-pid arrays
pid_data = {}
for pid, sub in box_sorted.groupby('pid'):
    sub = sub.sort_values('date')
    dates = sub['date'].values
    toi = sub['toi'].astype(float).values
    pts = sub['pts'].astype(float).values
    goals = sub['goals'].astype(float).values
    sog = sub['sog'].astype(float).values
    pid_data[pid] = {
        'dates': dates,
        'cum_toi': np.concatenate([[0.0], np.cumsum(toi)]),
        'cum_pts': np.concatenate([[0.0], np.cumsum(pts)]),
        'cum_goals': np.concatenate([[0.0], np.cumsum(goals)]),
        'cum_sog': np.concatenate([[0.0], np.cumsum(sog)]),
        'toi': toi, 'pts': pts, 'goals': goals, 'sog': sog,
    }

def prior_player_feats(pid, slate_date):
    d = pid_data.get(str(pid))
    if d is None:
        return None
    k = np.searchsorted(d['dates'], slate_date, side='left')  # strictly earlier dates
    if k < 5:
        return None
    prior_gp = k
    prior_toi = d['cum_toi'][k] / k
    prior_pts_pg = d['cum_pts'][k] / k
    prior_goals_pg = d['cum_goals'][k] / k
    prior_sog_pg = d['cum_sog'][k] / k
    lo = max(0, k - 5)
    toi5 = d['toi'][lo:k].mean()
    return {
        'prior_gp': prior_gp, 'prior_toi': prior_toi, 'prior_pts_pg': prior_pts_pg,
        'prior_goals_pg': prior_goals_pg, 'prior_sog_pg': prior_sog_pg, 'toi5': toi5,
        'toi_trend': toi5 - prior_toi, 'log_gp': math.log1p(prior_gp),
    }

# team prior context as-of slate_date: use tg sorted by team,date
tg_sorted = tg.sort_values(['team', 'date']).reset_index(drop=True)
team_data = {}
for team, sub in tg_sorted.groupby('team'):
    sub = sub.sort_values('date')
    team_data[team] = {
        'dates': sub['date'].values,
        'gf': sub['gf'].astype(float).values,
        'ga': sub['ga'].astype(float).values,
        'cum_gf': np.concatenate([[0.0], np.cumsum(sub['gf'].astype(float).values)]),
        'cum_ga': np.concatenate([[0.0], np.cumsum(sub['ga'].astype(float).fillna(0).values)]),
    }

def prior_team_feats(team, opp, slate_date):
    td = team_data.get(team)
    if td is None:
        return {'team_gf_prior': np.nan, 'opp_ga_prior': np.nan, 'rest_capped': 14.0, 'b2b': 0.0, 'opp_b2b': 0.0}
    k = np.searchsorted(td['dates'], slate_date, side='left')
    team_gf = td['cum_gf'][k] / k if k > 0 else np.nan
    rest = np.nan
    if k > 0:
        last_d = pd.Timestamp(td['dates'][k - 1])
        rest = (pd.Timestamp(slate_date) - last_d).days
    rest_c = 14.0 if pd.isna(rest) else min(float(rest), 14.0)
    b2b = 1.0 if (not pd.isna(rest) and rest == 1) else 0.0
    od = team_data.get(opp)
    opp_ga = np.nan; opp_b2b = np.nan
    if od is not None:
        ko = np.searchsorted(od['dates'], slate_date, side='left')
        if ko > 0:
            opp_ga = od['cum_ga'][ko] / ko
            ore = (pd.Timestamp(slate_date) - pd.Timestamp(od['dates'][ko - 1])).days
            opp_b2b = 1.0 if ore == 1 else 0.0
    return {'team_gf_prior': team_gf, 'opp_ga_prior': opp_ga, 'rest_capped': rest_c, 'b2b': b2b, 'opp_b2b': opp_b2b}

# opp for panel legs: event_ticker KXNHLPTS-26DEC03UTAVGK -> home? snapshot doesn't give home/away; use games by date+team
if 'opp' not in panel.columns:
    opp2 = opp.rename(columns={'team': 'team', 'opp': 'opp'})
    panel = panel.merge(opp2, on=['date'] if False else ['slate_et', 'team'], how='left') if False else panel
# build date+team -> opp from nhl_games matching slate_et
opp_by_et = opp.rename(columns={'date': 'slate_et'})
panel = panel.merge(opp_by_et, on=['slate_et', 'team'], how='left')

feat_list = []
for i, row in panel.iterrows():
    pf = prior_player_feats(row['pid'], row['slate_et']) if row['pid'] is not None else None
    tf = prior_team_feats(row['team'], row['opp'] if pd.notna(row['opp']) else None, row['slate_et'])
    rec = {'pf_ok': pf is not None}
    if pf:
        rec.update(pf)
    rec.update(tf)
    feat_list.append(rec)
feat_df = pd.DataFrame(feat_list)
panel = pd.concat([panel.reset_index(drop=True), feat_df], axis=1)
panel['y'] = panel['y'].astype(int)
panel['model_p'] = np.nan
panel['p_raw'] = np.nan
print('    panel features ready; with player features', int(panel['pf_ok'].sum()), flush=True)

# Marginal model trained on historical seasons <= 2025-26
print('[3b] fitting marginal model on historical seasons <=2025-26', flush=True)
hist_elig = elig[elig['season'] <= 2025].copy()
for c in ['team_gf_prior', 'opp_ga_prior', 'rest_capped', 'b2b', 'toi_trend', 'log_gp']:
    hist_elig[c] = pd.to_numeric(hist_elig[c], errors='coerce')
hist_elig = hist_elig.dropna(subset=MARG_FEATS + ['y_pt'])
m_hist = make_model()
m_hist.fit(hist_elig[MARG_FEATS].astype(float), hist_elig['y_pt'].astype(int))
hist_cal_brier = None

pan_ok = panel[panel['pf_ok']].copy()
for c in MARG_FEATS:
    pan_ok[c] = pd.to_numeric(pan_ok[c], errors='coerce')
# fill team context missing with historical medians
for c in ['team_gf_prior', 'opp_ga_prior', 'rest_capped', 'b2b']:
    pan_ok[c] = pan_ok[c].fillna(hist_elig[c].median())
pan_ok['p_raw'] = m_hist.predict_proba(pan_ok[MARG_FEATS].astype(float))[:, 1]
pan_ok['slate_dt'] = pd.to_datetime(pan_ok['slate_et'])
pan_ok['split'] = np.where(pan_ok['slate_et'] <= '2026-12-10', 'train_dec03_10', 'test_dec11_plus')
print('    split counts', pan_ok.groupby('split').agg(n=('ticker', 'size'), dates=('slate_et', 'nunique'), games=('event_ticker', 'nunique')).to_dict(), flush=True)

# Platt calibration on Dec train dates (logit p_raw -> y)
train_dec = pan_ok[pan_ok['split'] == 'train_dec03_10']
test_dec = pan_ok[pan_ok['split'] == 'test_dec11_plus'].copy()
cal = LogisticRegression(C=1e6, max_iter=1000)
cal.fit(logit(train_dec['p_raw'].values).reshape(-1, 1), train_dec['y'].values)
pan_ok['p_model'] = cal.predict_proba(logit(pan_ok['p_raw'].values).reshape(-1, 1))[:, 1]
train_dec = pan_ok[pan_ok['split'] == 'train_dec03_10']
test_dec = pan_ok[pan_ok['split'] == 'test_dec11_plus'].copy()

# B1_market_close = last pregame kalshi mid (closing); Kalshi mid avg = mean mid across pregame snapshots
pan_ok['b1_close'] = pan_ok['mid'].astype(float)
pan_ok['b2_mid'] = pan_ok['kalshi_mid_avg'].astype(float)
train_dec = pan_ok[pan_ok['split'] == 'train_dec03_10']
test_dec = pan_ok[pan_ok['split'] == 'test_dec11_plus'].copy()

print('    test legs', len(test_dec), 'dates', test_dec.slate_et.nunique(), 'games', test_dec.event_ticker.nunique(), flush=True)

def model_eval(sub):
    out = {
        'n_legs': int(len(sub)), 'n_games': int(sub.event_ticker.nunique()), 'n_et_dates': int(sub.slate_et.nunique()),
        'hit_rate': float(sub['y'].mean()),
        'mean_p_model': float(sub['p_model'].mean()),
        'mean_b1_close': float(sub['b1_close'].mean()),
        'mean_b2_mid': float(sub['b2_mid'].mean()),
        'brier_model': brier(sub['y'], sub['p_model']),
        'brier_b1_close': brier(sub['y'], sub['b1_close']),
        'brier_b2_mid': brier(sub['y'], sub['b2_mid']),
        'logloss_model': logloss(sub['y'], sub['p_model']),
        'logloss_b1_close': logloss(sub['y'], sub['b1_close']),
        'logloss_b2_mid': logloss(sub['y'], sub['b2_mid']),
    }
    # cluster bootstrap dBrier vs b1
    d = (sub['b1_close'].values - sub['y'].values) ** 2 - (sub['p_model'].values - sub['y'].values) ** 2
    ci, p = cluster_boot_ci(d, sub['event_ticker'].values, n_boot=500)
    out['brier_improve_vs_b1'] = float(np.mean(d)); out['brier_improve_vs_b1_ci_game'] = ci; out['brier_improve_vs_b1_p'] = p
    return out

eval_cells = {
    'all_test_legs': model_eval(test_dec),
    'rank_top2': model_eval(test_dec[test_dec['prior_toi'] >= test_dec['prior_toi'].quantile(0.80)]),
    'ask_0.15_0.65': model_eval(test_dec[(test_dec['yes_ask'].between(0.15, 0.65))]),
}
print(json.dumps(eval_cells, indent=1), flush=True)

# ROI cells (taker at real asks; spread<=0.05; fee exact)
def roi_cell(sub, side, edge_floor):
    rows = []
    _n_loop = 0; _n_spr = 0; _n_edge = 0
    for _, r in sub.iterrows():
        _n_loop += 1
        y = r['y']
        if side == 'yes':
            ask = float(r['yes_ask']); spread = float(r['yes_ask'] - r['yes_bid']); p = float(r['p_model'])
            edge = p - ask
        else:
            ask = float(r['no_ask']); spread = float(r['no_ask'] - r['no_bid']); p = 1.0 - float(r['p_model'])
            edge = p - ask
        fee = float(fee_taker(ask))
        if ask <= 0.02 or ask >= 0.98 or spread > 0.050001 or spread < 0:
            continue
        _n_spr += 1
        if edge - fee >= edge_floor:
            _n_edge += 1
            yside = y if side == 'yes' else 1 - y
            profit = yside - ask - fee
            cost = ask + fee
            rows.append((r['ticker'], r['event_ticker'], r['slate_et'], yside, ask, fee, profit, cost, edge, p))
    if edge_floor == 0.0 and side == 'yes':
        print('    ROI_DEBUG', {'loop': _n_loop, 'pass_spread': _n_spr, 'pass_edge': _n_edge, 'rows': len(rows)}, flush=True)
    if not rows:
        return {'side': side, 'edge_floor': edge_floor, 'n_bets': 0, 'n_et_dates': 0, 'roi': None}
    df = pd.DataFrame(rows, columns=['ticker', 'game', 'et_date', 'y', 'ask', 'fee', 'profit', 'cost', 'edge', 'p'])
    roi = float(df['profit'].sum() / df['cost'].sum())
    roi_per = (df['profit'] / df['cost']).values
    ci_g, p_g = cluster_boot_ci(roi_per, df['game'].values, n_boot=600)
    ci_d, p_d = cluster_boot_ci(roi_per, df['et_date'].values, n_boot=600)
    return {
        'side': side, 'edge_floor': edge_floor, 'n_bets': int(len(df)),
        'n_et_dates': int(df.et_date.nunique()), 'n_games': int(df.game.nunique()),
        'mean_ask': float(df['ask'].mean()), 'hit_rate': float(df['y'].mean()),
        'mean_edge': float(df['edge'].mean()),
        'fee_adjusted_roi_pct': roi * 100,
        'roi_ci_game_95_pct': [ci_g[0] * 100, ci_g[1] * 100],
        'roi_ci_etdate_95_pct': [ci_d[0] * 100, ci_d[1] * 100],
        'p_game': p_g, 'p_etdate': p_d,
    }

# spread / edge diagnostics on test legs
_sp = (test_dec['yes_ask'] - test_dec['yes_bid']).astype(float)
_nospread = test_dec[(_sp <= 0.050001) & (_sp >= 0) & (test_dec['yes_ask'] > 0.02) & (test_dec['yes_ask'] < 0.98)]
_diag = {
    'n_test_legs': int(len(test_dec)),
    'spread_quantiles': {str(q): float(_sp.quantile(q)) for q in (0.1, 0.25, 0.5, 0.75, 0.9)},
    'n_spread_le_0.05': int(len(_nospread)),
    'n_spread_le_0.05_dates': int(_nospread['slate_et'].nunique()) if len(_nospread) else 0,
    'n_model_minus_ask_pos': int(((_nospread['p_model'] - _nospread['yes_ask']) > 0).sum()) if len(_nospread) else 0,
    'n_model_minus_noask_pos': int((((1 - _nospread['p_model']) - _nospread['no_ask']) > 0).sum()) if len(_nospread) else 0,
    'n_spread_le_0.10': int(((_sp <= 0.100001) & (_sp >= 0) & (test_dec['yes_ask'] > 0.02) & (test_dec['yes_ask'] < 0.98)).sum()),
}
print('    spread diagnostics', json.dumps(_diag), flush=True)
roi_cells = {}
roi_pvals = {}
for side in ('yes', 'no'):
    for ef in (0.0, 0.02, 0.05):
        key = f'{side}_edge{ef}'
        r = roi_cell(test_dec, side, ef)
        roi_cells[key] = r
        roi_pvals[key] = r.get('p_game')
# sensitivity with spread <= 0.10 (separate family noted)
def roi_cell_spread(sub, side, edge_floor, spread_cap):
    rows = []
    for _, r in sub.iterrows():
        y = r['y']
        if side == 'yes':
            ask = float(r['yes_ask']); spread = float(r['yes_ask'] - r['yes_bid']); p = float(r['p_model'])
        else:
            ask = float(r['no_ask']); spread = float(r['no_ask'] - r['no_bid']); p = 1.0 - float(r['p_model'])
        edge = p - ask; fee = float(fee_taker(ask))
        if ask <= 0.02 or ask >= 0.98 or spread > spread_cap + 1e-6 or spread < 0:
            continue
        if edge - fee >= edge_floor:
            yside = y if side == 'yes' else 1 - y
            rows.append((r['event_ticker'], r['slate_et'], yside, ask, fee, yside - ask - fee, ask + fee, edge))
    if not rows:
        return {'side': side, 'edge_floor': edge_floor, 'spread_cap': spread_cap, 'n_bets': 0, 'n_et_dates': 0, 'fee_adjusted_roi_pct': None}
    df = pd.DataFrame(rows, columns=['game', 'et_date', 'y', 'ask', 'fee', 'profit', 'cost', 'edge'])
    roi = float(df['profit'].sum() / df['cost'].sum())
    rp = (df['profit'] / df['cost']).values
    ci_g, p_g = cluster_boot_ci(rp, df['game'].values, n_boot=600)
    ci_d, p_d = cluster_boot_ci(rp, df['et_date'].values, n_boot=600)
    return {'side': side, 'edge_floor': edge_floor, 'spread_cap': spread_cap, 'n_bets': int(len(df)),
            'n_et_dates': int(df.et_date.nunique()), 'n_games': int(df.game.nunique()),
            'mean_ask': float(df['ask'].mean()), 'hit_rate': float(df['y'].mean()),
            'fee_adjusted_roi_pct': roi * 100,
            'roi_ci_game_95_pct': [ci_g[0] * 100, ci_g[1] * 100],
            'roi_ci_etdate_95_pct': [ci_d[0] * 100, ci_d[1] * 100], 'p_game': p_g, 'p_etdate': p_d}
for side in ('yes', 'no'):
    for ef in (0.0,):
        key = f'{side}_edge{ef}_spread010'
        roi_cells[key] = roi_cell_spread(test_dec, side, ef, 0.10)
roi_adj = bh_holm(roi_pvals)
for k in roi_cells:
    roi_cells[k].update(roi_adj.get(k, {}))
print('    ROI cells', json.dumps(roi_cells, indent=1), flush=True)

# Price-matched placebo: for each selected bet in best (all) cell compare to random test legs matched ask +/-0.02
placebo = {}
for side in ('yes', 'no'):
    key = f'{side}_edge0.0'
    # rebuild selected rows and pool
    sel = []
    pool = []
    for _, r in test_dec.iterrows():
        if side == 'yes':
            ask_y, ask_s, spread, p = r['yes_ask'], r['yes_ask'], r['yes_ask'] - r['yes_bid'], r['p_model']
        else:
            ask_y, ask_s, spread, p = r['no_ask'], r['no_ask'], r['no_ask'] - r['no_bid'], 1 - r['p_model']
        if ask_s <= 0.02 or ask_s >= 0.98 or spread > 0.050001:
            continue
        fee = float(fee_taker(ask_s)); yside = r['y'] if side == 'yes' else 1 - r['y']
        pool.append((ask_s, yside, fee))
        if p - ask_s - fee >= 0:
            sel.append((ask_s, yside, fee))
    if len(sel) < 5 or len(pool) < 10:
        placebo[key] = {'n_selected': len(sel), 'p_perm': None}
        continue
    sel_roi = np.mean([(y - a - f) / (a + f) for a, y, f in sel])
    pool_arr = np.array(pool)
    perm = []
    for _ in range(500):
        picks = []
        for a, y, f in sel:
            cand = pool_arr[np.abs(pool_arr[:, 0] - a) <= 0.02]
            if len(cand) == 0:
                cand = pool_arr
            picks.append(cand[RNG.integers(len(cand))])
        picks = np.array(picks)
        perm.append(np.mean((picks[:, 1] - picks[:, 0] - picks[:, 2]) / (picks[:, 0] + picks[:, 2])))
    perm = np.array(perm)
    p_perm = float(2 * min(np.mean(perm >= sel_roi), np.mean(perm <= sel_roi)))
    placebo[key] = {'n_selected': len(sel), 'selected_roi_pct': float(sel_roi * 100),
                    'placebo_mean_roi_pct': float(perm.mean() * 100), 'p_perm': p_perm}
print('    placebo', json.dumps(placebo, indent=1), flush=True)

# ---------------------------------------------------------------------------
# 4. Dec-2026 same-team point pair diagnostic (no RFQ combo price -> no ROI claim)
# ---------------------------------------------------------------------------
print('[4] Dec pair joint diagnostic', flush=True)
# Compute pair_coscore and prior TOI rank for test-dec teams using box through Dec 26
# Use last full pair model trained on all seasons <=2025-26
marg_hist_rows = elig[elig['season'] <= 2025].copy()
marg_hist_rows = marg_hist_rows.dropna(subset=MARG_FEATS + ['y_pt'])
m_marg_all = make_model(); m_marg_all.fit(marg_hist_rows[MARG_FEATS].astype(float), marg_hist_rows['y_pt'].astype(int))
# final pair models trained on seasons <=2025
all_tr = pairs[pairs['season'] <= 2025].copy()
el = elig[['date_i', 'team_i', 'pid_i'] + MARG_FEATS].copy()
med_all = marg_hist_rows[MARG_FEATS].apply(pd.to_numeric, errors='coerce').median()
el['p_marg'] = m_marg_all.predict_proba(el[MARG_FEATS].astype(float).fillna(med_all))[:, 1].astype('float32')
pm_map = el.set_index(['date_i', 'team_i', 'pid_i'])['p_marg']
all_tr['p_a'] = pm_map.reindex(pd.MultiIndex.from_arrays([all_tr['date_i'], all_tr['team_i'], all_tr['pid_a']])).values.astype('float32')
all_tr['p_b'] = pm_map.reindex(pd.MultiIndex.from_arrays([all_tr['date_i'], all_tr['team_i'], all_tr['pid_b']])).values.astype('float32')
all_tr = all_tr.dropna(subset=['p_a', 'p_b']).copy()
all_tr['logit_p_a'] = logit(all_tr['p_a'].values).astype('float32'); all_tr['logit_p_b'] = logit(all_tr['p_b'].values).astype('float32')
all_tr['min_gp_log'] = np.log1p(all_tr['min_gp']).astype('float32')
all_tr['coscore_x_top2'] = (all_tr['pair_coscore_rate'] * all_tr['top2_pair']).astype('float32')
all_tr['toi_concentration'] = np.abs(all_tr['toi_a'] - all_tr['toi_b']).astype('float32')
for c in PAIR_BASE + PAIR_EXTRA:
    all_tr[c] = pd.to_numeric(all_tr[c], errors='coerce')
    all_tr[c] = all_tr[c].fillna(all_tr[c].median()).astype('float32')
m_pair_base = make_model(); m_pair_base.fit(all_tr[PAIR_BASE].astype('float64'), all_tr['y_both'].astype(int))
m_pair_full = make_model(); m_pair_full.fit(all_tr[PAIR_BASE + PAIR_EXTRA].astype('float64'), all_tr['y_both'].astype(int))
team_inv = {t: i for i, t in enumerate(pd.Categorical(box['team']).categories)}
pid_inv = {p: i for i, p in enumerate(pd.Categorical(box['pid']).categories)}

# Build same-team same-game pairs among test_dec legs
pair_rows = []
for (game, team), sub in test_dec.groupby(['event_ticker', 'team']):
    sub = sub.drop_duplicates('pid').dropna(subset=['pid'])
    recs = sub.to_dict('records')
    for i in range(len(recs)):
        for j in range(i + 1, len(recs)):
            a, b = recs[i], recs[j]
            pair_rows.append((a['ticker'], b['ticker'], game, team, a['slate_et'], a['pid'], b['pid'], a['p_model'], b['p_model'],
                              a['prior_toi'], b['prior_toi'], a['toi5'], b['toi5'], a['toi_trend'], b['toi_trend'],
                              min(a['prior_gp'], b['prior_gp']), a['team_gf_prior'], a['opp_ga_prior'], a['rest_capped'],
                              a['b2b'], a['opp_b2b'], a['y'], b['y']))
dec_pairs = pd.DataFrame(pair_rows, columns=['tick_a', 'tick_b', 'game', 'team', 'slate_et', 'pid_a', 'pid_b', 'p_a_model', 'p_b_model',
                                             'toi_a', 'toi_b', 'toi5_a', 'toi5_b', 'trend_a', 'trend_b', 'min_gp',
                                             'team_gf_prior', 'opp_ga_prior', 'rest_capped', 'b2b', 'opp_b2b', 'y_a', 'y_b'])
if len(dec_pairs):
    dec_pairs['y_both'] = ((dec_pairs['y_a'] == 1) & (dec_pairs['y_b'] == 1)).astype(int)
    # rank within team as of slate date from prior_toi: approximate using model-feature prior_toi across all box team players as-of date
    # simpler: build pregame team TOI ranking using player prior_toi from panel + full box roster as-of date
    # compute per team/date prior TOI rank over all players active (prior_gp>=5) using pid_data cumulative toi
    rank_cache = {}
    def get_rank(team, slate_et, pid, toi_val):
        key = (team, slate_et)
        if key not in rank_cache:
            # all pids seen for team in box up to date
            sub = box[(box['team'] == team) & (box['date'] < slate_et)]
            last = sub.sort_values('date').groupby('pid').tail(1)
            tois = []
            for _, r in last.iterrows():
                d = pid_data.get(str(r['pid']))
                if d is None:
                    continue
                k = np.searchsorted(d['dates'], slate_et, side='left')
                if k >= 5:
                    tois.append((r['pid'], d['cum_toi'][k] / k))
            tois.sort(key=lambda x: -x[1])
            rank_cache[key] = {p: i + 1 for i, (p, _) in enumerate(tois)}
        ranks = rank_cache[key]
        return ranks.get(str(pid), 12), len(ranks)
    dec_pairs['r_a'] = [get_rank(t, d, p, None)[0] for t, d, p in zip(dec_pairs['team'], dec_pairs['slate_et'], dec_pairs['pid_a'])]
    dec_pairs['r_b'] = [get_rank(t, d, p, None)[0] for t, d, p in zip(dec_pairs['team'], dec_pairs['slate_et'], dec_pairs['pid_b'])]
    dec_pairs['r_a'] = dec_pairs['r_a'].clip(upper=12); dec_pairs['r_b'] = dec_pairs['r_b'].clip(upper=12)
    # pair coscore history through Dec 26 from co_df (only rows with date<slate) -> approximate using co_df last state
    # as-of pair co-score history (strictly earlier ET game dates): build from box rows date < slate
    def coscore_asof(team, pa, pb, slate_et):
        ti = team_inv.get(team); pia = pid_inv.get(str(pa)); pib = pid_inv.get(str(pb))
        if ti is None or pia is None or pib is None:
            return 0, 0.0
        lo, hi = (pia, pib) if pia < pib else (pib, pia)
        sub = box[(box['team_i'] == ti) & (box['date'] < slate_et) & (box['prior_gp'] >= 1) &
                  (box['pid_i'].isin([lo, hi]))][['date_i', 'pid_i', 'y_pt']]
        if len(sub) == 0:
            return 0, 0.0
        piv = sub.assign(dummy=1).pivot_table(index='date_i', columns='pid_i', values='y_pt', aggfunc='max')
        if lo not in piv.columns or hi not in piv.columns:
            return 0, 0.0
        both_series = ((piv[lo] == 1) & (piv[hi] == 1)).astype(int)
        gp = int(len(piv)); b = int(both_series.sum())
        return gp, (b / gp if gp else 0.0)
    cc = [coscore_asof(t, a, b, d) for t, a, b, d in zip(dec_pairs['team'], dec_pairs['pid_a'], dec_pairs['pid_b'], dec_pairs['slate_et'])]
    dec_pairs['pair_prior_gp'] = [x[0] for x in cc]
    dec_pairs['pair_coscore_rate'] = [x[1] for x in cc]
    dec_pairs['top2_pair'] = ((dec_pairs['r_a'] == 1) & (dec_pairs['r_b'] == 2)).astype(int)
    dec_pairs['toi_sum'] = dec_pairs['toi_a'] + dec_pairs['toi_b']
    dec_pairs['trend_sum'] = dec_pairs['trend_a'] + dec_pairs['trend_b']
    dec_pairs['scoring_env'] = dec_pairs['team_gf_prior'] * dec_pairs['opp_ga_prior']
    dec_pairs['min_gp_log'] = np.log1p(dec_pairs['min_gp'])
    dec_pairs['coscore_x_top2'] = dec_pairs['pair_coscore_rate'] * dec_pairs['top2_pair']
    dec_pairs['toi_concentration'] = (dec_pairs['toi_a'] - dec_pairs['toi_b']).abs()
    dec_pairs['logit_p_a'] = logit(dec_pairs['p_a_model']); dec_pairs['logit_p_b'] = logit(dec_pairs['p_b_model'])
    for c in PAIR_BASE + PAIR_EXTRA:
        dec_pairs[c] = pd.to_numeric(dec_pairs[c], errors='coerce')
        dec_pairs[c] = dec_pairs[c].fillna(all_tr[c].median() if all_tr[c].notna().any() else 0)
    dec_pairs['p_joint_base'] = m_pair_base.predict_proba(dec_pairs[PAIR_BASE])[:, 1]
    dec_pairs['p_joint_full'] = m_pair_full.predict_proba(dec_pairs[PAIR_BASE + PAIR_EXTRA])[:, 1]
    dec_pairs['p_indep_diag'] = dec_pairs['p_a_model'] * dec_pairs['p_b_model']
    dec_pair_summary = {
        'n_same_team_pairs': int(len(dec_pairs)), 'n_games': int(dec_pairs.game.nunique()),
        'n_et_dates': int(dec_pairs.slate_et.nunique()),
        'obs_joint': float(dec_pairs.y_both.mean()),
        'indep_product_diag': float(dec_pairs.p_indep_diag.mean()),
        'model_joint_base_mean': float(dec_pairs.p_joint_base.mean()),
        'model_joint_full_mean': float(dec_pairs.p_joint_full.mean()),
        'brier_model_base': brier(dec_pairs.y_both, dec_pairs.p_joint_base),
        'brier_model_full': brier(dec_pairs.y_both, dec_pairs.p_joint_full),
        'brier_indep_diag': brier(dec_pairs.y_both, dec_pairs.p_indep_diag),
        'logloss_model_base': logloss(dec_pairs.y_both, dec_pairs.p_joint_base),
        'logloss_indep_diag': logloss(dec_pairs.y_both, dec_pairs.p_indep_diag),
        'note': 'Diagnostic only: no real RFQ/combo joint ask for arbitrary same-team pairs; indep product is decomposition reference, not an SGP pricing baseline.',
    }
    if dec_pairs['y_both'].sum() == 0:
        dec_pair_summary['warning'] = 'zero observed joint hits in test pairs'
else:
    dec_pair_summary = {'n_same_team_pairs': 0}

# RFQ/combo audit: same-team KXNHLPTS pairs and real combos
print('[5] RFQ/combo audit', flush=True)
combo = pq.read_table(os.path.join(ROOT, 'research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet')).to_pandas()
nhlp = combo[combo['market_ticker'].astype(str).str.startswith('KXNHLPTS')].copy()
nhlp['part3'] = nhlp['market_ticker'].str.split('-').str[2]
nhlp['player_code'] = nhlp['part3'].str.replace(r'\d+$', '', regex=True)
nhlp['team_code'] = nhlp['player_code'].str[:3]
same_team_pairs = 0
combo_has_pair = set()
for tick, sub in nhlp.groupby('ticker'):
    teams = sub['team_code'].tolist()
    # decode same-team legitimately via snapshot player/team map if possible; conservative using team prefix
    from collections import Counter
    cnt = Counter(teams)
    if any(v >= 2 for v in cnt.values()):
        same_team_pairs += 1
        combo_has_pair.add(tick)
real_combos = []
legs_files = {}
for line in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl')):
    try:
        r = json.loads(line)
    except Exception:
        continue
    lf = r.get('legs_file')
    npts = 0
    if lf and os.path.exists(os.path.join(ROOT, lf)):
        try:
            legs = json.load(open(os.path.join(ROOT, lf)))
            txt = json.dumps(legs)
            npts = txt.count('KXNHLPTS')
        except Exception:
            npts = 0
    if npts >= 2:
        real_combos.append({'id': r.get('id'), 'placed_at': r.get('placed_at'), 'nhlpts_mentions': npts, 'legs_file': lf})
rfq_audit = {
    'kalshi_combo_legs_with_nhlpts': int(nhlp['ticker'].nunique()),
    'combos_with_ge2_nhlpts_same_team_prefix': int(len(combo_has_pair)),
    'real_rfq_combos_with_ge2_nhlpts_mentions': len(real_combos),
    'note': 'No real RFQ combo joint price for arbitrary same-team NHL point pairs; pair pricing verdict INCONCLUSIVE.',
}

# Maker simulator (diagnostic only; no maker claim)
maker_diag = None
sim_script = os.path.join(OUT, 'fbq_ac1228_4_work/inputs/maker_fill_simulator.py')
sim_parquet = os.path.join(OUT, 'fbq404_work/shadow_sim.parquet')
if os.path.exists(sim_script) and os.path.exists(sim_parquet):
    try:
        import subprocess
        r = subprocess.run(['python3', sim_script, '--help'], capture_output=True, text=True, timeout=60)
        usage = (r.stdout or '') + (r.stderr or '')
        maker_diag = {'script_exists': True, 'sim_parquet_exists': True, 'help_first': usage[:500]}
    except Exception as e:
        maker_diag = {'error': str(e)}

# ---------------------------------------------------------------------------
# 6. Save compact metrics
# ---------------------------------------------------------------------------
verdict = 'NO EDGE'
# Determine pass/fail logically from data
best_roi = None
for k, v in roi_cells.items():
    if v.get('fee_adjusted_roi_pct') is not None and v.get('n_bets', 0) >= 50 and v.get('n_et_dates', 0) >= 15:
        best_roi = max([v['fee_adjusted_roi_pct']] + ([best_roi] if best_roi is not None else []))
gate_notes = []
test_dates = int(test_dec.slate_et.nunique())
if test_dates < 15:
    gate_notes.append(f'test window has {test_dates} ET dates (<15 required for EDGE)')
if len(dec_pairs) and dec_pairs['y_both'].sum() == 0:
    gate_notes.append('zero observed joint hits among Dec test same-team pairs; pair RFQ joint prices unavailable (INCONCLUSIVE for pair pricing)')
metrics = {
    'study': 'FBQ-884',
    'title': 'NHL same-team skater point co-occurrence by TOI rank (PP-TOI unavailable)',
    'run_date': '2026-12-28',
    'verdict': verdict,
    'edge': False,
    'deployable_fix': False,
    'confidence': 'moderate',
    'strongest_counterargument': 'PP-TOI and actual line combinations are absent; TOI rank is a crude proxy, and Kalshi Dec-2026 test window has fewer than 15 ET dates and no real RFQ joint prices for arbitrary same-team pairs, so no pair-level profitability can be claimed.',
    'data_audit': {
        'pp_toi_available': False,
        'toi_only_proxy': True,
        'nhl_box_history_rows': int(len(hist)), 'nhl_box_history_dates': [str(hist.date.min()), str(hist.date.max())],
        'batch19_box_rows_used_after_1215': int(len(ext)), 'combined_box_rows': int(len(box)),
        'combined_team_games': int(box.groupby(['date', 'team']).ngroups),
        'seasons': sorted([int(x) for x in pairs['season'].dropna().unique()]),
        'f3_global_audit': f3_audit,
        'dec_panel_tickers': int(len(panel)), 'dec_panel_matched_pid': int(panel['pid'].notna().sum()),
        'dec_panel_finalized_legs': int(len(pan_ok)),
        'dec_panel_et_dates': int(pan_ok.slate_et.nunique()),
        'dec_train_dates': sorted(train_dec.slate_et.unique().tolist()),
        'dec_test_dates': sorted(test_dec.slate_et.unique().tolist()),
        'synthetic_ask_used': False,
        'maker_roi_claim_made': False,
    },
    'historical_wf_pair': {
        'folds': hist_folds,
        'frames': 'train seasons < test season, expanding; 2023-24 burn-in only (no test), 2024-25, 2025-26, 2026-27 OOS',
        'feature_note': 'PP TOI absent in nhl_box_history and raw box; TOI rank only. Candidate features: toi_trend (TOI hot-hand), scoring_env (team prior GF x opp prior GA), b2b/rest fatigue, pair_coscore_rate persistence, toi_concentration.',
        'lift_by_toi_rank_cell': cell_rows,
        'feature_discovery_wf': feat_rows,
    },
    'dec2026_kalshi': {
        'model_eval': eval_cells,
        'roi_cells': roi_cells,
        'spread_diagnostics': _diag,
        'price_matched_placebo': placebo,
        'test_legs': int(len(test_dec)),
        'test_et_dates': int(test_dec.slate_et.nunique()),
        'test_games': int(test_dec.event_ticker.nunique()),
    },
    'dec2026_pair_diagnostic': dec_pair_summary,
    'rfq_combo_audit': rfq_audit,
    'maker_diagnostic': maker_diag,
    'gate_notes': gate_notes,
    'next_branches': [
        'Obtain PP-TOI / line combination data and real RFQ combo quotes for same-team NHL point pairs; rerun pair joint pricing on a 15+ ET-date forward panel.',
        'Test pair co-occurrence in the two-leg RFQ surface where real combo asks exist (cross-category combos) instead of proxy pairs.'
    ],
}
with open(os.path.join(OUT, 'fbq884_corr_nhl_same_team_skater_point_stacks.json'), 'w') as f:
    json.dump(metrics, f, indent=1, default=str)
print('[6] wrote metrics JSON', flush=True)
print('VERDICT', verdict, gate_notes, flush=True)
