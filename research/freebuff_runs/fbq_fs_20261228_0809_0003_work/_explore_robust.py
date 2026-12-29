import duckdb, pandas as pd, numpy as np, json, re, math
from difflib import SequenceMatcher
con = duckdb.connect(); con.execute("PRAGMA memory_limit='1200MB'")
qglob = 'research/model_continuous/quote_time_log/log/*.parquet'

res = {}
with open('research/forward_tracker/results.jsonl') as f:
    for line in f:
        try: o = json.loads(line)
        except Exception: continue
        if o.get('status') == 'finalized' and o.get('result') in ('yes', 'no'):
            res[str(o['ticker'])] = o['result']

# all pregame quotes for NCAAB SPREAD (settled tickers)
q = f"""
SELECT ticker, game_key gid, CAST(game_id AS VARCHAR) game_id, line, yes_sub_title sub,
 minutes_to_tip, snapshot_ts_utc, yes_bid, yes_ask, no_bid, no_ask,
 (yes_ask-yes_bid) sp_y, (no_ask-no_bid) sp_n,
 CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd
FROM read_parquet('{qglob}', union_by_name=True)
WHERE series='KXNCAAMBSPREAD' AND side='yes' AND pregame AND ask_valid
  AND minutes_to_tip BETWEEN 0.5 AND 240
"""
qdf = con.execute(q).df()
qdf['result'] = qdf['ticker'].map(res)
qdf = qdf[qdf['result'].notna() & (qdf['sd'].astype(str) <= '2026-12-26')].copy()
print('quote rows', len(qdf), 'tickers', qdf['ticker'].nunique())

g = con.execute("""
SELECT CAST(g.game_id AS VARCHAR) game_id, home_name, away_name, game_day,
 g.home_score AS home_score, g.away_score AS away_score, c.home_spread AS home_spread
FROM read_parquet('data/cbb/games.parquet') g
LEFT JOIN read_parquet('data/cbb/closing_lines.parquet') c ON g.game_id=c.game_id
WHERE g.season=2027
""").df()
g['day'] = g['game_day'].astype(str).str[:10]
def norm(s):
    s = str(s).lower().replace('&', ' and '); s = re.sub(r'[^a-z ]', ' ', s); s = re.sub(r'\bst\b', 'state', s)
    return ' '.join(s.split())
def sim(a, b):
    na, nb = norm(a), norm(b)
    if na == nb: return 1.0
    if na.startswith(nb) or nb.startswith(na): return 0.95
    ta, tb = set(na.split()), set(nb.split())
    j = len(ta & tb) / max(1, len(ta | tb))
    return max(SequenceMatcher(None, na, nb).ratio(), j + 0.15 * len(ta & tb))
bydate = {d: v for d, v in g.groupby('day')}
qdf['team_name'] = qdf['sub'].str.replace(r' wins by over [\d.]+ points$', '', regex=True)
gk = qdf.groupby('gid').agg(teams=('team_name', lambda s: sorted(set(s))), gid_col=('game_id', 'first')).reset_index()
def gk_date(gkstr):
    tok = gkstr.split('|')[1][:7]
    return pd.to_datetime('20' + tok[:2] + tok[2:5] + tok[5:7], format='%Y%b%d').strftime('%Y-%m-%d')
gk['dtok'] = gk['gid'].map(gk_date)
rows = []
for r in gk.itertuples(index=False):
    best = (0.0, None)
    if pd.notna(r.gid_col):
        mm = g[g['game_id'] == str(r.gid_col)]
        if len(mm): best = (9.0, str(r.gid_col))
    if best[1] is None:
        cands = []
        for off in [0, -1, 1]:
            d = (pd.Timestamp(r.dtok) + pd.Timedelta(days=off)).strftime('%Y-%m-%d')
            if d in bydate: cands.append(bydate[d])
        if cands:
            cdf = pd.concat(cands, ignore_index=True)
            for gr in cdf.itertuples(index=False):
                s = sum(max(sim(t, gr.home_name), sim(t, gr.away_name)) for t in r.teams) / len(r.teams)
                if s > best[0]: best = (s, gr.game_id)
    rows.append((r.gid, best[1], best[0]))
mp = pd.DataFrame(rows, columns=['gid', 'game_id_map', 'match_score'])
qdf = qdf.drop(columns=['game_id']).merge(mp, on='gid', how='left')
qdf = qdf.merge(g, left_on='game_id_map', right_on='game_id', how='left')
def side_match(row):
    if pd.isna(row['home_name']): return None
    sh = sim(row['team_name'], row['home_name']); sa = sim(row['team_name'], row['away_name'])
    if max(sh, sa) < 0.65: return None
    return 'home' if sh >= sa else 'away'
qdf['team_side'] = qdf.apply(side_match, axis=1)
def margin(row):
    if pd.isna(row['home_score']) or pd.isna(row['away_score']): return None
    return (row['home_score'] - row['away_score']) if row['team_side'] == 'home' else (row['away_score'] - row['home_score'])
