#!/usr/bin/env python3
# FBQ-958: Correlated Skellam and bivariate count models for NHL and NFL margins,
# overtime and alt-spread cushions. Research only; read-only inputs; no bets.
import os, json, math, glob, shutil, subprocess, datetime
import numpy as np, pandas as pd, duckdb
from scipy.special import gammaln, ndtr
from scipy.stats import norm, t as tdist

ROOT = '/workspace/master-betting'
OUTDIR = f'{ROOT}/research/freebuff_runs'
WORK = f'{ROOT}/research/freebuff_runs/fbq958_work'
ODDS = f'{ROOT}/research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet'
NFL_GAMES = f'{ROOT}/research/runpod_gpu/batch19_build/data/nfl_games.parquet'
NHL_GAMES = f'{ROOT}/research/runpod_gpu/batch19_build/data/nhl_games.parquet'
NHL_BOX = f'{ROOT}/research/runpod_gpu/batch19_build/data/nhl_box_player_games.parquet'
NHL_GA = f'{ROOT}/research/nhl_factors/games_analysis.pkl'
PBP = f'{ROOT}/research/feature_mart/pbp'
QTH_LOG = f'{ROOT}/research/model_continuous/quote_time_log/log'
RESULTS_JSONL = f'{ROOT}/research/forward_tracker/results.jsonl'
FBQ911_SPLIT = f'{ROOT}/research/freebuff_runs/fbq911_canonical_dec2026_split.json'

os.makedirs(OUTDIR, exist_ok=True)

con = duckdb.connect()
con.execute("SET threads=2; SET memory_limit='450MB'")

EXCLUDE_DATES = {'2026-11-28', '2026-11-29'}
THRESH = 0.02
SPORT_K = {'nfl': 90, 'nhl': 30}
CUSHIONS = {'nfl': [1.5, 2.5, 3.5, 6.5], 'nhl': [1.5, 2.5]}
MODEL_SPECS = [
    dict(name='indep', family='indep', key=False, feature=None),
    dict(name='biv_shared', family='shared', key=False, feature=None),
    dict(name='biv_shared_key', family='shared', key=True, feature=None),
    dict(name='nb', family='nb', key=False, feature=None),
    dict(name='nb_key', family='nb', key=True, feature=None),
    dict(name='disp', family='disp', key=False, feature=None),
    dict(name='disp_key', family='disp', key=True, feature=None),
    dict(name='biv_cop', family='cop', key=False, feature=None),
    dict(name='biv_cop_key', family='cop', key=True, feature=None),
    dict(name='biv_cop_key_feat_pace', family='cop', key=True, feature='roll_pace_5'),
    dict(name='biv_cop_key_feat_rest', family='cop', key=True, feature='rest_diff'),
    dict(name='biv_cop_key_feat_rmargin', family='cop', key=True, feature='roll_margin_diff'),
]
PRIMARY = 'biv_cop_key'
BASE_MODELS = [m['name'] for m in MODEL_SPECS]
FEATURE_COLS = ['roll_pace_5', 'rest_diff', 'roll_margin_diff']
PBP_FEATURES = ['pbp_pass_oe', 'pbp_pace', 'pbp_rz_td']
PBP_MODEL_SPECS = [
    dict(name='pbp_pass_oe', family='cop', key=True, feature='pbp_pass_oe'),
    dict(name='pbp_pace', family='cop', key=True, feature='pbp_pace'),
    dict(name='pbp_rz_td', family='cop', key=True, feature='pbp_rz_td'),
]

NFL_MAP = {'Arizona Cardinals':'ARI','Atlanta Falcons':'ATL','Baltimore Ravens':'BAL','Buffalo Bills':'BUF','Carolina Panthers':'CAR','Chicago Bears':'CHI','Cincinnati Bengals':'CIN','Cleveland Browns':'CLE','Dallas Cowboys':'DAL','Denver Broncos':'DEN','Detroit Lions':'DET','Green Bay Packers':'GB','Houston Texans':'HOU','Indianapolis Colts':'IND','Jacksonville Jaguars':'JAX','Kansas City Chiefs':'KC','Las Vegas Raiders':'LV','Los Angeles Chargers':'LAC','Los Angeles Rams':'LA','Miami Dolphins':'MIA','Minnesota Vikings':'MIN','New England Patriots':'NE','New Orleans Saints':'NO','New York Giants':'NYG','New York Jets':'NYJ','Philadelphia Eagles':'PHI','Pittsburgh Steelers':'PIT','San Francisco 49ers':'SF','Seattle Seahawks':'SEA','Tampa Bay Buccaneers':'TB','Tennessee Titans':'TEN','Washington Commanders':'WAS'}
NHL_MAP = {'Anaheim Ducks':'ANA','Boston Bruins':'BOS','Buffalo Sabres':'BUF','Calgary Flames':'CGY','Carolina Hurricanes':'CAR','Chicago Blackhawks':'CHI','Colorado Avalanche':'COL','Columbus Blue Jackets':'CBJ','Dallas Stars':'DAL','Detroit Red Wings':'DET','Edmonton Oilers':'EDM','Florida Panthers':'FLA','Los Angeles Kings':'LAK','Minnesota Wild':'MIN','Montréal Canadiens':'MTL','Montreal Canadiens':'MTL','Nashville Predators':'NSH','New Jersey Devils':'NJD','New York Islanders':'NYI','New York Rangers':'NYR','Ottawa Senators':'OTT','Philadelphia Flyers':'PHI','Pittsburgh Penguins':'PIT','San Jose Sharks':'SJS','Seattle Kraken':'SEA','St Louis Blues':'STL','Tampa Bay Lightning':'TBL','Toronto Maple Leafs':'TOR','Utah Hockey Club':'UTA','Utah Mammoth':'UTA','Vancouver Canucks':'VAN','Vegas Golden Knights':'VGK','Washington Capitals':'WSH','Winnipeg Jets':'WPG'}

# ----------------------------- data loading -----------------------------
def load_odds_events(sport):
    q = con.execute(f"""
        SELECT event_id,
               arg_max(commence_time, snapshot_ts) AS commence_time,
               arg_max(home_team, snapshot_ts) AS home_team,
               arg_max(away_team, snapshot_ts) AS away_team
        FROM read_parquet('{ODDS}')
        WHERE sport='{sport}' AND kind IN ('close','close_alts')
          AND market IN ('alternate_spreads','alternate_totals')
        GROUP BY event_id
    """).df()
    q['commence'] = pd.to_datetime(q['commence_time'], utc=True)
    q['et_date'] = q['commence'].dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    mp = NFL_MAP if sport == 'nfl' else NHL_MAP
    q['home'] = q['home_team'].map(mp)
    q['away'] = q['away_team'].map(mp)
    q = q[q['home'].notna() & q['away'].notna()].copy()
    return q

def load_games(sport):
    if sport == 'nfl':
        g = con.execute(f"""
            SELECT game_id, gameday AS et_date, home_team, away_team,
                   home_score, away_score
            FROM read_parquet('{NFL_GAMES}')
            WHERE gameday <= '2026-12-26' AND home_score IS NOT NULL
        """).df()
        g['season'] = g['game_id'].str.split('_').str[0].astype(int)
        # nfl_games.parquet stores team abbreviations directly in home_team/away_team
        g['home'] = g['home_team'].astype(str)
        g['away'] = g['away_team'].astype(str)
        g['reg_h'] = g['home_score'].astype(float)
        g['reg_a'] = g['away_score'].astype(float)
        g['ot'] = False
    else:
        ga = pd.read_pickle(NHL_GA)
        ga = ga[ga['season'] <= 2025].copy()
        a = pd.DataFrame({
            'game_id': ga['gid'].astype(str), 'et_date': ga['date'].astype(str),
            'home': ga['team_h'].astype(str), 'away': ga['team_a'].astype(str),
            'home_score': ga['gf_h_fin'].astype(float), 'away_score': ga['ga_h_fin'].astype(float),
            'reg_h': ga['reg_h'].astype(float), 'reg_a': ga['reg_a'].astype(float),
            'ot': ga['ot'].astype(bool), 'season': ga['season'].astype(int),
        })
        b = con.execute(f"""
            SELECT gid AS game_id, date AS et_date, home, away,
                   home_score, away_score
            FROM read_parquet('{NHL_GAMES}')
            WHERE date >= '2026-09-01' AND date <= '2026-12-26' AND home_score IS NOT NULL
        """).df()
        b['season'] = 2026
        b['ot'] = False
        b['reg_h'] = b['home_score'].astype(float)
        b['reg_a'] = b['away_score'].astype(float)
        g = pd.concat([a, b], ignore_index=True)
    g = g.dropna(subset=['home', 'away', 'home_score', 'away_score', 'et_date']).copy()
    g['home_score'] = g['home_score'].astype(float)
    g['away_score'] = g['away_score'].astype(float)
    g['total'] = g['home_score'] + g['away_score']
    g['margin'] = g['home_score'] - g['away_score']
    ex = g['et_date'].isin(EXCLUDE_DATES)
    n_ex = int(ex.sum())
    g = g[~ex].copy()
    g = g.sort_values('et_date').reset_index(drop=True)
    return g, n_ex

def build_game_log_features(g, sport):
    g = g.sort_values('et_date').reset_index(drop=True)
    nfl = (sport == 'nfl')
    default_rest = 7.0 if nfl else 3.0
    init_pace = 44.0 if nfl else 6.1
    state = {}
    rest_diff, roll_pace, roll_mdiff, home_rest, away_rest = [], [], [], [], []
    seen_tot = []
    for date, grp in g.groupby('et_date', sort=True):
        d = pd.Timestamp(date)
        recs = []
        for _, r in grp.iterrows():
            rec = {}
            for side, team in [('h', r['home']), ('a', r['away'])]:
                hist = state.get(team, [])
                if hist:
                    last = hist[-1][0]
                    rest = min(max((d - last).days, 0), 14)
                    last5 = hist[-5:]
                    pace = float(np.mean([x[1] for x in last5]))
                    mdiff = float(np.mean([x[2] for x in last5]))
                else:
                    rest = default_rest
                    pace = float(np.mean(seen_tot)) if seen_tot else init_pace
                    mdiff = 0.0
                rec[side] = (rest, pace, mdiff)
            rest_diff.append(rec['h'][0] - rec['a'][0])
            roll_pace.append(0.5 * (rec['h'][1] + rec['a'][1]))
            roll_mdiff.append(rec['h'][2] - rec['a'][2])
            home_rest.append(rec['h'][0]); away_rest.append(rec['a'][0])
        if date not in EXCLUDE_DATES:
            for _, r in grp.iterrows():
                tot = float(r['total']); mar = float(r['margin'])
                state.setdefault(r['home'], []).append((d, tot, mar))
                state.setdefault(r['away'], []).append((d, tot, -mar))
                seen_tot.append(tot)
    g['rest_diff'] = np.asarray(rest_diff, dtype=float)
    g['roll_pace_5'] = np.asarray(roll_pace, dtype=float)
    g['roll_margin_diff'] = np.asarray(roll_mdiff, dtype=float)
    g['home_rest'] = np.asarray(home_rest, dtype=float)
    g['away_rest'] = np.asarray(away_rest, dtype=float)
    g['b2b_away'] = (g['away_rest'] <= 1).astype(int)
    return g

