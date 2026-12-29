#!/usr/bin/env python3
"""Demonstrate legacy loader behavior using one invented row and no source data."""
from pathlib import Path
import csv, importlib.util, json
here=Path(__file__).parent
legacy=here.parent/'round_2'/'discovery_search.py'
spec=importlib.util.spec_from_file_location('legacy_discovery',legacy)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
row={'game':'SYN-GAME','ticker':'SYN-TICKER','side':'yes','prop_type':'points','ask':0.5,'book_p':0.55,'move':0.02,'dispersion':0.01,'kalshi_age':10,'book_age':10,'outcome':1,'decision_utc':'2025-02-01T17:00:00Z','game_start_utc':'2025-02-01T19:00:00Z','kalshi_observed_utc':'2025-02-01T16:50:00Z','book_observed_utc':'2025-02-01T16:50:00Z','book_ingested_utc':'2025-02-01T16:40:00Z','book_count':2,'identity_verified':1,'rules_verified':1}
p=here/'synthetic_legacy_probe.csv'
with p.open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=row.keys());w.writeheader();w.writerow(row)
accepted=len(module.load_discovery(p))
result={'synthetic_rows':1,'legacy_accepted':accepted,'omitted_fields':['ask_size','kalshi_ingested_utc'],'book_ingestion_precedes_observation':True,'meaning':'Current legacy loader behavior on invented data only, not proof of an actual invalid cohort.'}
(here/'legacy_probe.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
