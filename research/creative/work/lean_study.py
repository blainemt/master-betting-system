#!/usr/bin/env python3
"""Sharper main-line lean study (GB-202 follow-up). Research only, pre-holdout only (< 2026-12-28).
Success metric: main-line side accuracy of a lean vs the Kalshi market favorite's accuracy on the same groups,
paired, cluster-robust by game, with 95% CI. BH correction across all lean tests.
Uses only local historical files (no Odds API credits spent).
Outputs: research/creative/work/lean_groups.parquet, lean_study_results.json, lean_study_summary.txt,
         appends rows to research/creative/multiple_testing_ledger_gb202.csv
"""
import pandas as pd, numpy as np, duckdb, re, unicodedata, json, glob, os
from scipy import stats

W = 'research/creative/work'
LEDGER = 'research/creative/multiple_testing_ledger_gb202.csv'

def norm(s):
    if s is None or (isinstance(s, float) and np.isnan(s)): return ''
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z ]', '', s); s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s); return ' '.join(s.split())

def amer(p):
    p = np.asarray(p, dtype=float)
    return np.where(p > 0, 100 / (p + 100), -p / (-p + 100))

SHARP_W = {'pinnacle': 3.0, 'circasports': 3.0, 'lowvig': 2.0, 'betonlineag': 2.0}

# ---------------- groups (one row per ladder group) ----------------
S = pd.read_parquet(f'{W}/sides.parquet')
S = S[S.slate < '2026-12-28']
Y = S[S.side == 'yes'].drop_duplicates('grp').copy()
Y['is_prop'] = Y.mtype.str.startswith('prop')
Y['km'] = np.where(Y.is_prop, Y.k_main - 0.5, Y.k_main)
Y['over_win'] = np.where(Y.is_prop, Y.actual >= Y.k_main, Y.actual > Y.k_main).astype(float)
Y = Y[Y.actual.notna() & Y.k_main.notna()]
Y['mkt_dir'] = np.sign(Y.main_yes_mid - 0.5)
G = Y[['grp', 'league', 'slate', 'event_id', 'series', 'mtype', 'prot', 'pn', 'player', 'team', 'game_code', 'k_main', 'km',
       'main_yes_mid', 'mkt_dir', 'actual', 'over_win', 'is_prop', 'model_mean', 'b_l10', 'b_sd', 'min_l5', 'min_l10', 'min_sd',
       'start_rate', 'min_last', 'team_games_since', 'pteam', 'gdate']].reset_index(drop=True)
print('groups', len(G), G.groupby(['league', 'mtype']).size().to_dict(), flush=True)

# ---------------- book lines: open and close, no-vig ----------------
def book_table(sport, kind, markets):
    fs = glob.glob(f'data/odds_api_historical/event_odds/sport={sport}/kind={kind}/*.parquet')
    if not fs: return None
    c = duckdb.connect()
    ml = ','.join(f"'{m}'" for m in markets)
    b = c.sql(f"select event_id, commence_time, home_team, away_team, bookmaker, market, outcome, player, point, price from 'data/odds_api_historical/event_odds/sport={sport}/kind={kind}/*.parquet' where market in ({ml})").df()
    b['cd'] = (pd.to_datetime(b.commence_time, utc=True, format='ISO8601') - pd.Timedelta(hours=8)).dt.tz_localize(None).dt.normalize()
    b['imp'] = amer(b.price)
    return b

def prop_consensus(b):
    """per (cd, pn, market): consensus main line, sharp-weighted line, no-vig p(over) at main line."""
    b = b[b.player.notna()].copy()
    b['pn'] = b.player.map(norm)
    piv = b.pivot_table(index=['cd', 'pn', 'market', 'bookmaker', 'point'], columns='outcome', values='imp', aggfunc='last').reset_index()
    if 'Over' not in piv or 'Under' not in piv: return None
    piv = piv.dropna(subset=['Over', 'Under'])
    piv['nv'] = piv.Over / (piv.Over + piv.Under)
    piv['bal'] = (piv.nv - 0.5).abs()
    main = piv.sort_values('bal').groupby(['cd', 'pn', 'market', 'bookmaker']).head(1).copy()
    # implied fair line: shift main point by no-vig skew (approx; props ~ 1 unit per ~0.1 prob not used) -> keep line + nv
    main['w'] = main.bookmaker.map(lambda x: SHARP_W.get(x, 1.0))
    g = main.groupby(['cd', 'pn', 'market'])
    out = g.apply(lambda d: pd.Series(dict(
        line=d.point.median(),
        wline=np.average(d.point, weights=d.w),
        nv=np.average(d.nv, weights=d.w),
        n_books=d.bookmaker.nunique(),
        sharp_line=d[d.bookmaker.isin(['circasports', 'pinnacle'])].point.median()))).reset_index()
    return out

