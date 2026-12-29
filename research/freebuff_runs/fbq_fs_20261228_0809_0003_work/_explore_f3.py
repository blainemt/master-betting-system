import duckdb, pandas as pd, numpy as np, re, json, math
from difflib import SequenceMatcher
from scipy import stats, optimize

con = duckdb.connect(); con.execute("PRAGMA memory_limit='1200MB'")
qglob = 'research/model_continuous/quote_time_log/log/*.parquet'

# ---------- historical B1 fits (per fold) ----------
h = con.execute("""
SELECT g.season AS season, g.game_id AS game_id, g.home_score AS home_score,
       g.away_score AS away_score, c.home_spread AS home_spread
FROM read_parquet('data/cbb/games.parquet') g
JOIN read_parquet('data/cbb/closing_lines.parquet') c ON g.game_id=c.game_id
WHERE g.season BETWEEN 2024 AND 2026 AND g.final AND g.home_score IS NOT NULL AND c.home_spread IS NOT NULL
""").df()
h['resid'] = (h['home_score'] - h['away_score']) + h['home_spread']

def fit_t(y):
    y = np.asarray(y, float)
    def nll(th):
        sig = math.exp(np.clip(th[0], -5, 5)); dfv = 2 + math.exp(np.clip(th[1], -3, 5))
        z = y / sig
        return np.sum(th[0] + 0.5 * (dfv + 1) * np.log1p(z * z / dfv))
    best = None
    for x0 in ([math.log(11.0), math.log(4.0)], [math.log(8.0), math.log(0.5)], [math.log(12.0), math.log(8.0)]):
        r = optimize.minimize(nll, x0, method='Nelder-Mead', options={'maxiter': 2000})
        if best is None or r.fun < best.fun: best = r
    return math.exp(best.x[0]), 2 + math.exp(best.x[1])

fits = {}
for tr_years, te_year, name in [([2024], 2025, 'F1'), ([2024, 2025], 2026, 'F2')]:
    tr = h.loc[h['season'].isin(tr_years), 'resid'].to_numpy(float)
    te = h.loc[h['season'] == te_year]
    sig, dfv = fit_t(tr)
    fits[name] = (sig, dfv)
    print(name, 'sig', round(sig, 3), 'df', round(dfv, 2), 'n_train', len(tr), 'n_test', len(te))

# F3 panel
q = f"""
WITH base AS (
 SELECT ticker, game_key gid, CAST(game_id AS VARCHAR) game_id, line, yes_sub_title sub,
  snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
  yes_bid, yes_ask, no_bid, no_ask,
  (yes_ask-yes_bid) sp_y, (no_ask-no_bid) sp_n, model_p, ask_valid, pregame,
  CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd,
  row_number() OVER (PARTITION BY ticker ORDER BY abs(minutes_to_tip-30), minutes_to_tip) rn
 FROM read_parquet('{qglob}', union_by_name=True)
 WHERE series='KXNCAAMBSPREAD' AND side='yes' AND pregame AND ask_valid AND minutes_to_tip BETWEEN 5 AND 240
)
SELECT ticker, line, sub, gid, game_id, sd, mtt, yb, ya, nb, na, sp_y, sp_n
FROM (
 SELECT ticker, line, sub, gid, game_id, sd, minutes_to_tip mtt,
  yes_bid yb, yes_ask ya, no_bid nb, no_ask na, sp_y, sp_n,
  row_number() over (partition by ticker) r2 FROM base WHERE rn=1
) WHERE r2=1
"""
df = con.execute(q).df()
df = df[(df.sp_y >= -1e-9) & (df.sp_y <= 0.05) & (df.sp_n >= -1e-9) & (df.sp_n <= 0.05)
        & (df.ya > 0) & (df.ya < 1) & (df.na > 0) & (df.na < 1)].copy()
res = {}
with open('research/forward_tracker/results.jsonl') as f:
    for line in f:
        try:
            o = json.loads(line)
        except Exception:
            continue
        if o.get('status') == 'finalized' and o.get('result') in ('yes', 'no'):
            res[str(o['ticker'])] = o['result']
df['result'] = df['ticker'].map(res)
df = df[df['result'].notna() & (df['sd'].astype(str) <= '2026-12-26')].copy()

g = con.execute("""
SELECT CAST(g.game_id AS VARCHAR) game_id, home_name, away_name, game_day,
       g.home_score AS home_score, g.away_score AS away_score,
       c.home_spread AS home_spread, c.home_spread_odds AS hs_odds, c.away_spread_odds AS as_odds
FROM read_parquet('data/cbb/games.parquet') g
LEFT JOIN read_parquet('data/cbb/closing_lines.parquet') c ON g.game_id=c.game_id
WHERE g.season=2027
""").df()
g['day'] = g['game_day'].astype(str).str[:10]

