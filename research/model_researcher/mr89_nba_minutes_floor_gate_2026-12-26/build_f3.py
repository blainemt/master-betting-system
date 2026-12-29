import sys, glob, gc
from pathlib import Path
import pandas as pd
BASE=Path('/workspace/master-betting')
sys.path.insert(0,str(BASE)); sys.path.insert(0,str(BASE/'research/model_continuous/quote_time_log'))
import score_quote_log as S
merged={}
for p in (BASE/'research/forward_tracker/results.jsonl', Path('/workspace/mr_overnight_20261224/qtl/results_cache.jsonl'), BASE/'research/strategy_lab/pools/results_public_cache.jsonl'):
    if p.exists(): merged.update(S.load_results(p))
print('results',len(merged))
fs=sorted(glob.glob(str(BASE/'research/model_continuous/quote_time_log/log/snap_*.parquet')))
acc=None
cols=None
for i in range(0,len(fs),35):
    chunk=[]
    for f in fs[i:i+35]:
        df=pd.read_parquet(f)
        df=df[(df.sport=='NBA')&(df.pregame==True)&(df.minutes_to_tip>=S.MIN_MTT)&(df.minutes_to_tip<=S.MAX_MTT)]
        if not df.empty: chunk.append(df)
    if not chunk: continue
    part=pd.concat(chunk,ignore_index=True)
    if acc is not None: part=pd.concat([acc,part],ignore_index=True)
    part['_dist']=(part.minutes_to_tip-30.0).abs()
    part=part.sort_values(['ticker','side','_dist','snapshot_ts_utc'],ascending=[True,True,True,False])
    acc=part.drop_duplicates(['ticker','side'],keep='first').drop(columns='_dist')
    del chunk,part; gc.collect()
sel=acc
sel['game_start_dt']=pd.to_datetime(sel.game_start_utc,utc=True)
sel=sel[sel.game_start_dt<=pd.Timestamp.now(tz='UTC')]
d=S.attach_outcomes(sel,merged)
print('snaps',len(fs),'selected started',len(sel),d.outcome_state.value_counts().to_dict())
g=d[d.outcome_state=='graded'].copy()
g['slate_date_et']=g.game_start_dt.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
g.to_parquet('/tmp/mr89/f3_nba_graded.parquet',index=False)
print(len(g), g.slate_date_et.min(), g.slate_date_et.max(), g.series.value_counts().to_dict())
print(g.groupby('slate_date_et').size().tail(10).to_dict())
