"""Public PBP raw-field aggregates; excludes EPA/WPA and current-game features."""
from collections import defaultdict
import datetime as dt
import os
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

GROUPS={
 'CLOCK':['own_clock','opp_clock','clock_share','own_possession_clock','opp_possession_clock'],
 'TRENCH':['own_rush_rate','opp_rush_rate','rush_rate_match','own_pass_rate','opp_pass_rate','pass_rate_match'],
 'CONVERSION':['own_third','opp_third','third_match','own_penalty','opp_penalty'],
 'PBP_TEMPO':['own_clock','opp_clock','clock_share','own_plays','opp_plays'],
 'PBP_TRENCH':['rush_success_match','pass_success_match','rush_explosive_match','pass_explosive_match','sack_match'],
 'PBP_ROLE':['scramble_share','designed_rush_share','scramble_defense','scramble_match'],
 'PBP_AIR':['player_adot','player_yac','opp_adot','opp_yac','depth_match','yac_match','air_missing'],
 'PBP_REDZONE':['player_rz_share','opp_rz_success','rz_interaction']}
GROUPS['TEAM_ALL']=list(dict.fromkeys(c for g,cs in GROUPS.items() if g in ['CLOCK','TRENCH','CONVERSION'] for c in cs))
GROUPS['PBP_ALL']=list(dict.fromkeys(c for g,cs in GROUPS.items() if g.startswith('PBP_') for c in cs))
def enabled(group):
    if group not in GROUPS:raise ValueError(group)
    return os.getenv('MATCHUP_Q_'+group,'0').lower() in {'1','true','on','yes'}

COLS=['game_id','game_play_number','pos_team_id','def_pos_team_id','period','down','distance','pos_score_diff_start','rush','pass','sack','statYardage','yds_rushed','pass_attempt','penalty_no_play','kneel_down','clock.minutes','clock.seconds','drive.id','text','rusher_player_id','receiver_player_id','passer_player_id','air_yards','yards_after_catch','start.yardsToEndzone','target','penalty_flag','yds_penalty']

def aggregate(path):
    f=pq.read_table(path,columns=COLS).to_pandas()
    for c in ['game_id','pos_team_id','def_pos_team_id','rusher_player_id','receiver_player_id','passer_player_id']:
        f[c]=f[c].fillna('').astype(str).str.replace(r'\.0$','',regex=True)
    for c in ['rush','pass','sack','pass_attempt','penalty_no_play','kneel_down','target','penalty_flag']:
        f[c]=f[c].fillna(False).astype(str).str.lower().isin(['true','1','1.0'])
    for c in ['game_play_number','period','down','distance','pos_score_diff_start','statYardage','yds_rushed','clock.minutes','clock.seconds','air_yards','yards_after_catch','start.yardsToEndzone','yds_penalty']:
        f[c]=pd.to_numeric(f[c],errors='coerce')
    f=f.sort_values(['game_id','game_play_number'],kind='stable')
    prev=f.shift();clock=f['clock.minutes']*60+f['clock.seconds'];delta=clock.shift()-clock
    valid=(prev.game_id==f.game_id)&(prev['drive.id']==f['drive.id'])&(prev.period==f.period)&(prev.pos_team_id==f.pos_team_id)&delta.between(.001,60)
    f['clock_sum']=delta.where(valid,0);f['clock_n']=valid.astype(int)
    f=f[(f.rush|f['pass']|f.sack|f.pass_attempt)&~f.penalty_no_play&~f.kneel_down&(f.pos_score_diff_start.abs()<=21)&f.down.between(1,4)&(f.distance>0)].copy()
    f['n']=1.;f['run_n']=f.rush.astype(float);f['pass_n']=(f['pass']|f.sack|f.pass_attempt).astype(float)
    threshold=np.where(f.down==1,.5,np.where(f.down==2,.7,1.))
    f['success']=(f.statYardage>=threshold*f.distance).astype(float)
    f['run_success']=f.success*f.run_n;f['pass_success']=f.success*f.pass_n
    f['run_explosive']=(f.statYardage>=10)*f.run_n;f['pass_explosive']=(f.statYardage>=20)*f.pass_n
    f['sack_n']=f.sack.astype(float);f['run_yards']=f.statYardage.fillna(0)*f.run_n;f['pass_yards']=f.statYardage.fillna(0)*f.pass_n
    f['scramble_n']=(f.text.fillna('').str.contains('scrambl',case=False)&f.rush).astype(float)
    f['air_n']=f.air_yards.notna().astype(float);f['air_sum']=f.air_yards.fillna(0)
    f['yac_n']=f.yards_after_catch.notna().astype(float);f['yac_sum']=f.yards_after_catch.fillna(0)
    f['rz_n']=(f['start.yardsToEndzone']<=20).astype(float);f['rz_success']=f.success*f.rz_n
    f['third_n']=(f.down==3).astype(float);f['third_success']=(f.statYardage>=f.distance)*f.third_n
    f['penalty_sum']=f.yds_penalty.fillna(0).abs();f['penalty_n']=f.penalty_flag.astype(float)
    sums=['n','clock_sum','clock_n','run_n','pass_n','run_success','pass_success','run_explosive','pass_explosive','sack_n','run_yards','pass_yards','scramble_n','air_n','air_sum','yac_n','yac_sum','rz_n','rz_success','third_n','third_success','penalty_sum','penalty_n']
    own=f.groupby(['game_id','pos_team_id'])[sums].sum().reset_index().rename(columns={'pos_team_id':'team'})
    defense=f.groupby(['game_id','def_pos_team_id'])[sums].sum().reset_index().rename(columns={'def_pos_team_id':'team'})
    player=[]
    for field,mask,kind in [('rusher_player_id',f.rush,'rush'),('passer_player_id',f['pass']|f.sack|f.pass_attempt,'pass'),('receiver_player_id',f.target,'receive')]:
        z=f[mask&(f[field]!='')].groupby(['game_id','pos_team_id',field])[sums].sum().reset_index().rename(columns={'pos_team_id':'team',field:'player_id'})
        z['kind']=kind;player.append(z)
    return own,defense,pd.concat(player,ignore_index=True)

