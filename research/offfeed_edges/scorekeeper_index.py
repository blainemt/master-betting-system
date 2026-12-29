"""S1 scorekeeper (arena) generosity index, team-adjusted and shrunk (PREREG v1 S1). Data: NBA CDN play-by-play already on the box
(research/quirky_edges/raw/pbp, seasons 2022-23..2025-26; 2021-22 PBP isn't on the box). Factors per arena x stat x side (visitor/home):
  visitor factor = visitors' credited rate at this arena / those visitors' road rate - 1, centred so the league mean is 0
  home factor    = home team's rate at home / its own road rate - 1, centred (removes the generic home-crediting effect)
stats: ast = assisted share of made FGs; blk = blocked share of the OPPONENT's FGA (credited to this team); reb = player-credited
rebounds per available miss. Shrink: empirical Bayes (Poisson sampling variance vs between-arena variance).
S1v: PRIMARY (2022-23..2024-25) shrunk index vs 2025-26 raw factors -> r, one-sided p, BH over 3 stats (visitor side = confirmatory)."""
import pandas as pd, numpy as np, os, json, math
HERE = os.path.dirname(os.path.abspath(__file__)); P = '/workspace/master-betting/research/quirky_edges/raw/pbp'
SEAS = {2022: '2022-23', 2023: '2023-24', 2024: '2024-25', 2025: '2025-26'}
cache = os.path.join(HERE, 'data', 'nba_teamgame_credit.parquet')
if not os.path.exists(cache):
    out = []
    for y in SEAS:
        sd = pd.read_csv(f'{P}/shotdetail_{y}.csv', usecols=['GAME_ID', 'HTM', 'VTM']).drop_duplicates('GAME_ID').set_index('GAME_ID')
        d = pd.read_csv(f'{P}/cdnnba_{y}.csv', usecols=['gameId', 'actionType', 'isFieldGoal', 'shotResult', 'assistPersonId', 'blockPersonId', 'teamTricode', 'personId'], low_memory=False)
        d = d[d.gameId // 10000000 == 2].join(sd, on='gameId', how='inner')
        fg = d[d.isFieldGoal == 1].copy(); fg['made'] = fg.shotResult == 'Made'; fg['ast'] = fg.made & fg.assistPersonId.notna(); fg['blk'] = fg.blockPersonId.notna()
        g = fg.groupby(['gameId', 'teamTricode']).agg(fgm=('made', 'sum'), ast=('ast', 'sum'), fga=('made', 'size'), blk_against=('blk', 'sum')).reset_index()
        miss = fg[~fg.made].groupby('gameId').size().rename('g_fg_miss')
        reb = d[(d.actionType == 'rebound') & (d.personId.fillna(0) > 0)].groupby(['gameId', 'teamTricode']).size().rename('preb').reset_index()
        g = g.merge(reb, on=['gameId', 'teamTricode'], how='left').fillna({'preb': 0}).join(miss, on='gameId').join(sd, on='gameId')
        opp = g[['gameId', 'teamTricode', 'fga', 'blk_against']].rename(columns={'teamTricode': 'opp', 'fga': 'opp_fga', 'blk_against': 'blk'})
        g = g.merge(opp, on='gameId'); g = g[g.teamTricode != g.opp]
        g['season'] = y; g['arena'] = g.HTM; g['side'] = np.where(g.teamTricode == g.HTM, 'home', 'vis'); out.append(g)
    pd.concat(out).to_parquet(cache, index=False)
g = pd.read_parquet(cache)
STATS = {'ast': ('ast', 'fgm'), 'blk': ('blk', 'opp_fga'), 'reb': ('preb', 'g_fg_miss')}
def factors(df):
    rows = []
    for st, (n, dn) in STATS.items():
        road = df[df.side == 'vis'].groupby(['season', 'teamTricode']).apply(lambda x: x[n].sum() / x[dn].sum(), include_groups=False).rename('road_rate')
        x = df.join(road, on=['season', 'teamTricode']); x['exp'] = x[dn] * x.road_rate
        a = x.groupby(['arena', 'side']).agg(n=(n, 'sum'), e=('exp', 'sum')).reset_index()
        a['raw'] = a.n / a.e - 1
        for sd in ['vis', 'home']:
            m = a.side == sd; a.loc[m, 'raw'] -= np.average(a.loc[m, 'raw'], weights=a.loc[m, 'e'])
        a['v'] = 1 / a.e  # Poisson sampling variance of the ratio
        for sd in ['vis', 'home']:
            m = a.side == sd; vt = max(a.loc[m, 'raw'].var() - a.loc[m, 'v'].mean(), 0)
            a.loc[m, 'shrink'] = vt / (vt + a.loc[m, 'v']); a.loc[m, 'var_true'] = vt
        a['factor'] = a.raw * a.shrink; a['stat'] = st; rows.append(a)
    return pd.concat(rows)
prim = factors(g[g.season.isin([2022, 2023, 2024])]); oos = factors(g[g.season == 2025])
res = []
for st in STATS:
    for sd in ['vis', 'home']:
        p = prim[(prim.stat == st) & (prim.side == sd)].set_index('arena').factor; q = oos[(oos.stat == st) & (oos.side == sd)].set_index('arena').raw
        j = p.index.intersection(q.index); n = len(j)
        if p[j].std() == 0:  # shrinkage removed everything: no reliable between-arena signal in PRIMARY
            res.append(dict(test=f'S1v_{st}_{sd}', n=n, r=np.nan, p_one_sided=1.0, oos_slope=np.nan, sd_factor_pct=0.0)); continue
        r = np.corrcoef(p[j], q[j])[0, 1]
        z = np.arctanh(r) * math.sqrt(n - 3); pv = 0.5 * math.erfc(z / math.sqrt(2))
        slope = np.polyfit(p[j], q[j], 1)[0]
        res.append(dict(test=f'S1v_{st}_{sd}', n=n, r=round(r, 3), p_one_sided=pv, oos_slope=round(slope, 2), sd_factor_pct=round(100 * p.std(), 2)))
res = pd.DataFrame(res); conf = res.test.str.endswith('_vis')
pv = res.loc[conf, 'p_one_sided'].values; o = np.argsort(pv); q = np.empty(len(pv)); m = len(pv)
q[o] = np.minimum.accumulate((pv[o] * m / np.arange(1, m + 1))[::-1])[::-1]; res.loc[conf, 'q_bh'] = q
res.to_csv(os.path.join(HERE, 'results', 's1v_validation.csv'), index=False); print(res.to_string())
final = factors(g)  # all four seasons -> forward index
final[['stat', 'side', 'arena', 'n', 'e', 'raw', 'shrink', 'factor']].round(4).to_csv(os.path.join(HERE, 'data', 'arena_index.csv'), index=False)
print(final[final.side == 'vis'].pivot(index='arena', columns='stat', values='factor').round(3).sort_values('ast').to_string())
