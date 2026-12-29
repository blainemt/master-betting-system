import importlib.util, numpy as np, pandas as pd
from pathlib import Path
ROOT=Path('/workspace/master-betting')
spec=importlib.util.spec_from_file_location('fbq838', ROOT/'research/freebuff_runs/fbq838_ml_mlb_k_residual_over_kalshi_mid_manager_leash.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
f=pd.read_parquet(ROOT/'research/freebuff_runs/fbq854_work/features.parquet')
tl=pd.read_parquet(ROOT/'research/freebuff_runs/fbq854_work/team_lineup_prior.parquet')
q=pd.read_parquet(ROOT/'research/freebuff_runs/fbq529_work/kalshi_k_quotes.parquet')
q['game_pk']=pd.to_numeric(q['game_pk'],errors='coerce'); q=q[q.game_pk.notna()].copy(); q['game_pk']=q.game_pk.astype(int)
q['pname']=q['title'].astype(str).str.split(':').str[0].map(m.nrm)
f26=f[f.season==2026].copy(); f26['pname']=f26['name'].map(m.nrm)
cols=['game_pk','pname','pitcher_id','slate_date','y_k','bf','opp_id','opp_lineup_k_prior','opp_lineup_k_vs_hand_prior','opp_lineup_whiff_prior','p_k_pa_s','p_whiff_s','ump_called_strike_rate_prior','wx_temp_f','p_rest_days','team_leash_bf_std','p_bf_s']
q=q.merge(f26[cols].drop_duplicates(['game_pk','pname']),on=['game_pk','pname'],how='left')
tl2=tl[['game_pk','team_id','tm_prior','lineup_k','surp']].rename(columns={'team_id':'opp_id','tm_prior':'opp_tm_k_prior','lineup_k':'tm_lineup_k','surp':'lineup_surp_vs_team'})
q=q.merge(tl2,on=['game_pk','opp_id'],how='left')
q=q[q.pitcher_id.notna()].copy(); q['y']=(q.result.astype(str).str.lower()=='yes').astype(float)
q['sp6']=q.yes_ask_6h-q.yes_bid_6h; q['sp_pre']=q.yes_ask_pre-q.yes_bid_pre
q['dr60']=q.yes_ask_60m-q.yes_ask_6h; q['drpre']=q.yes_ask_pre-q.yes_ask_6h
q['mid6']=0.5*(q.yes_ask_6h+q.yes_bid_6h)
filt=(q.sp6<=0.050001)&(q.sp_pre<=0.050001)&q.yes_ask_6h.notna()&q.yes_ask_60m.notna()&q.yes_ask_pre.notna()&q.bf.fillna(0)>=1
z=q[filt].copy()
print('rows',len(z),'surp coverage',z.lineup_surp_vs_team.notna().mean())
zcols=['opp_lineup_k_prior','opp_lineup_k_vs_hand_prior','lineup_surp_vs_team','opp_tm_k_prior','p_k_pa_s','p_whiff_s','yes_ask_6h','sp6','n_pre_candles','ump_called_strike_rate_prior','wx_temp_f']
zz=z[['dr60','drpre','y']+zcols].dropna()
X=np.column_stack([np.ones(len(zz)),zz[zcols].values])
for tgt in ['dr60','drpre']:
 Y=zz[tgt].values
 beta=np.linalg.lstsq(X,Y,rcond=None)[0]
 pred=X@beta
 resid=Y-pred
 print('===',tgt,'R2',round(1-resid.var()/Y.var(),5),'stdY',round(Y.std(),5))
 for c,b in zip(['const']+zcols,beta): print(f'  {c:30s} {b:+.5f}')
 corr=np.corrcoef(pred,Y)[0,1]
 print('  corr pred vs target',round(corr,4),'pred q5/q95',np.percentile(pred,[5,95]).round(5))
