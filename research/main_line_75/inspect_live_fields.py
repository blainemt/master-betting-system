import json, pandas as pd
from pathlib import Path

# 1. Inspect nba_2026-12-30.json player record keys
nba_p = json.loads(Path('/workspace/master-betting/data/predictions/nba_2026-12-30.json').read_text())
p0_k = next(iter(nba_p['players']))
p0 = nba_p['players'][p0_k]
print('NBA pred player keys:', list(p0.keys()))
print('NBA pred markets:', list((p0.get('markets') or {}).keys()))
m0_k = next(iter(p0['markets']))
m0 = p0['markets'][m0_k]
print('NBA pred market[0] keys:', [k for k in m0.keys() if k != 'pmf'])

# 2. Inspect latest_pool.json legs
pool = json.loads(Path('/workspace/master-betting/data/prewarm_pool/latest_pool.json').read_text())
legs = pool if isinstance(pool, list) else (pool.get('legs') or pool.get('pool') or [])
print('latest_pool legs:', len(legs))
if legs:
    print('leg0 keys:', list(legs[0].keys())[:25])
    sports = {}
    for l in legs:
        sp = str(l.get('sport') or l.get('series') or '')
        sports[sp] = sports.get(sp, 0) + 1
    print('pool breakdown:', dict(sorted(sports.items(), key=lambda x: -x[1])[:12]))

# 3. Inspect ncaab_team_legs_separate.json
ncaab_p = json.loads(Path('/workspace/master-betting/data/prewarm_pool/ncaab_team_legs_separate.json').read_text())
nlegs = ncaab_p if isinstance(ncaab_p, list) else (ncaab_p.get('legs') or ncaab_p.get('pool') or [])
print('ncaab_team_legs:', len(nlegs))
if nlegs:
    print('ncaab leg0 keys:', list(nlegs[0].keys())[:20])
    print('ncaab sample tickers:', [l.get('ticker') for l in nlegs[:5]])

# 4. Inspect batch22 oos_predictions.parquet cols
b22 = pd.read_parquet('/workspace/master-betting/research/runpod_gpu/batch22_out/oos_predictions.parquet')
print('batch22 oos cols:', list(b22.columns)[:25], 'rows:', len(b22))
