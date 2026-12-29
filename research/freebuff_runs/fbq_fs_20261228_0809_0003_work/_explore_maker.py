import duckdb, pandas as pd, numpy as np, json, re, importlib.util
from difflib import SequenceMatcher
con = duckdb.connect(); con.execute("PRAGMA memory_limit='1200MB'")
qglob = 'research/model_continuous/quote_time_log/log/*.parquet'
mspec = importlib.util.spec_from_file_location('ms', 'research/freebuff_runs/fbq_ac1228_4_work/inputs/maker_fill_simulator.py')
ms = importlib.util.module_from_spec(mspec); mspec.loader.exec_module(ms)
res = {}
for line in open('research/forward_tracker/results.jsonl'):
    try: o = json.loads(line)
    except Exception: continue
    if o.get('status') == 'finalized' and o.get('result') in ('yes', 'no'): res[str(o['ticker'])] = o['result']

# build ticker metadata from T-30 panel (reuse simplified mapping from saved? recompute)
q = f"""
WITH base AS (
 SELECT ticker, game_key gid, CAST(game_id AS VARCHAR) game_id, line, yes_sub_title sub,
 minutes_to_tip, snapshot_ts_utc, yes_bid, yes_ask, no_bid, no_ask,
 (yes_ask-yes_bid) sp_y, (no_ask-no_bid) sp_n,
 CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd,
 row_number() OVER (PARTITION BY ticker ORDER BY abs(minutes_to_tip-30), minutes_to_tip) rn
 FROM read_parquet('{qglob}', union_by_name=True)
 WHERE series='KXNCAAMBSPREAD' AND side='yes' AND pregame AND ask_valid AND minutes_to_tip BETWEEN 5 AND 240
)
SELECT ticker, line, sub, gid, game_id, sd, minutes_to_tip mtt, yes_bid yb, yes_ask ya, no_bid nb, no_ask na, sp_y, sp_n
FROM base WHERE rn=1
"""
df = con.execute(q).df()
df = df[(df.sp_y >= -1e-9) & (df.sp_y <= 0.05) & (df.sp_n >= -1e-9) & (df.sp_n <= 0.05)
        & (df.ya > 0) & (df.ya < 1) & (df.na > 0) & (df.na < 1)].copy()
df['result'] = df['ticker'].map(res)
df = df[df['result'].notna() & (df['sd'].astype(str) <= '2026-12-26')].copy()
g = con.execute("""
SELECT CAST(g.game_id AS VARCHAR) game_id, g.game_day game_day, home_name, away_name,
 g.home_score home_score, g.away_score away_score, c.home_spread home_spread
FROM read_parquet('data/cbb/games.parquet') g LEFT JOIN read_parquet('data/cbb/closing_lines.parquet') c ON g.game_id=c.game_id
WHERE g.season=2027
""").df()
g['day'] = g.game_day.astype(str).str[:10]
def norm(s):
    s = str(s).lower().replace('&', ' and '); s = re.sub(r'[^a-z ]', ' ', s); s = re.sub(r'\bst\b', 'state', s)
    return ' '.join(s.split())
def sim(a, b):
    na, nb = norm(a), norm(b)
    if na == nb: return 1.0
    if na.startswith(nb) or nb.startswith(na): return 0.95
    ta, tb = set(na.split()), set(nb.split()); j = len(ta & tb) / max(1, len(ta | tb))
    return max(SequenceMatcher(None, na, nb).ratio(), j + 0.15 * len(ta & tb))
bydate = {d: v for d, v in g.groupby('day')}
df['team_name'] = df['sub'].str.replace(r' wins by over [\d.]+ points$', '', regex=True)
gk = df.groupby('gid').agg(teams=('team_name', lambda s: sorted(set(s))), gid_col=('game_id', 'first')).reset_index()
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
    rows.append((r.gid, best[1]))
