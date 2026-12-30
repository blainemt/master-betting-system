#!/usr/bin/env python3
"""v8 count-only inspection (NO ROI computed). Writes mask_counts_v8.json."""
import json, os
import pandas as pd, numpy as np
PANEL='research/freebuff_runs/fbq_fs_20261228_1733_0019_work/entry_panel.parquet'
OUT='research/freebuff_runs/fbq_fs_20261228_2322_0043_work/mask_counts_v8.json'
TRAIN_CUT='2026-12-13'
df=pd.read_parquet(PANEL)
m_tot=df[(df.market_type=='total')&df.is_main].groupby('game_key')['line'].min().rename('main_total').reset_index()
m_spr=df[(df.market_type=='spread')&df.is_main].groupby('game_key')['line'].min().rename('main_spread').reset_index()
df=df.merge(m_tot,on='game_key',how='left').merge(m_spr,on='game_key',how='left')
df['line_dist']=np.where(df.market_type=='total',(df.line-df.main_total).abs(),
                  np.where(df.market_type=='spread',(df.line-df.main_spread).abs(), np.nan))
tr=df[(df.sd<TRAIN_CUT)]
mtot=tr[(tr.market_type=='total')&tr.is_main][['game_key','sport','line']].drop_duplicates('game_key')
med_tot=mtot.groupby('sport')['line'].median().to_dict()
mspr=tr[(tr.market_type=='spread')&tr.is_main][['game_key','sport','line']].drop_duplicates('game_key')
med_spr=mspr.groupby('sport')['line'].median().to_dict()
ld_med={}
trnear=tr[tr.bucket=='near']
for mt in ['spread','total']:
    ld_med[mt]=trnear[trnear.market_type==mt].groupby('sport')['line_dist'].median().to_dict()
df['med_tot']=df.sport.map(med_tot); df['med_spr']=df.sport.map(med_spr)
df['high_main_total']=df.main_total.notna() & (df.main_total>=df.med_tot)
df['low_main_total']=df.main_total.notna() & (df.main_total<df.med_tot)
df['large_main_spread']=df.main_spread.notna() & (df.main_spread>=df.med_spr)
df['small_main_spread']=df.main_spread.notna() & (df.main_spread<df.med_spr)
df['ld_le_med']=False
for mt in ['spread','total']:
    m=(df.market_type==mt)&df.line_dist.notna()
    med=df.sport.map(ld_med[mt])
    df.loc[m,'ld_le_med']=(df.loc[m,'line_dist']<=med[m])
g=df[df.y.notna()]
near=g.bucket.eq('near'); ns=near&(g.market_type=='spread'); nt=near&(g.market_type=='total')
w=pd.to_numeric(g.yes_ask)-pd.to_numeric(g.yes_bid)
ym=(pd.to_numeric(g.yes_ask)+pd.to_numeric(g.yes_bid))/2.0
masks={
 'near_spread_high_total': ns & g.high_main_total,
 'near_spread_low_total': ns & g.low_main_total,
 'near_total_large_spread': nt & g.large_main_spread,
 'near_total_small_spread': nt & g.small_main_spread,
 'near_spread_ld_le': ns & g.ld_le_med,
 'near_spread_ld_gt': ns & g.line_dist.notna() & ~g.ld_le_med,
 'near_spread_above_main': ns & g.main_spread.notna() & (g.line>g.main_spread),
 'near_spread_below_main': ns & g.main_spread.notna() & (g.line<g.main_spread),
 'near_minutes_le35': near & (g.minutes_to_tip<=35),
 'near_minutes_ge65': near & (g.minutes_to_tip>=65),
 'near_tight_mid40_60': near & (w<=0.01+1e-9) & ym.between(0.40,0.60),
 'near_spread_modelYES_002': ns & g.model_p_hist.notna() & ((g.model_p_hist-pd.to_numeric(g.yes_ask))>=0.02),
 'near_spread_NBA': ns & (g.sport=='NBA'),
 'near_spread_NHL': ns & (g.sport=='NHL'),
 'near_total_NCAAB': nt & (g.sport=='NCAAB'),
 'near_total_NHL': nt & (g.sport=='NHL'),
 'near_total_NBA': nt & (g.sport=='NBA'),
 'near_spread_all': ns,
 'near_all': near,
}
out={'train_cut':TRAIN_CUT,
     'sport_main_total_train_medians':{k:float(v) for k,v in med_tot.items()},
     'sport_main_spread_train_medians':{k:float(v) for k,v in med_spr.items()},
     'sport_line_dist_train_medians':{mt:{k:float(v) for k,v in d.items()} for mt,d in ld_med.items()},
     'counts':{}}
for k,m in masks.items():
    s=g[m]
    out['counts'][k]={'n':int(len(s)),'dates':int(s.sd.nunique()),'games':int(s.game_key.nunique())}
    print(f'{k:28s} n={len(s):6d} dates={s.sd.nunique():2d} games={s.game_key.nunique():4d}')
os.makedirs(os.path.dirname(OUT),exist_ok=True)
open(OUT,'w').write(json.dumps(out,indent=1))
print('wrote',OUT)
