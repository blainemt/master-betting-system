"""Reproduce frozen research inputs. No refresh, orders or service operations."""
import os
from pathlib import Path
import subprocess
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('OMP_NUM_THREADS','1')
for script in ['ideas_catalog.py','experiments.py','incumbent.py','games.py',
               'combos.py','priors.py','bankroll.py','tomorrow.py','analyze.py','link_ideas.py','write_report.py']:
    with (HERE/(script.removesuffix('.py')+'_reproduction.log')).open('w') as log:
        subprocess.run([sys.executable,str(HERE/script)],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
    print(script,'OK',flush=True)
