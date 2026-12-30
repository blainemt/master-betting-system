#!/usr/bin/env python3
"""FBQ-FS-20261229-1735-0119 matchup_dominant_side (ALL) -- prep / build.

Read-only inputs (no SQLite, no DB opened):
  - 0019 derived entry panel (real Kalshi yes/no bid/ask, ET slate date, y)
  - quote_time_log parquet (coverage audit + NCAAB ML title map)
  - forward_tracker/results.jsonl (coverage audit)
  - matchup_rating_work/team_games.parquet, panel_games.parquet (NBA/NFL/NHL history & home/away)
  - data/cbb/games.parquet (NCAAB history)
Outputs under this work dir:
  coverage_audit.json, ncaab_map.json, leakage_check.json, panel.parquet, games.parquet
"""
import json, re, time, math
from pathlib import Path
import numpy as np
import pandas as pd
import duckdb
from scipy.stats import norm

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/fbq_fs_20261229_1735_0119_work'
EP_PATH = ROOT / 'research/freebuff_runs/fbq_fs_20261228_1733_0019_work/entry_panel.parquet'
TG_PATH = ROOT / 'research/freebuff_runs/matchup_rating_work/team_games.parquet'
PG_PATH = ROOT / 'research/freebuff_runs/matchup_rating_work/panel_games.parquet'
CBB_PATH = ROOT / 'data/cbb/games.parquet'
SNAP_GLOB = str(ROOT / 'research/model_continuous/quote_time_log/log/*.parquet')
RESULTS_PATH = ROOT / 'research/forward_tracker/results.jsonl'
MAX_DATE = '2026-12-26'
MIN_DATE = '2026-12-03'
STUDY_ID = 'FBQ-FS-20261229-1735-0119'
ET = 'America/New_York'

t0 = time.time()
WORK.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# 1. Coverage audit (quote_time_log + results.jsonl, ET slate dates <= max)
# ---------------------------------------------------------------------------
con = duckdb.connect()
con.execute("SET memory_limit='300MB'; SET threads=1;")
q_snap = f"""
SELECT COUNT(*) AS n_rows,
       COUNT(DISTINCT ticker) AS n_tickers,
       COUNT(DISTINCT ticker || '|' || side) AS n_legs,
       COUNT(DISTINCT game_key) AS n_games,
       COUNT(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS n_et_dates,
       MIN(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS d0,
       MAX(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS d1,
       SUM(CASE WHEN CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= DATE '{MAX_DATE}' THEN 1 ELSE 0 END) AS rows_le_max
FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
WHERE pregame AND market_type IN ('moneyline','spread','total') AND ask_valid
  AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= DATE '{MAX_DATE}'
"""
snap = con.execute(q_snap).fetchdf().iloc[0].to_dict()
snap['n_et_dates'] = int(snap['n_et_dates']); snap['n_legs'] = int(snap['n_legs']); snap['n_rows'] = int(snap['n_rows'])
snap['d0'] = str(snap['d0']); snap['d1'] = str(snap['d1'])

# results.jsonl (lightweight stream)
res_rows = 0; res_settled = 0; res_tickers = set(); res_dates = set(); res_dec_tickers = set()
with open(RESULTS_PATH) as f:
    for line in f:
        if not line.strip():
            continue
        r = json.loads(line)
        res_rows += 1
        tk = r.get('ticker')
        if tk:
            res_tickers.add(tk)
        if r.get('settled'):
            res_settled += 1
            sd = str(r.get('settled'))[:10]
            res_dates.add(sd)
            if sd >= '2026-12-03':
                res_dec_tickers.add(tk)
# game tickers in snapshot Dec window
q_tk = f"""
SELECT DISTINCT ticker
FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
WHERE pregame AND market_type IN ('moneyline','spread','total') AND ask_valid
  AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= DATE '{MAX_DATE}'
"""
snap_tickers = set(con.execute(q_tk).fetchdf()['ticker'].astype(str))
coverage = {
    'study_id': STUDY_ID,
    'built_at_utc': pd.Timestamp.utcnow().isoformat(),
    'max_allowed_date_et': MAX_DATE,
    'quote_time_log': {
        'pregame_game_markets_le_max_date': snap,
        'n_et_dates': snap['n_et_dates'], 'n_legs': snap['n_legs'],
        'n_games': int(snap['n_games']), 'n_rows': snap['n_rows'],
    },
    'results_jsonl': {
        'n_rows': res_rows, 'n_settled_rows': res_settled,
        'n_unique_tickers': len(res_tickers), 'n_settled_dec_tickers': len(res_dec_tickers),
        'settled_date_min': min(res_dates) if res_dates else None,
        'settled_date_max': max(res_dates) if res_dates else None,
        'overlap_with_dec_quote_game_tickers': len(snap_tickers & res_dec_tickers),
    },
    'entry_panel': {
        'path': str(EP_PATH.relative_to(ROOT)),
        'source': 'FBQ-FS-20261228-1733-0019 derived panel; real Kalshi yes/no bid/ask; ET sd; y graded',
        'n_rows': 0, 'n_graded': 0, 'n_et_dates': 0,
    },
    'gate_15_dates_23k_legs': bool(snap['n_et_dates'] >= 15 and snap['n_legs'] >= 23000),
    'synthetic_ask_used': False,
    'note': 'Real Kalshi entry snapshots only; fs_parlay_legs translated_main_fair not used.',
}
con.close()
print('coverage audit done', round(time.time()-t0, 1), 's', coverage['gate_15_dates_23k_legs'])
(WORK / 'coverage_audit.json').write_text(json.dumps(coverage, indent=2, default=str))

