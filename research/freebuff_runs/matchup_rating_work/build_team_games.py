import os, json, glob, re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import duckdb
from build_consensus_and_panel import (ROOT, WORK, ET, et_date_from_utc,
    NBA_NAME_MAP, NHL_NAME_MAP, NFL_NAME_MAP, NBA_BOX_TO_KALSHI, NHL_BOX_TO_KALSHI, NFL_TO_KALSHI)

con = duckdb.connect()
con.execute("PRAGMA memory_limit='512MB'"); con.execute("PRAGMA threads=1")

# ---------- NBA box scores from raw JSON ----------
def parse_nba_box():
    rows = []
    missing = []
    for f in glob.glob(ROOT+'data/raw/nba_box/*.json'):
        o = json.load(open(f))
        gid = str(o.get('id'))
        teams = []
        for p in o.get('players', []):
            t = p.get('team', {})
            dn = t.get('displayName') or t.get('name')
            code = NBA_NAME_MAP.get(dn, NBA_BOX_TO_KALSHI.get(t.get('abbreviation'), t.get('abbreviation')))
            stats = p.get('statistics') or []
            score = np.nan
            if stats:
                totals = stats[0].get('totals') or []
                if len(totals) > 1:
                    try: score = float(totals[1])
                    except Exception: pass
                if np.isnan(score):
                    names = stats[0].get('names') or []
                    athletes = stats[0].get('athletes') or []
                    if 'PTS' in names:
                        idx = names.index('PTS')
                        score = sum(float(a['stats'][idx]) for a in athletes if a.get('stats') and len(a['stats'])>idx and a['stats'][idx] not in ('',None))
            teams.append((code, dn, score))
        if len(teams) != 2 or any(t[0] is None or np.isnan(t[2]) for t in teams):
            missing.append((f, teams)); continue
        # teams: assume order but no need orientation
        for i in range(2):
            code, dn, score = teams[i]
            opp_code, opp_dn, opp_score = teams[1-i]
            rows.append({'sport':'NBA','game_id':gid,'team':code,'opp':opp_code,'team_score':score,'opp_score':opp_score})
    df = pd.DataFrame(rows)
    # add ET date using quote_time_log game_start_utc for panel games; for older, box_all has date_et
    try:
        q = con.execute(f"select game_id, min(game_start_utc) st from read_parquet('{WORK}team_quotes_pre.parquet') where sport='NBA' group by 1").fetchdf()
        q['et_date'] = q['st'].map(et_date_from_utc)
        m = dict(zip(q.game_id.astype(str), q.et_date))
        df['et_date'] = df['game_id'].map(m)
    except Exception:
        df['et_date'] = None
    print('NBA raw box rows', len(df), 'games', df.game_id.nunique() if len(df) else 0, 'missing files', len(missing))
    if missing: print('NBA box missing sample', missing[:2])
    return df

# ---------- NHL box ----------
def parse_nhl_box():
    rows = []
    for f in glob.glob(ROOT+'data/raw/nhl_box/*.json'):
        o = json.load(open(f))
        gid = str(o.get('id'))
        et_date = et_date_from_utc(o.get('startTimeUTC'))
        if et_date is None:
            et_date = o.get('gameDate')
        for side, opp_side in [('homeTeam','awayTeam'),('awayTeam','homeTeam')]:
            t = o.get(side, {}); ot = o.get(opp_side, {})
            code = NHL_BOX_TO_KALSHI.get(t.get('abbrev'), t.get('abbrev'))
            opp_code = NHL_BOX_TO_KALSHI.get(ot.get('abbrev'), ot.get('abbrev'))
            rows.append({'sport':'NHL','game_id':gid,'et_date':et_date,'team':code,'opp':opp_code,
                         'home': 1 if side=='homeTeam' else 0,
                         'team_score':t.get('score'),'opp_score':ot.get('score')})
    df = pd.DataFrame(rows)
    print('NHL raw box rows', len(df), 'games', df.game_id.nunique() if len(df) else 0)
    return df

