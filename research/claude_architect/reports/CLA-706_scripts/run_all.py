"""Re-run every CLA-706 stage in order and the unit tests; logs go to run_log_<stage>.txt beside this file."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STAGES = ["cla706_analysis.py", "cla706_t1b_recency.py", "cla706_t1c_slope.py",
          "cla706_t7_dec26_forward.py", "cla706_shadow_demo.py", "check_fee_and_A.py", "test_cla706.py"]
# scratch inspectors from this session (mine, no longer needed)
for f in ("peek.py", "peek2.py", "peek3.py"):
    p = os.path.join(HERE, f)
    if os.path.exists(p):
        os.remove(p)
for s in STAGES:
    log = os.path.join(HERE, "run_log_" + s.replace(".py", "") + ".txt")
    with open(log, "w") as fh:
        rc = subprocess.run([sys.executable, os.path.join(HERE, s)], cwd=HERE, stdout=fh, stderr=subprocess.STDOUT, timeout=600).returncode
    print(s, "rc", rc)