qdf['team_margin'] = qdf.apply(margin, axis=1)
qdf['actual_yes'] = (qdf['team_margin'] > qdf['line']).astype(float)
qdf['kalshi_yes'] = (qdf['result'] == 'yes').astype(float)
val = qdf['team_margin'].notna() & qdf['team_side'].notna() & (qdf['actual_yes'] == qdf['kalshi_yes'])
qdf = qdf[val].copy()
qdf['is_fav'] = ((qdf['team_side'] == 'home') & (qdf['home_spread'] < 0)) | ((qdf['team_side'] == 'away') & (qdf['home_spread'] > 0))
qdf['main_spread'] = qdf['home_spread'].abs()
qdf['valid_spread'] = (qdf['sp_y'] >= -1e-9) & (qdf['sp_y'] <= 0.05) & (qdf['sp_n'] >= -1e-9) & (qdf['sp_n'] <= 0.05)

# ticker-level metadata: is_fav, line, main_spread, result
tmeta = qdf.groupby('ticker').agg(line=('line','first'), is_fav=('is_fav','first'), main=('main_spread','first'),
    sd=('sd','first'), game_id=('game_id','first'), won=('kalshi_yes','first'), team_name=('team_name','first'))
tmeta['team_name'] = tmeta['team_name'].astype(str)

for target in [15, 30, 60, 90, 120, 180, 240]:
    # closest to target per ticker among rows with valid spread & both sides valid
    x = qdf[qdf['valid_spread']].copy()
    x['dist'] = (x['minutes_to_tip'] - target).abs()
    x = x.sort_values(['ticker', 'dist', 'minutes_to_tip']).drop_duplicates('ticker', keep='first')
    A = x[(x['is_fav']) & (x['yes_ask'] >= 0.85) & (x['yes_ask'] <= 0.95) & (x['line'] < x['main_spread'])]
    fee = np.ceil(0.07 * A['yes_ask'] * (1 - A['yes_ask']) * 100 - 1e-12) / 100.0
    pnl = np.where(A['kalshi_yes'] > 0, 1 - A['yes_ask'], -A['yes_ask']) - fee
    cost = A['yes_ask'] + fee
    print(f'T-{target}: n={len(A)} games={A["game_id"].nunique()} hit={A["kalshi_yes"].mean():.4f} '
          f'ask={A["yes_ask"].mean():.4f} gap={A["kalshi_yes"].mean()-A["yes_ask"].mean():+.4f} '
          f'ROI={pnl.sum()/cost.sum():+.4f}')

# calibration buckets for favorite alt (all valid spreads) at T-30
x = qdf[qdf['valid_spread']].copy()
x['dist'] = (x['minutes_to_tip'] - 30).abs()
x = x.sort_values(['ticker', 'dist', 'minutes_to_tip']).drop_duplicates('ticker', keep='first')
fav = x[x['is_fav'] & (x['line'] < x['main_spread'])].copy()
bins = [0.0, 0.5, 0.65, 0.80, 0.85, 0.90, 0.95, 1.0]
fav['ab'] = pd.cut(fav['yes_ask'], bins, include_lowest=True)
print('\nfavorite alt-spread YES calibration by ask bucket (T-30):')
for k, grp in fav.groupby('ab', observed=True):
    fee = np.ceil(0.07 * grp['yes_ask'] * (1 - grp['yes_ask']) * 100 - 1e-12) / 100.0
    pnl = np.where(grp['kalshi_yes'] > 0, 1 - grp['yes_ask'], -grp['yes_ask']) - fee
    cost = grp['yes_ask'] + fee
    print(f'{k}: n={len(grp)} games={grp["game_id"].nunique()} hit={grp["kalshi_yes"].mean():.4f} '
          f'ask={grp["yes_ask"].mean():.4f} gap={grp["kalshi_yes"].mean()-grp["yes_ask"].mean():+.4f} '
          f'ROI={pnl.sum()/cost.sum():+.4f}')

# near-miss outcome: for arm A rows, margin - line
A = fav[(fav['yes_ask'] >= 0.85) & (fav['yes_ask'] <= 0.95)].copy()
A['excess'] = A['team_margin'] - A['line']
print('\nArm A excess (margin-line):')
print(A['excess'].describe().to_string())
print('barely covered (0<excess<=1.5):', ((A['excess'] > 0) & (A['excess'] <= 1.5)).mean())
print('barely missed (-1.5<=excess<0):', ((A['excess'] >= -1.5) & (A['excess'] < 0)).mean())
print('misses:', (A['excess'] < 0).sum(), 'of', len(A))
print(A[A['excess'] < 0][['ticker','line','main_spread','yes_ask','team_margin','excess','sd']].to_string())
# contributions top games
A['pnl'] = np.where(A['kalshi_yes'] > 0, 1 - A['yes_ask'], -A['yes_ask']) - np.ceil(0.07 * A['yes_ask'] * (1 - A['yes_ask']) * 100 - 1e-12) / 100.0
A['cost'] = A['yes_ask'] + np.ceil(0.07 * A['yes_ask'] * (1 - A['yes_ask']) * 100 - 1e-12) / 100.0
bygame = A.groupby('game_id').agg(n=('won','size'), pnl=('pnl','sum'), cost=('cost','sum'), hit=('won','mean'))
print('\ntop positive games:')
print(bygame.sort_values('pnl', ascending=False).head(8).to_string())
print('games with pnl<0:', (bygame['pnl'] < 0).sum(), 'of', len(bygame))
