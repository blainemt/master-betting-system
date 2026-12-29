import hashlib,json,re
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import expit,logit
R=Path('/workspace/master-betting'); O=R/'research/model_continuous/round_169'; B=R/'research/college_pregame_2026-11-28'
files=[B/'kalshi_pregame_prices.parquet',B/'eligible_markets.parquet']
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''): h.update(b)
 return h.hexdigest()
d=pd.read_parquet(files[0]); counts={'source_rows':len(d)}
d=d[(d.series=='KXNCAAMBTOTAL')&d.horizon.isin(['last','t6'])].copy(); counts['horizon_rows']=len(d)
t=pd.to_datetime(d.scheduled_start_utc,utc=True,errors='coerce'); d=d[(t>=pd.Timestamp('2026-11-01',tz='UTC'))&(t<=pd.Timestamp('2026-11-28 19:00',tz='UTC'))].copy(); counts['in_window_rows']=len(d)
d=d[~d.duplicated(['ticker','horizon'],keep=False)].copy(); counts['unique_ticker_horizon_rows']=len(d)
a=d[d.horizon=='last'].copy(); b=d[d.horizon=='t6'][['ticker','game_id','event_ticker','floor_strike','scheduled_start_utc','candle_end_utc','yes_bid','yes_ask']].copy(); d=a.merge(b,on='ticker',how='inner',suffixes=('', '_early'),validate='one_to_one'); counts['paired_rows']=len(d)
m=pd.read_parquet(files[1],columns=['ticker','strike_type']).drop_duplicates(); assert not m.ticker.duplicated().any(); d=d.merge(m,on='ticker',how='left',validate='many_to_one')
num=pd.to_numeric(d.yes_sub_title.str.extract(r'^Over\s+([0-9]+(?:\.[0-9]+)?)\s+points$',flags=re.I,expand=False),errors='coerce'); strike=d.floor_strike
start=pd.to_datetime(d.scheduled_start_utc,utc=True,errors='coerce'); end=pd.to_datetime(d.candle_end_utc,utc=True,errors='coerce'); early=pd.to_datetime(d.candle_end_utc_early,utc=True,errors='coerce'); st2=pd.to_datetime(d.scheduled_start_utc_early,utc=True,errors='coerce')
valid=(d.strike_type.eq('greater') & num.notna() & np.isfinite(strike) & ((num-strike).abs()<1e-9) & ((strike%1-.5).abs()<1e-9) & d.result.isin(['yes','no']) & d.game_id.notna() & d.event_ticker.notna() & d.game_id.eq(d.game_id_early) & d.event_ticker.eq(d.event_ticker_early) & d.floor_strike.eq(d.floor_strike_early) & start.eq(st2) & (early<=start-pd.Timedelta(hours=6)) & (end>early) & (end<start))
for suf in ['', '_early']:
 bid=d['yes_bid'+suf]; ask=d['yes_ask'+suf]; valid &= np.isfinite(bid)&np.isfinite(ask)&(bid>0)&(bid<=ask)&(ask<1)
d=d[valid].copy(); counts['valid_paired_rows']=len(d)
events=d.groupby('game_id').event_ticker.nunique(); bad=set(events[events>1].index); counts['multiple_event_games_excluded']=len(bad); d=d[~d.game_id.isin(bad)].copy()
d['mid']=(d.yes_bid+d.yes_ask)/2; d['early_mid']=(d.yes_bid_early+d.yes_ask_early)/2; d['distance']=(d.mid-.5).abs(); d=d.sort_values(['game_id','distance','floor_strike','ticker']).drop_duplicates('game_id').copy(); counts['selected_games']=len(d)
d['date_pt']=pd.to_datetime(d.scheduled_start_utc,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d'); d['y']=(d.result=='yes').astype(int); d['movement']=d.mid-d.early_mid
train=d[d.date_pt<='2026-11-20'].copy(); test=d[d.date_pt>='2026-11-21'].copy(); counts['train_games']=len(train); counts['test_games']=len(test)
assert len(train)>0 and len(test)>0
x=train.movement.to_numpy(); z=logit(train.mid.to_numpy()); y=train.y.to_numpy()
def objective(beta):
 s=z+beta*x
 return np.mean(np.logaddexp(0,s)-y*s)
fit=minimize_scalar(objective,bounds=(-20,20),method='bounded',options={'xatol':1e-12}); assert fit.success
coef=float(fit.x); d['p']=expit(logit(d.mid.to_numpy())+coef*d.movement.to_numpy()); d['split']=np.where(d.date_pt<='2026-11-20','train','test'); d=d[['split','game_id','event_ticker','ticker','scheduled_start_utc','candle_end_utc_early','candle_end_utc','date_pt','floor_strike','yes_bid_early','yes_ask_early','early_mid','yes_bid','yes_ask','mid','movement','p','y']]; d.to_csv(O/'cohort.csv',index=False,float_format='%.17g')
def stats(f,other):
 p=f.p.to_numpy(); q=f[other].to_numpy(); y=f.y.to_numpy(); bp=(p-y)**2; bq=(q-y)**2
 def ll(z):
  z=np.clip(z,.001,.999);return -y*np.log(z)-(1-y)*np.log1p(-z)
 lp=ll(p);lq=ll(q); bb=bp-bq; ld=lp-lq
 res={'n':len(f),'dates':int(f.date_pt.nunique()),'hits':int(y.sum()),'mean_p':float(p.mean()),'mean_reference':float(q.mean()),'brier_p':float(bp.mean()),'brier_reference':float(bq.mean()),'brier_diff':float(bb.mean()),'ll_p':float(lp.mean()),'ll_reference':float(lq.mean()),'ll_diff':float(ld.mean())}
 if res['dates']>=10:
  agg=pd.DataFrame({'date':f.date_pt.to_numpy(),'b':bb,'l':ld}).groupby('date').agg(b=('b','sum'),l=('l','sum'),n=('b','size')); rng=np.random.default_rng(169); ix=rng.integers(0,len(agg),size=(10000,len(agg))); ns=agg.n.to_numpy()[ix].sum(axis=1); res['brier_ci95']=np.quantile(agg.b.to_numpy()[ix].sum(axis=1)/ns,[.025,.975]).tolist();res['ll_ci95']=np.quantile(agg.l.to_numpy()[ix].sum(axis=1)/ns,[.025,.975]).tolist()
 return res
f=d[d.split=='test']; result={'source_sha256':{str(p.relative_to(R)):sha(p) for p in files},'counts':counts,'fit':{'beta':coef,'at_bound':abs(coef)>19.999,'train_dates':int(train.date_pt.nunique()),'train_hits':int(train.y.sum()),'objective':float(fit.fun)},'test_vs_ask':stats(f,'yes_ask'),'test_vs_mid':stats(f,'mid'),'exposed_n':len(f),'heldout_oos_n':0,'new_timed_live_ask_n':0,'promotions':0}
(O/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n');print(json.dumps(result,indent=2))