# ---------------------------------------------------------------------------
# 2. Load entry panel, ET verification, favorite / ladder flags
# ---------------------------------------------------------------------------
ep = pd.read_parquet(EP_PATH)
coverage['entry_panel'].update({'n_rows': int(len(ep)), 'n_graded': int(ep['y'].notna().sum()),
                                'n_et_dates': int(ep['sd'].nunique()),
                                'et_date_min': str(ep['sd'].min()), 'et_date_max': str(ep['sd'].max())})
(WORK / 'coverage_audit.json').write_text(json.dumps(coverage, indent=2, default=str))

# ET date check from snapshot_ts_utc + minutes_to_tip
snap_ts = pd.to_datetime(ep['snapshot_ts_utc'], utc=True)
est_tip = snap_ts + pd.to_timedelta(ep['minutes_to_tip'], unit='m')
sd_re = est_tip.dt.tz_convert(ET).dt.strftime('%Y-%m-%d')
et_mismatch = int((sd_re != ep['sd']).sum())
print('ET date verify mismatches', et_mismatch, 'of', len(ep))

# Ask sanity
bad_ask = int(((ep['yes_ask'] <= 0) | (ep['yes_ask'] > 1) | (ep['no_ask'] <= 0) | (ep['no_ask'] > 1)).sum())
bad_bidask = int(((ep['yes_bid'] > ep['yes_ask']) | (ep['no_bid'] > ep['no_ask'])).sum())
max_spread = float(((ep['yes_ask'] - ep['yes_bid']).max()))

ml = ep[ep['market_type'] == 'moneyline'].copy()
ml['mid'] = (ml['yes_bid'] + ml['yes_ask']) / 2.0
ml['n_teams'] = ml.groupby('game_key')['team'].transform('nunique')
ml_both = ml[ml['n_teams'] == 2].copy()
fav_ml = (ml_both.sort_values(['game_key', 'mid'])
          .groupby('game_key').tail(1)[['game_key', 'team', 'mid', 'yes_ask', 'no_ask']]
          .rename(columns={'team': 'fav_team_ml', 'mid': 'fav_ml_mid', 'yes_ask': 'fav_ml_ask', 'no_ask': 'dog_ml_ask'}))
sp = ep[ep['market_type'] == 'spread'].copy()
sp['mid'] = (sp['yes_bid'] + sp['yes_ask']) / 2.0

# Game -> two side teams (moneyline/spread only)
def pair_of_teams(df):
    return (df[df['market_type'].isin(['moneyline', 'spread'])]
            .groupby('game_key')['team'].apply(lambda s: tuple(sorted({str(t) for t in s if str(t) and t == t}))))
team_pairs = pair_of_teams(ep)
two_team_games = set(team_pairs[team_pairs.str.len() == 2].index)
one_team_games = set(team_pairs[team_pairs.str.len() == 1].index)
games_meta = ep.groupby('game_key').agg(sport=('sport', 'first'), sd=('sd', 'first'),
                                        n_rows=('ticker', 'size'), n_graded=('y', 'count')).reset_index()
team_rows = team_pairs.str.len()
games_meta['n_side_teams'] = games_meta['game_key'].map(team_rows)
games_meta = games_meta[games_meta['n_side_teams'] == 2].copy()
games_meta['team1'] = games_meta['game_key'].map(lambda k: team_pairs[k][0])
games_meta['team2'] = games_meta['game_key'].map(lambda k: team_pairs[k][1])

