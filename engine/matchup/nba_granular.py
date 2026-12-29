"""N research candidates. No production caller; every switch defaults OFF.

Date-batched callers must construct ALL features before update_day. Target
participation, minutes, starters and current-game position are never inputs.
"""
import math
import os
from collections import defaultdict
from datetime import date

import numpy as np
from scipy.special import expit, logit
from scipy.stats import nbinom

STATS = ('points', 'rebounds', 'assists', 'threes', 'pra')
PRIOR = np.array([.46, .18, .11, .05, .75])
SHAPES = (2., 4., 2., 4., 4.)
GROUPS = {
    'role_defense': (0, 1, 2),
    'style_interaction': (3, 4, 5, 6),
    'opportunity': (7, 8, 9),
    'foul_exposure': (10, 11, 12),
    'rotation_distribution': (13, 14, 15, 16),
    'schedule_interaction': (17, 18, 19, 20, 21),
    'archetype_history': (22, 23),
}
GROUPS['combined'] = tuple(range(24))
GROUPS['rim_matchup'] = (24,25,26)
GROUPS['perimeter_matchup'] = (27,28,29)
GROUPS['shot_location_combined'] = tuple(range(24,30))
VARIANTS = tuple(GROUPS) + ('minutes_mixture',)


def enabled(group):
    if group not in VARIANTS:
        raise ValueError(group)
    return os.getenv('NBA_MATCHUP_N_' + group.upper(), '0').lower() in {'1', 'true', 'on', 'yes'}


def ordinal(value):
    return date.fromisoformat(value).toordinal()


def implied_total(total, home_spread, home):
    """Home -7 => home (total+7)/2; away (total-7)/2."""
    return (total - (home_spread if home else -home_spread)) / 2


def tail(mu, line, stat):
    shape = SHAPES[STATS.index(stat)]
    mu = np.maximum(.05, np.asarray(mu))
    prob = shape / (shape + mu)
    more = nbinom.sf(math.floor(line), shape, prob)
    less = nbinom.cdf(math.ceil(line) - 1, shape, prob)
    return more / np.maximum(1e-12, more + less)


def shifted_probability(p, mu, line, stat, side, group, delta=0., mixture=None):
    if not enabled(group):
        return float(p)
    a = float(tail(mu, line, stat))
    if group == 'minutes_mixture':
        if mixture is None:
            return float(p)
        values, weights = mixture
        values, weights = np.asarray(values), np.asarray(weights)
        mean = float(np.dot(values, weights))
        b = float(np.dot(tail(mu * values / max(1., mean), line, stat), weights))
        amount = .25
    else:
        b = float(tail(mu * (1 + np.clip(delta, -.15, .15)), line, stat))
        amount = 1.
    shift = amount * (logit(np.clip(b, 1e-6, 1-1e-6)) - logit(np.clip(a, 1e-6, 1-1e-6)))
    return float(expit(logit(np.clip(p, 1e-6, 1-1e-6)) + shift * (1 if side == 'over' else -1)))


class Decayed:
    def __init__(self, size, half=45.):
        self.size, self.half = size, half
        self.values = {}

    def at(self, key, day):
        value, old = self.values.get(key, (np.zeros(self.size), ordinal(day)))
        return value * 2 ** (-(ordinal(day) - old) / self.half)

    def add(self, key, day, value):
        self.values[key] = (self.at(key, day) + np.asarray(value), ordinal(day))


