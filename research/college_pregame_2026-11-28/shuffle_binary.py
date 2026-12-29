#!/usr/bin/env python3
"""Shuffled-winner sanity checks on earlier seasons, before price evaluation."""
from pathlib import Path
import json,numpy as np,pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression,Ridge
from scipy.stats import norm
from sklearn.metrics import log_loss
from build_cbb_v2 import M as CBB
from build_cfb_v2 import M as CFB
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
def run(f,cols,train_season,test_season):
 train=f[f.season==train_season];test=f[f.season==test_season];rng=np.random.default_rng(110428);y=train.y.to_numpy(int);model=make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=1000));model.fit(train[cols],rng.permutation(y));p=model.predict_proba(test[cols])[:,1];base=np.repeat(y.mean(),len(test));return {'training_season':train_season,'test_season':test_season,'train_n':len(train),'test_n':len(test),'shuffled_logloss':float(log_loss(test.y,p,labels=[0,1])),'base_rate_logloss':float(log_loss(test.y,base,labels=[0,1])),'base_minus_shuffled':float(log_loss(test.y,base,labels=[0,1])-log_loss(test.y,p,labels=[0,1]))}
cbb=pd.read_parquet(HERE/'cbb_v2_features.parquet');g=pd.read_parquet(ROOT/'data/cbb/games.parquet');g['game_id']=g.game_id.astype(str);cbb=cbb.merge(g[['game_id','home_score','away_score']],on='game_id');cbb['y']=(cbb.home_score>cbb.away_score).astype(int)
cfb=pd.read_parquet(HERE/'cfb_v2_features.parquet');cfb['y']=(cfb.margin>0).astype(int)
def score_ridge_shuffle(f,cols,train_season,test_season):
 train=f[f.season==train_season];test=f[f.season==test_season];rng=np.random.default_rng(110428);ys=rng.permutation(train.margin.to_numpy());m=make_pipeline(StandardScaler(),Ridge(alpha=100));m.fit(train[cols],ys);sd=float(np.std(ys-m.predict(train[cols]),ddof=1));p=norm.sf(.5,loc=m.predict(test[cols]),scale=sd);base=np.repeat(train.y.mean(),len(test));return {'shuffled_logloss':float(log_loss(test.y,p,labels=[0,1])),'base_rate_logloss':float(log_loss(test.y,base,labels=[0,1])),'note':'actual ridge family, permuted training score margins'}

out={'cbb':run(cbb,CBB,2025,2026),'cfb':run(cfb,CFB,2024,2025),'cfb_actual_ridge':score_ridge_shuffle(cfb,CFB,2024,2025),'note':'permutation of earlier training labels; test season outcomes are development, no 2026–27 prices or outcomes used'}
(HERE/'binary_shuffle.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
