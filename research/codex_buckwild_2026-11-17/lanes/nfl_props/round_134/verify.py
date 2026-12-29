#!/usr/bin/env python3
"""Independent arithmetic and overlap audit; consumes only historical scored files."""
import json, math
from pathlib import Path
import pandas as pd
p=Path(__file__).resolve().parent
x=pd.read_csv(p/'scored.csv.gz'); old=pd.read_csv(p.parent/'round_133/scored.csv.gz'); ref=json.loads((p/'results.json').read_text())
v=x[x.season.isin([2024,2025])]; n=len(v)
def ll(name):
 return sum(-int(r.hit)*math.log(getattr(r,name))-(1-int(r.hit))*math.log1p(-getattr(r,name)) for r in v.itertuples())/n
gain=ll('filtered')-ll('full')
assert abs(gain-ref['results']['validation']['gain'])<1e-12
assert all(x.loc[x.r_missing==1,'hit']==0)
assert not x.duplicated(['season','game','team']).any()
merged=x.merge(old[old.season.isin([2023,2024,2025])],on=['season','game','team'],suffixes=('_new','_old'),validate='one_to_one')
features=['home','week','qb_attempts','passprod','rec_targets','rec_yards','share','rec_floor_rate','A','B','hit']
assert len(merged)==len(old[old.season.isin([2023,2024,2025])])==int(x.both.sum())
assert int(merged.both.sum())==len(merged)
maximum=max(float((merged[f+'_new']-merged[f+'_old']).abs().max()) for f in features)
assert maximum<1e-10
predmax=float((merged.filtered-merged.baseline).abs().max())
assert predmax<1e-9
out={'pooled_gain_independent_arithmetic':gain,'matched_previous_present_rows':len(merged),'max_feature_or_label_difference':maximum,'max_filtered_forecast_difference':predmax,'all_missing_receivers_scored_zero':True,'unique_team_games':True,'scope':'Does not independently reconstruct raw-source eligibility, verify vintage, active status or settlement; bootstrap and fitting uncertainty not checked.'}
(p/'verification.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2))
