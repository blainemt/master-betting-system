"""Exp 172 B: scout-2026-11-28-15 NFL dog ML ROI by closing spread; discovery 2006-24 vs OOS 2025-26. Read-only."""
import pandas as pd, numpy as np, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
g = pd.read_csv(os.path.join(HERE, '../../data/_guardian_backfill/2026-11-30_allsports/nfl/games.csv'))
g = g.dropna(subset=['home_moneyline', 'away_moneyline', 'result', 'spread_line'])
g = g[g.season >= 2006]
g = g[g.home_moneyline != g.away_moneyline].copy()
def prof(ml, won, tie):
    p = np.where(ml > 0, ml / 100.0, 100.0 / np.abs(ml))
    return np.where(tie, 0.0, np.where(won, p, -1.0))
home_dog = g.home_moneyline > g.away_moneyline
dog_ml = np.where(home_dog, g.home_moneyline, g.away_moneyline); fav_ml = np.where(home_dog, g.away_moneyline, g.home_moneyline)
home_won = g.result > 0; tie = g.result == 0
dog_won = np.where(home_dog, home_won, ~home_won)
g['dog'] = prof(dog_ml, dog_won, tie); g['fav'] = prof(fav_ml, ~dog_won & ~tie, tie); g['abs_s'] = g.spread_line.abs()
rng = np.random.default_rng(1728)
def cell(x, col='dog'):
    v = x[col].values if col != 'FD' else (x.dog - x.fav).values
    n = len(v)
    if n < 10: return dict(n=n)
    idx = rng.integers(0, n, (4000, n)); bs = v[idx].mean(1)
    m = v.mean(); se = v.std(ddof=1) / np.sqrt(n)
    return dict(n=int(n), roi=round(float(m), 4), ci=[round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)], z=round(float(m / se), 2), seasons=f"{x.season.min()}-{x.season.max()}")
out = {}
for sl, x in (('DISCOVERY_2006_2024', g[g.season <= 2024]), ('OOS_2025_2026', g[g.season >= 2025]), ('OOS_2026_only', g[g.season == 2026])):
    out[sl] = dict(D_all=cell(x), D_le3=cell(x[x.abs_s <= 3]), D_3to7=cell(x[(x.abs_s > 3) & (x.abs_s <= 7)]), D_gt7=cell(x[x.abs_s > 7]),
                   PRIMARY_le7=cell(x[x.abs_s <= 7]), FAV_all=cell(x, 'fav'), FD=cell(x, 'FD'))
p = out['OOS_2025_2026']['PRIMARY_le7']
out['verdict'] = 'PASS' if (p['ci'][0] > 0 and p['z'] >= 3.75) else ('FAIL' if p['roi'] <= 0 else 'INCONCLUSIVE')
json.dump(out, open(os.path.join(HERE, 'exp172b_results.json'), 'w'), indent=1)
print(json.dumps(out, indent=1))