def decay_sum(history,day):
    if not history:return {}
    out=defaultdict(float)
    for r in history[-30:]:
        w=2**(-(dt.date.fromisoformat(day)-dt.date.fromisoformat(r['date'])).days/42)
        for k,v in r.items():
            if isinstance(v,(float,int)) and np.isfinite(v):out[k]+=w*v
    return out

def rate(h,num,den,prior,units=100):
    league=h.get('_league',{})
    if num!=den and league.get(den,0)>0:prior=(league.get(num,0)+prior*units)/(league[den]+units)
    return (h.get(num,0)+prior*units)/(h.get(den,0)+units)

def build(games,players,own,defense,player,emit_events=None):
    """Each game's rows emitted before any of its PT date enters history."""
    op={(str(r['game_id']),str(r['team'])):r for r in own.to_dict('records')}
    de={(str(r['game_id']),str(r['team'])):r for r in defense.to_dict('records')}
    pl={(str(r['game_id']),str(r['player_id']),r['kind']):r for r in player.to_dict('records')}
    rows=defaultdict(list);dates=defaultdict(list)
    for r in players:rows[str(r['event'])].append(r)
    for g in games:
        if g['completed']:dates[g['date']].append(g)
    oh=defaultdict(list);dh=defaultdict(list);ph=defaultdict(list);result=[];latest=None;league_history=[]
    for day,gs in sorted(dates.items()):
        league=decay_sum(league_history,day);current_ids={str(t['id']) for g in gs for t in g['teams']}
        own_snapshot={tid:dict(decay_sum(oh[tid],day),_league=league) for tid in current_ids}
        def_snapshot={tid:dict(decay_sum(dh[tid],day),_league=league) for tid in current_ids}
        for g in gs:
            eid=str(g['event']);teams={str(t['id']):t for t in g['teams']}
            for r in rows[eid]:
                if emit_events is not None and eid not in emit_events:continue
                tid=str(r['team']);opp=str(teams[tid]['opponent']);a=own_snapshot[tid];b=def_snapshot[opp];other=own_snapshot[opp]
                for market,kind in [('player_rush_yds','rush'),('player_pass_yds','pass'),('player_reception_yds','receive')]:
                    if r.get(market) is None:continue
                    pp=dict(decay_sum(ph[(str(r['player_id']),kind)],day),_league=league)
                    den='run_n' if kind=='rush' else 'pass_n' if kind=='pass' else 'n'
                    share=rate(pp,'n','n',.2,20) if not ph[(str(r['player_id']),kind)] else min(1,(pp.get('n',0)+4)/(a.get(den,0)+20))
                    clock=rate(a,'clock_sum','clock_n',28);oclock=rate(other,'clock_sum','clock_n',28)
                    ar=rate(a,'run_yards','run_n',4.5);br=rate(b,'run_yards','run_n',4.5);ap=rate(a,'pass_yards','pass_n',7);bp=rate(b,'pass_yards','pass_n',7)
                    adot=rate(pp,'air_sum','air_n',8,20);yac=rate(pp,'yac_sum','yac_n',5,20);oadot=rate(b,'air_sum','air_n',8);oyac=rate(b,'yac_sum','yac_n',5)
                    scramble=rate(pp,'scramble_n','run_n',.05,20);scrdef=rate(b,'scramble_n','run_n',.05)
                    rzshare=(pp.get('rz_n',0)+2)/(a.get('rz_n',0)+20);rzdef=rate(b,'rz_success','rz_n',.45)
                    result.append(dict(event=eid,date=day,player_id=str(r['player_id']),market=market,pbp_asof=latest,
                        own_clock=clock,opp_clock=oclock,clock_share=(clock+oclock)*share,
                        own_possession_clock=rate(a,'possession_seconds','box_plays',28),opp_possession_clock=rate(other,'possession_seconds','box_plays',28),
                        own_rush_rate=ar,opp_rush_rate=br,rush_rate_match=ar*br/4.5,own_pass_rate=ap,opp_pass_rate=bp,pass_rate_match=ap*bp/7,
                        own_third=rate(a,'third_success','third_n',.4),opp_third=rate(b,'third_success','third_n',.4),third_match=rate(a,'third_success','third_n',.4)*rate(b,'third_success','third_n',.4),own_penalty=rate(a,'penalty_sum','n',.4),opp_penalty=rate(b,'penalty_sum','n',.4),
                        own_plays=rate(a,'n','games',60,3),opp_plays=rate(other,'n','games',60,3),
                        rush_success_match=rate(a,'run_success','run_n',.45)*rate(b,'run_success','run_n',.45),pass_success_match=rate(a,'pass_success','pass_n',.45)*rate(b,'pass_success','pass_n',.45),
                        rush_explosive_match=rate(a,'run_explosive','run_n',.12)*rate(b,'run_explosive','run_n',.12),pass_explosive_match=rate(a,'pass_explosive','pass_n',.12)*rate(b,'pass_explosive','pass_n',.12),sack_match=rate(a,'sack_n','pass_n',.06)*rate(b,'sack_n','pass_n',.06),
                        scramble_share=scramble,designed_rush_share=1-scramble,scramble_defense=scrdef,scramble_match=scramble*scrdef,
                        player_adot=adot,player_yac=yac,opp_adot=oadot,opp_yac=oyac,depth_match=adot*oadot/8,yac_match=yac*oyac/5,air_missing=int(pp.get('air_n',0)==0),player_rz_share=rzshare,opp_rz_success=rzdef,rz_interaction=rzshare*rzdef))
        for g in gs:
            eid=str(g['event'])
            for t in g['teams']:
                tid=str(t['id']);a=op.get((eid,tid),{});b=de.get((eid,tid),{})
                if a:
                    a=dict(a,date=day,games=1)
                    st=t.get('stats',{});top=str(st.get('possessionTime','')).split(':')
                    try:seconds=int(top[0])*60+int(top[1]);a.update(possession_seconds=seconds,box_plays=float(st.get('rushingAttempts',0))+float(str(st.get('completionAttempts','0/0')).split('/')[-1]))
                    except (ValueError,IndexError):pass
                    oh[tid].append(a)
                if b:dh[tid].append(dict(b,date=day))
            for r in rows[eid]:
                for kind in ['rush','pass','receive']:
                    z=pl.get((eid,str(r['player_id']),kind))
                    if z:ph[(str(r['player_id']),kind)].append(dict(z,date=day))
        pooled=defaultdict(float)
        for g in gs:
            for t in g['teams']:
                for k,v in (oh[str(t['id'])][-1] if (str(g['event']),str(t['id'])) in op else {}).items():
                    if isinstance(v,(float,int)) and np.isfinite(v):pooled[k]+=v
        pooled['date']=day;pooled['games']=sum((str(g['event']),str(t['id'])) in op for g in gs for t in g['teams']);league_history.append(dict(pooled))
        latest=day
    return pd.DataFrame(result)