def norm(s):
    s = str(s).lower().replace('&', ' and ')
    s = re.sub(r'[^a-z ]', ' ', s)
    s = re.sub(r'\bst\b', 'state', s)
    return ' '.join(s.split())

def sim(a, b):
    na, nb = norm(a), norm(b)
    if na == nb: return 1.0
    if na.startswith(nb) or nb.startswith(na): return 0.95
    ta, tb = set(na.split()), set(nb.split())
    j = len(ta & tb) / max(1, len(ta | tb))
    return max(SequenceMatcher(None, na, nb).ratio(), j + 0.15 * len(ta & tb))

bydate = {d: v for d, v in g.groupby('day')}
df['team_name'] = df['sub'].str.replace(r' wins by over [\d.]+ points$', '', regex=True)
gk = df.groupby('gid').agg(teams=('team_name', lambda s: sorted(set(s))),
                           gid_col=('game_id', 'first'), date_et=('sd', 'first')).reset_index()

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
df = df.drop(columns=['game_id']).merge(mp, on='gid', how='left')
df = df.merge(g, left_on='game_id_map', right_on='game_id', how='left')

def side_match(row):
    if pd.isna(row['home_name']): return None
    sh = sim(row['team_name'], row['home_name']); sa = sim(row['team_name'], row['away_name'])
    if max(sh, sa) < 0.65: return None
    return 'home' if sh >= sa else 'away'
df['team_side'] = df.apply(side_match, axis=1)
def margin(row):
    if pd.isna(row['home_score']) or pd.isna(row['away_score']): return None
    return (row['home_score'] - row['away_score']) if row['team_side'] == 'home' else (row['away_score'] - row['home_score'])
df['team_margin'] = df.apply(margin, axis=1)
df['actual_yes'] = (df['team_margin'] > df['line']).astype(float)
df['kalshi_yes'] = (df['result'] == 'yes').astype(float)
val = df['team_margin'].notna() & df['team_side'].notna()
print('valid rows', val.sum(), 'agreement', (df.loc[val, 'actual_yes'] == df.loc[val, 'kalshi_yes']).mean())
df = df[val & (df['actual_yes'] == df['kalshi_yes'])].copy()
df['is_fav'] = ((df['team_side'] == 'home') & (df['home_spread'] < 0)) | ((df['team_side'] == 'away') & (df['home_spread'] > 0))
df['main_spread'] = df['home_spread'].abs()
df['has_close'] = df['home_spread'].notna()
print('kept', len(df), 'games', df['game_id'].nunique(), 'dates', df['sd'].nunique(), 'with close', df['has_close'].sum())

# B1 probs for each row using F2 fit (train 2024+2025 -> used for 2026-27 F3; also F1 fit sensitivity)
for fname, (sig, dfv) in fits.items():
    p = np.where(df['team_side'] == 'home',
                 stats.t.sf((df['line'] + df['home_spread']) / sig, dfv),
                 stats.t.cdf((df['home_spread'] - df['line']) / sig, dfv))
    df['p_B1_' + fname] = p

# arm A
A = df[(df['is_fav']) & (df['ya'] >= 0.85) & (df['ya'] <= 0.95) & (df['line'] < df['main_spread'])
       & df['has_close']].copy()
A['won'] = (A['result'] == 'yes').astype(float)
A['fee'] = np.ceil(0.07 * A['ya'] * (1 - A['ya']) * 100 - 1e-12) / 100.0
A['pnl'] = np.where(A['won'] > 0, 1.0 - A['ya'], -A['ya']) - A['fee']
A['cost'] = A['ya'] + A['fee']
print('\nARM A n', len(A), 'games', A['game_id'].nunique(), 'dates', A['sd'].nunique())
print('hit', A['won'].mean(), 'ask', A['ya'].mean(), 'hit-ask', A['won'].mean() - A['ya'].mean())
print('B1_F2 mean', A['p_B1_F2'].mean(), 'B1_F1 mean', A['p_B1_F1'].mean())
print('hit-B1_F2', A['won'].mean() - A['p_B1_F2'].mean(), 'B1_F2-ask', A['p_B1_F2'].mean() - A['ya'].mean())
print('ROI taker', A['pnl'].sum() / A['cost'].sum())
print(A[['line', 'main_spread', 'ya', 'p_B1_F2', 'won', 'sd', 'mtt']].describe().to_string())
print('by ask bucket:')
A['ab'] = pd.cut(A['ya'], [0.849, 0.90, 0.95], labels=['85-90', '90-95'])
print(A.groupby('ab', observed=True).agg(n=('won', 'size'), hit=('won', 'mean'), ask=('ya', 'mean'),
      b1=('p_B1_F2', 'mean'), roi=('pnl', lambda s: np.nan)).to_string())
