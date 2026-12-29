#!/usr/bin/env python3
"""As-of feature store for starting batters (hits, total bases, HR, H+R+RBI props). One row per starting batter per game, 2018-2026.
Rule: every total uses only dates strictly before the game date (merge_asof allow_exact_matches=False, shifted rolling windows).
Lineup slot comes from the confirmed (actual) starting lineup. Closing lines (consensus across free sources) are pregame market info.
Writes data/features/batters.parquet."""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from asof_common import D, SLOT_PA, games, sc, load, asof_merge
g = games(); bb = load('box_bat'); bp = load('box_pit')
num = ['atBats', 'plateAppearances', 'hits', 'doubles', 'triples', 'homeRuns', 'runs', 'rbi', 'baseOnBalls', 'strikeOuts', 'totalBases', 'hitByPitch']
for c in num: bb[c] = pd.to_numeric(bb[c], errors='coerce').fillna(0)
bb = bb.merge(g[['game_pk', 'date', 'season', 'game_type', 'home_id', 'away_id', 'venue_id', 'wx_temp_f', 'wind_out', 'wind_cross', 'roof', 'precip', 'day_night', 'home_sp_id', 'away_sp_id']], on='game_pk')
bb['hrr'] = bb.hits + bb.runs + bb.rbi
MODE = sys.argv[1] if len(sys.argv) > 1 else 'starters'   # 'starters' (confirmed lineup) | 'all' (every batter who appeared; for projected-lineup tests)
st = (bb[(bb.starter == 1) & bb.bat_order.notna()] if MODE == 'starters' else bb[bb.bat_order.notna()]).copy(); st['slot'] = pd.to_numeric(st.bat_order, errors='coerce').clip(1, 9).astype(int)
st['home'] = (st.side == 'home').astype(int); st['opp_id'] = np.where(st.home == 1, st.away_id, st.home_id)
st['opp_sp'] = np.where(st.home == 1, st.away_sp_id, st.home_sp_id)
pg = sc('pg').rename(columns={'pitcher': 'player_id'}); bg = sc('bg').rename(columns={'batter': 'player_id'}); pg['season'] = pg.date.dt.year; bg['season'] = bg.date.dt.year
hand = pg.groupby('player_id').p_throws.agg(lambda s: s.mode().iat[0]); st['sp_hand'] = pd.to_numeric(st.opp_sp, errors='coerce').map(hand).fillna('R')
def shr(n, d, prior, m): return (n.fillna(0) + m * prior) / (d.fillna(0) + m)
# --- box-score rates per PA (career, season) ---
BX = ['plateAppearances', 'hits', 'totalBases', 'homeRuns', 'runs', 'rbi', 'hrr', 'strikeOuts', 'baseOnBalls']
allb = bb[bb.plateAppearances > 0]
st = asof_merge(st, allb, ['player_id'], BX, suffix='_c'); st = asof_merge(st, allb, ['player_id', 'season'], BX, suffix='_s')
LB = allb.groupby('season')[BX].sum(); LBp = LB.shift(1).fillna(LB.iloc[0])
for c, m in [('hits', 250), ('totalBases', 300), ('homeRuns', 400), ('hrr', 250), ('strikeOuts', 150), ('baseOnBalls', 200), ('runs', 300), ('rbi', 300)]:
    lgr = st.season.map(LBp[c] / LBp.plateAppearances)
    st[f'r_{c}_c'] = shr(st[f'{c}_c'], st.plateAppearances_c, lgr, m); st[f'r_{c}_s'] = shr(st[f'{c}_s'], st.plateAppearances_s, st[f'r_{c}_c'], m * 0.7)
st['pa_c'] = st.plateAppearances_c.fillna(0); st['pa_s'] = st.plateAppearances_s.fillna(0)
st = st.drop(columns=[f'{c}{x}' for c in BX for x in ('_c', '_s')]); import gc; gc.collect()
# last-15 games form (box) and recent PA per start
st = st.sort_values(['player_id', 'date', 'game_pk']); gp = st.groupby('player_id')
for c in ['hits', 'totalBases', 'homeRuns', 'hrr', 'plateAppearances']:
    st[f'l15_{c}'] = gp[c].transform(lambda s: s.shift(1).rolling(15, min_periods=1).sum())
