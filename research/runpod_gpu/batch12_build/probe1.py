
import pandas as pd, numpy as np, sys, time
sys.path.insert(0,'/workspace/master-betting/research/runpod_gpu')
import run_gpu_batch09 as b9
pd.set_option('display.width',250); pd.set_option('display.max_columns',80)
D='/workspace/master-betting/research/runpod_gpu/'
t=time.time()
s=pd.read_parquet(D+'batch11_build/data/kalshi_pregame_snapshots.parquet')
y=s[s.side=='yes'].drop(columns='side').rename(columns={'bid':'bid_yes','ask':'ask_yes'})
n=s[s.side=='no'][['snapshot_id','ticker','bid','ask']].rename(columns={'bid':'bid_no','ask':'ask_no'})
w=y.merge(n,on=['snapshot_id','ticker'],how='outer')
print('wide',len(w), round(time.time()-t,1))
parts=[]
c=pd.read_parquet(D+'batch11_build/data/kalshi_combo_legs.parquet'); c=c[c.outcome.isin(['hit','miss'])]
parts.append(pd.DataFrame({'ticker':c.market_ticker,'side':c.side.str.upper(),'sport':c.sport.str.upper(),'ask':c.side_ask,'hit':(c.outcome=='hit').astype(int),'src':'combo','prot':c.series.str.contains('PROT')}))
la=pd.read_json(D+'batch09_build/data/legs_all.jsonl',lines=True); la=la[la.result.isin(['hit','miss'])]
parts.append(pd.DataFrame({'ticker':la.ticker,'side':la.side.str.upper(),'sport':la.sport.str.upper().replace({'CBB':'NCAAB'}),'ask':la.ask,'hit':(la.result=='hit').astype(int),'src':'legs_all','prot':la.player.astype(str).str.upper().str.contains('PROTECTED')|la.market.astype(str).str.contains('PROT')}))
rt=pd.read_csv(D+'batch09_build/data/real_ticket_legs_export.csv'); rt=rt[(rt.platform=='kalshi')&rt.leg_result.isin(['hit','miss'])&rt.side.isin(['yes','no'])]
parts.append(pd.DataFrame({'ticker':rt.market_or_ticker,'side':rt.side.str.upper(),'sport':rt.sport.str.upper(),'ask':rt.fill_price,'hit':(rt.leg_result=='hit').astype(int),'src':'rt_fill','prot':rt.is_protected.astype(str).str.lower().isin(['yes','true','1'])}))
u=pd.concat(parts,ignore_index=True)
pm={x:b9.parse_ticker(x)[0] for x in u.ticker.unique()}
u['date']=u.ticker.map(pm)
u=u[u.date.notna()&(u.date<pd.Timestamp('2026-12-27'))&u.sport.isin(b9.CORE)]
px=u[u.ask.notna()].groupby(['ticker','side']).ask.median()
L=u.groupby(['ticker','side']).agg(sport=('sport','first'),hit=('hit','first'),date=('date','first'),prot=('prot','max')).reset_index()
L=L.merge(px.rename('ask').reset_index(),on=['ticker','side'],how='left')
print('legs',len(L),'priced',L.ask.notna().sum())
wc=w.sort_values('minutes_to_tip').drop_duplicates('ticker',keep='first')
L=L.merge(wc[['ticker','ask_yes','ask_no','bid_yes','bid_no','minutes_to_tip']],on='ticker',how='left')
L['snap_side_ask']=np.where(L.side=='YES',L.ask_yes,L.ask_no)
print('snap matched legs', L.ask_yes.notna().sum())
m=L.ask.notna()&L.snap_side_ask.notna()
print('recorded vs snap side ask corr', np.corrcoef(L.ask[m],L.snap_side_ask[m])[0,1], 'median abs diff', (L.ask[m]-L.snap_side_ask[m]).abs().median(), 'within 3c', ((L.ask[m]-L.snap_side_ask[m]).abs()<=0.03).mean())
print('unpriced legs with snapshot', (L.ask.isna()&L.snap_side_ask.notna()).sum(), 'unpriced total', L.ask.isna().sum())
L['px']=L.ask.fillna(L.snap_side_ask.where((L.snap_side_ask>0)&(L.snap_side_ask<1)))
print('priced after snap', L.px.notna().sum())
L['band']=pd.cut(L.px,[0,.2,.5,.8,.95,1.01],right=False)
print(pd.crosstab([L.sport,L.side],L.band, dropna=False))
print('prot', L.prot.sum())
print(L.date.min(), L.date.max())
keys=set(zip(L.ticker,L.side))
L['opp_recorded']=[(t,'NO' if sd=='YES' else 'YES') in keys for t,sd in zip(L.ticker,L.side)]
print('legs whose opposite side also recorded as a leg', L.opp_recorded.sum())
L.to_parquet(D+'batch12_build/probe_legs.parquet')
print(round(time.time()-t,1))