def game_consensus(b, sport):
    """totals and spreads. returns totals per (cd, home, away) and spreads per (cd, team_name)."""
    res = {}
    t = b[b.market == 'alternate_totals']
    if len(t):
        piv = t.pivot_table(index=['cd', 'home_team', 'away_team', 'bookmaker', 'point'], columns='outcome', values='imp', aggfunc='last').reset_index()
        if 'Over' in piv and 'Under' in piv:
            piv = piv.dropna(subset=['Over', 'Under']); piv['nv'] = piv.Over / (piv.Over + piv.Under); piv['bal'] = (piv.nv - 0.5).abs()
            main = piv.sort_values('bal').groupby(['cd', 'home_team', 'away_team', 'bookmaker']).head(1).copy()
            main['w'] = main.bookmaker.map(lambda x: SHARP_W.get(x, 1.0))
            res['total'] = main.groupby(['cd', 'home_team', 'away_team']).apply(lambda d: pd.Series(dict(
                line=d.point.median(), wline=np.average(d.point, weights=d.w), nv=np.average(d.nv, weights=d.w), n_books=d.bookmaker.nunique()))).reset_index()
    s = b[b.market == 'alternate_spreads']
    if len(s):
        # outcome is team name; pair team spread with opponent spread at opposite point
        s = s.copy()
        a = s.rename(columns={'imp': 'imp_t'})
        o = s[['cd', 'home_team', 'away_team', 'bookmaker', 'outcome', 'point', 'imp']].rename(columns={'outcome': 'opp', 'point': 'opoint', 'imp': 'imp_o'})
        m = a.merge(o, on=['cd', 'home_team', 'away_team', 'bookmaker'], how='inner')
        m = m[(m.outcome != m.opp) & (np.isclose(m.point, -m.opoint))]
        m['nv'] = m.imp_t / (m.imp_t + m.imp_o); m['bal'] = (m.nv - 0.5).abs()
        main = m.sort_values('bal').groupby(['cd', 'home_team', 'away_team', 'bookmaker', 'outcome']).head(1).copy()
        main['w'] = main.bookmaker.map(lambda x: SHARP_W.get(x, 1.0))
        # team margin line = -point (team favored by 5.5 has point -5.5; YES on Kalshi = wins by more than strike)
        main['mline'] = -main.point
        res['spread'] = main.groupby(['cd', 'outcome']).apply(lambda d: pd.Series(dict(
            line=d.mline.median(), wline=np.average(d.mline, weights=d.w), nv=np.average(d.nv, weights=d.w), n_books=d.bookmaker.nunique()))).reset_index().rename(columns={'outcome': 'team_name'})
    return res

BOOKMKT = {('nba', 'prop_pts'): 'player_points', ('nba', 'prop_reb'): 'player_rebounds', ('nba', 'prop_ast'): 'player_assists', ('nba', 'prop_3pt'): 'player_threes',
           ('nfl', 'prop_passyds'): 'player_pass_yds', ('nfl', 'prop_recyds'): 'player_reception_yds', ('nfl', 'prop_rec'): 'player_receptions', ('nfl', 'prop_rshyds'): 'player_rush_yds',
           ('nhl', 'prop_pts'): 'player_points', ('nhl', 'prop_goal'): 'player_goals'}
props = {}
games = {}
for sport in ['nba', 'nfl', 'nhl']:
    for kind in ['open', 'close']:
        b = book_table(sport, kind, ['alternate_totals', 'alternate_spreads'] + [v for (lg, _), v in BOOKMKT.items() if lg == sport])
        if b is None: continue
        pc = prop_consensus(b)
        props[(sport, kind)] = pc
        games[(sport, kind)] = game_consensus(b, sport)
        print(sport, kind, 'prop rows', 0 if pc is None else len(pc), {k: len(v) for k, v in games[(sport, kind)].items()}, flush=True)

