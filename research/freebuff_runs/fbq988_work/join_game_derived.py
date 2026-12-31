import pandas as pd, numpy as np
from scipy.stats import norm
g=pd.read_parquet('research/freebuff_runs/fbq988_work/game_legs_mapped_events.parquet').rename(columns={'outcome':'leg_outcome'})
g['placed']=pd.to_datetime(g['placed'],utc=True,errors='coerce')
g['line']=g['line'].astype(float)
g['game_start']=pd.to_datetime(g['game_start_utc'],utc=True,errors='coerce')
g['hours_to_tip_calc']=(g.game_start-g.placed).dt.total_seconds()/3600
# sigma from hist games
h=pd.read_parquet('research/freebuff_runs/fbq_fs_20261229_1455_0086_work/inputs/hist_games.parquet')
h=h[h.date_et.astype(str)<'2026-07-01'].copy()
h['res']=np.where(h.market=='spread',h.home_margin+h.line,h.actual_total-h.line)
sig=h[h.market.isin(['spread','total'])].groupby(['league','market']).res.std().to_dict()
print('sigmas',sig)
sigma_spread={k[0].lower():v for k,v in sig.items() if k[1]=='spread'}
sigma_total={k[0].lower():v for k,v in sig.items() if k[1]=='total'}
hm=pd.read_parquet('research/freebuff_runs/fbq988_work/book_game_main_h2h.parquet')
sm=pd.read_parquet('research/freebuff_runs/fbq988_work/book_game_main_spread.parquet')
tm=pd.read_parquet('research/freebuff_runs/fbq988_work/book_game_main_total.parquet')
for d in [hm,sm,tm]: d['snapshot_ts']=pd.to_datetime(d.snapshot_ts,utc=True)

def nearest_prior(df,keys):
    df=df[df.snapshot_ts<=df.placed].copy()
    df=df.sort_values(keys+['snapshot_ts'])
    df=df.drop_duplicates(keys,keep='last')
    return df

