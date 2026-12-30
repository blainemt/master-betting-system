#!/usr/bin/env python3
"""Log all 40 real-ask variants via frozen_evaluator.py and run blind_recompute on primary.

Deletes each temporary prediction CSV immediately after evaluation (disk hygiene).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path("/workspace/master-betting")
RUN = BASE / "research/freebuff_runs"
WORK = RUN / "fbq_fs_20261229_1735_0123_work"
STUDY = "FBQ-FS-20261229-1735-0123"
FAMILY = "ncaab_spread_fav_cushion_20261229"
EVALS = WORK / "evals"
EVALS.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(RUN))
import fbq_fs_20261229_1735_0123_analyze as an  # noqa: E402


def main():
    p = pd.read_parquet(an.PANEL)
    for c in ["y", "ask", "no_ask", "p_close_yes", "p_close_yes_t"]:
        p[c] = pd.to_numeric(p[c], errors="coerce")
    variants = an.build_variants(p)
    L = pd.read_csv(an.LEDGER)
    pvals = L[L["metric"] == "roi_post_fee"].set_index("variant_id")["p_date"].to_dict()
    rows = []
    for v in variants:
        vid = v["vid"]
        base = p["y"].notna() & v["mask"]
        if v["side"] == "YES":
            price, hit, pc = p["ask"], p["y"], p["p_close_yes"]
        else:
            price, hit, pc = p["no_ask"], 1.0 - p["y"], 1.0 - p["p_close_yes"]
        valid = base & price.notna() & hit.notna() & (price > 0) & (price < 1)
        d = p.loc[valid]
        preds = pd.DataFrame({
            "date": d["sd"].astype(str).to_numpy(),
            "outcome": hit.loc[valid].to_numpy(float),
            "p_market": price.loc[valid].to_numpy(float),
            "p_model": pc.loc[valid].fillna(price.loc[valid]).to_numpy(float),
            "game_id": d["game_key"].astype(str).to_numpy(),
            "split": "test",
        })
        tmp = WORK / f"tmp_preds_{vid}.csv"
        preds.to_csv(tmp, index=False)
        out = EVALS / f"eval_{vid}.json"
        cmd = [sys.executable, str(RUN / "frozen_evaluator.py"), "eval",
               "--preds", str(tmp), "--study-id", STUDY, "--variant-id", vid,
               "--family", FAMILY, "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--stake", "dollar",
               "--out", str(out), "--bootstrap", "2000", "--note", v["rule"][:200]]
        pv = pvals.get(vid)
        if pv is not None and np.isfinite(pv):
            cmd += ["--p-value", f"{pv:.10g}"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        rec = {"variant_id": vid, "side": v["side"], "n": len(preds), "rc": r.returncode}
        if r.returncode != 0:
            rec["stderr"] = r.stderr[-500:]
            print(f"{vid} FAILED rc={r.returncode} {r.stderr[-300:]}", flush=True)
        else:
            j = json.loads(out.read_text())
            m = j["metrics"]
            rec.update({
                "n_eval": m.get("n"), "hit_rate": m.get("hit_rate"),
                "roi_post_fee": m.get("roi_post_fee"),
                "p_value_roi_post_fee_le0": m.get("p_value_roi_post_fee_le0"),
                "brier_skill_vs_market": m.get("brier_skill_vs_market"),
                "label_sanity": m.get("label_sanity"),
            })
            print(f"{vid} n={m.get('n')} hit={m.get('hit_rate'):.4f} roi={m.get('roi_post_fee'):.6f} "
                  f"p_boot={m.get('p_value_roi_post_fee_le0')} label={m.get('label_sanity')}", flush=True)
            if vid == "V01":
                # Primary eval copy and blind recomputation on the same raw rows.
                (RUN / f"{STUDY}_eval_primary.json").write_text(json.dumps(j, indent=2) + "\n")
                cmd2 = [sys.executable, str(RUN / "blind_recompute.py"),
                        "--preds", str(tmp), "--claimed", str(out), "--claims-path", "metrics",
                        "--tol", "0.005", "--min-n", "50", "--liquidity", "taker",
                        "--fee-series", "standard", "--stake", "dollar",
                        "--bootstrap", "1000", "--json"]
                r2 = subprocess.run(cmd2, capture_output=True, text=True)
                (WORK / "blind_stdout.json").write_text(r2.stdout)
                (WORK / "blind_stderr.txt").write_text(r2.stderr)
                try:
                    bj = json.loads(r2.stdout)
                except Exception:
                    bj = {"raw_stdout": r2.stdout[-2000:], "rc": r2.returncode}
                bj["_returncode"] = r2.returncode
                (RUN / f"{STUDY}_blind_recompute.json").write_text(json.dumps(bj, indent=2) + "\n")
                print(f"BLIND rc={r2.returncode} result={bj.get('result')} promotion={bj.get('promotion')}", flush=True)
        rows.append(rec)
        tmp.unlink(missing_ok=True)

    pd.DataFrame(rows).to_csv(WORK / "frozen_eval_summary.csv", index=False)
    # Official logged multiplicity view from the append-only experiment log.
    r3 = subprocess.run([sys.executable, str(RUN / "frozen_evaluator.py"), "multiplicity",
                         "--study-id", STUDY, "--scope", "study"], capture_output=True, text=True)
    try:
        mj = json.loads(r3.stdout)
    except Exception:
        mj = {"raw": r3.stdout[-2000:], "stderr": r3.stderr[-500:], "rc": r3.returncode}
    (WORK / "multiplicity_frozen.json").write_text(json.dumps(mj, indent=2) + "\n")
    print(f"multiplicity rc={r3.returncode} rows={mj.get('rows_in_scope')} variants_tried={mj.get('variants_tried')} "
          f"status_counts={mj.get('status_counts')}", flush=True)


if __name__ == "__main__":
    main()
