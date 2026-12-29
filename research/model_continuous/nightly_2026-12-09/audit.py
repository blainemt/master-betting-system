import json,hashlib,subprocess
from pathlib import Path
import pandas as pd
R=Path('/workspace/master-betting');O=Path(__file__).resolve().parent
j=lambda f:json.loads((O/f).read_text());checks={}
f=j('frozen_fatigue.json');checks['training_seasons_only_2024_2025_2026']=f['seasons']==[2024,2025,2026]
checks['training_hashes_match']=all(hashlib.sha256((R/p).read_bytes()).hexdigest()==h for p,h in f['sha256'].items())
x=pd.read_csv(O/'fatigue_quotes.csv.gz');checks['fatigue_cap_only_lowers']=bool((x.treatment<=x.baseline+1e-12).all());checks['quotes_all_at_least_30min_before_start']=bool((pd.to_datetime(x.ladder_completed,utc=True)<=pd.to_datetime(x.start,utc=True)-pd.Timedelta(minutes=30)).all());checks['fatigue_rows_have_binary_outcome']=bool(x.y.isin([0,1]).all());checks['fatigue_quote_counts_match']=all(len(x[x.fam==k])==v['n'] for k,v in j('fatigue_results.json')['quotes'].items())
for fn,rf in [('frozen_refits.json','reliability.json'),('frozen_refits_v1.json','reliability_v1.json')]:
 a=j(fn);b=j(rf);checks[fn+'_reliability_counts']=all(sum(t['n'] for t in b[k])==v['n'] for k,v in a['fits'].items());checks[fn+'_inputs_match']=all(hashlib.sha256((O/p).read_bytes()).hexdigest()==h for p,h in a['input_sha256'].items())
health=pd.read_csv(O/'health_tracker_rows_refreshed.csv.gz');checks['tracker_pregame']=bool((pd.to_datetime(health.logged_at,utc=True)<pd.to_datetime(health.tip,utc=True)).all());checks['tracker_max_date_dec08']=health.date.max()<='2026-12-08';checks['tracker_unique_ticker_side']=not health.duplicated(['ticker','side']).any()
checks['nhl_native_two_binary_final_sides']=len(j('nhl_forward_result.json')['selected'])==2
out={'checked_at':subprocess.check_output(['date','-Is'],text=True).strip(),'checks':checks,'all_pass':all(checks.values()),'limits':'Checks validate output invariants, not full venue, market semantics, source completeness, or counterfactual execution.'};(O/'audit.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2));assert out['all_pass']
