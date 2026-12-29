#!/usr/bin/env python3
"""CLA-070 DRAFT aggregator. STATUS: NEVER EXECUTED (python was blocked in the authoring session).
Freebuff must run it on one restored season, compare the checks at the bottom with the numbers in the
CLA-070 report (section 3), and only then run the other seasons.

Purpose: replace the lossy tables written by research/mlb_specialist/scripts/agg_statcast.py with tables that keep
location, count state, pitch type, batted-ball direction and within-game order. Count columns only; no rates.
Every rate is formed later, as-of, with shrinkage.

Usage:  python3 agg_statcast_v2_draft.py <season> <out_dir> <parquet> [<parquet> ...]
Writes (zstd parquet) into <out_dir>:
  pc_<y>   pitcher-game x pitch_type x two_strike x stand      swing / zone / CSW / velocity counts
  bc_<y>   batter-game  x p_throws x pitch_type x two_strike   swing / zone counts (lineup chase weights)
  bb_<y>   batter-game  x p_throws                             batted-ball direction counts (pull-air, barrel, HR)
  pb_<y>   pitcher-game x stand                                same batted-ball counts allowed
  hz_<y>   starter risk set: one row per plate appearance faced by a starter (hook hazard labels + state)
  ug_<y>   game x catcher x stand                              takes / borderline takes / called strikes by edge
Read-only on inputs. No network. No SQLite.
"""
import sys
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

y = int(sys.argv[1]); OUT = sys.argv[2]; files = sys.argv[3:]
C = ['game_pk', 'game_date', 'game_type', 'home_team', 'away_team', 'inning', 'inning_topbot', 'at_bat_number', 'pitch_number',
     'pitcher', 'batter', 'p_throws', 'stand', 'pitch_type', 'description', 'events', 'type', 'zone', 'balls', 'strikes',
     'outs_when_up', 'on_1b', 'on_2b', 'on_3b', 'bat_score', 'fld_score', 'plate_x', 'plate_z', 'sz_top', 'sz_bot',
     'release_speed', 'release_spin_rate', 'launch_speed', 'launch_angle', 'launch_speed_angle', 'hc_x', 'hc_y', 'bb_type',
     'fielder_2', 'n_thruorder_pitcher', 'pitcher_days_since_prev_game']
df = pd.concat([pq.read_table(f, columns=C).to_pandas() for f in files], ignore_index=True)
df = df[df.game_type.isin(['R', 'F', 'D', 'L', 'W'])].copy()
for c in ('game_pk', 'pitcher', 'batter', 'at_bat_number', 'pitch_number'):
    df[c] = df[c].astype('int64')
df = df.sort_values(['game_pk', 'at_bat_number', 'pitch_number']).reset_index(drop=True)
d = df.description.fillna('')

# --- pitch-level flags ------------------------------------------------------------------------------------
# Rows with no tracked pitch (automatic balls/strikes, intentional walks): keep the PA event, drop from every pitch count.
df['tracked'] = df.zone.notna() & df.pitch_type.notna()
df['n'] = df.tracked.astype(int)
df['iz'] = (df.tracked & df.zone.between(1, 9)).astype(int)
df['oz'] = (df.tracked & df.zone.between(11, 14)).astype(int)          # catalog MLB-02: zones 11-14 only
SWSTR = {'swinging_strike', 'swinging_strike_blocked'}                  # strict whiff
SWING = SWSTR | {'foul_tip', 'foul', 'hit_into_play', 'missed_bunt', 'foul_bunt', 'bunt_foul_tip'}
BUNT = {'missed_bunt', 'foul_bunt', 'bunt_foul_tip'}
df['sw'] = (df.tracked & d.isin(SWING)).astype(int)
df['sw_nb'] = (df.tracked & d.isin(SWING - BUNT)).astype(int)           # swings excluding bunt attempts
df['swstr'] = (df.tracked & d.isin(SWSTR)).astype(int)
df['ftip'] = (df.tracked & (d == 'foul_tip')).astype(int)
df['called'] = (df.tracked & (d == 'called_strike')).astype(int)
df['sw_iz'] = df.sw * df.iz; df['sw_oz'] = df.sw * df.oz; df['swstr_oz'] = df.swstr * df.oz
df['two_strike'] = (df.strikes == 2).astype(int)
df['take'] = (df.tracked & d.isin({'called_strike', 'ball', 'blocked_ball'})).astype(int)
R = 0.121                                                                # ball radius, ft
dx = df.plate_x.abs() - 0.83                                             # plate half-width 0.708 + ball radius, rounded as in the report
dz = np.maximum(df.sz_bot - R - df.plate_z, df.plate_z - df.sz_top - R)
dist = np.maximum(dx, dz)                                                # > 0 outside the rule-book zone
df['border'] = ((dist.abs() <= 0.25) & (df.take == 1)).astype(int)       # within 3 in of an edge
df['border_called'] = df.border * df.called
df['edge'] = np.where(dz >= dx, np.where(df.plate_z > (df.sz_top + df.sz_bot) / 2, 'top', 'bot'), 'side')
fb = df.pitch_type.isin(['FF', 'SI'])
df['v_sum'] = np.where(df.release_speed.notna(), df.release_speed, 0.0); df['v_n'] = df.release_speed.notna().astype(int)
df['spin_sum'] = np.where(df.release_spin_rate.notna(), df.release_spin_rate, 0.0); df['spin_n'] = df.release_spin_rate.notna().astype(int)

