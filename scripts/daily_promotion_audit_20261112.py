"""Record the current registry outcome against the per-run incumbent without a broad re-read."""
import json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'data/iteration'
def main():
    before=json.loads((ROOT/'research/daily_grading_2026-11-12/registry_before_2026-11-12.json').read_text())
    after=json.loads((OUT/'registry.json').read_text())
    old=before.get('current');new=after.get('current')
    latest=json.loads((OUT/'latest.json').read_text())
    doc={'at':datetime.now(timezone.utc).isoformat(),'previous':old,'current':new,'rollback':False,
         'iteration_status':latest.get('status'),'base_model_promoted':old!=new,
         'real_line_gate_source':'models/iterate.py walk-forward selection using captured pregame outcomes/prices; this audit did not reload full row payloads.'}
    if old==new:
        doc['reason']='No model version pointer change; incumbent retained.'
    else:
        doc['reason']='Registry pointer changed inside models/iterate.py; verify its saved latest status and candidate gate before treating the change as promotion.'
        doc['latest_evaluation']={k:latest.get(k) for k in ('status','evaluation','n','eval_n')}
    (OUT/'promotion_audit_2026-11-12.json').write_text(json.dumps(doc,indent=2)+'\n')
    print(json.dumps(doc,indent=2))
if __name__=='__main__':main()
