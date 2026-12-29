import duckdb, pandas as pd, numpy as np, json, re, math
from difflib import SequenceMatcher
from scipy import stats, optimize
con = duckdb.connect(); con.execute("PRAGMA memory_limit='1200MB'")
qglob = 'research/model_continuous/quote_time_log/log/*.parquet'

# Historical calibration with cluster bootstrap
h = con.execute("""
SELECT g.season AS season, g.game_id AS game_id, g.game_day AS game_day,
 g.home_score AS home_score, g.away_score AS away_score, c.home_spread AS home_spread
FROM read_parquet('data/cbb/games.parquet') g
JOIN read_parquet('data/cbb/closing_lines.parquet') c ON g.game_id=c.game_id
WHERE g.season BETWEEN 2024 AND 2026 AND g.final AND g.home_score IS NOT NULL AND c.home_spread IS NOT NULL
""").df()
h['mar'] = h['home_score'] - h['away_score']; h['resid'] = h['mar'] + h['home_spread']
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
def boot_gap(d, col, pcol='p', ycol='hit', B=1000):
    codes, uniq = pd.factorize(d[col].astype(str), sort=False); C = len(uniq)
    diff = d[ycol].to_numpy(float) - d[pcol].to_numpy(float)
    S = np.bincount(codes, weights=diff, minlength=C); N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(20261228); idx = rng.integers(0, C, size=(B, C))
    g = S[idx].sum(1) / N[idx].sum(1)
    return np.percentile(g, [2.5, 97.5]), (np.sum(g <= 0) + 1) / (B + 1)
for tr_years, te_year, name in [([2024], 2025, 'F1'), ([2024, 2025], 2026, 'F2')]:
    tr = h.loc[h['season'].isin(tr_years), 'resid'].to_numpy(float)
    te = h.loc[h['season'] == te_year].copy()
    sig, dfv = fit_t(tr)
    rows = []
    for r in te.itertuples(index=False):
        M = abs(r.home_spread); home_fav = r.home_spread < 0
        for L in np.arange(1.5, M + 20, 1.0):
            if home_fav:
                p = stats.t.sf((L + r.home_spread) / sig, dfv); hit = 1.0 if r.mar > L else 0.0
            else:
                p = stats.t.cdf((r.home_spread - L) / sig, dfv); hit = 1.0 if -r.mar > L else 0.0
            rows.append((r.game_id, r.game_day, M, home_fav, L, p, hit))
    d = pd.DataFrame(rows, columns=['gid', 'date', 'M', 'home_fav', 'L', 'p', 'hit'])
    print('\n', name, 'sig', round(sig, 3), 'df', round(dfv, 2))
    band = d[(d['p'] >= 0.85) & (d['p'] < 0.95)]
    for c in ['gid', 'date']:
        ci, p = boot_gap(band, c)
        print('  85-95 band n', len(band), 'games', band['gid'].nunique(), 'hit', round(band['hit'].mean(), 4),
              'p', round(band['p'].mean(), 4), 'gap', round(band['hit'].mean() - band['p'].mean(), 4), c, 'CI', ci, 'p<=0', p)
    for label, lo, hi in [('80-85', 0.80, 0.85), ('95-97.5', 0.95, 0.975), ('97.5+', 0.975, 1.01)]:
        b = d[(d['p'] >= lo) & (d['p'] < hi)]
        print(f'  {label}: n={len(b)} hit={b["hit"].mean():.4f} p={b["p"].mean():.4f} gap={b["hit"].mean()-b["p"].mean():+.4f}')
    nm = d[(d['L'] - d['M']).abs() <= 1.5]
    print('  near-main: n', len(nm), 'hit', round(nm['hit'].mean(), 4), 'p', round(nm['p'].mean(), 4),
          'gap', round(nm['hit'].mean() - nm['p'].mean(), 4))
    # inverse of 85-95: NO on fav contract -> p_inv=1-p, hit_inv=1-hit
    bi = band.copy(); bi['p_inv'] = 1 - bi['p']; bi['hit_inv'] = 1 - bi['hit']
    print('  inverse NO (p 0.05-0.15): n', len(bi), 'hit', round(bi['hit_inv'].mean(), 4), 'p', round(bi['p_inv'].mean(), 4))
    # fav plus cushion: NO on dog wins by over L, dog yes p in (0.05,0.15)
    rows2 = []
    for r in te.itertuples(index=False):
        M = abs(r.home_spread); home_fav = r.home_spread < 0
        # dog team win by over L
        for L in np.arange(1.5, 20, 1.0):
            if home_fav:
                # dog is away: P(away wins by over L) = P(-home_margin > L) = P(r < home_spread - L)
                pdog = stats.t.cdf((r.home_spread - L) / sig, dfv); hitdog = 1.0 if -r.mar > L else 0.0
            else:
                # dog is home: P(home wins by over L) = P(home_margin > L) = P(r > L + home_spread)
                pdog = stats.t.sf((L + r.home_spread) / sig, dfv); hitdog = 1.0 if r.mar > L else 0.0
            rows2.append((r.game_id, r.game_day, M, L, 1 - pdog, 1 - hitdog))
    dd = pd.DataFrame(rows2, columns=['gid', 'date', 'M', 'L', 'p_no', 'hit_no'])
    bn = dd[(dd['p_no'] >= 0.85) & (dd['p_no'] < 0.95)]
    print('  dog NO fav+cushion 85-95: n', len(bn), 'hit', round(bn['hit_no'].mean(), 4), 'p', round(bn['p_no'].mean(), 4),
          'gap', round(bn['hit_no'].mean() - bn['p_no'].mean(), 4), 'M>=8.5 n', int((bn['M'] >= 8.5).sum()))
    # fav NO big line (p_fav in 0.05-0.15)
    rows3 = []
    for r in te.itertuples(index=False):
        M = abs(r.home_spread); home_fav = r.home_spread < 0
        for L in np.arange(max(1.5, M), M + 25, 1.0):
            if home_fav:
                pfav = stats.t.sf((L + r.home_spread) / sig, dfv); hitfav = 1.0 if r.mar > L else 0.0
            else:
                pfav = stats.t.cdf((r.home_spread - L) / sig, dfv); hitfav = 1.0 if -r.mar > L else 0.0
            rows3.append((r.game_id, r.game_day, M, L, 1 - pfav, 1 - hitfav))
    dr = pd.DataFrame(rows3, columns=['gid', 'date', 'M', 'L', 'p_no', 'hit_no'])
    br = dr[(dr['p_no'] >= 0.85) & (dr['p_no'] < 0.95) & (dr['L'] > dr['M'])]
    print('  fav NO bigline 85-95: n', len(br), 'hit', round(br['hit_no'].mean(), 4), 'p', round(br['p_no'].mean(), 4),
          'gap', round(br['hit_no'].mean() - br['p_no'].mean(), 4))

