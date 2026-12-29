"""Research-only NHL matchup interactions. All switches default OFF.

Input records are completed historical player games, never current-game exposure.
"""
import math
import os
from datetime import date
from collections import defaultdict

FLAGS={k:'NHL_MATCHUP_O_'+k.upper() for k in ('position_shots','archetype_shots','position_points','rate_exposure','last_change','finisher_points')}

def enabled(name):
    return os.getenv(FLAGS[name], '0').lower() in ('1','true','yes')

def implied_total(total, home_spread, home):
    """Negative home spread means favored home team."""
    return (float(total) + (-float(home_spread) if home else float(home_spread)))/2

class MatchupState:
    def __init__(self):
        self.players=defaultdict(list)
        self.allowed=defaultdict(list)
        self.league=[]
        self.cache={}

    @staticmethod
    def weight(r,cut):
        return 2**(-((date.fromisoformat(cut)-date.fromisoformat(r['date'])).days)/30)

    def own(self,pid,pos,cut):
        h=[r for r in self.players[pid] if r['date']<cut]
        prior=.10 if pos=='D' else .13
        w=[self.weight(r,cut) for r in h]
        rate=(300*prior+sum(a*r['sog'] for a,r in zip(w,h)))/(300+sum(a*r['toi'] for a,r in zip(w,h)))
        goals=sum(a*r['goals'] for a,r in zip(w,h));points=sum(a*r['points'] for a,r in zip(w,h))
        toi=(14*5+sum(a*r['toi'] for a,r in zip(w,h)))/(5+sum(w))
        return rate,toi,(goals+2)/(points+5)

    def features(self,pid,pos,opp,cut):
        pos='D' if pos=='D' else 'F'
        rate,toi,finish=self.own(pid,pos,cut)
        arch='high' if rate>=.15 else 'low'
        if cut not in self.cache:
            totals=defaultdict(lambda:defaultdict(float));latest='1900-01-01'
            for r in self.league:
                if r['date']>=cut:continue
                latest=max(latest,r['date']);w=self.weight(r,cut)
                for key in [('league',None),('league',r['pos']),(r['opp'],None),(r['opp'],r['pos']),('arch',r['opp'],r['arch']),('arch',r['opp'],None)]:
                    for stat in ('sog','points','toi','expected'):totals[key][stat]+=w*r[stat]
            self.cache[cut]=(totals,latest)
        totals,latest=self.cache[cut]
        def ratio(stat,position=None):
            prior=(.10 if pos=='D' else .13) if stat=='sog' else (.025 if pos=='D' else .04)
            ls=totals[('league',position)];os=totals[(opp,position)]
            lr=(300*prior+ls[stat])/(300+ls['toi'])
            return ((600*lr+os[stat])/(600+os['toi']))/lr
        def residual(typ=None):
            h=totals[('arch',opp,typ)]
            return (100+h['sog'])/(100+h['expected'])
        shot=ratio('sog',pos)/ratio('sog')
        point=ratio('points',pos)/ratio('points')
        archetype=residual(arch)/residual()
        return dict(position_shots=shot,archetype_shots=archetype,position_points=point,
                    rate_exposure=shot**min(2,max(.5,rate/(.10 if pos=='D' else .13))),
                    last_change=archetype,finisher_points=point**(.5+finish),asof=latest,
                    own_rate=rate,expected_toi=toi,position=pos,archetype=arch)

    def update(self,records):
        self.cache.clear()
        # Expectations are computed before any of this date's records enter state.
        batch=[]
        for row in records:
            r=dict(row);rate,toi,_=self.own(r['pid'],r['pos'],r['date'])
            r.update(expected=rate*toi,arch='high' if rate>=.15 else 'low')
            batch.append(r)
        for r in batch:
            self.players[r['pid']].append(r);self.allowed[r['opp']].append(r);self.league.append(r)

def multiplier(features,name,home=False,force=False):
    if not force and not enabled(name):return 1.
    if name=='last_change' and home:return 1.
    return min(1.15,max(.85,math.exp(.25*math.log(max(features[name],1e-9)))))
