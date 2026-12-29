#!/usr/bin/env python3
import datetime as dt, hashlib, json, subprocess
from pathlib import Path
root=Path('research/model_continuous')
p=root/'holdout_2026-11-29/PREREG.md'
commit=subprocess.check_output(['git','log','--diff-filter=A','--format=%H','--',str(p)],text=True).strip()
assert commit=='e1e8852cba5257e32c036da88571e8c3ec0cd414'
stamp=subprocess.check_output(['git','show','-s','--format=%cI',commit],text=True).strip()
assert stamp=='2026-11-29T00:25:44-08:00'
assert subprocess.check_output(['git','show',f'{commit}:{p}'])==p.read_bytes()
expected={'engine/alt_ladder.py':'d0c8827e994a917d054edc95b22b01c04899dd8d03001810bb6dc25729f50d45','data/engine/alt_ladder_v1.json':'174ea2ac5896ce4108e268c4dad51b0d2437109649fae94ce72f5f2ee346c0c5'}
hashes={k:hashlib.sha256(Path(k).read_bytes()).hexdigest() for k in expected}
assert hashes==expected
base=Path('data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29/forecasts_frozen')
seal=json.loads((base/'SEAL.json').read_text())
names=['nfl_2026-11-29_v4.json','games_2026-11-29.json','nba_2026-11-29.json','nhl_2026-11-29.json']
forecast={}
for name in names:
 entry=next(x for x in seal['files'] if Path(x['dst']).name==name)
 forecast[name]=hashlib.sha256((base/name).read_bytes()).hexdigest()
 assert forecast[name]==entry['sha256']
result={'checked_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'first_add_commit':commit,'committer_time':stamp,'prereg_matches_first_commit':True,'frozen_rule_hashes':hashes,'forecast_hashes_match_seal':forecast}
(root/'round_121/freeze_verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
