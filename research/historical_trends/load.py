"""Build unified per-sport game tables (data/games_<sport>.parquet) from nflverse, SBR archives, ESPN backfill, data/cbb.
Columns: sport, season (start year), date, home, away, hs, as_, neutral, spread (home line; negative = home favored), spread_open,
total, total_open, over_odds, under_odds, hml, aml, hml_open, aml_open, post (postseason flag), src, plus NFL extras."""
import os, re, glob, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); SBR = os.path.join(H, 'raw', 'sbr'); OUT = os.path.join(H, 'data')
def num(x):
    if x is None: return np.nan
    s = str(x).strip().lower()
    if s in ('pk', "pk'", 'p', '0', 'ev'): return 0.0
    try: return float(s)
    except Exception: return np.nan
def mlnum(x):
    s = str(x).strip().lower()
    if s in ('ev', 'even'): return 100.0
    try:
        v = float(s); return v if abs(v) >= 100 else np.nan
    except Exception: return np.nan
def sbr_season(fn):
    m = re.search(r'(20\d\d)', fn); y = int(m.group(1))
    if re.search(r'nhl-odds-2021$', fn): return 2020
    if 'mlb' in fn: return y
    return y
def sbr_date(mmdd, season, sport):
    mmdd = int(float(mmdd)); m, d = divmod(mmdd, 100)
    yr = season if (sport == 'mlb' or m >= 7) else season + 1
    if sport == 'nhl' and season == 2020: yr = 2021
    try: return pd.Timestamp(yr, m, d)
    except Exception: return pd.NaT
def read_sbr(fn):
    if fn.endswith('.xlsx'): t = pd.read_excel(fn, header=None)
    else: t = pd.read_html(fn)[0]
    hdr = [str(x) for x in t.iloc[0].tolist()]; t = t.iloc[1:].reset_index(drop=True)
    return hdr, t
def parse_sbr(sport, fn):
    season = sbr_season(os.path.basename(fn)); hdr, t = read_sbr(fn); rows = []
    t = t[t[0].astype(str).str.match(r'^\d+(\.0)?$')].reset_index(drop=True)
    for i in range(0, len(t) - 1, 2):
        v, h = t.iloc[i], t.iloc[i + 1]
        if str(v[2]) not in ('V', 'N') or str(h[2]) not in ('H', 'N'): continue
        date = sbr_date(v[0], season, sport); neutral = int(str(v[2]) == 'N')
        r = dict(sport=sport, season=season, date=date, away=str(v[3]).strip(), home=str(h[3]).strip(), neutral=neutral, src='sbr')
        if sport in ('nba', 'nfl', 'cfb', 'cbb'):
            fi = hdr.index('Final'); oi = hdr.index('Open'); ci = hdr.index('Close'); mi = hdr.index('ML')
            r['as_'], r['hs'] = num(v[fi]), num(h[fi])
            for tag, idx in (('', ci), ('_open', oi)):
                a, b = num(v[idx]), num(h[idx])
                if np.isnan(a) or np.isnan(b): r['spread' + tag] = np.nan; r['total' + tag] = np.nan; continue
                if a >= b:  # away row holds total, home row holds spread -> home favored
                    r['total' + tag] = a; r['spread' + tag] = -b
                else:
                    r['total' + tag] = b; r['spread' + tag] = a  # away favored by a -> home line +a
            r['aml'], r['hml'] = mlnum(v[mi]), mlnum(h[mi])
        elif sport == 'nhl':
            r['as_'], r['hs'] = num(v[7]), num(h[7])
            r['aml_open'], r['hml_open'] = mlnum(v[8]), mlnum(h[8]); r['aml'], r['hml'] = mlnum(v[9]), mlnum(h[9])
            off = 2 if 'PuckLine' in hdr else 0
            r['total_open'] = num(v[10 + off]); r['total'] = num(v[12 + off]); r['over_odds'] = mlnum(v[13 + off]); r['under_odds'] = mlnum(h[13 + off])
        elif sport == 'mlb':
            fi = hdr.index('Final'); oi = hdr.index('Open'); ci = hdr.index('Close')
            r['as_'], r['hs'] = num(v[fi]), num(h[fi])
            r['aml_open'], r['hml_open'] = mlnum(v[oi]), mlnum(h[oi]); r['aml'], r['hml'] = mlnum(v[ci]), mlnum(h[ci])
            off = 2 if 'Run Line' in hdr else 0
            r['total_open'] = num(v[ci + 1 + off]); r['total'] = num(v[ci + 3 + off]); r['over_odds'] = mlnum(v[ci + 4 + off]); r['under_odds'] = mlnum(h[ci + 4 + off])
        rows.append(r)
    return rows
