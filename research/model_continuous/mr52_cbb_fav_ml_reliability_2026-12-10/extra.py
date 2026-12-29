# MR-52 extra.py: EXPLORATORY (not preregistered) diagnostic of WHY Jan-Mar favorites are overconfident. Descriptive only.
import numpy as np, pandas as pd, json
o=pd.read_parquet('data/cbb/oos_predictions.parquet')
t=o.start_utc.dt.tz_convert('America/Los_Angeles'); o['mon']=t.dt.month
o['phase']=np.where(o.mon.isin([11,12]),'ND',np.where(o.mon.isin([1,2,3]),'JM','OTHER'))
o['margin']=o.home_score-o.away_score
out={}
for (s,p),x in o.groupby(['season','phase']):
    if p=='OTHER': continue
    b=np.polyfit(x.mean_margin,x.margin,1)
    r=x.margin-x.mean_margin
    fav=x[x.p_home_win.sub(.5).abs()>=.25]
    sgn=np.where(fav.p_home_win>=.5,1,-1)
    out[f'{s}_{p}']={'n':len(x),'slope_margin_on_mean_margin':float(b[0]),'intercept':float(b[1]),'mean_resid':float(r.mean()),'resid_sd':float(r.std()),'mean_sd_margin_used':float(x.sd_margin.mean()),
      'fav_n':len(fav),'fav_mean_pred_margin':float((sgn*fav.mean_margin).mean()),'fav_mean_actual_margin':float((sgn*fav.margin).mean()),'fav_resid_sd':float((sgn*(fav.margin-fav.mean_margin)).std())}
json.dump(out,open('research/model_continuous/mr52_cbb_fav_ml_reliability_2026-12-10/extra.json','w'),indent=1)
for k,v in out.items(): print(k,{a:round(b,3) for a,b in v.items()})
