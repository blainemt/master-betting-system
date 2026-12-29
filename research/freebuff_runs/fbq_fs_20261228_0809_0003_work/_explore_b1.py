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
h['mar'] = h['home_score'] - h['away_score']; h['resid'] = h['mar'] + h['home_spread']
print(h['resid'].describe(percentiles=[.01,.05,.5,.95,.99]).to_string())

def fit_t_fixed_df(y, dfv):
    def nll(th):
        sig = math.exp(np.clip(float(th), -5, 5)); z = y / sig
        return np.sum(math.log(sig) + 0.5 * (dfv + 1) * np.log1p(z * z / dfv))
    r = optimize.minimize_scalar(nll, bounds=(0.5, 4.0), method='bounded')
    return math.exp(r.x)
def fit_t_free(y):
    def nll(th):
        sig = math.exp(np.clip(th[0], -5, 5)); dfv = 2 + math.exp(np.clip(th[1], -3, 5)); z = y / sig
        return np.sum(th[0] + 0.5 * (dfv + 1) * np.log1p(z * z / dfv))
    r = optimize.minimize(nll, [math.log(11.0), math.log(4.0)], method='Nelder-Mead', options={'maxiter': 2000})
    return math.exp(r.x[0]), 2 + math.exp(r.x[1])

for tr_years, te_year, name in [([2024], 2025, 'F1'), ([2024, 2025], 2026, 'F2')]:
    tr = h.loc[h['season'].isin(tr_years), 'resid'].to_numpy(float)
    te = h.loc[h['season'] == te_year].copy()
    sd = tr.std()
    sig_free, df_free = fit_t_free(tr)
    specs = {}
    specs['normal'] = lambda t: stats.norm.sf(t / sd)
    specs['t_free'] = lambda t: stats.t.sf(t / sig_free, df_free)
    for dfv in [3, 4, 5, 6, 8]:
        s = fit_t_fixed_df(tr, dfv)
        specs[f't_df{dfv}'] = (lambda s=s, dfv=dfv: (lambda t: stats.t.sf(t / s, dfv)))()
    # empirical cdf
    ts = np.sort(tr); n=len(ts)
    specs['empirical'] = lambda t: np.searchsorted(ts, t, side='left') / n
    print('\n', name, 'sd', round(sd,2), 't_free', round(sig_free,2), round(df_free,2))
    for sname, fn in specs.items():
        # evaluate at favorite alt lines
        ps, hs = [], []
        for r in te.itertuples(index=False):
            M = abs(r.home_spread); home_fav = r.home_spread < 0
            for L in np.arange(1.5, M + 20, 1.0):
                if home_fav:
                    th = L + r.home_spread; p = float(fn(th)); hit = 1.0 if r.mar > L else 0.0
                else:
                    # P(r < home_spread - L)
                    th = r.home_spread - L
                    if sname == 'empirical':
                        p = float(np.searchsorted(ts, th, side='right')) / n
                    else:
                        p = float(fn(-th))  # F(th) = sf(-th) for symmetric
                    hit = 1.0 if -r.mar > L else 0.0
                ps.append(p); hs.append(hit)
        ps = np.array(ps); hs = np.array(hs)
        band = (ps >= 0.85) & (ps < 0.95)
        b = (ps >= 0.80) & (ps < 0.85)
        hi = (ps >= 0.95) & (ps < 0.975)
        print(f'  {sname}: 85-95 n={band.sum()} hit={hs[band].mean():.4f} p={ps[band].mean():.4f} gap={hs[band].mean()-ps[band].mean():+.4f} | 80-85 gap={hs[b].mean()-ps[b].mean():+.4f} | 95-97.5 gap={hs[hi].mean()-ps[hi].mean():+.4f}')