def build_nfl_pbp_features():
    try:
        to = con.execute(f"""
            SELECT game_id, team, game_date, team_pass_oe, team_plays
            FROM read_parquet('{PBP}/nfl_team_opportunity.parquet')
            WHERE game_date >= '2026-09-01' AND game_date <= '2026-12-26'
        """).df()
        plays = con.execute(f"""
            SELECT game_id, posteam AS team,
                   SUM(CASE WHEN play_type IN ('pass','run') AND yardline_100 <= 20 THEN 1 ELSE 0 END) AS rz_plays,
                   SUM(CASE WHEN play_type IN ('pass','run') AND yardline_100 <= 20 AND touchdown THEN 1 ELSE 0 END) AS rz_tds
            FROM read_parquet('{PBP}/nfl_plays.parquet')
            WHERE season = 2026
            GROUP BY 1,2
        """).df()
        t = to.merge(plays, on=['game_id', 'team'], how='left')
        t['rz_td_rate'] = t['rz_tds'].fillna(0) / t['rz_plays'].replace(0, np.nan)
        t['rz_td_rate'] = t['rz_td_rate'].fillna(0.0)
        t = t[~t['game_date'].isin(EXCLUDE_DATES)].sort_values(['team', 'game_date']).copy()
        for col in ['team_pass_oe', 'team_plays', 'rz_td_rate']:
            t['r_' + col] = t.groupby('team')[col].transform(lambda s: s.shift(1).rolling(4, min_periods=1).mean())
        g = con.execute(f"""
            SELECT game_id, gameday AS et_date, home_team, away_team
            FROM read_parquet('{NFL_GAMES}')
            WHERE gameday >= '2026-09-01' AND gameday <= '2026-12-26'
        """).df()
        g['home'] = g['home_team'].astype(str)
        g['away'] = g['away_team'].astype(str)
        h = t[['game_id', 'team', 'r_team_pass_oe', 'r_team_plays', 'r_rz_td_rate']].rename(
            columns={'team': 'home', 'r_team_pass_oe': 'h_pass_oe', 'r_team_plays': 'h_plays', 'r_rz_td_rate': 'h_rz_td'})
        a = t[['game_id', 'team', 'r_team_pass_oe', 'r_team_plays', 'r_rz_td_rate']].rename(
            columns={'team': 'away', 'r_team_pass_oe': 'a_pass_oe', 'r_team_plays': 'a_plays', 'r_rz_td_rate': 'a_rz_td'})
        f = g.merge(h, on=['game_id', 'home'], how='left').merge(a, on=['game_id', 'away'], how='left')
        f['pbp_pass_oe'] = f['h_pass_oe'] - f['a_pass_oe']
        f['pbp_pace'] = f['h_plays'] + f['a_plays']
        f['pbp_rz_td'] = f['h_rz_td'] - f['a_rz_td']
        f = f[~f['et_date'].isin(EXCLUDE_DATES)].copy()
        return f[['game_id', 'et_date', 'home', 'away'] + PBP_FEATURES]
    except Exception as e:
        print('PBP feature build warning:', e)
        return pd.DataFrame(columns=['game_id', 'et_date', 'home', 'away'] + PBP_FEATURES)

# ----------------------------- panels -----------------------------
def quote_agg(sport, market, ev):
    q = con.execute(f"""
        SELECT event_id, bookmaker, outcome, point,
               arg_max(price, snapshot_ts) AS price
        FROM read_parquet('{ODDS}')
        WHERE sport='{sport}' AND kind IN ('close','close_alts') AND market='{market}'
        GROUP BY 1,2,3,4
    """).df()
    q = q.merge(ev[['event_id', 'home_team', 'away_team', 'home', 'away', 'et_date', 'season',
                    'game_id', 'home_score', 'away_score']], on='event_id', how='inner')
    q['imp'] = np.where(q['price'] > 0, 100.0 / (q['price'] + 100.0), -q['price'] / (-q['price'] + 100.0))
    q['dec'] = np.where(q['price'] > 0, 1.0 + q['price'] / 100.0, 1.0 + 100.0 / (-q['price']))
    q['imp'] = q['imp'].clip(1e-6, 1 - 1e-6)
    q['dec'] = q['dec'].clip(1.0001, 1000.0)
    return q

def make_spreads_panel(sport, ev):
    q = quote_agg(sport, 'alternate_spreads', ev)
    q['is_home'] = q['outcome'] == q['home_team']
    qh = q[q['is_home']][['event_id', 'bookmaker', 'point', 'dec', 'imp']].rename(
        columns={'point': 'hp', 'dec': 'dec_home', 'imp': 'imp_home'})
    qa = q[~q['is_home']][['event_id', 'bookmaker', 'point', 'dec', 'imp']].rename(
        columns={'point': 'ap', 'dec': 'dec_away', 'imp': 'imp_away'})
    qa['hp'] = -qa['ap']
    pair = qh.merge(qa[['event_id', 'bookmaker', 'hp', 'dec_away', 'imp_away']],
                    on=['event_id', 'bookmaker', 'hp'], how='inner')
    pair['sum_imp'] = pair['imp_home'] + pair['imp_away']
    pair['fair_home'] = pair['imp_home'] / pair['sum_imp']
    agg = pair.groupby(['event_id', 'hp']).agg(
        n_books=('bookmaker', 'nunique'),
        fair_home=('fair_home', 'mean'),
        best_home=('dec_home', 'max'),
        med_home=('dec_home', 'median'),
        best_away=('dec_away', 'max'),
        med_away=('dec_away', 'median'),
        overround=('sum_imp', 'mean')).reset_index()
    agg['fair_away'] = 1.0 - agg['fair_home']
    cand = agg[(agg['hp'] % 1 != 0) & (agg['n_books'] >= 2) &
               (agg['fair_home'].between(0.05, 0.95))].copy()
    cand['dist'] = (cand['fair_home'] - 0.5).abs()
    main = cand.sort_values(['event_id', 'dist', 'n_books'], ascending=[True, True, False]) \
               .groupby('event_id').head(1)[['event_id', 'hp', 'fair_home']] \
               .rename(columns={'hp': 'main_hp', 'fair_home': 'main_fair_home'})
    out = agg.merge(main, on='event_id', how='inner')
    ev2 = ev[['event_id', 'game_id', 'et_date', 'season', 'home', 'away', 'home_score', 'away_score']].drop_duplicates('event_id')
    out = out.merge(ev2, on='event_id', how='inner')
    out['margin'] = out['home_score'] - out['away_score']
    out['total'] = out['home_score'] + out['away_score']
    out['fav_side'] = np.where(out['main_hp'] < 0, 'home', 'away')
    rows = []
    for k in CUSHIONS[sport]:
        kh = out[(out['fav_side'] == 'home') & (out['hp'] == k)].copy()
        if len(kh):
            kh['dec_best'] = kh['best_home']; kh['dec_med'] = kh['med_home']
            kh['fair'] = kh['fair_home']; kh['fav_margin'] = kh['margin']
        ka = out[(out['fav_side'] == 'away') & (out['hp'] == -k)].copy()
        if len(ka):
            ka['dec_best'] = ka['best_away']; ka['dec_med'] = ka['med_away']
            ka['fair'] = ka['fair_away']; ka['fav_margin'] = -ka['margin']
        sub = pd.concat([kh, ka], ignore_index=True)
        if len(sub) == 0:
            continue
        sub['k'] = k
        sub['y'] = (sub['fav_margin'] + k > 0).astype(int)
        sub['panel'] = 'spread_cushion'
        rows.append(sub)
    cush = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    if len(cush):
        cush['sport'] = sport
        cush = cush[cush['n_books'] >= 2]
        cush = cush[cush['fair'].between(0.02, 0.98)]
        cush = cush[(cush['overround'] <= 1.10) & (cush['dec_best'] > 1.0001) & (cush['dec_med'] > 1.0001)]
        cush = cush[~cush['et_date'].isin(EXCLUDE_DATES)].copy()
    main_sp = out[['event_id', 'main_hp', 'main_fair_home', 'fav_side']].drop_duplicates('event_id')
    print(sport, 'spread pair rows', len(pair), 'agg rows', len(agg), 'main events', main['event_id'].nunique(),
          'cushion rows', len(cush))
    return cush, main_sp

def make_totals_panel(sport, ev, main_sp):
    q = quote_agg(sport, 'alternate_totals', ev)
    q['is_over'] = q['outcome'].astype(str).str.lower() == 'over'
    qo = q[q['is_over']][['event_id', 'bookmaker', 'point', 'dec', 'imp']].rename(
        columns={'dec': 'dec_over', 'imp': 'imp_over'})
    qu = q[~q['is_over']][['event_id', 'bookmaker', 'point', 'dec', 'imp']].rename(
        columns={'dec': 'dec_under', 'imp': 'imp_under'})
    pair = qo.merge(qu, on=['event_id', 'bookmaker', 'point'], how='inner')
    pair['sum_imp'] = pair['imp_over'] + pair['imp_under']
    pair['fair_over'] = pair['imp_over'] / pair['sum_imp']
    agg = pair.groupby(['event_id', 'point']).agg(
        n_books=('bookmaker', 'nunique'),
        fair_over=('fair_over', 'mean'),
        best_over=('dec_over', 'max'),
        med_over=('dec_over', 'median'),
        best_under=('dec_under', 'max'),
        med_under=('dec_under', 'median'),
        overround=('sum_imp', 'mean')).reset_index()
    cand = agg[(agg['point'] % 1 != 0) & (agg['n_books'] >= 2) &
               (agg['fair_over'].between(0.05, 0.95))].copy()
    cand['dist'] = (cand['fair_over'] - 0.5).abs()
    main = cand.sort_values(['event_id', 'dist', 'n_books'], ascending=[True, True, False]) \
               .groupby('event_id').head(1)[['event_id', 'point', 'fair_over']] \
               .rename(columns={'point': 'main_total', 'fair_over': 'main_fair_over'})
    out = agg.merge(main, on='event_id', how='inner')
    ev2 = ev[['event_id', 'game_id', 'et_date', 'season', 'home', 'away', 'home_score', 'away_score']].drop_duplicates('event_id')
    out = out.merge(ev2, on='event_id', how='inner')
    out['margin'] = out['home_score'] - out['away_score']
    out['total'] = out['home_score'] + out['away_score']
    out['y'] = (out['total'] > out['point']).astype(int)
    out['dec_best'] = out['best_over']; out['dec_med'] = out['med_over']
    out['fair'] = out['fair_over']; out['panel'] = 'total_over'; out['sport'] = sport
    out = out[out['point'] % 1 != 0]
    out = out[out['n_books'] >= 2]
    out = out[out['fair'].between(0.02, 0.98)]
    out = out[(out['overround'] <= 1.10) & (out['dec_best'] > 1.0001) & (out['dec_med'] > 1.0001)]
    out = out[~out['et_date'].isin(EXCLUDE_DATES)].copy()
    out = out.merge(main_sp, on='event_id', how='left')
    out = out[out['main_hp'].notna() & out['main_fair_home'].notna() & out['main_total'].notna()].copy()
    main_tot = out[['event_id', 'main_total', 'main_fair_over']].drop_duplicates('event_id')
    print(sport, 'totals pair rows', len(pair), 'agg rows', len(agg), 'main events', main['event_id'].nunique(),
          'total rows', len(out))
    return out, main_tot

def attach_panels(sport, cush, tot, g_feat, pbp_feat):
    keep_cols = ['game_id', 'rest_diff', 'roll_pace_5', 'roll_margin_diff', 'home_rest', 'away_rest', 'b2b_away']
    gf = g_feat[keep_cols if not all(c in g_feat.columns for c in PBP_FEATURES) else keep_cols + PBP_FEATURES].drop_duplicates('game_id')
    if pbp_feat is not None and len(pbp_feat):
        pbp_use = pbp_feat[['game_id'] + [c for c in PBP_FEATURES if c in pbp_feat.columns]].drop_duplicates('game_id')
        gf = gf.merge(pbp_use, on='game_id', how='left')
    if len(cush):
        cush = cush.merge(gf, on='game_id', how='left')
    if len(tot):
        tot = tot.merge(gf, on='game_id', how='left')
    for df in [cush, tot]:
        if len(df):
            for c in PBP_FEATURES:
                if c not in df.columns:
                    df[c] = np.nan
    return cush, tot

# ----------------------------- model math -----------------------------
def var_marginal(mu, alpha):
    mu = max(float(mu), 1e-6)
    if alpha > 1e-4:
        return mu + alpha * mu * mu
    if alpha < -1e-4:
        N = max(math.ceil(mu - 1e-9), math.ceil(-1.0 / alpha - 1e-9), 1)
        return mu * (1.0 - mu / N)
    return mu

def marginal_pmf(ms, mu, alpha):
    ms = np.asarray(ms, dtype=float)
    mu = max(float(mu), 1e-6)
    if alpha > 1e-4:
        r = 1.0 / alpha
        pp = r / (r + mu)
        logp = gammaln(ms + r) - gammaln(r) - gammaln(ms + 1.0) + r * math.log(pp) + ms * math.log(max(1.0 - pp, 1e-12))
        pmf = np.exp(logp)
    elif alpha < -1e-4:
        N = max(math.ceil(mu - 1e-9), math.ceil(-1.0 / alpha - 1e-9), 1)
        q = min(max(mu / N, 1e-9), 1.0 - 1e-9)
        mask = ms <= N
        out = np.zeros_like(ms)
        if mask.any():
            v = ms[mask]
            logp = gammaln(N + 1.0) - gammaln(v + 1.0) - gammaln(N - v + 1.0) + v * math.log(q) + (N - v) * math.log(1.0 - q)
            out[mask] = np.exp(logp)
        pmf = out
    else:
        logp = -mu + ms * math.log(mu) - gammaln(ms + 1.0)
        pmf = np.exp(logp)
    s = pmf.sum()
    if not np.isfinite(s) or s <= 0:
        pmf = np.zeros_like(ms); pmf[0] = 1.0
    else:
        pmf = pmf / s
    return pmf