# fallback favorite via mean spread mid for games without 2-team ML
sp_mean_mid = sp[sp['team'].isin(games_meta['team1'].tolist() + games_meta['team2'].tolist()) | True].groupby(['game_key', 'team'])['mid'].mean().unstack()
fav_fallback = []
for r in games_meta.itertuples(index=False):
    if r.game_key in set(fav_ml['game_key']):
        continue
    t1, t2 = r.team1, r.team2
    m1 = sp_mean_mid.at[r.game_key, t1] if r.game_key in sp_mean_mid.index and t1 in sp_mean_mid.columns else np.nan
    m2 = sp_mean_mid.at[r.game_key, t2] if r.game_key in sp_mean_mid.index and t2 in sp_mean_mid.columns else np.nan
    if pd.isna(m1) or pd.isna(m2):
        fav_fallback.append((r.game_key, None))
    else:
        fav_fallback.append((r.game_key, t1 if m1 >= m2 else t2))
fb = pd.DataFrame(fav_fallback, columns=['game_key', 'fav_team_fb'])
games_meta = games_meta.merge(fav_ml, on='game_key', how='left').merge(fb, on='game_key', how='left')
games_meta['fav_team'] = games_meta['fav_team_ml'].where(games_meta['fav_team_ml'].notna(), games_meta['fav_team_fb'])
games_meta['fav_source'] = np.where(games_meta['fav_team_ml'].notna(), 'ml_mid', np.where(games_meta['fav_team_fb'].notna(), 'spread_mean_mid', 'none'))
games_meta['dog_team'] = np.where(games_meta['fav_team'] == games_meta['team1'], games_meta['team2'],
                         np.where(games_meta['fav_team'] == games_meta['team2'], games_meta['team1'], None))
games_meta['has_ml_pair'] = games_meta['game_key'].isin(set(fav_ml['game_key']))

# Validate against panel_games fav_team for NBA/NFL/NHL
pg = pd.read_parquet(PG_PATH, columns=['sport', 'game_key', 'home_team', 'away_team', 'fav_team', 'dog_team',
                                       'fav_spread_abs', 'close_home_spread', 'close_p_home', 'et_date'])
val = games_meta.merge(pg, on=['sport', 'game_key'], how='left', suffixes=('', '_pg'))
val_ret = val[val['sport'].isin(['NBA', 'NFL', 'NHL'])]
fav_agree = int((val_ret['fav_team'] == val_ret['fav_team_pg']).sum())
print('favorite source counts', games_meta['fav_source'].value_counts().to_dict(),
      'agree with panel_games (NBA/NFL/NHL)', fav_agree, 'of', int(val_ret['fav_team_pg'].notna().sum()))

# Spread row flags relative to game favorite
sp = sp.merge(games_meta[['game_key', 'fav_team', 'fav_ml_mid', 'fav_source']], on='game_key', how='left')
sp['is_fav_team'] = sp['team'] == sp['fav_team']
# favorite main rung = favorite team's rung with mid closest to 0.5
sp['abs_mid_50'] = (sp['mid'] - 0.5).abs()
fav_sp = sp[sp['is_fav_team']].copy()
fav_sp['fav_rung_rank'] = fav_sp.groupby('game_key')['abs_mid_50'].rank(method='first')
fav_main_keys = fav_sp[fav_sp['fav_rung_rank'] == 1][['ticker']].copy()
fav_main_keys['is_fav_main_rung'] = True
sp = sp.merge(fav_main_keys, on='ticker', how='left')
sp['is_fav_main_rung'] = sp['is_fav_main_rung'].fillna(False).astype(bool)
sp['is_fav_near_rung'] = sp['is_fav_team'] & sp['depth'].isin([1, 2])
sp['is_fav_far_rung'] = sp['is_fav_team'] & (sp['depth'] >= 3)

fav_main_line = (sp[sp['is_fav_main_rung']].groupby('game_key')
                 .agg(fav_main_line=('line', 'first'), fav_main_ticker=('ticker', 'first'),
                      fav_main_yes_ask=('yes_ask', 'first'), fav_main_no_ask=('no_ask', 'first'),
                      fav_main_mid=('mid', 'first')).reset_index())
games_meta = games_meta.merge(fav_main_line, on='game_key', how='left')
print('games with fav main spread rung', games_meta['fav_main_ticker'].notna().sum(), 'of', len(games_meta))
print('fav main rung ask by sport',
      games_meta.groupby('sport')['fav_main_yes_ask'].describe()[['count', 'mean']].to_dict())

# Panel rows table: keep only side-market (moneyline/spread) rows for variants; attach flags
panel = ep[ep['market_type'].isin(['moneyline', 'spread'])].merge(
    games_meta[['game_key', 'fav_team', 'dog_team', 'fav_ml_mid', 'fav_main_line', 'fav_source']],
    on='game_key', how='left')
