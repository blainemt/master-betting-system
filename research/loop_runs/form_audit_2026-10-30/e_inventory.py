"""Read-only evidence inventory. Do not count overlapping studies as new rows."""
from e_audit import *
import hashlib
from c_audit import inventory
out=inventory();out['sources']={}
paths=['research/accuracy_audit/results.json','research/accuracy_audit/results_a2.json','models/accuracy/audit.py','models/accuracy/served_a2.py','models/pick_tracking.py','research/postmortems/final_2026-10-29_work/board_graded.jsonl','research/loop_runs/form_audit_2026-10-30/A_extensions.json','research/loop_runs/form_audit_2026-10-30/C_SOURCE_AUDIT.json']
paths += [str(p.relative_to(ROOT)) for p in (ROOT/'data/iteration').glob('*nhl*.json')]
for name in paths:
 b=(ROOT/name).read_bytes();r=dict(sha256=hashlib.sha256(b).hexdigest(),bytes=len(b))
 if name.endswith('.json'):
  d=json.loads(b);r['keys']=list(d)
  if 'coverage' in d:r['coverage']=d['coverage']
  if 'frozen' in d:r['timing']=d['frozen'].get('timing')
  if 'promotion' in d:r['promotion']=d['promotion']
 out['sources'][name]=r
out['notes']=['Database sources all file:...?mode=ro; no schema or grade writes.', 'Accuracy audit legacy 599 frozen rows were all after event start; not added to pregame OOS.', 'pick_tracking and pick_settlement do not supply independent outcomes beyond pick_log.', 'projection_v4 points/SOG C1 distributions are distinct from the served v3 distribution; contract identities are censused for missing exposures, not pooled as live probabilities.', 'Iteration factor/edge evaluations overlap raw boxes and use distinct model/surrogate baselines; no manufactured exact-contract incumbent probabilities.', 'Final postmortem board is included and deduplicated against database captures; no original real-bet file or active slip directory opened.', 'Historical gate CV is descriptive; holdout2025 uses retained earlier-fitted model family and stays separate from October current-family evidence.']
dump('E_SOURCE_INVENTORY.json',out)
print('inventory complete',len(out['sources']))
