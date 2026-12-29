"""Raw player-game panels. All performance/context summaries are strictly lagged."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from odds_hist.eval import norm, local_date
from odds_hist.pull import nhl_regular

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / 'data/projection_cache'
MARKETS = {'nba': {'player_points':'points','player_rebounds':'rebounds','player_assists':'assists','player_threes':'threes'}, 'nhl': {'player_points':'points','player_shots_on_goal':'sog'}, 'nfl': {'player_receptions':'receptions','player_reception_yds':'receiving_yards','player_rush_yds':'rushing_yards'}}

def minutes(v):
    try:
        a=str(v).split(':'); return float(a[0])+(float(a[1])/60 if len(a)>1 else 0)
    except (ValueError,TypeError): return 0.

def raw(sport):
    root=ROOT/'data/raw'; rows=[]; seen=set()
    if sport=='nba':
        for folder in ('nba_v2/box','nba_box'):
            for path in sorted((root/folder).glob('*.json')):
                d=json.loads(path.read_text()); gid=str(d['id'])
                if gid in seen: continue
                seen.add(gid)
                for side,t in enumerate(d.get('players',[])):
                    for s in t.get('statistics',[])[:1]:
                        for a in s.get('athletes',[]):
                            pid=a.get('athlete',{}).get('id')
                            if not pid:continue
                            v=dict(zip(s.get('keys',[]),a.get('stats',[])))
                            rows.append(dict(gid=gid,pid=str(pid),date=local_date(d['date']),team=str(t['team']['id']),home=int(side==1),opportunity=0 if a.get('didNotPlay') else minutes(v.get('minutes',0)),starter=float(a.get('starter',False)),points=float(v.get('points') or 0),rebounds=float(v.get('rebounds') or 0),assists=float(v.get('assists') or 0),threes=float(str(v.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted','0-0')).split('-')[0])))
    elif sport=='nhl':
        extras={}
        for folder in ('nhl_v2/stats','nhl_v2/complete_stats'):
            for path in sorted((root/folder).glob('*.json')):
                for p in json.loads(path.read_text()).get('data',[]):
                    if p.get('gameId') and p.get('playerId'):
                        extras.setdefault((str(p['gameId']),str(p['playerId'])),{}).update(p)
        for folder in ('nhl_v2/box','nhl_box'):
            for path in sorted((root/folder).glob('*.json')):
                d=json.loads(path.read_text());gid=str(d['id'])
                if gid in seen or not nhl_regular(d) or d.get('gameState') not in ('OFF','FINAL'):continue
                seen.add(gid)
                for side in ('homeTeam','awayTeam'):
                    for group in ('forwards','defense'):
                        for p in d.get('playerByGameStats',{}).get(side,{}).get(group,[]):
                            e=extras.get((gid,str(p['playerId'])),{}); pp=e.get('ppTimeOnIce',e.get('ppTimeOnIcePerGame'))
                            rows.append(dict(gid=gid,pid=str(p['playerId']),date=d['gameDate'],team=d[side]['abbrev'],home=int(side=='homeTeam'),opportunity=minutes(p.get('toi',0)),points=p.get('points',p.get('goals',0)+p.get('assists',0)),sog=p.get('sog',0),pp_toi=float(pp)/60 if pp is not None else np.nan,pp_points=e.get('ppPoints',p.get('powerPlayGoals',0)),shifts=p.get('shifts',0),defense=int(group=='defense')))
    else:
        games=pd.read_csv(root/'nfl_games.csv',low_memory=False).set_index('game_id')
        d=pd.concat([pd.read_csv(p,low_memory=False) for p in sorted(root.glob('nfl_week_*.csv'))],ignore_index=True)
        d=d[d.season_type.eq('REG') & d.game_id.isin(games.index)].copy()
        d=d.rename(columns={'game_id':'gid','player_id':'pid'})
        d['date']=d.gid.map(games.gameday);d['home']=(d.team==d.gid.map(games.home_team)).astype(int)
        d['blowout']=d.gid.map(games.spread_line).abs();d['total_line']=d.gid.map(games.total_line)
        snaps=pd.concat([pd.read_csv(p) for p in sorted((root/'nfl_v2').glob('snap_counts_*.csv'))],ignore_index=True)
        snaps['name_key']=snaps.player.map(norm);d['name_key']=d.player_display_name.fillna('').map(norm)
        snaps=snaps.drop_duplicates(['game_id','team','name_key'])
        d=d.merge(snaps[['game_id','team','name_key','offense_snaps','offense_pct']],left_on=['gid','team','name_key'],right_on=['game_id','team','name_key'],how='left',validate='many_to_one')
        d['snap_pct']=pd.to_numeric(d.offense_pct,errors='coerce');d['offense_snaps']=pd.to_numeric(d.offense_snaps,errors='coerce')
        g=d.groupby(['gid','team']);d['pass_rate']=g.attempts.transform('sum')/(g.attempts.transform('sum')+g.carries.transform('sum')).clip(lower=1)
        d['route_proxy']=d.snap_pct*d.pass_rate
        d['opportunity']=d.targets
        cols=['gid','pid','date','team','home','opportunity','targets','carries','receptions','receiving_yards','rushing_yards','snap_pct','offense_snaps','target_share','air_yards_share','wopr','pass_rate','route_proxy','blowout','total_line']
        return d[cols].drop_duplicates(['gid','pid'])
    result=pd.DataFrame(rows)
    if sport=='nhl':
        pp=result.groupby(['gid','team']).pp_toi.transform('sum')
        points=result.groupby(['gid','team']).pp_points.transform('sum')
        result['pp_unit']=np.where(result.pp_toi.notna(),result.pp_toi/pp.clip(lower=.01),result.pp_points/points.clip(lower=1))
    return result

def lag_features(d,opportunity,stat):
    d=d.sort_values(['pid','date','gid']).reset_index(drop=True).copy()
    # Teams and dates are schedule information; no current participation counts enter X.
    tg=d.groupby(['team','date','gid'],as_index=False).agg(depth=('opportunity',lambda x:int((x>0).sum())),strength=(stat,'sum'))
    tg=tg.sort_values(['team','date']);tg['team_index']=tg.groupby('team').cumcount()
    tg['team_asof']=tg.groupby('team').date.shift(1)
    tg['rest']=tg.groupby('team').date.transform(lambda x:pd.to_datetime(x).diff().dt.days)
    for c in ('depth','strength'):tg['prior_'+c]=tg.groupby('team')[c].shift(1)
    # Infer only absences in the PREVIOUS team game among its prior rotation.
    absences=[]
    for team,g in d.groupby('team',sort=False):
        schedule=tg.loc[tg.team.eq(team)].sort_values(['date','gid'])
        played=g.assign(played=g.opportunity.gt(0).astype(float)).pivot_table(index='gid',columns='pid',values='played',aggfunc='max').reindex(schedule.gid).fillna(0)
        usual=played.rolling(5,min_periods=3).sum().ge(3)
        missed=(usual & played.eq(0)).sum(axis=1).shift(1)
        absences.extend({'team':team,'gid':gid,'prior_rotation_absences':value} for gid,value in missed.items())
    tg=tg.merge(pd.DataFrame(absences),on=['team','gid'],how='left')
    tg['opponent_prior_strength']=tg.groupby('gid').prior_strength.transform('sum')-tg.prior_strength
    tg['strength_differential']=(tg.prior_strength-tg.opponent_prior_strength).abs()
    d=d.merge(tg[['team','gid','team_index','rest','prior_depth','prior_strength','prior_rotation_absences','strength_differential','team_asof']],on=['team','gid'],how='left')
    d=d.sort_values(['pid','date','gid']).reset_index(drop=True)
    d['missed_previous']=((d.groupby(['pid','team']).team_index.shift(1)+1)<d.team_index).astype(float)
    d['player_rest']=d.groupby('pid').date.transform(lambda x:pd.to_datetime(x).diff().dt.days)
    d['back_to_back']=(d.rest<=1).astype(float)
    d['opp']=pd.to_numeric(d[opportunity],errors='coerce').fillna(0)
    d['stat']=pd.to_numeric(d[stat],errors='coerce').fillna(0)
    cols=['rest','player_rest','back_to_back','home','missed_previous','prior_depth','prior_strength','prior_rotation_absences','strength_differential']
    for c in ['opp','starter','pp_toi','pp_points','pp_unit','shifts','snap_pct','offense_snaps','target_share','air_yards_share','wopr','pass_rate','route_proxy']:
        if c not in d:continue
        for h in ([3,5,10] if c=='opp' else [5]):
            name=f'{c}_ewm{h}'
            d[name]=d.groupby('pid')[c].transform(lambda s:s.shift(1).ewm(halflife=h,adjust=False).mean())
            cols.append(name)
    d['opp_last5']=d.groupby('pid').opp.transform(lambda s:s.shift(1).rolling(5,min_periods=1).mean());cols.append('opp_last5')
    d['role_change']=d.opp_ewm3-d.opp_ewm10;cols.append('role_change')
    d['rate_raw']=d.stat/d.opp.where(d.opp>0)
    # EB sufficient statistics are lagged, not a full-season prior.
    d['rate_num']=d.groupby('pid').stat.transform(lambda s:s.shift(1).ewm(halflife=5,adjust=False).mean())
    d['rate_den']=d.groupby('pid').opp.transform(lambda s:s.shift(1).ewm(halflife=5,adjust=False).mean())
    for c in ['blowout','total_line','defense']:
        if c in d:cols.append(c)
    d['asof']=d.groupby('pid').date.shift(1)
    d['asof']=d['asof'].where(d['asof'].ge(d.team_asof.fillna('')),d.team_asof)
    # A same-date doubleheader is conservatively excluded from both fit and score.

    d['fold']=pd.to_datetime(d.date).dt.to_period('W-SUN').dt.start_time.dt.strftime('%Y-%m-%d') if 'targets' in d else d.date.str[:7]+'-01'
    return d,cols

def panel(sport):
    CACHE.mkdir(parents=True,exist_ok=True);p=CACHE/f'{sport}_raw.pkl'
    if p.exists():return pd.read_pickle(p)
    d=raw(sport);d['gid']=d.gid.astype(str);d['pid']=d.pid.astype(str);d.to_pickle(p);return d
