import duckdb, pandas as pd, numpy as np, math
from scipy import stats, optimize
con = duckdb.connect(); con.execute("PRAGMA memory_limit='1200MB'")
h = con.execute("""
SELECT g.season AS season, g.game_id AS game_id, g.game_day AS game_day,
       g.home_score AS home_score, g.away_score AS away_score, c.home_spread AS home_spread
FROM read_parquet('data/cbb/games.parquet') g
JOIN read_parquet('data/cbb/closing_lines.parquet') c ON g.game_id=c.game_id
WHERE g.season BETWEEN 2024 AND 2026 AND g.final AND g.home_score IS NOT NULL AND c.home_spread IS NOT NULL
""").df()
h['mar'] = h['home_score'] - h['away_score']
h['resid'] = h['mar'] + h['home_spread']

def fit_t(y):
    def nll(th):
        sig = math.exp(th[0]); dfv = 2 + math.exp(th[1])
        z = y / sig
        return np.sum(th[0] + 0.5 * (dfv + 1) * np.log1p(z * z / dfv))
    r = optimize.minimize(nll, [math.log(11.0), math.log(6.0)], method='Nelder-Mead')
    return math.exp(r.x[0]), 2 + math.exp(r.x[1])

for tr_years, te_year, name in [([2024], 2025, 'F1'), ([2024, 2025], 2026, 'F2')]:
    tr = h.loc[h['season'].isin(tr_years), 'resid'].to_numpy(float)
    te = h.loc[h['season'] == te_year].copy()
    sig, dfv = fit_t(tr)
    print(name, 'sig', round(sig, 3), 'df', round(dfv, 2), 'n_te', len(te))
    rows = []
    for r in te.itertuples(index=False):
        M = abs(r.home_spread); home_fav = r.home_spread < 0
        for L in np.arange(1.5, M + 10, 1.0):
            if home_fav:
                p = stats.t.sf((L + r.home_spread) / sig, dfv)
                hit = 1.0 if r.mar > L else 0.0
            else:
                p = stats.t.cdf((r.home_spread - L) / sig, dfv)
                hit = 1.0 if -r.mar > L else 0.0
            rows.append((r.game_id, r.game_day, M, home_fav, L, p, hit))
    d = pd.DataFrame(rows, columns=['gid', 'date', 'M', 'home_fav', 'L', 'p', 'hit'])
    band = d[(d['p'] >= 0.85) & (d['p'] < 0.95)]
    print('  band n', len(band), 'games', band['gid'].nunique(), 'hit', round(band['hit'].mean(), 4),
          'mean p', round(band['p'].mean(), 4), 'gap', round(band['hit'].mean() - band['p'].mean(), 4))
    for m0 in [0, 8.5, 12.5]:
        b2 = band[band['M'] >= m0]
        print(f'   M>={m0}: n={len(b2)} hit={b2["hit"].mean():.4f} p={b2["p"].mean():.4f} gap={b2["hit"].mean()-b2["p"].mean():+.4f}')
    nm = d[(d['L'] - d['M']).abs() <= 1.5]
    print('  near-main lines: n', len(nm), 'hit', round(nm['hit'].mean(), 4), 'p', round(nm['p'].mean(), 4),
          'gap', round(nm['hit'].mean() - nm['p'].mean(), 4))
