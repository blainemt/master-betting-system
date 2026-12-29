"""CLA-368 reproducibility check: re-run the whole simulation in a fresh process and compare the
ledger with the saved one. Also prints the half-spread and hit-minus-mid columns.

Usage: python3 check_rerun.py save   (copy the current ledger aside)
       python3 check_rerun.py cmp    (compare the current ledger with the saved copy)
       python3 check_rerun.py mid    (print the mid-price columns)
"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
cur = os.path.join(OUT, "ledger_long.json")
old = os.path.join(OUT, "ledger_long_prev.json")
mode = sys.argv[1] if len(sys.argv) > 1 else "cmp"
if mode == "save":
    shutil.copyfile(cur, old)
    print("saved")
elif mode == "cmp":
    a = json.load(open(cur))
    b = json.load(open(old))
    same = len(a) == len(b) and all(
        x["priced_variant"] == y["priced_variant"] and x["split"] == y["split"]
        and abs(x["mean"] - y["mean"]) < 1e-12 and x["tickets"] == y["tickets"] for x, y in zip(a, b))
    print("rows", len(a), len(b), "identical means and counts:", same)
else:
    lt = json.load(open(os.path.join(OUT, "leg_calibration.json")))
    for d in lt:
        if d["group"] in ("pool", "width"):
            print("%-12s %-8s n=%6d half_spread %.4f hit-mid %+.4f t %+.2f | hit-ask %+.4f t %+.2f" % (
                d["key"], d["split"], d["n"], d["half_spread"], d["mid_gap"], d["mid_gap_t"], d["gap"], d["gap_t"]))
