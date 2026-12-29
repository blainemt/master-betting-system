#!/usr/bin/env python3
"""v2 starter features = v1 (starters.parquet) + Statcast form + confirmed-lineup K rate by hand + ump x weather.
All as-of: totals use only dates strictly before the game date (merge_asof, allow_exact_matches=False; rolling windows shifted).
'Confirmed lineup' = the opponent's actual starting nine from the box score (what is posted ~1-3 h before first pitch).
Writes data/features/starters_v2.parquet."""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from asof_common import D, SLOT_PA, games, sc, load, asof_merge
st = pd.read_parquet(f'{D}/features/starters.parquet'); st['date'] = pd.to_datetime(st.date)
g = games(); pg = sc('pg').rename(columns={'pitcher': 'player_id'}); bg = sc('bg').rename(columns={'batter': 'player_id'})
pg['season'] = pg.date.dt.year; bg['season'] = bg.date.dt.year
pg['vsum'] = pg.velo_fb.fillna(0); pg['vcnt'] = pg.velo_fb.notna().astype(int); pg['csw'] = pg.whiff + pg.called; pg['take'] = pg.pitches - pg.swing
G = ['fb', 'br', 'os']
C = ['pitches', 'whiff', 'swing', 'called', 'csw', 'inzone', 'oswing', 'pa', 'k', 'bb', 'vsum', 'vcnt', 'xwoba', 'wden', 'barrel', 'bbe', 'take'] + [f'{a}_{x}' for a in ('n', 'sw', 'wh', 'k') for x in G]
# league priors from previous season (first season falls back to itself)
L = pg.groupby('season')[C].sum(); Lp = L.shift(1).fillna(L.iloc[0]); lg = lambda col: st.season.map(Lp[col])
hand = pg.groupby('player_id').p_throws.agg(lambda s: s.mode().iat[0])
st['p_throws'] = st.player_id.map(hand).fillna('R')
# career + season-to-date Statcast totals (all appearances), as of the day before
st = asof_merge(st, pg, ['player_id'], C, suffix='_c'); st = asof_merge(st, pg, ['player_id', 'season'], C, suffix='_s')
def shr(num, den, prior, m): return (num.fillna(0) + m * prior) / (den.fillna(0) + m)
lw = lg('whiff') / lg('swing'); lc = lg('csw') / lg('pitches'); lk = lg('k') / lg('pa')
st['sc_whiff_c'] = shr(st.whiff_c, st.swing_c, lw, 300); st['sc_whiff_s'] = shr(st.whiff_s, st.swing_s, st.sc_whiff_c, 200)
st['sc_csw_c'] = shr(st.csw_c, st.pitches_c, lc, 600); st['sc_csw_s'] = shr(st.csw_s, st.pitches_s, st.sc_csw_c, 400)
st['sc_k_c'] = shr(st.k_c, st.pa_c, lk, 150); st['sc_k_s'] = shr(st.k_s, st.pa_s, st.sc_k_c, 100)
st['sc_zone_c'] = shr(st.inzone_c, st.pitches_c, lg('inzone') / lg('pitches'), 500)
st['sc_chase_c'] = shr(st.oswing_c, st.pitches_c - st.inzone_c, lg('oswing') / (lg('pitches') - lg('inzone')), 400)
st['sc_xwoba_c'] = shr(st.xwoba_c, st.wden_c, lg('xwoba') / lg('wden'), 200)
for x in G:
    st[f'sc_use_{x}_c'] = shr(st[f'n_{x}_c'], st.pitches_c, lg(f'n_{x}') / lg('pitches'), 300)
    st[f'sc_whiff_{x}_c'] = shr(st[f'wh_{x}_c'], st[f'sw_{x}_c'], lg(f'wh_{x}') / lg(f'sw_{x}'), 100)
    st[f'sc_kshare_{x}_c'] = shr(st[f'k_{x}_c'], st.pa_c, lg(f'k_{x}') / lg('pa'), 150)   # K per PA finished on this pitch group
st['velo_c'] = st.vsum_c / st.vcnt_c.replace(0, np.nan); st['velo_s'] = st.vsum_s / st.vcnt_s.replace(0, np.nan)
# rolling last-N starts (Statcast), shifted so the current start is excluded
ps = st[['game_pk', 'player_id', 'date']].merge(pg[['game_pk', 'player_id'] + C], on=['game_pk', 'player_id'], how='left').sort_values(['player_id', 'date', 'game_pk'])
gp = ps.groupby('player_id')
for n in (3, 5):
    R = gp[['whiff', 'swing', 'csw', 'pitches', 'k', 'pa', 'vsum', 'vcnt']].transform(lambda s, n=n: s.shift(1).rolling(n, min_periods=1).sum())
    ps[f'r{n}_whiff'] = R.whiff / R.swing.replace(0, np.nan); ps[f'r{n}_csw'] = R.csw / R.pitches.replace(0, np.nan)
    ps[f'r{n}_k'] = R.k / R.pa.replace(0, np.nan); ps[f'r{n}_velo'] = R.vsum / R.vcnt.replace(0, np.nan)
