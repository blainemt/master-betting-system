"""Frozen round 80 sensitivity arena-contrast replay; completed seasons 2021–25 only."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import pearsonr

P = Path(__file__).resolve().parent
x = pd.read_csv(P.parent / 'round_4/nhl_2021_2025_slice.csv.gz', dtype={'gid': str})
assert x.season.between(2021, 2025).all()
assert not x.duplicated(['gid', 'team']).any()
x = x[(x.neutral_site_verified == 0) & x.hits.notna() & x.team.notna() & x.arena.notna() & x.venue.notna() & x.game_date.notna()].copy()
valid = x.groupby('gid').side.agg(lambda s: sorted(s.tolist()) == ['away', 'home'])
x = x[x.gid.isin(valid[valid].index)].copy()
# Fixed team-season/side residuals: full season is retrospective outcome definition.
g = x.groupby(['season', 'team']).hits
x['n_side'] = g.transform('size')
x['residual'] = x.hits - g.transform('mean')
x = x[x.n_side >= 20]
h = x[x.side == 'home'][['gid', 'season', 'arena', 'venue', 'game_date', 'residual']].rename(columns={'residual':'home_res'})
a = x[x.side == 'away'][['gid', 'residual']].rename(columns={'residual':'away_res'})
z = h.merge(a, on='gid', validate='one_to_one')
z['contrast'] = z.home_res - z.away_res
z['contrast'] = z['contrast'] - z.groupby('season')['contrast'].transform('mean')
assert not z.gid.duplicated().any()
results=[]
rg = np.random.default_rng(800081)
for year in [2024, 2025]:
    tr = z[z.season < year].copy()
    modes = (tr.groupby(['arena','venue']).size().reset_index(name='n')
             .sort_values(['arena','n','venue'], ascending=[True,False,True])
             .drop_duplicates('arena')[['arena','venue']])
    train = tr.merge(modes, on=['arena','venue'], validate='many_to_one')
    ev = z[z.season == year].merge(modes, on=['arena','venue'], validate='many_to_one')
    annual = train.groupby(['arena','season']).contrast.agg(['mean','size']).reset_index()
    annual = annual[annual['size'] >= 10]
    idx = annual.groupby('arena')['mean'].agg(['mean','size']).reset_index().rename(columns={'mean':'index','size':'years'})
    idx = idx[idx.years >= 2]
    future = ev.groupby('arena').contrast.agg(['mean','size']).reset_index().rename(columns={'mean':'outcome','size':'games'})
    future = future[future.games >= 10]
    d = idx.merge(future,on='arena',validate='one_to_one').sort_values('arena')
    d.to_csv(P / f'arena_v2_{year}.csv', index=False, float_format='%.9f')
    rec = {'season':year,'arenas':len(d),'games':int(d.games.sum()),'all_evaluation_games':int((z.season==year).sum()),'train_games':len(train)}
    if len(d)<20:
        rec['verdict']='NEEDS_DATA';results.append(rec);continue
    v=d['index'].to_numpy(); w=d['outcome'].to_numpy()
    corr=float(pearsonr(v,w).statistic); slope=float(np.polyfit(v,w,1)[0])
    null=np.array([np.corrcoef(v,rg.permutation(w))[0,1] for _ in range(9999)])
    p=float((1+np.count_nonzero(np.abs(null)>=abs(corr)))/10000)
    boot=[]
    for _ in range(5000):
        inds=rg.integers(0,len(v),len(v)); vv=v[inds];ww=w[inds]
        if np.std(vv)>0 and np.std(ww)>0: boot.append(np.corrcoef(vv,ww)[0,1])
    rec.update(correlation=corr,slope=slope,p_two_sided=p,arena_bootstrap_ci95=np.quantile(boot,[.025,.975]).tolist(),bootstrap_draws=len(boot),verdict='pending_family')
    results.append(rec)
complete=[r for r in results if 'p_two_sided' in r]
m=2
if len(complete)==m:
    ordered=sorted(complete,key=lambda r:r['p_two_sided'])
    for label,factor in [('BH',1),('BY',1.5)]:
        q=np.minimum.accumulate(np.array([r['p_two_sided']*m*factor/(i+1) for i,r in enumerate(ordered)])[::-1])[::-1]
        for row,val in zip(ordered,q):row[label+'_q']=float(min(1,val))
    passed=results[0]['correlation']>0 and results[1]['correlation']>0 and results[1]['BY_q']<.10 and results[1]['arena_bootstrap_ci95'][0]>0
    verdict='DEVELOPMENTAL_LEAD' if passed else 'NOT_GO'
else: verdict='NEEDS_DATA'
(P/'results_v2.json').write_text(json.dumps({'local_family':m,'permutations_each':9999,'arena_bootstrap_draws':5000,'verdict':verdict,'seasons':results},indent=2)+'\n')
print(json.dumps({'verdict':verdict,'seasons':results},indent=2))
