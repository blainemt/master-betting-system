import pandas as pd, numpy as np
d=pd.read_csv('data/raw/nfl_games.csv',usecols=['game_id','season','game_type','week','gameday','result','total','total_line','spread_line','home_team','away_team','home_qb_id','away_qb_id'])
d=d[d.spread_line.notna()&d.result.notna()].sort_values(['gameday','game_id']).reset_index(drop=True)
rows=[]
for side,opp in [('home','away'),('away','home')]:
  t=d[['game_id','season','game_type','week','gameday','result','total','total_line','spread_line']].copy()
  t['team']=d[side+'_team']; t['qb']=d[side+'_qb_id']; t['side']=side
  sgn=1 if side=='home' else -1
  t['margin']=sgn*d.result; t['exp']=sgn*d.spread_line
  rows.append(t)
T=pd.concat(rows).sort_values(['team','gameday']).reset_index(drop=True)
T['prev_qb']=T.groupby('team').qb.shift(1)
T['prev_season']=T.groupby('team').season.shift(1)
seen=set(); first=[]
for q in T.sort_values('gameday').itertuples():
  first.append((q.Index, q.qb not in seen)); seen.add(q.qb)
fs=dict(first); T['first_start']=T.index.map(fs)
T=T[(T.game_type=='REG')&T.prev_qb.notna()&(T.prev_season==T.season)&T.qb.notna()]
T['chg']=T.qb!=T.prev_qb
T['ats']=T.margin-T.exp
T['tr']=T.total-T.total_line
T['era']=np.where(T.season<=2020,'1999-2020','2021-26')
T['grp']=np.where(~T.chg,'same QB',np.where(T.first_start,'chg: first career start','chg: returning/vet'))
def s(g):
  a=g.ats; c=g[a!=0]
  return pd.Series({'n':len(g),'ats_mean':round(a.mean(),2),'ats_se':round(a.std()/np.sqrt(len(g)),2),'cover%':round((c.ats>0).mean(),3),'tot_resid':round(g.tr.mean(),2),'tot_se':round(g.tr.std()/np.sqrt(len(g)),2),'exp_margin':round(g.exp.mean(),2)})
print(T.groupby(['era','grp']).apply(s).to_string())
# also back-to-original: game after a change where the original QB returns
T['prev2']=T.groupby('team').qb.shift(1)
print('\nfirst-start split by underdog/fav (exp<0 dog)')
F=T[T.grp=='chg: first career start']
print(F.groupby(['era',F.exp<0]).apply(s).to_string())
