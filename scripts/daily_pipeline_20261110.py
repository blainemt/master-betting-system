"""Nov 10 catch-up grading (Nov 6-9 PT slates) — sequential, logged; no Codex, no orders."""
import json,os,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'research/daily_grading_2026-11-10'
STAGES=[
  ('extended_grading',['scripts/daily_extended_grading_20261110.py']),
  ('frozen_grade',['-m','daily_top50','--grade']),
  ('pending_kalshi',['scripts/daily_kalshi_pending_20261110.py']),
  ('forecast_closes',['scripts/daily_forecast_closes_20261110.py']),
  ('dabble_grade',['scripts/daily_dabble_20261110.py','--since','2026-10-21','--through','2026-11-09','--output-dir','data/iteration/dabble_2026-11-10','--snapshot-dir','research/dabble_tracking']),
  ('postmortem_1106',['scripts/daily_postmortem.py','--date','2026-11-06']),
  ('postmortem_1107',['scripts/daily_postmortem.py','--date','2026-11-07']),
  ('postmortem_1108',['scripts/daily_postmortem.py','--date','2026-11-08']),
  ('postmortem_1109',['scripts/daily_postmortem.py','--date','2026-11-09']),
  ('dabble_postmortem',['scripts/daily_dabble_postmortem_20261110.py']),
  ('fit_cal_blend',['scripts/fit_cal_blend.py']),
  ('cal_blend_gate',['scripts/cal_blend_gate_20261110.py']),
  ('reliability',['scripts/daily_model_reliability_20261110.py']),
  ('signal_refit',['scripts/daily_signal_refit_20261110.py']),
  ('clv',['scripts/clv_report.py']),
  ('labs_review',['scripts/daily_labs_review_20261110.py']),
  ('promotion_audit',['scripts/daily_promotion_audit_20261110.py']),
  ('audit',['scripts/daily_audit_20261110.py']),
]
def main():
    only=set(sys.argv[1:])
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',SCHEDULER='0',PYTHONUNBUFFERED='1')
    ex=WORK/'execution.json'; results=json.loads(ex.read_text()) if ex.exists() else []
    for name,args in STAGES:
        if only and name not in only: continue
        start=datetime.now(timezone.utc); print('Starting',name,start.isoformat(),flush=True)
        with (WORK/f'{name}.log').open('w') as log:
            done=subprocess.run(['nice',sys.executable,*args],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
        results.append(dict(stage=name,args=args,start=start.isoformat(),end=datetime.now(timezone.utc).isoformat(),returncode=done.returncode))
        ex.write_text(json.dumps(results,indent=2)+'\n')
        print('Finished',name,done.returncode,flush=True)
if __name__=='__main__':main()
