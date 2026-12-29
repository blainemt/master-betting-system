import pandas as pd, numpy as np
D=pd.read_pickle('/tmp/cos065_combo.pkl')
D=D[D.outcome.isin(['hit','miss'])].copy()
D['y']=(D.outcome=='hit').astype(int)
D['dt']=pd.to_datetime(D.date,format='%y%b%d',errors='coerce')
print(D.dt.min(),D.dt.max(), D.dt.isna().sum())
def typ(s):
    s=s.replace('PROT','')
    return {'KXNFLRECYDS':'rec_yds','KXNFLTD':'anytime_td','KXNFLSPREAD':'spread','KXNFLRSHYDS':'rush_yds','KXNFLGAME':'moneyline','KXNFLPASSYDS':'pass_yds','KXNFLREC':'receptions','KXNFLTEAMTOTAL':'team_total','KXNFLTOTAL':'total','KXNFLRRYDS':'rush+rec_yds','KXNFLPASSTDS':'pass_tds','KXNFLPASSINT':'pass_int','KXNFLPASSCOMP':'pass_comp'}.get(s,s)
D['mtype']=D.series.map(typ)
D['sidegrp']=np.where(D.side=='yes','YES','NO')
def tab(x,by):
    g=x.groupby(by).agg(n=('y','size'),hits=('y','sum'),hit=('y','mean'),ask=('side_ask','mean'),model=('model_p','mean')).round(3)
    return g.to_string()
for lab,cond in [('ask>=.80',D.side_ask>=.80),('model>=.80',D.model_p>=.80),('ask>=.80 OR model>=.80',(D.side_ask>=.80)|(D.model_p>=.80))]:
    X=D[cond]; print('\n===',lab,'n',len(X)); print(tab(X,['sidegrp']))
    X=X.assign(b=np.where(((X.side_ask>=.9)|(X.model_p>=.9)),'>=90','80-90'))
    print(tab(X,['sidegrp','b'])); print(tab(X,['mtype','sidegrp']))
# overall by type
print('\nall settled'); print(tab(D,['mtype','sidegrp']))
print(D.groupby(D.dt.dt.strftime('%Y-%m-%d')).size().to_string())
D.to_pickle('/tmp/cos065_combo2.pkl')
