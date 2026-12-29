"""Sparse parsed direction matchups and historical QB pull proxies, offline only."""
from collections import defaultdict
import os
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from engine.matchup.cfb_playbyplay import decay_sum,rate
GROUPS={'DIRECTIONAL':['depth_matched_rate','rush_direction_matched_rate','depth_coverage','rush_direction_coverage'],
        'HAVOC':['opp_havoc','opp_tfl','opp_ff','havoc_rush','havoc_pass'],
        'PULL_STARTER':['prior_pull_rate','gap_pull','player_garbage_share','garbage_gap','prior_qb_share','qb_pull_gap']}
def enabled(group):
    if group not in GROUPS:raise ValueError(group)
    return os.getenv('MATCHUP_Q_'+group,'0').lower() in {'1','true','on','yes'}

def aggregate(path):
    cols=['game_id','game_play_number','pos_team_id','def_pos_team_id','period','pos_score_diff_start','rush','pass','sack','pass_attempt','target','penalty_no_play','kneel_down','statYardage','pass_depth','rush_direction','rusher_player_id','passer_player_id','receiver_player_id','havoc','TFL','forced_fumble']
    f=pq.read_table(path,columns=cols).to_pandas()
    for c in ['game_id','pos_team_id','def_pos_team_id','rusher_player_id','passer_player_id','receiver_player_id']:f[c]=f[c].fillna('').astype(str).str.replace(r'\.0$','',regex=True)
    for c in ['rush','pass','sack','pass_attempt','target','penalty_no_play','kneel_down','havoc','TFL','forced_fumble']:f[c]=f[c].fillna(False).astype(str).str.lower().isin(['true','1','1.0'])
    for c in ['game_play_number','period','pos_score_diff_start','statYardage']:f[c]=pd.to_numeric(f[c],errors='coerce')
    f=f[(f.rush|f['pass']|f.pass_attempt|f.sack)&~f.penalty_no_play&~f.kneel_down].copy()
    f['n']=1.;f['garbage']=(f.pos_score_diff_start.abs()>21).astype(float);f['pass_n']=(f['pass']|f.pass_attempt|f.sack).astype(float);f['rush_n']=f.rush.astype(float)
    f['rush_yards']=f.statYardage.fillna(0)*f.rush_n;f['pass_yards']=f.statYardage.fillna(0)*f.pass_n
    f['early_pass']=((f.period<=3)&(f.pass_n>0)).astype(float)
    counts=['n','garbage','pass_n','rush_n','rush_yards','pass_yards','early_pass']
    for prefix,column,values,flag in [('depth','pass_depth',['short','deep'],'pass_n'),('direction','rush_direction',['left','middle','right'],'rush_n')]:
        for value in values:
            key=prefix+'_'+value;f[key+'_n']=((f[column]==value)&(f[flag]>0)&(f.pos_score_diff_start.abs()<=21)).astype(float)
            f[key+'_yards']=f[key+'_n']*f.statYardage.fillna(0);counts.extend([key+'_n',key+'_yards'])
    # Raw havoc is an event indicator, not sum-of-components scouting havoc.
    f['havoc_n']=f.havoc.astype(float);f['tfl_n']=f.TFL.astype(float);f['ff_n']=f.forced_fumble.astype(float);counts+=['havoc_n','tfl_n','ff_n']
    own=f.groupby(['game_id','pos_team_id'])[counts].sum().reset_index().rename(columns={'pos_team_id':'team'})
    defense=f.groupby(['game_id','def_pos_team_id'])[counts].sum().reset_index().rename(columns={'def_pos_team_id':'team'})
    pulls=[]
    for (gid,tid),z in f.groupby(['game_id','pos_team_id']):
        early=z[(z.period<=3)&(z.pass_n>0)&(z.passer_player_id!='')]
        fourth=z[(z.period==4)&(z.pass_n>0)].sort_values('game_play_number')
        if early.empty or len(fourth)<3 or fourth.iloc[0].pos_score_diff_start<21:continue
        leader=early.passer_player_id.value_counts().index[0]
        pulls.append(dict(game_id=gid,team=tid,pull_games=1.,pulls=float(not (fourth.passer_player_id==leader).any())))
    if pulls:own=own.merge(pd.DataFrame(pulls),on=['game_id','team'],how='left').fillna({'pull_games':0,'pulls':0})
    else:own['pull_games']=0.;own['pulls']=0.
    player=[]
    for field,mask,kind in [('rusher_player_id',f.rush,'rush'),('passer_player_id',f.pass_n>0,'pass'),('receiver_player_id',f.target,'receive')]:
        z=f[mask&(f[field]!='')].groupby(['game_id',field])[counts].sum().reset_index().rename(columns={field:'player_id'});z['kind']=kind;player.append(z)
    return own,defense,pd.concat(player,ignore_index=True)

