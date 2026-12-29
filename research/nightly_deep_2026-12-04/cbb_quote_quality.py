#!/usr/bin/env python3
"""Audit bid/ask quality in the single-day CBB refit input; no new outcomes."""
import gzip,json,collections,datetime
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;rows=json.load(gzip.open(O/'cbb_prereg_receipts.json.gz','rt'))['graded']['2026-12-01'];want={(r['ticker'],r['observed_at']) for r in rows};found={}
for line in (R/'research/cbb_track_2026-11-30/shadow/quotes.jsonl').open():
 try:
  r=json.loads(line);key=(r.get('ticker'),r.get('observed_at'))
  if key in want and r.get('side')=='yes':found[key]=r
 except ValueError:pass
out={}
for fam in ('spread','total','winner'):
 xs=[r for r in rows if r['family']==fam];valid=[found[(r['ticker'],r['observed_at'])] for r in xs if (r['ticker'],r['observed_at']) in found];ages=[]
 for x in valid:
  p=lambda z:datetime.datetime.fromisoformat(z.replace('Z','+00:00'));ages.append((p(x['start_utc'])-p(x['observed_at'])).total_seconds()/3600)
 out[fam]={'n':len(xs),'matched_raw_quote':len(valid),'zero_or_missing_yes_bid':sum(r.get('yes_bid') is None or r.get('yes_bid')<=0 for r in valid),'zero_or_missing_volume':sum(r.get('volume') is None or r.get('volume')<=0 for r in valid),'zero_or_missing_open_interest':sum(r.get('open_interest') is None or r.get('open_interest')<=0 for r in valid),'ask_ge_90_model_below_80':sum(x['ask']>=.9 and x['model']<.8 for x in xs),'hours_to_tip_median':float(np.median(ages)) if ages else None,'hours_to_tip_range':[min(ages),max(ages)] if ages else None}
(O/'cbb_quote_quality.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
