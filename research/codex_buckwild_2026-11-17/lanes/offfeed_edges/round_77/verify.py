"""Independent vectorized reconstruction of eligibility and four predictive scores."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.special import expit,logit
from scipy.stats import poisson
P=Path(__file__).resolve().parent
p=pd.concat([pd.read_csv(P.parent/f,dtype={'game_id':str,'player_id':str}) for f in ['round_73/players.csv.gz','round_74/extra_players.csv.gz']])
x=pd.read_csv(P.parent/'round_4/nhl_2021_2025_slice.csv.gz',dtype={'gid':str})
assert p.season.between(2021,2025).all() and x.season.between(2021,2025).all()
toi=p.toi.str.split(':',expand=True).apply(pd.to_numeric,errors='coerce'); p=p[(p.role.isin(['forwards','defense'])) & ((toi[0]*60+toi[1])>0)].copy()
h=x[x.side=='home'][['gid','game_date','team','sog']]; a=x[x.side=='away'][['gid','game_date','team','sog']]
g=h.merge(a,on=['gid','game_date'],suffixes=('_home','_away'),validate='one_to_one')
t=pd.concat([g[['gid','game_date','team_home','sog_away']].set_axis(['gid','date','team','allowed'],axis=1),g[['gid','game_date','team_away','sog_home']].set_axis(['gid','date','team','allowed'],axis=1)])
t=t.groupby(['team','date'],as_index=False).agg(allowed=('allowed','sum'),n=('gid','size')).sort_values(['team','date'])
t['c_s']=t.groupby('team').allowed.cumsum();t['c_n']=t.groupby('team').n.cumsum()
d=p.groupby(['player_id','date'],as_index=False).agg(shots=('sog','sum'),n=('sog','size')).sort_values(['player_id','date'])
d['prior_s']=d.groupby('player_id').shots.cumsum()-d.shots; d['prior_n']=d.groupby('player_id').n.cumsum()-d.n
v=p[(p.home==0)&p.season.isin([2024,2025])].merge(g[['gid','team_home']],left_on='game_id',right_on='gid',validate='many_to_one').merge(d[['player_id','date','prior_s','prior_n']],on=['player_id','date'],validate='many_to_one')
v=v[v.prior_n>=3].copy();v['past_n']=0;v['past_s']=0.0
for team,ids in v.groupby('team_home').groups.items():
 dates=t[t.team==team]; order=np.argsort(dates.date.to_numpy()); ds=dates.date.to_numpy()[order];pos=np.searchsorted(ds,v.loc[ids,'date'].to_numpy(),side='left')-1
 assert (pos>=0).all()
 v.loc[ids,'past_n']=dates.c_n.to_numpy()[order][pos];v.loc[ids,'past_s']=dates.c_s.to_numpy()[order][pos]
mu=(v.prior_s+3.6)/(v.prior_n+2);f=np.clip((v.past_s+600)/(v.past_n+20)/30,.8,1.2)
r=json.loads((P/'results.json').read_text())['results']; comparisons=[]
for row in r:
 mask=v.season==row['year'];k=row['threshold'];m=mu[mask];factor=f[mask]; y=(v.loc[mask,'sog']>=k).to_numpy(dtype=float); q=lambda z:np.clip(expit(logit(np.clip(poisson.sf(k-1,z),.005,.995))-.25),.005,.995)
 ll=lambda pred:float(np.mean(-y*np.log(pred)-(1-y)*np.log1p(-pred)))
 b=ll(q(m));c=ll(q(m*factor if row['direction']=='persistence' else m/factor));n=int(mask.sum());ng=int(v.loc[mask,'game_id'].nunique())
 assert n==row['n'] and ng==row['games'] and abs(b-row['baseline_ll'])<1e-12 and abs(c-row['challenger_ll'])<1e-12
 comparisons.append({'year':row['year'],'threshold':k,'direction':row['direction'],'n':n,'games':ng,'baseline':b,'challenger':c})
out={'pass':True,'comparisons':comparisons,'method':'independent date-group cumulative histories and searchsorted previous-day team totals','not_verified':'raw source authenticity, bootstrap intervals and market identity'}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n'); print('PASS: 8 counts and loss pairs')
