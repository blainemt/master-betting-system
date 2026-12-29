# Scout 183b: same setup as scout183; gap by main-line level for alt legs priced >=0.80 (offsets 3-10), 2025 holdout.
import pandas as pd, numpy as np
exec(open('research/web_scout/scout183_real_mainline_alt.py').read().split("rows=[]")[0])
out=[]
for off in range(3,11):
    t=te.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]
    t['pm']=sf(t.thr.values,t.mu.values,r); t['y']=(t.actual>=t.thr).astype(int); t['off']=off; out.append(t[t.pm>=0.80])
a=pd.concat(out)
a['lineb']=pd.cut(a.line,[0,10,15,20,25,99],right=False)
print(a.groupby('lineb',observed=True).agg(n=('y','size'),games=('gid','nunique'),p=('pm','mean'),hit=('y','mean')).assign(gap=lambda x:(x.hit-x.p).round(4)).round(4).to_string())
a['rel']=a.off/a.line
a['relb']=pd.cut(a.rel,[0,0.3,0.45,0.6,5],right=False)
print(a.groupby('relb',observed=True).agg(n=('y','size'),p=('pm','mean'),hit=('y','mean')).assign(gap=lambda x:(x.hit-x.p).round(4)).round(4).to_string())
# train-season check of same table (in-sample r) to see stability
