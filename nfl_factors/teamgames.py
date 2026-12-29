"""Per team-game raw aggregates from nflverse PBP 2006-2026 (cached pickle)."""
import json, pickle
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT/'data/raw/nfl_factors'
COLS = ['game_id','season','season_type','week','posteam','defteam','home_team','away_team','play_id','play_type','epa','success',
 'pass','rush','qb_dropback','sack','qb_hit','pass_oe','wp','qtr','score_differential','game_seconds_remaining','fixed_drive',
 'fixed_drive_result','down','ydstogo','yardline_100','yards_gained','air_yards','complete_pass','penalty','penalty_team',
 'interception','fumble','fumble_lost','fumble_recovery_1_team','no_huddle','field_goal_result','kick_distance','kicker_player_id',
 'weather','qb_kneel','qb_spike','passer_player_id']

def pbp_paths():
    out = {y: RAW/f'pbp_{y}.csv.gz' for y in range(2006, 2020)}
    for j in (ROOT/'data/raw/nfl_v2/sources').glob('*.json'):
        d = json.loads(j.read_text()); u = d.get('url', '')
        if '/pbp/play_by_play_' in u:
            out[int(u.rsplit('_', 1)[1][:4])] = Path(d['body']) if Path(d['body']).is_absolute() else ROOT/d['body']
    return dict(sorted(out.items()))

def season_frame(path):
    df = pd.read_csv(path, usecols=lambda c: c in COLS, low_memory=False)
    return df[df.season_type == 'REG']

def agg(df):
    rows = []; kicks = []; wx = {}
    df = df.sort_values(['game_id', 'play_id'])
    sc = df[df.play_type.isin(['pass', 'run']) & df.epa.notna() & (df.qb_kneel.fillna(0) == 0) & (df.qb_spike.fillna(0) == 0)].copy()
    sc['expl'] = ((sc['pass'] == 1) & (sc.yards_gained >= 20)) | ((sc['rush'] == 1) & (sc['pass'] != 1) & (sc.yards_gained >= 10))
    sc['neutral'] = sc.wp.between(.2, .8) & (sc.qtr <= 3)
    # pace within drive
    sc['gap'] = sc.groupby(['game_id', 'fixed_drive']).game_seconds_remaining.diff(-1).abs()
    sc['gap'] = (-sc.groupby(['game_id', 'fixed_drive']).game_seconds_remaining.diff()).clip(0, 60)
    for g, gd in df.groupby('game_id'):
        w = gd.weather.dropna(); wx[g] = str(w.iloc[0]) if len(w) else ''
    for (g, t), x in sc.groupby(['game_id', 'posteam']):
        n = len(x); nu = x[x.neutral]; tr7 = x[x.score_differential <= -7]; tr14 = x[x.score_differential <= -14]
        db = x[x.qb_dropback == 1]; pa = x[x['pass'] == 1]; ru = x[(x['rush'] == 1) & (x['pass'] != 1)]
        att = pa[pa.air_yards.notna()]
        rows.append(dict(game_id=g, team=t, side='off', n=n, epa=x.epa.sum(), sr=x.success.sum(), expl=x.expl.sum(),
            proe_s=nu.pass_oe.sum(), proe_n=nu.pass_oe.notna().sum(), pace_s=nu.gap.dropna().sum(), pace_n=nu.gap.notna().sum(),
            nh=x.no_huddle.fillna(0).sum(), tr7_s=tr7.epa.sum(), tr7_n=len(tr7), tr14_s=tr14.epa.sum(), tr14_n=len(tr14),
            trp_s=tr7.pass_oe.sum(), trp_n=tr7.pass_oe.notna().sum(), db=len(db), pressure=(db.sack.fillna(0) + db.qb_hit.fillna(0)).clip(0, 1).sum(),
            pass_epa=pa.epa.sum(), pass_n=len(pa), rush_epa=ru.epa.sum(), rush_n=len(ru), stuff=(ru.yards_gained <= 0).sum(),
            air_s=att.air_yards.sum(), air_n=len(att), deep=((att.air_yards >= 20) & (att.complete_pass == 1)).sum(),
            giveaway=x.interception.fillna(0).sum() + x.fumble_lost.fillna(0).sum()))
    # drives: red zone TD
    for (g, t), x in df[df.posteam.notna()].groupby(['game_id', 'posteam']):
        d = x.groupby('fixed_drive').agg(minyl=('yardline_100', 'min'), res=('fixed_drive_result', 'first'))
        rz = d[d.minyl <= 20]
        f4 = x[(x.down == 4) & (x.ydstogo <= 3) & x.yardline_100.between(30, 65) & x.wp.between(.1, .9)]
        go = f4.play_type.isin(['pass', 'run']).sum(); dec = f4.play_type.isin(['pass', 'run', 'punt', 'field_goal']).sum()
        fk = x[x.field_goal_result.notna()]
        for _, k in fk.iterrows():
            kicks.append(dict(game_id=g, team=t, kicker=k.kicker_player_id, dist=k.kick_distance, made=int(k.field_goal_result == 'made')))
        rows.append(dict(game_id=g, team=t, side='drive', rz_n=len(rz), rz_td=(rz.res == 'Touchdown').sum(), go=go, dec4=dec))
    # penalties & fumbles (all rows)
    for g, x in df.groupby('game_id'):
        teams = [t for t in pd.unique(x[['home_team', 'away_team']].values.ravel())]
        fum = x[x.fumble == 1]; nplays = x.play_type.isin(['pass', 'run', 'no_play']).sum()
        for t in teams:
            rows.append(dict(game_id=g, team=t, side='misc', pen=((x.penalty == 1) & (x.penalty_team == t)).sum(), plays_all=nplays,
                             fum_all=len(fum), fum_rec=(fum.fumble_recovery_1_team == t).sum()))
    return rows, kicks, wx

def build(force=False):
    cp = RAW/'team_games.pickle'
    if cp.exists() and not force:
        return pickle.loads(cp.read_bytes())
    allrows = []; allk = []; allwx = {}
    for y, p in pbp_paths().items():
        r, k, w = agg(season_frame(p)); allrows += r; allk += k; allwx.update(w); print('pbp', y, len(r), flush=True)
    R = pd.DataFrame(allrows)
    off = R[R.side == 'off'].drop(columns='side').dropna(axis=1, how='all')
    dr = R[R.side == 'drive'][['game_id', 'team', 'rz_n', 'rz_td', 'go', 'dec4']]
    mi = R[R.side == 'misc'][['game_id', 'team', 'pen', 'plays_all', 'fum_all', 'fum_rec']]
    T = off.merge(dr, on=['game_id', 'team'], how='outer').merge(mi, on=['game_id', 'team'], how='outer')
    out = dict(team=T, kicks=pd.DataFrame(allk), weather=allwx)
    cp.write_bytes(pickle.dumps(out)); return out

if __name__ == '__main__':
    o = build(force=True); print(o['team'].shape, o['kicks'].shape)
