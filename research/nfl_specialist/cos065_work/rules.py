import pandas as pd, numpy as np
C=pd.read_pickle('/tmp/cos065_C.pkl'); C=C[C.outcome.isin(['hit','miss'])].copy(); C['y']=(C.outcome=='hit').astype(int); C['sd']=C.side.str.upper()
C['venue']='Kalshi combo'; C['sel']=np.where(C.sd=='YES','over','under'); C['line']=C.thr-0.5; C['ask']=C.side_ask; C['mp']=C.model_p
C['hi']=(C.side_ask>=.8)|(C.model_p>=.8); C['bug']=False
G=pd.read_pickle('/tmp/cos065_G2.pkl'); G['venue']='pick_log '+G.venue; G['sel']=G.selection; G['ask']=G.mkt; G['mp']=G.model_prob
G['hi']=(G.model_prob>=.8)|(G.mkt>=.8)
G=G[G.mtype.isin(['receptions','reception_yds','rush_yds','pass_yds','touchdowns'])]
cols=['venue','player','position','mtype','sel','line','ask','mp','y','hi','bug','game_id','team','week','offense_pct','l3_snap','l3_snap_min','l_snap_cv','l_targets','l_receptions','l_receiving_yards','l_carries','l_rushing_yards','l_attempts','l_passing_yards','l_offense_pct','l_adot','l_carry_share','l_maxrec_max','l_rec25_rate','l_deep_rate','l_maxrush_max','l_tds','l_zero_rec','l_rec_le1','l_rush_lt10','l_rush_lt25','l_recyds_lt10','l3_tgt_min','l3_car_min','team_spread','total_line','roof','wind','prior_gp','receptions','receiving_yards','rushing_yards','passing_yards','max_rec','max_rush','tds','margin','max_lead_q4']
L=pd.concat([C[cols],G[cols]],ignore_index=True)
L=L[L.hi].copy()
L['side']=np.where(L.sel=='over','YES','NO')
# line relative to lagged mean
mean_col={'receptions':'l_receptions','reception_yds':'l_receiving_yards','rush_yds':'l_rushing_yards','pass_yds':'l_passing_yards'}
L['lmean']=[r[mean_col[r.mtype]] if r.mtype in mean_col else np.nan for _,r in L.iterrows()]
L['line_over_mean']=L.line/L.lmean.replace(0,np.nan)
L.to_pickle('/tmp/cos065_legs.pkl')
print(len(L)); print(L.groupby(['venue','side']).agg(n=('y','size'),hit=('y','mean')).round(3))
print('panel missing', L.game_id.isna().sum(), 'prior_gp<3', (L.prior_gp<3).sum())