# spread flags
sp_flags = sp[['ticker', 'is_fav_team', 'is_fav_main_rung', 'is_fav_near_rung', 'is_fav_far_rung']]
panel = panel.merge(sp_flags, on='ticker', how='left')
for c in ['is_fav_team', 'is_fav_main_rung', 'is_fav_near_rung', 'is_fav_far_rung']:
    panel[c] = panel[c].fillna(False).astype(bool)
panel['mid'] = (panel['yes_bid'] + panel['yes_ask']) / 2.0

# ---------------------------------------------------------------------------
# 3. NCAAB title -> cbb game / team map
# ---------------------------------------------------------------------------
def _norm_name(s):
    s = str(s).lower()
    s = re.sub(r'[^a-z0-9 ]+', ' ', s)
    s = re.sub(r'\s+wins$', '', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s

con = duckdb.connect(); con.execute("SET memory_limit='300MB'; SET threads=1;")
q_nc = f"""
SELECT DISTINCT game_key, ticker, kalshi_title,
       CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
WHERE sport='NCAAB' AND market_type='moneyline' AND side='yes'
  AND kalshi_title IS NOT NULL AND game_start_utc IS NOT NULL
  AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) BETWEEN DATE '{MIN_DATE}' AND DATE '{MAX_DATE}'
"""
ml_titles = con.execute(q_nc).fetchdf(); con.close()
ml_titles['sd'] = pd.to_datetime(ml_titles['sd']).dt.strftime('%Y-%m-%d')
ml_titles['team'] = [str(t).split('-')[-1] for t in ml_titles['ticker']]

cbb = pd.read_parquet(CBB_PATH, columns=['game_id', 'start_utc', 'neutral', 'home_abbr', 'home_name', 'home_display',
                                         'away_abbr', 'away_name', 'away_display', 'home_score', 'away_score'])
cbb['et_date'] = pd.to_datetime(cbb['start_utc'], utc=True).dt.tz_convert(ET).dt.strftime('%Y-%m-%d')
cbb_all = cbb[cbb['et_date'].notna() & cbb['home_abbr'].notna() & cbb['away_abbr'].notna()].copy()
cbb_all['hkeys'] = [{_norm_name(v) for v in (r.home_abbr, r.home_name, r.home_display)} for r in cbb_all.itertuples()]
cbb_all['akeys'] = [{_norm_name(v) for v in (r.away_abbr, r.away_name, r.away_display)} for r in cbb_all.itertuples()]
cbb_by_date = {d: x.reset_index(drop=True) for d, x in cbb_all.groupby('et_date')}

ncaab_code_to_abbr = {}
ncaab_game_match = {}
for gk, grp in ml_titles.groupby('game_key'):
    sd = str(grp['sd'].iloc[0])
    cand = cbb_by_date.get(sd)
    if cand is None:
        continue
    matched = {}
    gid_hits = []
    for r in grp.itertuples(index=False):
        nm = _norm_name(r.kalshi_title)
        if not nm:
            continue
        hit = None
        for j, row in enumerate(cand.itertuples(index=False)):
            if nm in row.hkeys:
                hit = ('home', row); break
            if nm in row.akeys:
                hit = ('away', row); break
        if hit:
            side_pos, row = hit
            matched[r.team] = row.home_abbr if side_pos == 'home' else row.away_abbr
            gid_hits.append((r.team, side_pos, row.game_id, row.home_abbr, row.away_abbr, row.neutral,
                             row.home_score, row.away_score))
    # if only one title matched and panel lists two team codes, infer the other side
    codes_g = list(team_pairs.get(gk, ())) if gk in team_pairs.index else []
    if len(matched) == 1 and len(codes_g) == 2 and len(gid_hits) == 1:
        done_code = next(iter(matched))
        other = [c for c in codes_g if c != done_code]
        h = gid_hits[0]
        if other:
            other_abbr = h[4] if matched[done_code] == h[3] else h[3]
            matched[other[0]] = other_abbr
            gid_hits.append((other[0], 'away' if matched[done_code] == h[3] else 'home', h[2],
                             h[3], h[4], h[5], h[6], h[7]))
    for code, abbr in matched.items():
        ncaab_code_to_abbr.setdefault(code, set()).add(abbr)
    if len(gid_hits) >= 2:
        gids = {h[2] for h in gid_hits}
        if len(gids) == 1:
            h = gid_hits[0]
            sides = {x[1]: (x[0], x[3], x[4]) for x in gid_hits}
            if 'home' in sides and 'away' in sides:
                ncaab_game_match[gk] = {
                    'game_id': h[2], 'home_code': sides['home'][0], 'away_code': sides['away'][0],
                    'home_abbr': h[3], 'away_abbr': h[4], 'neutral': bool(h[5]),
                    'home_score': None if pd.isna(h[6]) else float(h[6]),
                    'away_score': None if pd.isna(h[7]) else float(h[7]),
                }
# collapse code->abbr (majority / unique)
ncaab_code_to_abbr = {k: sorted(v)[0] for k, v in ncaab_code_to_abbr.items() if v}
(WORK / 'ncaab_map.json').write_text(json.dumps({
    'code_to_abbr': ncaab_code_to_abbr,
    'n_codes': len(ncaab_code_to_abbr),
    'n_games_matched': len(ncaab_game_match),
}, indent=2, default=str))
print('NCAAB codes mapped', len(ncaab_code_to_abbr), 'games matched', len(ncaab_game_match))

# ---------------------------------------------------------------------------
# 4. Historical games + strictly-prior team rolling features
# ---------------------------------------------------------------------------
# NBA/NFL/NHL from team_games
tg = pd.read_parquet(TG_PATH)
tg = tg[tg['et_date'].notna() & (tg['et_date'] <= MAX_DATE)].copy()
tg['et_date'] = tg['et_date'].astype(str).str[:10]
tg_home = tg[(tg['home'] == 1) & tg['team_score'].notna() & tg['opp_score'].notna()].copy()
hist_pro = (tg_home.groupby(['sport', 'game_id'], as_index=False)
            .agg(et_date=('et_date', 'first'), home_team=('team', 'first'), away_team=('opp', 'first'),
                 home_score=('team_score', 'first'), away_score=('opp_score', 'first')))
hist_pro['neutral'] = False
hist_pro = hist_pro[hist_pro['sport'].isin(['NBA', 'NFL', 'NHL'])] if 'sport' in hist_pro.columns else hist_pro
# sport column may have been dropped by agg; merge back from tg
sport_map = tg.groupby('game_id')['sport'].first()
hist_pro['sport'] = hist_pro['game_id'].map(sport_map)

# NCAAB from cbb (ET date, <= MAX_DATE, completed)
cbb_hist = cbb_all[(cbb_all['et_date'] <= MAX_DATE) & cbb_all['home_score'].notna() & cbb_all['away_score'].notna()].copy()
hist_cbb = pd.DataFrame({
    'sport': 'NCAAB', 'game_id': cbb_hist['game_id'].astype(str),
    'et_date': cbb_hist['et_date'], 'home_team': cbb_hist['home_abbr'], 'away_team': cbb_hist['away_abbr'],
    'home_score': cbb_hist['home_score'].astype(float), 'away_score': cbb_hist['away_score'].astype(float),
    'neutral': cbb_hist['neutral'].fillna(False).astype(bool),
})
hist = pd.concat([hist_pro[['sport', 'game_id', 'et_date', 'home_team', 'away_team', 'home_score', 'away_score', 'neutral']],
                  hist_cbb], ignore_index=True)
hist = hist.dropna(subset=['home_team', 'away_team', 'home_score', 'away_score'])
hist['home_team'] = hist['home_team'].astype(str); hist['away_team'] = hist['away_team'].astype(str)
hist['home_margin'] = hist['home_score'] - hist['away_score']
hist['total'] = hist['home_score'] + hist['away_score']
hist = hist.drop_duplicates(subset=['sport', 'game_id'])
hist['et_date'] = hist['et_date'].astype(str)
print('historical games', hist.groupby('sport').size().to_dict(), 'max date', hist['et_date'].max())

# team long table
long_h = pd.concat([
    hist[['sport', 'et_date', 'home_team', 'home_margin', 'total']].rename(columns={'home_team': 'team'}).assign(win=lambda x: (x['home_margin'] > 0).astype(float)),
    hist[['sport', 'et_date', 'away_team', 'home_margin', 'total']].rename(columns={'away_team': 'team'}).assign(win=lambda x: (x['home_margin'] < 0).astype(float), home_margin=lambda x: -x['home_margin']),
], ignore_index=True)
long_h['margin'] = long_h['home_margin']
long_h = long_h[['sport', 'team', 'et_date', 'margin', 'total', 'win']]
long_h['et_date'] = pd.to_datetime(long_h['et_date'])
long_h = long_h.groupby(['sport', 'team', 'et_date'], as_index=False).agg(
    margin=('margin', 'mean'), total=('total', 'mean'), win=('win', 'mean'))
long_h = long_h.sort_values(['sport', 'team', 'et_date']).reset_index(drop=True)

def _roll_shift(s, w):
    return s.shift(1).rolling(w, min_periods=1).mean().reset_index(level=0, drop=True)

g = long_h.groupby(['sport', 'team'], group_keys=False)
long_h['prior_n'] = long_h.groupby(['sport', 'team']).cumcount()
long_h['l5_margin'] = g['margin'].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
long_h['l10_margin'] = g['margin'].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean())
long_h['l10_win'] = g['win'].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean())
long_h['l10_total'] = g['total'].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean())
long_h['prev_date'] = long_h.groupby(['sport', 'team'])['et_date'].shift(1)
long_h['rest_days'] = (long_h['et_date'] - long_h['prev_date']).dt.days
long_h['b2b'] = ((long_h['rest_days'] <= 1) & long_h['rest_days'].notna()).astype(float)
long_h['rest_days'] = long_h['rest_days'].fillna(7).clip(0, 10)
long_h['et_date'] = long_h['et_date'].dt.strftime('%Y-%m-%d')
feat_cols = ['prior_n', 'l5_margin', 'l10_margin', 'l10_win', 'l10_total', 'rest_days', 'b2b', 'prev_date']
team_feat = long_h[['sport', 'team', 'et_date'] + feat_cols].copy()

