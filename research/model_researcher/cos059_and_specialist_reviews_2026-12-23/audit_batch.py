#!/usr/bin/env python3
"""MR-68 audit batch driver (paper only, 0 live wiring).

Runs, in order:
  Part A1  part_a326.py        FBQ-326 VETO_MARKET reproduction + clean Dec 3-22 tracker shadow
  Part A2  part_a314.py        FBQ-314 forensic audit + corrected F3 reruns + tracker transfer scoring
  Part B   part_b.py, part_b2.py  NCAAB C1-C4 multi-season proxy WF + Dec 3-22 tracker paper test
  Part C   part_c.py           NFL Specialist 80%+ fix verification (master.db opened ?mode=ro)
Prerequisite for Part A2: fbq314_f3_fixed_preds.parquet (produced by fbq314_f3_fixed.py).
Writes only results.json in this folder. SEED=20261223, B=2000, game- and date-clustered CIs.
"""
import json, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from audit_common import sanitize, SEED, B  # noqa: E402
from ft_load import load_ft  # noqa: E402

T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def main():
    ns = {"__name__": "mr68_parts"}
    for f in ["part_a326.py", "part_a314.py", "part_b.py", "part_b2.py", "part_c.py"]:
        exec(compile((HERE / f).read_text(), f, "exec"), ns)
    ft, ft_audit = load_ft()
    R = {"seed": SEED, "bootstrap_B": B,
         "fee_ceil": "ceil(7*ask*(1-ask))/100", "fee_cont": "0.07*ask*(1-ask)",
         "forward_tracker_load": ft_audit}
    log("forward tracker loaded", len(ft))
    R["part_a_fbq326"] = ns["part_a_fbq326"](ft); log("FBQ-326 done")
    R["part_a_fbq314"] = ns["part_a_fbq314"](ft); log("FBQ-314 done")
    b_ms, Tm = ns["part_b_multiseason"](); log("NCAAB multi-season done")
    R["part_b_ncaab"] = {"multiseason": b_ms, "dec_tracker": ns["part_b_dec"](ft, Tm)}; log("NCAAB Dec done")
    R["part_c_nfl"] = ns["part_c"](); log("NFL done")
    R["runtime_s"] = round(time.time() - T0, 1)
    (HERE / "results.json").write_text(json.dumps(sanitize(R), indent=1, default=str))
    log("wrote results.json")


if __name__ == "__main__":
    main()
