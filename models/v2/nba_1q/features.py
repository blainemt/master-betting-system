"""Features computed in date batches: no same-day boxscore can enter a forecast."""
from collections import defaultdict
import numpy as np
import pandas as pd
STATS=('points','rebounds')
FEATURES=['home','rest','starter_expected','minutes_expected','q1_minutes_expected','team_pace_expected','opp_pace_expected','opp_points_allowed','opp_rebounds_allowed']+[s+'_'+k for s in STATS for k in ('full5','full10','q5','q10','share','projection')]
def make_features(df):
    players=defaultdict(list); teams=defaultdict(list); roles=defaultdict(lambda: defaultdict(float)); result=[]
    for date,batch in df.sort_values(['date','game_id','player_id']).groupby('date',sort=True):
        for r in batch.to_dict('records'):
            hist=players[r['player_id']]; recent=hist[-10:]; role=roles[r['position']]; f={**r,'feature_max_date':hist[-1]['date'] if hist else '', 'history_n':len(hist)}
            def avg(key,default,n=10): return float(np.mean([h[key] for h in hist[-n:]])) if hist else default
            prior_starter=avg('starter',0.5,5); f.update(starter_expected=prior_starter,home=r['home'],rest=min(14,(pd.Timestamp(date)-pd.Timestamp(hist[-1]['date'])).days) if hist else 7,minutes_expected=avg('full_minutes',20),q1_minutes_expected=avg('q1_minutes',5))
            for key,team,field,default in [('team_pace_expected',r['team'],'team_pace',25),('opp_pace_expected',r['opponent'],'team_pace',25),('opp_points_allowed',r['opponent'],'allowed_points',27),('opp_rebounds_allowed',r['opponent'],'allowed_rebounds',11)]:
                ts=teams[team][-10:]; f[key]=float(np.mean([x[field] for x in ts])) if ts else default
            for stat in STATS:
                prior=(role[stat]+2.7)/(role['full_'+stat]+10) if role else .27
                share=(sum(x[stat] for x in recent)+prior*60)/(sum(x['full_'+stat] for x in recent)+60)
                f.update({stat+'_full5':avg('full_'+stat,10 if stat=='points' else 4,5),stat+'_full10':avg('full_'+stat,10 if stat=='points' else 4),stat+'_q5':avg(stat,2.7 if stat=='points' else 1.08,5),stat+'_q10':avg(stat,2.7 if stat=='points' else 1.08),stat+'_share':share,stat+'_projection':avg('full_'+stat,10 if stat=='points' else 4)*share})
            result.append(f)
        for r in batch.to_dict('records'):
            players[r['player_id']].append(r)
            for stat in STATS:
                roles[r['position']][stat]+=r[stat]; roles[r['position']]['full_'+stat]+=r['full_'+stat]
        for (_,team),g in batch.groupby(['game_id','team']):
            opponents=batch[(batch.game_id==g.game_id.iloc[0])&(batch.team!=team)]
            teams[team].append(dict(team_pace=g.team_pace.iloc[0],allowed_points=float(opponents.points.sum()),allowed_rebounds=float(opponents.rebounds.sum())))
    return pd.DataFrame(result)
