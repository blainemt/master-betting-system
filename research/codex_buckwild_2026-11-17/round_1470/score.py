"""Pre-registered 2013–18 NBA walk-forward; no data or DB writes outside this directory."""
import collections, datetime as dt, hashlib, json, math, sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

D=Path(__file__).resolve().parent; ROOT=D.parents[2]
# Approximate scheduled home city (Toronto was based in Tampa in 2020–21).
C={'ATL':(33.75,-84.39),'BOS':(42.36,-71.06),'BRK':(40.68,-73.98),'CHI':(41.88,-87.63),'CHO':(35.23,-80.84),'CLE':(41.50,-81.69),'DAL':(32.78,-96.80),'DEN':(39.74,-104.99),'DET':(42.33,-83.05),'GSW':(37.77,-122.42),'HOU':(29.76,-95.37),'IND':(39.77,-86.16),'LAC':(34.05,-118.24),'LAL':(34.05,-118.24),'MEM':(35.15,-90.05),'MIA':(25.76,-80.19),'MIL':(43.04,-87.91),'MIN':(44.98,-93.27),'NOP':(29.95,-90.07),'NYK':(40.71,-74.01),'OKC':(35.47,-97.52),'ORL':(28.54,-81.38),'PHI':(39.95,-75.17),'PHO':(33.45,-112.07),'POR':(45.52,-122.68),'SAC':(38.58,-121.49),'SAS':(29.42,-98.49),'TOR':(43.65,-79.38),'UTA':(40.76,-111.89),'WAS':(38.90,-77.04)}
def dist(a,b):
 x1,y1=map(math.radians,a);x2,y2=map(math.radians,b)
 h=math.sin((x2-x1)/2)**2+math.cos(x1)*math.cos(x2)*math.sin((y2-y1)/2)**2
 return 3958.8*2*math.asin(min(1,math.sqrt(h)))
def features(df):
 assert df.game_id.is_unique and df.date.between('2013-10-29','2018-04-11').all()
 assert df.type.eq('Regular season').all() and set(df.neutral.unique()) <= {0,1}
 assert set(df.home).union(df.away)<=set(C)
 assert df.home_pts.notna().all() and df.away_pts.notna().all() and (df.home_pts!=df.away_pts).all()
 ratings=collections.defaultdict(lambda:1500.); form=collections.defaultdict(lambda:collections.deque(maxlen=10)); prev={}; rows=[]; season=None
 for date, day in df.sort_values(['date','game_id']).groupby('date',sort=True):
  assert day.season.nunique()==1
  s=int(day.season.iloc[0]); today=dt.date.fromisoformat(date)
  if season is not None and s!=season:
   for t in ratings: ratings[t]=1500+.75*(ratings[t]-1500)
  season=s; changes=collections.defaultdict(float); updates=[]; played=set()
  for r in day.itertuples():
   h,a=r.home,r.away; assert h!=a and h not in played and a not in played; played.update((h,a))
   neutral=bool(r.neutral); adv=0 if neutral else 65
   ep=float(expit(math.log(10)*(ratings[h]-ratings[a]+adv)/400))
   venue=None if neutral else ((27.95,-82.46) if h=='TOR' and s==2021 else C[h])
   def avg(t): return sum(form[t])/(len(form[t])+5)
   def status(t):
    old=prev.get(t); delta=(today-old[0]).days if old else None
    rest=4. if delta is None else float(np.clip(delta-1,0,7))
    miss=old is None or old[1] is None or venue is None
    miles=0. if miss else dist(old[1],venue)/1000
    return rest,int(delta==1),miles,int(miss)
   hr,hb,ht,hm=status(h); ar,ab,at,am=status(a)
   x=[(ratings[h]-ratings[a])/100,avg(h)-avg(a),hr,ar,hb,ab,ht,at,hm,am,0]
   y=int(r.home_pts>r.away_pts)
   if not neutral: rows.append({'gid':str(r.game_id),'date':date,'season':s,'y':y,'elo':ep,'x':x})
   d=20*(y-ep);changes[h]+=d;changes[a]-=d;updates.append((h,a,int(r.home_pts-r.away_pts),venue))
  for t,d in changes.items(): ratings[t]+=d
  for h,a,m,venue in updates:
   form[h].append(m);form[a].append(-m);prev[h]=(today,venue);prev[a]=(today,venue)
 return rows

