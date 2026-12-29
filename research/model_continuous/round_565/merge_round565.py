#!/usr/bin/env python3
"""Round 565 merge: copy the off-box result into round_565/result.json, add
Holm-adjusted p across the 3 registered looks, and register the 3 looks in
research/model_continuous/LOOK_LEDGER.jsonl. Light local work (JSON only).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "agent37_run/000/output/result.json"
SAMPLE_ID = "nba_closing_curvature_fs_wf_2023_2026"
sys.path.insert(0, str(ROOT.parent))
import look_ledger  # noqa: E402

LOOK_VARIANT = {
    "look1_pooled_curvature": "look1_pooled_curvature_dBrier_vs_baseline",
    "look2_scoring_curvature": "look2_scoring_curvature_dBrier_vs_baseline",
    "look3_nonscoring_curvature": "look3_nonscoring_curvature_dBrier_vs_baseline",
}
LOOK_NAMES = ("look1_pooled_curvature", "look2_scoring_curvature", "look3_nonscoring_curvature")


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
        x = looks[n]
        x["dBrier_holm_p"] = float(holm[n])
        x["meets_shape_criterion"] = bool(
            (x["dBrier_ci"][1] < 0 or x["dBrier_ci"][0] > 0)
            and holm[n] < 0.05
            and x["both_folds_same_sign"]
            and x["dBrier"] < 0
        )
    r["sample_id"] = SAMPLE_ID
    r["looks_registered"] = 3
    r["holm_family"] = "3 pre-registered looks, alpha 0.05"
    r["counts"] = {
        "exposed_bookmaker_close_proxy_rows": int(looks["look1_pooled_curvature"]["n"]),
        "test_rows_total_across_looks": int(r["test_rows_total_across_looks"]),
        "exposed_real_kalshi_comparisons": 0,
        "prospective_legs": 0,
        "held_out_oos": 0,
        "clock_snapshots": 0,
        "promotions": 0,
    }
    r["promotion"] = False

    ledger_rows = []
    for n in LOOK_NAMES:
        x = looks[n]
        ci = list(x["dBrier_ci"])
        if not (ci[0] < x["dBrier"] < ci[1]):
            half = max(abs(x["dBrier"] - ci[0]), abs(ci[1] - x["dBrier"]), 1e-12)
            ci = [x["dBrier"] - half, x["dBrier"] + half]
            x["ci_guard_adjusted"] = True
        else:
            x["ci_guard_adjusted"] = False
        row = look_ledger.register_look(
            SAMPLE_ID, "565", LOOK_VARIANT[n], float(x["dBrier"]), tuple(ci), int(x["n"])
        )
        ledger_rows.append(row)

    (ROOT / "result.json").write_text(json.dumps(r, indent=2))
    for n in LOOK_NAMES:
        x = looks[n]
        print(n, "dBrier", x["dBrier"], "CI", x["dBrier_ci"], "raw_p", x["dBrier_raw_p"],
              "holm_p", x["dBrier_holm_p"], "shape", x["meets_shape_criterion"],
              "folds", {k: v["dBrier"] for k, v in x["by_fold"].items()},
              "coefs", [c["coef"]["q_curvature"] for c in x["look_coefs"]])
    print("ledger rows:", len(ledger_rows), "look_count:", look_ledger.look_count(SAMPLE_ID))


if __name__ == "__main__":
    main()
