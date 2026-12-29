#!/usr/bin/env python3
"""Independent streaming check of key inventory counts; no outcomes are read."""
import collections, datetime as dt, hashlib, json
from pathlib import Path
p=Path('data/live_snipe/scans_2026-10-21.jsonl'); expected=json.loads(Path('research/model_continuous/round_162/clock_inventory.json').read_text())
counts=collections.Counter(); games=set(); tickers=set(); keys=set(); fields=collections.Counter(); prior=collections.Counter()
with p.open() as f:
 for line in f:
  if not line.strip():continue
  counts['all']+=1; r=json.loads(line)
  if r.get('stat') not in {'pts','reb','ast','tpm'}:continue
  counts['props']+=1; games.add(r['game']); tickers.add(r['ticker']); keys.add((r['scan_ts'],r['ticker'])); prior[str(r.get('prior_src'))]+=1
  for k in expected['player_prop_fields_present']:
   if r.get(k) is not None: fields[k]+=1
  if abs(dt.datetime.fromisoformat(r['scan_pt']).timestamp()-float(r['scan_ts']))<1: counts['agree']+=1
assert counts['all']==expected['rows_all'] and counts['props']==expected['rows_player_props']
assert len(games)==len(expected['games']) and len(tickers)==expected['player_prop_unique_tickers'] and len(keys)==expected['player_prop_unique_scan_ticker']
assert all(fields[k]==v for k,v in expected['player_prop_fields_present'].items()) and dict(prior)==expected['prior_source_labels'] and counts['agree']==expected['scan_timestamp_strings_agree_with_epoch_within_1_second']
assert hashlib.sha256(p.read_bytes()).hexdigest()==expected['sha256']
out={'verified':True,'source_sha256':expected['sha256'],'rows_all':counts['all'],'player_prop_rows':counts['props'],'games':len(games),'unique_tickers':len(tickers),'unique_scan_ticker_pairs':len(keys),'additional_duplicate_scan_ticker_rows':counts['props']-len(keys),'quote_timestamp_rows':fields['quote_ts'],'model_timestamp_rows':fields['model_ts'],'scan_epoch_string_agree':counts['agree']}
Path('research/model_continuous/round_162/clock_inventory_verification.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2))
