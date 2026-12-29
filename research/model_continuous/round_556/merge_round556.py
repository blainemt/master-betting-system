#!/usr/bin/env python3
"""Round 556 merge: copy the off-box result into round_556/result.json and add
Holm-adjusted p across the 3 registered looks."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "agent37_run/000/output/result.json"


def main():
    r = json.loads(SRC.read_text())
    looks = r["looks"]
    names = sorted(looks, key=lambda n: looks[n]["dBrier_raw_p"])
    m = len(names)
    running = 0.0
    holm = {}
    for i, n in enumerate(names):
        adj = min(1.0, (m - i) * looks[n]["dBrier_raw_p"])
        running = max(running, adj)
        holm[n] = running
    for n in names:
        looks[n]["dBrier_holm_p"] = float(holm[n])
        looks[n]["meets_shape_criterion"] = bool(
            looks[n]["dBrier_ci"][1] < 0 or looks[n]["dBrier_ci"][0] > 0
        ) and holm[n] < 0.05 and looks[n]["both_folds_same_sign"] and looks[n]["dBrier"] < 0
    r["sample_id"] = "nba_blowout_script_prop_fs_wf_2023_2026"
    r["looks_registered"] = 3
    r["holm_family"] = "3 pre-registered looks, alpha 0.05"
    (ROOT / "result.json").write_text(json.dumps(r, indent=2))
    for n in ["look1_blowout_proxy", "look2_blowout_rate_prior", "look3_both_blowout"]:
        x = looks[n]
        print(n, "dBrier", x["dBrier"], "CI", x["dBrier_ci"], "raw_p", x["dBrier_raw_p"],
              "holm_p", x["dBrier_holm_p"], "shape", x["meets_shape_criterion"])


if __name__ == "__main__":
    main()
