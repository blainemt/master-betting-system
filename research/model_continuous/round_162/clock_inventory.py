#!/usr/bin/env python3
"""Inspect archived scan metadata only. Do not read final boxes or settlements."""
import collections, datetime as dt, hashlib, json, math
from pathlib import Path
p=Path('data/live_snipe/scans_2026-10-21.jsonl')
raw=p.read_bytes(); rows=[json.loads(line) for line in raw.splitlines() if line.strip()]
props=[r for r in rows if r.get('stat') in ('pts','reb','ast','tpm')]
def has(r,k): return r.get(k) is not None
counts={k:sum(has(r,k) for r in props) for k in ['scan_ts','scan_pt','ask','period','clock','cur','rate_prior','typical_min','prior_src','on_floor','quote_ts','model_ts']}
validtime=0
for r in props:
 try:
  ts=float(r['scan_ts']); string=dt.datetime.fromisoformat(r['scan_pt']).timestamp()
  validtime+=int(math.isfinite(ts) and abs(ts-string)<1)
 except (KeyError,ValueError,TypeError,OverflowError): pass
out={'source':str(p),'sha256':hashlib.sha256(raw).hexdigest(),'rows_all':len(rows),'rows_player_props':len(props),'games':dict(collections.Counter(r['game'] for r in props)),'market_rows':dict(collections.Counter(r['stat'] for r in props)),'player_prop_unique_tickers':len({r['ticker'] for r in props}),'player_prop_unique_scan_ticker':len({(r['scan_ts'],r['ticker']) for r in props}),'player_prop_fields_present':counts,'scan_timestamp_strings_agree_with_epoch_within_1_second':validtime,'prior_source_labels':dict(collections.Counter(str(r.get('prior_src')) for r in props)),'pregame_pmf_or_pregame_forecast_field_present':sum(any(has(r,k) for k in ('pre','pre_p','p_pre','model_p_pre','pregame_pmf')) for r in props),'quote_timestamp_and_scan_timestamp_both_present':sum(has(r,'quote_ts') and has(r,'scan_ts') for r in props),'note':'Metadata inventory only. No settlement, game end, exact quote receipt time, point-in-time provenance of prior rates, or frozen pregame PMF was authenticated. A scan timestamp and an ask in one row do not prove synchronized capture.'}
Path('research/model_continuous/round_162/clock_inventory.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
