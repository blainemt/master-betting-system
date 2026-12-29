#!/usr/bin/env python3
"""Join free closing-line sources to MLB gamePk and write one consensus table + coverage report.
Sources: SBR archive xlsx 2018-2021 (data/ref/sbr), SBR-derived GitHub dataset 2022-2026 (vartabje, has game_pk;
books bet365/DK/FD), ESPN core odds 2018-2026 (data/lines/espn_<y>.parquet; per provider).
Out: data/lines/sbr_2018_2021.parquet, data/lines/closing_lines.parquet (one row per game_pk x source), data/lines/COVERAGE.md"""
import os, glob, numpy as np, pandas as pd
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); D = os.path.join(ROOT, 'data')
AB = {'ARI': 'Arizona Diamondbacks', 'ATL': 'Atlanta Braves', 'BAL': 'Baltimore Orioles', 'BOS': 'Boston Red Sox', 'CIN': 'Cincinnati Reds', 'CLE': 'Cleveland', 'COL': 'Colorado Rockies', 'CUB': 'Chicago Cubs', 'CWS': 'Chicago White Sox', 'DET': 'Detroit Tigers', 'HOU': 'Houston Astros', 'KAN': 'Kansas City Royals', 'LAA': 'Los Angeles Angels', 'LAD': 'Los Angeles Dodgers', 'MIA': 'Miami Marlins', 'MIL': 'Milwaukee Brewers', 'MIN': 'Minnesota Twins', 'NYM': 'New York Mets', 'NYY': 'New York Yankees', 'OAK': 'Oakland Athletics', 'PHI': 'Philadelphia Phillies', 'PIT': 'Pittsburgh Pirates', 'SDG': 'San Diego Padres', 'SEA': 'Seattle Mariners', 'SFO': 'San Francisco Giants', 'STL': 'St. Louis Cardinals', 'TAM': 'Tampa Bay Rays', 'TEX': 'Texas Rangers', 'TOR': 'Toronto Blue Jays', 'WAS': 'Washington Nationals'}
def tn(n): return 'Cleveland' if n.startswith('Cleveland') else n
def num(x):
    try: return float(x)
    except (TypeError, ValueError): return np.nan if str(x).strip().upper() not in ('PK', 'EVEN') else (100.0 if str(x).strip().upper() == 'EVEN' else 0.0)
games = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f'{D}/games/*.parquet'))])
games['home_t'] = games.home.map(tn); games['away_t'] = games.away.map(tn)