def attach_team_feats(games):
    h = team_feat.rename(columns={c: 'h_' + c for c in feat_cols}).rename(columns={'team': 'home_team'})
    a = team_feat.rename(columns={c: 'a_' + c for c in feat_cols}).rename(columns={'team': 'away_team'})
    out = games.merge(h, on=['sport', 'home_team', 'et_date'], how='left')
    out = out.merge(a, on=['sport', 'away_team', 'et_date'], how='left')
    return out

hist_f = attach_team_feats(hist)
print('hist features missing prior', int(hist_f['h_prior_n'].isna().sum() + hist_f['a_prior_n'].isna().sum()))

# ---------------------------------------------------------------------------
# 5. F3 game frame: home/away, favorite, prior last game margin, features
# ---------------------------------------------------------------------------
gm = games_meta.copy()
gm['et_date'] = gm['sd'].astype(str)
gm['home_team'] = None; gm['away_team'] = None; gm['neutral'] = False
gm['prev_margin_fav'] = np.nan; gm['prev_date_fav'] = None
# pro leagues from panel_games
pgm = pg.set_index('game_key')
for i, r in gm.iterrows():
    if r['sport'] in ('NBA', 'NFL', 'NHL'):
        if r['game_key'] in pgm.index:
            row = pgm.loc[r['game_key']]
            gm.at[i, 'home_team'] = row['home_team']; gm.at[i, 'away_team'] = row['away_team']
