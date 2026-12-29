import json, math
from pathlib import Path
import duckdb, numpy as np, pandas as pd

ROOT=Path('/workspace/master-betting')
G=str(ROOT/'research/model_continuous/quote_time_log/log/*.parquet')
RES=ROOT/'research/forward_tracker/results.jsonl'
OUT=ROOT/'research/freebuff_runs/_fbq711_work'
res={}
for line in open(RES):
    try: r=json.loads(line)
    except: continue
    t=r.get('ticker'); v=str(r.get('result','')).lower()
    if t and v in {'yes','no'}: res[str(t)]=v
rd=pd.DataFrame({'ticker':list(res.keys()),'y_yes':[1 if res[k]=='yes' else 0 for k in res]})
con=duckdb.connect(); con.register('res',rd)
q=f"""WITH q AS (
  SELECT q.ticker, q.side, q.sport, q.series, q.market_type, q.game_key, q.player, q.line,
         CAST(q.bid AS DOUBLE) bid, CAST(q.ask AS DOUBLE) ask, CAST(q.mid AS DOUBLE) mid,
         CAST(q.minutes_to_tip AS DOUBLE) mt, CAST(q.game_start_utc AS VARCHAR) gsu,
         CAST(q.game_start_utc AS TIMESTAMPTZ) gst, q.snapshot_ts_utc,
         CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE) sd,
         row_number() OVER (PARTITION BY q.ticker, q.side ORDER BY abs(CAST(q.minutes_to_tip AS DOUBLE)-60), q.snapshot_ts_utc DESC) rn
  FROM read_parquet('{G}', union_by_name=true) q
  WHERE q.pregame=true AND q.ask_valid=true AND q.minutes_to_tip BETWEEN 5 AND 240
    AND q.side IN ('yes','no') AND q.bid>0 AND q.bid<1 AND q.ask>0 AND q.ask<1 AND q.ask>=q.bid
    AND (CAST(q.ask AS DOUBLE)-CAST(q.bid AS DOUBLE)) <= 0.05
    AND q.game_start_utc IS NOT NULL AND q.game_key IS NOT NULL
    AND q.sport IN ('NBA','NCAAB','NHL')
    AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE) NOT IN (DATE '2026-11-28',DATE '2026-11-29')
) SELECT q.*, r.y_yes FROM q JOIN res r USING(ticker) WHERE q.rn=1"""
f3=con.execute(q).fetchdf(); con.close()
f3['date']=f3['sd'].astype(str).str[:10]
f3['game_key']=f3['game_key'].astype(str)
f3['hit']=(((f3.side=='yes')&(f3.y_yes==1))|((f3.side=='no')&(f3.y_yes==0))).astype(int)
f3['fair']=pd.to_numeric(f3['mid'],errors='coerce').clip(0.005,0.995)
f3['fee']=np.ceil(0.07*f3['ask']*(1-f3['ask'])*100-1e-12)/100
f3['cost']=f3['ask']+f3['fee']
f3['spread']=f3['ask']-f3['bid']
f3['start_ts']=pd.to_datetime(f3['gst'],utc=True).astype('int64')/1e9
print('F3',len(f3),'dates',f3.date.nunique(),'gids',f3.game_key.nunique())
print('ask unique decimals check', (np.abs(f3.ask*100-np.round(f3.ask*100))<1e-9).mean())
print(f3.groupby('date').agg(n=('hit','size'),games=('game_key','nunique'),hit=('hit','mean'),ask_med=('ask','median'),cost_min=('cost','min'),spread_max=('spread','max')).to_string())
print('cost quantiles', f3.cost.quantile([0,.1,.5,.9,1]).round(4).to_dict())
for dp in [0,2,4,6,8]:
    p=np.clip(f3.fair+dp/100,1e-4,1-1e-4)
    k=np.maximum(0,(p-f3.cost)/(1-f3.cost))
    print('dp',dp,'posedge legs',int((p>f3.cost).sum()),'kelly pos',int((k>0).sum()),'median k pos',float(k[k>0].median()) if (k>0).any() else None,'mean k',float(k.mean()))
# per date game start spread
gs=f3.groupby('date').start_ts.agg(['min','max','nunique'])
gs['span_h']=(gs['max']-gs['min'])/3600
print('start span hours', gs.span_h.round(1).to_dict())
f3.to_parquet(OUT/'f3_panel.parquet')
print('saved')

# historical
h=pd.read_parquet(ROOT/'research/freebuff_runs/fs_parlay_legs.parquet',
                  columns=['sport','season','date','gid','ask','fair','hit','price_source','market','side','f_p_model','f_p_market'])
h=h[h.price_source=='consensus_main'].copy()
h['spread']=h.ask-h.fair
h=h[(h.spread>=0)&(h.spread<=0.05)&(h.hit.isin([0,1]))&(h.sport=='NBA')].copy()
h['fair']=h.fair.clip(0.005,0.995); h['ask']=h.ask.clip(0.005,0.995)
h['fee']=np.ceil(0.07*h.ask*(1-h.ask)*100-1e-12)/100
h['cost']=h.ask+h.fee
print('HIST',len(h),'seasons',h.season.value_counts().to_dict(),'dates',h.date.nunique(),'cost q',h.cost.quantile([0,.1,.5,.9,1]).round(4).to_dict())
for dp in [0,2,4,6,8]:
    p=np.clip(h.fair+dp/100,1e-4,1-1e-4)
    k=np.maximum(0,(p-h.cost)/(1-h.cost))
    print('H dp',dp,'posedge',int((p>h.cost).sum()),'median k pos',float(k[k>0].median()) if (k>0).any() else None)
h.to_parquet(OUT/'hist_panel.parquet')
