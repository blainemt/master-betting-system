"""Secondary: fit (d,c) for rebounds on 2023-25 train, freeze to fit_params_reb.json. Pooled single group (no role/star split)."""
import json, numpy as np, pandas as pd, os
from mixlib import *
D=os.path.dirname(os.path.abspath(__file__)); rr=art_r('player_rebounds')
x=pd.read_pickle(f'{D}/train_reb.pkl'); x=x[(x.line%1==.5)&x.p.between(.02,.98)].copy(); x['r']=x.line.map(rr); x=x[x.r.notna()]
f=fit(x.line.values,x.p.values,x.r.values,x.actual.values); print('reb',f,'zero share',(x.actual==0).mean())
json.dump(f,open(f'{D}/fit_params_reb.json','w'),indent=1)