for c in ['hits', 'totalBases', 'homeRuns', 'hrr']: st[f'l15_{c}'] = st[f'l15_{c}'] / st.l15_plateAppearances.replace(0, np.nan)
st['l15_pa_pg'] = gp.plateAppearances.transform(lambda s: s.shift(1).rolling(15, min_periods=1).mean())
st['prev_d'] = gp.date.shift(1); same = st.prev_d == st.date
st.loc[same, [c for c in st.columns if c.startswith('l15_')]] = np.nan
st['days_off'] = (st.date - st.prev_d).dt.days
st['slot_mean_s'] = gp.slot.transform(lambda s: s.shift(1).rolling(20, min_periods=1).mean())
# --- Statcast quality: overall and vs this SP hand ---
SC = ['pa', 'k', 'bb', 'bbe', 'ev', 'hard', 'barrel', 'xwoba', 'wden', 'xba', 'whiff', 'swing', 'hr']
st = asof_merge(st, bg, ['player_id'], SC, suffix='_a'); st = asof_merge(st, bg.rename(columns={'p_throws': 'sp_hand'}), ['player_id', 'sp_hand'], SC, suffix='_h')
st = asof_merge(st, bg, ['player_id', 'season'], SC, suffix='_sa')
LS = bg.groupby('season')[SC].sum(); LSp = LS.shift(1).fillna(LS.iloc[0]); L = lambda a, b: st.season.map(LSp[a] / LSp[b])
st['x_woba_a'] = shr(st.xwoba_a, st.wden_a, L('xwoba', 'wden'), 200); st['x_woba_h'] = shr(st.xwoba_h, st.wden_h, st.x_woba_a, 150); st['x_woba_s'] = shr(st.xwoba_sa, st.wden_sa, st.x_woba_a, 120)
st['barrel_a'] = shr(st.barrel_a, st.bbe_a, L('barrel', 'bbe'), 80); st['barrel_s'] = shr(st.barrel_sa, st.bbe_sa, st.barrel_a, 60)
st['hard_a'] = shr(st.hard_a, st.bbe_a, L('hard', 'bbe'), 80); st['ev_a'] = shr(st.ev_a, st.bbe_a, L('ev', 'bbe'), 50)
st['xba_bbe_a'] = shr(st.xba_a, st.bbe_a, L('xba', 'bbe'), 100); st['bbe_pa_a'] = shr(st.bbe_a, st.pa_a, L('bbe', 'pa'), 150)
st['whiff_a'] = shr(st.whiff_a, st.swing_a, L('whiff', 'swing'), 200); st['k_h'] = shr(st.k_h, st.pa_h, shr(st.k_a, st.pa_a, L('k', 'pa'), 200), 150)
st['hr_h'] = shr(st.hr_h, st.pa_h, shr(st.hr_a, st.pa_a, L('hr', 'pa'), 400), 300)
KEEP = {'barrel_a', 'hard_a', 'ev_a', 'whiff_a', 'k_h', 'hr_h'}; st = st.drop(columns=[f'{c}{x}' for c in SC for x in ('_a', '_h', '_sa') if f'{c}{x}' not in KEEP and f'{c}{x}' in st]); gc.collect()
stand = bg.groupby(['player_id', 'p_throws']).stand.agg(lambda s: s.mode().iat[0]).rename('stand').reset_index().rename(columns={'p_throws': 'sp_hand'})
st = st.merge(stand, on=['player_id', 'sp_hand'], how='left'); st['plat_adv'] = (st.stand.notna() & (st.stand != st.sp_hand)).astype(int); st['sp_is_L'] = (st.sp_hand == 'L').astype(int)
# --- opposing starter (as of the day before): K%, xwOBA allowed, HR/PA allowed, hard-hit allowed, expected batters faced ---
PC = ['pa', 'k', 'bb', 'hr', 'xwoba', 'wden', 'bbe', 'hard', 'barrel', 'h1', 'h2', 'h3']
sp = st[['game_pk', 'opp_sp', 'date', 'season']].drop_duplicates().rename(columns={'opp_sp': 'player_id'}).dropna()
sp = asof_merge(sp, pg, ['player_id'], PC, suffix='_c')
LP = pg.groupby('season')[PC].sum(); LPp = LP.shift(1).fillna(LP.iloc[0]); LPf = lambda a, b: sp.season.map(LPp[a] / LPp[b])
sp['sp_k'] = shr(sp.k_c, sp.pa_c, LPf('k', 'pa'), 150); sp['sp_xwoba'] = shr(sp.xwoba_c, sp.wden_c, LPf('xwoba', 'wden'), 250)
sp['sp_hr'] = shr(sp.hr_c, sp.pa_c, LPf('hr', 'pa'), 500); sp['sp_barrel'] = shr(sp.barrel_c, sp.bbe_c, LPf('barrel', 'bbe'), 150)
sp['sp_hits'] = shr(sp.h1_c + sp.h2_c + sp.h3_c + sp.hr_c, sp.pa_c, (LPp.h1 + LPp.h2 + LPp.h3 + LPp.hr).div(LPp.pa).reindex(sp.season).values, 250)
s1 = pd.read_parquet(f'{D}/features/starters.parquet', columns=['game_pk', 'player_id', 'l5_bf', 'sea_bf_per_start', 'car_start_share'])
sp = sp.merge(s1, on=['game_pk', 'player_id'], how='left'); sp['sp_exp_bf'] = sp.l5_bf.fillna(sp.sea_bf_per_start).fillna(20)
st = st.merge(sp[['game_pk', 'player_id', 'sp_k', 'sp_xwoba', 'sp_hr', 'sp_barrel', 'sp_hits', 'sp_exp_bf', 'car_start_share']].rename(columns={'player_id': 'opp_sp', 'car_start_share': 'sp_start_share'}), on=['game_pk', 'opp_sp'], how='left')
# --- opposing bullpen, season to date (relievers only): xwOBA allowed, K% ---
rp = bp[bp.is_starter != 1][['game_pk', 'player_id', 'team_id']].merge(pg[['game_pk', 'player_id', 'date', 'season'] + PC], on=['game_pk', 'player_id'])
st = asof_merge(st.drop(columns=[c for c in st.columns if c.endswith('_bp')]), rp.rename(columns={'team_id': 'opp_id'}), ['opp_id', 'season'], PC, suffix='_bp')
lgx = st.season.map(LPp.xwoba / LPp.wden); st['bp_xwoba'] = shr(st.xwoba_bp, st.wden_bp, lgx, 1500); st['bp_k'] = shr(st.k_bp, st.pa_bp, st.season.map(LPp.k / LPp.pa), 1500)
st = st.drop(columns=[c + '_bp' for c in PC]); gc.collect()
# --- park (Savant 3-yr rolling index ending the previous season) ---
pk = load('parks'); pk = pk[pk.key_bat_side == 'All'][['venue_id', 'key_year', 'index_runs', 'index_hits', 'index_hr', 'index_2b', 'index_woba']]
pk['season'] = pd.to_numeric(pk.key_year) + 1
for c in ['index_runs', 'index_hits', 'index_hr', 'index_2b', 'index_woba']: pk[c] = pd.to_numeric(pk[c], errors='coerce')
pk['venue_id'] = pd.to_numeric(pk.venue_id)
st['venue_id'] = pd.to_numeric(st.venue_id); st = st.merge(pk.drop(columns='key_year').drop_duplicates(['venue_id', 'season']), on=['venue_id', 'season'], how='left')
# --- closing market (consensus median across books/sources): total and no-vig home win prob ---
cl = pd.read_parquet(f'{D}/lines/closing_lines.parquet')
def imp(o): o = pd.to_numeric(o, errors='coerce'); return np.where(o < 0, -o / (-o + 100), 100 / (o + 100))
cl['ph'] = imp(cl.ml_home); cl['pa_'] = imp(cl.ml_away); cl['p_home'] = cl.ph / (cl.ph + cl.pa_)
cl['oh'] = imp(cl.ml_home_open); cl['oa'] = imp(cl.ml_away_open); cl['p_home_open'] = cl.oh / (cl.oh + cl.oa)
cc = cl.groupby('game_pk').agg(mkt_total=('total', 'median'), p_home=('p_home', 'median'), open_total=('total_open', 'median'), p_home_open=('p_home_open', 'median')).reset_index()
st = st.merge(cc, on='game_pk', how='left'); st['p_team'] = np.where(st.home == 1, st.p_home, 1 - st.p_home)
st['team_implied'] = st.mkt_total / 2 * (1 + 0.9 * (st.p_team - 0.5))   # rough split of the total by win prob
st['p_team_open'] = np.where(st.home == 1, st.p_home_open, 1 - st.p_home_open); st['open_implied'] = st.open_total / 2 * (1 + 0.9 * (st.p_team_open - 0.5))
st['exp_pa'] = st.slot.map(SLOT_PA) * (st.mkt_total.fillna(8.7) / 8.7) ** 0.35
st['temp_eff'] = np.where(st.roof == 1, 72, st.wx_temp_f.fillna(72)); st['night'] = (st.day_night == 'night').astype(int); st['month'] = st.date.dt.month
st['postseason'] = (st.game_type != 'R').astype(int)
FEATS = [c for c in st.columns if c.startswith(('r_', 'l15_', 'x_woba', 'sp_', 'bp_', 'index_'))] + ['pa_c', 'pa_s', 'days_off', 'slot_mean_s', 'barrel_a', 'barrel_s', 'hard_a', 'ev_a', 'xba_bbe_a',
         'bbe_pa_a', 'whiff_a', 'k_h', 'hr_h', 'plat_adv', 'sp_is_L', 'slot', 'home', 'mkt_total', 'p_team', 'team_implied', 'exp_pa', 'temp_eff', 'wind_out', 'wind_cross', 'roof', 'precip', 'night', 'month', 'postseason', 'open_total', 'p_team_open', 'open_implied']
