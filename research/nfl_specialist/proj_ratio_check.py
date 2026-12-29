"""Projection-vs-market-line sanity check. ratio = projected_stat / line. Tests whether legs whose projection sits far
from the market line (model missing role/usage) hit less. Walk-forward: threshold picked on prior weeks only."""
import pandas as pd, numpy as np
D=pd.read_pickle('/tmp/nfl_audit_D.pkl')
D['ratio']=D.projected_stat/D.line
D['rband']=pd.cut(D.ratio,[0,.4,.5,.6,.7,.8,.9,1.1,1.3,10]).astype(str)
U=D[D.selection=='under']
print('ALL Dabble UNDER legs by proj/line ratio'); print(U.groupby('rband').agg(n=('y','size'),hit=('y','mean'),model=('model_prob','mean'),mkt=('mkt_p','mean')).round(3))
H=D[D.model_prob>=.8]
print('80%+ legs by ratio (under only)'); a=H[H.selection=='under'].groupby('rband').agg(n=('y','size'),hit=('y','mean'),model=('model_prob','mean'),mkt=('mkt_p','mean')).round(3); print(a)
print('80%+ with projection missing:',H.projected_stat.isna().sum(), H[H.projected_stat.isna()].y.mean().round(3))
rows=[]
for w in sorted(H.week.unique()):
    tr=H[(H.week<w)&H.ratio.notna()]; te=H[H.week==w]
    if len(tr)<40: continue
    best=None;bh=-1
    for t in [0,.4,.5,.6,.7]:
        k=tr[(tr.selection=='over')|(tr.ratio>=t)]
        if len(k)>=20 and k.y.mean()>bh+1e-9: bh=k.y.mean();best=t
    keep=((te.selection=='over')|(te.ratio>=best)|te.ratio.isna()).values
    rows.append(dict(week=w,thr=best,n=len(te),n_kept=int(keep.sum()),hit_kept=int(te.y.values[keep].sum()),n_veto=int((~keep).sum()),hit_veto=int(te.y.values[~keep].sum())))
R=pd.DataFrame(rows); print(R); s=R.sum(numeric_only=True); print('pooled kept',s.hit_kept,'/',s.n_kept,'veto',s.hit_veto,'/',s.n_veto)
a.to_csv('research/nfl_specialist/audit_out/dabble_80plus_under_by_proj_ratio.csv')
U.groupby('rband').agg(n=('y','size'),hit=('y','mean'),model=('model_prob','mean'),mkt=('mkt_p','mean')).round(3).to_csv('research/nfl_specialist/audit_out/dabble_under_by_proj_ratio.csv')
R.to_csv('research/nfl_specialist/audit_out/proj_ratio_walkforward.csv',index=False)
