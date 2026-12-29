"""As-of shot-location / attempt suppression interactions from public NHL PBP."""
import math
from collections import defaultdict
from datetime import date

NAMES=('attempt_suppression','slot_archetype','pp_context')

def extract(game):
    teams={r['playerId']:(r['teamId'],'D' if r['positionCode']=='D' else 'F') for r in game.get('rosterSpots',[]) if r.get('positionCode')!='G'}
    home=game['homeTeam']['id'];away=game['awayTeam']['id'];ab={home:game['homeTeam']['abbrev'],away:game['awayTeam']['abbrev']}
    counts=defaultdict(lambda:defaultdict(float))
    for play in game.get('plays',[]):
        if play.get('periodDescriptor',{}).get('periodType')=='SO':continue
        typ=play.get('typeDescKey')
        if typ not in ('shot-on-goal','goal','blocked-shot','missed-shot'):continue
        d=play.get('details',{});pid=d.get('shootingPlayerId',d.get('scoringPlayerId'))
        if pid not in teams:continue
        team,pos=teams[pid];opp=away if team==home else home
        c=counts[(pid,pos,ab[opp])];c['attempts']+=1
        c['target']+=typ in ('shot-on-goal','goal')
        if 'xCoord' in d and 'yCoord' in d:
            c['located']+=1;c['slot']+=abs(d['xCoord'])>=69 and abs(d['yCoord'])<=20
        code=str(play.get('situationCode',''))
        if len(code)==4 and code.isdigit():
            a,h=int(code[1]),int(code[2]);c['pp']+=(h>a if team==home else a>h)
    return [dict(pid=pid,pos=pos,opp=opp,**dict(c)) for (pid,pos,opp),c in counts.items()]

class PBPState:
    def __init__(self):self.rows=[];self.cache={}
    def add(self,day,records):
        self.rows.extend(dict(r,date=day) for r in records);self.cache.clear()
    def features(self,pid,pos,opp,cut):
        if cut not in self.cache:
            agg=defaultdict(lambda:defaultdict(float));asof='1900-01-01'
            for r in self.rows:
                if r['date']>=cut:continue
                asof=max(asof,r['date']);w=2**(-(date.fromisoformat(cut)-date.fromisoformat(r['date'])).days/30)
                for key in [('player',r['pid']),('opp',r['opp'],r['pos']),('opp',r['opp'],None),('league',r['pos']),('league',None)]:
                    for k in ('attempts','target','located','slot','pp'):agg[key][k]+=w*r.get(k,0)
            self.cache[cut]=(agg,asof)
        agg,asof=self.cache[cut];own=agg[('player',pid)]
        def lr(key,den,pos):
            a=agg[('league',pos)]
            return (a[key]+100*(.5 if key=='target' else .25 if key=='slot' else .2))/(a[den]+100)
        def rr(key,den,pos):
            prior=lr(key,den,pos);a=agg[('opp',opp,pos)]
            return ((a[key]+200*prior)/(a[den]+200))/prior
        target=rr('target','attempts',pos)/rr('target','attempts',None)
        slot=(own['slot']+50*lr('slot','located',pos))/(own['located']+50)
        pp=(own['pp']+50*lr('pp','attempts',pos))/(own['attempts']+50)
        return dict(attempt_suppression=target,slot_archetype=rr('slot','located',pos)**slot,pp_context=rr('pp','attempts',pos)**pp,asof=asof)

def multiplier(features,name,force=False):
    import os
    if not force and os.getenv('NHL_MATCHUP_O_'+name.upper(),'0').lower() not in ('1','true','yes'):return 1.
    return min(1.15,max(.85,math.exp(.25*math.log(max(features[name],1e-9)))))


def market_quote(value):
    if value is None:return None
    value=float(value)
    return value if math.isfinite(value) else None
