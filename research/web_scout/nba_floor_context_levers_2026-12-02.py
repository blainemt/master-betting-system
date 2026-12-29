"""Scout exploratory, read-only. Context levers on NBA starter floor legs (pts>=10): back-to-back, rest, home/away,
vacated teammate minutes, travel. Same source as nba_starter_floor_blowout_diag. Not preregistered; not proof."""
import pandas as pd, numpy as np
p=pd.read_pickle('data/nba_factors/player_features.pkl')
t=pd.read_pickle('data/nba_factors/team_games.pkl')[['gid','team','b2b','rest_days','three_in_four','travel_miles','tz_shift']].rename(columns=lambda c:c if c in ('gid','team') else 't_'+c)
p=p[(p.dnp==0)&(p.starter==1)&p.min_ewm10.notna()&(p['min']>0)].sort_values(['pid','date']).copy()
p['ppts']=p.groupby('pid').pts.transform(lambda s:s.shift(1).expanding(min_periods=10).mean())
p=p.merge(t,on=['gid','team'],how='left')
S=p[(p.min_ewm10>=28)&(p.ppts>=14)&(p.ppts<26)].copy()
S['h']=(S.pts>=10).astype(int); S['gap']=S['min']-S.min_ewm10
print('base: n',len(S),'P(10+)',round(S.h.mean(),4),'mean gap',round(S.gap.mean(),3))
def tab(col,bins=None,labels=None):
    x=S[col] if bins is None else pd.cut(S[col],bins,labels=labels)
    r=S.assign(k=x).groupby('k',observed=True).agg(n=('h','size'),P10=('h','mean'),gap=('gap','mean'),short=('min',lambda s:np.nan)).drop(columns='short').round(3)
    print('\n',col); print(r)
tab('t_b2b'); tab('home'); tab('t_rest_days',[-1,0,1,2,3,100],['0','1','2','3','4+']); tab('t_three_in_four')
tab('vacated_min',[-1,0.01,10,25,50,500],['0','0-10','10-25','25-50','50+'])
tab('t_tz_shift',[-10,-1.5,-0.5,0.5,1.5,10],['<=-2','-1','0','+1','>=2'])
tab('t_travel_miles',[-1,1,500,1500,5000],['0','<500','500-1500','1500+'])
# stability of b2b effect by season
print('\nb2b by season:',S.groupby(['season','t_b2b']).agg(n=('h','size'),P10=('h','mean'),gap=('gap','mean')).round(3).to_dict('index'))
# logistic-ish control: P10 by b2b within prior-mean tiers
S['tier']=pd.cut(S.ppts,[14,18,22,26],labels=['14-18','18-22','22-26'])
print('\nb2b within tier:'); print(S.groupby(['tier','t_b2b'],observed=True).agg(n=('h','size'),P10=('h','mean')).round(3))
