import duckdb, pandas as pd, numpy as np, re, time
from pathlib import Path
T0=time.time()
ROOT=Path('/workspace/master-betting'); HERE=ROOT/'research/freebuff_runs'; WORK=HERE/'fbq787_work'
def log(m): print(f'[{time.time()-T0:6.1f}s] {m}', flush=True)
def logit(p):
    p=np.clip(np.asarray(p,float),1e-6,1-1e-6); return np.log(p/(1-p))
def amap(d):
    return d
SERIES_FAM={'KXNBAPTS':'NBA_points','KXNBAREB':'NBA_rebounds','KXNBAAST':'NBA_assists','KXNBA3PT':'NBA_threes',
 'KXNBASPREAD':'NBA_spread','KXNBATOTAL':'NBA_total','KXNFLSPREAD':'NFL_spread','KXNFLTOTAL':'NFL_total',
 'KXNHLPTS':'NHL_points','KXNHLSPREAD':'NHL_spread','KXNHLTOTAL':'NHL_total',
 'KXNCAAMBSPREAD':'NCAAB_spread','KXNCAAMBTOTAL':'NCAAB_total'}
SPORTS={'KXNBAPTS':'NBA','KXNBAREB':'NBA','KXNBAAST':'NBA','KXNBA3PT':'NBA','KXNBASPREAD':'NBA','KXNBATOTAL':'NBA',
 'KXNFLSPREAD':'NFL','KXNFLTOTAL':'NFL','KXNHLPTS':'NHL','KXNHLSPREAD':'NHL','KXNHLTOTAL':'NHL',
 'KXNCAAMBSPREAD':'NCAAB','KXNCAAMBTOTAL':'NCAAB'}