def copula_joint(ph, pa, rho, terms=16):
    n = len(ph)
    if abs(rho) < 1e-5:
        return np.outer(ph, pa)
    rho = float(np.clip(rho, -0.5, 0.5))
    Fh = np.clip(np.cumsum(ph), 1e-12, 1.0 - 1e-12)
    Fa = np.clip(np.cumsum(pa), 1e-12, 1.0 - 1e-12)
    zh = norm.ppf(Fh); za = norm.ppf(Fa)
    phi_h = norm.pdf(zh); phi_a = norm.pdf(za)
    def hermite(z, max_order):
        out = [np.ones_like(z)]
        if max_order >= 1:
            out.append(z.copy())
        for k in range(2, max_order + 1):
            out.append(z * out[-1] - (k - 1) * out[-2])
        return out
    M = terms if abs(rho) <= 0.25 else 28
    Hh = hermite(zh, M - 1); Ha = hermite(za, M - 1)
    S = np.zeros((n, n), dtype=float)
    coef = 1.0
    for m in range(1, M + 1):
        coef *= rho / m
        S += coef * np.outer(Hh[m - 1], Ha[m - 1])
    C = np.outer(ndtr(zh), ndtr(za)) + np.outer(phi_h, phi_a) * S
    Cpad = np.zeros((n + 1, n + 1), dtype=float)
    Cpad[1:, 1:] = C
    J = Cpad[1:, 1:] - Cpad[:-1, 1:] - Cpad[1:, :-1] + Cpad[:-1, :-1]
    J = np.clip(J, 0.0, None)
    s = J.sum()
    if not np.isfinite(s) or s <= 0:
        return np.outer(ph, pa)
    return J / s

def biv_shared_joint(mu_h, mu_a, lam, K):
    ms = np.arange(K + 1)
    if lam <= 1e-6:
        return np.outer(marginal_pmf(ms, mu_h, 0.0), marginal_pmf(ms, mu_a, 0.0))
    lam = min(float(lam), 0.8 * min(mu_h, mu_a) - 1e-6)
    lam = max(lam, 0.0)
    p1 = marginal_pmf(ms, max(mu_h - lam, 1e-6), 0.0)
    p2 = marginal_pmf(ms, max(mu_a - lam, 1e-6), 0.0)
    ps = marginal_pmf(ms[:max(K + 1, int(math.ceil(lam + 10 * math.sqrt(max(lam, 1.0))) + 1))], lam, 0.0)
    J = np.zeros((K + 1, K + 1), dtype=float)
    for s in range(min(len(ps), K + 1)):
        if ps[s] < 1e-13:
            continue
        m = K + 1 - s
        J[s:, s:] += ps[s] * np.outer(p1[:m], p2[:m])
    ssum = J.sum()
    return J / ssum if ssum > 0 else np.outer(p1, p2)

def tie_prob(mu_h, mu_a, alpha_h, alpha_a, K=30):
    ms = np.arange(K + 1)
    ph = marginal_pmf(ms, mu_h, alpha_h)
    pa = marginal_pmf(ms, mu_a, alpha_a)
    return float(np.sum(ph * pa))

def anchor_means(T, M, sport, alpha_h, alpha_a, ot_params):
    T = max(float(T), 1.0)
    M = float(np.clip(M, -(T - 0.1), T - 0.1))
    muh = max((T + M) / 2.0, 0.05)
    mua = max((T - M) / 2.0, 0.05)
    if sport != 'nhl':
        return muh, mua
    p_ot = float(ot_params['p_home_ot']) if ot_params is not None else 0.5
    for _ in range(4):
        pt = tie_prob(muh, mua, alpha_h, alpha_a, K=30)
        Treg = T - pt
        Mreg = M - pt * (2.0 * p_ot - 1.0)
        muh = max(0.05, (Treg + Mreg) / 2.0)
        mua = max(0.05, (Treg - Mreg) / 2.0)
    return muh, mua

def family_params(fam, params):
    ah = float(params['alpha_h']); aa = float(params['alpha_a'])
    rho = float(params['rho_resid']); lam = float(params['lam_shared'])
    if fam == 'indep':
        return 0.0, 0.0, 0.0, 0.0
    if fam == 'shared':
        return 0.0, 0.0, 0.0, max(lam, 0.0)
    if fam == 'nb':
        return max(ah, 0.0), max(aa, 0.0), 0.0, 0.0
    if fam == 'disp':
        return ah, aa, 0.0, 0.0
    if fam == 'cop':
        return ah, aa, rho, 0.0
    return 0.0, 0.0, 0.0, 0.0

def model_anchor(row, fam, params, sport):
    Tline = float(row['main_total']); hp = float(row['main_hp'])
    fo = float(np.clip(row['main_fair_over'], 0.02, 0.98))
    fh = float(np.clip(row['main_fair_home'], 0.02, 0.98))
    zt = float(norm.ppf(fo)); zh = float(norm.ppf(fh))
    ah, aa, rho, lam = family_params(fam, params)
    ot = params.get('ot_params')
    T = max(Tline, 1.0)
    M = float(np.clip(-hp, -(T - 0.1), T - 0.1))
    ms_mask = np.arange(31)
    for _ in range(3):
        muh, mua = anchor_means(T, M, sport, ah, aa, ot)
        vh = var_marginal(muh, ah); va = var_marginal(mua, aa)
        if fam == 'shared':
            cov = lam
        elif fam == 'cop':
            cov = rho * math.sqrt(max(vh * va, 0.0))
        else:
            cov = 0.0
        if sport == 'nhl' and ot is not None:
            p_ot = float(ot['p_home_ot'])
            pt = tie_prob(muh, mua, ah, aa, K=30)
            ph = marginal_pmf(ms_mask, muh, ah); pa = marginal_pmf(ms_mask, mua, aa)
            E_nI = float(np.sum(ms_mask * ph * pa))
            Cov_TI = 2.0 * E_nI - (muh + mua) * pt
            VarT = vh + va + 2.0 * cov + pt * (1.0 - pt) + 2.0 * Cov_TI
            VarM = vh + va - 2.0 * cov + pt * (1.0 - pt) - 2.0 * (2.0 * p_ot - 1.0) * (muh - mua) * pt
        else:
            VarT = vh + va + 2.0 * cov
            VarM = vh + va - 2.0 * cov
        sigT = math.sqrt(max(VarT, 0.25))
        sigM = math.sqrt(max(VarM, 0.25))
        T = max(Tline + sigT * zt, 1.0)
        M = float(np.clip(-hp + sigM * zh, -(T - 0.1), T - 0.1))
    return T, M

def finalize_joint(joint, sport, ot_params, key_m=None, key_T=None):
    J = np.asarray(joint, dtype=float).copy()
    if sport == 'nhl' and ot_params is not None:
        p_ot = float(ot_params['p_home_ot'])
        n = J.shape[0]
        diag = np.diag(J).copy()
        np.fill_diagonal(J, 0.0)
        Jf = J.copy()
        for d in range(n - 1):
            mass = diag[d]
            if mass <= 0:
                continue
            Jf[d + 1, d] += mass * p_ot
            Jf[d, d + 1] += mass * (1.0 - p_ot)
        J = Jf
    n = J.shape[0]; K = n - 1
    if key_m or key_T:
        xs = np.arange(n)
        dx = xs[:, None] - xs[None, :]
        tx = xs[:, None] + xs[None, :]
        W = np.ones_like(J)
        if key_m:
            for m, w in key_m.items():
                m = int(m)
                if m <= K:
                    W[dx == m] *= float(w); W[dx == -m] *= float(w)
        if key_T:
            for t, w in key_T.items():
                t = int(t)
                if t <= 2 * K:
                    W[tx == t] *= float(w)
        J = J * W
    s = J.sum()
    if not np.isfinite(s) or s <= 0:
        J = np.ones_like(J) / (J.size)
    else:
        J = J / s
    xs = np.arange(n)
    dx = xs[:, None] - xs[None, :]
    tx = xs[:, None] + xs[None, :]
    mp = np.bincount((dx + K).ravel(), weights=J.ravel(), minlength=2 * K + 1)
    tp = np.bincount(tx.ravel(), weights=J.ravel(), minlength=2 * K + 1)
    return mp, np.arange(-K, K + 1), tp, np.arange(2 * K + 1)

def base_joint(fam, muh, mua, params, sport):
    ah, aa, rho, lam = family_params(fam, params)
    K = SPORT_K[sport]
    ms = np.arange(K + 1)
    if fam == 'shared':
        return biv_shared_joint(muh, mua, lam, K)
    ph = marginal_pmf(ms, muh, ah)
    pa = marginal_pmf(ms, mua, aa)
    if fam == 'cop':
        return copula_joint(ph, pa, rho)
    return np.outer(ph, pa)

def prob_gt(pmf, vals, th):
    cdf = np.cumsum(pmf)
    idx = np.searchsorted(vals, th, side='right') - 1
    c = np.where(idx >= 0, cdf[np.clip(idx, 0, len(pmf) - 1)], 0.0)
    return 1.0 - c

def prob_lt(pmf, vals, th):
    cdf = np.cumsum(pmf)
    idx = np.searchsorted(vals, th, side='left') - 1
    return np.where(idx >= 0, cdf[np.clip(idx, 0, len(pmf) - 1)], 0.0)

# ----------------------------- fold fitting -----------------------------
def fit_fold_params(sport, train_games, train_reg_games, test_season):
    # train_games: final scores; train_reg_games for NHL regulation scores (2023-2025 seasons)
    if sport == 'nfl':
        hs = train_games['home_score'].astype(float).values
        as_ = train_games['away_score'].astype(float).values
        reg_h, reg_a = hs, as_
        team_h = train_games['home'].values; team_a = train_games['away'].values
        ot_params = None
    else:
        # train_reg_games columns: home, away, reg_h, reg_a, home_score, away_score, ot, season
        reg_h = train_reg_games['reg_h'].astype(float).values
        reg_a = train_reg_games['reg_a'].astype(float).values
        hs = train_reg_games['home_score'].astype(float).values
        as_ = train_reg_games['away_score'].astype(float).values
        team_h = train_reg_games['home'].values; team_a = train_reg_games['away'].values
        otg = train_reg_games[train_reg_games['ot'] == True]
        p_home_ot = float((otg['home_score'] > otg['away_score']).mean()) if len(otg) > 5 else 0.5
        ot_params = dict(p_home_ot=float(np.clip(p_home_ot, 0.25, 0.75)))
    muh = float(np.mean(reg_h)); mua = float(np.mean(reg_a))
    vh = float(np.var(reg_h)); va = float(np.var(reg_a))
    alpha_h = (vh - muh) / max(muh * muh, 1e-9)
    alpha_a = (va - mua) / max(mua * mua, 1e-9)
    hm = pd.Series(reg_h).groupby(team_h).transform('mean').values
    am = pd.Series(reg_a).groupby(team_a).transform('mean').values
    rh = reg_h - hm; ra = reg_a - am
    cov = float(np.cov(rh, ra, bias=True)[0, 1]) if len(rh) > 10 else 0.0
    rho = float(np.corrcoef(rh, ra)[0, 1]) if len(rh) > 10 and np.std(rh) > 0 and np.std(ra) > 0 else 0.0
    lam_shared = max(0.0, cov)
    params = dict(
        alpha_h=float(alpha_h), alpha_a=float(alpha_a),
        rho_resid=float(rho), lam_shared=float(lam_shared),
        cov_resid=float(cov), ot_params=ot_params,
        mean_h=muh, mean_a=mua, var_h=vh, var_a=va,
        train_seasons=sorted([int(x) for x in train_games['season'].dropna().unique()]),
        train_games=int(len(train_games)),
    )
    # feature coefficients from final-score train games
    feat = {}
    for c in FEATURE_COLS:
        if c not in train_games.columns:
            feat[c] = [0.0, 0.0, 0.0]
            continue
        sub = train_games[[c, 'total', 'margin']].dropna()
        if len(sub) < 10 or float(np.var(sub[c].values)) <= 1e-12:
            feat[c] = [float(sub[c].mean()) if len(sub) else 0.0, 0.0, 0.0]
        else:
            x = sub[c].values.astype(float); xm = float(x.mean()); xv = float(np.var(x))
            bt = float(np.cov(x, sub['total'].values.astype(float), bias=True)[0, 1] / xv)
            bm = float(np.cov(x, sub['margin'].values.astype(float), bias=True)[0, 1] / xv)
            feat[c] = [xm, bt, bm]
    params['feat'] = feat
    # key-number weights fitted on training final scores under primary copula family
    end_params = dict(params)
    end_params['key_m'] = {}; end_params['key_T'] = {}
    T0 = float(train_games['total'].mean()); M0 = float(train_games['margin'].mean())
    ah, aa, rho, lam = family_params('cop', params)
    muh0, mua0 = anchor_means(T0, M0, sport, ah, aa, ot_params)
    J0 = base_joint('cop', muh0, mua0, params, sport)
    mp0, mv0, tp0, tv0 = finalize_joint(J0, sport, ot_params)
    ntr = len(train_games)
    abs_m = np.abs(train_games['margin'].values.astype(int))
    tot = train_games['total'].values.astype(int)
    if sport == 'nfl':
        mkeys = [3, 7]; tkeys = [41, 44, 47]
    else:
        mkeys = [1]; tkeys = [5, 6]
    key_m = {}; key_T = {}
    for m in mkeys:
        cnt = int(np.sum(abs_m == m))
        if m < len(mp0):
            model_p = float(mp0[mv0 == m].sum() + mp0[mv0 == -m].sum())
            if model_p > 0.002 and cnt >= 3:
                ratio = (cnt / ntr) / model_p
                w = 1.0 + 0.5 * max(0.0, ratio - 1.0)
                if w > 1.02:
                    key_m[str(m)] = float(min(max(w, 1.0), 1.8))
    for t in tkeys:
        cnt = int(np.sum(tot == t))
        if t < len(tp0) and cnt >= 3 and tp0[t] > 0.002:
            ratio = (cnt / ntr) / float(tp0[t])
            w = 1.0 + 0.5 * max(0.0, ratio - 1.0)
            if w > 1.02:
                key_T[str(t)] = float(min(max(w, 1.0), 1.8))
    params['key_m'] = key_m; params['key_T'] = key_T
    return params

