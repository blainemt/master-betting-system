"""Reproduce this audit locally. No pushes, trades, service controls or DB writes."""
import argparse,os,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--refresh-public',action='store_true',help='Capture uncached public schedules/CFB summaries; cached failures are not retried.')
a=p.parse_args()
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
commands=[]
if a.refresh_public:
 commands += [(x,[sys.executable,str(HERE/(x+'.py'))]) for x in ('capture_schedule','capture_cfb_recent','capture_rosters')]
commands += [('tests',[sys.executable,'-m','pytest','-q','tests/test_sport_priors.py','tests/test_nhl_split_toi_fallback.py','tests/test_nfl_v4.py','tests/test_cfb_wave_c.py'])]
commands += [(x,[sys.executable,str(HERE/(x+'.py'))]) for x in ('evaluate','graded','game_audit','compare_current','replay','dk_audit','finalize_candidates','sample_sizes','report','manifest')]
for name,command in commands:
 print(name,flush=True)
 with (HERE/(name+'.log')).open('w') as log:
  subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
print('Completed. Read REPORT.md. No betting admission implied.')