mp = pd.DataFrame(rows, columns=['gid', 'game_id_map'])
df = df.drop(columns=['game_id']).merge(mp, on='gid', how='left').merge(g, left_on='game_id_map', right_on='game_id', how='left')
def side(r):
    if pd.isna(r.home_name): return None
    sh = sim(r.team_name, r.home_name); sa = sim(r.team_name, r.away_name)
    if max(sh, sa) < 0.65: return None
    return 'home' if sh >= sa else 'away'
df['team_side'] = df.apply(side, axis=1)
df['team_margin'] = np.where(df.team_side == 'home', df.home_score - df.away_score, df.away_score - df.home_score)
df['kalshi_yes'] = (df.result == 'yes').astype(float)
df['actual_yes'] = (df.team_margin > df.line).astype(float)
df = df[(df.team_side.notna()) & (df.actual_yes == df.kalshi_yes)].copy()
df['is_fav'] = ((df.team_side == 'home') & (df.home_spread < 0)) | ((df.team_side == 'away') & (df.home_spread > 0))
df['M'] = df.home_spread.abs()
meta = df[['ticker', 'line', 'M', 'is_fav', 'team_side', 'sd', 'game_id_map', 'kalshi_yes', 'home_spread']].copy()
meta['arm_A'] = meta['is_fav'] & (meta['line'] < meta['M']) & meta['home_spread'].notna()
# add entry ask from T-30 to meta
meta = meta.merge(df[['ticker', 'ya', 'na']], on='ticker', how='left')
meta['in_85_95'] = (meta['ya'] >= 0.85) & (meta['ya'] <= 0.95)
meta['arm_A_85_95'] = meta['arm_A'] & meta['in_85_95']
print('meta tickers', len(meta), 'arm A', meta.arm_A.sum(), 'arm A 85-95', meta.arm_A_85_95.sum())

# full quote panel for all NCAAB SPREAD settled tickers with side rows
tks = set(meta['ticker'])
q2 = f"""
SELECT ticker, side, series, game_key gid, snapshot_ts_utc, game_start_utc, minutes_to_tip,
 pregame, bid, ask, yes_bid, yes_ask, no_bid, no_ask, (ask-bid) spread, model_p, ask_valid,
 CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date
FROM read_parquet('{qglob}', union_by_name=True)
WHERE series='KXNCAAMBSPREAD' AND side IN ('yes','no') AND pregame AND ask_valid
  AND bid > 0 AND ask > 0 AND ask < 1 AND (ask-bid) >= 0 AND (ask-bid) <= 0.05
  AND minutes_to_tip > 0 AND minutes_to_tip <= 270 AND game_start_utc IS NOT NULL
"""
qp = con.execute(q2).df()
qp = qp[qp['ticker'].isin(tks)].copy()
qp['result'] = qp['ticker'].map(res)
qp = qp[qp['result'].notna()].copy()
qp['snapshot_ts_utc'] = pd.to_datetime(qp['snapshot_ts_utc'], utc=True)
qp['game_start_utc'] = pd.to_datetime(qp['game_start_utc'], utc=True)
qp['ts'] = qp['snapshot_ts_utc']; qp['gt'] = qp['game_start_utc']
qp['slate_date'] = qp['gt'].dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
qp = qp[~qp['slate_date'].str[5:].isin(['11-28', '11-29'])].copy()
qp['hit'] = (qp['result'] == qp['side']).astype(int)
qp['span'] = (qp['ask'] - qp['bid'])
for c in ['bid', 'ask', 'minutes_to_tip', 'model_p']:
    qp[c] = pd.to_numeric(qp[c], errors='coerce')
