"""Research crew residuals, past events only; target-final crew = oracle identity."""
from collections import defaultdict
from engine.matchup.nhl_O2_features import weight
class CrewState:
    def __init__(self):self.refs=defaultdict(list);self.teams=defaultdict(list)
    def team_rate(self,team,cut):
        h=[r for r in self.teams[team] if r['date']<cut]
        return (60+sum(weight(r['date'],cut)*r['calls'] for r in h))/(20+sum(weight(r['date'],cut) for r in h))
    def expected(self,teams,cut):return sum(self.team_rate(t,cut) for t in teams)
    def add(self,date,teams,calls,refs):
        expected=self.expected(teams,date)
        for ref in set(refs):self.refs[ref].append(dict(date=date,calls=sum(calls.values()),expected=expected))
        for t in teams:self.teams[t].append(dict(date=date,calls=calls.get(t,0)))
    def feature(self,refs,cut):
        ratios=[];asof='1900-01-01';counts=[]
        for ref in set(refs):
            h=[r for r in self.refs[ref] if r['date']<cut]
            asof=max([asof]+[r['date'] for r in h]);counts.append(len(h))
            a=sum(weight(r['date'],cut)*r['calls'] for r in h);b=sum(weight(r['date'],cut)*r['expected'] for r in h)
            ratios.append((a+40*6)/(b+40*6))
        return dict(ratio=sum(ratios)/len(ratios) if ratios else 1.,asof=asof,prior_games=counts,assignment_certified=False)

def crew_multiplier(feature,ppshare,stat,force=False):
    import os
    flag='NHL_MATCHUP_O2_REFEREE_'+stat.upper()
    if not force and os.getenv(flag,'0').lower() not in ('1','true','yes'):return 1.
    return min(1.15,max(.85,(feature['ratio']**ppshare)**.25))