A['abe'] = pd.cut(A['ya'], [0.849, 0.90, 0.95], labels=['85-90', '90-95'])
for k, grp in A.groupby('abe', observed=True):
    print(k, 'n', len(grp), 'hit', round(grp['won'].mean(), 4), 'ask', round(grp['ya'].mean(), 4),
          'roi', round(grp['pnl'].sum() / grp['cost'].sum(), 4))
print('by date:')
print(A.groupby('sd').agg(n=('won', 'size'), hit=('won', 'mean'), ask=('ya', 'mean')).to_string())
print('by line:')
print(A.groupby('line').agg(n=('won', 'size'), hit=('won', 'mean'), ask=('ya', 'mean')).to_string())

# leave-one-date-out
rois = []
for d in sorted(A['sd'].unique()):
    s = A[A['sd'] != d]
    rois.append((d, len(s), s['won'].mean() - s['ya'].mean(), s['pnl'].sum() / s['cost'].sum()))
print('LOO date min hit-ask', min(r[2] for r in rois), 'max', max(r[2] for r in rois), 'min roi', min(r[3] for r in rois))

# cluster bootstrap ROI
def boot_roi(d, col):
    codes, uniq = pd.factorize(d[col].astype(str), sort=False)
    C = len(uniq)
    P = np.bincount(codes, weights=d['pnl'].to_numpy(float), minlength=C)
    K = np.bincount(codes, weights=d['cost'].to_numpy(float), minlength=C)
    rng = np.random.default_rng(20261228)
    idx = rng.integers(0, C, size=(2000, C))
    r = P[idx].sum(1) / K[idx].sum(1)
    return np.percentile(r, [2.5, 97.5]), (np.sum(r <= 0) + 1) / (len(r) + 1), C
for col in ['game_id', 'sd']:
    ci, ppos, C = boot_roi(A, col)
    print('ROI boot', col, C, 'ci', ci, 'p_pos<=0', ppos)

# calibration gap delta hit-ask bootstrap
def boot_gap(d, col, ycol='won', pcol='ya'):
    codes, uniq = pd.factorize(d[col].astype(str), sort=False)
    C = len(uniq)
    y = d[ycol].to_numpy(float); p = d[pcol].to_numpy(float)
    S = np.bincount(codes, weights=y - p, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(20261228)
    idx = rng.integers(0, C, size=(2000, C))
    g = S[idx].sum(1) / N[idx].sum(1)
    return np.percentile(g, [2.5, 97.5]), (np.sum(g <= 0) + 1) / (len(g) + 1)
for col in ['game_id', 'sd']:
    ci, p = boot_gap(A, col); print('gap hit-ask', col, ci, 'p<=0', p)
    ci, p = boot_gap(A, col, 'won', 'p_B1_F2'); print('gap hit-B1F2', col, ci, 'p<=0', p)

# other arms
for name, mask, price_col, won_col in [
    ('B dog_no_favcushion', (~df['is_fav']) & (df['na'] >= 0.85) & (df['na'] <= 0.95) & df['has_close'], df['na'], (df['result'] == 'no')),
    ('C fav_no_bigline', df['is_fav'] & (df['na'] >= 0.85) & (df['na'] <= 0.95) & (df['line'] > df['main_spread']) & df['has_close'], df['na'], (df['result'] == 'no')),
    ('A_inv fav_no_cheap', df['is_fav'] & (df['na'] >= 0.05) & (df['na'] <= 0.15) & (df['line'] < df['main_spread']) & df['has_close'], df['na'], (df['result'] == 'no')),
    ('near_main fav all', df['is_fav'] & ((df['line'] - df['main_spread']).abs() <= 1.5) & df['has_close'], None, None),
]:
    sub = df[mask].copy()
    if price_col is not None:
        sub['won'] = won_col.astype(float)
        sub['price'] = price_col
        fee = np.ceil(0.07 * sub['price'] * (1 - sub['price']) * 100 - 1e-12) / 100.0
        sub['pnl'] = np.where(sub['won'] > 0, 1 - sub['price'], -sub['price']) - fee
        sub['cost'] = sub['price'] + fee
        print(name, 'n', len(sub), 'games', sub['game_id'].nunique(), 'hit', round(sub['won'].mean(), 4),
              'avg price', round(sub['price'].mean(), 4), 'ROI', round(sub['pnl'].sum() / sub['cost'].sum(), 4))
    else:
        for side, ycol in [('yes', df.loc[mask, 'result'] == 'yes'), ('no', df.loc[mask, 'result'] == 'no')]:
            print(name, side, 'n', len(sub), 'hit', round(ycol.mean(), 4))
