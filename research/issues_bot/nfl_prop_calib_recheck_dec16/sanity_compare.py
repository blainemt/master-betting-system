"""Compare the recheck legs_fresh.csv with the Dec 9 legs_fresh.csv on common ids. Read-only; prints only."""
import sys, pandas as pd, numpy as np
from pathlib import Path
HERE=Path(__file__).parent
old=pd.read_csv(HERE.parent/'nfl_prop_calib_fix'/'legs_fresh.csv')
new=pd.read_csv(HERE/'legs_fresh.csv')
print('old rows',len(old),'new rows',len(new))
print('new pt counts:'); print(new.groupby('pt').size().to_string())
m=old.merge(new,on='id',suffixes=('_o','_n'))
print('common ids',len(m),'old ids missing in new',len(set(old.id)-set(new.id)),'new ids not in old',len(set(new.id)-set(old.id)))
for c in ['mu_fresh','p_fresh','snap3_fresh','model_prob','mkt_p','y','actual']:
    a,b=m[c+'_o'],m[c+'_n']
    both=a.notna()&b.notna()
    print(f'{c}: nan mismatch {int((a.isna()!=b.isna()).sum())}, max abs diff {float((a[both]-b[both]).abs().max()) if both.any() else None}, n diff>1e-9 {int(((a[both]-b[both]).abs()>1e-9).sum())}')
print('join_o vs join_n:'); print(pd.crosstab(m.join_o.fillna('NA'),m.join_n.fillna('NA')).to_string())
print('game_id mismatch',int((m.game_id_o.fillna('')!=m.game_id_n.fillna('')).sum()))
