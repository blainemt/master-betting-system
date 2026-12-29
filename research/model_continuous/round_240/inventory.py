#!/usr/bin/env python3
"""Bounded field inventory; does not grade outcomes or infer quote timing."""
from pathlib import Path
from collections import Counter
import hashlib,json,re
root=Path(__file__).resolve().parents[3]; out=Path(__file__).with_name('inventory.json')
files=['research/live_snipe/oct30/k250/cands_live.json','research/live_snipe/oct30/big500/legs_live.json','research/live_snipe/oct30/big200/legs_live.json','research/live_snipe/nov10_more/chosen_B100live.json','research/live_snipe/nov21_t9/live_markets.json']
results=[]
for path in files:
    p=root/path; data=json.loads(p.read_bytes())
    if isinstance(data,list): rows=data
    elif 'legs' in data and isinstance(data['legs'],list): rows=data['legs']
    else: rows=list(data.values())
    assert all(isinstance(r,dict) for r in rows)
    fields=sorted({k for r in rows for k in r})
    tickers=[r['ticker'] for r in rows if isinstance(r.get('ticker'),str)]
    info=[r.get('info','') for r in rows]
    has_clock=sum(bool(re.search(r'\bQ\d+\s+(?:\d+:\d{2}|\d+\.\d+)\b',s)) for s in info if isinstance(s,str))
    has_stat=sum(bool(re.search(r'\b(?:points|rebounds|assists|threes)\s+\d+\s+in\s+\d+m',s)) for s in info if isinstance(s,str))
    results.append({'path':path,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'rows':len(rows),'unique_tickers':len(set(tickers)),'fields':fields,'info_with_period_clock':has_clock,'info_with_current_stat':has_stat,'sides':dict(sorted(Counter(str(r.get('side',r.get('selection','unknown'))) for r in rows).items())), 'named_observation_time_fields':[x for x in fields if x in ('captured_at','observed_at','snapshot_time','observation_time')], 'named_pregame_distribution_fields':[x for x in fields if x in ('pmf','pregame_pmf','distribution','pregame_distribution')], 'timing_note':'No independent snapshot timestamp or saved pregame distribution in inspected top-level row fields; exchange updated_time and scheduled start do not establish snapshot or ask custody.'})
out.write_text(json.dumps({'sources':results,'qualifying_scored_snapshots':0,'timed_live_ask_comparisons':0,'note':'Bounded field inventory; source companions and other sources not exhaustively searched.'},indent=2)+'\n')
print(json.dumps({'sources':[{k:r[k] for k in ('path','rows','unique_tickers','info_with_period_clock','info_with_current_stat','sides','named_observation_time_fields','named_pregame_distribution_fields')} for r in results]},indent=2))
