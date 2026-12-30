import json, glob, math
from pathlib import Path
import numpy as np
import pandas as pd
import duckdb

ROOT = Path('/workspace/master-betting')
CACHE = ROOT / 'research/matchup_features/cos095b_impact/cache'
ET = 'America/New_York'

def clock_sec(s):
    if s is None: return None
    s = str(s).strip()
    if not s: return None
    try:
        if ':' in s:
            m, sec = s.split(':')
            return float(m) * 60.0 + float(sec)
        return float(s)
    except Exception:
        return None

def norm_team(x):
    x = str(x or '').upper().strip()
    fix = {'UTA':'UTAH','UTH':'UTAH','NOP':'NO','NOH':'NO','NOK':'NO','NYK':'NY','GSW':'GS','GOS':'GS','BRK':'BKN','NJN':'BKN','PHO':'PHX','SAS':'SA','SAN':'SA','WAS':'WSH','WASN':'WSH','CHO':'CHA','CHH':'CHA','DENV':'DEN'}
    return fix.get(x, x)

def process(gid, events, starters, box_rows):
    teams = sorted(starters.keys())
    if len(teams)!=2 or any(len(v)!=5 for v in starters.values()):
        return None, 'bad starters'
    evs = sorted(events, key=lambda x:(x['t_abs'], x['idx']))
    if not evs or max(e['t_abs'] for e in evs) < 2600: return None, 'short'
    # track on-court stints
    lineup = {tm:set(v) for tm,v in starters.items()}
    on_since = {pid:0.0 for tm in teams for pid in starters[tm]}
    stints = {pid:[] for tm in teams for pid in starters[tm]}
    # might include players not known? box start all players; subs may add unknown
    pts = {}; reb = {}; fouls = {}
    oncourt = {}
    score = {teams[0]:0.0, teams[1]:0.0}
    tmap = {}
    # assign team ids map? pass separately; here not used
    prev_t = 0.0
    last_h = last_a = 0.0
    score_tl = [(0.0, 0.0, 0.0)]
    for e in evs:
        t = max(0.0, min(float(e['t_abs']), 2880.0))
        # accumulate oncourt to t
        dt = max(0.0, t - prev_t)
        if dt > 0:
            for tm in teams:
                for pid in lineup[tm]:
                    oncourt[pid] = oncourt.get(pid,0.0) + dt
        prev_t = t
        if e.get('h') is not None and e.get('a') is not None:
            last_h, last_a = float(e['h']), float(e['a'])
            score_tl.append((t, last_h, last_a))
        if e.get('kin') == 'sub':
            tm = e.get('team_n')
            pin, pout = e.get('p_in'), e.get('p_out')
            if tm in lineup and pin and pout:
                if pout in lineup[tm]:
                    lineup[tm].discard(pout)
                    stints.setdefault(pout, []).append((on_since.get(pout,0.0), t))
                if pin not in lineup[tm]:
                    lineup[tm].add(pin)
                    on_since[pin] = t
                    stints.setdefault(pin, [])
            continue
        ath = e.get('ath')
        if not ath: continue
        pid = str(ath[0])
        if e.get('reb_flag'): reb[pid] = reb.get(pid,0)+1
        if e.get('foul_flag'): fouls[pid] = fouls.get(pid,0)+1
        if e.get('pts',0)>0: pts[pid] = pts.get(pid,0)+float(e['pts'])
    # close stints at 2880
    for tm in teams:
        for pid in lineup[tm]:
            stints.setdefault(pid, []).append((on_since.get(pid,0.0), 2880.0))
    # box map
    box = {(str(r['pid']), norm_team(r['team'])): r for r in box_rows}
    # compare players with box min > 0 or stints
    diffs=[]; fdiffs=[]; rdiffs=[]
    for (pid,tm), r in box.items():
        if pid not in stints: continue
        pbp_pts = pts.get(pid,0); pbp_reb=reb.get(pid,0); pbp_pf=fouls.get(pid,0)
        if r.get('min') is not None and float(r['min'])>0:
            diffs.append(pbp_pts - float(r.get('pts') or 0))
            rdiffs.append(pbp_reb - float(r.get('reb') or 0))
            fdiffs.append(pbp_pf - float(r.get('pf') or 0) if 'pf' in r else np.nan)
    return {'n_box': len(diffs), 'pts_mae': float(np.mean(np.abs(diffs))) if diffs else None,
            'pts_exact_frac': float(np.mean(np.array(diffs)==0)) if diffs else None,
            'reb_mae': float(np.mean(np.abs(rdiffs))) if rdiffs else None,
            'reb_exact_frac': float(np.mean(np.array(rdiffs)==0)) if rdiffs else None,
            'pf_mae': float(np.nanmean(np.abs(fdiffs))) if fdiffs else None,
            'pf_exact_frac': float(np.nanmean(np.array(fdiffs)==0)) if fdiffs else None}, None

