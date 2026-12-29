#!/usr/bin/env python3
"""v3 starter features = v2 + bullpen fatigue (last 3 days) + manager-hook tendency, all as-of (dates strictly before the game).
Bullpen fatigue (starter's own team): relief pitches and relievers used on D-1, D-2..D-1, D-3..D-1; relievers who pitched on
both D-1 and D-2; heavy-use relievers (25+ pitches on D-1). Hook tendency (team-season to date, plus previous season):
starter outs per start, share of starts pulled before 15 outs, share pulled under 85 pitches, mean pitches at removal when allowing <= 2 runs,
and share of starts with 3rd time through the order (BF >= 19). Writes data/features/starters_v3.parquet."""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from asof_common import D, games, load, asof_merge
st = pd.read_parquet(f'{D}/features/starters_v2.parquet'); st['date'] = pd.to_datetime(st.date)
g = games(); bp = load('box_pit').merge(g[['game_pk', 'date', 'season']], on='game_pk')
for c in ['numberOfPitches', 'outs', 'battersFaced', 'runs']: bp[c] = pd.to_numeric(bp[c], errors='coerce').fillna(0)
rp = bp[bp.is_starter != 1]
# daily team relief usage
day = rp.groupby(['team_id', 'date']).agg(rp_pit=('numberOfPitches', 'sum'), rp_n=('player_id', 'nunique'), rp_heavy=('numberOfPitches', lambda s: int((s >= 25).sum()))).reset_index()
ind = rp.groupby(['team_id', 'player_id', 'date']).size().reset_index()[['team_id', 'player_id', 'date']]
def window(lo, hi):   # sums over dates in [D-hi, D-lo]
    out = []
    for k in range(lo, hi + 1):
        x = day.copy(); x['date'] = x.date + pd.Timedelta(days=k); out.append(x)
    return pd.concat(out).groupby(['team_id', 'date'])[['rp_pit', 'rp_n', 'rp_heavy']].sum().reset_index()
for lo, hi, nm in [(1, 1, 'd1'), (1, 2, 'd2'), (1, 3, 'd3')]:
    w = window(lo, hi).rename(columns={'rp_pit': f'bp_pit_{nm}', 'rp_n': f'bp_used_{nm}', 'rp_heavy': f'bp_heavy_{nm}'})
    st = st.merge(w, on=['team_id', 'date'], how='left')
# relievers who pitched both D-1 and D-2 (back-to-back -> often unavailable)
a = ind.copy(); a['date'] = a.date + pd.Timedelta(days=1); b = ind.copy(); b['date'] = b.date + pd.Timedelta(days=2)
b2b = a.merge(b, on=['team_id', 'player_id', 'date']).groupby(['team_id', 'date']).size().rename('bp_b2b').reset_index()
st = st.merge(b2b, on=['team_id', 'date'], how='left')
FAT = [c for c in st.columns if c.startswith('bp_')]; st[FAT] = st[FAT].fillna(0)
# hook tendency, team-season to date (as of the day before) and previous team-season
sp = bp[bp.is_starter == 1].copy()
sp['short'] = (sp.outs < 15).astype(int); sp['quick'] = ((sp.numberOfPitches < 85) & (sp.runs <= 2)).astype(int); sp['tto3'] = (sp.battersFaced >= 19).astype(int)
sp['clean'] = (sp.runs <= 2).astype(int); sp['clean_pit'] = sp.numberOfPitches * sp.clean; sp['one'] = 1
HC = ['outs', 'numberOfPitches', 'short', 'quick', 'tto3', 'clean', 'clean_pit', 'one']
st = asof_merge(st, sp[['team_id', 'season', 'date'] + HC], ['team_id', 'season'], HC, suffix='_hk')
prev = sp.groupby(['team_id', 'season'])[HC].sum().reset_index(); prev['season'] += 1
st = st.merge(prev.rename(columns={c: c + '_hp' for c in HC}), on=['team_id', 'season'], how='left')
L = sp.groupby('season')[HC].sum(); Lp = L.shift(1).fillna(L.iloc[0]); lg = lambda c: st.season.map(Lp[c] / Lp.one)
def shr(n, d, prior, m): return (n.fillna(0) + m * prior) / (d.fillna(0) + m)
for c, nm in [('outs', 'hook_outs'), ('short', 'hook_short'), ('quick', 'hook_quick'), ('tto3', 'hook_tto3')]:
    prior = shr(st[c + '_hp'], st.one_hp, lg(c), 30)
    st[nm + '_prev'] = prior; st[nm] = shr(st[c + '_hk'], st.one_hk, prior, 15)
st['hook_clean_pit'] = shr(st.clean_pit_hk, st.clean_hk, shr(st.clean_pit_hp, st.clean_hp, st.season.map(Lp.clean_pit / Lp.clean), 20), 10)
st['hook_x_fatigue'] = st.hook_outs * st.bp_pit_d3 / 100
NEW = FAT + ['hook_outs', 'hook_outs_prev', 'hook_short', 'hook_short_prev', 'hook_quick', 'hook_quick_prev', 'hook_tto3', 'hook_tto3_prev', 'hook_clean_pit', 'hook_x_fatigue']
base = pd.read_parquet(f'{D}/features/starters_v2.parquet').columns.tolist()
st[base + NEW].to_parquet(f'{D}/features/starters_v3.parquet', compression='zstd', index=False)
print('rows', len(st), 'new', NEW); print(st.groupby('season')[['bp_pit_d3', 'bp_b2b', 'hook_outs', 'hook_quick']].mean().round(3).to_string())
print('corr with y_outs:', st[NEW + ['y_outs']].corr()['y_outs'].round(3).drop('y_outs').to_dict())
