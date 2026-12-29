import sys,json,numpy as np,pandas as pd
fn=sys.argv[1]
R=pd.read_csv(fn)
def q(a,p): return float(np.percentile(a,p)) if len(a) else None
out={}
def summ(df):
    d={}
    d['n_matched']=int(len(df))
    ok=df[df.status=='ok']
    d['n_ok']=int(len(ok))
    if not len(ok): return d
    c=ok[ok.caught==1]
    d['n_caught_within_3h']=int(len(c)); d['frac_caught']=round(len(c)/len(ok),3)
    d['n_censored']=int(len(ok)-len(c))
    if len(c):
        lag=c.lag_obs_s/60
        d['lag_min_obs']=dict(mean=round(lag.mean(),1),median=round(lag.median(),1),p10=round(q(lag,10),1),p25=round(q(lag,25),1),p75=round(q(lag,75),1),p90=round(q(lag,90),1))
        d['kalshi_moved_at_or_before_book_post_obs_frac']=round(float((c.lag_obs_s<=0).mean()),3)
        d['lag_after_post_only_min']=dict(n=int((c.lag_obs_s>0).sum()),median=round(float(c[c.lag_obs_s>0].lag_obs_s.median()/60),1) if (c.lag_obs_s>0).any() else None)
        d['bracket_width_min_median']=round(float(((c.lag_hi_s-c.lag_lo_s)/60).median()),1)
        d['caught_within_min']={m:round(float((c.lag_obs_s<=m*60).sum()/len(ok)),3) for m in (5,15,30,60)}
    for tag,name in (('a','stale_ub_last_kalshi_quote_before_post'),('b','first_kalshi_quote_after_post')):
        e=ok[ok[f'net_{tag}'].notna()]
        if len(e):
            d[name]=dict(n=int(len(e)),gross_mean=round(float(e[f'gross_{tag}'].mean()),4),gross_median=round(float(e[f'gross_{tag}'].median()),4),
              fee_mean=round(float(e[f'fee_{tag}'].mean()),4),net_mean=round(float(e[f'net_{tag}'].mean()),4),net_median=round(float(e[f'net_{tag}'].median()),4),
              net_pos_frac=round(float((e[f'net_{tag}']>0).mean()),3),net_gt_2c_frac=round(float((e[f'net_{tag}']>0.02).mean()),3),
              net_p90=round(q(e[f'net_{tag}'],90),4),
              ask_median=round(float(e[f'ask_{tag}'].median()),3),size_median=float(e[f'size_{tag}'].median()),
              n_pos_size_ge10=int(((e[f'net_{tag}']>0)&(e[f'size_{tag}']>=10)).sum()),
              median_age_min=round(float(e[f'age_{tag}_s'].median()/60),1))
    return d
for grp in ('move','control'):
  for src in ('Pinnacle','Bovada','FanDuel','ALL'):
    for smp in ('IS','OOS'):
        df=R[(R.grp==grp)&(R['sample']==smp)]
        if src!='ALL': df=df[df.source==src]
        if len(df): out[f'{grp}|{src}|{smp}']=summ(df)
json.dump(out,open(fn.replace('.csv','_summary.json'),'w'),indent=1)
print(json.dumps(out,indent=1))
