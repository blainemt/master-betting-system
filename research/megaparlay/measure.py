"""Run a research command with one BLAS thread and report process peak RSS."""
import json
import os
import resource
import runpy
import sys
import time

for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[name] = '1'
sys.dont_write_bytecode = True
script = sys.argv[1]
sys.argv = sys.argv[1:]
started = time.monotonic()
try:
    runpy.run_path(script, run_name='__main__')
finally:
    print(json.dumps(dict(elapsed_seconds=time.monotonic()-started,
                          peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)),
          flush=True)