if MODE == 'all':
    pl = pd.read_parquet(f'{D}/features/proj_lineup.parquet').drop(columns=['team_id', 'starter']).drop_duplicates(['game_pk', 'player_id'])
    st = st.merge(pl, on=['game_pk', 'player_id'], how='left'); FEATS += [c for c in pl.columns if c.startswith('pl_')]
    st['proj_exp_pa'] = st.pl_proj_slot.round().clip(1, 9).map(SLOT_PA) * (st.open_total.fillna(8.7) / 8.7) ** 0.35; FEATS.append('proj_exp_pa')
FEATS = list(dict.fromkeys(f for f in FEATS if f != 'sp_hand'))
out = st[['game_pk', 'date', 'season', 'player_id', 'name', 'team_id', 'opp_id', 'opp_sp', 'starter', 'hits', 'totalBases', 'homeRuns', 'hrr', 'plateAppearances'] + FEATS].rename(
    columns={'hits': 'y_hit', 'totalBases': 'y_tb', 'homeRuns': 'y_hr', 'hrr': 'y_hrr'})
assert (st.prev_d.isna() | (st.prev_d <= st.date)).all()
out.to_parquet(f'{D}/features/' + ('batters.parquet' if MODE == 'starters' else 'batters_all.parquet'), compression='zstd', index=False)
print('rows', len(out), 'feats', len(FEATS)); print(out[FEATS].isna().mean().round(3).sort_values().tail(6).to_string())
print(out.groupby('season')[['y_hit', 'y_tb', 'y_hr', 'y_hrr', 'x_woba_a', 'sp_xwoba', 'bp_xwoba', 'index_hr', 'mkt_total']].mean().round(3).to_string())
