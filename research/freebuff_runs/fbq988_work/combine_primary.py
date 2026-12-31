import pandas as pd, numpy as np
g=pd.read_parquet('research/freebuff_runs/fbq988_work/game_all_with_quotes.parquet')
p=pd.read_parquet('research/freebuff_runs/fbq988_work/props_primary_explore.parquet')
pq=pd.read_parquet('research/freebuff_runs/fbq988_work/props_entry_quotes.parquet').drop(columns=['side','placed'],errors='ignore')
p=p.merge(pq,on=['ticket','market_ticker'],how='left')
# standardize
g['real_ask']=g.side_ask.fillna(g.fill_price)
p['real_ask']=p.side_ask.fillna(p.fill_price)
p['hit']=(p.outcome=='hit').astype(float)
p['fair_sel']=p.book_fair
p['div']=p.fair_sel-p.real_ask
p['spread']=p.entry_ask-p.entry_bid
p['fee']=np.ceil(np.round(0.07*p.real_ask*(1-p.real_ask)*100,8))/100
p['profit']=p.hit-p.real_ask-p.fee
p['hours_to_tip_calc']=p.hours_to_tip
p['sport']=p['sport_x'].str.lower() if 'sport_x' in p else p['sport']
p['market_type']=p['market_type']
p['game_cluster']=p['event_id']
p['source']='prop_main_exact'
g['game_cluster']=g['book_eid']
g['source']='game_main_derived'
# only pregame settled for props; filter game same
cols=['ticket','market_ticker','side','real_ask','entry_bid','entry_ask','spread','hit','fee','profit','et_date','sport','market_type','fair_sel','div','hours_to_tip_calc','game_cluster','source']
baseg=g[(g.hours_to_tip_calc>0)&g.leg_outcome.isin(['hit','miss'])&g.entry_bid.notna()&(g.spread<=0.05+1e-9)]
basep=p[(p.hours_to_tip_calc>0)&p.outcome.isin(['hit','miss'])&p.entry_bid.notna()&(p.spread<=0.05+1e-9)]
comb=pd.concat([baseg[cols],basep[cols]],ignore_index=True)
comb.to_parquet('research/freebuff_runs/fbq988_work/primary_combined.parquet',index=False)
print('game base',len(baseg),'prop base',len(basep),'combined',len(comb),'dates',comb.et_date.astype(str).nunique(),'tickets',comb.ticket.nunique(),'games',comb.game_cluster.nunique())
print('prop base dates',basep.et_date.astype(str).value_counts().to_dict())
print('prop spread<=',p[p.hours_to_tip_calc>0].spread.describe().to_dict())
print(comb.groupby('source').agg(n=('ticket','size'),hit=('hit','mean'),ask=('real_ask','mean'),roi_pre=('profit',lambda x: np.nan),div=('div','mean')).to_string())
for src,d in comb.groupby('source'):
    print(src,'n',len(d),'roi_pre',(d.hit-d.real_ask).sum()/d.real_ask.sum(),'roi_post',d.profit.sum()/d.real_ask.sum(),'dates',d.et_date.astype(str).nunique())
print('combined overall roi pre/post',(comb.hit-comb.real_ask).sum()/comb.real_ask.sum(),comb.profit.sum()/comb.real_ask.sum())
for th in [0,0.01,0.02]:
    s=comb[comb.div>th]
    print('div>',th,'n',len(s),'dates',s.et_date.astype(str).nunique(),'hit',s.hit.mean(),'ask',s.real_ask.mean(),'roi_post',s.profit.sum()/s.real_ask.sum())
print(comb.groupby([comb.et_date.astype(str),'source']).size().to_string())
