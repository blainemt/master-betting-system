"""Kalshi-price leg table from data/real_kalshi_combos.jsonl (read directly, read-only) mapped to games, for the phase-4 context-factor test vs the Kalshi ask.
One row per unique (market_ticker, side). y = 1 if the leg's side hit (outcome == 'hit'); voids/scalars dropped. side_ask = Kalshi ask for that side
(first non-null occurrence; duplicates from different tickets can differ slightly -> count reported).
Ticker layout: SERIES-YYMONDD<AWAY><HOME>-<SELECTION>. Game date = ET date in ticker. Mapping to schedule games by team codes (alias maps) +-1 day.
Outputs scratch_p4_kalshi_legs.pkl (untracked)."""
import json, re, datetime, collections, numpy as np, pandas as pd
import p4_sched
D = '/workspace/master-betting/research/matchup_features'
SRC = '/workspace/master-betting/data/real_kalshi_combos.jsonl'

rows = []
for line in open(SRC):
    try: rows.append(json.loads(line))
    except Exception: continue
legs = {}; ask_var = collections.defaultdict(set)
for r in rows:
    for l in r.get('legs') or []:
        if not isinstance(l, dict) or 'market_ticker' not in l: continue
        k = (l['market_ticker'], l.get('side'))
        if l.get('side_ask') is not None: ask_var[k].add(round(float(l['side_ask']), 4))
        if k not in legs or (legs[k].get('side_ask') is None and l.get('side_ask') is not None) or (legs[k].get('outcome') is None and l.get('outcome') is not None):
            legs[k] = l
recs = []
for (t, s), l in legs.items():
    p = t.split('-')
    if len(p) < 3: continue
    m = re.match(r'(\d\d[A-Z]{3}\d\d)(.*)$', p[1])
    if not m: continue
    recs.append(dict(ticker=t, series=l.get('series'), side=s, side_ask=l.get('side_ask'), outcome=l.get('outcome'), result=l.get('result'),
                     et_date=datetime.datetime.strptime(m.group(1), '%y%b%d').strftime('%Y-%m-%d'), code=m.group(2), sel=p[2], n_ask_variants=len(ask_var[(t, s)])))
d = pd.DataFrame(recs)
d['league'] = np.select([d.series.str.startswith('KXNBA'), d.series.str.startswith('KXNHL'), d.series.str.startswith('KXNCAAMB')], ['nba', 'nhl', 'ncaab'], 'other')
print('unique (ticker, side) legs', len(d)); print(d.groupby('league').size().to_dict())
print('legs with >1 ask value across duplicate tickets:', int((d.n_ask_variants > 1).sum()))
d = d[d.league != 'other'].copy()
d = d[d.outcome.isin(['hit', 'miss'])].copy(); d['y'] = (d.outcome == 'hit').astype(int)
d = d[d.side_ask.notna()].copy(); d['side_ask'] = d.side_ask.astype(float)
d = d[(d.side_ask > 0.0) & (d.side_ask < 1.0)].copy()

def kind_of(series):
    if series.endswith('TOTAL') and 'TEAM' not in series: return 'total'
    if series.endswith('TEAMTOTAL'): return 'team_total'
    if series.endswith('SPREAD') or series.endswith('GAME'): return 'side'
    if series.endswith(('PTS', 'REB', 'AST', '3PT', 'GOAL', 'PRA')): return 'prop'
    return 'other'
d['kind'] = d.series.map(kind_of)

# ---------------- game mapping ----------------
def sched(lg):
    S = p4_sched.nba() if lg == 'nba' else p4_sched.nhl()
    return S
SN, SH = sched('nba'), sched('nhl')
ALIAS = {'nba': {'GSW': 'GS', 'NOP': 'NO', 'NYK': 'NY', 'SAS': 'SA', 'UTA': 'UTAH', 'WAS': 'WSH'}, 'nhl': {'NJ': 'NJD', 'TB': 'TBL', 'SJ': 'SJS', 'LA': 'LAK'}}
def split_code(code, teams):
    best = None
    for i in range(2, len(code) - 1):
        a, h = code[:i], code[i:]
        if a in teams and h in teams: return a, h
    return None, None
def map_games(dd, S, lg):
    G = S[S.home == 1][['gid', 'date', 'team', 'opp']].rename(columns={'team': 'home', 'opp': 'away'})
    G['date'] = G.date.astype(str)
    teams = set(S.team.unique()) | set(ALIAS[lg].keys())
    out = []
    for r in dd.itertuples():
        a, h = split_code(r.code, teams)
        gid = None
        if a:
            a2, h2 = ALIAS[lg].get(a, a), ALIAS[lg].get(h, h)
            base = datetime.date.fromisoformat(r.et_date)
            for off in (0, -1, 1):
                dstr = (base + datetime.timedelta(days=off)).isoformat()
                m = G[(G.date == dstr) & (G.home == h2) & (G.away == a2)]
                if len(m) == 1: gid = m.gid.iloc[0]; break
        out.append(gid)
    return out, S
for lg, S in (('nba', SN), ('nhl', SH)):
    m = d.league == lg
    gids, _ = map_games(d[m], S, lg)
    d.loc[m, 'gid'] = gids

# NCAAB: exact code match on away_abbr+home_abbr (ET date); fallback unique match on final total (totals only)
g = pd.read_parquet('/workspace/master-betting/data/cbb/games.parquet')
g['ed'] = pd.to_datetime(g.start_utc, utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
g['gid'] = g.game_id.astype(str)
ex = collections.defaultdict(list)
for r in g.itertuples(): ex[(r.ed, str(r.away_abbr) + str(r.home_abbr))].append(r.gid)
m = d.league == 'ncaab'
gl = []
for r in d[m].itertuples():
    c = ex.get((r.et_date, r.code), [])
    gl.append(c[0] if len(c) == 1 else None)
d.loc[m, 'gid'] = gl
print('game mapped:', d.groupby(['league'])['gid'].apply(lambda s: f'{s.notna().sum()}/{len(s)}').to_dict())
d.to_pickle(f'{D}/scratch_p4_kalshi_legs.pkl')
print(d.groupby(['league', 'series', 'kind']).agg(n=('y', 'size'), ask=('side_ask', 'median'), hit=('y', 'mean'), mapped=('gid', lambda s: s.notna().sum())).round(3).to_string())