ps['velo_last'] = gp.vsum.shift(1) / gp.vcnt.shift(1).replace(0, np.nan)
ps['prev_d'] = gp.date.shift(1)
RC = [c for c in ps.columns if c.startswith('r3_') or c.startswith('r5_')] + ['velo_last']
ps.loc[ps.prev_d == ps.date, RC] = np.nan
st = st.merge(ps[['game_pk', 'player_id'] + RC], on=['game_pk', 'player_id'], how='left')
st['velo_trend_last'] = st.velo_last - st.velo_c; st['velo_trend_r3'] = st.r3_velo - st.velo_c; st['velo_trend_s'] = st.velo_s - st.velo_c
st['whiff_trend_r5'] = st.r5_whiff - st.sc_whiff_c; st['csw_trend_r5'] = st.r5_csw - st.sc_csw_c
# pitch-count leash: own max over last 5 starts, team's starter pitches per start season-to-date (manager hook)
bp = load('box_pit'); bp = bp[bp.is_starter == 1].merge(g[['game_pk', 'date', 'season']], on='game_pk')
bp['np'] = pd.to_numeric(bp.numberOfPitches, errors='coerce'); bp = bp.sort_values(['player_id', 'date', 'game_pk'])
bp['max5_pit'] = bp.groupby('player_id').np.transform(lambda s: s.shift(1).rolling(5, min_periods=1).max())
bp['n100_10'] = bp.groupby('player_id').np.transform(lambda s: (s.shift(1) >= 100).rolling(10, min_periods=1).mean())
st = st.merge(bp[['game_pk', 'player_id', 'max5_pit', 'n100_10']], on=['game_pk', 'player_id'], how='left')
bp['one'] = 1; st = asof_merge(st, bp[['team_id', 'season', 'date', 'np', 'one']], ['team_id', 'season'], ['np', 'one'], suffix='_team')
st['team_sp_pit_s'] = (st.np_team.fillna(0) + 5 * 90) / (st.one_team.fillna(0) + 5)
# confirmed lineup: opponent's actual starting nine, K rate / whiff / xwOBA vs this starter's hand (as of the day before)
bb = load('box_bat'); lu = bb[(bb.starter == 1) & bb.bat_order.notna()][['game_pk', 'team_id', 'player_id', 'bat_order']].copy()
lu['bat_order'] = pd.to_numeric(lu.bat_order, errors='coerce').clip(1, 9)
lu = lu.merge(st[['game_pk', 'opp_id', 'p_throws', 'date', 'season']].rename(columns={'opp_id': 'team_id'}), on=['game_pk', 'team_id'])
BC = ['pa', 'k', 'bb', 'whiff', 'swing', 'xwoba', 'wden']
bh = bg.rename(columns={'p_throws': 'p_throws'}); lu = asof_merge(lu, bh, ['player_id', 'p_throws'], BC, suffix='_h'); lu = asof_merge(lu, bh, ['player_id'], BC, suffix='_a')
LB = bg.groupby('season')[BC].sum(); LBp = LB.shift(1).fillna(LB.iloc[0])
blk = lu.season.map(LBp.k / LBp.pa); blw = lu.season.map(LBp.whiff / LBp.swing); blx = lu.season.map(LBp.xwoba / LBp.wden)
lu['k_a'] = shr(lu.k_a, lu.pa_a, blk, 200); lu['k_h'] = shr(lu.k_h, lu.pa_h, lu.k_a, 150)
lu['w_a'] = shr(lu.whiff_a, lu.swing_a, blw, 200); lu['w_h'] = shr(lu.whiff_h, lu.swing_h, lu.w_a, 150)
lu['x_a'] = shr(lu.xwoba_a, lu.wden_a, blx, 200); lu['x_h'] = shr(lu.xwoba_h, lu.wden_h, lu.x_a, 150)
stand = bg.groupby(['player_id', 'p_throws']).stand.agg(lambda s: s.mode().iat[0]).rename('stand').reset_index()
lu = lu.merge(stand, on=['player_id', 'p_throws'], how='left'); lu['plat_adv'] = (lu.stand.notna() & (lu.stand != lu.p_throws)).astype(int)
lu['w'] = lu.bat_order.map(SLOT_PA); lu['rookie'] = (lu.pa_a.fillna(0) < 100).astype(int)
agg = lu.assign(kw=lu.k_h * lu.w, ww=lu.w_h * lu.w, xw=lu.x_h * lu.w).groupby('game_pk').agg(W=('w', 'sum'), kw=('kw', 'sum'), ww=('ww', 'sum'), xw=('xw', 'sum'),
      lu_plat_adv=('plat_adv', 'sum'), lu_rookies=('rookie', 'sum'), lu_n=('w', 'size'))
