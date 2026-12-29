#!/usr/bin/env python3
"""Exp 168: scout-2026-12-02-144 NCAAB rest differential vs close. Prereg exp168_PREREG_scout144_cbb_rest.md. Read-only."""
import json, numpy as np, pandas as pd
ROOT = '/workspace/master-betting/data/cbb/'
g = pd.read_parquet(ROOT + 'games.parquet')
c = pd.read_parquet(ROOT + 'closing_lines.parquet')[['game_id', 'home_spread', 'home_spread_odds', 'away_spread_odds']]
g['d'] = g.start_utc.dt.tz_convert('America/New_York').dt.normalize().dt.tz_localize(None)
g = g[g.state != 'canceled'] if 'state' in g else g
# team-game long table (all games incl. scheduled past ones; only dates <= last final matter)
long = pd.concat([g[['game_id', 'season', 'd']].assign(team=g.home_id), g[['game_id', 'season', 'd']].assign(team=g.away_id)])
long = long.drop_duplicates(['game_id', 'team']).sort_values(['team', 'season', 'd'])
long['gap'] = long.groupby(['team', 'season']).d.diff().dt.days
gap = long.set_index(['game_id', 'team']).gap
g = g[g.final == True].merge(c, on='game_id', how='inner').dropna(subset=['home_spread', 'home_score', 'away_score'])
g['hgap'] = [gap.get((a, b)) for a, b in zip(g.game_id, g.home_id)]
g['agap'] = [gap.get((a, b)) for a, b in zip(g.game_id, g.away_id)]
g = g.dropna(subset=['hgap', 'agap'])
g['hmargin'] = g.home_score - g.away_score
g['hres'] = g.hmargin + g.home_spread  # >0 home covers

def am_to_dec(o):
    if o is None or not np.isfinite(o): o = -110
    return 1 + (100 / -o if o < 0 else o / 100)

def side_rows(mask_home, mask_away):
    """rows from the perspective of the 'side' team"""
    H = g[mask_home]; A = g[mask_away]
    r = pd.concat([
        pd.DataFrame({'d': H.d, 'season': H.season, 'res': H.hres, 'odds': H.home_spread_odds, 'loc': np.where(H.neutral, 'neutral', 'home')}),
        pd.DataFrame({'d': A.d, 'season': A.season, 'res': -A.hres, 'odds': A.away_spread_odds, 'loc': np.where(A.neutral, 'neutral', 'road')})])
    r = r[r.res != 0].copy()
    r['cover'] = (r.res > 0).astype(float)
    r['pnl'] = [(am_to_dec(o) - 1) if cv else -1.0 for o, cv in zip(r.odds, r.cover)]
    return r

def boot(r, col, B=4000, seed=168):
    if len(r) == 0: return None
    rng = np.random.default_rng(seed)
    days = r.d.values; ud = np.unique(days)
    grp = {k: v for k, v in r.groupby('d')[col]}
    sums = np.array([grp[k].sum() for k in ud]); ns = np.array([len(grp[k]) for k in ud])
    st = []
    for _ in range(B):
        i = rng.integers(0, len(ud), len(ud)); st.append(sums[i].sum() / ns[i].sum())
    return [round(float(np.percentile(st, 2.5)), 4), round(float(np.percentile(st, 97.5)), 4)]

def summ(r, label):
    return {'label': label, 'n': int(len(r)), 'n_days': int(r.d.nunique()) if len(r) else 0,
            'date_min': str(r.d.min().date()) if len(r) else None, 'date_max': str(r.d.max().date()) if len(r) else None,
            'cover': round(float(r.cover.mean()), 4) if len(r) else None, 'cover_ci': boot(r, 'cover'),
            'pnl_per_$': round(float(r.pnl.mean()), 4) if len(r) else None, 'pnl_ci': boot(r, 'pnl'),
            'resid_pts': round(float(r.res.mean()), 3) if len(r) else None, 'resid_ci': boot(r, 'res')}

FIT = g.season.isin([2024, 2025, 2026]); HO = g.season == 2027
out = {'exp': 168, 'hypothesis': 'scout-2026-12-02-144'}
def A(m, og=1): return side_rows(m & (g.hgap >= 3) & (g.agap == og), m & (g.agap >= 3) & (g.hgap == og))
out['A_fit'] = summ(A(FIT), 'A FIT pooled')
for s in [2024, 2025, 2026]: out[f'A_{s}'] = summ(A(g.season == s), f'A {s}')
out['A_holdout'] = summ(A(HO), 'A HOLDOUT 2027')
out['A_all_loc'] = {loc: summ(x, loc) for loc, x in A(FIT).groupby('loc')}
out['null_N_fit'] = summ(side_rows(FIT & (g.hgap >= 4) & (g.agap == 3), FIT & (g.agap >= 4) & (g.hgap == 3)), 'gap>=4 vs gap==3 FIT')
a1 = A(FIT); a2 = A(FIT, og=2)
out['split_opp2_fit'] = summ(a2, 'rested gap>=3 vs opp gap==2 FIT')
# difference bootstrap clustered by date
rng = np.random.default_rng(1168); both = pd.concat([a1.assign(k=1), a2.assign(k=2)]); ud = both.d.unique(); grp = dict(list(both.groupby('d')))
diffs = []
for _ in range(4000):
    s = pd.concat([grp[x] for x in rng.choice(ud, len(ud))])
    diffs.append(s[s.k == 1].cover.mean() - s[s.k == 2].cover.mean())
out['split_diff_fit'] = {'diff': round(float(a1.cover.mean() - a2.cover.mean()), 4), 'ci': [round(float(np.nanpercentile(diffs, 2.5)), 4), round(float(np.nanpercentile(diffs, 97.5)), 4)]}
json.dump(out, open('exp168_scout144_results.json', 'w'), indent=1, default=str)
print(json.dumps(out, indent=1, default=str))