def build_nba_team_games(nba_box):
    # aggregate box_all player data
    q = f"""
    COPY (
      SELECT gid AS game_id, CAST(date_et AS VARCHAR) AS et_date, team, opp, SUM(pts) AS team_score, COUNT(*) n_players
      FROM read_parquet('{ROOT}research/freebuff_runs/fbq793_work/inputs/box_all.parquet')
      WHERE date_et >= '2024-09-01'
      GROUP BY 1,2,3,4
    ) TO '{WORK}nba_box_all_team.parquet' (FORMAT PARQUET)
    """
    con.execute(q)
    df = pd.read_parquet(WORK+'nba_box_all_team.parquet')
    # normalize box codes -> kalshi
    df['team'] = df['team'].replace(NBA_BOX_TO_KALSHI)
    df['opp'] = df['opp'].replace(NBA_BOX_TO_KALSHI)
    df['sport'] = 'NBA'
    # merge opp score
    opp = df[['game_id','team','team_score']].rename(columns={'team':'opp','team_score':'opp_score'})
    df = df.merge(opp, on=['game_id','opp'], how='left')
    # dedupe game/team
    df = df.drop_duplicates(['game_id','team'])
    # append missing raw box games after box_all max or absent gids
    base_ids = set(df.game_id.astype(str))
    add = nba_box[(~nba_box.game_id.astype(str).isin(base_ids)) & nba_box.et_date.notna()].copy()
    if len(add):
        add = add[['game_id','et_date','team','opp','team_score','opp_score']].copy()
        add['sport'] = 'NBA'
        add['n_players'] = np.nan
        df = pd.concat([df, add], ignore_index=True)
    # label home via consensus games date+pair
    cg = pd.read_parquet(WORK+'consensus_games.parquet')
    cg = cg[cg.sport=='NBA']
    # map pair to home team by date + unordered pair
    pair_map = {}
    for _, r in cg.iterrows():
        if pd.isna(r.et_date) or pd.isna(r.home_code) or pd.isna(r.away_code): continue
        pair_map[(r.et_date, frozenset([r.home_code, r.away_code]))] = r.home_code
    df['home'] = [1 if pair_map.get((d, frozenset([t,o]))) == t else (0 if pair_map.get((d, frozenset([t,o]))) == o else np.nan)
                  for d,t,o in zip(df.et_date, df.team, df.opp)]
    # if unmatched, leave nan
    print('NBA team_games', len(df), 'games', df.game_id.nunique(), 'unmatched home', df.home.isna().sum(), 'dates', df.et_date.min(), df.et_date.max())
    return df[['sport','game_id','et_date','team','opp','home','team_score','opp_score']]

def build_nhl_team_games(nhl_box):
    q = f"""
    COPY (
      SELECT gid AS game_id, CAST(date AS VARCHAR) AS et_date, team, opp,
             MAX(home) AS home, SUM(y_goals) AS team_score, COUNT(*) n_players
      FROM read_parquet('{ROOT}research/freebuff_runs/fs_nhl_dataset.parquet')
      GROUP BY 1,2,3,4
    ) TO '{WORK}nhl_fs_team.parquet' (FORMAT PARQUET)
    """
    con.execute(q)
    df = pd.read_parquet(WORK+'nhl_fs_team.parquet')
    df['team'] = df['team'].replace(NHL_BOX_TO_KALSHI)
    df['opp'] = df['opp'].replace(NHL_BOX_TO_KALSHI)
    df['sport'] = 'NHL'
    opp = df[['game_id','team','team_score']].rename(columns={'team':'opp','team_score':'opp_score'})
    df = df.merge(opp, on=['game_id','opp'], how='left').drop_duplicates(['game_id','team'])
    # append raw box games after Dec 15 or missing gids
    base_ids = set(df.game_id.astype(str))
    add = nhl_box[(~nhl_box.game_id.astype(str).isin(base_ids)) & nhl_box.et_date.notna()].copy()
    if len(add):
        add2 = add[['game_id','et_date','team','opp','home','team_score','opp_score']].copy()
        add2['sport'] = 'NHL'
        add2['n_players'] = np.nan
        df = pd.concat([df, add2], ignore_index=True)
    print('NHL team_games', len(df), 'games', df.game_id.nunique(), 'dates', df.et_date.min(), df.et_date.max())
    return df[['sport','game_id','et_date','team','opp','home','team_score','opp_score']]

