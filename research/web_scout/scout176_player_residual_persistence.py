# Scout 176 (read-only, exploratory): do a player's past prop residuals (outcome minus near-close no-vig price) predict the next game's residual? (books slow to adjust = edge; none = market efficient at player level)
import pandas as pd, numpy as np
def pw(a,b):
    lo=np.full(len(a),0.5); hi=np.full(len(a),3.0)
    for _ in range(50):
        m=(lo+hi)/2; f=a**m+b**m-1; lo=np.where(f>0,m,lo); hi=np.where(f>0,hi,m)
    return a**((lo+hi)/2)
for sp in ['nba','nhl','nfl']:
    q=pd.read_pickle(f'/workspace/master-betting/data/engine/quotes_{sp}.pkl')
    q=q[q.modal&q.line.notna()&q.over_dec.notna()&q.under_dec.notna()&((q.line%1)!=0)].copy()
    q['p']=pw(1/q.over_dec.values,1/q.under_dec.values)
    c=q.groupby(['market','pid','gid','date']).agg(p=('p','mean'),y=('y','first'),season=('season','first')).reset_index().sort_values(['market','pid','date'])
    c['r']=c.y-c.p
    g=c.groupby(['market','pid','season'])
    c['k']=g.cumcount()
    for w in [5,10]:
        c[f'prev{w}']=g.r.transform(lambda s: s.shift(1).rolling(w,min_periods=w).mean())
    print(f'\n===== {sp.upper()} player-games={len(c)}')
    for w in [5,10]:
        d=c[c[f'prev{w}'].notna()].copy()
        d['q']=pd.qcut(d[f'prev{w}'],5,labels=False,duplicates='drop')
        t=d.groupby(['q']).agg(n=('r','size'),prev=(f'prev{w}','mean'),p=('p','mean'),hit=('y','mean'),next_resid=('r','mean'))
        t['se']=d.groupby('q').r.agg(lambda s:s.std()/np.sqrt(len(s)))
        b=np.polyfit(d[f'prev{w}'],d.r,1)[0]
        print(f'prev{w} quintiles (all markets):'); print(t.round(4).to_string()); print(f'  slope next_resid on prev{w}: {b:.4f}')
        for mk,dm in d.groupby('market'):
            if len(dm)<2000: continue
            top=dm[dm.q==dm.q.max()].r.mean(); bot=dm[dm.q==0].r.mean()
            print(f'   {mk}: n={len(dm)} top-quintile next resid={top:.4f} bottom={bot:.4f} slope={np.polyfit(dm[f"prev{w}"],dm.r,1)[0]:.4f}')
