"""Recover frozen production-family OOF probabilities at exactly saved strikes.

Never apply final-bundle distribution parameters to earlier means. No refitting,
interpolation, network or cache writes. Missing strikes remain unavailable.
"""
import numpy as np
import pandas as pd


def load(root,market,family,keys):
    fixed=[1.5,2.5,3.5] if market=='player_shots_on_goal' else [.5,1.5]
    rows=[]
    for suffix in ('cv','holdout'):
        z=np.load(root/f'models/v2/nhl/artifacts/v3/{market}_{suffix}.npz',allow_pickle=True)
        ids=z[family+'_id'];probs=z[family+'_p'];dates=z[family+'_date'];ys=z[family+'_target']
        for j,line in enumerate(fixed,1):
            rows.append(pd.DataFrame(dict(id=ids,date=dates,line=line,p=probs[:,j],actual=ys)))
    x=pd.concat(rows,ignore_index=True)
    x['gid']=x.id.str.split(':').str[0];x['pid']=x.id.str.split(':').str[1]
    x=x.merge(keys,on=['gid','pid','line'],validate='many_to_one')
    x=x[x.actual!=x.line].copy();x['y']=(x.actual>x.line).astype(int)
    x['season']=x.gid.str[:4].astype(int)
    if x.duplicated(['gid','pid','line']).any():raise ValueError('Duplicate retained forecasts')
    return x