def build_nfl_team_games():
    nfl = pd.read_csv(ROOT+'data/raw/nfl_games.csv')
    nfl['et_date'] = pd.to_datetime(nfl['gameday']).dt.date.astype(str)
    nfl['away_code'] = nfl['away_team'].map(lambda x: NFL_TO_KALSHI.get(x,x))
    nfl['home_code'] = nfl['home_team'].map(lambda x: NFL_TO_KALSHI.get(x,x))
    d = nfl[(nfl.season>=2024) & nfl.away_score.notna() & nfl.home_score.notna()].copy()
    rows = []
    for _, r in d.iterrows():
        rows.append({'sport':'NFL','game_id':str(r.game_id),'et_date':r.et_date,'team':r.away_code,'opp':r.home_code,'home':0,
                     'team_score':float(r.away_score),'opp_score':float(r.home_score),'rest':r.get('away_rest')})
        rows.append({'sport':'NFL','game_id':str(r.game_id),'et_date':r.et_date,'team':r.home_code,'opp':r.away_code,'home':1,
                     'team_score':float(r.home_score),'opp_score':float(r.away_score),'rest':r.get('home_rest')})
    df = pd.DataFrame(rows)
    print('NFL team_games', len(df), 'games', df.game_id.nunique(), 'dates', df.et_date.min(), df.et_date.max())
    return df

def add_rest(df):
    df = df.sort_values(['sport','team','et_date','game_id']).copy()
    df['date_dt'] = pd.to_datetime(df['et_date'])
    prev = df.groupby(['sport','team'])['date_dt'].shift(1)
    diff = (df['date_dt'] - prev).dt.days
    df['days_since_last'] = diff
    df['b2b'] = (diff <= 1).astype(float)
    df.loc[diff.isna(), 'b2b'] = 0.0
    if 'rest' not in df.columns: df['rest'] = np.nan
    df['rest'] = df['rest'].fillna(diff)
    return df.drop(columns=['date_dt'])

# ---------- goalie pregame features ----------
def build_goalie_features(nhl_tg):
    g = pd.read_parquet(ROOT+'research/freebuff_runs/_fbq797_work/bundle/goalie_flags.parquet')
    g['team'] = g['team'].replace(NHL_BOX_TO_KALSHI)
    g['opp'] = g['opp'].replace(NHL_BOX_TO_KALSHI)
    g['et_date'] = g['date'].astype(str)
    cols = ['et_date','team','starter','g_sv_reg','g_q','g_gsaa_prior','backup','start_share','g_rest','g_b2b','team_b2b','gsaa60']
    g = g[cols].drop_duplicates(['et_date','team'])
    # keep as side table; merge later by date/team
    g.to_parquet(WORK+'goalie_pregame_flags.parquet', index=False)
    print('goalie flags', len(g), 'dates', g.et_date.min(), g.et_date.max())
    return g

def main():
    nba_box = parse_nba_box()
    nhl_box = parse_nhl_box()
    nba_tg = build_nba_team_games(nba_box)
    nhl_tg = build_nhl_team_games(nhl_box)
    nfl_tg = build_nfl_team_games()
    tg = pd.concat([nba_tg, nhl_tg, nfl_tg], ignore_index=True)
    tg = add_rest(tg)
    # team rows where home=1 and away=0; also derive opponent score etc already
    tg['margin'] = tg['team_score'] - tg['opp_score']
    tg['total'] = tg['team_score'] + tg['opp_score']
    tg['won'] = (tg['margin'] > 0).astype(float)
    # ensure unique game/team
    tg = tg.drop_duplicates(['sport','game_id','team'])
    tg.to_parquet(WORK+'team_games.parquet', index=False)
    build_goalie_features(tg)
    # save raw score lookups for panel builder
    nba_box.to_parquet(WORK+'nba_box_scores.parquet', index=False)
    nhl_box.to_parquet(WORK+'nhl_box_games.parquet', index=False)
    # nfl completed lookup
    nfl = pd.read_csv(ROOT+'data/raw/nfl_games.csv')
    nfl['et_date'] = pd.to_datetime(nfl['gameday']).dt.date.astype(str)
    nfl['away_code'] = nfl['away_team'].map(lambda x: NFL_TO_KALSHI.get(x,x))
    nfl['home_code'] = nfl['home_team'].map(lambda x: NFL_TO_KALSHI.get(x,x))
    nfl[(nfl.season>=2024) & nfl.away_score.notna() & nfl.home_score.notna()][
        ['game_id','et_date','away_code','away_score','home_code','home_score','spread_line','total_line','away_rest','home_rest']].to_parquet(WORK+'nfl_completed.parquet', index=False)
    print('team_games saved rows', len(tg), 'by sport', tg.groupby('sport').size().to_dict())
    for sp, s in tg.groupby('sport'):
        print(sp, 'dates', s.et_date.min(), s.et_date.max(), 'games', s.game_id.nunique(), 'home nan', s.home.isna().sum())

if __name__ == '__main__':
    main()