qp = qp.sort_values(['ticker', 'side', 'ts']).reset_index(drop=True)
print('panel rows', len(qp), 'tickers', qp['ticker'].nunique(), 'dates', qp['slate_date'].nunique())
qp = ms.add_future_min_ask(qp)
for lo, hi, label in ms.TARGET_BINS:
    x = qp[(qp['minutes_to_tip'] > lo) & (qp['minutes_to_tip'] <= hi)].copy()
    if len(x) == 0: continue
    x['dist_to_target'] = (x['minutes_to_tip'] - label).abs()
    x = x.sort_values(['ticker', 'side', 'dist_to_target', 'ts']).drop_duplicates(['ticker', 'side'], keep='first')
    x = x[x['future_min_ask'].notna()].copy()
    x['ask_crosses_bid_pretip'] = (x['future_min_ask'] <= x['bid'] + 1e-9).astype(int)
    for variant, col, fcol in [('bid', 'L_bid', 'fill_bid'), ('bid1c', 'L_1c', 'fill_1c'), ('mid', 'L_mid', 'fill_mid')]:
        x[col] = ms.passive_limit(x['bid'], x['ask'], variant)
        x[fcol] = (x['future_min_ask'].to_numpy(float) <= x[col].to_numpy(float) + 1e-9).astype(int)
    x = x.merge(meta[['ticker', 'arm_A', 'arm_A_85_95', 'is_fav', 'line', 'M', 'kalshi_yes', 'home_spread']].drop_duplicates('ticker'), on='ticker', how='left')
    # arm A maker: side=yes, arm_A, entry ask in 85-95
    sub = x[(x['side'] == 'yes') & (x['arm_A'] == True) & (x['ask'] >= 0.85) & (x['ask'] <= 0.95)].copy()
    if len(sub) < 10:
        print(label, 'arm A maker n', len(sub)); continue
    sub['gid'] = sub['gid'].astype(str)
    for variant, col, fcol in [('bid', 'L_bid', 'fill_bid'), ('bid1c', 'L_1c', 'fill_1c')]:
        st = ms.cell_stats(sub, col, fcol, B=500, seed=42, include_date=True)
        pt = st['point']; ci = st['ci_gid']; cd = st['ci_date']
        print(f'{label} {variant}: n={pt["n"]} fills={pt["n_fill"]} fill_rate={pt["fill_rate"]:.3f} '
              f'y_all={pt["y_all"]:.4f} y_fill={pt["y_fill"]} adv={pt["adverse_vs_all"]} '
              f'roi_fill={pt["roi_fill_ceil"]} ci_gid={ci.get("roi_fill_ceil")} ci_date={cd.get("roi_fill_ceil")}')

# shadow sim
sh = ms.standardize_shadow_cache('research/freebuff_runs/fbq404_work/shadow_sim.parquet')
shs = sh[sh['series'] == 'KXNCAAMBSPREAD'].copy()
shs = shs.merge(meta[['ticker', 'arm_A', 'arm_A_85_95', 'is_fav', 'line', 'M', 'kalshi_yes', 'home_spread']].drop_duplicates('ticker'), on='ticker', how='left')
print('\nshadow rows', len(shs), 'mapped meta', shs['arm_A'].notna().sum(), 'dates', sorted(shs['slate_date'].unique()))
print('shadow arm A rows', (shs['arm_A'] == True).sum(), 'arm A 85-95 ask', ((shs['arm_A'] == True) & (shs['side'] == 'yes') & (shs['ask'] >= 0.85) & (shs['ask'] <= 0.95)).sum())
print('shadow side yes arm A ask in band, by ask:', shs[(shs['side'] == 'yes') & (shs['arm_A'] == True) & (shs['ask'] >= 0.85) & (shs['ask'] <= 0.95)][['ticker','slate_date','ask','bid','hit','fill_at_L','fill_at_L_plus_1c']].head().to_string())
sub = shs[(shs['side'] == 'yes') & (shs['arm_A'] == True) & (shs['ask'] >= 0.85) & (shs['ask'] <= 0.95)].copy()
if len(sub) >= 5:
    sub['gid'] = sub['gid'].astype(str)
    for col, fcol in [('L_bid', 'fill_bid'), ('L_1c', 'fill_1c')]:
        st = ms.cell_stats(sub, col, fcol, B=500, seed=42, include_date=True)
        pt = st['point']
        print('shadow', col, 'n', pt['n'], 'fills', pt['n_fill'], 'fill_rate', pt['fill_rate'], 'y_all', pt['y_all'],
              'y_fill', pt['y_fill'], 'adv', pt['adverse_vs_all'], 'roi_fill', pt['roi_fill_ceil'])
