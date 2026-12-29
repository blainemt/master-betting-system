# scout296: NHL starting-goalie "hot hand" (last-5 sv%) vs season-to-date sv% and vs closing totals (read-only)
import pandas as pd, numpy as np
t=pd.read_pickle('data/projection_cache/nhl_situ/team_games.pkl').sort_values(['date','gid'])
t=t[(t.goalie.notna())&(t.goalie_sa>0)&(t.goalie_toi.fillna(0)>=40*60 if t.goalie_toi.max()>200 else t.goalie_toi.fillna(0)>=40)].copy()
t['gaa']=(t.ga-t.en_ga.fillna(0)).clip(lower=0)
t['ga_in']=np.minimum(t.gaa,t.goalie_sa)
t['sv']=1-t.ga_in/t.goalie_sa
g=t.groupby('goalie')
# trailing last-5 starts (sa-weighted), and prior all-history (sa-weighted, shrunk to league .900 with 600 shots)
for k in [5]:
    t['sa5']=g.goalie_sa.transform(lambda s:s.shift().rolling(k,min_periods=k).sum())
    t['ga5']=g.ga_in.transform(lambda s:s.shift().rolling(k,min_periods=k).sum())
t['saC']=g.goalie_sa.transform(lambda s:s.shift().cumsum()); t['gaC']=g.ga_in.transform(lambda s:s.shift().cumsum())
L=t.ga_in.sum()/t.goalie_sa.sum(); print('league sv %.4f, starts %d, seasons %s'%(1-L,len(t),sorted(t.season.unique())))
t['svC']=1-(t.gaC.fillna(0)+600*L)/(t.saC.fillna(0)+600)
t['sv5']=1-t.ga5/t.sa5
t['hot']=t.sv5-t.svC
d=t[t.hot.notna()].copy()
d['hb']=pd.qcut(d.hot,5,labels=['cold','c2','mid','h2','hot'])
print('\nnext-start sv% by last-5 minus prior (quintiles), all seasons')
print(d.groupby('hb',observed=True).agg(n=('sv','size'),hot=('hot','mean'),svC=('svC','mean'),next_sv=('sv','mean')).round(4))
d['resid']=d.sv-d.svC
X=np.c_[np.ones(len(d)),d.hot]; w=d.goalie_sa
b=np.linalg.lstsq(X*np.sqrt(w.values)[:,None],d.resid*np.sqrt(w.values),rcond=None)[0]
print('\nSA-weighted slope of next-start (sv - prior) on hot: %.4f (1.0 = full persistence, 0 = none)'%b[1])
for s in sorted(d.season.unique()):
    e=d[d.season==s]; X=np.c_[np.ones(len(e)),e.hot]; w=np.sqrt(e.goalie_sa.values)
    print(' season',s,'n',len(e),'slope %.4f'%np.linalg.lstsq(X*w[:,None],e.resid*w,rcond=None)[0][1])
# market check, 2023 closes
ga=pd.read_pickle('data/projection_cache/nhl_situ/games_analysis.pkl'); ga=ga[ga.close_p_over.notna()]
h=d[['gid','team','hot']]
m=ga.merge(h.rename(columns={'team':'team_h','hot':'hot_h'}),on=['gid','team_h']).merge(h.rename(columns={'team':'team_a','hot':'hot_a'}),on=['gid','team_a'])
m['hot2']=m.hot_h+m.hot_a; m['over']=(m.total>m.close_tot).astype(float); m.loc[m.total==m.close_tot,'over']=np.nan
m['hb']=pd.qcut(m.hot2,3,labels=['both_cold','mid','both_hot'])
print('\n2023 closes: over vs close_p_over by combined goalie hotness, n=%d'%len(m))
print(m.groupby('hb',observed=True).agg(n=('over','count'),p_over=('close_p_over','mean'),over=('over','mean'),tot=('total','mean'),line=('close_tot','mean')).round(3))
