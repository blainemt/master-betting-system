#!/usr/bin/env python3
"""Select unambiguously matched binary markets whose opening precedes ESPN start."""
import json
from pathlib import Path
from collections import Counter
import pandas as pd
HERE=Path(__file__).resolve().parent

def main():
 es=pd.read_parquet(HERE/'event_map.parquet');es=es[es.status=='matched']; em={(r.tier,r.event_ticker):r for r in es.itertuples()}; rows=[];counts=Counter()
 for p in sorted(HERE.glob('markets_KX*.jsonl')):
  tier='historical' if '_historical.' in p.name else 'live'
  for line in p.open():
   x=json.loads(line);series=x['ticker'].split('-')[0];g=em.get((tier,x['event_ticker']));counts[(series,tier,'listed')]+=1
   if g is None:counts[(series,tier,'unmatched')]+=1;continue
   try:
    kickoff=pd.Timestamp(g.start_utc);open_at=pd.Timestamp(x['open_time'])
    if kickoff.tz is None or open_at.tz is None:raise ValueError('missing timezone')
    if open_at>=kickoff:counts[(series,tier,'opened_at_or_after_start')]+=1;continue
    if x.get('result') not in ('yes','no'):counts[(series,tier,'void_or_unsettled')]+=1;continue
    rows.append({'series':series,'tier':tier,'ticker':x['ticker'],'event_ticker':x['event_ticker'],'game_id':g.game_id,'start_utc':g.start_utc,'open_utc':x['open_time'],'result':x['result'],'floor_strike':x.get('floor_strike'),'cap_strike':x.get('cap_strike'),'strike_type':x.get('strike_type'),'yes_sub_title':x.get('yes_sub_title'),'rules_primary':x.get('rules_primary'),'home':g.home,'away':g.away})
    counts[(series,tier,'eligible_for_candle_retrieval')]+=1
   except (TypeError,ValueError,KeyError):counts[(series,tier,'missing_times')]+=1
 df=pd.DataFrame(rows).drop_duplicates('ticker');df.to_parquet(HERE/'eligible_markets.parquet',index=False)
 report=[{'series':a,'tier':b,'stage':c,'markets':n} for (a,b,c),n in sorted(counts.items())];(HERE/'market_filter_counts.json').write_text(json.dumps(report,indent=2)+'\n')
 print(pd.DataFrame(report).to_string(index=False))
if __name__=='__main__':main()
