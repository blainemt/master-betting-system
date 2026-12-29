"""Price-free, date-isolated NHL win model. No price or same-day outcome inputs."""
import collections, datetime as dt, hashlib, importlib.util, json, math
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE=Path(__file__).resolve().parent
V1=HERE.parent/'2026-12-03_nhl_pricefree'
spec=importlib.util.spec_from_file_location('nhl_v1',V1/'model.py'); v1=importlib.util.module_from_spec(spec);spec.loader.exec_module(v1)
# Approximate arena coordinates, fixed before the research; Utah franchise aliases.
COORD={'ANA':(33.81,-117.88),'BOS':(42.37,-71.06),'BUF':(42.88,-78.88),'CAR':(35.80,-78.72),'CBJ':(39.97,-83.01),'CGY':(51.04,-114.05),'CHI':(41.88,-87.67),'COL':(39.75,-105.01),'DAL':(32.79,-96.81),'DET':(42.34,-83.06),'EDM':(53.55,-113.50),'FLA':(26.16,-80.33),'LAK':(34.04,-118.27),'MIN':(44.94,-93.10),'MTL':(45.50,-73.57),'NJD':(40.73,-74.17),'NSH':(36.16,-86.78),'NYI':(40.71,-73.73),'NYR':(40.75,-73.99),'OTT':(45.30,-75.93),'PHI':(39.90,-75.17),'PIT':(40.44,-79.99),'SEA':(47.62,-122.35),'SJS':(37.33,-121.90),'STL':(38.63,-90.20),'TBL':(27.94,-82.45),'TOR':(43.64,-79.38),'VAN':(49.28,-123.11),'VGK':(36.10,-115.18),'WPG':(49.89,-97.14),'WSH':(38.90,-77.02),'ARI':(33.42,-111.93),'UTA':(40.77,-111.90),'UTAH':(40.77,-111.90)}
def distance(a,b):
    if a not in COORD or b not in COORD: return 0.
    lat1,lon1=map(math.radians,COORD[a]);lat2,lon2=map(math.radians,COORD[b]);q=math.sin((lat1-lat2)/2)**2+math.cos(lat1)*math.cos(lat2)*math.sin((lon1-lon2)/2)**2
    return 12742*math.asin(min(1,math.sqrt(q)))
class History:
    def __init__(self):
        self.base=v1.History();self.venues={};self.shots=collections.defaultdict(lambda:collections.deque(maxlen=10))
    def features(self,g):
        x=self.base.features(g); venue=g['homeTeam']['abbrev']; extra=[]
        for side in ('homeTeam','awayTeam'):
            t=g[side]['id']; shots=self.shots[t]; sf=sum(s[0] for s in shots);sa=sum(s[1] for s in shots)
            extra.extend([(sf+150)/(sf+sa+300),distance(self.venues.get(t,venue),venue)/1000])
        return x+extra
    def update_day(self,games):
        self.base.update_day(games)
        for g in games:
            venue=g['homeTeam']['abbrev']
            for side,other in [('homeTeam','awayTeam'),('awayTeam','homeTeam')]:
                t=g[side];self.venues[t['id']]=venue;self.shots[t['id']].append((t['sog'],g[other]['sog']))

def rows_and_state(games):
    state=History(); rows=[]
    from itertools import groupby
    for date,group in groupby(sorted(games,key=lambda x:(x['date'],x['id'])),key=lambda x:x['date']):
        day=list(group)
        for g in day:
            h,a=g['homeTeam'],g['awayTeam']; x=state.features(g)
            rows.append({'id':g['id'],'date':date,'x':x,'win':int(h['score']>a['score']),'elo':float(v1.expit(np.log(10)*(x[0]*100+50)/400))})
        state.update_day(day)
    return rows,state

def fit(rows):
    if len(rows)<100:raise ValueError('need 100 earlier games')
    m=make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=300,solver='lbfgs'))
    m.fit([r['x'] for r in rows],[r['win'] for r in rows]);return m

def calibrate_fit(earlier):
    # Earlier genuinely OOS predictions only; both classes and >=100 observations.
    if len(earlier)<100 or len({r['win'] for r in earlier})<2:return None
    p=np.clip([r['raw'] for r in earlier],1e-6,1-1e-6); z=np.log(p/(1-p)).reshape(-1,1)
    return LogisticRegression(C=1,max_iter=300).fit(z,[r['win'] for r in earlier])
def calibrate(m,p):
    p=np.clip(np.array(p),1e-6,1-1e-6)
    return p if m is None else m.predict_proba(np.log(p/(1-p)).reshape(-1,1))[:,1]
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
