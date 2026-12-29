import pandas as pd, numpy as np
# scout #317: NHL rink (scorekeeper) SOG bias: does a prior-season rink shot factor predict SOG prop over results vs the no-vig price? (exploratory)
tg=pd.read_pickle('data/projection_cache/nhl_situ/team_games.pkl'); tg['date']=pd.to_datetime(tg.date)
tg['tot']=tg.sog_f+tg.sog_a
# rink factor per season: home team's home-game total SOG minus the same team's road-game total SOG (both teams' shots), ratio
rf=[]
for (s,t),x in tg.groupby(['season','team']):
    h=x[x.home].tot.mean(); r=x[~x.home].tot.mean(); rf.append((s,t,h/r,(x.home).sum()))
rf=pd.DataFrame(rf,columns=['season','team','rink','nh'])
print('rink factor sd by season',rf.groupby('season').rink.std().round(3).to_dict())
p=rf.pivot(index='team',columns='season',values='rink')
print('year-to-year corr of rink factor', p.corr().round(2).to_string())
rf['season']=rf.season+1  # use prior season's factor
s=pd.read_pickle('data/projection_cache/nhl_sog_scored.pkl')[['gid','date','team','home','y','market_p']].dropna(subset=['y','market_p'])
s['date']=pd.to_datetime(s.date)
hm=tg[tg.home][['gid','team','season']].rename(columns={'team':'hteam'})
s=s.merge(hm,on='gid',how='left').merge(rf[['season','team','rink']].rename(columns={'team':'hteam'}),on=['season','hteam'],how='left')
s['r']=s.y-s.market_p
print('rows with prior rink',s.rink.notna().sum(),'of',len(s))
def cse(x):
    if len(x)<50: return f'n={len(x)}'
    gg=x.groupby('gid').r.sum(); return f"{x.r.mean():+.4f} (se {np.sqrt((gg**2).sum())/len(x):.4f}, n={len(x)}, g {x.gid.nunique()})"
q=s.rink.rank(pct=True)
print('SOG over-side by prior-season rink factor tercile: low',cse(s[q<1/3]),'| mid',cse(s[(q>=1/3)&(q<=2/3)]),'| high',cse(s[q>2/3]))
for yr,x in s.groupby('season'):
    qq=x.rink.rank(pct=True); print('  season',yr,'low',cse(x[qq<1/3]),'| high',cse(x[qq>2/3]))
print('home skaters high rink',cse(s[(q>2/3)&(s.home==1)]),'| away skaters high rink',cse(s[(q>2/3)&(s.home==0)]))
# same-season (in-sample) check of whether rink factor is real: current-season factor vs outcome
