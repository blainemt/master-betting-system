"""Time-split test of the 'last-3 dip' rule on raw-model 80%+ NFL Dabble legs.
Direction chosen on weeks before Nov 22 only; scored on Nov 22+ (Nov 22, Nov 29, Dec 6 weeks)."""
import pandas as pd, numpy as np
def pc(k,n,method=None,z=1.96):
    ph=k/n; d=1+z*z/n; c=(ph+z*z/(2*n))/d; h=z*np.sqrt(ph*(1-ph)/n+z*z/(4*n*n))/d; return c-h,c+h
F=pd.read_pickle('/tmp/nfl_audit_F.pkl'); H=F[F.model_prob>=.8].copy()
H['against']=H.l3_vs_line<=0   # last-3 average does NOT support the side (for unders: last-3 avg >= line)
tr=H[H.week<'2026-11-22']; te=H[H.week>='2026-11-22']
for nm,x in [('train (before Nov22)',tr),('test (Nov22+)',te)]:
    for a in [True,False]:
        g=x[x.against==a]; k=int(g.y.sum()); n=len(g); lo,hi=pc(k,n,method='wilson') if n else (np.nan,np.nan)
        print(f"{nm:22s} last3_{'AGAINST' if a else 'SUPPORTS'}_side n={n} games={g.event_id.nunique()} hit={k}/{n}={k/max(n,1):.3f} wilson95=[{lo:.3f},{hi:.3f}] mean_model={g.model_prob.mean():.3f} mean_mkt={g.mkt_p.mean():.3f}")
print(te.groupby(['week','against']).y.agg(['size','sum']))
# also: Brier on test for raw vs rule-adjusted (shrink supports-side legs to their train hit rate)
rate={a:tr[tr.against==a].y.mean() for a in [True,False]}
p_rule=te.against.map(rate).values; y=te.y.values
print('test Brier raw',round(np.mean((te.model_prob.values-y)**2),4),'| rule-bucket rate',round(np.mean((p_rule-y)**2),4),'| market',round(np.mean((te.mkt_p.values-y)**2),4))
