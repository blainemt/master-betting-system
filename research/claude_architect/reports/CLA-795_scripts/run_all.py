#!/usr/bin/env python3
"""Run the CLA-795 pipeline end to end and write text digests beside the scripts."""
import os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
steps = [("s1_market_grid.py", None), ("s2_market_walkforward.py", "s2_digest_main.txt"), ("p2_print.py", "s2_digest.txt"),
         ("s4_placed_walkforward.py", "s4_digest_main.txt"), ("p4_print.py", "s4_digest.txt"), ("s5_game_shock.py", "s5_digest.txt")]
for script, out in steps:
    r = subprocess.run([sys.executable, os.path.join(HERE, script)], capture_output=True, text=True, env=env)
    if r.returncode:
        print(script, "FAILED", r.stderr)
        sys.exit(1)
    if out:
        open(os.path.join(HERE, out), "w").write(r.stdout)
    else:
        print(script, r.stdout.strip())
print("grid795.jsonl MB", round(os.path.getsize(os.path.join(HERE, "grid795.jsonl")) / 1e6, 1))
print("done")
