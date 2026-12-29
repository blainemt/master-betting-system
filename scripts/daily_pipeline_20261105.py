"""Sequential low-thread Nov 5 daily run; each stage leaves its own reviewable log."""
import json
import os
import resource
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'research/daily_grading_2026-11-05'


def main():
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',SCHEDULER='0',PYTHONUNBUFFERED='1')
    stages=[
        ('real_receipts',['scripts/daily_real_receipts_20261105.py']),
        ('pending_kalshi',['scripts/daily_kalshi_pending_20261105.py']),
        ('iterate',['models/iterate.py']),
        ('frozen_grade',['-m','daily_top50','--grade']),
        ('forecast_closes',['scripts/daily_forecast_closes_20261105.py']),
        ('postmortem',['scripts/daily_postmortem.py','--date','2026-11-04']),
        ('supplement',['scripts/daily_supplement_20261105.py']),
        ('fit_cal_blend',['scripts/fit_cal_blend.py']),
        ('cal_blend_gate',['scripts/cal_blend_gate_20261105.py']),
        ('reliability',['scripts/model_reliability.py']),
        ('signal_refit',['scripts/daily_signal_refit_20261105.py']),
        ('clv',['scripts/clv_report.py']),
        ('labs_review',['scripts/daily_labs_review_20261105.py']),
        ('promotion_audit',['scripts/daily_promotion_audit_20261105.py']),
        ('audit',['scripts/daily_audit_20261105.py']),
    ]
    results=[]
    for name,args in stages:
        start=datetime.now(timezone.utc)
        print('Starting',name,start.isoformat(),flush=True)
        with (WORK/f'{name}.log').open('w') as log:
            done=subprocess.run([sys.executable,*args],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
        results.append(dict(stage=name,args=args,start=start.isoformat(),end=datetime.now(timezone.utc).isoformat(),
            returncode=done.returncode,max_child_rss_kib_so_far=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss))
        (WORK/'execution.json').write_text(json.dumps(results,indent=2)+'\n')
        print('Finished',name,done.returncode,flush=True)
        if done.returncode:raise SystemExit(done.returncode)


if __name__=='__main__':main()