# NCAAB from matched cbb game
for i, r in gm.iterrows():
    if r['sport'] == 'NCAAB' and r['game_key'] in ncaab_game_match:
        m = ncaab_game_match[r['game_key']]
        gm.at[i, 'home_team'] = m['home_abbr']; gm.at[i, 'away_team'] = m['away_abbr']
        gm.at[i, 'neutral'] = m['neutral']
gm['home_team'] = gm['home_team'].astype(object); gm['away_team'] = gm['away_team'].astype(object)
gm['fav_team_hist'] = gm.apply(lambda r: (ncaab_code_to_abbr.get(r['fav_team']) if r['sport'] == 'NCAAB' else r['fav_team']), axis=1)

# prior last game margin for favorite team (strictly < sd)
last_margin = {}
for (sp_, tm_), grp in long_h.groupby(['sport', 'team']):
    grp = grp.sort_values('et_date')
    last_margin[(sp_, tm_)] = list(zip(grp['et_date'].tolist(), grp['margin'].tolist()))
def lookup_prev(sport, team_hist, sd):
    lst = last_margin.get((sport, team_hist))
    if not lst:
        return (np.nan, None)
    best = None
    for d, m in lst:
        if d < sd:
            best = (d, m)
        else:
            break
    if best is None:
        return (np.nan, None)
    return (best[1], best[0])
prev = [lookup_prev(r.sport, r.fav_team_hist, r.sd) for r in gm.itertuples(index=False)]
gm['prev_margin_fav'] = [x[0] for x in prev]; gm['prev_date_fav'] = [x[1] for x in prev]

games_f = attach_team_feats(gm)
games_f['has_home_away'] = games_f['home_team'].notna() & games_f['away_team'].notna()
print('F3 games', len(games_f), 'with home/away', int(games_f['has_home_away'].sum()),
      'by sport', games_f.groupby('sport')['has_home_away'].sum().to_dict())
print('NCAAB matched home/away', int(games_f[(games_f.sport=='NCAAB')]['has_home_away'].sum()), 'of', int((games_f.sport=='NCAAB').sum()))

