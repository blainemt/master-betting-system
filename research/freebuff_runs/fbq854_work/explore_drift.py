import importlib.util, numpy as np, pandas as pd
from pathlib import Path
ROOT = Path('/workspace/master-betting')
spec = importlib.util.spec_from_file_location('fbq838', ROOT / 'research/freebuff_runs/fbq838_ml_mlb_k_residual_over_kalshi_mid_manager_leash.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
f = pd.read_parquet(ROOT/'research/freebuff_runs/fbq854_work/features.parquet')
q = pd.read_parquet(ROOT/'research/freebuff_runs/fbq529_work/kalshi_k_quotes.parquet')
q['game_pk']=pd.to_numeric(q['game_pk'],errors='coerce'); q=q[q.game_pk.notna()].copy(); q['game_pk']=q.game_pk.astype(int)
q['k_line']=(pd.to_numeric(q['floor_strike'],errors='coerce')+0.5).round().astype(int)
q['pname']=q['title'].astype(str).str.split(':').str[0].map(m.nrm)
f26=f[f.season==2026].copy(); f26['pname']=f26['name'].map(m.nrm)
cols=['game_pk','pname','pitcher_id','p_throws','slate_date','y_k','bf','opp_lineup_k_prior','opp_lineup_k_vs_hand_prior','opp_lineup_whiff_prior','p_k_pa_s','p_whiff_s','ump_called_strike_rate_prior','wx_temp_f','p_rest_days']
q=q.merge(f26[cols].drop_duplicates(['game_pk','pname']),on=['game_pk','pname'],how='left')
q=q[q.pitcher_id.notna()].copy()
q['y']=(q.result.astype(str).str.lower()=='yes').astype(float)
q['sp6']=q.yes_ask_6h-q.yes_bid_6h; q['sp60']=q.yes_ask_60m-q.yes_bid_60m if 'yes_bid_60m' in q else np.nan
q['sp_pre']=q.yes_ask_pre-q.yes_bid_pre
q['dr60']=q.yes_ask_60m-q.yes_ask_6h
q['drpre']=q.yes_ask_pre-q.yes_ask_6h
q['mom']=q.yes_ask_pre-q.yes_ask_60m
filt=(q.sp6<=0.050001)&(q.sp_pre<=0.050001)&q.yes_ask_6h.notna()&q.yes_ask_60m.notna()&q.yes_ask_pre.notna()&q.bf.fillna(0)>=1
z=q[filt].copy()
print('rows',len(z),'games',z.game_pk.nunique(),'dates',z.slate_date.nunique(), 'sp6>5c excluded',int((q.sp6>0.050001).sum()))
print('lineup k corr with drift60', z[['opp_lineup_k_prior','opp_lineup_k_vs_hand_prior','p_k_pa_s','yes_ask_6h','dr60','drpre']].corr().round(4).to_string())
for c in ['opp_lineup_k_prior','opp_lineup_k_vs_hand_prior','p_k_pa_s']:
 z['b']=pd.qcut(z[c],5,duplicates='drop')
 print('---',c); print(z.groupby('b',observed=True).agg(n=('dr60','size'),dr60=('dr60','mean'),drpre=('drpre','mean'),ask6=('yes_ask_6h','mean'),hit6=('y','mean'),lineupk=(c,'mean')).round(5).to_string())
# residual: lineup K relative to 6h ask implied expectation
z['lineup_surp']=z.opp_lineup_k_prior-z.groupby('slate_date')['opp_lineup_k_prior'].transform('mean')
print('surp corr', z[['lineup_surp','dr60','drpre']].corr().round(4).to_string())
