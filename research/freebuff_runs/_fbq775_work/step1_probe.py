#!/usr/bin/env python3
import importlib.util, json, time, sys
from pathlib import Path
import numpy as np, pandas as pd

HERE = Path('/workspace/master-betting/research/freebuff_runs')
P_PATH = HERE / 'fbq658_fbq631_c1_same_team_star1_star2_usage_cannibalization_opposite_pairs.py'
spec = importlib.util.spec_from_file_location('P', str(P_PATH))
P = importlib.util.module_from_spec(spec); spec.loader.exec_module(P)
F550 = P.F550
t0=time.time()
def log(m): print(f'[{time.time()-t0:6.1f}s] {m}', flush=True)

b = pd.read_pickle(HERE / 'fbq491_work/box_all.pkl')
pg = b.rename(columns={'season_label':'season'}).copy()
pg['gid']=pg['gid'].astype(str); pg['pid']=pg['pid'].astype(str)
pg['date_et']=pg['date_et'].astype(str).str[:10]
pg['date_ord']=pd.to_datetime(pg['date_et'], errors='coerce').map(lambda d: d.toordinal() if pd.notna(d) else np.nan)
pg['team']=pg['team'].map(F550.norm_team); pg['opp']=pg['opp'].map(F550.norm_team)
pg['played']=((pg['dnp']==0)&(pd.to_numeric(pg['min'],errors='coerce').fillna(0)>0)).astype(int)
name = pg['name'].fillna('') if 'name' in pg else pd.Series('', index=pg.index)
nk = pg['nk'].fillna('') if 'nk' in pg else pd.Series('', index=pg.index)
pg['nn'] = [nk.iloc[i] if str(nk.iloc[i]).strip() else F550.norm_name(name.iloc[i]) for i in range(len(pg))]

# team games
played = pg[pg['played']==1].copy()
g = played.groupby(['gid','team'], as_index=False).agg(
    season=('season','first'), date_et=('date_et','first'), date_ord=('date_ord','first'),
    opp=('opp','first'), pts=('pts','sum'), fga=('fga','sum'), fta=('fta','sum'),
    tov=('tov','sum'), oreb=('oreb','sum'), tmin=('min','sum'), fgm=('fgm','sum'),
    tpm=('tpm','sum'), pm=('pm','sum'))
bench = played[played['starter']==0].groupby(['gid','team']).agg(
    bench_min=('min','sum'), bench_pts=('pts','sum'), bench_pm=('pm','sum')).reset_index()
starter = played[played['starter']==1].groupby(['gid','team']).agg(
    starter_min=('min','sum')).reset_index()
g = g.merge(bench, on=['gid','team'], how='left').merge(starter, on=['gid','team'], how='left')
for c in ['bench_min','bench_pts','bench_pm','starter_min']: g[c]=g[c].fillna(0.0)
pts_map={(str(r.gid),str(r.team)):float(r.pts) for r in g.itertuples(index=False)}
g['opp_pts']=[pts_map.get((str(r.gid),str(r.opp)), np.nan) for r in g.itertuples(index=False)]
g['poss']=g['fga']+0.44*g['fta']+g['tov']-g['oreb']
g['pace_est']=(240.0*g['poss']/g['tmin'].replace(0,np.nan)).clip(80,135).fillna(100.0)
g['bench_share']=g['bench_min']/g['tmin'].replace(0,np.nan)
g['bench_pts_share']=g['bench_pts']/g['pts'].replace(0,np.nan)
g['bench_pm48']=(g['bench_pm']/g['bench_min'].replace(0,np.nan)*48.0)
g['margin']=g['pts']-g['opp_pts']
g['blowout']=(g['margin'].abs()>=15).astype(int)
log(f'team rows {len(g)} seasons {g.season.value_counts().to_dict()}')
idx = P.build_box_index(pg, g)
idx['tg_ext']=g
log(f'box index built; play rows {len(idx["play"])}')

# PBP intervals
idx['pbp_intervals'] = P.parse_pbp_intervals(pg)
gids = sorted({k[0] for k in idx['pbp_intervals']})
log(f'PBP intervals keys={len(idx["pbp_intervals"])} games={len(gids)}')

# hist panel
frames, audit = P.load_hist_panel(idx)
log(f'hist audit all={audit["all"]}')
for mk in ('pts','ast'):
    df=frames[mk]
    log(f'{mk}: rows={len(df)} cols={len(df.columns)} seasons={df.season.value_counts().to_dict()} daterange={df.date.min()}..{df.date.max()}')
    log(f'{mk} sample cols {df.columns.tolist()[:40]}')
    print(df.head(2).to_string()[:1200])

f3obj = P.build_f3(idx)
log(f'F3 coverage {json.dumps(f3obj["coverage"], default=str)[:800]}')
for mk in ('pts','ast','all'):
    df=f3obj['frames'][mk]
    log(f'F3 {mk}: rows={len(df)} games={df.gid.nunique() if len(df) else 0} dates={df.date.nunique() if len(df) else 0} daterange={(df.date.min() if len(df) else None)}..{(df.date.max() if len(df) else None)}')
    if len(df): print(df.columns.tolist())