def holm(ps):
 out=[1.]*len(ps); prior=0.
 for rank,i in enumerate(sorted(range(len(ps)),key=lambda k:ps[k])):
  prior=max(prior,min(1.,ps[i]*(len(ps)-rank)));out[i]=prior
 return out

def main():
 source=D/'historical_2013_2018.csv'; df=pd.read_csv(source,dtype={'game_id':str,'date':str}); excluded=(df.season.eq(2014)&df.date.gt('2014-04-16')) | (df.season.eq(2015)&df.date.gt('2015-04-15')) | (df.season.eq(2016)&df.date.gt('2016-04-13')) | (df.season.eq(2017)&df.date.gt('2017-04-12')) | (df.season.eq(2018)&df.date.gt('2018-04-11')); excluded_count=int(excluded.sum()); df=df.loc[~excluded].copy(); rows=features(df)
 x=np.array([r['x'] for r in rows]); y=np.array([r['y'] for r in rows]); dates=np.array([r['date'] for r in rows]); predictions=[]
 for day in sorted(set(dates)):
  tr=np.flatnonzero(dates<day); te=np.flatnonzero(dates==day)
  if len(tr)<500: continue
  model=make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=1000,solver='lbfgs'))
  model.fit(x[tr],y[tr]); pp=model.predict_proba(x[te])[:,1]
  predictions.extend([{**{k:v for k,v in rows[i].items() if k!='x'},'model':float(p),'n_train':len(tr)} for i,p in zip(te,pp)])
 p=pd.DataFrame(predictions); yy=p.y.to_numpy(); mp=p.model.to_numpy(); ep=p.elo.to_numpy()
 def loss(q): return -yy*np.log(q)-(1-yy)*np.log1p(-q),(q-yy)**2
 ml,mb=loss(mp); el,eb=loss(ep); diffs=[ml-el,mb-eb]; rng=np.random.default_rng(1470); comps=[]; raw=[]
 for d in diffs:
  n=len(d); val=float(d.mean()); sim=np.empty(10000)
  for j in range(len(sim)): sim[j]=d[rng.integers(n,size=n)].mean()
  raw.append(float((1+(np.abs(sim-val)>=abs(val)).sum())/10001))
  comps.append({'difference':val,'simultaneous_95_ci':np.quantile(sim,[.00625,.99375]).tolist()})
 adj=holm(raw+[1,1])
 for c,v in zip(comps,adj): c['holm_p']=v
 pp=np.r_[mp,1-mp]; y2=np.r_[yy,1-yy]; bins={}
 for lo,hi in [(0.7,0.8),(0.8,0.9)]:
  sel=(pp>=lo)&(pp<hi); bins[f'{lo:.1f}-{hi:.1f}']={'n':int(sel.sum()),'mean_p':float(pp[sel].mean()) if sel.any() else None,'hits':int(y2[sel].sum())}
 con=sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro',uri=True)
 markets=con.execute("select market,count(*) from prop_lines where sport='basketball_nba' group by market order by market").fetchall();con.close()
 results={'n_games':len(p),'first_date':p.date.min(),'last_date':p.date.max(),'source_rows':len(df),'postseason_source_mislabels_excluded':excluded_count,'neutral_games':int(df.neutral.sum()),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'log_loss':{'model':float(ml.mean()),'elo':float(el.mean()),'comparison':comps[0]},'brier':{'model':float(mb.mean()),'elo':float(eb.mean()),'comparison':comps[1]},'calibration':bins,'seasons':{},'nba_odds_markets':markets,'market_comparison':'unavailable: no NBA game winner lines','injuries':'unavailable: no verified historical pre-tip injury snapshots','bootstrap_draws':10000,'bootstrap_seed':1470}
 for s,g in p.groupby('season'):
  z=g.y.to_numpy();m=g.model.to_numpy();e=g.elo.to_numpy()
  def ll(q):return float((-z*np.log(q)-(1-z)*np.log1p(-q)).mean())
  results['seasons'][str(s)]={'n':len(g),'model_log_loss':ll(m),'elo_log_loss':ll(e)}
 p.to_csv(D/'predictions.csv',index=False); (D/'results.json').write_text(json.dumps(results,indent=2)+'\n'); print(json.dumps(results,indent=2))
if __name__=='__main__': main()
