import json,numpy as np,pandas as pd,os
N=pd.read_pickle('research/nhl/goalie_features_cache/nhl_games.pkl');N['d']=N.date.astype(str).str[:10]
rows=[]
for d in ['2026-12-23','2026-12-26','2026-12-27','2026-12-28','2026-12-29']:
  f=f'data/predictions/nhl_{d}.json'
  if not os.path.exists(f):continue
  j=json.load(open(f));n=N[N.d==d];act={int(r.playerId):r for r in n.itertuples()}
  for mk,col,L in [('player_points','pts',0.5),('player_shots_on_goal','sog',1.5),('player_shots_on_goal','sog',2.5),('player_assists','a',0.5)]:
    po=[];y=[]
    for p in j['players'].values():
      m=p.get('markets',{}).get(mk)
      try:r=act.get(int(p.get('athlete_id')))
      except:r=None
      if not m or r is None or not r.toi>0:continue
      po.append(sum(m['pmf'][int(np.ceil(L)):]));y.append(float(getattr(r,col)>L))
    if po:rows.append(dict(date=d,gen=j['generated'][:16],mk=mk,line=L,n=len(po),pred=round(np.mean(po),3),act=round(np.mean(y),3),gap=round(np.mean(y)-np.mean(po),3)))
df=pd.DataFrame(rows);print(df.to_string(index=False))
g=df.groupby(['mk','line']).apply(lambda x:pd.Series(dict(n=x.n.sum(),pred=np.average(x.pred,weights=x.n),act=np.average(x.act,weights=x.n))));g['gap']=g.act-g.pred;print(g.round(3))
df.to_json('research/nhl/pregame_2026-12-30/calib_fwd.json',orient='records',indent=1)
