#!/usr/bin/env python3
"""Round 588 merge: copy the off-box result into round_588/result.json, add
Holm-adjusted p across the 3 registered looks, and (with --register) register
the 3 looks in research/model_continuous/LOOK_LEDGER.jsonl. Light local work
(JSON only). `--prepare` builds result.json + ledger_rows_588.json WITHOUT
registering, so the off-box verifier can check them before the ledger is
written; `--register` then registers the identical rows and re-writes files.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "agent37_run2/000/output/result.json"
SAMPLE_ID = "oa_hist_nfl_keynum_altspreads_multi_season_wf_2024_2025"
sys.path.insert(0, str(ROOT.parent))
import look_ledger  # noqa: E402

LOOK_NAMES = (
    "look1_keynum_inclusion_signed",
    "look2_keynum_exact_rung",
    "look3_keynum_implied_mass_signed",
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prepare", action="store_true")
    ap.add_argument("--register", action="store_true")
    args = ap.parse_args()
    if args.register and args.prepare:
        raise SystemExit("choose one of --prepare / --register")
    if not (args.prepare or args.register):
        raise SystemExit("choose --prepare or --register")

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
            x["dBrier"] < 0
            and x["dBrier_ci"][1] < 0
            and holm[n] < 0.05
            and x["both_folds_same_sign"]
        )
    r["sample_id"] = SAMPLE_ID
    r["looks_registered"] = 3
    r["holm_family"] = "3 pre-registered looks, alpha 0.05"
    r["n_shape_met"] = int(sum(1 for v in looks.values() if v["meets_shape_criterion"]))
    r["test_rows_total_across_looks"] = int(sum(int(v["n"]) for v in looks.values()))
    r["counts"] = {
        "exposed_bookmaker_close_proxy_rows": int(r["test_rows_total_across_looks"]),
        "test_rows_total_across_looks": int(r["test_rows_total_across_looks"]),
        "exposed_real_kalshi_comparisons": 0,
        "prospective_legs": 0,
        "held_out_oos": 0,
        "clock_snapshots": 0,
        "promotions": 0,
    }
    r["promotion"] = False

    rows_path = ROOT / "ledger_rows_588.json"
    if args.register:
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
                SAMPLE_ID, "588", f"{n}_dBrier_vs_baseline",
                float(x["dBrier"]), tuple(ci), int(x["n"])
            )
            ledger_rows.append(row)
        rows_path.write_text("\n".join(json.dumps(x) for x in ledger_rows) + "\n")
        print("registered", len(ledger_rows), "ledger rows for", SAMPLE_ID)
        print("look_count", look_ledger.look_count(SAMPLE_ID))
    else:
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
            ledger_rows.append({
                "sample_id": SAMPLE_ID, "round": "588",
                "variant": f"{n}_dBrier_vs_baseline",
                "effect": float(x["dBrier"]), "ci": [float(ci[0]), float(ci[1])],
                "n": int(x["n"]),
            })
        rows_path.write_text("\n".join(json.dumps(x) for x in ledger_rows) + "\n")
        print("prepared (not registered)", len(ledger_rows), "ledger rows for", SAMPLE_ID)

    (ROOT / "result.json").write_text(json.dumps(r, indent=2))
    for n in LOOK_NAMES:
        x = looks[n]
        print(n, "n", x["n"], "games", x["games"], "dBrier", x["dBrier"],
              "CI", x["dBrier_ci"], "raw_p", x["dBrier_raw_p"],
              "holm_p", x["dBrier_holm_p"], "shape", x["meets_shape_criterion"])


if __name__ == "__main__":
    main()
