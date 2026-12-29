"""Build NBA game-level ref dataset from repo caches (read-only): officials.pkl (ESPN summaries) + team_games.pkl."""
import pandas as pd, numpy as np
D='/workspace/master-betting/data/nba_factors/'
o=pd.read_pickle(D+'officials.pkl'); tg=pd.read_pickle(D+'team_games.pkl')
tg['gid']=tg.gid.astype(str)
h=tg[tg.home==True].set_index('gid'); a=tg[tg.home==False].set_index('gid')
g=h[['date','season','team','pts_box','fga','fta','oreb','tov','pf','tmin','periods']].join(
   a[['team','pts_box','fga','fta','oreb','tov','pf']],lsuffix='_h',rsuffix='_a',how='inner')
for s in ('h','a'):
    g[f'poss_{s}']=g[f'fga_{s}']+0.44*g[f'fta_{s}']-g[f'oreb_{s}']+g[f'tov_{s}']
g['poss']=(g.poss_h+g.poss_a)/2
g['ot']=g.tmin.gt(245)  # team minutes > 240 => overtime
g['mins']=np.where(g.ot,g.tmin/5.0,48.0)
g['pf_tot']=g.pf_h+g.pf_a; g['fta_tot']=g.fta_h+g.fta_a; g['pts_tot']=g.pts_box_h+g.pts_box_a
g['whistle']=g.pf_tot/g.poss*100            # fouls per 100 possessions (both teams)
g['fta_rate']=g.fta_tot/g.poss*100          # FTA per 100 possessions
g['pace48']=g.poss/g.mins*48
g=g.join(o.set_index('gid').officials.rename('officials'),how='inner')
g=g[g.officials.map(len)>=3].reset_index().rename(columns={'index':'gid'})
g=g.drop(columns=['periods'])
g['officials']=g.officials.map(lambda x:'|'.join(x))
g.to_csv('nba_games_refs.csv',index=False)
print(g.groupby('season').agg(n=('gid','size'),pf=('pf_tot','mean'),fta=('fta_tot','mean'),pace=('pace48','mean'),pts=('pts_tot','mean')))
print(g.date.min(),g.date.max(), g.officials.str.split('|').explode().nunique(),'officials')
