
# ---------------- pregame spread / total (blowout risk) ----------------
NBA_NICK = {'hawks':'ATL','celtics':'BOS','nets':'BKN','hornets':'CHA','bulls':'CHI','cavaliers':'CLE','mavericks':'DAL','nuggets':'DEN','pistons':'DET',
 'warriors':'GSW','rockets':'HOU','pacers':'IND','clippers':'LAC','lakers':'LAL','grizzlies':'MEM','heat':'MIA','bucks':'MIL','timberwolves':'MIN',
 'pelicans':'NOP','knicks':'NYK','thunder':'OKC','magic':'ORL','76ers':'PHI','suns':'PHX','blazers':'POR','kings':'SAC','spurs':'SAS','raptors':'TOR','jazz':'UTA','wizards':'WAS'}
NHL_NICK = {'ducks':'ANA','bruins':'BOS','sabres':'BUF','flames':'CGY','hurricanes':'CAR','blackhawks':'CHI','avalanche':'COL','jackets':'CBJ','stars':'DAL',
 'wings':'DET','oilers':'EDM','panthers':'FLA','kings':'LA','wild':'MIN','canadiens':'MTL','predators':'NSH','devils':'NJD','islanders':'NYI','rangers':'NYR',
 'senators':'OTT','flyers':'PHI','penguins':'PIT','sharks':'SJ','kraken':'SEA','blues':'STL','lightning':'TBL','leafs':'TOR','mammoth':'UTA','canucks':'VAN','knights':'VGK','capitals':'WSH','jets':'WPG'}

def nick(team, table):
    t = str(team).lower()
    for k, v in table.items():
        if k in t: return v
    return None

def attach_spreads(T):
    recs = []
    try:
        S = pd.read_parquet(find('close_spreads.parquet'))
        for _, r in S.iterrows():
            tab = NBA_NICK if r.sport == 'NBA' else NHL_NICK if r.sport == 'NHL' else None
            if tab is None: continue
            h = nick(r.home_team, tab); a = nick(r.away_team, tab)
            if h and a:
                recs.append({'sport': r.sport, 'date': r.date_et, 'home': h, 'away': a, 'abs_spread': abs(r.home_spread), 'home_spread': r.home_spread, 'total_line': r.total_line, 'src': 'odds_close'})
    except Exception:
        pass
    try:
        P = pd.read_parquet(find('pbp_games.parquet'))
        for _, r in P.iterrows():
            if pd.notna(r.spread_abs):
                recs.append({'sport': 'NBA', 'date': r.date_et, 'home': None, 'away': None, 't1': r.t1, 't2': r.t2, 'abs_spread': r.spread_abs, 'total_line': r.total_line, 'src': 'pbp_games'})
    except Exception:
        pass
    try:
        for l in open(find('legs_context.jsonl')):
            r = json.loads(l)
            f = r.get('feat') or {}
            if f.get('spread') is None: continue
            if str(r.get('date')) > MAXD: continue
            parts = str(r.get('ticker', '')).split('-')
            if len(parts) < 2: continue
            sp = 'NBA' if r.get('sport') == 'nba' else 'NHL' if r.get('sport') == 'nhl' else None
            if sp is None: continue
            recs.append({'sport': sp, 'date': r['date'], 'game': parts[1], 'abs_spread': abs(float(f['spread'])), 'total_line': f.get('game_total'), 'src': 'legs_context'})
    except Exception:
        pass
    T['abs_spread'] = np.nan; T['total_line'] = np.nan; T['spread_src'] = None
    by_game = {}; by_teams = {}
    for r in recs:
        if r.get('game'):
            by_game.setdefault((r['sport'], r['game']), r)
        elif r.get('home'):
            by_teams.setdefault((r['sport'], r['date'], frozenset([r['home'], r['away']])), r)
        elif r.get('t1'):
            by_teams.setdefault((r['sport'], r['date'], frozenset([r['t1'], r['t2']])), r)
    for idx, r in T.iterrows():
        if r.sport not in ('NBA', 'NHL'): continue
        hit = by_game.get((r.sport, r.game))
        if hit is None:
            ts = team_codes_from_game(r.game)
            cands = []
            for L1 in (2, 3):
                a, b = ts[:L1], ts[L1:]
                if b: cands.append(frozenset([a, b]))
            for d in (r.game_date, (pd.Timestamp(r.game_date) + pd.Timedelta(days=1)).strftime('%Y-%m-%d'), (pd.Timestamp(r.game_date) - pd.Timedelta(days=1)).strftime('%Y-%m-%d')):
                for c in cands:
                    hit = by_teams.get((r.sport, d, c))
                    if hit: break
                if hit: break
        if hit:
            T.at[idx, 'abs_spread'] = hit['abs_spread']; T.at[idx, 'total_line'] = hit.get('total_line'); T.at[idx, 'spread_src'] = hit['src']
    return T

def game_margins(T):
    \"\"\"Diagnostic postgame margins from legs_all fields (anatomy only).\"\"\"
    T['pg_margin'] = pd.to_numeric(T.la_game_margin_abs, errors='coerce')
    gm = T.groupby('game_key').pg_margin.transform('max')
    T['pg_margin'] = T.pg_margin.fillna(gm)
    return T

def prep(features=True):
    T = load_real()
    if features:
        T = attach_nba(T)
        T = attach_nhl(T)
        T = attach_spreads(T)
        T = game_margins(T)
    assert T.game_date.max() <= MAXD
    return T

def hp(D, thr=0.80, pregame=True):
    X = D[(D.ask >= thr)]
    if pregame: X = X[X.pregame]
    return X.copy()
