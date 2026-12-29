"""Sequential low-thread daily grading and model iteration; every stage is logged."""
import json,os,resource,sqlite3,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'research/daily_grading_2026-11-06'
def main():
    WORK.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',SCHEDULER='0',PYTHONUNBUFFERED='1')
    stages=[
      ('snapshot_health',['scripts/daily_health_20261106.py']),
      ('baseline',['scripts/daily_baseline_20261106.py']),
      ('extended_grading',['scripts/daily_extended_grading_20261106.py']),
      ('frozen_grade',['-m','daily_top50','--grade']),
      ('pending_kalshi',['scripts/daily_kalshi_pending_20261106.py']),
      ('forecast_closes',['scripts/daily_forecast_closes_20261106.py']),
      ('dabble_grade',['scripts/daily_dabble_20261106.py','--since','2026-10-21','--through','2026-11-05','--output-dir','data/iteration/dabble_2026-11-06','--snapshot-dir','research/dabble_tracking']),
      ('postmortem',['scripts/daily_postmortem.py','--date','2026-11-05']),
      ('dabble_postmortem',['scripts/daily_dabble_postmortem_20261106.py']),
      ('real_receipts',['scripts/daily_real_receipts_20261106.py']),
      ('fit_cal_blend',['scripts/fit_cal_blend.py']),
      ('cal_blend_gate',['scripts/cal_blend_gate_20261106.py']),
      ('reliability',['scripts/daily_model_reliability_20261106.py']),
      ('signal_refit',['scripts/daily_signal_refit_20261106.py']),
      ('clv',['scripts/clv_report.py']),
      ('labs_review',['scripts/daily_labs_review_20261106.py']),
      ('promotion_audit',['scripts/daily_promotion_audit_20261106.py']),
      ('audit',['scripts/daily_audit_20261106.py']),
      ('reports',['scripts/daily_report_20261106.py']),
    ]
    results=[]
    latest_path=ROOT/'data/iteration/latest.json'
    latest_before=json.loads(latest_path.read_text()) if latest_path.exists() else {}
    latest_before_at=latest_before.get('at','')
    latest_before_date=latest_before_at[:10]
    stage_defs=list(stages)
    stage_defs.insert(5,('iterate',['models/iterate.py']))
    for name,args in stage_defs:
        start=datetime.now(timezone.utc)
        print('Starting',name,start.isoformat(),flush=True)
        if name=='iterate' and latest_before_date=='2026-11-06':
            # The shared run already completed the heavy iterator today. Reuse
            # it unless later grading stages actually changed outcomes.
            extended=json.loads((ROOT/'data/iteration/extended_grading_2026-11-06.json').read_text()) if (ROOT/'data/iteration/extended_grading_2026-11-06.json').exists() else {}
            pending=json.loads((ROOT/'data/iteration/pending_kalshi_2026-11-06.json').read_text()) if (ROOT/'data/iteration/pending_kalshi_2026-11-06.json').exists() else {}
            baseline=json.loads((WORK/'baseline_2026-11-06.json').read_text()) if (WORK/'baseline_2026-11-06.json').exists() else {}
            before_grades=baseline.get('pending',{}).get('list_grades_count',0)
            with sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True,timeout=60) as c:
                current_grades=c.execute('SELECT count(*) FROM list_grades').fetchone()[0]
            new_grade_count=len(extended.get('changes',[]))+len(pending.get('changes',[]))+max(0,current_grades-before_grades)
            if new_grade_count==0:
                end=datetime.now(timezone.utc)
                rec=dict(stage=name,args=args,start=start.isoformat(),end=end.isoformat(),returncode=0,reused=True,
                         reuse_source=dict(path='data/iteration/latest.json',at=latest_before_at,status=latest_before.get('status')))
                results.append(rec);(WORK/'execution.json').write_text(json.dumps(results,indent=2)+'\n')
                print('Reused completed iterator from',latest_before_at,flush=True)
                continue
        with (WORK/f'{name}.log').open('w') as log:
            done=subprocess.run([sys.executable,*args],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
        rec=dict(stage=name,args=args,start=start.isoformat(),end=datetime.now(timezone.utc).isoformat(),returncode=done.returncode,
                 max_child_rss_kib_so_far=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
        results.append(rec)
        (WORK/'execution.json').write_text(json.dumps(results,indent=2)+'\n')
        print('Finished',name,done.returncode,'max_child_rss_kib',rec['max_child_rss_kib_so_far'],flush=True)
        if done.returncode: raise SystemExit(done.returncode)
if __name__=='__main__':main()
