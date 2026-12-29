"""N announced-OUT role and validated-Q1 on/off hypotheses; DEFAULT OFF."""
from collections import defaultdict
import os

import numpy as np
from scipy.special import expit,logit

from engine.matchup.nba_granular import State,Decayed,STATS,tail,ordinal
from models.harness import norm_name

GROUPS={'announced_role_out':tuple(range(5)),'q1_onoff_out':(5,6,7),'rotation_interactions':tuple(range(8))}


def apply(p,mu,line,stat,side,group,delta):
    if group not in GROUPS:raise ValueError(group)
    if os.getenv('NBA_MATCHUP_N_'+group.upper(),'0').lower() not in ('1','true','yes','on'):return float(p)
    a=float(tail(mu,line,stat));b=float(tail(mu*(1+np.clip(delta,-.15,.15)),line,stat))
    shift=logit(np.clip(b,1e-6,1-1e-6))-logit(np.clip(a,1e-6,1-1e-6))
    return float(expit(logit(np.clip(p,1e-6,1-1e-6))+(1 if side=='over' else -1)*shift))


class Rotation:
    def __init__(self,cities=None):
        self.base=State(cities)
        self.roster=defaultdict(set)
        self.context=Decayed(11,90.)
        self.q1=Decayed(5,90.)

    def make(self,pid,team,day,status,known):
        own=self.base.profile(pid,day)
        if own is None or own['team']!=team:return None
        eligible=[]
        if known:
            for other in self.roster[team]:
                if other==pid:continue
                h=self.base.players[other]
                if not h or h[-1]['team']!=team or len(h)<3 or ordinal(day)-ordinal(h[-1]['date'])>30:continue
                p=self.base.profile(other,day)
                if not p or p['mean']<15:continue
                report=status.get(norm_name(h[-1]['name']),{})
                if report.get('status','').lower()!='out' or 'g league' in report.get('detail','').lower():continue
                eligible.append((other,p))
        labels=[any(p['rates'][2]>.18 for _,p in eligible),any(p['position']=='C' for _,p in eligible),any(p['role']==own['role'] for _,p in eligible)]
        missing_creator=sum(p['mean'] for _,p in eligible if p['rates'][2]>.18)/240
        missing_role=sum(p['mean'] for _,p in eligible if p['role']==own['role'])/240
        x=[];paired=0
        role_res=[]
        for k,yes in enumerate(labels):
            a=self.context.at((pid,k),day)
            role_res.append((a[:5]+450*own['rates'])/(a[5:10]+450*own['rates'])-1 if yes else np.zeros(5))
        onoff=np.zeros(5)
        for other,p in eligible:
            on=self.q1.at((pid,other,True),day);off=self.q1.at((pid,other,False),day)
            if on[-1]+off[-1]<30:continue
            paired+=1
            # PBP columns PTS/REB/AST/3PM; PRA remains observed sum.
            onrate=(on[:4]+450*own['rates'][:4])/(on[-1]+450)
            offrate=(off[:4]+450*own['rates'][:4])/(off[-1]+450)
            delta=np.r_[offrate-onrate,sum(offrate[:3]-onrate[:3])]
            onoff+=delta/np.maximum(.01,own['rates'])*p['mean']/240
        for j in range(5):
            x.append(np.clip([role_res[0][j],role_res[1][j],role_res[2][j],missing_creator*own['rates'][2]/.11,
                 missing_role*own['fga']/.37,onoff[j],onoff[j]*own['starts'],onoff[j]*(own['rates'][j]/max(.01,self.base.league_rates()[j])-1)],-3,3).tolist())
        return dict(x=x,labels=labels,known_report=bool(known),outs=[o for o,p in eligible],named_pairs=paired,
                    mu=(own['rates']*own['mean']).tolist(),rates=own['rates'].tolist(),prior_date=own['prior_date'],asof=self.base.last_date)

    def update(self,rows,features,q1games):
        if not rows:return
        day=rows[0]['date']
        for r in rows:
            f=features.get((r['gid'],r['pid']))
            if not f:continue
            value=np.r_[[r[s] for s in STATS],np.array(f['rates'])*r['minutes'],r['minutes']]
            for k,yes in enumerate(f['labels']):
                if yes:self.context.add((r['pid'],k),day,value)
        # Every PBP update follows ALL pregame queries on that PT date.
        for g in q1games:
            assert g['date']==day
            for pair in g['pairs']:
                self.q1.add((pair['pid'],pair['teammate'],bool(pair['on'])),day,pair['stats']+[pair['minutes']])
        self.base.update_day(rows,{})
        for r in rows:self.roster[r['team']].add(r['pid'])
