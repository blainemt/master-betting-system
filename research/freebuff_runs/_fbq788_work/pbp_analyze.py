import pandas as pd, numpy as np, json
from scipy.stats import spearmanr
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.metrics import roc_auc_score
WORK="/workspace/master-betting/research/freebuff_runs/_fbq788_work"
tr=pd.read_parquet(f"{WORK}/pbp_triggers.parquet")
print(tr.shape, tr['pulled120'].mean())
tr['starter']=pd.to_numeric(tr['starter'],errors='coerce').fillna(0)
for b in ['A_2F_1H','B_34F_Q3']:
    print('---',b)
    print(tr[tr['bucket']==b].groupby(['season','starter'])['pulled120'].agg(['size','mean']).round(3))
# team-season rates with EB shrink
def team_rates(df, w=20):
    lg=df.groupby('bucket')['pulled120'].mean().to_dict()
    g=df.groupby(['team','bucket']).agg(n=('pulled120','size'), s=('pulled120','sum')).reset_index()
    g['rate']=(g['s']+w*g['bucket'].map(lg))/(g['n']+w)
    return g, lg
tr25=tr[tr['season']=='2025-26']; tr26=tr[tr['season']=='2026-27']
g25,lg25=team_rates(tr25); g26,lg26=team_rates(tr26)
for b in ['A_2F_1H','B_34F_Q3']:
    a=g25[g25['bucket']==b].set_index('team')['rate']; c=g26[g26['bucket']==b].set_index('team')['rate']
    j=pd.concat([a,c],axis=1,join='inner').dropna()
    print(b,'n teams',len(j),'spearman 25 vs 26',round(spearmanr(j.iloc[:,0],j.iloc[:,1]).statistic,3),
          'range25',round(j.iloc[:,0].min(),2),round(j.iloc[:,0].max(),2))
    # split-half 2025-26
    d=tr25.sort_values('date_et')
    dates=sorted(d['date_et'].unique()); mid=dates[len(dates)//2]
    h1,_=team_rates(d[d['date_et']<=mid]); h2,_=team_rates(d[d['date_et']>mid])
    x=h1[h1['bucket']==b].set_index('team')['rate']; y=h2[h2['bucket']==b].set_index('team')['rate']
    jj=pd.concat([x,y],axis=1,join='inner').dropna()
    print('  split-half spearman',round(spearmanr(jj.iloc[:,0],jj.iloc[:,1]).statistic,3))
    # raw rate extremes 2026-27
    print('  26 top/bottom teams', g26[g26['bucket']==b].sort_values('rate').tail(5)[['team','n','s','rate']].round(3).to_dict('records'))

# minutes loss for pulled triggers
tr['min_actual']=pd.to_numeric(tr['min_actual'],errors='coerce')
print('minutes actual pulled vs not (starters 25-26):')
print(tr25[tr25['starter']==1].groupby('pulled120')['min_actual'].agg(['size','mean','std']).round(2))
print('all players 25-26:')
print(tr25.groupby(['starter','pulled120'])['min_actual'].agg(['size','mean']).round(2))
# dt distribution
print('dt_sub quantiles', tr['dt_sub'].dropna().quantile([.25,.5,.75,.9]).round(1).to_dict())