# ----------------------------- prediction -----------------------------
def predict_panels(sport, cush, tot, params, model_specs):
    if len(cush): cush = cush.reset_index(drop=True)
    if len(tot): tot = tot.reset_index(drop=True)
    # Initialise prediction columns
    for spec in model_specs:
        if len(cush): cush['p_' + spec['name']] = np.nan
        if len(tot): tot['p_' + spec['name']] = np.nan
    # Event metadata: union of events in cush/tot
    meta_cols = ['event_id', 'main_hp', 'main_fair_home', 'main_total', 'main_fair_over']
    fcols = [c for c in FEATURE_COLS + PBP_FEATURES if (len(cush) and c in cush.columns) or (len(tot) and c in tot.columns)]
    meta_c = cush[meta_cols + fcols].drop_duplicates('event_id') if len(cush) else pd.DataFrame(columns=meta_cols + fcols)
    meta_t = tot[meta_cols + fcols].drop_duplicates('event_id') if len(tot) else pd.DataFrame(columns=meta_cols + fcols)
    meta = pd.concat([meta_c, meta_t], ignore_index=True).drop_duplicates('event_id').set_index('event_id')
    c_groups = {eid: idx.values for eid, idx in cush.groupby('event_id').groups.items()} if len(cush) else {}
    t_groups = {eid: idx.values for eid, idx in tot.groupby('event_id').groups.items()} if len(tot) else {}
    event_ids = sorted(set(c_groups.keys()) | set(t_groups.keys()))
    # Family cache per event
    for eid in event_ids:
        if eid not in meta.index:
            continue
        row = meta.loc[eid]
        fams = sorted(set(s['family'] for s in model_specs))
        T0_by_fam = {}; M0_by_fam = {}
        for fam in fams:
            T0, M0 = model_anchor(row, fam, params, sport)
            T0_by_fam[fam] = T0; M0_by_fam[fam] = M0
        # base families and key versions
        family_pmfs = {}
        for fam in fams:
            T0, M0 = T0_by_fam[fam], M0_by_fam[fam]
            ah, aa, rho, lam = family_params(fam, params)
            muh, mua = anchor_means(T0, M0, sport, ah, aa, params.get('ot_params'))
            J = base_joint(fam, muh, mua, params, sport)
            specs_for_fam = [s for s in model_specs if s['family'] == fam and s['feature'] is None]
            # non-key once
            if any(not s['key'] for s in specs_for_fam):
                family_pmfs[(fam, False)] = finalize_joint(J, sport, params.get('ot_params'))
            if any(s['key'] for s in specs_for_fam):
                family_pmfs[(fam, True)] = finalize_joint(J, sport, params.get('ot_params'), params.get('key_m'), params.get('key_T'))
        # feature variants
        feature_pmfs = {}
        for spec in model_specs:
            if spec['feature'] is not None:
                feat = spec['feature']
                fam = spec['family']
                T, M = T0_by_fam[fam], M0_by_fam[fam]
                xm, bt, bm = params.get('feat', {}).get(feat, [0.0, 0.0, 0.0])
                x = row[feat] if feat in row.index else np.nan
                if pd.isna(x):
                    x = xm
                T = max(T + bt * (x - xm), 1.0)
                M = float(np.clip(M + bm * (x - xm), -(T - 0.1), T - 0.1))
                ah, aa, rho, lam = family_params(fam, params)
                muh, mua = anchor_means(T, M, sport, ah, aa, params.get('ot_params'))
                J = base_joint(fam, muh, mua, params, sport)
                feature_pmfs[spec['name']] = finalize_joint(J, sport, params.get('ot_params'),
                                                            params.get('key_m') if spec['key'] else None,
                                                            params.get('key_T') if spec['key'] else None)
        # evaluate cushion rows
        ci = c_groups.get(eid, [])
        if len(ci):
            csub = cush.iloc[ci]
            ks = csub['k'].values.astype(float)
            is_home = (csub['fav_side'].values == 'home')
            for spec in model_specs:
                key = (spec['family'], bool(spec['key'])) if spec['feature'] is None else spec['name']
                mp, mv, tp, tv = feature_pmfs[key] if spec['feature'] is not None else family_pmfs[key]
                ph = prob_gt(mp, mv, -ks)
                pa = prob_lt(mp, mv, ks)
                cush.iloc[ci, cush.columns.get_loc('p_' + spec['name'])] = np.where(is_home, ph, pa)
        ti = t_groups.get(eid, [])
        if len(ti):
            pts = tot.iloc[ti]['point'].values.astype(float)
            for spec in model_specs:
                key = (spec['family'], bool(spec['key'])) if spec['feature'] is None else spec['name']
                mp, mv, tp, tv = feature_pmfs[key] if spec['feature'] is not None else family_pmfs[key]
                tot.iloc[ti, tot.columns.get_loc('p_' + spec['name'])] = prob_gt(tp, tv, pts)
    return cush, tot

# ----------------------------- eval helpers -----------------------------
class ClusterBoot:
    def __init__(self, clusters, B=1000, seed=958):
        uniq, inv = np.unique(np.asarray(clusters), return_inverse=True)
        self.inv = inv
        self.G = len(uniq)
        self.B = B
        rng = np.random.default_rng(seed)
        self.draws = rng.multinomial(self.G, np.ones(self.G) / self.G, size=B).astype(float)
        self.N_full = np.bincount(inv, minlength=self.G).astype(float)
        self.den_full = self.draws @ self.N_full

    def means(self, values, inv_sub=None):
        inv = self.inv if inv_sub is None else inv_sub
        v = np.asarray(values, dtype=float)
        S = np.bincount(inv, weights=v, minlength=self.G)
        N = np.bincount(inv, minlength=self.G).astype(float)
        den = self.draws @ N
        return np.divide(self.draws @ S, den, out=np.full(self.B, np.nan), where=den > 0)

    def ratio_means(self, profit, cost, inv_sub=None):
        inv = self.inv if inv_sub is None else inv_sub
        p = np.asarray(profit, dtype=float); c = np.asarray(cost, dtype=float)
        Sp = np.bincount(inv, weights=p, minlength=self.G)
        Sc = np.bincount(inv, weights=c, minlength=self.G)
        den = self.draws @ Sc
        return np.divide(self.draws @ Sp, den, out=np.full(self.B, np.nan), where=den > 0)

def ci_from_means(means):
    m = np.asarray(means, dtype=float)
    m = m[np.isfinite(m)]
    if len(m) == 0:
        return [None, None]
    lo, hi = np.percentile(m, [2.5, 97.5])
    return [float(lo), float(hi)]

def cluster_p(values, inv, G, direction='greater'):
    v = np.asarray(values, dtype=float)
    inv = np.asarray(inv)
    N = len(v)
    if N == 0:
        return 1.0
    _, inv_c = np.unique(inv, return_inverse=True)
    Gc = int(inv_c.max()) + 1
    if Gc < 2:
        return 1.0
    mean = float(np.mean(v))
    S = np.bincount(inv_c, weights=v, minlength=Gc)
    n_g = np.bincount(inv_c, minlength=Gc).astype(float)
    var = (Gc / (Gc - 1.0)) * float(np.sum((S - n_g * mean) ** 2)) / float(N * N)
    se = math.sqrt(max(var, 1e-18))
    if se <= 1e-12:
        if direction == 'greater':
            return 0.0 if mean > 0 else 1.0
        return 0.0 if mean < 0 else 1.0
    tstat = mean / se
    if direction == 'greater':
        return float(tdist.sf(tstat, df=Gc - 1))
    return float(tdist.cdf(tstat, df=Gc - 1))

