#!/usr/bin/env python3
"""Field inventory only; no settlement or live database access."""
import hashlib, json
from pathlib import Path
root=Path(__file__).resolve().parents[3]
here=Path(__file__).resolve().parent
files={
    'nba':'research/live_snipe/nov1/day2/cands_nba.json',
    'mnf':'research/live_snipe/nov23_mnf_p5/candidates.json',
    'lotto':'research/live_snipe/nov23_lotto/candidates.json',
}
need=['period','clock','game_clock','current_stat','cur_stat','observed_at','snapshot_at','quote_at','model_at','pregame_pmf','pmf','quantiles','yes_ask','no_ask','price','start_utc']
result={'files':{}}
tickers={}
for name,path in files.items():
    p=root/path; raw=p.read_bytes(); obj=json.loads(raw); rows=obj if isinstance(obj,list) else obj['all']; assert all(isinstance(r,dict) for r in rows)
    tickers[name]={r['ticker'] for r in rows}
    info={'path':path,'sha256':hashlib.sha256(raw).hexdigest(),'rows':len(rows),'distinct_tickers':len(tickers[name]),'field_non_null_counts':{key:sum(r.get(key) is not None for r in rows) for key in need},'all_row_keys':sorted({key for row in rows for key in row})}
    if isinstance(obj,dict):
        info['band_rows']=len(obj['band']); info['band_tickers_subset_of_all']=set(r['ticker'] for r in obj['band']) <= tickers[name]
    result['files'][name]=info
result['mnf_lotto_shared_tickers']=len(tickers['mnf'] & tickers['lotto'])
result['total_all_row_occurrences']=sum(v['rows'] for v in result['files'].values())
result['distinct_tickers_across_all_files']=len(set.union(*tickers.values()))
(here/'inventory.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result,indent=2,sort_keys=True))
