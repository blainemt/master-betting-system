
import pandas as pd, numpy as np
g=pd.read_csv('/workspace/master-betting/data/raw/nfl_games.csv')
g=g[(g.game_type=='REG')].dropna(subset=['home_score','total_line','over_odds','under_odds']).copy()
g['tres']=g.home_score+g.away_score-g.total_line
ip=lambda x: np.where(x<0,-x/(-x+100),100/(x+100))
po,pu=ip(g.over_odds),ip(g.under_odds); g['p_over']=po/(po+pu); g['hold']=po+pu-1
g=g[g.tres!=0]; g['over']=(g.tres>0).astype(float)
g['era']=np.where(g.season<=2015,'2006-15',np.where(g.season<=2020,'2016-20','2021-26'))
g['skew']=pd.cut(g.p_over,[0,0.47,0.49,0.51,0.53,1],labels=['under juiced (pO<.47)','.47-.49','.49-.51','.51-.53','over juiced (pO>.53)'])
tab=g.groupby(['skew','era'],observed=True).agg(n=('over','size'),hit=('over','mean'),pO=('p_over','mean'),tres=('tres','mean')).round(3)
print(tab.unstack(1).to_string())
for era,d in g.groupby('era'):
    X=np.column_stack([np.ones(len(d)),d.p_over-0.5]); b=np.linalg.lstsq(X,d.over.values,rcond=None)[0]
    e=d.over.values-X@b; se=np.sqrt(np.diag(np.linalg.inv(X.T@X))*e.var())
    b2=np.linalg.lstsq(X,d.tres.values,rcond=None)[0]; e2=d.tres.values-X@b2; se2=np.sqrt(np.diag(np.linalg.inv(X.T@X))*e2.var())
    print(f"{era} n={len(d)} over_hit ~ slope on (pO-.5) {b[1]:+.2f} (se {se[1]:.2f}; 1.0=priced right) | tres slope {b2[1]:+.1f} pts per unit p (se {se2[1]:.1f}) | mean hold {d.hold.mean():.3f}")