class State:
    def __init__(self, cities=None):
        self.players = defaultdict(list)
        self.teams = defaultdict(list)
        self.league = np.zeros(6)
        self.defense = Decayed(11)
        self.role_league = Decayed(6)
        self.matchups = Decayed(11, 90.)
        self.last_date = None
        self.cities = cities or {}
        self.cache = {}

    def profile(self, pid, day):
        key = ('player', pid, day)
        if key in self.cache:
            return self.cache[key]
        history = self.players[pid]
        if len(history) < 3:
            return None
        h = history[-25:]
        assert max(r['date'] for r in h) < day
        weights = np.array([2 ** (-(ordinal(day)-ordinal(r['date']))/45) for r in h])
        mins = sum(w*r['minutes'] for w, r in zip(weights, h))
        rates = (sum((w*np.array([r[s] for s in STATS]) for w, r in zip(weights,h)), np.zeros(5)) + 150*self.league_rates()) / (mins+150)
        counts = {s:sum(w*r.get(s, 0.) for w,r in zip(weights,h)) for s in ('fga','fgm','tpa','fta','pf','blocks')}
        fga = (counts['fga']+150*.37)/(mins+150)
        tpa = (counts['tpa']+150*.13)/(mins+150)
        fta = (counts['fta']+150*.10)/(mins+150)
        pos = h[-1].get('position') or 'unknown'
        starts = (sum(r['starter'] for r in h[-10:])+2)/(len(h[-10:])+4)
        role = 'creator' if rates[2] > .18 else 'shooter' if tpa/max(.05,fga) > .55 else 'interior' if pos=='C' else 'general'
        rolekey = (pos, int(starts>=.5), role)
        role_tot = self.role_league.at(rolekey, day)
        role_prior = (role_tot[:5]+450*self.league_rates())/(role_tot[-1]+450)
        rates = (sum((w*np.array([r[s] for s in STATS]) for w,r in zip(weights,h)),np.zeros(5))+150*role_prior)/(mins+150)
        mean = float(np.mean([r['minutes'] for r in h[-10:]]))
        # Prior shrinks role-specific minutes to ordinary prior exposure.
        cond = []
        for starter in (0, 1):
            hh = [r for r in h if r['starter']==starter]
            cond.append((sum(r['minutes'] for r in hh)+10*mean)/(len(hh)+10))
        short = (sum(r['minutes'] < .6*mean for r in h)+1)/(len(h)+10)
        shortmin = max(3., .45*mean)
        values = [shortmin, cond[0], cond[1]]
        probs = [short, (1-short)*(1-starts), (1-short)*starts]
        p = dict(rates=rates, mean=mean, position=pos, role=role, rolekey=rolekey, starts=starts,
                 fga=fga, tpa=tpa, fta=fta, foul=(counts['pf']+150*.075)/(mins+150),
                 short=short, variance=float(np.var([r['minutes'] for r in h[-10:]])),
                 transition=float(np.mean([r['starter'] for r in h[-3:]]))-starts,
                 gap=min(60,ordinal(day)-ordinal(h[-1]['date'])),
                 mixture=(values,probs), team=h[-1]['team'], prior_date=h[-1]['date'])
        measured=[(w,r) for w,r in zip(weights,h) if r.get('pbp_measured')]
        fga_shot=sum(w*r['fga'] for w,r in measured)
        rim_a=sum(w*r.get('rim_a',0.) for w,r in measured)
        rim_m=sum(w*r.get('rim_m',0.) for w,r in measured)
        three_a=sum(w*r.get('three_a',0.) for w,r in measured)
        three_m=sum(w*r.get('three_m',0.) for w,r in measured)
        p.update(shot_known=len(measured)>=3,rim_share=(rim_a+150*.37*.32)/(fga_shot+150*.37),
                 rim_eff=(rim_m+30*.65)/(rim_a+30),three_share=(three_a+150*.37*.38)/(fga_shot+150*.37),
                 three_eff=(three_m+30*.36)/(three_a+30))
        self.cache[key] = p
        return p

    def league_rates(self):
        return (self.league[:5]+150*PRIOR)/(self.league[-1]+150)

    def team_profile(self, team, day):
        key = ('team',team,day)
        if key in self.cache:
            return self.cache[key]
        h = self.teams[team][-30:]
        prior = dict(pace=100., miss=45., shooting=.47, tpa=.38, ft=.25, block=.055,
                     shot_known=False,rim_share=.32,rim_eff=.65,three_share=.38,three_eff=.36)
        if not h:
            return prior
        assert max(r['date'] for r in h)<day
        w = np.array([2**(-(ordinal(day)-ordinal(r['date']))/45) for r in h])
        totals = {s:sum(z*r[s] for z,r in zip(w,h)) for s in ('poss','fga','fgm','tpa','fta','opp_fga','opp_fgm','opp_tpa','opp_fta','blocks','minutes')}
        p = dict(pace=(totals['poss']+1000)/(totals['minutes']/240+10),
                 miss=(totals['fga']-totals['fgm']+450)/(totals['poss']/100+10),
                 shooting=(totals['fgm']+470)/(totals['fga']+1000),
                 tpa=(totals['opp_tpa']+380)/(totals['opp_fga']+1000),
                 ft=(totals['opp_fta']+250)/(totals['opp_fga']+1000),
                 block=(totals['blocks']+55)/(totals['opp_fga']+1000))
        measured=[(z,r) for z,r in zip(w,h) if r.get('pbp_measured')]
        sums={k:sum(z*r.get(k,0.) for z,r in measured) for k in ('opp_fga','opp_rim_a','opp_rim_m','opp_three_a','opp_three_m')}
        p.update(shot_known=len(measured)>=3,rim_share=(sums['opp_rim_a']+320)/(sums['opp_fga']+1000),
                 rim_eff=(sums['opp_rim_m']+320*.65)/(sums['opp_rim_a']+320),
                 three_share=(sums['opp_three_a']+380)/(sums['opp_fga']+1000),
                 three_eff=(sums['opp_three_m']+380*.36)/(sums['opp_three_a']+380))
        self.cache[key]=p
        return p

    def make(self, pid, team, opponent, home, day):
        p = self.profile(pid, day)
        if p is None or p['team']!=team:
            return None
        if self.last_date:
            assert self.last_date < day
        own = self.team_profile(team,day)
        opp = self.team_profile(opponent,day)
        broad = self.defense.at((opponent,p['position']),day)
        fine = self.defense.at((opponent,p['rolekey']),day)
        # Observed totals vs opponents' EXPECTED rate x actual historical exposure.
        b = (broad[:5]+2400*self.league_rates())/(broad[5:10]+2400*self.league_rates())-1
        f = (fine[:5]+2400*self.league_rates()*(1+b))/(fine[5:10]+2400*self.league_rates())-1
        arch = (int(opp['pace']>=100),int(opp['tpa']>=.38),int(opp['ft']>=.25),int(opp['block']>=.055))
        ah = self.matchups.at((pid,arch),day)
        ar = (ah[:5]+450*p['rates'])/(ah[5:10]+450*p['rates'])-1
        th = self.teams[team]
        days = [ordinal(day)-ordinal(r['date']) for r in th[-6:]]
        dense3 = float(sum(d<=3 for d in days)>=2)
        dense4 = float(sum(d<=5 for d in days)>=3)
        venue = team if home else opponent
        last_venue = th[-1]['venue'] if th else venue
        km,east = self.travel(last_venue,venue)
        altitude = float(any(v in venue for v in ('Denver','Utah')) and not any(v in last_venue for v in ('Denver','Utah')))
        pace = (own['pace']+opp['pace'])/200-1
        minload = p['mean']/30
        x=[]
        for j,s in enumerate(STATS):
            three_mix = p['tpa']/max(.05,p['fga'])
            ft_mix = p['fta']/max(.05,p['fga'])
            rebound = (opp['miss']/45-1)*p['rates'][1]/.18 if s in ('rebounds','pra') else 0.
            assist = (own['shooting']/.47-1)*p['rates'][2]/.11 if s in ('assists','pra') else 0.
            v=[b[j],f[j],f[j]*p['starts'],
               (three_mix-.35)*(opp['tpa']/.38-1), (ft_mix-.25)*(opp['ft']/.25-1),
               (p['rates'][2]/.11-1)*b[2],float(p['role']=='interior')*(opp['block']/.055-1),
               rebound,assist,pace*(p['rates'][j]/max(.01,self.league_rates()[j])-1),
               (p['foul']/.075-1)*(opp['ft']/.25-1),p['short']*(opp['ft']/.25-1),
               p['foul']*p['variance']/64,
               p['transition']*minload, (p['mixture'][0][2]-p['mixture'][0][1])/30*(p['starts']-.5),
               min(1,p['gap']/14)*p['variance']/100, p['short']*(p['rates'][j]/max(.01,self.league_rates()[j])-1),
               dense3*minload,dense4*minload,km/3000*minload,east/3*minload,altitude*minload,
               ar[j],ar[j]*p['rates'][j]/max(.01,self.league_rates()[j])]
            shot_known=p['shot_known'] and opp['shot_known']
            shot_terms=[p['rim_share']*(opp['rim_share']/.32-1),p['rim_share']*(opp['rim_eff']/.65-1),
                        p['rim_eff']*(opp['rim_eff']-.65),p['three_share']*(opp['three_share']/.38-1),
                        p['three_share']*(opp['three_eff']/.36-1),p['three_eff']*(opp['three_eff']-.36)]
            v+=shot_terms if shot_known else [0.]*6
            x.append(np.clip(v,-3,3).tolist())
        return dict(x=x,mu=(p['rates']*p['mean']).tolist(),mixture=p['mixture'],
                    prior_date=p['prior_date'],asof=self.last_date,role=p['role'],position=p['position'],
                    team=team,opponent=opponent,arch=arch,starts=p['starts'],
                    defense_minutes=float(fine[-1]),archetype_minutes=float(ah[-1]))

    def travel(self, a, b):
        if a not in self.cities or b not in self.cities:
            return 0.,0.
        lat,lon=self.cities[a];lat2,lon2=self.cities[b]
        aa,bb=math.radians(lat),math.radians(lat2)
        z=math.sin((bb-aa)/2)**2+math.cos(aa)*math.cos(bb)*math.sin(math.radians(lon2-lon)/2)**2
        # Longitude is a labelled time-zone proxy; arena IANA zones require schedule metadata.
        return 12742*math.asin(min(1,math.sqrt(z))),max(0,(lon2-lon)/15)

    def update_day(self, rows, features):
        if not rows:
            return
        day=rows[0]['date']
        assert all(r['date']==day for r in rows)
        assert self.last_date is None or self.last_date<day
        games=defaultdict(list)
        for r in rows:
            games[r['gid']].append(r)
        # Compute every historical defensive baseline before adding ANY rows today.
        pending=[]
        for r in rows:
            p=self.profile(r['pid'],day)
            y=np.array([r[s] for s in STATS])
            expected=(p['rates'] if p else self.league_rates())*r['minutes']
            if p:
                value=np.r_[y,expected,r['minutes']]
                pending.extend([((r['opponent'],p['position']),value),((r['opponent'],p['rolekey']),value)])
                f=features.get((r['gid'],r['pid']))
                if f:self.matchups.add((r['pid'],tuple(f['arch'])),day,value)
                self.role_league.add(p['rolekey'],day,np.r_[y,r['minutes']])
        for key,value in pending:
            self.defense.add(key,day,value)
        for gid,rs in games.items():
            teams=sorted({r['team'] for r in rs})
            if len(teams)!=2:
                continue
            totals={t:{s:sum(r.get(s,0.) for r in rs if r['team']==t) for s in ('fga','fgm','tpa','fta','blocks','minutes','orb','turnovers')} for t in teams}
            poss=max(50.,sum(v['fga']+.44*v['fta']-v['orb']+v['turnovers'] for v in totals.values())/2)
            for t in teams:
                q=totals[t];other=totals[next(z for z in teams if z!=t)]
                opponent=next(z for z in teams if z!=t)
                shot={k:sum(r.get(k,0.) for r in rs if r['team']==opponent) for k in ('rim_a','rim_m','three_a','three_m')}
                self.teams[t].append(dict(date=day,gid=gid,venue=rs[0]['venue'],poss=poss,**q,
                    opp_fga=other['fga'],opp_fgm=other['fgm'],opp_tpa=other['tpa'],opp_fta=other['fta'],
                    pbp_measured=all(r.get('pbp_measured') for r in rs),**{'opp_'+k:v for k,v in shot.items()}))
        for r in rows:
            self.players[r['pid']].append(r)
            self.league+=np.r_[[r[s] for s in STATS],r['minutes']]
        self.last_date=day
        self.cache.clear()