# F3 near-main ROI and inverse details
res = {}
with open('research/forward_tracker/results.jsonl') as f:
    for line in f:
        try: o = json.loads(line)
        except Exception: continue
        if o.get('status') == 'finalized' and o.get('result') in ('yes', 'no'):
            res[str(o['ticker'])] = o['result']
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
SELECT ticker, line, sub, gid, game_id, sd, minutes_to_tip mtt, yes_bid yb, yes_ask ya, no_bid nb, no_ask na, sp_y, sp_n,
 row_number() over (partition by ticker) r2 FROM base WHERE rn=1
"""
# fix: need filter r2=1 outside
q2 = f"SELECT * FROM ({q}) WHERE r2=1"
df = con.execute(q2).df()
df = df[(df.sp_y >= -1e-9) & (df.sp_y <= 0.05) & (df.sp_n >= -1e-9) & (df.sp_n <= 0.05)
        & (df.ya > 0) & (df.ya < 1) & (df.na > 0) & (df.na < 1)].copy()
df['result'] = df['ticker'].map(res)
df = df[df['result'].notna() & (df['sd'].astype(str) <= '2026-12-26')].copy()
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
val = df['team_margin'].notna() & df['team_side'].notna() & (df['actual_yes'] == df['kalshi_yes'])
df = df[val].copy()
df['is_fav'] = ((df['team_side'] == 'home') & (df['home_spread'] < 0)) | ((df['team_side'] == 'away') & (df['home_spread'] > 0))
df['main_spread'] = df['home_spread'].abs()

def eval_arm(sub, price_col, hit_col, label):
    sub = sub.copy(); sub['won'] = hit_col.astype(float); sub['price'] = price_col.astype(float)
    fee = np.ceil(0.07 * sub['price'] * (1 - sub['price']) * 100 - 1e-12) / 100.0
    pnl = np.where(sub['won'] > 0, 1 - sub['price'], -sub['price']) - fee
    cost = sub['price'] + fee
    print(label, 'n', len(sub), 'games', sub['game_id'].nunique(), 'hit', round(sub['won'].mean(), 4),
          'price', round(sub['price'].mean(), 4), 'gap', round(sub['won'].mean() - sub['price'].mean(), 4),
          'ROI', round(pnl.sum() / cost.sum(), 4))

fav_alt = df[df['is_fav'] & (df['line'] < df['main_spread'])]
eval_arm(fav_alt[(fav_alt.ya >= 0.85) & (fav_alt.ya <= 0.95)], fav_alt.loc[(fav_alt.ya >= 0.85) & (fav_alt.ya <= 0.95), 'ya'], fav_alt.loc[(fav_alt.ya >= 0.85) & (fav_alt.ya <= 0.95), 'kalshi_yes'], 'A 85-95')
eval_arm(fav_alt[(fav_alt.ya >= 0.80) & (fav_alt.ya < 0.85)], fav_alt.loc[(fav_alt.ya >= 0.80) & (fav_alt.ya < 0.85), 'ya'], fav_alt.loc[(fav_alt.ya >= 0.80) & (fav_alt.ya < 0.85), 'kalshi_yes'], 'near 80-85')
eval_arm(fav_alt[(fav_alt.ya > 0.95) & (fav_alt.ya < 1.0)], fav_alt.loc[(fav_alt.ya > 0.95) & (fav_alt.ya < 1.0), 'ya'], fav_alt.loc[(fav_alt.ya > 0.95) & (fav_alt.ya < 1.0), 'kalshi_yes'], 'near 95-100')
nm = df[df['is_fav'] & ((df['line'] - df['main_spread']).abs() <= 1.5)]
eval_arm(nm, nm['ya'], (nm['result'] == 'yes').astype(float), 'near-main fav YES')
eval_arm(nm, nm['na'], (nm['result'] == 'no').astype(float), 'near-main fav NO')
print('near-main price describe', nm[['ya','na']].describe().to_dict())
print('favorite alt lines main spread min', fav_alt['main_spread'].min(), 'M<11.5 rows', int((fav_alt['main_spread'] < 11.5).sum()))
print('rows by band ya 85-95 all teams:', int(((df.ya>=0.85)&(df.ya<=0.95)).sum()), 'of which fav alt', int(((df.ya>=0.85)&(df.ya<=0.95)&df.is_fav&(df.line<df.main_spread)).sum()))
