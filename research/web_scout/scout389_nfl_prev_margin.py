
import pandas as pd, numpy as np
g=pd.read_csv('/workspace/master-betting/data/raw/nfl_games.csv')
g=g[g.game_type=='REG'].dropna(subset=['home_score','spread_line']).copy()
g['res']=g.home_score-g.away_score; g['hcov']=g.res-g.spread_line
H=pd.DataFrame({'gid':g.game_id,'season':g.season,'week':g.week,'team':g.home_team,'margin':g.res,'cov':g.hcov,'spr':g.spread_line})
A=pd.DataFrame({'gid':g.game_id,'season':g.season,'week':g.week,'team':g.away_team,'margin':-g.res,'cov':-g.hcov,'spr':-g.spread_line})
T=pd.concat([H,A]).sort_values(['team','season','week'])
T['pm']=T.groupby(['team','season']).margin.shift(1); T['pc']=T.groupby(['team','season'])['cov'].shift(1)
T=T[(T.season>=2006)&T.pm.notna()]
T['era']=np.where(T.season<=2015,'2006-15',np.where(T.season<=2020,'2016-20','2021-26'))
T['bin']=pd.cut(T.pm,[-99,-21,-10,-1,0,9,20,99],labels=['L21+','L10-20','L1-9','T','W1-9','W10-20','W21+'])
T['cbin']=pd.cut(T.pc,[-99,-14,-7,7,14,99],labels=['ATS<-14','-14..-7','mid','7..14','ATS>14'])
for col in ['bin','cbin']:
    print('=== by previous',col)
    tab=T.groupby(['era',col],observed=True)['cov'].agg(['count','mean','std'])
    tab['se']=tab['std']/np.sqrt(tab['count']); print(tab[['count','mean','se']].round(2).unstack(0).to_string())