SBR_FILES = {'nba': 'nba-odds-20*', 'nhl': 'nhl-odds-20*', 'mlb': 'mlb-odds-20*.xlsx', 'cbb': 'ncaa-basketball-20*', 'cfb': 'ncaa-football-20*', 'nfl': 'nfl-odds-20*'}
def sbr(sport):
    rows = []
    for fn in sorted(glob.glob(os.path.join(SBR, SBR_FILES[sport]))):
        try: rows += parse_sbr(sport, fn)
        except Exception as e: print('parse fail', fn, e)
    return pd.DataFrame(rows)
def espn(sport):
    fn = os.path.join(OUT, f'espn_{sport}.csv')
    if not os.path.exists(fn): return pd.DataFrame()
    e = pd.read_csv(fn)
    d = pd.DataFrame(dict(sport=sport, date=pd.to_datetime(e.date_utc, utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None).dt.normalize(),
        home=e.home, away=e.away, hs=e.home_score, as_=e.away_score, neutral=e.neutral, spread=e.get('spread_close'), spread_open=e.get('spread_open'),
        total=e.get('total_close'), total_open=e.get('total_open'), over_odds=e.get('over_odds_close'), under_odds=e.get('under_odds_close'),
        hml=e.get('home_ml_close'), aml=e.get('away_ml_close'), hml_open=e.get('home_ml_open'), aml_open=e.get('away_ml_open'),
        post=(e.season_type == 3).astype(int), src='espn'))
    d['season'] = e.season - (1 if sport in ('nba', 'nhl') else 0)
    for c in ('total', 'total_open', 'spread_open'):  # ESPN sometimes stores 0 in 'value' (number only in 'american'): treat 0 as missing
        d[c] = d[c].where(d[c] != 0)
    d = d[e.season_type.isin([2, 3])]
    return d
def nfl():
    g = pd.read_csv(os.path.join(H, 'raw', 'nflverse_games.csv'))
    g = g[g.home_score.notna()]
    d = pd.DataFrame(dict(sport='nfl', season=g.season, date=pd.to_datetime(g.gameday), home=g.home_team, away=g.away_team, hs=g.home_score, as_=g.away_score,
        neutral=(g.location == 'Neutral').astype(int), spread=-g.spread_line, total=g.total_line, over_odds=g.over_odds, under_odds=g.under_odds,
        hml=g.home_moneyline, aml=g.away_moneyline, hso=g.home_spread_odds, aso=g.away_spread_odds, post=(g.game_type != 'REG').astype(int), src='nflverse',
        week=g.week, weekday=g.weekday, gametime=g.gametime, roof=g.roof, temp=g.temp, wind=g.wind, div_game=g.div_game, home_rest=g.home_rest, away_rest=g.away_rest))
    # open lines from SBR for 2007-2021 (match by season/date/teams not trivially; join by date + final scores)
    s = sbr('nfl')
    if len(s):
        s = s[['date', 'hs', 'as_', 'spread_open', 'total_open']]
        d = d.merge(s, on=['date', 'hs', 'as_'], how='left')
    return d
def cbb():
    base = '/workspace/master-betting/data/cbb'
    g = pd.read_parquet(f'{base}/games.parquet'); c = pd.read_parquet(f'{base}/closing_lines.parquet')
    g = g[g.final == True]
    m = g.merge(c[['game_id', 'home_spread', 'total', 'home_ml', 'away_ml', 'over_odds', 'under_odds']], on='game_id', how='left')
    d = pd.DataFrame(dict(sport='cbb', season=m.season - 1, date=pd.to_datetime(m.start_utc, utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None).dt.normalize(),
        home=m.home_abbr, away=m.away_abbr, hs=m.home_score, as_=m.away_score, neutral=m.neutral.astype(int), spread=m.home_spread, total=m.total,
        hml=m.home_ml, aml=m.away_ml, over_odds=m.over_odds, under_odds=m.under_odds, post=0, src='espn_cbb'))
    return d
def build(sport):
    if sport == 'nfl': d = nfl()
    elif sport == 'cbb': d = pd.concat([sbr('cbb'), cbb()], ignore_index=True)
    else:
        s = sbr(sport); e = espn(sport)
        if len(e): s = s[~s.season.isin(e.season.unique())]  # ESPN wins for overlapping seasons
        d = pd.concat([s, e], ignore_index=True)
    d = d[d.hs.notna() & d.as_.notna() & d.date.notna()].drop_duplicates(['season', 'date', 'home', 'away']).sort_values(['season', 'date']).reset_index(drop=True)
    if 'post' not in d: d['post'] = 0
    d['post'] = d['post'].fillna(0)
    d['gid'] = sport + '_' + d.index.astype(str)
    d.to_parquet(os.path.join(OUT, f'games_{sport}.parquet'))
    print(sport, len(d), d.groupby('season').size().to_dict())
    print('  close spread coverage', d.spread.notna().mean().round(3) if 'spread' in d else None, 'hml', d.hml.notna().mean().round(3), 'total', d.total.notna().mean().round(3))
    return d
if __name__ == '__main__':
    import sys
    for s in sys.argv[1:]: build(s)
