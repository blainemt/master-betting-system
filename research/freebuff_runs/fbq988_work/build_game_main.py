import pandas as pd, numpy as np
bf=pd.read_parquet('research/freebuff_runs/fbq988_work/book_game_fair.parquet')
bf['snapshot_ts']=pd.to_datetime(bf.snapshot_ts,utc=True,errors='coerce')
bf['point']=bf.point.astype(float)
bf['fair']=bf.fair.astype(float)
bf['n_books']=bf.n_books.fillna(0)
# h2h main: exactly outcome rows
h=bf[bf.market=='h2h'][['event_id','snapshot_ts','commence_time','outcome','fair','n_books','overround']].copy()
h.to_parquet('research/freebuff_runs/fbq988_work/book_game_main_h2h.parquet',index=False)
# spread main per outcome: max n_books, then fair closest 0.5
s=bf[bf.market=='spreads'].copy()
s['absdev']=(s.fair-0.5).abs()
s=s.sort_values(['event_id','snapshot_ts','outcome','n_books','absdev'],ascending=[True,True,True,False,True])
sm=s.drop_duplicates(['event_id','snapshot_ts','outcome'],keep='first')
sm[['event_id','snapshot_ts','commence_time','outcome','point','fair','n_books','overround']].to_parquet('research/freebuff_runs/fbq988_work/book_game_main_spread.parquet',index=False)
# total main per event/snapshot using Over row
t=bf[(bf.market=='totals') & (bf.outcome=='Over')].copy()
t['absdev']=(t.fair-0.5).abs()
t=t.sort_values(['event_id','snapshot_ts','n_books','absdev'],ascending=[True,True,False,True])
tm=t.drop_duplicates(['event_id','snapshot_ts'],keep='first')
tm[['event_id','snapshot_ts','commence_time','point','fair','n_books','overround']].rename(columns={'point':'main_point','fair':'main_fair','n_books':'main_n_books'}).to_parquet('research/freebuff_runs/fbq988_work/book_game_main_total.parquet',index=False)
print('main rows h2h/spread/total',len(h),len(sm),len(tm))
print('spread main abs fair-0.5 median', (sm.fair-0.5).abs().median(),'total',(tm.fair-0.5).abs().median())
print('spread nbooks median',sm.n_books.median(),'total',tm.n_books.median())