db=duckdb.connect()
q="""
WITH res AS (
  SELECT ticker, any_value(result) AS result FROM read_json_auto('/workspace/master-betting/research/forward_tracker/results.jsonl')
  WHERE result IN ('yes','no') GROUP BY ticker
), q AS (
  SELECT series, ticker, event_ticker, game_key, line, yes_sub_title, side,
    model_p, yes_bid, yes_ask, bid, ask, ask_valid, mid, minutes_to_tip, pregame, game_date_pt,
    snapshot_ts_utc, snapshot_id,
    (yes_bid+yes_ask)/2.0 AS mid_calc, (yes_ask-yes_bid) AS spr
  FROM read_parquet('/workspace/master-betting/research/model_continuous/quote_time_log/log/*.parquet')
  WHERE pregame AND side='yes' AND minutes_to_tip>0 AND ask_valid
    AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL
    AND yes_bid>0 AND yes_ask>yes_bid AND (yes_ask-yes_bid)<=0.05
    AND (yes_bid+yes_ask)/2.0 BETWEEN 0.005 AND 0.995
    AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNBASPREAD','KXNBATOTAL',
                   'KXNFLSPREAD','KXNFLTOTAL','KXNHLPTS','KXNHLSPREAD','KXNHLTOTAL',
                   'KXNCAAMBSPREAD','KXNCAAMBTOTAL')
)
SELECT q.*, res.result AS outcome, ROW_NUMBER() OVER (PARTITION BY q.ticker ORDER BY q.snapshot_ts_utc DESC, q.snapshot_id DESC) AS rn
FROM q JOIN res USING(ticker)
"""
D=db.execute(q).fetchdf()
log(f'joined valid quote rows {len(D)}')
Q=D[D.rn==1].copy()
log(f'unique settled valid tickers {len(Q)}; by series:')
print(Q.groupby('series').agg(rows=('ticker','size'),dates=('game_date_pt','nunique'),dmin=('game_date_pt','min'),dmax=('game_date_pt','max'),model=('model_p','count')).to_string(),flush=True)
Q['sport_name']=Q['series'].map(SPORTS)
Q['family']=Q['series'].map(SERIES_FAM)
Q['y']=(Q['outcome']=='yes').astype(int)
Q['q_mkt']=Q['mid_calc'].astype(float)
Q['ask_real']=Q['yes_ask'].astype(float)
Q['bid_real']=Q['yes_bid'].astype(float)
Q['served_p']=Q['model_p'].astype(float)
Q['served_u']=np.where(np.isfinite(Q['served_p']),logit(Q['served_p']),np.nan)
Q['u_mkt']=logit(Q['q_mkt'])
# ladder key
team=Q['yes_sub_title'].astype(str).str.extract(r'^(.+?)\s+wins by over',expand=False)
is_spread=Q['series'].str.endswith('SPREAD')
base_key=Q['ticker'].astype(str).str.rsplit('-',n=1).str[0]
Q['ladder_id']=np.where(is_spread, Q['series']+'|'+Q['event_ticker'].astype(str)+'|'+team.fillna('NA'), base_key)
# ensure spreads with team in different ticker format fallback
Q.loc[is_spread & team.isna(),'ladder_id']=Q.loc[is_spread & team.isna(),'series']+'|'+Q.loc[is_spread & team.isna(),'event_ticker'].astype(str)+'|NA'
Q['line']=Q['line'].astype(float)
Q=Q.sort_values(['ladder_id','line']).reset_index(drop=True)
# ladder geometry
grp=Q.groupby('ladder_id')
Q['n_rungs']=grp['line'].transform('nunique')
Q['_c50']=(Q['q_mkt']-0.5).abs()
main=Q.sort_values(['ladder_id','_c50','line']).groupby('ladder_id').first()[['line','q_mkt']].rename(columns={'line':'main_line','q_mkt':'main_q'})
Q=Q.merge(main,on='ladder_id',how='left')
Q['is_alt']=(Q['line']-Q['main_line']).abs()>1e-9
Q['alt_signed']=Q['line']-Q['main_line']
lr=grp['line'].agg(['min','max']).rename(columns={'min':'line_min','max':'line_max'})
Q=Q.merge(lr,on='ladder_id',how='left')
Q['ladder_range']=Q['line_max']-Q['line_min']
Q['line_frac']=np.where(Q['ladder_range']>1e-9,(Q['line']-Q['line_min'])/Q['ladder_range'],0.5)
Q['alt_frac']=np.where(Q['ladder_range']>1e-9,Q['alt_signed']/Q['ladder_range'],0.0)
Q['range_rel']=Q['ladder_range']/np.maximum(Q.groupby('ladder_id')['line'].transform(lambda s:s.abs().median()),1.0)
Q['main_u']=logit(Q['main_q'])
Q['u_delta']=Q['u_mkt']-Q['main_u']
curv=np.zeros(len(Q),float); usable=np.zeros(len(Q),bool)
for lid, idx in Q.groupby('ladder_id').groups.items():
    idx=np.asarray(list(idx))
    if len(idx)<3: continue
    x=Q.loc[idx,'line'].to_numpy(float); u=Q.loc[idx,'u_mkt'].to_numpy(float)
    if np.std(x)<1e-9: continue
    for j in range(len(idx)):
        mask=np.ones(len(idx),bool); mask[j]=False
        xm=x[mask]; um=u[mask]
        if np.std(xm)<1e-9: continue
        b=np.cov(xm,um,bias=True)[0,1]/np.var(xm); a=um.mean()-b*xm.mean()
        curv[idx[j]]=u[j]-(a+b*x[j]); usable[idx[j]]=True
Q['ladder_curvature']=curv; Q['curv_usable']=usable
log('Q ladder distribution:')
print(Q.groupby(['family','n_rungs']).size().unstack(fill_value=0).to_string(),flush=True)
log('coverage all dominated:')
print(Q.groupby('sport_name').agg(tickers=('ticker','nunique'),dates=('game_date_pt','nunique'),legs=('ticker','size'),ladders=('ladder_id','nunique')).to_string(),flush=True)
log('coverage multi-rung (n_rungs>=2):')
Qm=Q[Q.n_rungs>=2]
print(Qm.groupby('sport_name').agg(tickers=('ticker','nunique'),dates=('game_date_pt','nunique'),legs=('ticker','size'),ladders=('ladder_id','nunique')).to_string(),flush=True)
print(Qm.groupby('family').agg(tickers=('ticker','nunique'),dates=('game_date_pt','nunique'),legs=('ticker','size'),ladders=('ladder_id','nunique'),model=('model_p','count')).to_string(),flush=True)
Q.to_parquet(WORK/'f3_panel.parquet',index=False)
log(f'saved f3_panel {Q.shape} {Q.memory_usage(deep=True).sum()/1e6:.1f} MB')
