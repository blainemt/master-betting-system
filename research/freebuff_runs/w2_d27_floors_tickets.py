#!/usr/bin/env python3
"""W2-D27: Build compact cross-game ticket pools (one leg per game, one per player) for Agent37 sim."""
import numpy as np, pandas as pd
from pathlib import Path
ROOT = Path('/workspace/master-betting')
WORK = ROOT/'research/freebuff_runs/w2_d27_floors_work'

def band(a):
    return pd.cut(a, [0.7999, 0.85, 0.90, 0.95, 0.96], labels=['80-85','85-90','90-95','95-96']).astype(str)

# F3 primary
f3 = pd.read_parquet(WORK/'f3_yes_panel.parquet')
f3['band'] = band(f3['ask'])
f3 = f3[f3['band'].isin(['85-90','90-95'])].copy()
f3['split'] = np.where(f3['slate_date'] <= '2026-12-12', 'train', 'test')
nba_rl = (f3['n_prior'] >= 5) & (f3['starter_rate'] >= 0.7) & (f3['min_mean'] >= 22) & (f3['min_cv'] <= 0.40) & (f3['inj_out'] == 0)
nhl_rl = (f3['is_g'] == 0) & (f3['n_prior'] >= 5) & (f3['min_mean'] >= 15.0) & (f3['min_cv'] <= 0.35)
f3['role_locked'] = np.where(f3['sport'] == 'NBA', nba_rl, np.where(f3['sport'] == 'NHL', nhl_rl, False))
f3['floor_far'] = ((f3['z'] <= -0.8) | (f3['prior_over_rate'] >= 0.85)).fillna(False)
f3['entity'] = f3['player'].fillna(f3['ticker'])
f3['ticker_key'] = f3['ticker']

# Extra secondary real Kalshi
ex = pd.read_parquet(WORK/'extra_kalshi_panel.parquet')
ex = ex[ex['band'].isin(['85-90','90-95'])].copy()
ex['split'] = np.where(ex['slate_date'] <= '2026-12-12', 'train', 'test')
ex['role_locked'] = False
la_nba = (ex['source'] == 'legs_all') & (ex['sport'] == 'NBA')
ex.loc[la_nba, 'role_locked'] = ((ex.loc[la_nba,'n_prior'] >= 5) & (ex.loc[la_nba,'l5_min'] >= 22) &
                                 (ex.loc[la_nba,'season_min'] >= 20) & (ex.loc[la_nba,'l10_reach'] >= 0.8))
ex['ticker_key'] = ex['ticker']

pools = []
def add_pool(name, df, source):
    d = df.copy()
    d = d.drop_duplicates(subset=['ticker_key'])
    if len(d) == 0:
        return
    for split in ['test', 'all']:
        sub = d if split == 'all' else d[d['split'] == 'test']
        if len(sub) == 0:
            continue
        out = pd.DataFrame({
            'pool': name, 'split': split, 'source': source, 'sport': sub['sport'].str.upper(),
            'slate_date': sub['slate_date'], 'game_key': sub['game_key'].astype(str),
            'ticker': sub['ticker_key'].astype(str), 'entity': sub['entity'].astype(str),
            'ask': pd.to_numeric(sub['ask'], errors='coerce'),
            'hit': pd.to_numeric(sub['hit'], errors='coerce').fillna(0).astype(int),
        })
        out = out.dropna(subset=['ask'])
        out = out[(out['ask'] > 0) & (out['ask'] <= 1)]
        if len(out) > 0:
            pools.append(out)

f3n = f3[f3['sport'] == 'NBA']
add_pool('f3_nba_all_8595', f3n, 'f3_kalshi')
add_pool('f3_nba_all_8590', f3n[f3n['band'] == '85-90'], 'f3_kalshi')
add_pool('f3_nba_all_9095', f3n[f3n['band'] == '90-95'], 'f3_kalshi')
add_pool('f3_nba_role_8595', f3n[f3n['role_locked']], 'f3_kalshi')
add_pool('f3_nba_role_8590', f3n[f3n['role_locked'] & (f3n['band'] == '85-90')], 'f3_kalshi')
add_pool('f3_nba_role_9095', f3n[f3n['role_locked'] & (f3n['band'] == '90-95')], 'f3_kalshi')
add_pool('f3_nba_floorfar_8595', f3n[f3n['floor_far']], 'f3_kalshi')
reb = f3n[f3n['series'] == 'KXNBAREB']
add_pool('f3_nbareb_35_45_8590', reb[(reb['line'] >= 3.5) & (reb['line'] <= 4.5) & (reb['band'] == '85-90')], 'f3_kalshi')
add_pool('f3_nbareb_35_45_8590_role', reb[(reb['line'] >= 3.5) & (reb['line'] <= 4.5) & (reb['band'] == '85-90') & reb['role_locked']], 'f3_kalshi')
add_pool('f3_nbareb_line15_8590', reb[(reb['line'] >= 0.5) & (reb['line'] <= 1.5) & (reb['band'] == '85-90')], 'f3_kalshi')
add_pool('f3_nhl_yes_8595', f3[f3['sport'] == 'NHL'], 'f3_kalshi')

exc = ex[(ex['source'] == 'combo_legs') & (ex['sport'] == 'NBA') & (ex['is_prot'] == 0)]
add_pool('ex_combo_nba_8595', exc, 'combo_kalshi')
add_pool('ex_combo_nba_8590', exc[exc['band'] == '85-90'], 'combo_kalshi')
add_pool('ex_combo_nba_9095', exc[exc['band'] == '90-95'], 'combo_kalshi')
exl = ex[(ex['source'] == 'legs_all') & (ex['sport'] == 'NBA') & (ex['is_prot'] == 0)]
add_pool('ex_legsall_nba_all_8595', exl, 'legsall_kalshi')
add_pool('ex_legsall_nba_role_8595', exl[exl['role_locked']], 'legsall_kalshi')
add_pool('ex_legsall_nba_prot_8595', ex[(ex['source'] == 'legs_all') & (ex['sport'] == 'NBA') & (ex['is_prot'] == 1)], 'legsall_kalshi')
exf = ex[(ex['source'] == 'forward_legs') & (ex['sport'] == 'NBA')]
add_pool('ex_forward_nba_all_8595', exf, 'forward_kalshi')
fwr = exf[exf['base_market'] == 'KXNBAREB']
add_pool('ex_forward_nbareb_35_45_8590', fwr[(fwr['line'] >= 3.5) & (fwr['line'] <= 4.5) & (fwr['band'] == '85-90')], 'forward_kalshi')

pool_df = pd.concat(pools, ignore_index=True)
out_path = ROOT/'research/freebuff_runs/w2_d27_floors_ticket_pools.csv'
pool_df.to_csv(out_path, index=False)
print('saved', out_path, 'rows', len(pool_df), 'size_kb', round(out_path.stat().st_size/1024, 1))
print(pool_df.groupby(['pool','split']).agg(n=('hit','size'),games=('game_key','nunique'),
      dates=('slate_date','nunique'),ask=('ask','mean'),hit=('hit','mean')).round(3).to_string())