G['gdate'] = pd.to_datetime(G.gdate)
for kind in ['open', 'close']:
    for col in ['line', 'wline', 'nv', 'sharp_line']:
        G[f'bk_{kind}_{col}'] = np.nan
    for (lg, mt), mk in BOOKMKT.items():
        pc = props.get((lg, kind))
        if pc is None: continue
        pc = pc[pc.market == mk].set_index(['cd', 'pn'])
        idx = G.index[(G.league == lg) & (G.mtype == mt)]
        for i in idx:
            key = (G.at[i, 'gdate'], G.at[i, 'pn'])
            if key in pc.index:
                r = pc.loc[key]
                if isinstance(r, pd.DataFrame): r = r.iloc[0]
                for col in ['line', 'wline', 'nv', 'sharp_line']:
                    G.at[i, f'bk_{kind}_{col}'] = r[col]

# game lines: map Kalshi game_code teams to book team names via schedule
sched = {}
nbas = pd.read_parquet(f'{W}/nba_sched.parquet'); nhls = pd.read_parquet(f'{W}/nhl_sched.parquet')
team_names = {}
for sport in ['nba', 'nfl', 'nhl']:
    for kind in ['open', 'close']:
        b = book_table(sport, kind, ['alternate_totals'])
        if b is not None:
            for h, a in zip(b.home_team, b.away_team):
                team_names.setdefault(sport, set()).update([h, a])
