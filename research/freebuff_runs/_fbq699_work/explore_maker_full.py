import importlib.util, time, json, sys
import numpy as np, pandas as pd, duckdb
t0=time.time()
HERE='/workspace/master-betting/research/freebuff_runs'
ROOT='/workspace/master-betting'
spec=importlib.util.spec_from_file_location('mfs', HERE+'/maker_fill_simulator.py')
mfs=importlib.util.module_from_spec(spec); spec.loader.exec_module(mfs)
QUOTE_GLOB=ROOT+'/research/model_continuous/quote_time_log/log/*.parquet'
RESULTS=ROOT+'/research/forward_tracker/results.jsonl'
SERIES=['KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS','KXNCAAMBTOTAL','KXNCAAMBSPREAD','KXNCAAMBGAME','KXNFLSPREAD','KXNFLTOTAL','KXNFLGAME']
print('loading quotes...',flush=True)
q=mfs.load_quote_panel(QUOTE_GLOB, RESULTS, SERIES, spread_max=0.05, bad_mmdd=('11-28','11-29'))
print('loaded',len(q),'dates',q.slate_date.nunique(),'time',time.time()-t0,flush=True)
# sizes
con=duckdb.connect(); con.execute('set threads=2')
sz=con.execute(f"""SELECT ticker, snapshot_ts_utc, yes_bid_size, yes_ask_size, main_line_rank, volume, open_interest
FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
WHERE side='yes' AND pregame AND ask_valid AND bid>0 AND ask>0 AND ask<1
  AND (ask-bid)>=0 AND (ask-bid)<=0.05 AND minutes_to_tip>0""").fetchdf()
print('sizes',len(sz),time.time()-t0,flush=True)
sz=sz.drop_duplicates(['ticker','snapshot_ts_utc']).copy()
sz['snapshot_ts_utc']=pd.to_datetime(sz['snapshot_ts_utc'],utc=True)
q=q.merge(sz,on=['ticker','snapshot_ts_utc'],how='left')
print('merged sizes',len(q),time.time()-t0,flush=True)
q=mfs.add_future_min_ask(q)
print('future min ask done',time.time()-t0,flush=True)
entries=mfs.add_resting_orders(q, require_future=True)
print('entries',len(entries),'dates',entries.slate_date.nunique(),'time',time.time()-t0,flush=True)
entries['spread_bucket']=np.where(entries.spread<=0.011,'1c',np.where(entries.spread<=0.021,'2c','3-5c'))
entries['mid']=0.5*(entries.bid+entries.ask)
# depth imbalance
ybs=pd.to_numeric(entries.yes_bid_size,errors='coerce').to_numpy(float); yas=pd.to_numeric(entries.yes_ask_size,errors='coerce').to_numpy(float)
tot=ybs+yas
imb=np.where(tot>0,(ybs-yas)/tot,np.nan)
entries['depth_imb_yes']=imb
entries['depth_bucket']=np.where(imb>0.33,'BID_HEAVY',np.where(imb<-0.33,'ASK_HEAVY','BALANCED'))
entries['toxicity_depth']=np.where(entries.side=='yes',imb,-imb)  # positive = own side bids heavy? see
print('horizons',entries.horizon.value_counts().to_dict(),flush=True)
# cells by scope x horizon x spread x limit
for scope, base in [('ALL',entries),('NBA',entries[entries.sport=='NBA']),('NCAAB',entries[entries.sport=='NCAAB']),('NHL',entries[entries.sport=='NHL'])]:
    for h in sorted(base.horizon.unique()):
        for sb in ['1c','2c','3-5c']:
            sub=base[(base.horizon==h)&(base.spread_bucket==sb)]
            if len(sub)<50: continue
            for tag,lc,fc in [('bid','L_bid','fill_bid'),('bid1c','L_1c','fill_1c')]:
                st=mfs.cell_stats(sub, lc, fc, B=100, seed=699, include_date=True)
                if not st: continue
                pt=st['point']; cg=st['ci_gid']
                print(f"FULL {scope} h{h} {sb} {tag} n={pt['n']} nf={pt['n_fill']} dates={pt['n_dates']} fill={pt['fill_rate']:.3f} y_all={pt['y_all']:.3f} y_fill={pt['y_fill']} adv={pt['adverse_vs_all']} ci={cg.get('adverse_vs_all')} roi={pt['roi_fill_ceil']} rci={cg.get('roi_fill_ceil')}",flush=True)
print('total elapsed',time.time()-t0)
entries.to_parquet('research/freebuff_runs/_fbq699_work/maker_entries.parquet',index=False)
