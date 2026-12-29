"""BH/BY across PRIMARY Part B tests (games + props, stated and opposite sides). -> results/b_all_primary.csv"""
import numpy as np, pandas as pd, json
from common_be import bh
G=pd.read_csv('results/b_games.csv'); Pp=pd.read_csv('results/b_props.csv')
g=G[G.era=='PRIMARY'].copy(); g['key']=g.test+'|'+g.sport
p=Pp[Pp.window=='PRIMARY'].copy(); p['key']=p.test+'|nba_props'; p['sport']='nba_props'
A=pd.concat([g[['key','test','sport','n','roi','z','p']],p[['key','test','sport','n','roi','z','p']]]).dropna(subset=['p'])
A=A[~A.test.str.contains('star_under')]
# one-sided edge p: only positive ROI counts as an edge; report two-sided BH too
A['p_edge']=np.where(A.roi>0,A.p/2,1-A.p/2)
A['q_bh_edge']=bh(A.p_edge.values); m=len(A); c=sum(1/np.arange(1,m+1)); A['q_by_edge']=np.minimum(1,A.q_bh_edge*c)
oos=G[G.era=='OOS'].set_index(G[G.era=='OOS'].test+'|'+G[G.era=='OOS'].sport); ho=G[G.era=='HOLDOUT'].set_index(G[G.era=='HOLDOUT'].test+'|'+G[G.era=='HOLDOUT'].sport)
po=Pp[Pp.window=='2025-26'].set_index(Pp[Pp.window=='2025-26'].test+'|nba_props')
A['oos_n']=A.key.map(pd.concat([oos.n,po.n])); A['oos_roi']=A.key.map(pd.concat([oos.roi,po.roi]))
A['hold_n']=A.key.map(ho.n); A['hold_roi']=A.key.map(ho.roi)
A=A.sort_values('p_edge'); A.to_csv('results/b_all_primary.csv',index=False)
print('family size',m); print(A.head(25).to_string())
print('positive ROI PRIMARY:',(A.roi>0).sum())