def build(games,players,own,defense,player,emit_events=None):
    own={(str(r['game_id']),str(r['team'])):r for r in own.to_dict('records')};defense={(str(r['game_id']),str(r['team'])):r for r in defense.to_dict('records')};player={(str(r['game_id']),str(r['player_id']),r['kind']):r for r in player.to_dict('records')}
    dates=defaultdict(list);byevent=defaultdict(list)
    for g in games:
        if g['completed']:dates[g['date']].append(g)
    for r in players:byevent[str(r['event'])].append(r)
    oh=defaultdict(list);dh=defaultdict(list);ph=defaultdict(list);elo=defaultdict(lambda:1500.);output=[];latest=None;league_history=[]
    for day,gs in sorted(dates.items()):
        league=decay_sum(league_history,day);current_ids={str(t['id']) for g in gs for t in g['teams']}
        own_snapshot={tid:dict(decay_sum(oh[tid],day),_league=league) for tid in current_ids}
        def_snapshot={tid:dict(decay_sum(dh[tid],day),_league=league) for tid in current_ids}
        for g in gs:
            eid=str(g['event']);teams={str(t['id']):t for t in g['teams']}
            for r in byevent[eid]:
                if emit_events is not None and eid not in emit_events:continue
                tid=str(r['team']);opp=str(teams[tid]['opponent']);a=own_snapshot[tid];b=def_snapshot[opp];gap=(elo[tid]-elo[opp])/400
                for market,kind in [('player_rush_yds','rush'),('player_pass_yds','pass'),('player_reception_yds','receive')]:
                    if r.get(market) is None:continue
                    pp=dict(decay_sum(ph[(str(r['player_id']),kind)],day),_league=league)
                    deep=rate(pp,'depth_deep_n','n',.15,20);short=rate(pp,'depth_short_n','n',.35,20)
                    dr=deep*rate(b,'depth_deep_yards','depth_deep_n',14)+short*rate(b,'depth_short_yards','depth_short_n',6)
                    rr=sum(rate(pp,'direction_'+d+'_n','n',1/3,20)*rate(b,'direction_'+d+'_yards','direction_'+d+'_n',4.5) for d in ['left','middle','right'])
                    hazard=rate(a,'pulls','pull_games',.15,20);garbage=rate(pp,'garbage','n',.1,20);qbshare=(pp.get('early_pass',0)+5)/(a.get('early_pass',0)+10)
                    havoc=rate(b,'havoc_n','n',.12)
                    output.append(dict(event=eid,player_id=str(r['player_id']),date=day,market=market,specific_asof=latest,depth_matched_rate=dr,rush_direction_matched_rate=rr,depth_coverage=rate(pp,'depth_short_n','n',0,20)+rate(pp,'depth_deep_n','n',0,20),rush_direction_coverage=sum(rate(pp,'direction_'+d+'_n','n',0,20) for d in ['left','middle','right']),opp_havoc=havoc,opp_tfl=rate(b,'tfl_n','n',.08),opp_ff=rate(b,'ff_n','n',.005),havoc_rush=havoc*rate(a,'rush_yards','rush_n',4.5),havoc_pass=havoc*rate(a,'pass_yards','pass_n',7),prior_pull_rate=hazard,gap_pull=gap*hazard,player_garbage_share=garbage,garbage_gap=gap*garbage,prior_qb_share=qbshare,qb_pull_gap=gap*hazard*qbshare))
        for g in gs:
            eid=str(g['event']);teams={str(t['id']):t for t in g['teams']};updates={}
            for tid,t in teams.items():
                if (eid,tid) in own:oh[tid].append(dict(own[(eid,tid)],date=day))
                if (eid,tid) in defense:dh[tid].append(dict(defense[(eid,tid)],date=day))
                op=teams[str(t['opponent'])]
                if t.get('score') is not None and op.get('score') is not None:
                    updates[tid]=24*((1 if t['score']>op['score'] else 0 if t['score']<op['score'] else .5)-1/(1+10**((elo[str(op['id'])]-elo[tid])/400)))
            for tid,delta in updates.items():elo[tid]+=delta
            for r in byevent[eid]:
                for kind in ['rush','pass','receive']:
                    key=(eid,str(r['player_id']),kind)
                    if key in player:ph[(str(r['player_id']),kind)].append(dict(player[key],date=day))
        pooled=defaultdict(float)
        for g in gs:
            for t in g['teams']:
                for k,v in own.get((str(g['event']),str(t['id'])),{}).items():
                    if isinstance(v,(float,int)) and np.isfinite(v):pooled[k]+=v
        pooled['date']=day;league_history.append(dict(pooled))
        latest=day
    return pd.DataFrame(output)
