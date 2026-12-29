#!/usr/bin/env python3
"""Compact per-game aggregates from Statcast pitch files (so the 100+ MB season files can live on Drive only).
Usage: agg_statcast.py <season> <parquet> [<parquet> ...]   (season file or its Drive parts)
Writes data/sc_agg/pg_<y>.parquet (pitcher-game, all pitchers) and data/sc_agg/bg_<y>.parquet (batter-game split by pitcher hand)."""
import sys, os, numpy as np, pandas as pd, pyarrow.parquet as pq
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); D = os.path.join(ROOT, 'data')
y = int(sys.argv[1]); files = sys.argv[2:]
C = ['game_pk', 'game_date', 'game_type', 'pitcher', 'batter', 'p_throws', 'stand', 'pitch_type', 'description', 'events', 'type', 'zone',
     'release_speed', 'launch_speed', 'launch_speed_angle', 'estimated_woba_using_speedangle', 'estimated_ba_using_speedangle', 'woba_value', 'woba_denom', 'pitch_number', 'at_bat_number']
df = pd.concat([pq.read_table(f, columns=C).to_pandas() for f in files], ignore_index=True)
df = df[df.game_type.isin(['R', 'F', 'D', 'L', 'W'])]
df['game_pk'] = df.game_pk.astype('int64'); df['pitcher'] = df.pitcher.astype('int64'); df['batter'] = df.batter.astype('int64')
d = df.description.fillna('')
WH = {'swinging_strike', 'swinging_strike_blocked', 'foul_tip', 'missed_bunt'}
SW = WH | {'foul', 'foul_bunt', 'hit_into_play', 'bunt_foul_tip'}
df['whiff'] = d.isin(WH).astype(int); df['swing'] = d.isin(SW).astype(int); df['called'] = (d == 'called_strike').astype(int)
df['inzone'] = df.zone.between(1, 9).astype(int); df['oswing'] = ((df.inzone == 0) & (df.swing == 1)).astype(int)
ev = df.events.fillna('')
df['pa'] = (ev != '').astype(int); df['k'] = ev.isin(['strikeout', 'strikeout_double_play']).astype(int)
df['bb'] = ev.isin(['walk', 'intent_walk']).astype(int); df['hbp'] = (ev == 'hit_by_pitch').astype(int)
df['h1'] = (ev == 'single').astype(int); df['h2'] = (ev == 'double').astype(int); df['h3'] = (ev == 'triple').astype(int); df['hr'] = (ev == 'home_run').astype(int)
df['bbe'] = ((df.type == 'X') & df.launch_speed.notna()).astype(int)
df['ev'] = np.where(df.bbe == 1, df.launch_speed, 0.0); df['hard'] = ((df.bbe == 1) & (df.launch_speed >= 95)).astype(int)
df['barrel'] = ((df.bbe == 1) & (df.launch_speed_angle == 6)).astype(int)
# expected wOBA per PA: xwOBA on contact, actual woba_value on non-contact PA ends (K/BB/HBP)
df['xwoba'] = np.where(df.pa == 1, np.where(df.bbe == 1, df.estimated_woba_using_speedangle.fillna(df.woba_value), df.woba_value), 0.0)
df['wden'] = np.where(df.pa == 1, df.woba_denom.fillna(0), 0.0)
df['xba'] = np.where(df.bbe == 1, df.estimated_ba_using_speedangle.fillna(0), 0.0)
pt = df.pitch_type.fillna('UN')
grp = np.select([pt.isin(['FF', 'SI', 'FC', 'FA']), pt.isin(['SL', 'ST', 'CU', 'KC', 'SV', 'CS', 'SC'])], ['fb', 'br'], 'os')
df['grp'] = grp
df['ff_velo'] = np.where(pt.isin(['FF', 'SI']), df.release_speed, np.nan)
S = ['whiff', 'swing', 'called', 'inzone', 'oswing', 'pa', 'k', 'bb', 'hbp', 'h1', 'h2', 'h3', 'hr', 'bbe', 'ev', 'hard', 'barrel', 'xwoba', 'wden', 'xba']
# pitcher-game
key = ['game_pk', 'game_date', 'pitcher']
pg = df.groupby(key).agg(p_throws=('p_throws', 'first'), pitches=('whiff', 'size'), velo_fb=('ff_velo', 'mean'), velo_fb_max=('ff_velo', 'max'),
                         **{c: (c, 'sum') for c in S}).reset_index()
gg = df.groupby(key + ['grp']).agg(n=('whiff', 'size'), sw=('swing', 'sum'), wh=('whiff', 'sum'), k=('k', 'sum')).unstack('grp').fillna(0)
gg.columns = [f'{a}_{b}' for a, b in gg.columns]; pg = pg.merge(gg.reset_index(), on=key, how='left')
# batter-game by pitcher hand
bkey = ['game_pk', 'game_date', 'batter', 'p_throws']
bg = df.groupby(bkey).agg(stand=('stand', 'first'), pitches=('whiff', 'size'), **{c: (c, 'sum') for c in S}).reset_index()
os.makedirs(f'{D}/sc_agg', exist_ok=True)
pg.to_parquet(f'{D}/sc_agg/pg_{y}.parquet', compression='zstd', index=False); bg.to_parquet(f'{D}/sc_agg/bg_{y}.parquet', compression='zstd', index=False)
print(y, 'pitches', len(df), 'pg', len(pg), 'bg', len(bg), 'MB', round((os.path.getsize(f'{D}/sc_agg/pg_{y}.parquet') + os.path.getsize(f'{D}/sc_agg/bg_{y}.parquet')) / 1e6, 1), flush=True)
