import json,subprocess,numpy as np,pandas as pd
from vac_feat import build,STATS
P=pd.read_pickle('/workspace/master-betting/data/nba_factors/player_features.pkl')
P=P[(P.season.isin([2023,2024,2025]))&(P['min']>0)]
A=P[['gid','date','team','pid','min','pts','reb','ast','tpm','fga','fta','tov','season']].dropna(subset=['pts','fga','fta','tov'])
T=pd.read_pickle('/workspace/master-betting/data/nba_factors/team_games.pkl');G=T[T.season.isin([2023,2024,2025])][['gid','date','team','season']]
F=build(A,G);F.to_csv('vac_hist.csv.gz',index=False,compression='gzip')
print('rows',len(F),'V>0 share',(F.V>0).mean().round(3),'mean V',F.V.mean().round(4))
fits={}
def ols(x,y):
    X=np.c_[np.ones_like(x),x];b,*_=np.linalg.lstsq(X,y,rcond=None);r=y-X@b;
    # game-cluster-free SE (approx); report plain OLS SE
    s2=(r**2).sum()/(len(y)-2);se=np.sqrt(s2*np.linalg.inv(X.T@X)[1,1]);return float(b[0]),float(b[1]),float(se)
for s in STATS:
    x=(F.V*F['m_'+s]).to_numpy();y=(F['y_'+s]-F['m_'+s]).to_numpy();a,b,se=ols(x,y)
    per={int(se_):ols((d.V*d['m_'+s]).to_numpy(),(d['y_'+s]-d['m_'+s]).to_numpy())[1] for se_,d in F.groupby('season')}
    fits[s]=dict(a=a,b=b,se=se,per_season_b=per,n=len(F))
    print(s,round(a,4),round(b,4),'se',round(se,4),{k:round(v,4) for k,v in per.items()})
json.dump(dict(fitted_at=subprocess.check_output(['date','-Is'],text=True).strip(),prereg='c675370b7',train='player_features.pkl seasons 2023-2025 (2023-24..2025-26)',shift='b*V*m (intercept not applied)',fits=fits),open('frozen_vacated.json','w'),indent=1)
