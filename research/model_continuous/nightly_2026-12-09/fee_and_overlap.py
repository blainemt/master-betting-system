import json
from pathlib import Path
import numpy as np,pandas as pd
R=Path('/workspace/master-betting');O=Path(__file__).resolve().parent
x=pd.read_csv(O/'fatigue_quotes.csv.gz');latest={}
for l in (R/'data/real_kalshi_combos.jsonl').open():
 try:
  a=json.loads(l)
  if a.get('row_type')=='leg_grades':latest[a['ticker']]=a
 except:pass
placed=set()
for a in latest.values():
 for leg in a.get('legs',[]):
  t=leg.get('market_ticker','');s=leg.get('side')
  if '-26DEC08' in t:placed.add((t,s))
x['dec08_ticket_overlap']=[(a,b) in placed for a,b in zip(x.ticker,x.side)];d=x[(x.baseline>=.8)&(x.ask>=.825)&(x.treatment<.8)].copy();d['ret']=d.y-d.ask-.07*d.ask*(1-d.ask)
def ci(d,k):
 z=d.groupby(k).ret.agg(['sum','count']).to_numpy();rng=np.random.default_rng(20261209);idx=rng.integers(0,len(z),(10000,len(z)));v=z[idx].sum(1);return np.quantile(v[:,0]/v[:,1],[.025,.975]).tolist()
o={'fatigue_quote_rows':len(x),'overlap_dec08_placed_ticker_sides':int(x.dec08_ticket_overlap.sum()),'overlap_distinct_games':int(x[x.dec08_ticket_overlap].game.nunique()),'drop_n':len(d),'drop_dates':int(d.date.nunique()),'drop_game_ci':ci(d,'game'),'drop_date_ci':ci(d,'date'),'note':'Overlap uses latest leg-grade rows; this does not establish total historical look capacity. No claims of actual fills.'}
(O/'fee_overlap.json').write_text(json.dumps(o,indent=2)+'\n');print(json.dumps(o,indent=2))
