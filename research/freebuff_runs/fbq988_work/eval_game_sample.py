import pandas as pd, numpy as np
j=pd.read_parquet('research/freebuff_runs/fbq988_work/game_legs_derived_fair.parquet')
eq=pd.read_parquet('research/freebuff_runs/fbq988_work/game_entry_quotes.parquet')
eq=eq.drop(columns=['side','placed'],errors='ignore')
m=j.merge(eq,on=['ticket','market_ticker'],how='left')
m['real_ask']=m.side_ask.fillna(m.fill_price)
m['hit']=(m.leg_outcome=='hit').astype(float)
m['fee']=np.ceil(np.round(0.07*m.real_ask*(1-m.real_ask)*100,8))/100
m['profit']=m.hit - m.real_ask - m.fee
m['spread']=m.entry_ask-m.entry_bid
m['askdiff']=m.real_ask-m.entry_ask
print('n',len(m),'quote available',m.entry_ask.notna().sum())
print('ask diff describe',m.askdiff.describe().to_dict())
print('spread describe',m.spread.describe().to_dict())
print('spread<=0.05', (m.spread<=0.05+1e-9).sum())
print('missing quote rows',m[m.entry_ask.isna()][['market_ticker','side','real_ask','quote_ts','placed','leg_outcome','et_date']].head(10).to_string())
base=m[(m.hours_to_tip_calc>0)&m.leg_outcome.isin(['hit','miss'])&m.entry_bid.notna()&(m.spread<=0.05+1e-9)].copy()
print('\nBASE sample',len(base),'dates',base.et_date.astype(str).nunique(),'dates list',sorted(base.et_date.astype(str).unique()),'sports',base.sport.value_counts().to_dict(),'markets',base.market_type.value_counts().to_dict())
print('tickets',base.ticket.nunique(),'games',base.book_eid.nunique(),'tickers',base.market_ticker.nunique())
print('hit mean',base.hit.mean(),'ask mean',base.real_ask.mean(),'roi pre',(base.hit-base.real_ask).sum()/base.real_ask.sum(),'roi post',base.profit.sum()/base.real_ask.sum())
# divergence buckets
for col in ['div','div_exact']:
    print('\ncol',col)
    for th in [None,0,0.01,0.02,0.03,0.05]:
        if th is None: s=base
        else: s=base[base[col]>=th]
        if len(s)==0: print(th,0); continue
        print(f"th={th} n={len(s)} dates={s.et_date.astype(str).nunique()} hit={s.hit.mean():.3f} ask={s.real_ask.mean():.3f} roi_pre={(s.hit-s.real_ask).sum()/s.real_ask.sum():.3f} roi_post={s.profit.sum()/s.real_ask.sum():.3f} divpos={(s[col]>0).mean():.2f}")
print('\nby market')
print(base.groupby('market_type').agg(n=('ticket','size'),dates=('et_date','nunique'),hit=('hit','mean'),ask=('real_ask','mean'),div=('div','mean'),roi_post=('profit',lambda x: x.sum()/base.loc[x.index,'real_ask'].sum())).to_string())
print('\nby sport')
print(base.groupby('sport').agg(n=('ticket','size'),dates=('et_date','nunique'),hit=('hit','mean'),ask=('real_ask','mean'),div=('div','mean'),roi_post=('profit',lambda x: x.sum()/base.loc[x.index,'real_ask'].sum())).to_string())
# by date
print('\nby date')
print(base.groupby(base.et_date.astype(str)).agg(n=('ticket','size'),hit=('hit','mean'),ask=('real_ask','mean'),div=('div','mean'),roi_post=('profit',lambda x: x.sum()/base.loc[x.index,'real_ask'].sum())).to_string())
base.to_parquet('research/freebuff_runs/fbq988_work/game_primary_dataset.parquet',index=False)
m.to_parquet('research/freebuff_runs/fbq988_work/game_all_with_quotes.parquet',index=False)