agg['lu_k_vs_hand'] = agg.kw / agg.W; agg['lu_whiff_vs_hand'] = agg.ww / agg.W; agg['lu_xwoba_vs_hand'] = agg.xw / agg.W
# lineup is per (game, opp team): key by game_pk + opp side
lu_key = lu.groupby(['game_pk', 'team_id']).size().reset_index()[['game_pk', 'team_id']]
agg2 = lu.assign(kw=lu.k_h * lu.w, ww=lu.w_h * lu.w, xw=lu.x_h * lu.w).groupby(['game_pk', 'team_id']).agg(W=('w', 'sum'), kw=('kw', 'sum'), ww=('ww', 'sum'), xw=('xw', 'sum'),
      lu_plat_adv=('plat_adv', 'sum'), lu_rookies=('rookie', 'sum'), lu_n=('w', 'size')).reset_index()
agg2['lu_k_vs_hand'] = agg2.kw / agg2.W; agg2['lu_whiff_vs_hand'] = agg2.ww / agg2.W; agg2['lu_xwoba_vs_hand'] = agg2.xw / agg2.W
st = st.merge(agg2.rename(columns={'team_id': 'opp_id'})[['game_pk', 'opp_id', 'lu_k_vs_hand', 'lu_whiff_vs_hand', 'lu_xwoba_vs_hand', 'lu_plat_adv', 'lu_rookies']], on=['game_pk', 'opp_id'], how='left')
st['lu_k_x_pk'] = st.lu_k_vs_hand * st.sc_k_s   # log5-ish interaction
# ump x weather: ump called-strike rate on takes (Statcast), as of the day before, relative to league
gu = pg.groupby('game_pk')[['called', 'take']].sum().reset_index().merge(g[['game_pk', 'date', 'hp_ump_id']], on='game_pk')
st = st.merge(g[['game_pk', 'wind_out', 'wind_cross', 'roof', 'precip']], on='game_pk', how='left')
st = st.merge(g[['game_pk', 'hp_ump_id']], on='game_pk', how='left'); st = asof_merge(st, gu.dropna(subset=['hp_ump_id']), ['hp_ump_id'], ['called', 'take'], suffix='_u')
lct = (gu['called'].sum() / gu['take'].sum())
st['ump_called_rel'] = shr(st.called_u, st.take_u, lct, 3000) / lct
t = st.wx_temp_f.fillna(72); st['temp_eff'] = np.where(st.roof == 1, 72, t)
st['ump_k_x_temp'] = st.ump_kbf_rel * (st.temp_eff - 72) / 10; st['ump_called_x_temp'] = st.ump_called_rel * (st.temp_eff - 72) / 10
st['ump_k_x_wind'] = st.ump_kbf_rel * st.wind_out
NEW = ['sc_whiff_c', 'sc_whiff_s', 'sc_csw_c', 'sc_csw_s', 'sc_k_c', 'sc_k_s', 'sc_zone_c', 'sc_chase_c', 'sc_xwoba_c'] + [f'sc_{a}_{x}_c' for a in ('use', 'whiff', 'kshare') for x in G] + \
      ['velo_c', 'velo_s', 'r3_whiff', 'r5_whiff', 'r3_csw', 'r5_csw', 'r3_k', 'r5_k', 'r3_velo', 'velo_last', 'velo_trend_last', 'velo_trend_r3', 'velo_trend_s', 'whiff_trend_r5', 'csw_trend_r5',
       'max5_pit', 'n100_10', 'team_sp_pit_s', 'lu_k_vs_hand', 'lu_whiff_vs_hand', 'lu_xwoba_vs_hand', 'lu_plat_adv', 'lu_rookies', 'lu_k_x_pk',
       'ump_called_rel', 'temp_eff', 'wind_out', 'wind_cross', 'roof', 'precip', 'ump_k_x_temp', 'ump_called_x_temp', 'ump_k_x_wind']
st['p_is_L'] = (st.p_throws == 'L').astype(int); NEW.append('p_is_L')
base = pd.read_parquet(f'{D}/features/starters.parquet').columns.tolist()
out = st[base + NEW]
out.to_parquet(f'{D}/features/starters_v2.parquet', compression='zstd', index=False)
print('rows', len(out), 'new feats', len(NEW)); print(out[NEW].isna().mean().round(3).sort_values().tail(8).to_string())
print(out.groupby('season')[['sc_whiff_s', 'lu_k_vs_hand', 'ump_called_rel', 'velo_trend_r3']].mean().round(4).to_string())