def sbr(y):
    x = pd.read_excel(f'{D}/ref/sbr/mlb-odds-{y}.xlsx')
    x.columns = [str(c).replace(' ', '') for c in x.columns]
    c = list(x.columns); rl_px, oou_px, cou_px = c[c.index('RunLine') + 1], c[c.index('OpenOU') + 1], c[c.index('CloseOU') + 1]
    x = x[x.VH.isin(['V', 'H'])].reset_index(drop=True)
    v, h = x.iloc[0::2].reset_index(drop=True), x.iloc[1::2].reset_index(drop=True)
    ok = (v.VH == 'V') & (h.VH == 'H')
    v, h = v[ok], h[ok]
    md = v.Date.astype(int)
    yr = np.where(md // 100 >= 3, y, y + 1) if False else y
    date = pd.to_datetime([f'{y}-{m // 100:02d}-{m % 100:02d}' for m in md])
    o = pd.DataFrame(dict(date=date.strftime('%Y-%m-%d'), away_t=v.Team.map(AB).values, home_t=h.Team.map(AB).values, away_score=v.Final.values, home_score=h.Final.values,
        away_sp_sbr=v.Pitcher.values, home_sp_sbr=h.Pitcher.values,
        ml_away_open=v.Open.map(num).values, ml_home_open=h.Open.map(num).values, ml_away_close=v.Close.map(num).values, ml_home_close=h.Close.map(num).values,
        rl_away_pt=v.RunLine.map(num).values, rl_away_px=v[rl_px].map(num).values, rl_home_pt=h.RunLine.map(num).values, rl_home_px=h[rl_px].map(num).values,
        total_open=v.OpenOU.map(num).values, total_close=v.CloseOU.map(num).values,
        over_close=v[cou_px].map(num).values, under_close=h[cou_px].map(num).values))
    o['season'] = y
    # join: date + teams + final score (handles doubleheaders)
    g = games[games.season == y][['game_pk', 'official_date', 'home_t', 'away_t', 'home_score', 'away_score']]
    m = o.merge(g, left_on=['date', 'home_t', 'away_t', 'home_score', 'away_score'], right_on=['official_date', 'home_t', 'away_t', 'home_score', 'away_score'], how='left')
    # fallback: date + teams when unique
    miss = m.game_pk.isna()
    if miss.any():
        g1 = g.groupby(['official_date', 'home_t', 'away_t']).filter(lambda s: len(s) == 1)
        f = o[miss.values].merge(g1, left_on=['date', 'home_t', 'away_t'], right_on=['official_date', 'home_t', 'away_t'], how='left', suffixes=('', '_g'))
        m.loc[miss, 'game_pk'] = f.game_pk.values
    m = m.drop_duplicates('game_pk', keep='first')
    return m.drop(columns=['official_date'])

S = pd.concat([sbr(y) for y in range(2018, 2022)])
S.to_parquet(f'{D}/lines/sbr_2018_2021.parquet', compression='zstd', index=False)
rows = []
for _, r in S.dropna(subset=['game_pk']).iterrows():
    rows.append(dict(game_pk=int(r.game_pk), season=r.season, source='sbr_archive', book='sbr_consensus', ml_away=r.ml_away_close, ml_home=r.ml_home_close, ml_away_open=r.ml_away_open, ml_home_open=r.ml_home_open,
                     rl_home_pt=r.rl_home_pt, rl_away_px=r.rl_away_px, rl_home_px=r.rl_home_px, total=r.total_close, over_px=r.over_close, under_px=r.under_close, total_open=r.total_open))
G = pd.read_parquet(f'{D}/lines/sbr_gh_2022_2026.parquet')
for bk in ('b365', 'dk', 'fd'):
    t = G[['game_pk', 'season']].copy(); t['source'] = 'sbr_github'; t['book'] = bk
    t['ml_away'] = G[f'{bk}_ml_away_close']; t['ml_home'] = G[f'{bk}_ml_home_close']; t['ml_away_open'] = G[f'{bk}_ml_away_open']; t['ml_home_open'] = G[f'{bk}_ml_home_open']
    t['rl_home_pt'] = G[f'{bk}_rl_home_spread_close']; t['rl_away_px'] = G[f'{bk}_rl_away_close']; t['rl_home_px'] = G[f'{bk}_rl_home_close']
    t['total'] = G[f'{bk}_total_close']; t['over_px'] = G[f'{bk}_total_over_close']; t['under_px'] = G[f'{bk}_total_under_close']; t['total_open'] = G[f'{bk}_total_open']
    rows.append(t)
R = [pd.DataFrame(rows[:len(S.dropna(subset=['game_pk']))])] + [r for r in rows if isinstance(r, pd.DataFrame)]
for f in sorted(glob.glob(f'{D}/lines/espn_*.parquet')):
    E = pd.read_parquet(f).dropna(subset=['game_pk'])
    E = E[~E.provider.str.contains('live', case=False)]
    t = E[['game_pk', 'season']].copy(); t['source'] = 'espn'; t['book'] = E.provider.values
    pick = lambda a, b: E[a].where(E[a].notna(), E[b]) if a in E else E[b]
    t['ml_away'] = pick('away_ml_close', 'away_ml').values; t['ml_home'] = pick('home_ml_close', 'home_ml').values
    t['ml_away_open'] = E.get('away_ml_open'); t['ml_home_open'] = E.get('home_ml_open')
    t['rl_home_pt'] = pick('home_rl_pt_close', 'home_rl_pt_current').values
    t['rl_away_px'] = pick('away_rl_px_close', 'away_rl_px_current').values; t['rl_home_px'] = pick('home_rl_px_close', 'home_rl_px_current').values
    t['total'] = pick('total_close', 'total').values; t['over_px'] = pick('over_close', 'over_odds').values; t['under_px'] = pick('under_close', 'under_odds').values
    t['total_open'] = E.get('total_open')
    rows.append(t); R.append(t)
L = pd.concat(R, ignore_index=True)
L['game_pk'] = L.game_pk.astype(int)
for c in ['ml_away', 'ml_home', 'rl_home_pt', 'rl_away_px', 'rl_home_px', 'total', 'over_px', 'under_px']: L[c] = pd.to_numeric(L[c], errors='coerce')
L.loc[(L.total < 4) | (L.total > 20), 'total'] = np.nan          # drop non-full-game totals (e.g. ESPN 'Caesars Sportsbook' 2.5 rows)
L.loc[L.ml_away.abs() < 100, 'ml_away'] = np.nan; L.loc[L.ml_home.abs() < 100, 'ml_home'] = np.nan
L.to_parquet(f'{D}/lines/closing_lines.parquet', compression='zstd', index=False)
# coverage
gs = games[games.game_type == 'R'].groupby('season').game_pk.apply(set)
md = ['# Closing-line coverage (regular season games with a closing value, joined to gamePk)', '', '| Season | Reg games | Source | ML close | Total close | Run line close | Books |', '|---|---:|---|---:|---:|---:|---|']
for y in sorted(gs.index):
    for src in ['sbr_archive', 'sbr_github', 'espn']:
        x = L[(L.season == y) & (L.source == src) & L.game_pk.isin(gs[y])]
        if x.empty: continue
        f = lambda c: x.dropna(subset=[c]).game_pk.nunique() / len(gs[y])
        md.append(f'| {y} | {len(gs[y])} | {src} | {f("ml_home"):.1%} | {f("total"):.1%} | {f("rl_home_px"):.1%} | {", ".join(x.book.value_counts().index[:6])} |')
    a = L[(L.season == y) & L.game_pk.isin(gs[y])]
    md.append(f'| {y} | {len(gs[y])} | **any** | **{a.dropna(subset=["ml_home"]).game_pk.nunique()/len(gs[y]):.1%}** | **{a.dropna(subset=["total"]).game_pk.nunique()/len(gs[y]):.1%}** | **{a.dropna(subset=["rl_home_px"]).game_pk.nunique()/len(gs[y]):.1%}** | |')
open(f'{D}/lines/COVERAGE.md', 'w').write('\n'.join(md) + '\n')
print('\n'.join(md))
