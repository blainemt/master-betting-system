"""Issues Bot recheck, Dec 16 2026. Calibration of graded NFL player-prop legs by slate date, using the recheck legs_fresh.csv
and the walk-forward weights written by the copied calib_eval.py (legs_scored.csv).
Stages: served = model_prob; fresh = p_fresh; fixed_wf = calib_eval p_fixed (walk-forward w, cap .75);
fixed_serve = scripts/nfl_props_fixed.py rule with calib.json: p = m + w[stat]*(p_fresh - m),
cap .75, .70 when venue == Dabble, never above m + .10 (lower bound not touched, as in the script).
Writes recheck_metrics.csv, recheck_reliability.csv, recheck_legs.csv and prints tables."""
import json, numpy as np, pandas as pd
from pathlib import Path
HERE=Path(__file__).parent
EPS=1e-4
def brier(p,y): return float(np.mean((p-y)**2))
def ll(p,y): p=np.clip(p,EPS,1-EPS); return float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p)))
cal=json.loads((HERE/'calib.json').read_text())
S=pd.read_csv(HERE/'legs_scored.csv')
S['p_fixed_serve']=np.nan
for i,r in S.iterrows():
    m,p=r.mkt_p,r.p_fresh
    q=m+cal['w'][r.mtype]*(p-m)
    cap=cal['dabble_main_line_cap'] if str(r.venue).lower()=='dabble' else cal['cap']
    S.at[i,'p_fixed_serve']=min(q,cap,m+cal['never_above_market_plus'])
S=S.rename(columns={'p_fixed':'p_fixed_wf'})
S.to_csv(HERE/'recheck_legs.csv',index=False)
STAGES=[('served','model_prob'),('fresh','p_fresh'),('fixed_wf','p_fixed_wf'),('fixed_serve','p_fixed_serve'),('market','mkt_p')]
B=[0,.5,.6,.7,.8,1.0001]; LB=['<50','50-60','60-70','70-80','80+']
sets={
 'DEC13_WEEK_all(pt Dec 10 only)':S[S.week=='2026-12-13'],
 'DEC10_Dabble':S[(S.pt=='2026-12-10')&(S.venue=='Dabble')],
 'DEC10_Kalshi':S[(S.pt=='2026-12-10')&(S.venue=='Kalshi')],
 'SET176':S[(S.venue=='Dabble')&S.id.isin(pd.read_csv(HERE/'set176_joined.csv').id)],
 'DABBLE_ALL_through_Dec7':S[(S.venue=='Dabble')&(S.pt<='2026-12-07')],
 'DABBLE_post_restore_Nov25_Dec7':S[(S.venue=='Dabble')&(S.pt>='2026-11-25')&(S.pt<='2026-12-07')],
 'DABBLE_ALL_incl_Dec10':S[S.venue=='Dabble'],
 'KALSHI_ALL':S[S.venue=='Kalshi'],
}
met=[];rel=[]
for name,df in sets.items():
    print(f'\n=== {name} n={len(df)} pts={sorted(df.pt.unique())} venues={df.venue.value_counts().to_dict()}')
    if len(df)==0: continue
    for st,c in STAGES:
        met.append(dict(set=name,stage=st,n=len(df),mean_p=df[c].mean(),hit=df.y.mean(),brier=brier(df[c],df.y),logloss=ll(df[c],df.y)))
        b=pd.cut(df[c],B,labels=LB,right=False)
        row=[]
        for lb in LB:
            x=df[b==lb]
            rel.append(dict(set=name,stage=st,bucket=lb,n=len(x),mean_p=x[c].mean() if len(x) else np.nan,hit=x.y.mean() if len(x) else np.nan))
            row.append(f"{lb}: {len(x)}/{x[c].mean():.3f}/{x.y.mean():.3f}" if len(x) else f"{lb}: 0")
        print(f'  {st:12s} Brier {brier(df[c],df.y):.4f} LL {ll(df[c],df.y):.4f} mean_p {df[c].mean():.3f} | '+' | '.join(row))
    print(f'  hit rate {df.y.mean():.3f}; served>=.80: n={(df.model_prob>=.8).sum()} hits={int(df[df.model_prob>=.8].y.sum())}; '
          f'fresh>=.80: n={(df.p_fresh>=.8).sum()}; fixed_serve>=.80: n={(df.p_fixed_serve>=.8).sum()}; fixed_wf>=.80: n={(df.p_fixed_wf>=.8).sum()}; '
          f'fixed_serve>=.70: n={(df.p_fixed_serve>=.7).sum()} hits={int(df[df.p_fixed_serve>=.7].y.sum())}; fixed_serve>=.65: n={(df.p_fixed_serve>=.65).sum()} hits={int(df[df.p_fixed_serve>=.65].y.sum())}')
pd.DataFrame(met).round(4).to_csv(HERE/'recheck_metrics.csv',index=False)
pd.DataFrame(rel).round(4).to_csv(HERE/'recheck_reliability.csv',index=False)
# raw fresh-file view of Dec 10 (before calib_eval market filter)
F=pd.read_csv(HERE/'legs_fresh.csv'); F=F[F.pt>='2026-12-10']
print('\nlegs_fresh rows pt>=Dec10:',len(F)); print(F.groupby(['pt','venue']).agg(n=('id','size'),graded=('y',lambda s:s.notna().sum()),mkt_missing=('mkt_p',lambda s:s.isna().sum()),p_fresh_missing=('p_fresh',lambda s:s.isna().sum()),served_ge80=('model_prob',lambda s:(s>=.8).sum())).to_string())
print('Dec10 served>=.80 legs:'); print(F[(F.pt>='2026-12-10')&(F.model_prob>=.8)][['id','player','mtype','selection','line','model_prob','mkt_p','p_fresh','y']].to_string())
print('Dec10 max served', F.model_prob.max().round(4))
D=S[S.pt=='2026-12-10']
print('\nDec10 scored legs detail:'); print(D[['id','player','mtype','selection','line','model_prob','p_fresh','mkt_p','w','p_fixed_wf','p_fixed_serve','y']].round(4).to_string())