# --- batted-ball flags --------------------------------------------------------------------------------------
ev = df.events.fillna('')
df['bbe'] = (df.type == 'X').astype(int)
hc = df.hc_x.notna() & df.hc_y.notna() & (df.bbe == 1)
spray = np.degrees(np.arctan2(df.hc_x - 125.42, 198.27 - df.hc_y))        # negative = left field
df['bbe_hc'] = hc.astype(int)
df['pull'] = (hc & (((df.stand == 'R') & (spray < -15)) | ((df.stand == 'L') & (spray > 15)))).astype(int)
df['oppo'] = (hc & (((df.stand == 'R') & (spray > 15)) | ((df.stand == 'L') & (spray < -15)))).astype(int)
df['air'] = (hc & df.bb_type.isin(['fly_ball', 'line_drive'])).astype(int)
df['fly'] = (hc & (df.bb_type == 'fly_ball')).astype(int)
df['pull_air'] = df.pull * df.air; df['pull_fly'] = df.pull * df.fly
df['air_lf'] = (df.air.eq(1) & (spray < -15)).astype(int); df['air_rf'] = (df.air.eq(1) & (spray > 15)).astype(int)
df['air_cf'] = df.air - df.air_lf - df.air_rf                            # field-relative sectors for CLA-032 section 5.2
df['barrel'] = ((df.bbe == 1) & (df.launch_speed_angle == 6)).astype(int)
df['barrel_pull_air'] = df.barrel * df.pull_air
df['hard_air'] = (df.air.eq(1) & (df.launch_speed >= 95)).astype(int)
df['hr'] = (ev == 'home_run').astype(int); df['hr_pull_air'] = df.hr * df.pull_air
df['pa'] = (ev != '').astype(int); df['k'] = ev.isin(['strikeout', 'strikeout_double_play']).astype(int)
df['bb_ev'] = ev.isin(['walk', 'intent_walk']).astype(int)

SWC = ['n', 'iz', 'oz', 'sw', 'sw_nb', 'sw_iz', 'sw_oz', 'swstr', 'swstr_oz', 'ftip', 'called', 'take', 'border', 'border_called',
       'v_sum', 'v_n', 'spin_sum', 'spin_n', 'pa', 'k', 'bb_ev']
BBC = ['bbe', 'bbe_hc', 'pull', 'oppo', 'air', 'fly', 'pull_air', 'pull_fly', 'air_lf', 'air_cf', 'air_rf', 'barrel',
       'barrel_pull_air', 'hard_air', 'hr', 'hr_pull_air', 'pa']
