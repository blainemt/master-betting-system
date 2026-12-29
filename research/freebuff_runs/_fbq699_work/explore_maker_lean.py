import importlib.util, time
import numpy as np, pandas as pd
t0=time.time()
HERE='/workspace/master-betting/research/freebuff_runs'
spec=importlib.util.spec_from_file_location('mfs', HERE+'/maker_fill_simulator.py')
mfs=importlib.util.module_from_spec(spec); spec.loader.exec_module(mfs)
q=pd.read_parquet(HERE+'/_fbq699_work/quote_panel_lean.parquet')
print('loaded lean',len(q),round(time.time()-t0,1),flush=True)
q['spread']=pd.to_numeric(q['spread'],errors='coerce')
for c in ['bid','ask','minutes_to_tip','model_p']:
    q[c]=pd.to_numeric(q[c],errors='coerce')
q=mfs.add_future_min_ask(q)
print('future ask done',round(time.time()-t0,1),flush=True)
entries=mfs.add_resting_orders(q, require_future=True)
print('entries',len(entries),'dates',entries.slate_date.nunique(),'time',round(time.time()-t0,1),flush=True)
entries['spread_bucket']=np.where(entries.spread<=0.011,'1c',np.where(entries.spread<=0.021,'2c','3-5c'))
entries['mid']=0.5*(entries.bid+entries.ask)
# depth features from yes sizes (market-level imbalance)
ybs=pd.to_numeric(entries.yes_bid_size,errors='coerce').to_numpy(float)
yas=pd.to_numeric(entries.yes_ask_size,errors='coerce').to_numpy(float)
tot=ybs+yas
imb=np.where(tot>0,(ybs-yas)/tot,np.nan)
entries['depth_imb_yes']=imb
entries['depth_bucket']=np.where(imb>0.33,'BID_HEAVY',np.where(imb<-0.33,'ASK_HEAVY','BALANCED'))
entries['alt_flag']=np.where(entries.series.isin(['KXNCAAMBSPREAD','KXNCAAMBTOTAL']), 'NCAAB_GAME','OTHER')
entries['spread_bucket']=entries['spread_bucket'].astype(str)
entries.to_parquet(HERE+'/_fbq699_work/maker_entries.parquet',index=False)
print('saved entries',round(time.time()-t0,1),flush=True)
# quick cells
rows=[]
for scope, base in [('ALL',entries),('NBA',entries[entries.sport=='NBA']),('NCAAB',entries[entries.sport=='NCAAB']),('NHL',entries[entries.sport=='NHL'])]:
    for h in sorted(base.horizon.unique()):
        for sb in ['1c','2c','3-5c']:
            sub=base[(base.horizon==h)&(base.spread_bucket==sb)]
            if len(sub)<50: continue
            for tag,lc,fc in [('bid','L_bid','fill_bid'),('bid1c','L_1c','fill_1c')]:
                st=mfs.cell_stats(sub, lc, fc, B=100, seed=699, include_date=True)
                if not st: continue
                pt=st['point']; cg=st['ci_gid']
                rows.append(dict(scope=scope,h=h,sb=sb,tag=tag,n=pt['n'],nf=pt['n_fill'],dates=pt['n_dates'],
                    fill=pt['fill_rate'],y_all=pt['y_all'],y_fill=pt['y_fill'],adv=pt['adverse_vs_all'],
                    adv_lo=cg.get('adverse_vs_all',[None,None])[0],adv_hi=cg.get('adverse_vs_all',[None,None])[1],
                    roi=pt['roi_fill_ceil'],roi_lo=cg.get('roi_fill_ceil',[None,None])[0],roi_hi=cg.get('roi_fill_ceil',[None,None])[1]))
                print(rows[-1],flush=True)
pd.DataFrame(rows).to_csv(HERE+'/_fbq699_work/maker_cells_quick.csv',index=False)
print('done',round(time.time()-t0,1))
