import pandas as pd, numpy as np
g=pd.read_parquet('research/freebuff_runs/fbq988_work/game_legs_mapped_events.parquet')
g=g.rename(columns={'outcome':'leg_outcome'})
bf=pd.read_parquet('research/freebuff_runs/fbq988_work/book_game_fair.parquet')
g['placed']=pd.to_datetime(g['placed'],utc=True,errors='coerce')
g['line']=g['line'].astype(float)
bf['snapshot_ts']=pd.to_datetime(bf['snapshot_ts'],utc=True,errors='coerce')
bf['point']=bf['point'].astype(float)
parts=[]
# totals
gt=g[(g.market_type=='total') & g.book_eid.notna() & g.line.notna()].copy()
gt['point']=gt['line']
bt=bf[(bf.market=='totals') & (bf.outcome=='Over')][['event_id','snapshot_ts','point','fair','n_books','overround']].copy()
parts.append(gt.merge(bt,left_on=['book_eid','point'],right_on=['event_id','point'],how='inner'))
# spread
gs=g[(g.market_type=='spread') & g.book_eid.notna() & g.book_outcome.notna() & g.line.notna()].copy()
gs['point']=-gs['line']
bs=bf[bf.market=='spreads'][['event_id','outcome','snapshot_ts','point','fair','n_books','overround']].copy().rename(columns={'outcome':'book_outcome'})
parts.append(gs.merge(bs,left_on=['book_eid','book_outcome','point'],right_on=['event_id','book_outcome','point'],how='inner'))
# moneyline
gm=g[(g.market_type=='moneyline') & g.book_eid.notna() & g.book_outcome.notna()].copy()
bm=bf[bf.market=='h2h'][['event_id','outcome','snapshot_ts','fair','n_books','overround']].copy().rename(columns={'outcome':'book_outcome'})
parts.append(gm.merge(bm,left_on=['book_eid','book_outcome'],right_on=['event_id','book_outcome'],how='inner'))
j=pd.concat(parts,ignore_index=True)
print('joined before prior filter rows',len(j),'unique legs',j[['ticket','market_ticker','placed']].drop_duplicates().shape[0],j.groupby('market_type')['ticket'].nunique().to_dict())
j=j[j.snapshot_ts<=j.placed].copy()
j=j.sort_values(['ticket','market_ticker','placed','snapshot_ts'])
j=j.drop_duplicates(['ticket','market_ticker','placed'],keep='last')
print('joined with prior legs',len(j),j.groupby('market_type').size().to_dict(),'dates',j.et_date.astype(str).nunique())
j['fair_sel']=np.where(j.side=='yes',j.fair,1-j.fair)
j['div']=j.fair_sel-j.ask
j['stale_h']=(j.placed-j.snapshot_ts).dt.total_seconds()/3600
j['hours_to_tip_calc']=(pd.to_datetime(j.start_x,utc=True)-j.placed).dt.total_seconds()/3600
j.to_parquet('research/freebuff_runs/fbq988_work/game_legs_joined_fair.parquet',index=False)
print(j.groupby('market_type').agg(n=('ticket','size'),dates=('et_date','nunique'),mean_div=('div','mean'),pos=('div',lambda x:(x>0).sum()),med_stale=('stale_h','median'),nb2=('n_books',lambda x:(x>=2).sum())).to_string())
print('all dates',sorted(j.et_date.dropna().astype(str).unique()))
print('date counts',j.groupby(j.et_date.astype(str)).size().to_dict())
print(j[['market_ticker','market_type','side','line','ask','fair_sel','div','n_books','leg_outcome','et_date','stale_h','hours_to_tip_calc']].head(15).to_string())