df['pt'] = df.pitch_type.fillna('NA')
w = lambda t, name: t.to_parquet(f'{OUT}/{name}_{y}.parquet', compression='zstd', index=False)
w(df.groupby(['game_pk', 'game_date', 'pitcher', 'p_throws', 'pt', 'two_strike', 'stand'])[SWC].sum().reset_index(), 'pc')
w(df.groupby(['game_pk', 'game_date', 'batter', 'stand', 'p_throws', 'pt', 'two_strike'])[SWC].sum().reset_index(), 'bc')
w(df.groupby(['game_pk', 'game_date', 'batter', 'stand', 'p_throws'])[BBC].sum().reset_index(), 'bb')
w(df.groupby(['game_pk', 'game_date', 'pitcher', 'p_throws', 'stand'])[BBC].sum().reset_index(), 'pb')
w(df.groupby(['game_pk', 'game_date', 'fielder_2', 'stand', 'edge'])[['take', 'called', 'border', 'border_called']].sum().reset_index(), 'ug')

# --- hook-hazard risk set -----------------------------------------------------------------------------------
df['fld_team'] = np.where(df.inning_topbot == 'Top', df.home_team, df.away_team)
first = df.groupby(['game_pk', 'fld_team']).pitcher.transform('first')    # sorted by at_bat_number above
sp = df[df.pitcher == first].copy()
sp['pit_before'] = sp.groupby(['game_pk', 'pitcher']).n.cumsum() - sp.n
sp['fbv'] = np.where(fb[sp.index] & sp.release_speed.notna(), sp.release_speed, np.nan)
pa = sp.groupby(['game_pk', 'game_date', 'fld_team', 'pitcher', 'at_bat_number']).agg(
    inning=('inning', 'first'), outs=('outs_when_up', 'first'), tto=('n_thruorder_pitcher', 'first'),
    pit_before=('pit_before', 'first'), pa_pitches=('n', 'sum'),
    lead=('fld_score', 'first'), trail=('bat_score', 'first'),
    r1=('on_1b', lambda s: int(s.notna().iloc[0])), r2=('on_2b', lambda s: int(s.notna().iloc[0])), r3=('on_3b', lambda s: int(s.notna().iloc[0])),
    event=('events', 'last'), fbv=('fbv', 'mean'), rest=('pitcher_days_since_prev_game', 'first')).reset_index()
pa = pa.sort_values(['game_pk', 'pitcher', 'at_bat_number'])
g = pa.groupby(['game_pk', 'pitcher'])
pa['bf_idx'] = g.cumcount() + 1                                           # 1 = first batter faced
pa['score_diff'] = pa.lead - pa.trail                                     # before the PA, fielding-team view
g = pa.groupby(['game_pk', 'pitcher'])                                    # regroup so bf_idx is visible
pa['pulled_after'] = (pa.bf_idx == g.bf_idx.transform('max')).astype(int)  # label: this was his last batter
pa['runs_before'] = pa.trail - g.trail.transform('first')                 # runs charged-ish so far (score-based)
pa['fbv_cum'] = g.fbv.transform(lambda s: s.expanding().mean())           # in-game only; NOT a pregame feature
w(pa, 'hz')

# --- checks to compare with the CLA-070 report (run on 2025, filter game_date == '2025-07-04') ----------------
chk = df[df.game_date.astype(str).str[:10] == '2025-07-04']
if len(chk):
    print('rows', len(chk), 'untracked', int((~chk.tracked).sum()), '(report: 4424 / 23)')
    print('oz', int(chk.oz.sum()), 'sw_oz', int(chk.sw_oz.sum()), '(report: 2127 / 611)')
    print('csw strict', int(chk.called.sum() + chk.swstr.sum()), 'foul tips', int(chk.ftip.sum()), '(report: 1196 / 47)')
    print('bbe_hc', int(chk.bbe_hc.sum()), 'pull_air', int(chk.pull_air.sum()), 'hr_pull_air', int(chk.hr_pull_air.sum()), '(report: 797 / 140 / 34)')
    print('border', int(chk.border.sum()), 'border_called', int(chk.border_called.sum()), '(report: 769 / 314)')
    one = pa[pa.game_date.astype(str).str[:10] == '2025-07-04']
    print('starters', one.groupby(['game_pk', 'pitcher']).ngroups, 'reach bf19', int((one.bf_idx == 19).sum()), '(report: 30 / 26)')