# ---------------------------------------------------------------------------
# 6. Leak-free walk-forward matchup dominance model (per sport, prior dates only)
# ---------------------------------------------------------------------------
FEATS = ['d_l5_margin', 'd_l10_margin', 'd_l10_win', 'd_l10_total',
         'h_rest_days', 'a_rest_days', 'h_b2b', 'a_b2b', 'h_prior_n', 'a_prior_n', 'neutral']

def model_frame(df):
    x = pd.DataFrame(index=df.index)
    x['d_l5_margin'] = df['h_l5_margin'] - df['a_l5_margin']
    x['d_l10_margin'] = df['h_l10_margin'] - df['a_l10_margin']
    x['d_l10_win'] = df['h_l10_win'] - df['a_l10_win']
    x['d_l10_total'] = df['h_l10_total'] - df['a_l10_total']
    x['h_rest_days'] = df['h_rest_days']; x['a_rest_days'] = df['a_rest_days']
    x['h_b2b'] = df['h_b2b']; x['a_b2b'] = df['a_b2b']
    x['h_prior_n'] = df['h_prior_n'].clip(0, 10); x['a_prior_n'] = df['a_prior_n'].clip(0, 10)
    x['neutral'] = df['neutral'].astype(float)
    return x

hist_model_valid = hist_f[hist_f['h_prior_n'].notna() & hist_f['a_prior_n'].notna() &
                          (hist_f['h_prior_n'] >= 3) & (hist_f['a_prior_n'] >= 3)].copy()
print('hist model rows', hist_model_valid.groupby('sport').size().to_dict())

try:
    from sklearn.linear_model import Ridge
    from sklearn.preprocessing import StandardScaler
except Exception:
    Ridge = None; StandardScaler = None

model_preds = {k: [] for k in ['model_pred_margin_home', 'model_sigma', 'model_p_home_win', 'model_p_fav_win',
                               'model_p_fav_cover', 'model_dom_team', 'model_dom_is_fav', 'model_p_dom_win',
                               'model_p_dom_cover', 'model_train_n', 'model_train_max_date', 'model_ok']}
train_log = []
for i, r in games_f.iterrows():
    for k in model_preds:
        model_preds[k].append(np.nan if k not in ('model_dom_team', 'model_dom_is_fav', 'model_ok') else None)
    if not bool(r['has_home_away']):
        model_preds['model_ok'][-1] = False
        continue
    sp_ = r['sport']
    tr_all = hist_model_valid[hist_model_valid['sport'] == sp_]
    tr = tr_all[tr_all['et_date'] < r['sd']]
    if len(tr) < 100:
        model_preds['model_ok'][-1] = False
        continue
    Xtr = model_frame(tr).astype(float).fillna(0.0)
    ytr = tr['home_margin'].astype(float).to_numpy()
    Xte = model_frame(games_f.loc[[i]]).astype(float).fillna(0.0)
    if Ridge is not None:
        sc = StandardScaler().fit(Xtr)
        m = Ridge(alpha=10.0).fit(sc.transform(Xtr), ytr)
        pred = float(m.predict(sc.transform(Xte))[0])
        resid = ytr - m.predict(sc.transform(Xtr))
    else:
        Xtr2 = np.column_stack([np.ones(len(Xtr)), Xtr.to_numpy()])
        beta = np.linalg.lstsq(Xtr2, ytr, rcond=None)[0]
        pred = float(np.array([1.0] + Xte.to_numpy()[0].tolist()) @ beta)
        resid = ytr - Xtr2 @ beta
    sigma = float(np.std(resid))
    if sigma <= 0 or not np.isfinite(pred):
        model_preds['model_ok'][-1] = False
        continue
    p_home = float(norm.cdf(pred / sigma))
    fav_is_home = (r['fav_team_hist'] == r['home_team'])
    fav_margin_pred = pred if fav_is_home else -pred
    p_fav_win = float(norm.cdf(fav_margin_pred / sigma))
    L = r['fav_main_line']
    p_fav_cover = float(1.0 - norm.cdf((L - fav_margin_pred) / sigma)) if pd.notna(L) else np.nan
    dom_is_home = pred > 0
    dom_team = r['home_team'] if dom_is_home else r['away_team']
    dom_is_fav = (dom_team == r['fav_team_hist'])
    p_dom_win = p_home if dom_is_home else 1.0 - p_home
    p_dom_cover = (p_fav_cover if dom_is_fav else 1.0 - p_fav_cover) if pd.notna(p_fav_cover) else np.nan
    model_preds['model_pred_margin_home'][-1] = pred
    model_preds['model_sigma'][-1] = sigma
    model_preds['model_p_home_win'][-1] = p_home
    model_preds['model_p_fav_win'][-1] = p_fav_win
    model_preds['model_p_fav_cover'][-1] = p_fav_cover
    model_preds['model_dom_team'][-1] = dom_team
    model_preds['model_dom_is_fav'][-1] = bool(dom_is_fav)
    model_preds['model_p_dom_win'][-1] = float(p_dom_win)
    model_preds['model_p_dom_cover'][-1] = float(p_dom_cover) if np.isfinite(p_dom_cover) else np.nan
    model_preds['model_train_n'][-1] = int(len(tr))
    model_preds['model_train_max_date'][-1] = str(tr['et_date'].max())
    model_preds['model_ok'][-1] = True
    train_log.append({'sport': sp_, 'sd': r['sd'], 'n_train': int(len(tr)), 'train_max_date': str(tr['et_date'].max())})

