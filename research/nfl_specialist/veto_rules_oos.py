"""Walk-forward test of pre-game veto rules on raw-model 80%+ NFL Dabble legs. Rule parameters are chosen
using only prior weeks; scored on the next week. Reads /tmp/nfl_audit_D.pkl from calibration_audit.py."""
import pandas as pd, numpy as np, json
D=pd.read_pickle('/tmp/nfl_audit_D.pkl'); H=D[D.model_prob>=.8].copy()
out={}
out['flag10_share']=dict(n=len(H),flagged=int((H.gap_pts>10).sum()))
out['flag10_hit']=H.groupby(H.gap_pts>10).y.agg(['size','mean']).round(3).to_dict()
H['gap30']=H.gap_pts>30
out['by_gap30']=H.groupby('gap30').agg(n=('y','size'),hit=('y','mean'),model=('model_prob','mean'),mkt=('mkt_p','mean')).round(3).to_dict('index')
weeks=sorted(H.week.unique()); rows=[]
for w in weeks:
    tr=H[H.week<w]; te=H[H.week==w]
    if len(tr)<40 or len(te)==0: continue
    # type veto: types with >=8 prior 80%+ legs and prior hit < 0.60
    st=tr.groupby('type').y.agg(['size','mean']); bad=set(st[(st['size']>=8)&(st['mean']<.6)].index)
    # gap threshold: best prior-week kept hit rate among {10,20,30,40,none} with >=20 kept
    best=None;bh=-1
    for t in [10,20,30,40,999]:
        k=tr[tr.gap_pts<=t]
        if len(k)>=20 and k.y.mean()>bh: bh=k.y.mean();best=t
    for name,keep in [('none',np.ones(len(te),bool)),('type_veto',~te.type.isin(bad).values),(f'gap_cap',(te.gap_pts<=best).values),('both',(~te.type.isin(bad)&(te.gap_pts<=best)).values)]:
        rows.append(dict(week=w,rule=name,param=(sorted(bad) if 'type' in name or name=='both' else best),n_all=len(te),n_kept=int(keep.sum()),hits_kept=int(te.y.values[keep].sum()),n_vetoed=int((~keep).sum()),hits_vetoed=int(te.y.values[~keep].sum())))
R=pd.DataFrame(rows); R.to_csv('research/nfl_specialist/audit_out/veto_rules_walkforward.csv',index=False)
P=R.groupby('rule')[['n_kept','hits_kept','n_vetoed','hits_vetoed']].sum(); P['hit_kept']=(P.hits_kept/P.n_kept).round(3); P['hit_vetoed']=(P.hits_vetoed/P.n_vetoed).round(3)
print(R.to_string()); print(P); print(json.dumps(out,indent=1,default=str))
P.to_csv('research/nfl_specialist/audit_out/veto_rules_pooled.csv')
json.dump(out,open('research/nfl_specialist/audit_out/flag10.json','w'),indent=1,default=str)
