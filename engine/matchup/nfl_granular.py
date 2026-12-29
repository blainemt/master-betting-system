"""Pregame archetype rate/exposure research. All experimental flags default OFF."""
import os
from collections import defaultdict
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

GROUPS={'archetype_efficiency':['def_eff'], 'archetype_volume':['def_vol'],
'rate_exposure':['def_eff','def_vol','rate_exposure'],
'player_defender':['player_eff','def_eff','player_defender'],
'role_volume':['player_vol','def_vol','role_volume'],
'position_tail':['is_rb','is_te','is_qb','tail_rb','tail_te','tail_qb'],
'granular':['def_eff','def_vol','player_eff','player_vol','rate_exposure','player_defender','role_volume']}
GROUPS['combined']=GROUPS['granular']+GROUPS['position_tail']

def enabled(name):
    if name not in GROUPS: raise ValueError(name)
    return os.getenv('MATCHUP_P_'+name.upper(),'0').lower() in ('1','true','on')

def archetype(position,adot,carries):
    if position=='WR':return 'WR_deep' if adot>=12 else 'WR_short' if adot<8 else 'WR_mid'
    if position=='RB':return 'RB_lead' if carries>=12 else 'RB_complement'
    return position

def build_features(raw,games):
    """Emit queries before updating a complete PT date batch; decayed explicit priors."""
    players=defaultdict(list);defenses=defaultdict(list);league=defaultdict(list);out=[]
    def sums(history,day):
        if not history:return np.zeros(6)
        a=np.array([x[1] for x in history]);w=np.exp2(-np.array([(day-x[0]).days for x in history])/56.)
        return (a*w[:,None]).sum(0)
    def rates(v,prior,op=20.,gp=4.):
        return np.array([(v[0]+op*prior[0])/(v[1]+op),(v[1]+gp*prior[1])/(v[2]+gp),
                         (v[3]+op*prior[2])/(v[4]+op),(v[4]+gp*prior[3])/(v[2]+gp)])
    for date,batch in raw.sort_values(['date','game_id','player_id']).groupby('date'):
        day=pd.Timestamp(date);pending=[]
        for r in batch.to_dict('records'):
            h=players[r['player_id']];p=sums(h,day)
            # Air yards and carries only come from earlier player games.
            ah=[x for x in h if (day-x[0]).days<=365]
            adot=sum(x[2] for x in ah)/(sum(x[1][1] for x in ah)+1e-9) if ah else 8.
            carries=sum(x[1][4] for x in ah)/len(ah) if ah else 0.
            role=archetype(r['position'],adot,carries);g=games.loc[r['game_id']]
            opp=g.away_team if r['team']==g.home_team else g.home_team
            lv=sums(league[role],day);prior=np.array([lv[0]/lv[1] if lv[1] else 7.5,lv[1]/lv[2] if lv[2] else 4.,lv[3]/lv[4] if lv[4] else 4.2,lv[4]/lv[2] if lv[2] else 8.])
            pr=rates(p,prior);dv=sums(defenses[(opp,role)],day);dr=rates(dv,prior,100.,12.)
            out.append(dict(game_id=r['game_id'],player_id=r['player_id'],archetype=role,position=r['position'],p_rec_eff=pr[0],p_rec_vol=pr[1],p_rush_eff=pr[2],p_rush_vol=pr[3],d_rec_eff=dr[0]-prior[0],d_rec_vol=dr[1]-prior[1],d_rush_eff=dr[2]-prior[2],d_rush_vol=dr[3]-prior[3],feature_date=max((str(x[0].date()) for x in h),default='1900-01-01')))
            val=np.array([r.get('receiving_yards',0),r.get('targets',0),1,r.get('rushing_yards',0),r.get('carries',0),0.],float)
            pending.append((r,role,opp,val))
        for r,role,opp,val in pending:
            players[r['player_id']].append((day,val,float(r.get('receiving_air_yards',0))))
            defenses[(opp,role)].append((day,val));league[role].append((day,val))
    return pd.DataFrame(out)

def design(d):
    d=d.copy();rush=d.market.eq('player_rush_yds')
    for dest,a,b in [('def_eff','d_rush_eff','d_rec_eff'),('def_vol','d_rush_vol','d_rec_vol'),('player_eff','p_rush_eff','p_rec_eff'),('player_vol','p_rush_vol','p_rec_vol')]:d[dest]=np.where(rush,d[a],d[b])
    d['rate_exposure']=d.def_eff*d.def_vol;d['player_defender']=d.player_eff*d.def_eff;d['role_volume']=d.player_vol*d.def_vol
    for pos in ('RB','TE','QB'):
        d['is_'+pos.lower()]=(d.position==pos).astype(float);d['tail_'+pos.lower()]=d['is_'+pos.lower()]*logit(d.market_p.clip(.001,.999))
    return d

def offset_predict(train,test,cols):
    assert train.date.max()<test.date.min()
    x=train[cols].to_numpy(float);z=test[cols].to_numpy(float);mean=x.mean(0);sd=x.std(0);sd[sd<1e-6]=1
    x=(x-mean)/sd;z=(z-mean)/sd;y=train.truth.to_numpy(float);offset=logit(train.market_p.clip(.001,.999));w=np.exp2(-(pd.Timestamp(test.date.min())-pd.to_datetime(train.date)).dt.days.to_numpy()/112.)
    def obj(b):
        eta=offset+x@b;p=expit(eta)
        return float(np.sum(w*(np.logaddexp(0,eta)-y*eta))+10*np.sum(b*b)),x.T@(w*(p-y))+20*b
    fit=minimize(obj,np.zeros(x.shape[1]),jac=True,method='L-BFGS-B')
    if not fit.success:raise RuntimeError(fit.message)
    return expit(logit(test.market_p.clip(.001,.999))+np.clip(z@fit.x,-.35,.35))

def apply_candidate(name,incumbent,candidate):
    """Optional future hook; this research wave supplies no live caller."""
    if not enabled(name):return incumbent
    value=float(candidate)
    if not np.isfinite(value) or not 0<=value<=1:raise ValueError('Invalid candidate probability')
    return value
