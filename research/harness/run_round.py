"""Serial subprocess supervisor: memory gate and RSS watchdog for our own children."""
import argparse
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess
import time
from .core import write_json
from .data import PROP_LINES


def available_mb():
 with open('/proc/meminfo') as f:
  return next(int(line.split()[1])/1024 for line in f if line.startswith('MemAvailable:'))


def process_rss_mb(pid):
 try:
  with open(f'/proc/{pid}/status') as f:
   return next(int(line.split()[1])/1024 for line in f if line.startswith('VmRSS:'))
 except (FileNotFoundError,StopIteration,ProcessLookupError):return 0.


def run(python,out,jobs=None,marker='backtest_round_2'):
 out.mkdir(parents=True,exist_ok=False)
 protocol={'marker':marker,'created_at':datetime.now(timezone.utc).isoformat(),
   'fixed_cutoff':'2026-11-04 inclusive','models':['constant','prior_normal','logistic','xgboost','lightgbm','catboost'],
   'calibrators':['isotonic','platt','beta'],'selection':'minimum log loss on separate selection window before outer test',
   'windows':'60% train,15% calibration,12.5% event conformal,12.5% selection by prior observed dates; then annual test',
   'folds':[['2024-07-01','2025-07-01'],['2025-07-01','2026-07-01'],['2026-07-01','2026-11-05']],
   'embargo_days':{'nba':2,'nhl':2,'ncaab':2,'nfl':7,'cfb':7},'seed':4401,'rss_stop_mb':1200,'min_system_available_mb':2048,
   'promotion':'No retrospective/reconstructed data can promote; paired incumbent loss CI, audited tails, positive CLV and net ROI, prospective rule required.'}
 write_json(out/'protocol.json',protocol)
 if jobs is None:
  jobs=[('production','production')]
  for sport in ('nba','nhl','ncaab','nfl','cfb'):
   jobs.extend((sport,'prop_'+stat) for stat in PROP_LINES[sport])
   jobs.extend((sport,market) for market in ('moneyline','spread','total','team_total'))
 write_json(out/'jobs.json',jobs)
 env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
 with (out/'supervisor.jsonl').open('x',buffering=1) as status:
  for sport,market in jobs:
   dest=out/(sport+'_'+market)
   while available_mb()<2048:
    print('waiting for shared memory',round(available_mb()),flush=True)
    time.sleep(15)
   cmd=[python,'-m','research.harness.production','--out',str(dest)] if sport=='production' else [python,'-m','research.harness.train','--sport',sport,'--market',market,'--out',str(dest)]
   print('START',sport,market,flush=True);began=time.time();peak=0.;reason=None
   with (out/(sport+'_'+market+'.log')).open('x') as log:
    child=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,env=env)
    while child.poll() is None:
     peak=max(peak,process_rss_mb(child.pid))
     if peak>1200:
      child.terminate();reason='own child exceeded 1200 MB RSS';break
     time.sleep(.5)
    try:code=child.wait(timeout=15)
    except subprocess.TimeoutExpired:child.kill();code=child.wait()
   record={'sport':sport,'market':market,'exit_code':code,'peak_rss_mb':round(peak,1),'seconds':round(time.time()-began,1),'reason':reason}
   status.write(json.dumps(record)+'\n');print('DONE',record,flush=True)


if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--python',required=True);p.add_argument('--out',type=Path,required=True)
 p.add_argument('--jobs',help='Comma-separated sport/market pairs; omit for full matrix')
 a=p.parse_args();jobs=[tuple(j.split('/')) for j in a.jobs.split(',')] if a.jobs else None
 run(a.python,a.out,jobs=jobs)