parts=[]
# totals
gt=g[(g.market_type=='total') & g.book_eid.notna() & g.line.notna() & g.placed.notna()].copy()
m=gt.merge(tm,left_on='book_eid',right_on='event_id',how='inner',suffixes=('','_bk'))
m=nearest_prior(m,['ticket','market_ticker','placed'])
sig_t=m.sport.map(sigma_total)
mu=sig_t*norm.ppf(m.main_fair)
m['p_yes']=norm.sf((m.line - m.main_point - mu)/sig_t)
m['derived_from']='total_main_normal'
parts.append(m.rename(columns={'snapshot_ts':'book_snapshot_ts','main_point':'book_main_point','main_fair':'book_main_fair','main_n_books':'book_main_n_books'}))
# spreads
gs=g[(g.market_type=='spread') & g.book_eid.notna() & g.book_outcome.notna() & g.line.notna() & g.placed.notna()].copy()
m=gs.merge(sm,left_on=['book_eid','book_outcome'],right_on=['event_id','outcome'],how='inner',suffixes=('','_bk'))
m=nearest_prior(m,['ticket','market_ticker','placed'])
sig_s=m.sport.map(sigma_spread)
mu=sig_s*norm.ppf(m.fair)
m['p_yes']=norm.sf((m.line + m.point - mu)/sig_s)
m['derived_from']='spread_main_normal'
parts.append(m.rename(columns={'snapshot_ts':'book_snapshot_ts','point':'book_main_point','fair':'book_main_fair','n_books':'book_main_n_books'}))
# h2h
gm=g[(g.market_type=='moneyline') & g.book_eid.notna() & g.book_outcome.notna() & g.placed.notna()].copy()
m=gm.merge(hm,left_on=['book_eid','book_outcome'],right_on=['event_id','outcome'],how='inner',suffixes=('','_bk'))
m=nearest_prior(m,['ticket','market_ticker','placed'])
m['p_yes']=m.fair
m['derived_from']='h2h_book_fair'
m['book_main_point']=np.nan; m['book_main_fair']=m.fair; m['book_main_n_books']=m.n_books
parts.append(m.rename(columns={'snapshot_ts':'book_snapshot_ts'}))
j=pd.concat(parts,ignore_index=True)
j['fair_sel']=np.where(j.side=='yes',j.p_yes,1-j.p_yes)
j['ask']=j.side_ask.fillna(j.fill_price)
j['div']=j.fair_sel-j.ask
j['stale_h']=(j.placed-j.book_snapshot_ts).dt.total_seconds()/3600
# exact-point override check using book_game_fair
bf=pd.read_parquet('research/freebuff_runs/fbq988_work/book_game_fair.parquet')
bf['snapshot_ts']=pd.to_datetime(bf.snapshot_ts,utc=True)
# build exact keys for spread and total
ex_parts=[]
bs=bf[bf.market=='spreads'][['event_id','snapshot_ts','outcome','point','fair']].rename(columns={'outcome':'book_outcome','point':'exact_point','fair':'exact_fair'})
gs2=j[j.market_type=='spread'][['ticket','market_ticker','placed','book_eid','book_outcome','line','book_snapshot_ts']].copy()
gs2['exact_point']=-gs2.line
ex_parts.append(gs2.merge(bs,left_on=['book_eid','book_outcome','book_snapshot_ts','exact_point'],right_on=['event_id','book_outcome','snapshot_ts','exact_point'],how='left'))
bt=bf[(bf.market=='totals')&(bf.outcome=='Over')][['event_id','snapshot_ts','point','fair']].rename(columns={'point':'exact_point','fair':'exact_fair'})
gt2=j[j.market_type=='total'][['ticket','market_ticker','placed','book_eid','line','book_snapshot_ts']].copy(); gt2['exact_point']=gt2.line
ex_parts.append(gt2.merge(bt,left_on=['book_eid','book_snapshot_ts','exact_point'],right_on=['event_id','snapshot_ts','exact_point'],how='left'))
ex=pd.concat(ex_parts,ignore_index=True)[['ticket','market_ticker','placed','exact_fair']].drop_duplicates(['ticket','market_ticker','placed'])
j=j.merge(ex,on=['ticket','market_ticker','placed'],how='left')
# exact fair conversion: for spread exact_fair is team cover prob; for total exact_fair is Over prob; both p_yes
j['exact_p_yes']=j.exact_fair
j['has_exact']=j.exact_p_yes.notna()
j['p_yes_exact_used']=j.exact_p_yes.fillna(j.p_yes)
j['fair_sel_exact']=np.where(j.side=='yes',j.p_yes_exact_used,1-j.p_yes_exact_used)
j['div_exact']=j.fair_sel_exact-j.ask
j.to_parquet('research/freebuff_runs/fbq988_work/game_legs_derived_fair.parquet',index=False)
print('derived joined legs',len(j),j.groupby('market_type').size().to_dict(),'dates',j.et_date.astype(str).nunique())
print('by sport',j.groupby('sport').size().to_dict())
print('pregame', (j.hours_to_tip_calc>0).sum(),'settled',j.leg_outcome.isin(['hit','miss']).sum())
pre=j[(j.hours_to_tip_calc>0)&(j.leg_outcome.isin(['hit','miss']))]
print('pre settled',len(pre),'dates',pre.et_date.astype(str).nunique(),'counts',pre.groupby('market_type').size().to_dict(),'exact frac',pre.has_exact.mean())
print('pre dates',pre.groupby(pre.et_date.astype(str)).size().to_dict())
print(pre.groupby('market_type').agg(n=('ticket','size'),mean_div=('div','mean'),mean_div_exact=('div_exact','mean'),pos=('div',lambda x:(x>0).sum()),med_stale=('stale_h','median')).to_string())
print(pre[['market_ticker','market_type','side','line','ask','book_main_point','book_main_fair','fair_sel','fair_sel_exact','div','div_exact','leg_outcome','et_date','hours_to_tip_calc','derived_from']].head(20).to_string())