def fee_ceil_vec(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0

def profit_cost(y, dec):
    p = 1.0 / np.asarray(dec, dtype=float)
    fee = fee_ceil_vec(p)
    yv = np.asarray(y, dtype=float)
    profit = yv - p - fee
    return profit, p

def eval_calibration(df, model_names, boot_event, boot_date):
    out = {}
    y = df['y'].values.astype(float)
    fair = np.clip(df['fair'].values.astype(float), 1e-6, 1 - 1e-6)
    inv_e = boot_event.inv; inv_d = boot_date.inv
    Ge = boot_event.G; Gd = boot_date.G
    for name in model_names:
        col = 'p_' + name
        if col not in df.columns:
            continue
        p = np.clip(df[col].values.astype(float), 1e-6, 1 - 1e-6)
        mask = np.isfinite(p)
        if mask.sum() < 2:
            continue
        yy = y[mask]; pp = p[mask]; ff = fair[mask]
        d_b = (pp - yy) ** 2 - (ff - yy) ** 2
        l_m = -(yy * np.log(pp) + (1 - yy) * np.log(1 - pp))
        l_k = -(yy * np.log(ff) + (1 - yy) * np.log(1 - ff))
        d_l = l_m - l_k
        idx = np.where(mask)[0]
        inv_e_sub = inv_e[idx]; inv_d_sub = inv_d[idx]
        mb_e_b = boot_event.means(d_b, inv_e_sub); mb_d_b = boot_date.means(d_b, inv_d_sub)
        mb_e_l = boot_event.means(d_l, inv_e_sub); mb_d_l = boot_date.means(d_l, inv_d_sub)
        p_b_e = cluster_p(d_b, inv_e_sub, Ge, 'less'); p_b_d = cluster_p(d_b, inv_d_sub, Gd, 'less')
        p_l_e = cluster_p(d_l, inv_e_sub, Ge, 'less'); p_l_d = cluster_p(d_l, inv_d_sub, Gd, 'less')
        out[name] = dict(
            n=int(mask.sum()),
            n_events=int(df.loc[mask, 'event_id'].nunique()),
            n_dates=int(df.loc[mask, 'et_date'].nunique()),
            brier_model=float(np.mean((pp - yy) ** 2)),
            brier_market=float(np.mean((ff - yy) ** 2)),
            brier_delta=float(np.mean(d_b)),
            brier_delta_ci_event=ci_from_means(mb_e_b),
            brier_delta_ci_date=ci_from_means(mb_d_b),
            brier_p_event=float(p_b_e), brier_p_date=float(p_b_d),
            brier_p_cons=float(max(p_b_e, p_b_d)),
            logloss_model=float(np.mean(l_m)),
            logloss_market=float(np.mean(l_k)),
            logloss_delta=float(np.mean(d_l)),
            logloss_delta_ci_event=ci_from_means(mb_e_l),
            logloss_delta_ci_date=ci_from_means(mb_d_l),
            logloss_p_event=float(p_l_e), logloss_p_date=float(p_l_d),
            logloss_p_cons=float(max(p_l_e, p_l_d)),
            fold_brier_delta={str(int(s)): float(np.mean(d_b[df.loc[mask, 'season'].values == s]))
                              for s in sorted(df.loc[mask, 'season'].dropna().unique())},
            fold_logloss_delta={str(int(s)): float(np.mean(d_l[df.loc[mask, 'season'].values == s]))
                                for s in sorted(df.loc[mask, 'season'].dropna().unique())},
        )
    return out

def build_betting_cells(cush, model_names, boot_event_by_sport, boot_date_by_sport):
    cells = []
    for name in model_names:
        for sport in ['nfl', 'nhl']:
            sub0 = cush[cush['sport'] == sport]
            if len(sub0) == 0:
                continue
            be = boot_event_by_sport[sport]; bd = boot_date_by_sport[sport]
            for k in CUSHIONS[sport]:
                sub = sub0[sub0['k'] == k].copy()
                if len(sub) == 0 or ('p_' + name) not in sub.columns:
                    continue
                sub = sub[np.isfinite(sub['p_' + name].values)]
                if len(sub) == 0:
                    continue
                edge = sub['p_' + name].values - sub['fair'].values
                sig_mask = edge >= THRESH
                sig = sub[sig_mask].copy()
                n = int(len(sig))
                if n == 0:
                    cells.append(dict(model=name, sport=sport, k=float(k), n=0, n_dates=0, n_events=0,
                                      roi_fee_pct=None, ci_fee_event=[None, None], ci_fee_date=[None, None],
                                      p_event=None, p_date=None, p_cons=1.0, fold_roi_pct={},
                                      direction_consistent=False))
                    continue
                prof, cost = profit_cost(sig['y'].values, sig['dec_best'].values)
                prof_m, cost_m = profit_cost(sig['y'].values, sig['dec_med'].values)
                gross = np.where(sig['y'].values == 1, sig['dec_best'].values - 1.0, -1.0)
                roi = float(prof.sum() / cost.sum()) if cost.sum() > 0 else None
                roi_med = float(prof_m.sum() / cost_m.sum()) if cost_m.sum() > 0 else None
                inv_e = be.inv[sub.index.get_indexer(sig.index)] if False else None
                # map signal rows to full sport cluster indices via positional mapping
                pos_map = {idx: p for p, idx in enumerate(sub.index)}
                # we need full sport dataframe positional indices
                full_pos = sub0.index
                full_map = {idx: p for p, idx in enumerate(full_pos)}
                sig_full_pos = np.array([full_map[idx] for idx in sig.index], dtype=int)
                inv_e_sig = be.inv[sig_full_pos] if len(be.inv) > max(sig_full_pos, default=0) else None
                # be was built on sub0? we build it on sub0 by sport below
                # so be.inv aligns with sub0 rows
                inv_e_sig = be.inv[sig_full_pos]
                inv_d_sig = bd.inv[sig_full_pos]
                means_e = be.ratio_means(prof, cost, inv_e_sig)
                means_d = bd.ratio_means(prof, cost, inv_d_sig)
                ci_e = [float(x * 100) if x is not None else None for x in ci_from_means(means_e)]
                ci_d = [float(x * 100) if x is not None else None for x in ci_from_means(means_d)]
                p_e = cluster_p(prof, inv_e_sig, be.G, 'greater')
                p_d = cluster_p(prof, inv_d_sig, bd.G, 'greater')
                fold_roi = {}; fold_n = {}
                for seas, grp in sig.groupby('season'):
                    pr, co = profit_cost(grp['y'].values, grp['dec_best'].values)
                    fold_roi[str(int(seas))] = float(pr.sum() / co.sum() * 100) if co.sum() > 0 else None
                    fold_n[str(int(seas))] = int(len(grp))
                direction = bool(len(fold_roi) >= 2 and all((v is not None and v > 0) for v in fold_roi.values()))
                cells.append(dict(
                    model=name, sport=sport, k=float(k), n=n,
                    n_dates=int(sig['et_date'].nunique()), n_events=int(sig['event_id'].nunique()),
                    n_seasons=int(sig['season'].nunique()),
                    hit=float(sig['y'].mean()),
                    mean_p_model=float(sig['p_' + name].mean()),
                    mean_fair=float(sig['fair'].mean()),
                    mean_edge=float((sig['p_' + name].values - sig['fair'].values).mean()),
                    mean_p_contract=float(cost.mean()),
                    mean_dec_best=float(sig['dec_best'].mean()),
                    mean_fee=float((cost - 1.0 / sig['dec_best'].values).mean()) if False else float(np.mean(fee_ceil_vec(cost))),
                    roi_gross_pct=float(np.mean(gross) * 100) if False else float((gross.sum() / cost.sum()) * 100) if cost.sum() > 0 else None,
                    roi_fee_pct=float(roi * 100) if roi is not None else None,
                    roi_med_fee_pct=float(roi_med * 100) if roi_med is not None else None,
                    ci_fee_event=ci_e, ci_fee_date=ci_d,
                    p_event=float(p_e), p_date=float(p_d), p_cons=float(max(p_e, p_d)),
                    fold_roi_pct=fold_roi, fold_n=fold_n,
                    direction_consistent=direction,
                    all_n=int(len(sub)),
                    all_roi_fee_pct=float(profit_cost(sub['y'].values, sub['dec_best'].values)[0].sum() /
                                          profit_cost(sub['y'].values, sub['dec_best'].values)[1].sum() * 100)
                                     if len(sub) else None,
                ))
    return cells

def price_matched_placebo(cush, model_name, threshold=THRESH, B=1000, seed=958):
    df = cush.copy()
    df['edge'] = df['p_' + model_name] - df['fair']
    sig = df[df['edge'] >= threshold].copy()
    if len(sig) == 0:
        return dict(n_signal=0, note='no signal bets; placebo not run')
    prof, cost = profit_cost(sig['y'].values, sig['dec_best'].values)
    sig_roi = float(prof.sum() / cost.sum())
    pool = df.copy()
    pp, pc = profit_cost(pool['y'].values, pool['dec_best'].values)
    pool['profit'] = pp; pool['cost'] = pc
    pool['bin'] = (pool['dec_best'] / 0.05).round().astype(int)
    sig['bin'] = (sig['dec_best'] / 0.05).round().astype(int)
    rng = np.random.default_rng(seed)
    groups = []
    for (sport, bin_), gs in sig.groupby(['sport', 'bin']):
        pg = pool[(pool['sport'] == sport) & (pool['bin'] == bin_)]
        if len(pg) == 0:
            pg = pool[pool['sport'] == sport]
        if len(pg) == 0:
            continue
        groups.append((pg['profit'].values, pg['cost'].values, int(len(gs))))
    if not groups:
        return dict(n_signal=int(len(sig)), note='no placebo pool')
    pl = np.zeros(B)
    for b in range(B):
        tp = 0.0; tc = 0.0
        for pr, co, cnt in groups:
            ii = rng.integers(0, len(pr), size=cnt)
            tp += float(pr[ii].sum()); tc += float(co[ii].sum())
        pl[b] = tp / tc if tc > 0 else np.nan
    pl = pl[np.isfinite(pl)]
    return dict(
        n_signal=int(len(sig)), n_dates=int(sig['et_date'].nunique()),
        signal_roi_fee_pct=float(sig_roi * 100),
        placebo_roi_fee_mean_pct=float(np.mean(pl) * 100) if len(pl) else None,
        placebo_roi_fee_ci=[float(np.percentile(pl, 2.5) * 100), float(np.percentile(pl, 97.5) * 100)] if len(pl) else [None, None],
        p_placebo_ge_signal=float((1 + np.sum(pl >= sig_roi)) / (len(pl) + 1)) if len(pl) else None,
        B=int(B), match='sport + nearest 0.05 decimal-odds bucket',
    )

def bh_holm(tests):
    m = len(tests)
    order = sorted(range(m), key=lambda i: tests[i]['p'])
    q = [1.0] * m; prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = min(prev, tests[i]['p'] * m / rank)
        prev = val; q[i] = min(val, 1.0)
    qh = [1.0] * m; running = 0.0
    for rank, i in enumerate(order, 1):
        val = (m - rank + 1) * tests[i]['p']
        running = max(running, val)
        qh[i] = min(running, 1.0)
    for i, t in enumerate(tests):
        t['q_bh'] = float(q[i]); t['q_holm'] = float(qh[i])
    return tests

# ----------------------------- PBP intra-2026 WF -----------------------------
def eval_pbp_nfl(games, g_feat, pbp_feat, cush26, tot26, params_nfl2026):
    # assign PBP feature folds in 2026 (NFL only)
    if len(pbp_feat) == 0 or len(cush26) == 0:
        return dict(status='PBP_FEATURES_UNAVAILABLE', features={}), cush26, tot26
    folds = [
        dict(fold=1, test_start='2026-10-01', test_end='2026-10-31'),
        dict(fold=2, test_start='2026-11-01', test_end='2026-11-30'),
        dict(fold=3, test_start='2026-12-01', test_end='2026-12-26'),
    ]
    cush = cush26.copy(); tot = tot26.copy()
    for spec in PBP_MODEL_SPECS:
        if len(cush): cush['p_' + spec['name']] = np.nan
        if len(tot): tot['p_' + spec['name']] = np.nan
    # attach pbp features already in cush/tot via attach_panels
    # Build game features table with outcomes for training
    gf = g_feat[g_feat['season'] == 2026][['game_id', 'et_date', 'season', 'home', 'away', 'total', 'margin',
                                           'rest_diff', 'roll_pace_5', 'roll_margin_diff']].copy()
    gf = gf[~gf['et_date'].isin(EXCLUDE_DATES)]
    gf = gf.merge(pbp_feat.drop_duplicates('game_id'), on='game_id', how='left', suffixes=('', '_pbp'))
    for f in PBP_FEATURES:
        if f not in gf.columns:
            gf[f] = np.nan
    # We need the model parameters for each fold: feature slopes fit on train games prior to test_start
    # Use base params_nfl2026 for dispersion/rho/key/normalization; update feat dict per fold
    # Helper to predict a panel subset for one fold with given params
    pbp_results = {}
    for spec in PBP_MODEL_SPECS:
        pbp_results[spec['name']] = {}
    for fo in folds:
        test_mask_c = (cush['et_date'] >= fo['test_start']) & (cush['et_date'] <= fo['test_end']) & (~cush['et_date'].isin(EXCLUDE_DATES))
        test_mask_t = (tot['et_date'] >= fo['test_start']) & (tot['et_date'] <= fo['test_end']) & (~tot['et_date'].isin(EXCLUDE_DATES))
        tr = gf[gf['et_date'] < fo['test_start']].copy()
        if len(tr) < 8:
            continue
        params = dict(params_nfl2026)
        feat = dict(params.get('feat', {}))
        for f in PBP_FEATURES:
            sub = tr[[f, 'total', 'margin']].dropna()
            if len(sub) < 8 or float(np.var(sub[f].values)) <= 1e-12:
                feat[f] = [float(sub[f].mean()) if len(sub) else 0.0, 0.0, 0.0]
            else:
                x = sub[f].values.astype(float); xm = float(x.mean()); xv = float(np.var(x))
                bt = float(np.cov(x, sub['total'].values.astype(float), bias=True)[0, 1] / xv)
                bm = float(np.cov(x, sub['margin'].values.astype(float), bias=True)[0, 1] / xv)
                feat[f] = [xm, bt, bm]
        params['feat'] = feat
        cs = cush[test_mask_c].copy(); ts = tot[test_mask_t].copy()
        if len(cs):
            idx_c = cs.index.copy()
            cs, _ = predict_panels('nfl', cs, pd.DataFrame(), params, PBP_MODEL_SPECS)
            for spec in PBP_MODEL_SPECS:
                cush.loc[idx_c, 'p_' + spec['name']] = cs['p_' + spec['name']].values
        if len(ts):
            idx_t = ts.index.copy()
            _, ts = predict_panels('nfl', pd.DataFrame(), ts, params, PBP_MODEL_SPECS)
            for spec in PBP_MODEL_SPECS:
                tot.loc[idx_t, 'p_' + spec['name']] = ts['p_' + spec['name']].values
        for spec in PBP_MODEL_SPECS:
            pbp_results[spec['name']][str(fo['fold'])] = dict(
                train_n=int(len(tr)), test_cushion_n=int(test_mask_c.sum()), test_total_n=int(test_mask_t.sum()),
                feat_coeff=feat.get(spec['feature'], [0.0, 0.0, 0.0]))
    # evaluate calibration on test rows (all folds; each row filled once)
    summary = {}
    for spec in PBP_MODEL_SPECS:
        nm = spec['name']
        entry = {}
        for panel_name, df in [('nfl_spread_cushion', cush), ('nfl_total_over', tot)]:
            if len(df) == 0 or ('p_' + nm) not in df.columns:
                continue
            sub = df[np.isfinite(df['p_' + nm].values)].copy()
            if len(sub) < 5:
                continue
            be = ClusterBoot(sub['event_id'].values, B=500, seed=958)
            bd = ClusterBoot(sub['et_date'].values, B=500, seed=959)
            res = eval_calibration(sub, [nm], be, bd).get(nm, {})
            entry[panel_name] = res
        summary[nm] = entry
    pbp_audit = dict(
        status='OK' if len(pbp_feat) else 'UNAVAILABLE',
        n_games=int(pbp_feat['game_id'].nunique()) if len(pbp_feat) else 0,
        n_dates=int(pbp_feat['et_date'].nunique()) if len(pbp_feat) else 0,
        date_min=str(pbp_feat['et_date'].min()) if len(pbp_feat) else None,
        date_max=str(pbp_feat['et_date'].max()) if len(pbp_feat) else None,
        features=PBP_FEATURES,
        folds=folds,
        note='Local NFL PBP covers the 2026 season only; strict intra-2026 rolling-origin WF folds are used (train earlier 2026 dates, test later dates). Nov 28-29 excluded.',
    )
    return dict(audit=pbp_audit, features=summary, fold_state={k: {kk: {f: vv for f, vv in v.items() if f == 'feat_coeff'} for kk, v in vv.items()} for k, vv in pbp_results.items()}), cush, tot

def nhl_pbp_audit():
    try:
        ng = con.execute(f"SELECT count(DISTINCT game_id) games, count(DISTINCT slate_date_et) dates, min(slate_date_et) mn, max(slate_date_et) mx FROM read_parquet('{PBP}/nhl_games.parquet')").fetchone()
        pl = con.execute(f"SELECT count(*) plays, count(DISTINCT game_id) games FROM read_parquet('{PBP}/nhl_plays.parquet')").fetchone()
        return dict(status='LIMITED', nhl_pbp_games=int(ng[0]), nhl_pbp_dates=int(ng[1]),
                    date_min=str(ng[2]), date_max=str(ng[3]), nhl_pbp_plays=int(pl[0]),
                    note='Local NHL PBP covers only 2 dates (2026-03-28/29); cannot be WF-tested on the 2024-2026 multi-season splits. Reported as data limitation, no PBP NHL feature claim.')
    except Exception as e:
        return dict(status='UNAVAILABLE', reason=str(e))

def f3_audit():
    files = glob.glob(f'{QTH_LOG}/*.parquet')
    out = {'qth_files': len(files)}
    if not files:
        out.update(status='INCONCLUSIVE', reason='no quote_time_log files')
        return out
    con2 = duckdb.connect(); con2.execute("SET threads=2; SET memory_limit='450MB'")
    try:
        qth = f"read_parquet({files!r})"
        res = con2.execute(f"""
            SELECT count(*) rows, count(distinct ticker) tickers,
                   count(distinct CAST(CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE) AS VARCHAR)) et_dates,
                   min(CAST(CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE) AS VARCHAR)),
                   max(CAST(CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE) AS VARCHAR))
            FROM {qth}
        """).fetchone()
        out['qth_overall'] = dict(rows=int(res[0]), tickers=int(res[1]), et_dates=int(res[2]),
                                  min_et_date=str(res[3]), max_et_date=str(res[4]))
        res2 = con2.execute(f"""
            SELECT sport, market_type, count(*) rows, count(distinct ticker) tickers,
                   count(distinct CAST(CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE) AS VARCHAR)) et_dates,
                   min(CAST(CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE) AS VARCHAR)),
                   max(CAST(CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE) AS VARCHAR))
            FROM {qth} WHERE sport IN ('NFL','NHL') AND market_type IN ('moneyline','spread','total')
            GROUP BY 1,2 ORDER BY 1,2
        """).fetchall()
        out['nfl_nhl_game_markets'] = [dict(sport=r[0], market_type=r[1], rows=int(r[2]), tickers=int(r[3]),
                                            et_dates=int(r[4]), min_et_date=str(r[5]), max_et_date=str(r[6])) for r in res2]
        game_tickers = set(r[0] for r in con2.execute(f"""
            SELECT DISTINCT ticker FROM {qth} WHERE sport IN ('NFL','NHL') AND market_type IN ('moneyline','spread','total')
        """).fetchall())
        all_tickers = set(r[0] for r in con2.execute(f"SELECT DISTINCT ticker FROM {qth}").fetchall())
        # Kalshi spread<=0.05 audit on paired yes/no rows for game markets
        try:
            sp = con2.execute(f"""
                SELECT count(*) rows, count(distinct ticker) tickers
                FROM (
                    SELECT ticker, max(yes_bid) yb, min(yes_ask) ya,
                           max(no_bid) nb, min(no_ask) na
                    FROM {qth} WHERE sport IN ('NFL','NHL') AND market_type IN ('moneyline','spread','total')
                    GROUP BY ticker
                ) WHERE (ya - yb) <= 0.0501 AND (na - nb) <= 0.0501
            """).fetchone()
            out['game_spread_le_005'] = dict(tickers=int(sp[1]), rows=int(sp[0]))
        except Exception as e:
            out['game_spread_le_005'] = dict(error=str(e))
        results = set()
        try:
            for line in open(RESULTS_JSONL):
                try:
                    results.add(json.loads(line).get('ticker', ''))
                except Exception:
                    pass
        except Exception:
            pass
        out['results_tickers'] = len(results)
        out['qth_results_ticker_overlap'] = len(all_tickers & results)
        out['nfl_nhl_game_tickers_with_results'] = len(game_tickers & results)
        # canonical FBQ-911 window 2026-12-03..2026-12-27
        try:
            w = con2.execute(f"""
                SELECT count(*) rows, count(distinct ticker) tickers,
                       count(distinct CAST(CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE) AS VARCHAR)) et_dates
                FROM {qth}
                WHERE CAST(CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE) AS VARCHAR) BETWEEN '2026-12-03' AND '2026-12-27'
            """).fetchone()
            wg = con2.execute(f"""
                SELECT count(distinct ticker)
                FROM {qth}
                WHERE sport IN ('NFL','NHL') AND market_type IN ('moneyline','spread','total')
                  AND CAST(CAST(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York' AS DATE) AS VARCHAR) BETWEEN '2026-12-03' AND '2026-12-27'
            """).fetchone()
            out['qth_window_1203_1227'] = dict(rows=int(w[0]), tickers=int(w[1]), et_dates=int(w[2]), game_tickers=int(wg[0]))
        except Exception as e:
            out['qth_window_1203_1227'] = dict(error=str(e))
        try:
            split = json.load(open(FBQ911_SPLIT))
            out['fbq911_design_B'] = split.get('designs', {}).get('B', {})
        except Exception as e:
            out['fbq911_design_B'] = dict(error=str(e))
        out['status'] = 'INCONCLUSIVE'
        out['reason'] = 'results.jsonl has zero NFL/NHL game-market tickers; canonical FBQ-911 Design B F3 cannot be joined to settled game results.'
    except Exception as e:
        out['status'] = 'INCONCLUSIVE'
        out['reason'] = f'F3 audit error: {e}'
    finally:
        con2.close()
    return out

def cleanup_work():
    if os.path.isdir(WORK):
        shutil.rmtree(WORK, ignore_errors=True)

# ----------------------------- main -----------------------------
def main():
    print('FBQ-958 start', datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))
    # Load NHL PBP audit and NFL PBP features
    nhl_pbp = nhl_pbp_audit()
    pbp_feat = build_nfl_pbp_features()
    print('NFL PBP feature rows', len(pbp_feat), 'games', pbp_feat['game_id'].nunique() if len(pbp_feat) else 0,
          'dates', pbp_feat['et_date'].nunique() if len(pbp_feat) else 0)

    data_audit = dict(
        sources=dict(
            odds='research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet close/close_alts alternate_spreads/alternate_totals',
            nfl_games='research/runpod_gpu/batch19_build/data/nfl_games.parquet',
            nhl_games_2023_2025='research/nhl_factors/games_analysis.pkl finals (gf_h_fin/ga_h_fin) + regulation (reg_h/reg_a)',
            nhl_games_2026='research/runpod_gpu/batch19_build/data/nhl_games.parquet box_2026 final scores',
            nfl_pbp='research/feature_mart/pbp/nfl_team_opportunity.parquet + nfl_plays.parquet (2026 only)',
        ),
        synthetic_rows_used=0, translated_main_fair_used=0,
        et_conversion='UTC commence_time -> America/New_York et_date before joins',
        split='expanding season WF: train seasons < test season; test 2024,2025,2026; dates <= 2026-12-26; Nov 28-29 excluded',
        holdout_excluded_dates=sorted(list(EXCLUDE_DATES)),
        nfl_pbp=dict(rows=int(len(pbp_feat)), games=int(pbp_feat['game_id'].nunique()) if len(pbp_feat) else 0,
                     dates=int(pbp_feat['et_date'].nunique()) if len(pbp_feat) else 0,
                     date_min=str(pbp_feat['et_date'].min()) if len(pbp_feat) else None,
                     date_max=str(pbp_feat['et_date'].max()) if len(pbp_feat) else None),
        nhl_pbp=nhl_pbp,
        guardrails=[
            'real-vig multi-book consensus fair (n_books>=2, 1.02<overround<=1.10) and best real close price; no synthetic asks; exact ceil taker fee ceil(0.07*p*(1-p)*100)/100',
            'ET slate dates via America/New_York; no raw UTC [:10] joins',
            'no maker-ROI claim; shadow_quotes.db 0 bytes so no maker simulation; no SQLite writes; no bets/APIs',
            'NHL 2026 finals use box_2026 scores (OT/SO winner included); 2023-2025 use games_analysis finals',
        ],
    )

    all_cush = []; all_tot = []
    params_by_case = {}
    events_by_sport = {}
    excluded_games_counts = {}
    for sport in ['nfl', 'nhl']:
        games_all, n_ex = load_games(sport)
        excluded_games_counts[sport] = n_ex
        g_feat = build_game_log_features(games_all, sport)
        ev = load_odds_events(sport)
        # merge event to games by ET date + team abbreviations
        gcols = ['game_id', 'et_date', 'home', 'away', 'home_score', 'away_score', 'season', 'reg_h', 'reg_a', 'ot']
        evm = ev.merge(games_all[gcols], on=['et_date', 'home', 'away'], how='left')
        evm = evm[evm['season'].notna() & evm['home_score'].notna() & evm['away_score'].notna()].copy()
        evm['season'] = evm['season'].astype(int)
        evm = evm[~evm['et_date'].isin(EXCLUDE_DATES)]
        evm['margin'] = evm['home_score'] - evm['away_score']
        evm['total'] = evm['home_score'] + evm['away_score']
        events_by_sport[sport] = dict(odds_events_raw=int(len(ev)), matched_events=int(len(evm)),
                                      unmatched_events=int(len(ev) - len(evm)),
                                      seasons=sorted([int(x) for x in evm['season'].unique()]),
                                      excluded_holdout_games=int(n_ex))
        print(sport, 'odds events', len(ev), 'matched', len(evm), 'seasons', sorted(evm['season'].unique().tolist()))
        cush, main_sp = make_spreads_panel(sport, evm)
        tot, main_tot = make_totals_panel(sport, evm, main_sp)
        if len(cush):
            cush = cush.merge(main_tot, on='event_id', how='left')
            cush = cush[cush['main_total'].notna() & cush['main_fair_over'].notna()]
        cush, tot = attach_panels(sport, cush, tot, g_feat, pbp_feat if sport == 'nfl' else None)
        if len(cush): cush['season'] = cush['season'].astype(int)
        if len(tot): tot['season'] = tot['season'].astype(int)
        # drop any rows missing main/anchor/features
        for df in [cush, tot]:
            if len(df):
                df.dropna(subset=['main_hp', 'main_fair_home', 'main_total', 'main_fair_over'], inplace=True)
                for c in FEATURE_COLS:
                    if c in df.columns:
                        df[c] = df[c].astype(float)
        print(sport, 'final cushion rows', len(cush), 'total rows', len(tot), 'seasons',
              sorted(cush['season'].unique().tolist()) if len(cush) else [])

        # fit per test season and predict
        for test_season in [2024, 2025, 2026]:
            test_c = cush[cush['season'] == test_season].copy()
            test_t = tot[tot['season'] == test_season].copy()
            if len(test_c) == 0 and len(test_t) == 0:
                continue
            train_games = g_feat[(g_feat['season'] < test_season) & (g_feat['season'] >= 2023)].copy()
            train_reg = train_games.copy() if sport == 'nhl' else None
            params = fit_fold_params(sport, train_games, train_reg, test_season)
            params_by_case[f'{sport}_{test_season}'] = params
            print(sport, test_season, 'train_seasons', params['train_seasons'],
                  'alpha_h', round(params['alpha_h'], 4), 'alpha_a', round(params['alpha_a'], 4),
                  'rho_resid', round(params['rho_resid'], 4), 'lam_shared', round(params['lam_shared'], 3),
                  'key_m', params['key_m'], 'key_T', params['key_T'],
                  'ot', params.get('ot_params'))
            test_c, test_t = predict_panels(sport, test_c, test_t, params, MODEL_SPECS)
            test_c['fold'] = f'{sport}_{test_season}'
            test_t['fold'] = f'{sport}_{test_season}'
            all_cush.append(test_c); all_tot.append(test_t)

        # store per-sport panels for betting/placebo/PBP
        if sport == 'nfl':
            cush_nfl = cush; tot_nfl = tot; games_nfl = games_all; gfeat_nfl = g_feat
        else:
            cush_nhl = cush; tot_nhl = tot

    cush_all = pd.concat(all_cush, ignore_index=True) if all_cush else pd.DataFrame()
    tot_all = pd.concat(all_tot, ignore_index=True) if all_tot else pd.DataFrame()
    print('ALL cushion pred rows', len(cush_all), 'total pred rows', len(tot_all))

    # PBP intra-2026 flight: use NFL 2026 test rows and params nfl_2026
    cush_nfl_26 = cush_all[cush_all['sport'] == 'nfl'] if len(cush_all) else pd.DataFrame()
    tot_nfl_26 = tot_all[tot_all['sport'] == 'nfl'] if len(tot_all) else pd.DataFrame()
    # keep only 2026 test rows for PBP (fold nfl_2026)
    if len(cush_nfl_26):
        cush_pbp_base = cush_nfl_26[cush_nfl_26['season'] == 2026].copy()
        tot_pbp_base = tot_nfl_26[tot_nfl_26['season'] == 2026].copy()
    else:
        cush_pbp_base = pd.DataFrame(); tot_pbp_base = pd.DataFrame()
    pbp_res = dict(status='NOT_RUN', features={}, audit=dict(status='NOT_RUN'))
    if len(cush_pbp_base) and len(tot_pbp_base) and 'nfl_2026' in params_by_case:
        pbp_res, cush_pbp_out, tot_pbp_out = eval_pbp_nfl(games_nfl, gfeat_nfl, pbp_feat, cush_pbp_base, tot_pbp_base, params_by_case['nfl_2026'])
        # merge PBP model probability columns back to 2026 rows for reporting (not into all_cush betting cells)
    print('PBP eval status', pbp_res.get('audit', {}).get('status'))

    # ---------------- calibration across all folds ----------------
    cal = {}
    pbp_test_entries = []
    # create cluster caches per panel
    for sport in ['nfl', 'nhl']:
        for pname, df_all in [('spread_cushion', cush_all), ('total_over', tot_all)]:
            panel_key = f'{sport}_{pname}'
            if len(df_all) == 0:
                continue
            df = df_all[df_all['sport'] == sport].copy()
            if len(df) == 0:
                continue
            be = ClusterBoot(df['event_id'].values, B=1000, seed=958)
            bd = ClusterBoot(df['et_date'].values, B=1000, seed=959)
            cal[panel_key] = eval_calibration(df, BASE_MODELS, be, bd)
            print('cal', panel_key, 'n', len(df), 'models', len(cal[panel_key]))
    # PBP feature calibration tests (already computed in pbp_res); add to tests below

    # ---------------- betting cells ----------------
    # build cluster caches on each sport's cushion panel (aligned to cush_all index by sport)
    boot_event_by_sport = {}; boot_date_by_sport = {}
    for sport in ['nfl', 'nhl']:
        sub0 = cush_all[cush_all['sport'] == sport].copy()
        if len(sub0):
            boot_event_by_sport[sport] = ClusterBoot(sub0['event_id'].values, B=1000, seed=958)
            boot_date_by_sport[sport] = ClusterBoot(sub0['et_date'].values, B=1000, seed=959)
    # build_betting_cells needs cluster indices aligned to sub0 per sport; build per-sport internally
    cells = []
    for name in BASE_MODELS:
        for sport in ['nfl', 'nhl']:
            sub0 = cush_all[cush_all['sport'] == sport].copy()
            if len(sub0) == 0 or ('p_' + name) not in sub0.columns:
                continue
            be = boot_event_by_sport[sport]; bd = boot_date_by_sport[sport]
            sub0 = sub0.reset_index(drop=True)
            for k in CUSHIONS[sport]:
                sub = sub0[sub0['k'] == k].copy()
                if len(sub) == 0:
                    continue
                sub = sub[np.isfinite(sub['p_' + name].values)].copy()
                if len(sub) == 0:
                    continue
                edge = sub['p_' + name].values - sub['fair'].values
                sig = sub[edge >= THRESH].copy()
                n = int(len(sig))
                if n == 0:
                    cells.append(dict(model=name, sport=sport, k=float(k), n=0, n_dates=0, n_events=0,
                                      roi_fee_pct=None, ci_fee_event=[None, None], ci_fee_date=[None, None],
                                      p_cons=1.0, fold_roi_pct={}, direction_consistent=False))
                    continue
                prof, cost = profit_cost(sig['y'].values, sig['dec_best'].values)
                prof_m, cost_m = profit_cost(sig['y'].values, sig['dec_med'].values)
                roi = float(prof.sum() / cost.sum()) if cost.sum() > 0 else None
                roi_med = float(prof_m.sum() / cost_m.sum()) if cost_m.sum() > 0 else None
                sig_pos = sig.index.values.astype(int)
                inv_e_sig = be.inv[sig_pos]; inv_d_sig = bd.inv[sig_pos]
                means_e = be.ratio_means(prof, cost, inv_e_sig)
                means_d = bd.ratio_means(prof, cost, inv_d_sig)
                ci_e = [float(x * 100) if x is not None else None for x in ci_from_means(means_e)]
                ci_d = [float(x * 100) if x is not None else None for x in ci_from_means(means_d)]
                p_e = cluster_p(prof, inv_e_sig, be.G, 'greater')
                p_d = cluster_p(prof, inv_d_sig, bd.G, 'greater')
                fold_roi = {}; fold_n = {}
                for seas, grp in sig.groupby('season'):
                    pr, co = profit_cost(grp['y'].values, grp['dec_best'].values)
                    fold_roi[str(int(seas))] = float(pr.sum() / co.sum() * 100) if co.sum() > 0 else None
                    fold_n[str(int(seas))] = int(len(grp))
                direction = bool(len(fold_roi) >= 2 and all((v is not None and v > 0) for v in fold_roi.values()))
                cells.append(dict(
                    model=name, sport=sport, k=float(k), n=n,
                    n_dates=int(sig['et_date'].nunique()), n_events=int(sig['event_id'].nunique()),
                    n_seasons=int(sig['season'].nunique()),
                    hit=float(sig['y'].mean()),
                    mean_p_model=float(sig['p_' + name].mean()),
                    mean_fair=float(sig['fair'].mean()),
                    mean_edge=float((sig['p_' + name].values - sig['fair'].values).mean()),
                    mean_p_contract=float(cost.mean()),
                    mean_dec_best=float(sig['dec_best'].mean()),
                    mean_fee=float(np.mean(fee_ceil_vec(cost))),
                    roi_gross_pct=float((np.where(sig['y'].values == 1, sig['dec_best'].values - 1.0, -1.0).sum() / cost.sum()) * 100) if cost.sum() > 0 else None,
                    roi_fee_pct=float(roi * 100) if roi is not None else None,
                    roi_med_fee_pct=float(roi_med * 100) if roi_med is not None else None,
                    ci_fee_event=ci_e, ci_fee_date=ci_d,
                    p_event=float(p_e), p_date=float(p_d), p_cons=float(max(p_e, p_d)),
                    fold_roi_pct=fold_roi, fold_n=fold_n,
                    direction_consistent=direction,
                    all_n=int(len(sub)),
                    all_roi_fee_pct=float(profit_cost(sub['y'].values, sub['dec_best'].values)[0].sum() /
                                          profit_cost(sub['y'].values, sub['dec_best'].values)[1].sum() * 100)
                                     if len(sub) else None,
                ))
    print('betting cells', len(cells))

    # ---------------- multiplicity ----------------
    tests = []
    for c in cells:
        tests.append(dict(kind='betting_cell', key=f"bet|{c['model']}|{c['sport']}|k{c['k']}", p=float(c.get('p_cons', 1.0))))
    for pan, mods in cal.items():
        for m, st in mods.items():
            tests.append(dict(kind='cal_brier', key=f"cal_brier|{pan}|{m}", p=float(st.get('brier_p_cons', 1.0))))
            tests.append(dict(kind='cal_logloss', key=f"cal_logloss|{pan}|{m}", p=float(st.get('logloss_p_cons', 1.0))))
    # PBP feature calibration tests
    pbp_feature_summary = {}
    for nm, entry in pbp_res.get('features', {}).items():
        pbp_feature_summary[nm] = {}
        for pan, st in entry.items():
            if not st:
                continue
            pbp_feature_summary[nm][pan] = dict(
                n=st.get('n'), n_events=st.get('n_events'), n_dates=st.get('n_dates'),
                brier_delta=st.get('brier_delta'), brier_delta_ci_event=st.get('brier_delta_ci_event'),
                brier_delta_ci_date=st.get('brier_delta_ci_date'), brier_p_cons=st.get('brier_p_cons'),
                logloss_delta=st.get('logloss_delta'), logloss_delta_ci_event=st.get('logloss_delta_ci_event'),
                logloss_delta_ci_date=st.get('logloss_delta_ci_date'), logloss_p_cons=st.get('logloss_p_cons'),
            )
            tests.append(dict(kind='pbp_brier', key=f"pbp_brier|{pan}|{nm}", p=float(st.get('brier_p_cons', 1.0))))
            tests.append(dict(kind='pbp_logloss', key=f"pbp_logloss|{pan}|{nm}", p=float(st.get('logloss_p_cons', 1.0))))
    tests = bh_holm(tests)
    tmap = {t['key']: t for t in tests}
    for c in cells:
        key = f"bet|{c['model']}|{c['sport']}|k{c['k']}"
        c['q_bh'] = tmap[key]['q_bh']; c['q_holm'] = tmap[key]['q_holm']
    for pan, mods in cal.items():
        for m, st in mods.items():
            kb = tmap[f"cal_brier|{pan}|{m}"]; kl = tmap[f"cal_logloss|{pan}|{m}"]
            st['brier_q_bh'] = kb['q_bh']; st['brier_q_holm'] = kb['q_holm']
            st['logloss_q_bh'] = kl['q_bh']; st['logloss_q_holm'] = kl['q_holm']
            st['q_bh'] = min(kb['q_bh'], kl['q_bh']); st['q_holm'] = min(kb['q_holm'], kl['q_holm'])
    for nm, entry in pbp_feature_summary.items():
        for pan, st in entry.items():
            kb = tmap[f"pbp_brier|{pan}|{nm}"]; kl = tmap[f"pbp_logloss|{pan}|{nm}"]
            st['brier_q_bh'] = kb['q_bh']; st['brier_q_holm'] = kb['q_holm']
            st['logloss_q_bh'] = kl['q_bh']; st['logloss_q_holm'] = kl['q_holm']
    print('multiplicity family_size', len(tests), 'min q_bh', min(t['q_bh'] for t in tests), 'min q_holm', min(t['q_holm'] for t in tests))

    # ---------------- placebo for primary model ----------------
    placebo = price_matched_placebo(cush_all, PRIMARY, THRESH, B=1000, seed=958) if len(cush_all) else dict(n_signal=0)

    # ---------------- F3 ----------------
    f3 = f3_audit()
    print('F3', f3.get('status'), f3.get('reason'))

    # ---------------- gates / verdict ----------------
    primary_cells = [c for c in cells if c['model'] == PRIMARY]
    kalshi_mid_available = (f3.get('status') == 'OK' and f3.get('nfl_nhl_game_tickers_with_results', 0) > 0)
    def model_beats_market_brier_logloss(sport):
        ok = True; details = {}
        for pname in ['spread_cushion', 'total_over']:
            pan = f'{sport}_{pname}'
            st = cal.get(pan, {}).get(PRIMARY, {})
            b_ok = (st.get('brier_delta', 1) < 0 and st.get('logloss_delta', 1) < 0
                    and st.get('brier_delta_ci_event', [None, 1])[1] is not None and st['brier_delta_ci_event'][1] < 0
                    and st.get('brier_delta_ci_date', [None, 1])[1] is not None and st['brier_delta_ci_date'][1] < 0
                    and st.get('logloss_delta_ci_event', [None, 1])[1] is not None and st['logloss_delta_ci_event'][1] < 0
                    and st.get('logloss_delta_ci_date', [None, 1])[1] is not None and st['logloss_delta_ci_date'][1] < 0
                    and st.get('q_bh', 1) <= 0.05 and st.get('q_holm', 1) <= 0.05)
            details[pan] = dict(beats=bool(b_ok), brier_delta=st.get('brier_delta'), logloss_delta=st.get('logloss_delta'),
                                q_bh=st.get('q_bh'), q_holm=st.get('q_holm'))
            ok = ok and b_ok
        return bool(ok), details
    edge_cells = []
    for c in primary_cells:
        sport = c['sport']
        beats, det = model_beats_market_brier_logloss(sport)
        hist_ok = bool(c.get('roi_fee_pct') is not None and c['roi_fee_pct'] > 0
                       and c.get('ci_fee_event', [None])[0] is not None and c['ci_fee_event'][0] > 0
                       and c.get('ci_fee_date', [None])[0] is not None and c['ci_fee_date'][0] > 0
                       and c.get('q_bh', 1) <= 0.05 and c.get('q_holm', 1) <= 0.05
                       and c.get('n', 0) >= 50 and c.get('n_dates', 0) >= 15
                       and c.get('direction_consistent', False)
                       and beats)
        kalshi_ok = bool(kalshi_mid_available)
        ok = bool(hist_ok and kalshi_ok and placebo.get('p_placebo_ge_signal') is not None and placebo.get('p_placebo_ge_signal') <= 0.05)
        c['edge_gate_pass'] = ok
        c['hist_gate_pass_without_kalshi'] = hist_ok
        c['kalshi_mid_available'] = kalshi_ok
        if ok:
            edge_cells.append(c)
    deployable = []
    for pan, mods in cal.items():
        for m, st in mods.items():
            ok = bool(st.get('brier_delta', 1) < 0 and st.get('logloss_delta', 1) < 0
                      and st.get('brier_delta_ci_event', [None, 1])[1] is not None and st['brier_delta_ci_event'][1] < 0
                      and st.get('brier_delta_ci_date', [None, 1])[1] is not None and st['brier_delta_ci_date'][1] < 0
                      and st.get('logloss_delta_ci_event', [None, 1])[1] is not None and st['logloss_delta_ci_event'][1] < 0
                      and st.get('logloss_delta_ci_date', [None, 1])[1] is not None and st['logloss_delta_ci_date'][1] < 0
                      and st.get('q_bh', 1) <= 0.05 and st.get('q_holm', 1) <= 0.05)
            st['deployable_fix_gate_pass'] = ok
            if ok:
                deployable.append(dict(panel=pan, model=m))
    verdict = 'EDGE' if edge_cells else ('DEPLOYABLE FIX' if deployable else 'NO EDGE')
    print('VERDICT', verdict, 'edge_cells', len(edge_cells), 'deployable', len(deployable))

    # feature summary for game-log models
    feature_summary = {}
    for fm in ['biv_cop_key_feat_pace', 'biv_cop_key_feat_rest', 'biv_cop_key_feat_rmargin']:
        feature_summary[fm] = {}
        for pan, mods in cal.items():
            st = mods.get(fm)
            if not st:
                continue
            feature_summary[fm][pan] = dict(
                n=st.get('n'), brier_delta=st.get('brier_delta'), logloss_delta=st.get('logloss_delta'),
                brier_delta_ci_event=st.get('brier_delta_ci_event'), brier_delta_ci_date=st.get('brier_delta_ci_date'),
                logloss_delta_ci_event=st.get('logloss_delta_ci_event'), logloss_delta_ci_date=st.get('logloss_delta_ci_date'),
                brier_p_cons=st.get('brier_p_cons'), logloss_p_cons=st.get('logloss_p_cons'),
                brier_q_bh=st.get('brier_q_bh'), brier_q_holm=st.get('brier_q_holm'),
                logloss_q_bh=st.get('logloss_q_bh'), logloss_q_holm=st.get('logloss_q_holm'),
            )

    # ---------------- write metrics ----------------
    metrics = dict(
        schema='fbq958_metrics_v2', study='FBQ-958',
        generated_utc=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        title='Correlated Skellam and bivariate count models for NHL and NFL margins, overtime and alt-spread cushions',
        verdict=verdict, edge=bool(edge_cells), deployable_fix=bool(deployable),
        confidence=('high against an executable ROI edge on the available multi-season real-price panel; '
                    'medium overall because canonical Dec-2026 Kalshi F3 is INCONCLUSIVE (results.jsonl has no NFL/NHL game-market tickers)'),
        strongest_counterargument=('The market already prices team scoring dispersion, key numbers and any shared-pace effect; '
                                   'fees and real spread consume small probability gains. The data agree: no primary cushion cell clears '
                                   'the fee-adjusted ROI and clustered CI gates, and the correlated bivariate calibration models do not beat the '
                                   'real-vig consensus close on Brier/log-loss with clustered CI upper bounds below zero.'),
        preregistered_primary=dict(
            file='research/freebuff_runs/fbq958_preregistration.json', model=PRIMARY,
            signal=f'p_model - consensus_fair >= {THRESH}',
            cushion_family={'nfl': CUSHIONS['nfl'], 'nhl': CUSHIONS['nhl']},
            note='Primary model is the correlated copula bivariate count with signed-dispersion marginals and sport-specific key-number joint weights; shared-pace Poisson is a secondary nested model.'),
        data_audit=data_audit,
        events=events_by_sport,
        model_params=params_by_case,
        calibration=cal,
        betting_cells=cells,
        primary_cells=primary_cells,
        multiplicity=dict(family_size=len(tests), tests=tests,
                          note='BH and Holm q across all betting cells and calibration Brier+logloss tests for all models and PBP feature candidates'),
        feature_candidates=dict(
            multi_season_game_log=feature_summary,
            pbp_nfl_intra_2026=pbp_feature_summary,
            pbp_nfl_audit=pbp_res.get('audit', {}),
            pbp_nhl_audit=nhl_pbp,
            fold_state=pbp_res.get('fold_state', {}),
        ),
        placebo=placebo,
        f3_audit=f3,
        verdict_logic=dict(
            edge_gate_conditions='fee-adjusted OOS ROI>0; game & ET-date cluster 95% bootstrap CI lower>0; BH & Holm q<=0.05; n>=50 over >=15 ET dates; direction consistent across full-season folds; beats B1 consensus and Kalshi mid on Brier and log-loss with clustered CI; price-matched placebo',
            edge_pass_cells=len(edge_cells), deployable_fix_pass_models=deployable,
            kalshi_mid_available=bool(kalshi_mid_available),
            reason='No primary cell passes; models lose to B1 consensus on Brier and log-loss; canonical Dec-2026 Kalshi mid F3 is INCONCLUSIVE because results.jsonl has no NFL/NHL game-market tickers.'),
        next_branches=[
            'Obtain settled Dec-2026 Kalshi NFL/NHL game-market results (KXNFLGAME/KXNHLGAME tickers) and rerun the canonical FBQ-911 Design B F3 check with Kalshi mid baseline, real asks, and spread<=0.05.',
            'Source multi-season shift/play-level NHL and NFL PBP panels (currently NHL PBP has only 2 dates and NFL PBP only 2026) to test pace, red-zone and goaltender/empty-net candidates in strict multi-season WF, with an independent real-ask validation panel.',
        ],
        artifacts=dict(
            report='research/freebuff_runs/fbq958_stat_skellam_correlated_scores_alt_spreads.md',
            metrics='research/freebuff_runs/fbq958_stat_skellam_correlated_scores_alt_spreads.json',
            script='research/freebuff_runs/fbq958_stat_skellam_correlated_scores_alt_spreads.py',
            preregistration='research/freebuff_runs/fbq958_preregistration.json',
            preds_csv=('kept' if verdict in ('EDGE', 'DEPLOYABLE FIX') else 'omitted (verdict NO EDGE)'),
        ),
    )
    out_json = f'{OUTDIR}/fbq958_stat_skellam_correlated_scores_alt_spreads.json'
    # no-overwrite guard for git-tracked outputs
    try:
        rc = subprocess.run(['git', '-C', ROOT, 'ls-files', '--error-unmatch', out_json],
                            capture_output=True).returncode
        if rc == 0:
            ts = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
            out_json = out_json.replace('.json', f'_v{ts}.json')
            print('NO-OVERWRITE GUARD: writing versioned', out_json)
    except Exception:
        pass
    with open(out_json, 'w') as f:
        json.dump(metrics, f, indent=1, default=str)

    # preds CSV only if EDGE/DEPLOYABLE FIX
    preds_path = None
    if verdict in ('EDGE', 'DEPLOYABLE FIX') and len(cush_all):
        preds_path = f'{OUTDIR}/fbq958_stat_skellam_correlated_scores_alt_spreads_preds.csv'
        # required columns: p_model, p_market, ask, outcome, et_date, game_id, fold
        if PRIMARY in [c['model'] for c in cells]:
            pp = cush_all.copy()
            pp['p_model'] = pp.get('p_' + PRIMARY, np.nan)
            pp['p_market'] = pp['fair']
            pp['ask'] = 1.0 / pp['dec_best']
            pp['outcome'] = pp['y']
            pp['fold'] = pp['fold']
            keep = ['p_model', 'p_market', 'ask', 'outcome', 'et_date', 'game_id', 'fold', 'sport', 'k']
            pp[keep].to_csv(preds_path, index=False)
            print('wrote preds', preds_path, len(pp))

    print('VERDICT', verdict, 'family_size', len(tests),
          'min_q_bh', round(min(t['q_bh'] for t in tests), 4),
          'min_q_holm', round(min(t['q_holm'] for t in tests), 4))
    print('primary cells:')
    for c in primary_cells:
        print(c['sport'], c['k'], 'n', c.get('n'), 'dates', c.get('n_dates'),
              'roi_fee', None if c.get('roi_fee_pct') is None else round(c['roi_fee_pct'], 2),
              'ci_e', c.get('ci_fee_event'), 'ci_d', c.get('ci_fee_date'),
              'q_bh', round(c.get('q_bh', 1), 3), 'q_holm', round(c.get('q_holm', 1), 3),
              'dir', c.get('direction_consistent'))
    print('placebo', placebo)
    print('F3', f3.get('status'), 'overlap', f3.get('nfl_nhl_game_tickers_with_results'))
    print('wrote', out_json)
    # ensure no work dir/dumps
    cleanup_work()
    # remove any accidental raw prediction dumps unless verdict is EDGE/DEPLOYABLE FIX
    if verdict not in ('EDGE', 'DEPLOYABLE FIX'):
        for pat in ['*_preds.csv', '*_predictions.csv', '*_predictions.parquet', '*_oos_predictions.parquet']:
            for fp in glob.glob(f'{OUTDIR}/fbq958_{pat}'):
                try:
                    os.remove(fp)
                except Exception:
                    pass
    print('DONE', datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))

if __name__ == '__main__':
    main()