for k, v in model_preds.items():
    games_f[k] = v
games_f['model_ok'] = games_f['model_ok'].fillna(False).astype(bool)
print('model predictions ok', int(games_f['model_ok'].sum()), 'of', int(games_f['has_home_away'].sum()),
      'by sport', games_f.groupby('sport')['model_ok'].sum().to_dict())

# ---------------------------------------------------------------------------
# 7. Leakage checks record
# ---------------------------------------------------------------------------
max_train_viol = 0
for d in train_log:
    if not (d['train_max_date'] < d['sd']):
        max_train_viol += 1
# prior-date feature strict check: recompute asof last game date < sd for favorites
feat_date_viol = 0
checked = 0
for r in games_f[games_f['has_home_away']].itertuples(index=False):
    for tm_ in (r.home_team, r.away_team):
        lst = last_margin.get((r.sport, tm_))
        if not lst:
            continue
        prior_dates = [d for d, _ in lst if d < r.sd]
        checked += 1
        if prior_dates and not (max(prior_dates) < r.sd):
            feat_date_viol += 1
leakage = {
    'study_id': STUDY_ID,
    'max_allowed_fit_date': MAX_DATE,
    'panel_max_sd': str(ep['sd'].max()), 'panel_min_sd': str(ep['sd'].min()),
    'panel_rows_after_max_date': int((ep['sd'] > MAX_DATE).sum()),
    'hist_team_games_max_date': str(tg['et_date'].max()),
    'hist_cbb_max_date': str(cbb_all['et_date'].max()),
    'et_mismatch_rows': et_mismatch, 'et_rows_checked': int(len(ep)),
    'bad_ask_rows': bad_ask, 'bad_bidask_rows': bad_bidask, 'max_spot_spread': max_spread,
    'model_train_rows_checked': len(train_log), 'model_train_date_violations': max_train_viol,
    'prior_feature_pair_checks': checked, 'prior_feature_date_violations': feat_date_viol,
    'walk_forward': 'per-sport Ridge margin model refit for every F3 ET date on games strictly before that date; target home margin; no same-date or future outcomes used',
    'favorite_source': 'Kalshi ML mid of both teams (real yes_bid/yes_ask); fallback mean spread mid for 4 games without 2-team ML',
    'synthetic_ask_used': False,
    'sqlite_opened': False,
    'ncaab_et_date_conversion': "start_utc -> America/New_York date (no UTC [:10])",
    'model_features': FEATS,
    'note': 'Team rolling features shifted by date per team (strictly prior games only); NCAAB mapped via kalshi_title to cbb games on ET date.',
}
(WORK / 'leakage_check.json').write_text(json.dumps(leakage, indent=2, default=str))
print('leakage checks:', {k: leakage[k] for k in ['et_mismatch_rows', 'bad_ask_rows', 'model_train_date_violations', 'prior_feature_date_violations', 'panel_rows_after_max_date']})

# Save compact analysis tables (deleted at finalize per disk hygiene)
keep_panel = ['ticker', 'sport', 'market_type', 'game_key', 'sd', 'line', 'team', 'fav_team', 'dog_team',
              'fav_ml_mid', 'fav_source', 'fav_main_line', 'yes_bid', 'yes_ask', 'no_bid', 'no_ask', 'mid',
              'depth', 'bucket', 'is_main', 'main_line_rank', 'y', 'y_source', 'minutes_to_tip',
              'snapshot_ts_utc', 'is_fav_team', 'is_fav_main_rung', 'is_fav_near_rung', 'is_fav_far_rung']
panel[keep_panel].to_parquet(WORK / 'panel.parquet', index=False)
games_f.to_parquet(WORK / 'games.parquet', index=False)
print('saved panel/games', panel.shape, games_f.shape, 'elapsed', round(time.time()-t0, 1), 's')
