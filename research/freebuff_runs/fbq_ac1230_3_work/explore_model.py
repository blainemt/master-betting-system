import pandas as pd, numpy as np, lightgbm as lgb, time, json
from sklearn.metrics import brier_score_loss, log_loss
from scipy.special import logit, expit

p=pd.read_parquet('research/freebuff_runs/fbq_ac1230_3_work/prior_legs.parquet')
d=pd.read_parquet('research/freebuff_runs/fbq_ac1230_3_work/dec_legs.parquet')

def prep(df):
    x=pd.DataFrame(index=df.index)
    sport=df['sport'].astype(str); market=df['market'].astype(str)
    x['sport']=sport.astype('category')
    x['market']=(sport+'_'+market).astype('category')
    x['side']=(df['side'].astype(str).str.lower()=='yes').astype('int8')
    x['line']=pd.to_numeric(df['line'],errors='coerce')
    x['main_flag']=pd.to_numeric(df['main_flag'],errors='coerce')
    mid=pd.to_numeric(df['mid'],errors='coerce').clip(0.005,0.995)
    x['mid']=mid
    x['logit_mid']=logit(mid)
    x['ask']=pd.to_numeric(df['ask'],errors='coerce')
    x['vig']=x['ask']-x['mid']
    x['abs_spread']=pd.to_numeric(df['abs_spread'],errors='coerce')
    x['total_line']=pd.to_numeric(df['total_line'],errors='coerce')
    x['spread_ratio']=x['abs_spread']/x['total_line'].replace(0,np.nan)
    x['is_prop']=df['market'].astype(str).str.startswith('player').astype('int8') | df['market'].isin(['pts','reb','ast','tpm','player_points','player_shots_on_goal','player_reception_yds','player_receptions','player_rush_yds']).astype('int8')
    return x

xp=prep(p); xd=prep(d)
# align categories
cats={}
for c in ['sport','market']:
    vals=pd.Index(pd.concat([xp[c].astype(str),xd[c].astype(str)]).unique())
    cats[c]=vals
    xp[c]=pd.Categorical(xp[c].astype(str),categories=vals)
    xd[c]=pd.Categorical(xd[c].astype(str),categories=vals)
yp=p['hit'].values.astype(int); yd=d['hit'].values.astype(int)

# season walk forward
for train_seasons,test_season in [(['2023-24'],'2024-25'),(['2023-24','2024-25'],'2025-26')]:
    tr=p['season'].isin(train_seasons).values; te=(p['season']==test_season).values
    t0=time.time()
    m=lgb.LGBMClassifier(n_estimators=250,num_leaves=31,learning_rate=0.05,min_child_samples=500,max_bin=63,n_jobs=1,verbose=-1)
    m.fit(xp[tr],yp[tr],categorical_feature=['sport','market'])
    pred=m.predict_proba(xp[te])[:,1]
    midv=xp.loc[te,'mid'].values
    print(test_season,'train',tr.sum(),'test',te.sum(),'time',round(time.time()-t0,1))
    print('  mid brier/logloss',brier_score_loss(yp[te],midv),log_loss(yp[te],np.clip(midv,1e-6,1-1e-6)))
    print('  gbdt brier/logloss',brier_score_loss(yp[te],pred),log_loss(yp[te],np.clip(pred,1e-6,1-1e-6)))
    print('  pred mean/min/max',pred.mean(),pred.min(),pred.max(),'mid mean',midv.mean())
# fit on all prior, test dec
m=lgb.LGBMClassifier(n_estimators=250,num_leaves=31,learning_rate=0.05,min_child_samples=500,max_bin=63,n_jobs=1,verbose=-1)
m.fit(xp,yp,categorical_feature=['sport','market'])
pred=m.predict_proba(xd)[:,1]
midv=xd['mid'].values
print('DEC mid brier/logloss',brier_score_loss(yd,midv),log_loss(yd,np.clip(midv,1e-6,1-1e-6)))
print('DEC gbdt brier/logloss',brier_score_loss(yd,pred),log_loss(yd,np.clip(pred,1e-6,1-1e-6)))
print('DEC pred mean',pred.mean(),'mid mean',midv.mean())
print('DEC model_p brier/logloss',brier_score_loss(yd,d.loc[d.model_p.notna(),'model_p']) if False else '')
ok=d.model_p.notna().values
print('DEC model_p cov',ok.mean(),'brier',brier_score_loss(yd[ok],d.loc[ok,'model_p'].clip(0.001,0.999)) if ok.any() else None)
print('importances',sorted(zip(xp.columns,m.feature_importances_),key=lambda z:-z[1])[:15])
