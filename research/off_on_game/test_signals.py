import pandas as pd, numpy as np, json
from sklearn.linear_model import LogisticRegression
m=pd.read_pickle('cache/hist_props.pkl')
m['lp']=np.log(m.p_over.clip(.02,.98)/(1-m.p_over.clip(.02,.98)))
S={}
st=m.stat
def col(suffix): return pd.Series([m.at[i,f'{s}_{suffix}'] for i,s in zip(m.index,st)],index=m.index)
m['l10']=col('l10'); m['l20']=col('l20'); m['l3']=col('l3'); m['prev']=col('prev'); m['sd10']=col('sd10')
dvp={'pts':'dvp_posg_pts','reb':'dvp_posg_reb','ast':'dvp_posg_ast','tpm':'dvp_posg_tpm'}
m['dvp']=[m.at[i,dvp[s]] for i,s in zip(m.index,st)]
spl={'pts':'split_b2b_pts','reb':'split_b2b_reb','ast':'split_b2b_ast','tpm':'split_b2b_tpm'}
sig={
 'min_trend_l3_vs_l20': m.min_l3-m.min_l20,
 'min_prev_vs_l20': m.min_prev-m.min_l20,
 'form_l10_minus_line': (m.l10-m.line)/m.line.clip(lower=.5),
 'form_l3_minus_line': (m.l3-m.line)/m.line.clip(lower=.5),
 'prev_minus_line': (m.prev-m.line)/m.line.clip(lower=.5),
 'b2b': m.b2b.astype(float),
 'rest3plus': (m.rest_days>=3).astype(float),
 'home': m.home.astype(float),
 'vacated_min': m.vacated_min.fillna(0),
 'vacated_same_pos': m.vacated_same_pos.fillna(0),
 'opp_dvp': m.dvp,
 'pace_sum': m.t_pace+m.ot_pace,
 'net_mismatch': (m.t_net_rtg-m.ot_net_rtg).abs(),
 'hot3_l5_vs_l40': m.fg3pct_l5-m.fg3pct_l40,
 'tpa_trend': m.tpa_l3-m.tpa_l20,
 'fga_trend': m.fga_l3-m.fga_l20,
 'starter_change_up': ((m.starter_now==1)&(m.starter_prev==0)).astype(float),
 'starter_change_down': ((m.starter_now==0)&(m.starter_prev==1)).astype(float),
 'first_back': m.first_back.fillna(0).astype(float),
 'three_in_four': m.three_in_four.astype(float),
 'travel_tz_abs': m.tz_abs.fillna(0),
 'altitude_visitor': m.altitude_visitor.fillna(0).astype(float),
 'pf36': m.p_pf36,
 'cv10': m.sd10/m.l10.clip(lower=.5),
 'age': m.age,
 'opp_b2b': m.opp_b2b.astype(float),
 'blowout_sens': pd.to_numeric(m.blowout_sens,errors='coerce'),
}
tr=m.season.isin([2023,2024]); te=m.season==2025
def ll(y,p): p=np.clip(p,1e-4,1-1e-4); return -np.mean(y*np.log(p)+(1-y)*np.log(1-p))
out=[]
for stat in ['pts','reb','ast','tpm','ALL']:
  for name,x in sig.items():
    msk=(m.stat==stat) if stat!='ALL' else pd.Series(True,index=m.index)
    d=pd.DataFrame({'lp':m.lp,'x':x,'y':m.over,'s':m.season})[msk].dropna()
    a=d[d.s.isin([2023,2024])]; b=d[d.s==2025]
    if len(a)<500 or len(b)<300 or d.x.std()==0: continue
    mu,sd=a.x.mean(),a.x.std(); za=(a.x-mu)/sd; zb=(b.x-mu)/sd
    lr=LogisticRegression(C=1e3).fit(np.c_[a.lp,za],a.y)
    base=LogisticRegression(C=1e3).fit(a[['lp']],a.y)
    pb=lr.predict_proba(np.c_[b.lp,zb])[:,1]; p0=base.predict_proba(b[['lp']])[:,1]
    # extreme quintile check on test: over rate minus market among top and bottom 20% of x
    q1,q4=a.x.quantile(.2),a.x.quantile(.8)
    lo=b[b.x<=q1]; hi=b[b.x>=q4]
    def ex(z): return (z.y.mean()-1/(1+np.exp(-z.lp)).mean()) if len(z) else np.nan
    loA=a[a.x<=q1]; hiA=a[a.x>=q4]
    out.append(dict(stat=stat,signal=name,n_tr=len(a),n_te=len(b),coef=lr.coef_[0][1],
      ll_gain_bp=(ll(b.y,p0)-ll(b.y,pb))*1e4, tr_hi_minus_lo=ex(hiA)-ex(loA), te_hi_minus_lo=ex(hi)-ex(lo),
      te_hi_excess=ex(hi), te_lo_excess=ex(lo), n_hi=len(hi), n_lo=len(lo)))
o=pd.DataFrame(out).round(4)
o.to_csv('main_line_signals.csv',index=False)
print(o.sort_values('ll_gain_bp',ascending=False).to_string())
# market calibration
m['pb']=pd.cut(m.p_over,[0,.3,.4,.45,.5,.55,.6,.7,1])
print(m.groupby(['pb']).agg(n=('over','size'),hit=('over','mean'),mkt=('p_over','mean')))
