import pandas as pd, numpy as np
base='/workspace/master-betting/'
L=pd.read_parquet(base+'research/freebuff_runs/zz_scratch/dec26_legs.parquet')
L=L[L['result'].isin(['yes','no'])]
print('valid legs', len(L))
L['band']=pd.cut(L['ask'], bins=[0,0.05,0.15,0.35,0.70,1.01], labels=['<=5c','5-15c','15-35c','35-70c','>70c'], right=False)
L['opt_ask']=L['model_p']/L['ask']
L['opt_mid']=L['model_p']/L['mid']
print(L[['ask','mid','model_p','opt_ask','opt_mid']].describe().to_string())
print(L['band'].value_counts().to_dict())
for b,g in L.groupby('band', observed=True):
    print(b, 'n=%d'%len(g), 'hit=%.3f'%g['hit'].mean(), 'mean model_p=%.3f'%g['model_p'].mean(), 'mean mid=%.3f'%g['mid'].mean(), 'mean ask=%.3f'%g['ask'].mean(), 'opt_ask med=%.2f'%g['opt_ask'].median())
# optimism overall
print('opt_ask quantiles', L['opt_ask'].quantile([0.1,0.25,0.5,0.75,0.9]).to_dict())
print('opt_mid quantiles', L['opt_mid'].quantile([0.1,0.25,0.5,0.75,0.9]).to_dict())
# bucket by opt_ask
L['ob']=pd.cut(L['opt_ask'], bins=[-np.inf,0.5,1.0,2.0,10.0], labels=['<=0.5','0.5-1','1-2','>2'])
for b,g in L.groupby('ob', observed=True):
    print(b,'n=%d'%len(g),'hit=%.3f'%g['hit'].mean(),'meanp=%.3f'%g['model_p'].mean(),'meanmid=%.3f'%g['mid'].mean())
