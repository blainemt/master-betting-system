#!/usr/bin/env python3
import csv,json,math
from collections import defaultdict
from pathlib import Path
import pandas as pd
root=Path('/workspace/master-betting');here=root/'research/model_continuous/round_167'
rows=list(csv.DictReader((here/'cohort.csv').open()));report=json.loads((here/'results.json').read_text()); source=pd.read_parquet(root/'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet',columns=['ticker','horizon','candle_end_utc','floor_strike','yes_bid','yes_ask','result','game_id','event_ticker','scheduled_start_utc']);source=source[source.horizon.eq('last')].set_index('ticker'); games=set();dates=set(); hits=0; ds=[];ls=[];pps=[];qs=[];screen=0
for row in rows:
 assert row['game_id'] not in games;games.add(row['game_id']); dates.add(row['date_pt'])
 a,b,c=(source.loc[row[k]] for k in ('lo_ticker','ticker','hi_ticker'))
 assert all(isinstance(x,pd.Series) for x in (a,b,c))
 assert a.event_ticker==b.event_ticker==c.event_ticker==row['event_ticker']
 assert str(a.game_id)==str(b.game_id)==str(c.game_id)==row['game_id']
 assert a.candle_end_utc==b.candle_end_utc==c.candle_end_utc==row['candle_end']
 L,K,H=map(float,(a.floor_strike,b.floor_strike,c.floor_strike));assert 0<K-L<=15 and 0<H-K<=15
 assert pd.Timestamp(b.candle_end_utc)<pd.Timestamp(b.scheduled_start_utc)
 p=((H-K)*(a.yes_bid+a.yes_ask)/2+(K-L)*(c.yes_bid+c.yes_ask)/2)/(H-L); q=float(b.yes_ask);y=int(b.result=='yes')
 assert abs(p-float(row['p']))<1e-12 and q==float(row['ask']) and y==int(row['y'])
 assert pd.Timestamp(b.scheduled_start_utc).tz_convert('America/Los_Angeles').date().isoformat()==row['date_pt']
 hits+=y;pps.append(p);qs.append(q);ds.append((p-y)**2-(q-y)**2);p=min(.999,max(.001,p));q=min(.999,max(.001,q));ls.append(-y*math.log(p)-(1-y)*math.log1p(-p)+y*math.log(q)+(1-y)*math.log1p(-q));screen+=float(row['p'])-float(row['ask'])>=.05
assert len(rows)==report['all']['n']==len(games);assert len(dates)==report['all']['dates'];assert hits==report['all']['hits'];assert screen==report['screen']['n']
for key,value in [('brier_diff',sum(ds)/len(ds)),('ll_diff',sum(ls)/len(ls)),('mean_p',sum(pps)/len(pps)),('mean_ask',sum(qs)/len(qs))]:assert abs(value-report['all'][key])<1e-12
print(json.dumps({'independent_rows':len(rows),'games':len(games),'dates':len(dates),'hits':hits,'screen':screen,'brier_diff':sum(ds)/len(ds),'ll_diff':sum(ls)/len(ls),'checks':'passed'},indent=2))