ALIAS = {'NY': 'NYK', 'GS': 'GSW', 'SA': 'SAS', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS', 'TB': 'TBL', 'NJ': 'NJD', 'LA': 'LAK', 'SJ': 'SJS'}
def code_match(code, names, sport):
    """given kalshi team code, find book team name. Use nickname heuristics: last word / abbreviation map built from schedule not available.
    Fallback: manual maps."""
    return None

NBA_NAME = {'Atlanta Hawks': 'ATL', 'Boston Celtics': 'BOS', 'Brooklyn Nets': 'BKN', 'Charlotte Hornets': 'CHA', 'Chicago Bulls': 'CHI', 'Cleveland Cavaliers': 'CLE',
            'Dallas Mavericks': 'DAL', 'Denver Nuggets': 'DEN', 'Detroit Pistons': 'DET', 'Golden State Warriors': 'GSW', 'Houston Rockets': 'HOU', 'Indiana Pacers': 'IND',
            'Los Angeles Clippers': 'LAC', 'LA Clippers': 'LAC', 'Los Angeles Lakers': 'LAL', 'Memphis Grizzlies': 'MEM', 'Miami Heat': 'MIA', 'Milwaukee Bucks': 'MIL',
            'Minnesota Timberwolves': 'MIN', 'New Orleans Pelicans': 'NOP', 'New York Knicks': 'NYK', 'Oklahoma City Thunder': 'OKC', 'Orlando Magic': 'ORL',
            'Philadelphia 76ers': 'PHI', 'Phoenix Suns': 'PHX', 'Portland Trail Blazers': 'POR', 'Sacramento Kings': 'SAC', 'San Antonio Spurs': 'SAS', 'Toronto Raptors': 'TOR',
            'Utah Jazz': 'UTA', 'Washington Wizards': 'WAS'}
NFL_NAME = {'Arizona Cardinals': 'ARI', 'Atlanta Falcons': 'ATL', 'Baltimore Ravens': 'BAL', 'Buffalo Bills': 'BUF', 'Carolina Panthers': 'CAR', 'Chicago Bears': 'CHI',
            'Cincinnati Bengals': 'CIN', 'Cleveland Browns': 'CLE', 'Dallas Cowboys': 'DAL', 'Denver Broncos': 'DEN', 'Detroit Lions': 'DET', 'Green Bay Packers': 'GB',
            'Houston Texans': 'HOU', 'Indianapolis Colts': 'IND', 'Jacksonville Jaguars': 'JAX', 'Kansas City Chiefs': 'KC', 'Las Vegas Raiders': 'LV', 'Los Angeles Chargers': 'LAC',
            'Los Angeles Rams': 'LA', 'Miami Dolphins': 'MIA', 'Minnesota Vikings': 'MIN', 'New England Patriots': 'NE', 'New Orleans Saints': 'NO', 'New York Giants': 'NYG',
            'New York Jets': 'NYJ', 'Philadelphia Eagles': 'PHI', 'Pittsburgh Steelers': 'PIT', 'San Francisco 49ers': 'SF', 'Seattle Seahawks': 'SEA', 'Tampa Bay Buccaneers': 'TB',
            'Tennessee Titans': 'TEN', 'Washington Commanders': 'WAS'}
NHL_NAME = {'Anaheim Ducks': 'ANA', 'Boston Bruins': 'BOS', 'Buffalo Sabres': 'BUF', 'Calgary Flames': 'CGY', 'Carolina Hurricanes': 'CAR', 'Chicago Blackhawks': 'CHI',
            'Colorado Avalanche': 'COL', 'Columbus Blue Jackets': 'CBJ', 'Dallas Stars': 'DAL', 'Detroit Red Wings': 'DET', 'Edmonton Oilers': 'EDM', 'Florida Panthers': 'FLA',
            'Los Angeles Kings': 'LAK', 'Minnesota Wild': 'MIN', 'Montreal Canadiens': 'MTL', 'Montréal Canadiens': 'MTL', 'Nashville Predators': 'NSH', 'New Jersey Devils': 'NJD',
            'New York Islanders': 'NYI', 'New York Rangers': 'NYR', 'Ottawa Senators': 'OTT', 'Philadelphia Flyers': 'PHI', 'Pittsburgh Penguins': 'PIT', 'San Jose Sharks': 'SJS',
            'Seattle Kraken': 'SEA', 'St. Louis Blues': 'STL', 'St Louis Blues': 'STL', 'Tampa Bay Lightning': 'TBL', 'Toronto Maple Leafs': 'TOR', 'Utah Mammoth': 'UTA',
            'Utah Hockey Club': 'UTA', 'Vancouver Canucks': 'VAN', 'Vegas Golden Knights': 'VGK', 'Washington Capitals': 'WSH', 'Winnipeg Jets': 'WPG'}
NAME2CODE = {'nba': NBA_NAME, 'nfl': NFL_NAME, 'nhl': NHL_NAME}

for kind in ['open', 'close']:
    G[f'bk_{kind}_gline'] = np.nan; G[f'bk_{kind}_gwline'] = np.nan
    for sport in ['nba', 'nfl', 'nhl']:
        gc = games.get((sport, kind))
        if not gc: continue
        mp = NAME2CODE[sport]
        if 'total' in gc:
            t = gc['total'].copy(); t['hc'] = t.home_team.map(mp); t['ac'] = t.away_team.map(mp)
            t = t.dropna(subset=['hc', 'ac'])
            lut = {(r.cd, r.hc + r.ac): r for r in t.itertuples()}
            lut2 = {(r.cd, r.ac + r.hc): r for r in t.itertuples()}
            for i in G.index[(G.league == sport) & (G.mtype == 'total')]:
                key = (G.at[i, 'gdate'], G.at[i, 'game_code'][7:])
                r = lut.get(key) or lut2.get(key)
                if r is not None:
                    G.at[i, f'bk_{kind}_gline'] = r.line; G.at[i, f'bk_{kind}_gwline'] = r.wline
        if 'spread' in gc:
            s = gc['spread'].copy(); s['tc'] = s.team_name.map(mp); s = s.dropna(subset=['tc'])
            lut = {(r.cd, r.tc): r for r in s.itertuples()}
            for i in G.index[(G.league == sport) & (G.mtype == 'spread')]:
                tc = ALIAS.get(G.at[i, 'team'], G.at[i, 'team'])
                r = lut.get((G.at[i, 'gdate'], tc))
                if r is not None:
                    G.at[i, f'bk_{kind}_gline'] = r.line; G.at[i, f'bk_{kind}_gwline'] = r.wline
G['bk_close_line_any'] = G.bk_close_line.fillna(G.bk_close_gline)
G['bk_open_line_any'] = G.bk_open_line.fillna(G.bk_open_gline)
G['bk_close_wline_any'] = G.bk_close_wline.fillna(G.bk_close_gwline)
print('book coverage', G.groupby(['league', 'mtype'])[['bk_close_line_any', 'bk_open_line_any', 'model_mean']].apply(lambda d: d.notna().mean().round(2)).to_string(), flush=True)

# ---------------- Kalshi line movement: main line early vs late ----------------
L = pd.read_parquet(f'{W}/ladder_snapshots.parquet', columns=['league', 'event_id', 'start_utc', 'series', 'ticker', 'player', 'yes_bid', 'yes_ask', 'floor_strike', 'threshold', 'fetched_at'])
L['start'] = pd.to_datetime(L.start_utc, utc=True, format='ISO8601')
L['fetch'] = pd.to_datetime(L.fetched_at, utc=True, format='ISO8601')
L['slate'] = (L.start - pd.Timedelta(hours=8)).dt.strftime('%Y-%m-%d')
L = L[(L.slate < '2026-12-28') & (L.fetch <= L.start - pd.Timedelta(minutes=5))].copy()
parts = L.ticker.str.split('-')
L['game_code'] = parts.str[1]; L['subj'] = parts.str[2]
L['pn'] = L.player.map(norm)
STAT = {'PTS': 'pts', 'REB': 'reb', 'AST': 'ast', '3PT': '3pt', 'PRA': 'pra', 'GOAL': 'goal', 'PASSYDS': 'passyds', 'RECYDS': 'recyds', 'RSHYDS': 'rshyds', 'REC': 'rec'}
def mtype(series):
    s = series.replace('PROT', '')
    for k in ['TEAMTOTAL', 'SPREAD', 'TOTAL', 'GAME']:
        if s.endswith(k): return k.lower()
    for k, v in STAT.items():
        if s.endswith(k): return 'prop_' + v
    return s
L['mtype'] = L.series.map(mtype)
L['team'] = np.where(L.mtype.isin(['spread', 'teamtotal']), L.subj.str.extract(r'^([A-Z]+)')[0], '')
L['k'] = np.where(L.mtype.str.startswith('prop'), pd.to_numeric(parts.str[-1], errors='coerce'), L.floor_strike)
L['yes_mid'] = (L.yes_bid + L.yes_ask) / 2
L['grp'] = np.where(L.mtype.str.startswith('prop'), L.series + '|' + L.event_id.astype(str) + '|' + L.pn,
            np.where(L.mtype.isin(['spread', 'teamtotal']), L.series + '|' + L.event_id.astype(str) + '|' + L.team, L.series + '|' + L.event_id.astype(str)))
# grp in sides uses event_id; check
print('grp sample', G.grp.iloc[0], L.grp.iloc[0], flush=True)
L['lead_h'] = (L.start - L.fetch).dt.total_seconds() / 3600
def main_at(df):
    d = df.copy(); d['d50'] = (d.yes_mid - 0.5).abs()
    m = d.sort_values('d50').groupby(['grp', 'fetch']).head(1)
    return m[['grp', 'fetch', 'lead_h', 'k', 'yes_mid']]
M = main_at(L)
M = M.sort_values('fetch')
late = M.groupby('grp').tail(1).rename(columns={'k': 'k_late', 'yes_mid': 'mid_late'})
early_pool = M[M.lead_h >= 3]
early = early_pool.groupby('grp').head(1).rename(columns={'k': 'k_early', 'yes_mid': 'mid_early', 'lead_h': 'lead_early'})
mv = late[['grp', 'k_late', 'mid_late']].merge(early[['grp', 'k_early', 'mid_early', 'lead_early']], on='grp', how='left')
G = G.merge(mv, on='grp', how='left')
# movement in "over" direction: main rung moved up => over; or same rung and yes mid rose
G['kalshi_move'] = np.where(G.k_early.isna(), np.nan, (G.k_late - G.k_early) + np.where(G.k_late == G.k_early, G.mid_late - G.mid_early, 0))
print('kalshi move coverage', G.kalshi_move.notna().mean().round(3), flush=True)

# ---------------- leans (positive = over) ----------------
km = G.km
G['L_mkt'] = G.main_yes_mid - 0.5
G['L_model'] = G.model_mean - km
G['L_base'] = G.b_l10 - km
G['L_book'] = G.bk_close_line_any - km
G['L_book_sharpw'] = G.bk_close_wline_any - km
G['L_book_nv'] = np.where(G.bk_close_line.notna(), (G.bk_close_line - km) + 0.0, np.nan)
G['L_book_move'] = G.bk_close_line_any - G.bk_open_line_any   # closing-line drift toward over
G['L_kalshi_move'] = G.kalshi_move
# minutes/role: minutes trending down -> under
G['L_role'] = np.where(G.is_prop & G.min_last.notna(), (G.min_last - G.min_l10) , np.nan)
G['L_role_ret'] = np.where(G.is_prop & G.team_games_since.notna(), -G.team_games_since.clip(upper=3), np.nan)

def z(s):
    s = pd.Series(s, index=G.index, dtype=float)
    sd = s.groupby([G.league, G.mtype]).transform('std')
    return s / sd.replace(0, np.nan)
# combos: market favorite sign as anchor plus deviations (market already prices everything; a sharper lean must add info)
for c in ['L_model', 'L_base', 'L_book', 'L_book_sharpw', 'L_book_move', 'L_kalshi_move', 'L_role']:
    G[c + '_z'] = z(G[c])
G['L_mkt_z'] = z(G.L_mkt)
G['C_mkt_book'] = G.L_mkt_z + 0.5 * G.L_book_z.fillna(0)
G['C_mkt_model'] = G.L_mkt_z + 0.5 * G.L_model_z.fillna(0)
G['C_mkt_bookmove'] = G.L_mkt_z + 0.5 * G.L_book_move_z.fillna(0)
G['C_mkt_kalshimove'] = G.L_mkt_z + 0.5 * G.L_kalshi_move_z.fillna(0)
G['C_mkt_role'] = G.L_mkt_z + 0.25 * G.L_role_z.fillna(0)
G['C_all'] = G.L_mkt_z + 0.5 * G.L_book_z.fillna(0) + 0.25 * G.L_model_z.fillna(0) + 0.25 * G.L_book_move_z.fillna(0) + 0.25 * G.L_kalshi_move_z.fillna(0) + 0.1 * G.L_role_z.fillna(0)
# book lean plus drift
G['C_book_drift'] = G.L_book_z.fillna(0) + 0.5 * G.L_book_move_z.fillna(0)
G.loc[G.L_book.isna(), 'C_book_drift'] = np.nan

# walk-forward logistic per sport: train on earlier slates, predict later slates
from sklearn.linear_model import LogisticRegression
G['WF_logit'] = np.nan
FE = ['L_mkt_z', 'L_model_z', 'L_base_z', 'L_book_z', 'L_book_sharpw_z', 'L_book_move_z', 'L_kalshi_move_z', 'L_role_z']
for lg in G.league.unique():
    d = G[G.league == lg]
    slates = sorted(d.slate.unique())
    for j in range(1, len(slates)):
        tr = d[d.slate.isin(slates[:j])]; te = d[d.slate == slates[j]]
        if len(tr) < 50: continue
        Xtr = tr[FE].fillna(0).values; ytr = tr.over_win.values
        if len(np.unique(ytr)) < 2: continue
        mdl = LogisticRegression(C=0.5, max_iter=1000).fit(Xtr, ytr)
        G.loc[te.index, 'WF_logit'] = mdl.predict_proba(te[FE].fillna(0).values)[:, 1] - 0.5

LEANS = ['L_model', 'L_base', 'L_book', 'L_book_sharpw', 'L_book_move', 'L_kalshi_move', 'L_role', 'C_mkt_book', 'C_mkt_model', 'C_mkt_bookmove',
         'C_mkt_kalshimove', 'C_mkt_role', 'C_all', 'C_book_drift', 'WF_logit']

def paired(d, lean):
    """lean accuracy vs market favorite accuracy on groups where lean is defined and nonzero and market favorite defined."""
    x = d[d[lean].notna() & (d[lean] != 0) & (d.mkt_dir != 0) & d.over_win.notna()].copy()
    if len(x) < 10: return None
    out = np.where(x.over_win == 1, 1, -1)
    la = (np.sign(x[lean]) == out).astype(float)
    ma = (x.mkt_dir == out).astype(float)
    diff = la - ma
    n = len(x)
    gsum = diff.groupby(x.event_id).sum(); gcnt = diff.groupby(x.event_id).count()
    Gc = len(gsum)
    # cluster-robust SE of mean
    infl = gsum - diff.mean() * gcnt
    se = np.sqrt((infl ** 2).sum() * Gc / (Gc - 1)) / n if Gc > 1 else np.nan
    dd = diff.mean()
    p = 2 * (1 - stats.norm.cdf(abs(dd / se))) if se and se > 0 else np.nan
    return dict(n=n, clusters=Gc, lean_acc=la.mean(), mkt_acc=ma.mean(), diff=dd, se=se, lo=dd - 1.96 * se, hi=dd + 1.96 * se, p=p,
                disagree=int((np.sign(x[lean]) != x.mkt_dir).sum()))

rows = []
scopes = []
for lg in ['nba', 'nfl', 'nhl']:
    d = G[G.league == lg]
    scopes.append((lg, 'ALL', d))
    for mt, dd in d.groupby('mtype'):
        scopes.append((lg, mt, dd))
    scopes.append((lg, 'ALL_prop', d[d.is_prop]))
    scopes.append((lg, 'ALL_gameline', d[~d.is_prop]))
for lg, mt, d in scopes:
    for lean in LEANS:
        r = paired(d, lean)
        if r is None: continue
        rows.append(dict(league=lg, market=mt, lean=lean, **r))
R = pd.DataFrame(rows)
m = R.p.notna()
pv = R.loc[m, 'p'].values
order = np.argsort(pv); ranks = np.arange(1, len(pv) + 1)
q = np.empty(len(pv)); q[order] = np.minimum.accumulate((pv[order] * len(pv) / ranks)[::-1])[::-1]
R.loc[m, 'bh_q'] = np.minimum(q, 1)
R['bonferroni_p'] = np.minimum(R.p * m.sum(), 1)
R.to_json(f'{W}/lean_study_results.json', orient='records', indent=1)
G.to_parquet(f'{W}/lean_groups.parquet')

with open(f'{W}/lean_study_summary.txt', 'w') as f:
    f.write(f'lean tests: {len(R)} with p: {int(m.sum())}\n')
    f.write('=== sorted by p (diff = lean acc - market favorite acc) ===\n')
    for r in R.sort_values('p').head(40).itertuples():
        f.write(f'{r.league} {r.market} {r.lean}: n={r.n} clusters={r.clusters} lean_acc={r.lean_acc:.3f} mkt_acc={r.mkt_acc:.3f} diff={r.diff:+.3f} [{r.lo:+.3f},{r.hi:+.3f}] p={r.p:.4f} q={r.bh_q:.3f} disagree={r.disagree}\n')
    f.write('=== all rows ===\n')
    for r in R.sort_values(['league', 'market', 'lean']).itertuples():
        f.write(f'{r.league} {r.market} {r.lean}: n={r.n} lean_acc={r.lean_acc:.3f} mkt_acc={r.mkt_acc:.3f} diff={r.diff:+.3f} [{r.lo:+.3f},{r.hi:+.3f}] p={r.p:.3f} q={r.bh_q:.3f}\n')
    f.write('=== clears: diff>0 and lo>0 and bh_q<0.10 ===\n')
    c = R[(R['diff'] > 0) & (R.lo > 0) & (R.bh_q < 0.10)]
    f.write(c.to_string() + '\n')

# ledger append
led = pd.read_csv(LEDGER)
new = []
for i, r in R.iterrows():
    new.append(dict(id=f'LEAN-{r.league}-{r.market}-{r.lean}', family='lean_accuracy', sport=r.league, market=r.market,
                    hypothesis=f'main-line side accuracy of {r.lean} beats Kalshi market favorite', note=f'n={r.n} lean_acc={r.lean_acc:.3f} mkt_acc={r.mkt_acc:.3f}',
                    cmp_diff=r['diff'], cmp_se=r.se, cmp_lo=r.lo, cmp_hi=r.hi, cmp_p=r.p, cmp_clusters=r.clusters, bh_q=r.bh_q, bonferroni_p=r.bonferroni_p))
led = led[~led.id.astype(str).str.startswith('LEAN-')]
led = pd.concat([led, pd.DataFrame(new)], ignore_index=True)
led.to_csv(LEDGER, index=False)
print('done', len(R), 'lean tests; clears', int(((R['diff'] > 0) & (R.lo > 0) & (R.bh_q < 0.10)).sum()), flush=True)
