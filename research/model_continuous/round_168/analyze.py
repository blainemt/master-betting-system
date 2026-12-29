#!/usr/bin/env python3
import hashlib, json, re
from pathlib import Path
import numpy as np
import pandas as pd

root=Path('/workspace/master-betting')
base=root/'research/college_pregame_2026-11-28'
out=root/'research/model_continuous/round_168'
files=[base/'kalshi_pregame_prices.parquet',base/'eligible_markets.parquet']
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''): h.update(block)
    return h.hexdigest()
d=pd.read_parquet(files[0]); counts={'source_rows':len(d)}
d=d[(d.series=='KXNCAAMBTOTAL')&(d.horizon=='last')].copy(); counts['last_total_rows']=len(d)
start=pd.to_datetime(d.scheduled_start_utc,utc=True,errors='coerce'); end=pd.to_datetime(d.candle_end_utc,utc=True,errors='coerce')
d=d[(start>=pd.Timestamp('2026-11-01',tz='UTC'))&(start<=pd.Timestamp('2026-11-28 19:00',tz='UTC'))&(end<start)].copy(); counts['in_window_timed']=len(d)
m=pd.read_parquet(files[1],columns=['ticker','strike_type']).drop_duplicates(); assert not m.ticker.duplicated().any()
d=d.merge(m,on='ticker',how='left',validate='many_to_one'); d=d[~d.ticker.duplicated(keep=False)].copy(); counts['unique_ticker_rows']=len(d)
num=pd.to_numeric(d.yes_sub_title.str.extract(r'^Over\s+([0-9]+(?:\.[0-9]+)?)\s+points$',flags=re.I,expand=False),errors='coerce'); strike=d.floor_strike
valid=(d.strike_type.eq('greater') & num.notna() & np.isfinite(strike) & ((num-strike).abs()<1e-9) & ((strike%1-.5).abs()<1e-9) & d.result.isin(['yes','no']) & np.isfinite(d.yes_bid) & np.isfinite(d.yes_ask) & (d.yes_bid>0) & (d.yes_bid<=d.yes_ask) & (d.yes_ask<1) & d.game_id.notna() & d.event_ticker.notna())
d=d[valid].copy(); counts['valid_contract_rows']=len(d)
events=d.groupby('game_id').event_ticker.nunique(); bad=set(events[events>1].index); counts['games_multiple_events_excluded']=len(bad); counts['rows_multiple_events_excluded']=int(d.game_id.isin(bad).sum()); d=d[~d.game_id.isin(bad)].copy()
d['mid']=(d.yes_bid+d.yes_ask)/2; d['distance']=(d.mid-.5).abs(); d=d.sort_values(['game_id','distance','floor_strike','ticker']).drop_duplicates('game_id').copy(); counts['selected_games']=len(d)
d['date_pt']=pd.to_datetime(d.scheduled_start_utc,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d'); d['y']=(d.result=='yes').astype(int)
d['width']=d.yes_ask-d.yes_bid; d['width_bin']=np.select([d.width<=.01+1e-8,d.width<=.03+1e-8],['<=1c','>1-3c'],default='>3c')
cols=['game_id','event_ticker','ticker','scheduled_start_utc','candle_end_utc','date_pt','floor_strike','yes_bid','yes_ask','mid','width','width_bin','last','y']
d=d[cols]; d.to_csv(out/'cohort.csv',index=False)

def stats(f,a,b):
    n=len(f)
    if not n: return {'n':0,'games':0,'dates':0}
    p=f[a].to_numpy(float); q=f[b].to_numpy(float); y=f.y.to_numpy(float)
    def ll(z):
        z=np.clip(z,.001,.999); return -y*np.log(z)-(1-y)*np.log1p(-z)
    bb=(p-y)**2-(q-y)**2; lla=ll(p); llb=ll(q); ld=lla-llb
    res={'n':n,'games':int(f.game_id.nunique()),'dates':int(f.date_pt.nunique()),'hits':int(y.sum()),'mean_a':float(p.mean()),'mean_b':float(q.mean()),'brier_a':float(np.mean((p-y)**2)),'brier_b':float(np.mean((q-y)**2)),'brier_diff':float(bb.mean()),'ll_a':float(lla.mean()),'ll_b':float(llb.mean()),'ll_diff':float(ld.mean())}
    if res['dates']>=10:
        t=pd.DataFrame({'date':f.date_pt.to_numpy(),'b':bb,'l':ld}).groupby('date').agg(b=('b','sum'),l=('l','sum'),n=('b','size'))
        rng=np.random.default_rng(168); ix=rng.integers(0,len(t),size=(10000,len(t))); ns=t.n.to_numpy()[ix].sum(axis=1)
        res['brier_diff_ci95']=np.quantile(t.b.to_numpy()[ix].sum(axis=1)/ns,[.025,.975]).tolist(); res['ll_diff_ci95']=np.quantile(t.l.to_numpy()[ix].sum(axis=1)/ns,[.025,.975]).tolist()
    return res
last=d[np.isfinite(d['last'])&(d['last']>0)&(d['last']<1)]
result={'source_sha256':{str(f.relative_to(root)):sha(f) for f in files},'counts':counts,'mid_minus_ask':{'all':stats(d,'mid','yes_ask'),**{k:stats(d[d.width_bin==k],'mid','yes_ask') for k in ['<=1c','>1-3c','>3c']}},'last_minus_mid_same_rows':stats(last,'last','mid'),'exposed_n':len(d),'heldout_oos_n':0,'new_timed_live_ask_n':0,'promotion_n':0}
(out/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n'); print(json.dumps(result,indent=2))
