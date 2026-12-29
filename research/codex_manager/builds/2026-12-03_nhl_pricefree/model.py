"""Price-free NHL game forecasts; all state changes occur after an entire game date."""
import collections
import datetime as dt
import gzip
import json
from pathlib import Path
import numpy as np
from scipy.special import expit
from scipy.stats import poisson
from sklearn.linear_model import LogisticRegression, PoissonRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT=Path(__file__).resolve().parent
FEATURES=['elo_diff_100','home_gf','home_ga','away_gf','away_ga','home_sf','home_sa','away_sf','away_sa','home_rest','away_rest','home_b2b','away_b2b','home_goalie_sv','away_goalie_sv']

def load_games():
    with gzip.open(ROOT/'games.json.gz','rt') as f: return json.load(f)

class History:
    def __init__(self):
        self.elo=collections.defaultdict(lambda:1500.)
        self.form=collections.defaultdict(lambda:collections.deque(maxlen=10))
        self.last_date={}
        self.last_goalie={}
        self.goalie=collections.defaultdict(lambda:[0,0])
    def features(self, game):
        date=dt.date.fromisoformat(game['date'])
        h,a=game['homeTeam']['id'],game['awayTeam']['id']
        def team(t):
            vals=self.form[t]
            # Five pseudo-games temper noisy early-season rolling samples.
            prior=np.array([3.1,3.1,30.,30.]); n=len(vals)
            avg=(np.sum(vals,axis=0)+5*prior)/(n+5) if n else prior
            rest=min((date-self.last_date[t]).days,7) if t in self.last_date else 4
            if rest<1: raise ValueError('State contains a same-date or future game')
            gid=self.last_goalie.get(t); saves,shots=self.goalie[gid] if gid else (0,0)
            sv=(saves+450)/(shots+500)
            return list(avg)+[rest,int(rest==1),sv]
        hf=team(h); af=team(a)
        return [(self.elo[h]-self.elo[a])/100,*hf[:4],*af[:4],hf[4],af[4],hf[5],af[5],hf[6],af[6]]
    def update_day(self,games):
        if len({g['date'] for g in games}) != 1: raise ValueError('Expected one game date')
        # Calculate Elo updates from pre-date state even if a team appears twice.
        changes=collections.defaultdict(float)
        for g in games:
            h,a=g['homeTeam'],g['awayTeam']; hi,ai=h['id'],a['id']
            p=expit(np.log(10)*(self.elo[hi]-self.elo[ai]+50)/400)
            w=float(h['score']>a['score']); delta=20*(w-p)
            changes[hi]+=delta; changes[ai]-=delta
            if h.get('sog') is None or a.get('sog') is None: raise ValueError('Missing shots')
            for t,o in ((h,a),(a,h)):
                self.form[t['id']].append([t['score'],o['score'],t['sog'],o['sog']])
                self.last_date[t['id']]=dt.date.fromisoformat(g['date'])
                for goal in t.get('goalies',[]):
                    if goal.get('sa') is not None and goal.get('saves') is not None:
                        record=self.goalie[goal['id']]; record[0]+=goal['saves']; record[1]+=goal['sa']
                    if goal.get('starter'): self.last_goalie[t['id']]=goal['id']
        for team,change in changes.items(): self.elo[team]+=change

def rows_and_state(games):
    state=History(); rows=[]
    ordered=sorted(games,key=lambda g:(g['date'],g['id']))
    for _, group in __import__('itertools').groupby(ordered,key=lambda g:g['date']):
        day=list(group)
        for g in day:
            h,a=g['homeTeam'],g['awayTeam']; f=state.features(g)
            rows.append({'id':g['id'],'date':g['date'],'season':int(str(g['id'])[:4]),'x':f,
                         'win':int(h['score']>a['score']),'total':h['score']+a['score'],
                         'elo':float(expit(np.log(10)*(f[0]*100+50)/400))})
        state.update_day(day)
    return rows,state

def fit(rows):
    X=np.array([r['x'] for r in rows]); win=np.array([r['win'] for r in rows]); total=np.array([r['total'] for r in rows])
    if len(rows)<100: raise ValueError('At least 100 training games required')
    win_model=make_pipeline(StandardScaler(),LogisticRegression(C=1.,max_iter=2000))
    total_model=make_pipeline(StandardScaler(),PoissonRegressor(alpha=1.,max_iter=2000))
    win_model.fit(X,win); total_model.fit(X,total)
    return win_model,total_model,{'home':float(np.mean(win)),'over55':float(np.mean(total>5)),'over65':float(np.mean(total>6))}

def predict(models,features):
    win,total,base=models; x=np.array(features,dtype=float).reshape(-1,len(FEATURES))
    p=win.predict_proba(x)[:,1]; mu=total.predict(x)
    return p,mu,poisson.sf(5,mu),poisson.sf(6,mu)