# load box
bx = pd.read_parquet(CACHE/'players.parquet', columns=['gid','pid','team','date','season','starter','min','pts','reb','pf'])
bx['gid']=bx['gid'].astype(str); bx['pid']=bx['pid'].astype(str)
box_by_game = {}
starters_by_game = {}
for gid,g in bx.groupby('gid'):
    box_by_game[gid] = g.to_dict('records')
    ss = {}
    for r in g.itertuples(index=False):
        if int(r.starter or 0)==1:
            ss.setdefault(norm_team(r.team), set()).add(str(r.pid))
    starters_by_game[gid]=ss

# full PBP sample 2023 games
pbp = CACHE/'play_by_play_2024.parquet'
con=duckdb.connect(); con.execute("SET threads=1"); con.execute("SET memory_limit='400MB'")
tm = {str(int(r[0])): norm_team(r[1]) for r in con.execute(f"SELECT DISTINCT home_team_id, home_team_abbrev FROM read_parquet('{pbp}') LIMIT 4").fetchall()}
# get 4 gids with starters
gids = [g for g,ss in starters_by_game.items() if len(ss)==2 and all(len(v)==5 for v in ss.values())][:4]
print('gids',gids)
for gid in gids:
    df=con.execute(f"""SELECT CAST(game_id AS VARCHAR) gid, order_index, period_number, clock_display_value, type_text, team_id, home_team_id, away_team_id, home_team_abbrev, away_team_abbrev, home_score, away_score, scoring_play, score_value, athlete_id_1, athlete_id_2, is_substitution, sub_in_player_id, sub_out_player_id FROM read_parquet('{pbp}') WHERE CAST(game_id AS VARCHAR)=? ORDER BY order_index""",[gid]).df()
    if not len(df): continue
    ht=str(int(df.home_team_id.iloc[0])); at=str(int(df.away_team_id.iloc[0]))
    tmap={ht:norm_team(df.home_team_abbrev.iloc[0]), at:norm_team(df.away_team_abbrev.iloc[0])}
    events=[]
    for idx,r in enumerate(df.itertuples(index=False)):
        per=int(r.period_number) if pd.notna(r.period_number) else 0
        rem=clock_sec(r.clock_display_value)
        if per<1 or rem is None: continue
        plen=720 if per<=4 else 300
        pstart=(per-1)*720 if per<=4 else 2880+(per-5)*300
        rem=max(0,min(rem,plen)); t_abs=pstart+(plen-rem)
        typ=str(r.type_text or '')
        is_sub=bool(r.is_substitution) or ('substitution' in typ.lower())
        ath=[]
        if pd.notna(r.athlete_id_1): ath.append(str(int(r.athlete_id_1)))
        if pd.notna(r.athlete_id_2): ath.append(str(int(r.athlete_id_2)))
        h=float(r.home_score) if pd.notna(r.home_score) else None
        a=float(r.away_score) if pd.notna(r.away_score) else None
        ptsv=float(r.score_value) if (r.scoring_play and pd.notna(r.score_value)) else 0.0
        events.append({'t_abs':t_abs,'idx':idx,'per':per,'kin':'sub' if is_sub else 'other','team_id':str(int(r.team_id)) if pd.notna(r.team_id) else None,'team_n':tmap.get(str(int(r.team_id))) if pd.notna(r.team_id) else None,'h':h,'a':a,'p_in':str(int(r.sub_in_player_id)) if pd.notna(r.sub_in_player_id) else None,'p_out':str(int(r.sub_out_player_id)) if pd.notna(r.sub_out_player_id) else None,'ath':ath,'pts':ptsv,'reb_flag':'rebound' in typ.lower(),'foul_flag':('foul' in typ.lower() and 'technical' not in typ.lower() and 'team' not in typ.lower() and 'delay' not in typ.lower() and 'turnover' not in typ.lower())})
    res,msg=process(gid,events,starters_by_game[gid],box_by_game[gid])
    print(gid,msg,res)
con.close()
